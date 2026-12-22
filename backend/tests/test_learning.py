from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest

from app.core.errors import AppError
from app.models.schedule import AttendanceStatus
from app.schemas.learning import StudentInput, normalize_phone
from app.services.learning import age_on, check_capacity, name_key, validate_birth
from app.services.schedule_rules import (
    ScheduleSuggestionService,
    Slot,
    attendance_stats,
    conflicts,
    interval,
    recurrence_days,
)


@pytest.mark.parametrize(
    ("day", "age"), [(date(2026, 3, 14), 17), (date(2026, 3, 15), 18)]
)
def test_age_birthday(day, age):
    assert age_on(date(2008, 3, 15), day) == age


def test_birth_and_guardian_validation():
    student = StudentInput(
        first_name="Demo", last_name="Student", birth_date=date(2010, 1, 1)
    )
    with pytest.raises(AppError) as guardian:
        validate_birth(student, date(2026, 1, 1))
    assert guardian.value.fields == {"guardian_phone": "guardian_required"}
    validate_birth(
        student.model_copy(update={"guardian_phone": "+380500001234"}), date(2026, 1, 1)
    )
    validate_birth(student, date(2028, 1, 1))
    with pytest.raises(AppError) as future:
        validate_birth(student, date(2009, 1, 1))
    assert future.value.fields == {"birth_date": "birth_in_future"}


def test_normalized_identity_and_phone():
    assert name_key("  ҐАЛА́Н  ", "Олена", "") == name_key("ґала́н", "олена")
    assert normalize_phone("00380 (50) 000-12-34") == normalize_phone(
        "+380 50 000 1234"
    )


@pytest.mark.parametrize("capacity", [2, 3, 8])
def test_check_capacity(capacity):
    check_capacity(capacity - 1, capacity)
    with pytest.raises(AppError, match="unit_full"):
        check_capacity(capacity, capacity)


def test_half_open_overlap_independent_resources():
    teacher, peer, student, room = (uuid4() for _ in range(4))
    start = datetime(2027, 2, 1, 10, tzinfo=UTC)
    hour = timedelta(hours=1)
    main = Slot(start, start + hour, teacher, [student], room)
    assert not conflicts(
        main, Slot(start + hour, start + 2 * hour, teacher, [student], room)
    )
    assert conflicts(main, Slot(start, start + hour, peer, [student], room)) == [
        "participants",
        "room",
    ]
    assert conflicts(main, Slot(start, start + hour, teacher, [], None)) == ["teacher"]


def test_weekly_local_clock_and_dst_gap():
    kyiv = ZoneInfo("Europe/Kyiv")
    before = interval(date(2026, 3, 22), time(10), time(11), kyiv)
    after = interval(date(2026, 3, 29), time(10), time(11), kyiv)
    assert before[0].hour == 8 and after[0].hour == 7
    assert interval(date(2026, 3, 29), time(3, 30), time(4, 30), kyiv) is None
    assert interval(date(2026, 3, 29), time(10), time(10), kyiv) is None
    days = list(
        recurrence_days(
            date(2026, 3, 22), None, [6], date(2026, 3, 23), date(2026, 4, 5)
        )
    )
    assert days == [date(2026, 3, 29), date(2026, 4, 5)]


def test_suggestions_rank_same_day_distance_chronology_and_room():
    teacher, participant = uuid4(), uuid4()
    rooms = [UUID(int=2), UUID(int=1)]
    start = datetime(2027, 2, 1, 14, tzinfo=UTC)
    duration = timedelta(hours=1)
    wanted = Slot(start, start + duration, teacher, [participant], rooms[1])
    results = ScheduleSuggestionService().rank(
        wanted,
        ZoneInfo("UTC"),
        time(8),
        time(20),
        rooms,
        [wanted],
        start - timedelta(days=1),
    )
    assert [
        (slot.starts_at.hour, slot.starts_at.minute, slot.room_id.int)
        for slot in results
    ] == [(13, 0, 1), (13, 0, 2), (15, 0, 1)]
    assert (
        ScheduleSuggestionService().rank(
            wanted, ZoneInfo("UTC"), time(8), time(20), [], [wanted], start
        )
        == []
    )
    assert (
        ScheduleSuggestionService().rank(
            wanted,
            ZoneInfo("UTC"),
            time(8),
            time(20),
            rooms,
            [wanted],
            start + timedelta(days=7),
        )
        == []
    )


def test_attendance_formula_and_unmarked_streak():
    marks = AttendanceStatus
    assert attendance_stats([marks.RESCHEDULED, marks.NOT_MARKED])["rate"] is None
    stats = attendance_stats(
        [
            marks.PRESENT,
            marks.LATE,
            marks.ABSENT,
            marks.NOT_MARKED,
            marks.ABSENT,
            marks.RESCHEDULED,
        ]
    )
    assert stats == {"rate": 50.0, "marked": 4, "consecutive_absences": 2}
