from datetime import timedelta
from io import BytesIO
from uuid import uuid4

import pytest
from openpyxl import load_workbook
from sqlalchemy import func, select
from test_api import PREFIX, add_admin, add_school, assert_error, directory, register
from test_learning_api import (
    assign,
    call,
    lesson_data,
    personal,
    presets,
    student,
    unit,
)

from app.models.finance import Charge, MonthlyStatement, Payment

pytestmark = pytest.mark.integration


def tariff(client, path, fmt, mode, rate, day="2027-02-01"):
    return call(
        client,
        "POST",
        path + "/formats/" + fmt["id"] + "/tariffs",
        {
            "billing_mode": mode,
            "rate": rate,
            "effective_from": day,
        },
        201,
    )


def month_path(path, pupil, month=2):
    return path + "/students/" + pupil["id"] + f"/payments/2027/{month}"


def payment(amount, date="2027-02-01"):
    return {"request_id": str(uuid4()), "paid_on": date, "amount": amount}


def test_monthly_lifecycle_history_and_future_reads(client_factory, database, clock):
    teacher = client_factory()
    assert register(teacher).status_code == 201
    path = personal(teacher)
    defaults = presets(teacher, path)
    before_group = unit(teacher, path, "Original", defaults["GROUP"])
    after_group = unit(teacher, path, "Pair", defaults["PAIR"])
    pupil = student(teacher, path, "Monthly")
    assert assign(teacher, path, pupil, before_group).status_code == 200
    detail = month_path(path, pupil)
    assert call(teacher, "GET", detail)["status"] == "MISSING_TARIFF"
    tariff(teacher, path, defaults["GROUP"], "MONTHLY", "2000")
    tariff(teacher, path, defaults["GROUP"], "MONTHLY", "2200", "2027-03-01")
    tariff(teacher, path, defaults["PAIR"], "MONTHLY", "1500")
    clock.instant += timedelta(days=3)
    assert assign(teacher, path, pupil, after_group).status_code == 200
    first = payment("800")
    added = call(teacher, "POST", detail, first, 201)
    assert call(teacher, "POST", detail, first, 201) == added
    row = call(teacher, "GET", detail)
    assert (row["expected"], row["received"], row["remainder"], row["status"]) == (
        "2000.00",
        "800.00",
        "1200.00",
        "PARTIAL",
    )
    assert row["unit"] == "Original"
    second = call(teacher, "POST", detail, payment("1200"), 201)
    assert call(teacher, "GET", detail)["status"] == "PAID"
    retry = {**payment("1300"), "reason": "Correct recorded amount"}
    corrected = call(teacher, "PUT", detail + "/" + second["id"], retry)
    assert call(teacher, "PUT", detail + "/" + second["id"], retry) == corrected
    row = call(teacher, "GET", detail)
    assert row["surplus"] == "100.00"
    assert (
        len(row["payments"]) == 3
        and sum(p["voided_at"] is not None for p in row["payments"]) == 1
    )
    call(
        teacher,
        "POST",
        detail + "/" + corrected["id"] + "/void",
        {"reason": "Duplicate deposit"},
        204,
    )
    call(
        teacher,
        "POST",
        detail + "/adjustments",
        {
            "request_id": str(uuid4()),
            "reason": "Credit approved",
            "amount": "-100.00",
        },
        201,
    )
    assert call(teacher, "GET", detail)["expected"] == "1900.00"
    call(teacher, "POST", path + "/students/" + pupil["id"] + "/status/ARCHIVED")
    assert call(teacher, "GET", detail)["received"] == "800.00"
    assert call(teacher, "GET", month_path(path, pupil, 3))["expected"] == "0.00"
    assert (
        call(teacher, "GET", path + "/payments?year=2027&month=2&yearly=true")["items"][
            0
        ]["cells"]["2"]["status"]
        == "PARTIAL"
    )
    session, _ = database
    with session() as db:
        assert db.scalar(select(func.count()).select_from(MonthlyStatement)) == 1
        assert db.scalar(select(func.count()).select_from(Charge)) == 2
        assert db.scalar(select(func.count()).select_from(Payment)) == 3


def test_lesson_adjustment_keeps_rate_and_does_not_double_bill(client_factory, clock):
    teacher = client_factory()
    assert register(teacher).status_code == 201
    path = personal(teacher)
    fmt = presets(teacher, path)["INDIVIDUAL"]
    tariff(teacher, path, fmt, "PER_LESSON", "400")
    tariff(teacher, path, fmt, "PER_LESSON", "450", "2027-02-02")
    pupil = student(teacher, path, "Individual")
    call(
        teacher,
        "PUT",
        path + "/students/" + pupil["id"] + "/enrollment",
        {"format_id": fmt["id"]},
    )
    detail = month_path(path, pupil)
    assert call(teacher, "GET", detail)["status"] == "NO_CHARGES"
    journals = []
    for data in (
        lesson_data(pupil=pupil),
        lesson_data(pupil=pupil, start_time="15:00", end_time="16:00"),
        lesson_data(pupil=pupil, start_time="16:00", end_time="17:00"),
        lesson_data(pupil=pupil, start_time="17:00", end_time="18:00"),
    ):
        lesson = call(teacher, "POST", path + "/lessons", data, 201)
        journals.append(path + "/lessons/" + lesson["id"])
    call(teacher, "POST", journals.pop() + "/cancel")
    clock.instant += timedelta(hours=12)
    payloads = []
    for journal, mark in zip(journals, ("PRESENT", "LATE", "ABSENT"), strict=True):
        endpoint = journal + "/journal"
        (participant,) = call(teacher, "GET", endpoint)["participants"]
        payload = {
            "completed": True,
            "marks": [{"participant_id": participant["id"], "status": mark}],
        }
        call(teacher, "PUT", endpoint, payload)
        payloads.append(payload)
    call(teacher, "PUT", journals[0] + "/journal", payloads[0])
    assert call(teacher, "GET", detail)["expected"] == "800.00"
    clock.instant += timedelta(days=1)
    payloads[0]["marks"][0]["status"] = "ABSENT"
    call(teacher, "PUT", journals[0] + "/journal", payloads[0])
    assert call(teacher, "GET", detail)["expected"] == "400.00"
    payloads[0]["marks"][0]["status"] = "PRESENT"
    call(teacher, "PUT", journals[0] + "/journal", payloads[0])
    row = call(teacher, "GET", detail)
    assert row["expected"] == "800.00" and len(row["charges"]) == 2
    assert [
        change["active"] for charge in row["charges"] for change in charge["changes"]
    ] == [False, True]


def test_finance_scope_and_exports_match_analytics(client_factory, database, clock):
    admin = add_admin(database, client_factory)
    outsider = add_admin(database, client_factory, "outsider@example.test")
    teacher, peer = client_factory(), client_factory()
    assert (
        register(teacher).status_code
        == register(peer, "peer@example.test").status_code
        == 201
    )
    school = add_school(admin, "=Demo")
    path = "/workspaces/" + school
    other = add_school(outsider, "Outside")
    branch = directory(admin, path + "/branches")[0]["id"]
    assigned = call(
        admin,
        "POST",
        path + "/teachers",
        {"email": "teacher@example.test", "branch_ids": [branch]},
        201,
    )
    call(
        admin,
        "POST",
        path + "/teachers",
        {"email": "peer@example.test", "branch_ids": [branch]},
        201,
    )
    fmt = presets(admin, path)["GROUP"]
    tariff(admin, path, fmt, "MONTHLY", "2000")
    assert_error(
        teacher.post(
            PREFIX + path + "/formats/" + fmt["id"] + "/tariffs",
            json={
                "billing_mode": "MONTHLY",
                "rate": "2200",
                "effective_from": "2027-03-01",
            },
        ),
        403,
        "permission_denied",
    )
    group = unit(
        admin, path, "School group", fmt, teacher_id=assigned["id"], branch_id=branch
    )
    pupil = student(
        admin, path, "=Example", teacher_id=assigned["id"], branch_id=branch
    )
    assert assign(admin, path, pupil, group).status_code == 200
    detail = month_path(path, pupil)
    call(teacher, "POST", detail, payment("800"), 201)
    assert_error(peer.get(PREFIX + detail), 404, "student_unavailable")
    assert_error(
        outsider.get(PREFIX + path + "/payments/export/csv?year=2027&month=2"),
        404,
        "workspace_unavailable",
    )
    assert_error(
        admin.get(PREFIX + "/insights?year=2027&workspace_id=" + other),
        404,
        "workspace_unavailable",
    )
    assert_error(
        admin.get(
            PREFIX
            + "/insights?year=2027&workspace_id="
            + personal(teacher).rsplit("/", 1)[-1]
        ),
        404,
        "workspace_unavailable",
    )
    params = "?year=2027&month=2&locale=en"
    csv_report = admin.get(PREFIX + path + "/payments/export/csv" + params)
    assert csv_report.status_code == 200
    assert (
        "'=Demo" in csv_report.text
        and "'=Example" in csv_report.text
        and "2000.00" in csv_report.text
    )
    peer_report = peer.get(PREFIX + path + "/payments/export/csv" + params)
    assert peer_report.status_code == 200 and "=Example" not in peer_report.text
    xlsx = admin.get(PREFIX + path + "/payments/export/xlsx" + params)
    sheet = load_workbook(BytesIO(xlsx.content), read_only=True).active
    cells = list(sheet.rows)
    assert cells[1][0].value == "=Demo" and cells[1][0].data_type == "s"
    assert cells[1][3].data_type == "s" and cells[1][6].value == 2000
    totals = call(admin, "GET", path + "/payments?year=2027&month=2")["totals"]
    insights = call(admin, "GET", "/insights?year=2027")[1]
    assert all(insights[key] == totals[key] for key in totals)
    assert insights["active_students"] == 1 and insights["active_groups"] == 1
