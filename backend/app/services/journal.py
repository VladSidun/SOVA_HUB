from datetime import timedelta

from sqlalchemy import func, select

from app.core.errors import AppError
from app.db.transactions import persist
from app.models.learning import Student, StudentStatus, TeachingUnit
from app.models.schedule import Attendance, AttendanceStatus, LessonNote, LessonStatus
from app.services.billing import BillingService
from app.services.billing_rules import month_start
from app.services.schedule import ScheduleService
from app.services.schedule_rules import CHECK_DAYS, DAY, attendance_stats


def note_view(row):
    return {
        "id": row.id,
        "participant_id": row.participant_id,
        "body": row.body,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


class JournalService(ScheduleService):
    def journal(self, event_id):
        event = self.editable(event_id)
        participants = self.refresh([event])[event.id].values()
        marks = self.repo.marks(participants)
        result = {
            "lesson": self.details(event),
            "participants": [
                {
                    "id": row.id,
                    "student_id": row.student_id,
                    "name": row.name,
                    "status": marks[row.id].status
                    if row.id in marks
                    else AttendanceStatus.NOT_MARKED,
                }
                for row in participants
            ],
            "topic": event.topic,
            "notes": [note_view(note) for note in self.repo.notes(event.id)],
        }
        persist(self.db)
        return result

    def update_journal(self, event_id, data):
        event = self.editable(event_id)
        if event.status not in (LessonStatus.PLANNED, LessonStatus.COMPLETED):
            raise AppError(409, "journal_locked")
        if event.status == LessonStatus.PLANNED and not data.completed:
            raise AppError(422, "complete_lesson_first")
        if event.status == LessonStatus.PLANNED and event.starts_at > self.now:
            raise AppError(409, "lesson_in_future")
        roster = self.refresh([event])[event.id]
        participants = {row.id: row for row in roster.values()}
        if not participants:
            raise AppError(409, "lesson_roster_empty")
        marks = self.repo.marks(participants.values())
        submitted = {mark.participant_id: mark.status for mark in data.marks}
        if (
            len(submitted) != len(data.marks)
            or not submitted.keys() <= participants.keys()
        ):
            raise AppError(422, "attendance_invalid")
        event.status = LessonStatus.COMPLETED
        event.topic = data.topic
        for participant_id, status in submitted.items():
            existing = marks.get(participant_id)
            if status == AttendanceStatus.NOT_MARKED:
                if existing:
                    self.db.delete(existing)
            elif existing:
                existing.status = status
            else:
                self.db.add(
                    Attendance(
                        workspace_id=self.workspace.id,
                        participant_id=participant_id,
                        status=status,
                    )
                )
        self.db.flush()
        month = month_start(event.starts_at.astimezone(self.zone).date())
        BillingService(self.db, self.scope).snapshots([month], student_ids=set(roster))
        return self.journal(event_id)

    def note(self, event_id, note_id, data):
        event = self.editable(event_id)
        if event.status != LessonStatus.COMPLETED:
            raise AppError(409, "complete_lesson_first")
        note = self.repo.get(LessonNote, note_id) if note_id else None
        if note_id and (not note or note.occurrence_id != event.id):
            raise AppError(404, "note_unavailable")
        if data is None:
            self.db.delete(note)
            persist(self.db)
            return
        if data.participant_id and data.participant_id not in {
            row.id for row in self.repo.participants([event.id])
        }:
            raise AppError(422, "attendance_invalid")
        if note is None:
            note = LessonNote(
                workspace_id=self.workspace.id,
                occurrence_id=event.id,
                author_id=self.member.user_id,
                created_at=self.now,
            )
            self.db.add(note)
        note.body = data.body
        note.participant_id = data.participant_id
        note.updated_at = self.now
        persist(self.db)
        return note_view(note)

    def student_attendance(self, student_id):
        self.owned(Student, student_id, "student_unavailable")
        rows = self.repo.historical_marks(self.owner, student_id)
        summary = attendance_stats(mark.status for _, _, mark in rows if mark)
        return {
            **summary,
            "items": [
                {
                    "id": event.id,
                    "title": event.title,
                    "starts_at": event.starts_at,
                    "topic": event.topic,
                    "status": mark.status if mark else AttendanceStatus.NOT_MARKED,
                }
                for event, _, mark in reversed(rows)
            ],
        }

    def student_notes(self, student_id):
        self.owned(Student, student_id, "student_unavailable")
        return [
            {
                **note_view(note),
                "lesson_id": event.id,
                "title": event.title,
                "starts_at": event.starts_at,
            }
            for event, note in self.repo.historical_notes(self.owner, student_id)
        ]

    def summary(self, teacher_id=None, branch_id=None):
        today, horizon = self.today, self.today + timedelta(days=CHECK_DAYS - 1)
        events, participants = self.materialize(today, horizon)
        owner = self.owner or teacher_id

        def in_scope(event):
            return owner in (None, event.teacher_id) and branch_id in (
                None,
                event.branch_id,
            )

        own = [event for event in events if in_scope(event)]
        now_day = [
            row for row in own if row.starts_at.astimezone(self.zone).date() == today
        ]
        upcoming = next(
            (
                row
                for row in own
                if row.starts_at >= self.now
                and row.status == LessonStatus.PLANNED
                and participants[row.id]
            ),
            None,
        )
        labels = self.repo.labels(own)
        busy = self.busy(events, participants)
        today_cards = self.display(now_day, participants, labels, busy)
        next_cards = (
            next(iter(self.display([upcoming], participants, labels, busy)), None)
            if upcoming
            else None
        )

        def owner_filter(table):
            return table.teacher_id == owner if owner else True

        students = self.db.scalar(
            select(func.count())
            .select_from(Student)
            .where(
                Student.workspace_id == self.workspace.id,
                Student.status == StudentStatus.ACTIVE,
                owner_filter(Student),
                Student.branch_id == branch_id if branch_id else True,
            )
        )
        units = self.db.scalar(
            select(func.count())
            .select_from(TeachingUnit)
            .where(
                TeachingUnit.workspace_id == self.workspace.id,
                TeachingUnit.active.is_(True),
                owner_filter(TeachingUnit),
                TeachingUnit.branch_id == branch_id if branch_id else True,
            )
        )
        first_of_month = today.replace(day=1)
        month_rows = self.repo.historical_marks(
            owner, start=self.bounds(first_of_month, today)[0]
        )
        stats = attendance_stats(
            mark.status
            for event, _, mark in month_rows
            if mark
            and in_scope(event)
            and first_of_month <= event.starts_at.astimezone(self.zone).date() <= today
        )
        unmarked = {
            event.id: event
            for event, _, mark in self.repo.historical_marks(owner)
            if mark is None and in_scope(event)
        }
        unmarked_events = list(reversed(unmarked.values()))[:5]
        unmarked_rosters = self.refresh(unmarked_events)
        conflicts_count = sum(
            bool(row["conflicts"])
            for row in self.display(
                [
                    row
                    for row in own
                    if row.starts_at.astimezone(self.zone).date() <= today + 6 * DAY
                ],
                participants,
                labels,
                busy,
            )
        )
        persist(self.db)
        return {
            "active_students": students,
            "active_units": units,
            "planned_today": sum(
                row.status == LessonStatus.PLANNED and bool(participants[row.id])
                for row in now_day
            ),
            "attendance": stats["rate"],
            "today": today_cards,
            "next": next_cards,
            "conflicts": conflicts_count,
            "unmarked_journals": len(unmarked),
            "unmarked_items": self.display(
                unmarked_events, unmarked_rosters, self.repo.labels(unmarked_events), []
            ),
        }
