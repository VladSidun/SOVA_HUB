from collections import defaultdict
from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.core.errors import AppError
from app.db.transactions import persist
from app.models.foundation import Room
from app.models.learning import Student, TeachingUnit
from app.models.schedule import (
    LessonOccurrence,
    LessonParticipant,
    LessonSeries,
    LessonStatus,
)
from app.repositories.schedule import LIVE, ScheduleRepository
from app.services.learning import LearningService
from app.services.schedule_rules import (
    CHECK_DAYS,
    DAY,
    SUGGESTION_DAYS,
    ScheduleSuggestionService,
    Slot,
    conflicts,
    interval,
    local_instant,
    recurrence_days,
)

FIELDS = (
    "teacher_id",
    "student_id",
    "unit_id",
    "branch_id",
    "room_id",
    "title",
    "mode",
    "online_url",
    "description",
)


def lesson_fields(record):
    return {name: getattr(record, name) for name in FIELDS}


def cancellation_check(record):
    if record.status != LessonStatus.PLANNED:
        raise AppError(409, "lesson_locked")


class ScheduleService(LearningService):
    def __init__(self, db, scope):
        super().__init__(db, scope)
        self.repo = ScheduleRepository(db, self.workspace.id)
        self.zone = ZoneInfo(self.workspace.timezone)

    def bounds(self, first, last):
        # Widen the SQL read to cover midnight offset transitions, then use exact local dates.
        start = datetime.combine(first, time(), self.zone) - timedelta(hours=1)
        end = datetime.combine(last + DAY, time(), self.zone) + timedelta(hours=1)
        return start, end

    def roster(self, lesson, start):
        return self.repo.roster(lesson, min(start, self.now))

    def refresh(self, occurrences):
        participants = defaultdict(dict)
        for row in self.repo.participants([event.id for event in occurrences]):
            participants[row.occurrence_id][row.student_id] = row
        for event in occurrences:
            if event.status != LessonStatus.PLANNED:
                continue
            existing = participants[event.id]
            roster = {
                student.id: (student, enrollment_id)
                for student, enrollment_id in self.roster(event, event.starts_at)
            }
            for student_id in existing.keys() - roster.keys():
                self.db.delete(existing.pop(student_id))
            for student_id, (student, enrollment_id) in roster.items():
                if student_id in existing:
                    existing[student_id].enrollment_id = enrollment_id
                    continue
                row = LessonParticipant(
                    workspace_id=self.workspace.id,
                    occurrence_id=event.id,
                    student_id=student_id,
                    enrollment_id=enrollment_id,
                    name=" ".join(
                        filter(
                            None,
                            [
                                student.last_name,
                                student.first_name,
                                student.middle_name,
                            ],
                        )
                    ),
                )
                self.db.add(row)
                existing[student_id] = row
        self.db.flush()
        return participants

    def materialize(self, first, last):
        existing = self.repo.existing_slots(first, last)
        for rule in self.repo.series_in(first, last):
            zone = ZoneInfo(rule.timezone)
            for day in recurrence_days(
                rule.starts_on, rule.ends_on, rule.weekdays, first, last
            ):
                if (rule.lineage_id, day) in existing:
                    continue
                times = interval(day, rule.start_time, rule.end_time, zone)
                if times is None or not self.roster(rule, times[0]):
                    continue
                self.db.add(
                    LessonOccurrence(
                        workspace_id=self.workspace.id,
                        series_id=rule.id,
                        lineage_id=rule.lineage_id,
                        recurrence_date=day,
                        starts_at=times[0],
                        ends_at=times[1],
                        **lesson_fields(rule),
                    )
                )
                existing.add((rule.lineage_id, day))
        self.db.flush()
        occurrences = self.repo.occurrences(*self.bounds(first, last))
        return occurrences, self.refresh(occurrences)

    @staticmethod
    def slot(event, roster):
        return Slot(
            event.starts_at, event.ends_at, event.teacher_id, roster, event.room_id
        )

    def display(self, events, participants, labels, busy):
        teachers, units, rooms = labels
        rows = []
        for event in events:
            own = self.admin or event.teacher_id == self.owner
            roster = participants[event.id]
            reasons = (
                {
                    reason
                    for other_id, other in busy
                    if other_id != event.id
                    for reason in conflicts(self.slot(event, roster), other)
                }
                if event.status in LIVE and roster
                else set()
            )
            record = {
                "id": event.id,
                "starts_at": event.starts_at,
                "ends_at": event.ends_at,
                "status": event.status,
                "mode": event.mode,
                "teacher_id": event.teacher_id,
                "branch_id": event.branch_id,
                "room_id": event.room_id,
                "room": rooms.get(event.room_id),
                "teacher": teachers.get(event.teacher_id),
                "editable": own,
                "conflicts": sorted(reasons if own else reasons - {"participants"}),
            }
            if own:
                record.update(
                    title=event.title,
                    series_id=event.series_id,
                    original_starts_at=event.original_starts_at,
                    roster_empty=not roster,
                    target=units.get(event.unit_id)
                    or next((person.name for person in roster.values()), None),
                )
            rows.append(record)
        return rows

    def list(self, first, last, shared, teacher_id=None, branch_id=None, room_id=None):
        if (
            not date(1900, 1, 1) <= first <= last <= date(9998, 12, 31)
            or (last - first).days >= 31
        ):
            raise AppError(422, "calendar_range")
        events, participants = self.materialize(first, last)
        branches = (
            set()
            if self.admin
            else set(self.repo.assignments([self.owner])[self.owner])
        )
        visible = [
            event
            for event in events
            if first <= event.starts_at.astimezone(self.zone).date() <= last
            and (
                self.admin
                or event.teacher_id == self.owner
                or (shared and event.branch_id in branches)
            )
            and (not teacher_id or event.teacher_id == teacher_id)
            and (not branch_id or event.branch_id == branch_id)
            and (not room_id or event.room_id == room_id)
        ]
        rows = self.display(
            visible,
            participants,
            self.repo.labels(visible),
            self.busy(events, participants),
        )
        persist(self.db)
        return rows

    def busy(self, events, participants, excluded=()):
        return [
            (event.id, self.slot(event, participants[event.id]))
            for event in events
            if event.id not in excluded
            and event.status in LIVE
            and participants[event.id]
        ]

    def details(self, event):
        rule = self.repo.get(LessonSeries, event.series_id) if event.series_id else None
        day = event.starts_at.astimezone(self.zone)
        return {
            "id": event.id,
            "status": event.status,
            "starts_at": event.starts_at,
            "ends_at": event.ends_at,
            "day": day.date(),
            "start_time": day.strftime("%H:%M"),
            "end_time": event.ends_at.astimezone(self.zone).strftime("%H:%M"),
            **lesson_fields(event),
            "series_id": event.series_id,
            "recurrence_date": event.recurrence_date,
            "weekdays": rule.weekdays if rule else [],
            "until": rule.ends_on if rule else None,
            "original_starts_at": event.original_starts_at,
            "original_ends_at": event.original_ends_at,
        }

    def fields_from(self, data):
        teacher = self.placement(data.teacher_id, data.branch_id)
        if bool(data.student_id) == bool(data.unit_id):
            raise AppError(422, "lesson_target_required")
        target = (
            self.owned(Student, data.student_id, "student_unavailable")
            if data.student_id
            else self.owned(TeachingUnit, data.unit_id, "unit_unavailable")
        )
        if target.teacher_id != teacher or target.branch_id != data.branch_id:
            raise AppError(422, "lesson_target_placement")
        if isinstance(target, TeachingUnit) and not target.active:
            raise AppError(409, "unit_unavailable")
        room = self.repo.get(Room, data.room_id) if data.room_id else None
        if data.mode == "OFFLINE":
            if not room or not room.active or room.branch_id != data.branch_id:
                raise AppError(422, "validation_error", {"room_id": "room_unavailable"})
        elif data.room_id:
            raise AppError(422, "validation_error", {"room_id": "room_unavailable"})
        return {
            **data.model_dump(include=set(FIELDS) - {"teacher_id", "online_url"}),
            "teacher_id": teacher,
            "online_url": str(data.online_url)
            if data.online_url and data.mode == "ONLINE"
            else None,
        }

    def proposals(self, data, fields, series, skip_dates):
        if not date(1900, 1, 1) <= data.day <= date(9998, 12, 31):
            raise AppError(422, "calendar_range")
        if data.start_time >= data.end_time:
            raise AppError(422, "lesson_time_order")
        if series and (
            not data.weekdays
            or data.day.weekday() not in data.weekdays
            or (data.until is not None and data.until < data.day)
        ):
            raise AppError(422, "recurrence_invalid")
        last = data.day + timedelta(days=CHECK_DAYS - 1) if series else data.day
        days = (
            recurrence_days(data.day, data.until, data.weekdays, data.day, last)
            if series
            else (data.day,)
        )
        result = []
        adjustment = data.adjustment
        if adjustment and (
            not series
            or adjustment.recurrence_date in skip_dates
            or not data.day <= adjustment.recurrence_date <= last
            or not adjustment.recurrence_date
            <= adjustment.day
            < adjustment.recurrence_date + timedelta(days=SUGGESTION_DAYS)
            or adjustment.recurrence_date.weekday() not in data.weekdays
            or (data.until and adjustment.recurrence_date > data.until)
        ):
            raise AppError(422, "recurrence_invalid")
        for day in days:
            if day in skip_dates:
                continue
            times = interval(day, data.start_time, data.end_time, self.zone)
            if times is None:
                if day == data.day:
                    raise AppError(422, "lesson_time_invalid")
                continue
            candidate = LessonOccurrence(starts_at=times[0], ends_at=times[1], **fields)
            if adjustment and day == adjustment.recurrence_date:
                adjusted = interval(
                    adjustment.day,
                    adjustment.start_time,
                    adjustment.end_time,
                    self.zone,
                )
                if not adjusted or adjusted[1] - adjusted[0] != times[1] - times[0]:
                    raise AppError(422, "lesson_time_invalid")
                if (
                    data.mode == "OFFLINE"
                    and adjustment.room_id
                    not in {
                        room.id for room in self.repo.available_rooms(data.branch_id)
                    }
                ) or (data.mode == "ONLINE" and adjustment.room_id):
                    raise AppError(422, "room_unavailable")
                candidate.original_starts_at, candidate.original_ends_at = times
                candidate.starts_at, candidate.ends_at = adjusted
                candidate.room_id = adjustment.room_id
                candidate.exception = True
            roster = self.roster(candidate, candidate.starts_at)
            if not roster and (day == data.day or candidate.exception):
                raise AppError(422, "lesson_roster_empty")
            if roster:
                result.append(
                    (
                        day,
                        candidate,
                        self.slot(candidate, [student.id for student, _ in roster]),
                    )
                )
        return result, last

    def warnings(self, proposals, occupied, confirm, last, series):
        if confirm:
            return
        warnings = []
        conflicted = None
        for day, candidate, wanted in proposals:
            reasons = set()
            for existing in [slot for _, slot in occupied] + [
                slot for other, _, slot in proposals if other != day
            ]:
                reasons.update(conflicts(wanted, existing))
            if not reasons:
                continue
            if conflicted is None:
                conflicted = (day, candidate, wanted)
            warnings.append(
                {
                    "starts_at": wanted.starts_at,
                    "ends_at": wanted.ends_at,
                    "reasons": sorted(reasons),
                }
            )
        if not conflicted:
            return
        day, candidate, wanted = conflicted
        rooms = (
            [row.id for row in self.repo.available_rooms(candidate.branch_id)]
            if candidate.mode == "OFFLINE"
            else [None]
        )

        def eligible(day):
            start = local_instant(day, time(23, 59), self.zone)
            return (
                [student.id for student, _ in self.roster(candidate, start)]
                if start
                else []
            )

        choices = ScheduleSuggestionService().rank(
            wanted,
            self.zone,
            self.workspace.opens_at,
            self.workspace.closes_at,
            rooms,
            [slot for _, slot in occupied]
            + [slot for other, _, slot in proposals if other != day],
            self.now,
            eligible,
        )
        raise AppError(
            409,
            "schedule_conflict",
            details={
                "warnings": warnings,
                "alternatives": [
                    {
                        "starts_at": choice.starts_at,
                        "ends_at": choice.ends_at,
                        "room_id": choice.room_id,
                        "day": choice.starts_at.astimezone(self.zone).date(),
                        "start_time": choice.starts_at.astimezone(self.zone).strftime(
                            "%H:%M"
                        ),
                        "end_time": choice.ends_at.astimezone(self.zone).strftime(
                            "%H:%M"
                        ),
                        "reason": "slot_available",
                    }
                    for choice in choices
                ],
                "checked_through": last,
                "series": series,
                "suggested_for": wanted.starts_at,
                "recurrence_date": day,
            },
        )

    def editable(self, event_id):
        return self.owned(LessonOccurrence, event_id, "lesson_unavailable")

    def split_plan(self, event, split, anchor):
        if not split:
            return ([event] if event else []), []
        series = self.repo.get(LessonSeries, event.series_id)
        can_replace, protected = [], []
        for row in self.repo.future_lineage(series.lineage_id, anchor):
            if row.id == event.id or (
                not row.exception
                and row.status == LessonStatus.PLANNED
                and row.ends_at > self.now
            ):
                can_replace.append(row)
            else:
                protected.append(row)
        return can_replace, protected

    def stop_series(self, event, anchor):
        for rule in self.repo.later_series(event.lineage_id, anchor):
            rule.ends_on = anchor - DAY

    def save(self, data, event_id=None):
        event = self.editable(event_id) if event_id else None
        if event:
            cancellation_check(event)
        split = bool(event and event.series_id and data.scope == "future")
        is_series = split or (event is None and bool(data.weekdays))
        anchor = event.recurrence_date if split else data.day
        if split and data.day < anchor:
            raise AppError(422, "recurrence_invalid")
        if not is_series and ((event is None and data.until) or data.scope == "future"):
            raise AppError(422, "recurrence_invalid")
        fields = self.fields_from(data)
        candidates, protected = self.split_plan(event, split, anchor)
        skip_dates = {row.recurrence_date for row in protected}
        proposals, last = self.proposals(data, fields, is_series, skip_dates)
        if not proposals:
            raise AppError(409, "recurrence_invalid")
        sample_end = last + timedelta(days=SUGGESTION_DAYS - 1)
        events, participants = self.materialize(min(data.day, anchor), sample_end)
        if split:
            candidates, _ = self.split_plan(event, split, anchor)
        candidate_ids = {row.id for row in candidates}
        busy = self.busy(events, participants, candidate_ids)
        self.warnings(proposals, busy, data.confirm_conflicts, last, is_series)

        if split:
            self.stop_series(event, anchor)
            for row in candidates:
                self.db.delete(row)
            self.db.flush()
        rule = None
        if is_series:
            rule = LessonSeries(
                workspace_id=self.workspace.id,
                lineage_id=event.lineage_id if split else uuid4(),
                timezone=self.workspace.timezone,
                starts_on=data.day,
                ends_on=data.until,
                start_time=data.start_time,
                end_time=data.end_time,
                weekdays=sorted(set(data.weekdays)),
                **fields,
            )
            self.db.add(rule)
            self.db.flush()
        saved = []
        for day, candidate, _slot in proposals:
            if event and not split:
                if (
                    event.starts_at != candidate.starts_at
                    or event.ends_at != candidate.ends_at
                ):
                    event.original_starts_at = (
                        event.original_starts_at or event.starts_at
                    )
                    event.original_ends_at = event.original_ends_at or event.ends_at
                event.starts_at, event.ends_at = candidate.starts_at, candidate.ends_at
                event.exception = True
                for key, value in fields.items():
                    setattr(event, key, value)
                saved.append(event)
            else:
                candidate.workspace_id = self.workspace.id
                if rule:
                    candidate.series_id = rule.id
                    candidate.lineage_id = rule.lineage_id
                    candidate.recurrence_date = day
                self.db.add(candidate)
                saved.append(candidate)
        self.db.flush()
        self.refresh(saved)
        persist(self.db)
        return self.details(saved[0])

    def cancel(self, event_id, action):
        event = self.editable(event_id)
        cancellation_check(event)
        if action == "future" and not event.series_id:
            raise AppError(422, "recurrence_invalid")
        candidates, _ = self.split_plan(
            event, action == "future", event.recurrence_date
        )
        if action == "future":
            self.stop_series(event, event.recurrence_date)
        for row in candidates:
            row.status, row.exception = LessonStatus.CANCELLED, True
        persist(self.db)
        return self.details(event)

    def delete(self, event_id):
        event = self.editable(event_id)
        cancellation_check(event)
        if event.starts_at <= self.now:
            raise AppError(409, "lesson_locked")
        if (
            event.series_id
            or event.original_starts_at
            or event.topic
            or self.repo.notes(event.id)
        ):
            raise AppError(409, "lesson_locked")
        self.db.delete(event)
        persist(self.db)
