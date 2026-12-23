from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.learning import WorkspaceRecord, scoped


class TariffVersion(WorkspaceRecord, Base):
    __tablename__ = "tariff_versions"
    __table_args__ = (
        scoped("format_id", "learning_formats"),
        UniqueConstraint("workspace_id", "id", name="uq_tariff_scope"),
        UniqueConstraint(
            "workspace_id", "format_id", "effective_from", name="uq_tariff_date"
        ),
        CheckConstraint("rate > 0", name="tariff_positive"),
        CheckConstraint(
            "billing_mode = 'PER_LESSON' OR "
            "(billing_mode = 'MONTHLY' AND EXTRACT(DAY FROM effective_from) = 1)",
            name="tariff_mode_date",
        ),
    )
    format_id: Mapped[UUID]
    effective_from: Mapped[date]
    billing_mode: Mapped[str] = mapped_column(String(10))
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class MonthlyStatement(WorkspaceRecord, Base):
    __tablename__ = "monthly_statements"
    __table_args__ = (
        scoped("student_id", "students"),
        UniqueConstraint("workspace_id", "id", name="uq_statement_scope"),
        UniqueConstraint(
            "workspace_id", "student_id", "period", name="uq_student_month"
        ),
        CheckConstraint("EXTRACT(DAY FROM period) = 1", name="statement_month_start"),
        Index("ix_statement_period", "workspace_id", "period"),
    )
    student_id: Mapped[UUID]
    period: Mapped[date]


class FinancialEntry(WorkspaceRecord):
    statement_id: Mapped[UUID]
    teacher_id: Mapped[UUID]
    branch_id: Mapped[UUID | None]
    format_id: Mapped[UUID | None]
    unit_id: Mapped[UUID | None]
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


def entry_constraints():
    return (
        scoped("statement_id", "monthly_statements"),
        scoped("teacher_id", "workspace_memberships"),
        scoped("branch_id", "branches"),
        scoped("format_id", "learning_formats"),
        scoped("unit_id", "teaching_units"),
    )


class Charge(FinancialEntry, Base):
    __tablename__ = "charges"
    __table_args__ = (
        *entry_constraints(),
        scoped("tariff_id", "tariff_versions"),
        scoped("occurrence_id", "lesson_occurrences"),
        UniqueConstraint("statement_id", "occurrence_id", name="uq_lesson_charge"),
        UniqueConstraint("workspace_id", "request_id", name="uq_charge_request"),
        Index("ix_charge_statement", "statement_id"),
        Index(
            "uq_monthly_charge",
            "statement_id",
            unique=True,
            postgresql_where=text("kind = 'MONTHLY'"),
        ),
        CheckConstraint(
            "(kind = 'MONTHLY' AND occurrence_id IS NULL AND tariff_id IS NOT NULL AND amount > 0) OR "
            "(kind = 'PER_LESSON' AND occurrence_id IS NOT NULL AND tariff_id IS NOT NULL AND amount > 0) OR "
            "(kind = 'ADJUSTMENT' AND occurrence_id IS NULL AND tariff_id IS NULL AND amount <> 0 "
            "AND length(reason) > 0 AND request_id IS NOT NULL)",
            name="charge_source",
        ),
    )
    kind: Mapped[str] = mapped_column(String(10))
    tariff_id: Mapped[UUID | None]
    occurrence_id: Mapped[UUID | None]
    request_id: Mapped[UUID | None]
    service_on: Mapped[date]
    reason: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(default=True)
    changes: Mapped[list[dict]] = mapped_column(JSONB, default=list)


class Payment(FinancialEntry, Base):
    __tablename__ = "payments"
    __table_args__ = (
        *entry_constraints(),
        scoped("replaces_id", "payments"),
        UniqueConstraint("workspace_id", "id", name="uq_payment_scope"),
        UniqueConstraint("workspace_id", "request_id", name="uq_payment_request"),
        UniqueConstraint("replaces_id", name="uq_payment_replacement"),
        CheckConstraint("amount > 0", name="payment_positive"),
        CheckConstraint(
            "(voided_at IS NULL AND voided_by IS NULL AND void_reason IS NULL) OR "
            "(voided_at IS NOT NULL AND voided_by IS NOT NULL AND length(void_reason) > 0)",
            name="payment_void_details",
        ),
        Index("ix_payment_statement", "statement_id"),
    )
    request_id: Mapped[UUID]
    replaces_id: Mapped[UUID | None]
    paid_on: Mapped[date]
    comment: Mapped[str] = mapped_column(Text)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    void_reason: Mapped[str | None] = mapped_column(Text)
