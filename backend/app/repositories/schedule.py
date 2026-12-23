from sqlalchemy import and_, func, or_, select, true

from app.models.foundation import Room, User, WorkspaceMembership
from app.models.learning import (
    Enrollment,
    Student,
    StudentStatus,
    StudentStatusHistory,
    TeachingUnit,
)
from app.models.schedule import (
    Attendance,
    LessonNote,
    LessonOccurrence,
    LessonParticipant,
    LessonSeries,
    LessonStatus,
)
from app.repositories.learning import LearningRepository

LIVE = (LessonStatus.PLANNED, LessonStatus.COMPLETED)


class ScheduleRepository(LearningRepository):
    def series_in(self, first, last):
        return self.db.scalars(
            self.records(LessonSeries).where(
                LessonSeries.starts_on <= last,
                or_(
                    LessonSeries.ends_on.is_(None),
                    and_(
                        LessonSeries.ends_on >= first,
                        LessonSeries.ends_on >= LessonSeries.starts_on,
                    ),
                ),
            )
        ).all()

    def existing_slots(self, first, last):
        return set(
            self.db.execute(
                select(
                    LessonOccurrence.lineage_id, LessonOccurrence.recurrence_date
                ).where(
                    LessonOccurrence.workspace_id == self.workspace_id,
                    LessonOccurrence.recurrence_date.between(first, last),
                )
            ).all()
        )

    def occurrences(self, start, end):
        return self.db.scalars(
            self.records(LessonOccurrence)
            .where(
                LessonOccurrence.starts_at < end,
                LessonOccurrence.ends_at > start,
            )
            .order_by(LessonOccurrence.starts_at, LessonOccurrence.id)
        ).all()

    def future_lineage(self, lineage_id, day):
        return self.db.scalars(
            self.records(LessonOccurrence).where(
                LessonOccurrence.lineage_id == lineage_id,
                LessonOccurrence.recurrence_date >= day,
            )
        ).all()

    def later_series(self, lineage_id, day):
        return self.db.scalars(
            self.records(LessonSeries).where(
                LessonSeries.lineage_id == lineage_id,
                or_(LessonSeries.ends_on.is_(None), LessonSeries.ends_on >= day),
            )
        ).all()

    def participants(self, occurrence_ids):
        if not occurrence_ids:
            return []
        return self.db.scalars(
            self.records(LessonParticipant)
            .where(LessonParticipant.occurrence_id.in_(occurrence_ids))
            .order_by(LessonParticipant.name, LessonParticipant.id)
        ).all()

    def roster(self, lesson, cutoff):
        enrollment = (
            select(Enrollment.id, Enrollment.unit_id, Enrollment.teacher_id)
            .where(
                Enrollment.workspace_id == self.workspace_id,
                Enrollment.student_id == Student.id,
                Enrollment.opened_at <= cutoff,
                or_(Enrollment.closed_at.is_(None), Enrollment.closed_at > cutoff),
            )
            .correlate(Student)
            .lateral()
        )
        query = (
            select(Student, enrollment.c.id)
            .outerjoin(enrollment, true())
            .where(
                Student.workspace_id == self.workspace_id,
            )
        )
        if lesson.unit_id is not None:
            query = query.where(
                enrollment.c.unit_id == lesson.unit_id,
                enrollment.c.teacher_id == lesson.teacher_id,
            )
        else:
            query = query.where(
                Student.id == lesson.student_id, enrollment.c.unit_id.is_(None)
            )
        effective = (
            select(
                StudentStatusHistory.status,
                StudentStatusHistory.teacher_id,
                StudentStatusHistory.branch_id,
            )
            .where(
                StudentStatusHistory.student_id == Student.id,
                StudentStatusHistory.changed_at <= cutoff,
            )
            .order_by(StudentStatusHistory.changed_at.desc())
            .limit(1)
            .correlate(Student)
            .lateral()
        )
        return self.db.execute(
            query.join(
                effective,
                and_(
                    effective.c.status == StudentStatus.ACTIVE,
                    effective.c.teacher_id == lesson.teacher_id,
                    effective.c.branch_id.is_not_distinct_from(lesson.branch_id),
                ),
            ).order_by(Student.name_key, Student.id)
        ).all()

    def available_rooms(self, branch_id):
        return self.db.scalars(
            self.records(Room)
            .where(
                Room.active.is_(True), Room.branch_id.is_not_distinct_from(branch_id)
            )
            .order_by(Room.id)
        ).all()

    def labels(self, occurrences):
        ids = {row.teacher_id for row in occurrences}
        teachers = dict(
            self.db.execute(
                select(
                    WorkspaceMembership.id,
                    func.concat(User.first_name, " ", User.last_name),
                )
                .join(User, WorkspaceMembership.user_id == User.id)
                .where(
                    WorkspaceMembership.workspace_id == self.workspace_id,
                    WorkspaceMembership.id.in_(ids),
                )
            ).all()
        )
        units = {
            row.id: row.name
            for row in self.db.scalars(
                self.records(TeachingUnit).where(
                    TeachingUnit.id.in_({o.unit_id for o in occurrences if o.unit_id})
                )
            )
        }
        rooms = {
            row.id: row.name
            for row in self.db.scalars(
                self.records(Room).where(
                    Room.id.in_({o.room_id for o in occurrences if o.room_id})
                )
            )
        }
        return teachers, units, rooms

    def student_has_lessons(self, student_id):
        return any(
            self.db.scalar(
                self.records(model).where(model.student_id == student_id).limit(1)
            )
            for model in (LessonSeries, LessonOccurrence, LessonParticipant)
        )

    def marks(self, participants):
        return {
            row.participant_id: row
            for row in self.db.scalars(
                self.records(Attendance).where(
                    Attendance.participant_id.in_([p.id for p in participants])
                )
            )
        }

    def notes(self, occurrence_id):
        return self.db.scalars(
            self.records(LessonNote)
            .where(LessonNote.occurrence_id == occurrence_id)
            .order_by(LessonNote.updated_at, LessonNote.id)
        ).all()

    def historical_marks(self, owner, student_id=None, start=None):
        query = (
            select(LessonOccurrence, LessonParticipant, Attendance)
            .join(
                LessonParticipant,
                LessonParticipant.occurrence_id == LessonOccurrence.id,
            )
            .outerjoin(Attendance, Attendance.participant_id == LessonParticipant.id)
            .where(
                LessonOccurrence.workspace_id == self.workspace_id,
                LessonOccurrence.status == LessonStatus.COMPLETED,
            )
            .order_by(LessonOccurrence.starts_at, LessonOccurrence.id)
        )
        if owner:
            query = query.where(LessonOccurrence.teacher_id == owner)
        if student_id:
            query = query.where(LessonParticipant.student_id == student_id)
        if start:
            query = query.where(LessonOccurrence.starts_at >= start)
        return self.db.execute(query).all()

    def historical_notes(self, owner, student_id):
        query = (
            select(LessonOccurrence, LessonNote)
            .join(
                LessonParticipant,
                LessonParticipant.occurrence_id == LessonOccurrence.id,
            )
            .join(
                LessonNote,
                and_(
                    LessonNote.occurrence_id == LessonOccurrence.id,
                    or_(
                        LessonNote.participant_id.is_(None),
                        LessonNote.participant_id == LessonParticipant.id,
                    ),
                ),
            )
            .where(
                LessonOccurrence.workspace_id == self.workspace_id,
                LessonParticipant.student_id == student_id,
            )
            .order_by(
                LessonOccurrence.starts_at.desc(),
                LessonNote.updated_at.desc(),
                LessonNote.id,
            )
        )
        if owner:
            query = query.where(LessonOccurrence.teacher_id == owner)
        return self.db.execute(query).all()
