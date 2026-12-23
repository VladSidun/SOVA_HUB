from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from app.models.schedule import AttendanceStatus

DAY = timedelta(days=1)
CHECK_DAYS = 84
SUGGESTION_DAYS = 7
START_STEP = timedelta(minutes=30)


def local_instant(day: date, clock: time, zone: ZoneInfo):
    local = datetime.combine(day, clock, zone)
    instant = local.astimezone(UTC)
    # For an ambiguous fall-back time choose the first instant. A spring-forward gap is invalid.
    return (
        instant
        if instant.astimezone(zone).replace(tzinfo=None) == local.replace(tzinfo=None)
        else None
    )


def interval(day, start, end, zone):
    a = local_instant(day, start, zone)
    b = local_instant(day, end, zone)
    return (a, b) if a and b and a < b else None


def recurrence_days(starts, ends, weekdays, first, last):
    day = max(starts, first)
    last = min(ends, last) if ends is not None else last
    while day <= last:
        if day.weekday() in weekdays:
            yield day
        day += DAY


@dataclass(frozen=True)
class Slot:
    starts_at: datetime
    ends_at: datetime
    teacher_id: UUID
    participants: Collection[UUID]
    room_id: UUID | None


def conflicts(a: Slot, b: Slot):
    if not (a.starts_at < b.ends_at and b.starts_at < a.ends_at):
        return []
    return [
        kind
        for kind, matched in (
            ("teacher", a.teacher_id == b.teacher_id),
            ("participants", bool(set(a.participants).intersection(b.participants))),
            ("room", a.room_id is not None and a.room_id == b.room_id),
        )
        if matched
    ]


class ScheduleSuggestionService:
    def rank(
        self,
        wanted: Slot,
        zone: ZoneInfo,
        opens: time,
        closes: time,
        rooms: Iterable[UUID | None],
        busy: Collection[Slot],
        now: datetime,
        eligible=None,
    ):
        day = wanted.starts_at.astimezone(zone).date()
        duration = wanted.ends_at - wanted.starts_at
        choices = []
        rooms = tuple(rooms)
        for offset in range(SUGGESTION_DAYS):
            candidate_day = day + timedelta(days=offset)
            opening = datetime.combine(candidate_day, opens)
            closing = local_instant(candidate_day, closes, zone)
            if closing is None:
                continue
            candidate = opening.replace(minute=0) + timedelta(
                minutes=((opens.minute + 29) // 30) * 30
            )
            participants = (
                eligible(candidate_day) if eligible is not None else wanted.participants
            )
            if not participants:
                continue
            while candidate.date() == candidate_day and candidate.time() < closes:
                start = local_instant(candidate_day, candidate.time(), zone)
                if start is not None and start >= now and start + duration <= closing:
                    for room in rooms:
                        slot = Slot(
                            start,
                            start + duration,
                            wanted.teacher_id,
                            participants,
                            room,
                        )
                        if not any(conflicts(slot, other) for other in busy):
                            choices.append(
                                (
                                    candidate_day != day,
                                    abs(start - wanted.starts_at),
                                    start,
                                    str(room),
                                    slot,
                                )
                            )
                candidate += START_STEP
        choices.sort(key=lambda item: item[:4])
        return [item[-1] for item in choices[:3]]


def attendance_stats(marks):
    valid = [
        mark
        for mark in marks
        if mark
        in (AttendanceStatus.PRESENT, AttendanceStatus.LATE, AttendanceStatus.ABSENT)
    ]
    attended = sum(mark != AttendanceStatus.ABSENT for mark in valid)
    streak = 0
    for mark in reversed(valid):
        if mark != AttendanceStatus.ABSENT:
            break
        streak += 1
    return {
        "rate": round(100 * attended / len(valid), 1) if valid else None,
        "marked": len(valid),
        "consecutive_absences": streak,
    }
