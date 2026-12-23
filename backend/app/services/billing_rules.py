from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

ZERO = Decimal("0.00")
ATTENDED = {"PRESENT", "LATE"}
AMOUNT_KEYS = ("expected", "received", "remainder", "surplus")


def months_after(month: date, count: int = 1) -> date:
    year, offset = divmod(month.year * 12 + month.month - 1 + count, 12)
    return date(year, offset + 1, 1)


def month_start(day: date) -> date:
    return day.replace(day=1)


@dataclass(frozen=True)
class Placement:
    teacher_id: UUID
    branch_id: UUID | None
    format_id: UUID | None
    unit_id: UUID | None

    @classmethod
    def from_entry(cls, entry):
        return cls(entry.teacher_id, entry.branch_id, entry.format_id, entry.unit_id)


class MonthlyStrategy:
    @staticmethod
    def first_active(enrollments, history, month, end, zone):
        start_at = datetime.combine(month, time(), zone)
        end_at = datetime.combine(end, time(), zone)
        for index, state in enumerate(history):
            if state.status != "ACTIVE":
                continue
            until = (
                history[index + 1].changed_at if index + 1 < len(history) else end_at
            )
            for enrollment in enrollments:
                start = max(start_at, state.changed_at, enrollment.opened_at)
                stop = min(end_at, until, enrollment.closed_at or end_at)
                if enrollment.teacher_id == state.teacher_id and start < stop:
                    return (
                        Placement(
                            enrollment.teacher_id,
                            state.branch_id,
                            enrollment.format_id,
                            enrollment.unit_id,
                        ),
                        start.astimezone(zone).date(),
                    )
        return None


class PerLessonStrategy:
    @staticmethod
    def attended(event, mark, now):
        return (
            event.status == "COMPLETED" and event.starts_at <= now and mark in ATTENDED
        )


def totals(charges, payments, missing=False, per_lesson=False):
    expected = max(ZERO, sum((entry.amount for entry in charges if entry.active), ZERO))
    received = sum(
        (entry.amount for entry in payments if entry.voided_at is None), ZERO
    )
    remainder = max(ZERO, expected - received)
    surplus = ZERO if missing else max(ZERO, received - expected)
    if missing:
        status = "MISSING_TARIFF"
    elif expected:
        status = "PAID" if not remainder else "PARTIAL" if received else "UNPAID"
    elif received:
        status = "ADVANCE"
    else:
        status = "NO_CHARGES" if per_lesson else "NOT_REQUIRED"
    return dict(
        expected=expected,
        received=received,
        remainder=remainder,
        surplus=surplus,
        status=status,
    )


def aggregate(rows):
    return {
        **{key: sum((row[key] for row in rows), ZERO) for key in AMOUNT_KEYS},
        "debtors": len(
            {
                row["student_id"]
                for row in rows
                if row["remainder"] and row["status"] != "MISSING_TARIFF"
            }
        ),
        "missing": sum(row["status"] == "MISSING_TARIFF" for row in rows),
    }
