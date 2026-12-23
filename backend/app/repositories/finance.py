from collections import defaultdict

from sqlalchemy import and_, select

from app.models.finance import Charge, MonthlyStatement, Payment, TariffVersion
from app.models.learning import Enrollment, Student, StudentStatusHistory
from app.models.schedule import Attendance, LessonOccurrence, LessonParticipant
from app.repositories.learning import LearningRepository


def grouped(rows, key):
    result = defaultdict(list)
    for row in rows:
        result[key(row)].append(row)
    return result


class FinanceRepository(LearningRepository):
    def students_for_billing(self, owner, student_id, search):
        query = self.records(Student).order_by(Student.name_key, Student.id)
        if owner:
            query = query.where(Student.teacher_id == owner)
        if student_id:
            query = query.where(Student.id == student_id)
        if search:
            query = query.where(Student.name_key.contains(search, autoescape=True))
        return list(self.db.scalars(query))

    def tariffs(self, format_id=None):
        query = self.records(TariffVersion).order_by(
            TariffVersion.effective_from.desc()
        )
        if format_id:
            query = query.where(TariffVersion.format_id == format_id)
        return list(self.db.scalars(query))

    def status_history(self, ids, until):
        return grouped(
            self.db.scalars(
                self.records(StudentStatusHistory)
                .where(
                    StudentStatusHistory.student_id.in_(ids),
                    StudentStatusHistory.changed_at < until,
                )
                .order_by(StudentStatusHistory.changed_at, StudentStatusHistory.id)
            ),
            lambda row: row.student_id,
        )

    def enrollments_for(self, ids, start, end):
        return grouped(
            self.db.scalars(
                self.records(Enrollment)
                .where(
                    Enrollment.student_id.in_(ids),
                    Enrollment.opened_at < end,
                    (Enrollment.closed_at.is_(None) | (Enrollment.closed_at > start)),
                )
                .order_by(Enrollment.opened_at, Enrollment.id)
            ),
            lambda row: row.student_id,
        )

    def completed_lessons(self, ids, start, end):
        return self.db.execute(
            select(
                LessonOccurrence,
                LessonParticipant,
                Enrollment.format_id,
                Attendance.status,
            )
            .join(
                LessonParticipant,
                and_(
                    LessonParticipant.workspace_id == LessonOccurrence.workspace_id,
                    LessonParticipant.occurrence_id == LessonOccurrence.id,
                ),
            )
            .outerjoin(
                Enrollment,
                and_(
                    Enrollment.workspace_id == LessonParticipant.workspace_id,
                    Enrollment.student_id == LessonParticipant.student_id,
                    Enrollment.id == LessonParticipant.enrollment_id,
                ),
            )
            .outerjoin(
                Attendance,
                and_(
                    Attendance.workspace_id == LessonParticipant.workspace_id,
                    Attendance.participant_id == LessonParticipant.id,
                ),
            )
            .where(
                LessonOccurrence.workspace_id == self.workspace_id,
                LessonOccurrence.starts_at >= start,
                LessonOccurrence.starts_at < end,
                LessonOccurrence.status == "COMPLETED",
                LessonParticipant.student_id.in_(ids),
            )
            .order_by(LessonOccurrence.starts_at, LessonOccurrence.id)
        ).all()

    def statements(self, ids, first, end):
        return {
            (row.student_id, row.period): row
            for row in self.db.scalars(
                self.records(MonthlyStatement).where(
                    MonthlyStatement.student_id.in_(ids),
                    MonthlyStatement.period >= first,
                    MonthlyStatement.period < end,
                )
            )
        }

    def entries(self, model, statement_ids):
        return grouped(
            self.db.scalars(
                self.records(model)
                .where(model.statement_id.in_(statement_ids))
                .order_by(model.created_at, model.id)
            ),
            lambda row: row.statement_id,
        )

    def by_request(self, model, request_id):
        return self.db.scalar(self.records(model).where(model.request_id == request_id))

    def has_statements(self, student_id):
        return (
            self.db.scalar(
                self.records(MonthlyStatement)
                .where(MonthlyStatement.student_id == student_id)
                .limit(1)
            )
            is not None
        )

    def tariff_in_use(self, tariff_id):
        return (
            self.db.scalar(
                self.records(Charge).where(Charge.tariff_id == tariff_id).limit(1)
            )
            is not None
        )

    def payment(self, payment_id, student_id, month):
        return self.db.scalar(
            self.records(Payment)
            .join(
                MonthlyStatement,
                and_(
                    MonthlyStatement.workspace_id == Payment.workspace_id,
                    MonthlyStatement.id == Payment.statement_id,
                ),
            )
            .where(
                Payment.id == payment_id,
                MonthlyStatement.student_id == student_id,
                MonthlyStatement.period == month,
            )
        )
