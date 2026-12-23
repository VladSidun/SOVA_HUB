from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.finance import PaymentInput, TariffInput
from app.services.billing_rules import MonthlyStrategy, PerLessonStrategy, totals


@pytest.mark.parametrize(
    ("due", "paid", "missing", "per_lesson", "status", "balance", "surplus"),
    [
        ("2000", "800", False, False, "PARTIAL", "1200", "0"),
        ("2000", "2100", False, False, "PAID", "0", "100"),
        ("2000", "0", False, False, "UNPAID", "2000", "0"),
        ("0", "100", False, False, "ADVANCE", "0", "100"),
        ("0", "100", True, False, "MISSING_TARIFF", "0", "0"),
        ("0", "0", False, True, "NO_CHARGES", "0", "0"),
        ("-20", "0", False, False, "NOT_REQUIRED", "0", "0"),
    ],
)
def test_status_and_balances(due, paid, missing, per_lesson, status, balance, surplus):
    charge = SimpleNamespace(amount=Decimal(due), active=True)
    payment = SimpleNamespace(amount=Decimal(paid), voided_at=None)
    result = totals([charge], [payment], missing, per_lesson)
    assert (result["status"], result["remainder"], result["surplus"]) == (
        status,
        Decimal(balance),
        Decimal(surplus),
    )


@pytest.mark.parametrize(
    ("lesson", "mark", "offset", "valid"),
    [
        ("COMPLETED", "PRESENT", -1, True),
        ("COMPLETED", "LATE", -1, True),
        ("COMPLETED", "ABSENT", -1, False),
        ("COMPLETED", None, -1, False),
        ("COMPLETED", "RESCHEDULED", -1, False),
        ("CANCELLED", "PRESENT", -1, False),
        ("RESCHEDULED", "PRESENT", -1, False),
        ("PLANNED", "PRESENT", -1, False),
        ("COMPLETED", "PRESENT", 1, False),
    ],
)
def test_chargeable_occurrence(lesson, mark, offset, valid):
    now = datetime(2027, 2, 1, tzinfo=UTC)
    event = SimpleNamespace(status=lesson, starts_at=now + timedelta(hours=offset))
    assert PerLessonStrategy.attended(event, mark, now) is valid


def test_monthly_uses_first_active_interval_and_ignores_inactive_month():
    first = datetime(2027, 2, 1, tzinfo=UTC)
    transfer = first + timedelta(days=10)
    resume = transfer + timedelta(hours=1)
    left, right, teacher, branch = (uuid4() for _ in range(4))
    enrollments = [
        SimpleNamespace(
            opened_at=first,
            closed_at=transfer,
            teacher_id=teacher,
            format_id=left,
            unit_id=None,
        ),
        SimpleNamespace(
            opened_at=transfer,
            closed_at=None,
            teacher_id=teacher,
            format_id=right,
            unit_id=None,
        ),
    ]
    paused = SimpleNamespace(
        status="PAUSED", changed_at=first, teacher_id=teacher, branch_id=branch
    )
    active = SimpleNamespace(
        status="ACTIVE", changed_at=resume, teacher_id=teacher, branch_id=branch
    )
    month, end = first.date(), date(2027, 3, 1)
    assert MonthlyStrategy.first_active(enrollments, [paused], month, end, UTC) is None
    placement, day = MonthlyStrategy.first_active(
        enrollments, [paused, active], month, end, UTC
    )
    assert placement.format_id == right and day == resume.date()


@pytest.mark.parametrize("invalid", ["-1", "0", "1.005", "NaN"])
def test_payments_require_positive_cents(invalid):
    with pytest.raises(ValidationError):
        PaymentInput(amount=invalid, paid_on="2027-02-01", request_id=uuid4())


def test_monthly_tariff_starts_on_month_boundary():
    with pytest.raises(ValidationError):
        TariffInput(rate="100.00", billing_mode="MONTHLY", effective_from="2027-02-05")
