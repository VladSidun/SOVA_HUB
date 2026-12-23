from datetime import UTC, datetime, timedelta

import pytest
from test_api import (
    PREFIX,
    add_admin,
    add_school,
    assert_error,
    directory,
    options,
    register,
)

from app.services import learning

pytestmark = pytest.mark.integration


@pytest.fixture
def clock(monkeypatch):
    class Clock(datetime):
        instant = datetime(2027, 2, 1, 8, tzinfo=UTC)

        @classmethod
        def now(cls, tz=None):
            return cls.instant.astimezone(tz)

    monkeypatch.setattr(learning, "datetime", Clock)
    return Clock


def call(client, method, path, data=None, status=200):
    response = client.request(method, PREFIX + path, json=data)
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def personal(client):
    return "/workspaces/" + options(client)[0]["id"]


def student(client, path, last, **fields):
    return call(
        client,
        "POST",
        path + "/students",
        {
            "first_name": "Demo",
            "last_name": last,
            "birth_date": "1998-01-01",
            **fields,
        },
        201,
    )


def presets(client, path):
    return {item["preset"]: item for item in directory(client, path + "/formats")}


def unit(client, path, name, fmt, **fields):
    return call(
        client,
        "POST",
        path + "/units",
        {"name": name, "format_id": fmt["id"], **fields},
        201,
    )


def assign(client, path, pupil, group):
    return client.put(
        PREFIX + path + "/students/" + pupil["id"] + "/enrollment",
        json={"unit_id": group["id"] if group else None},
    )


def lesson_data(pupil=None, group=None, **fields):
    return {
        "title": "Listening practice",
        "day": "2027-02-01",
        "start_time": "14:00",
        "end_time": "15:00",
        "mode": "ONLINE",
        "student_id": pupil["id"] if pupil else None,
        "unit_id": group["id"] if group else None,
        **fields,
    }


def calendar(client, path, first="2027-02-01", last="2027-02-07", **kwargs):
    response = client.get(
        PREFIX + path + "/calendar", params={"first": first, "last": last, **kwargs}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_student_contacts_filters_lifecycle_and_tenant(client_factory, clock):
    teacher, peer = client_factory(), client_factory()
    assert (
        register(teacher).status_code
        == register(peer, "peer@example.test").status_code
        == 201
    )
    path = personal(teacher)
    assert_error(
        teacher.post(
            PREFIX + path + "/students",
            json={
                "first_name": "Demo",
                "last_name": "Minor",
                "birth_date": "2014-12-01",
            },
        ),
        422,
        "validation_error",
    )
    child = student(
        teacher,
        path,
        "Minor",
        birth_date="2014-12-01",
        guardian_phone="+380500001234",
        level="A1",
    )
    sibling = student(
        teacher,
        path,
        "Sibling",
        birth_date="2016-01-01",
        guardian_phone="+380500001234",
    )
    assert child["age"] == 12 and not sibling["contact_warning"]
    duplicate = teacher.post(
        PREFIX + path + "/students",
        json={
            "first_name": "DEMO",
            "last_name": "  minor  ",
            "birth_date": "2014-12-01",
            "guardian_phone": "123456789",
        },
    )
    assert_error(duplicate, 409, "student_duplicate")
    assert_error(
        peer.get(PREFIX + path + "/students/" + child["id"]),
        404,
        "workspace_unavailable",
    )
    student(teacher, path, "PhoneA", phone="+380500009012")
    assert student(teacher, path, "PhoneB", phone="00380 500009012")["contact_warning"]
    matching = directory(
        teacher,
        path + "/students?q=demo&level=A1&min_age=10&max_age=15&limit=1&sort=age",
    )
    assert [row["id"] for row in matching] == [child["id"]]
    detail = path + "/students/" + child["id"]
    clock.instant += timedelta(minutes=1)
    call(teacher, "POST", detail + "/status/ARCHIVED")
    assert child["id"] not in {
        row["id"] for row in directory(teacher, path + "/students")
    }
    assert (
        directory(teacher, path + "/students?status=ARCHIVED")[0]["id"] == child["id"]
    )
    clock.instant += timedelta(minutes=1)
    call(teacher, "POST", detail + "/status/ACTIVE")
    assert [
        item["status"] for item in call(teacher, "GET", detail + "/history")["statuses"]
    ] == ["ACTIVE", "ARCHIVED", "ACTIVE"]
    call(teacher, "DELETE", detail, status=204)
    assert_error(teacher.get(PREFIX + detail), 404, "student_unavailable")


def test_group_and_pair_limits_transfers_and_format_admin(client_factory, clock):
    teacher = client_factory()
    assert register(teacher).status_code == 201
    path = personal(teacher)
    default = presets(teacher, path)
    assert {
        key: (item["capacity"], item["billing_mode"]) for key, item in default.items()
    } == {
        "GROUP": (8, "MONTHLY"),
        "PAIR": (2, "MONTHLY"),
        "INDIVIDUAL": (1, "PER_LESSON"),
    }
    group = unit(teacher, path, "Group 1", default["GROUP"])
    pair = unit(teacher, path, "Pair 1", default["PAIR"])
    pupils = [student(teacher, path, f"Pupil {index}") for index in range(9)]
    for pupil in pupils[:8]:
        assert assign(teacher, path, pupil, group).status_code == 200
    assert_error(assign(teacher, path, pupils[8], group), 409, "unit_full")
    assert_error(
        teacher.put(
            PREFIX + path + "/formats/" + default["GROUP"]["id"],
            json={"name": "Group", "capacity": 7, "billing_mode": "MONTHLY"},
        ),
        409,
        "format_capacity_in_use",
    )
    for pupil in pupils[:2]:
        clock.instant += timedelta(seconds=1)
        assert assign(teacher, path, pupil, pair).status_code == 200
    assert_error(assign(teacher, path, pupils[2], pair), 409, "unit_full")
    assert assign(teacher, path, pupils[0], pair).status_code == 200
    history = call(teacher, "GET", path + "/students/" + pupils[0]["id"] + "/history")[
        "enrollments"
    ]
    assert len(history) == 2 and sum(entry["ends_on"] is None for entry in history) == 1
    assert (
        len(
            directory(
                teacher,
                path + "/students?grouping=grouped&format_id=" + default["PAIR"]["id"],
            )
        )
        == 2
    )
    assert_error(
        teacher.delete(PREFIX + path + "/students/" + pupils[0]["id"]),
        409,
        "student_has_history",
    )
    call(
        teacher,
        "PUT",
        path + "/units/" + pair["id"],
        {"name": pair["name"], "format_id": pair["format_id"], "active": False},
    )
    assert call(teacher, "GET", path + "/units/" + pair["id"] + "/members") == []
    assert len(directory(teacher, path + "/students")) == 9


def test_calendar_conflicts_series_exceptions_and_open_horizon(client_factory, clock):
    teacher = client_factory()
    assert register(teacher).status_code == 201
    path = personal(teacher)
    pupil = student(teacher, path, "Schedule")
    base = lesson_data(pupil, weekdays=[0, 2])
    series = call(teacher, "POST", path + "/lessons", base, 201)
    assert len(calendar(teacher, path)) == 2
    conflict = teacher.post(
        PREFIX + path + "/lessons", json=lesson_data(pupil, title="Overlap")
    )
    assert_error(conflict, 409, "schedule_conflict")
    details = conflict.json()["error"]["details"]
    assert len(details["alternatives"]) == 3
    assert details["alternatives"][0]["start_time"] == "13:00"
    assert details["warnings"][0]["reasons"] == ["participants", "teacher"]
    overlap = call(
        teacher,
        "POST",
        path + "/lessons",
        lesson_data(pupil, title="Overlap", confirm_conflicts=True),
        201,
    )
    assert len([event for event in calendar(teacher, path) if event["conflicts"]]) == 2
    call(
        teacher,
        "PUT",
        path + "/lessons/" + overlap["id"],
        lesson_data(pupil, start_time="15:00", end_time="16:00"),
    )
    assert not any(event["conflicts"] for event in calendar(teacher, path))
    assert call(teacher, "GET", path + "/lessons/" + overlap["id"])[
        "original_starts_at"
    ]
    call(teacher, "POST", path + "/lessons/" + series["id"] + "/cancel")
    assert calendar(teacher, path)[0]["status"] == "CANCELLED"
    following = calendar(teacher, path, "2027-02-08", "2027-02-14")
    assert len(following) == 2
    split = call(
        teacher,
        "PUT",
        path + "/lessons/" + following[0]["id"],
        {
            **base,
            "day": "2027-02-08",
            "start_time": "17:00",
            "end_time": "18:00",
            "scope": "future",
        },
    )
    assert split["series_id"] != series["series_id"]
    distant = calendar(teacher, path, "2027-06-07", "2027-06-13")
    assert len(distant) == 2 and distant == calendar(
        teacher, path, "2027-06-07", "2027-06-13"
    )
    assert all(event["starts_at"][11:16] == "14:00" for event in distant)


def test_series_alternative_moves_one_occurrence(client_factory, clock):
    teacher = client_factory()
    assert register(teacher).status_code == 201
    path = personal(teacher)
    pupil = student(teacher, path, "Alternative")
    call(teacher, "POST", path + "/lessons", lesson_data(pupil), 201)
    base = lesson_data(pupil, title="Weekly", weekdays=[0])
    conflict = teacher.post(PREFIX + path + "/lessons", json=base)
    assert_error(conflict, 409, "schedule_conflict")
    details = conflict.json()["error"]["details"]
    option = details["alternatives"][0]
    adjustment = {
        key: option[key] for key in ("day", "start_time", "end_time", "room_id")
    }
    adjustment["recurrence_date"] = details["recurrence_date"]
    first = call(
        teacher, "POST", path + "/lessons", {**base, "adjustment": adjustment}, 201
    )
    assert first["start_time"] == option["start_time"] and first["original_starts_at"]
    (later,) = calendar(teacher, path, "2027-02-08", "2027-02-08")
    assert later["starts_at"][11:16] == "12:00" and not later["conflicts"]


def test_group_roster_history_after_same_day_transfer_and_journal_notes(
    client_factory, clock
):
    teacher = client_factory()
    assert register(teacher).status_code == 201
    path = personal(teacher)
    pupil = student(teacher, path, "Present")
    late = student(teacher, path, "Late")
    absent = student(teacher, path, "Absent")
    unmarked = student(teacher, path, "Unmarked")
    pair_format = presets(teacher, path)["GROUP"]
    old = unit(teacher, path, "Before", pair_format)
    new = unit(teacher, path, "After", pair_format)
    for person in (pupil, late, absent, unmarked):
        assert assign(teacher, path, person, old).status_code == 200
    event = call(teacher, "POST", path + "/lessons", lesson_data(group=old), 201)
    journal_path = path + "/lessons/" + event["id"] + "/journal"
    assert_error(
        teacher.put(PREFIX + journal_path, json={"completed": True}),
        409,
        "lesson_in_future",
    )
    clock.instant += timedelta(hours=8)
    assert assign(teacher, path, pupil, new).status_code == 200
    journal = call(teacher, "GET", journal_path)
    assert len(journal["participants"]) == 4
    marks = [
        {"participant_id": item["id"], "status": status}
        for item, status in zip(
            journal["participants"],
            ["PRESENT", "LATE", "ABSENT", "NOT_MARKED"],
            strict=True,
        )
    ]
    complete = call(
        teacher,
        "PUT",
        journal_path,
        {"completed": True, "topic": "Practice", "marks": marks},
    )
    assert complete["lesson"]["status"] == "COMPLETED"
    note_path = path + "/lessons/" + event["id"] + "/notes"
    target = next(
        item for item in journal["participants"] if item["student_id"] == pupil["id"]
    )
    note = call(
        teacher,
        "POST",
        note_path,
        {"body": "Practice vocabulary", "participant_id": target["id"]},
        201,
    )
    call(
        teacher,
        "PUT",
        note_path + "/" + note["id"],
        {"body": "Practice again", "participant_id": target["id"]},
    )
    notes = call(teacher, "GET", path + "/students/" + pupil["id"] + "/notes")
    assert [item["body"] for item in notes] == ["Practice again"]
    assert not call(teacher, "GET", path + "/students/" + late["id"] + "/notes")
    summary = call(teacher, "GET", path + "/learning-summary")
    assert summary["attendance"] == 66.7 and summary["unmarked_journals"] == 1
    assert summary["unmarked_items"][0]["id"] == event["id"]
    call(teacher, "DELETE", note_path + "/" + note["id"], status=204)
    assert not call(teacher, "GET", path + "/students/" + pupil["id"] + "/notes")


def test_school_teacher_shared_calendar_and_admin_isolation(
    client_factory, database, clock
):
    teacher, peer = client_factory(), client_factory()
    assert (
        register(teacher).status_code
        == register(peer, "peer@example.test").status_code
        == 201
    )
    admin = add_admin(database, client_factory)
    outsider = add_admin(database, client_factory, "outsider@example.test")
    path = "/workspaces/" + add_school(admin, "Primary School")
    other = "/workspaces/" + add_school(outsider, "Other School")
    branch = directory(admin, path + "/branches")[0]["id"]
    other_branch = directory(outsider, other + "/branches")[0]["id"]
    memberships = [
        call(
            admin,
            "POST",
            path + "/teachers",
            {"email": email, "branch_ids": [branch]},
            201,
        )
        for email in ("teacher@example.test", "peer@example.test")
    ]
    teacher_id = memberships[0]["id"]
    pupil = student(admin, path, "PrivateName", teacher_id=teacher_id, branch_id=branch)
    assert_error(
        peer.get(PREFIX + path + "/students/" + pupil["id"]), 404, "student_unavailable"
    )
    assert_error(
        outsider.get(PREFIX + path + "/students/" + pupil["id"]),
        404,
        "workspace_unavailable",
    )
    assert_error(
        admin.post(
            PREFIX + path + "/students",
            json={
                "first_name": "Demo",
                "last_name": "Foreign branch",
                "birth_date": "2000-01-01",
                "teacher_id": teacher_id,
                "branch_id": other_branch,
            },
        ),
        422,
        "validation_error",
    )
    assert_error(
        teacher.post(
            PREFIX + path + "/formats",
            json={
                "name": "Restricted",
                "capacity": 3,
                "billing_mode": "MONTHLY",
            },
        ),
        403,
        "permission_denied",
    )
    event = call(
        teacher,
        "POST",
        path + "/lessons",
        lesson_data(pupil, branch_id=branch, description="Private text"),
        201,
    )
    assert calendar(peer, path) == []
    (shared,) = calendar(peer, path, shared=True)
    assert (
        not shared["editable"]
        and "title" not in shared
        and "target" not in shared
        and "student_id" not in shared
    )
    assert "Private" not in str(shared)
    assert_error(
        peer.get(PREFIX + path + "/lessons/" + event["id"] + "/journal"),
        404,
        "lesson_unavailable",
    )
    assert_error(
        admin.get(PREFIX + personal(teacher) + "/students"),
        404,
        "workspace_unavailable",
    )
    result = call(
        admin,
        "PUT",
        path + "/lessons/" + event["id"],
        lesson_data(
            pupil, teacher_id=teacher_id, branch_id=branch, title="Updated by admin"
        ),
    )
    assert result["title"] == "Updated by admin"
