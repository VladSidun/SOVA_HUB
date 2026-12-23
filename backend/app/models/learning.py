from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class StudentStatus(StrEnum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    ARCHIVED = "ARCHIVED"


def scoped(column, table, **kwargs):
    return ForeignKeyConstraint(
        ["workspace_id", column], [f"{table}.workspace_id", f"{table}.id"], **kwargs
    )


class WorkspaceRecord:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)


class Student(WorkspaceRecord, Base):
    __tablename__ = "students"
    __table_args__ = (
        scoped("teacher_id", "workspace_memberships"),
        scoped("branch_id", "branches"),
        UniqueConstraint("workspace_id", "id", name="uq_student_scope"),
        UniqueConstraint(
            "workspace_id", "name_key", "birth_date", name="uq_student_identity"
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'PAUSED', 'ARCHIVED')", name="student_status"
        ),
        Index("ix_student_teacher", "workspace_id", "teacher_id"),
    )

    teacher_id: Mapped[UUID]
    branch_id: Mapped[UUID | None]
    first_name: Mapped[str] = mapped_column(String(120))
    last_name: Mapped[str] = mapped_column(String(120))
    middle_name: Mapped[str] = mapped_column(String(120))
    name_key: Mapped[str] = mapped_column(String(1100))
    birth_date: Mapped[date]
    level: Mapped[str | None] = mapped_column(String(2))
    education: Mapped[str] = mapped_column(String(120))
    grade: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(16))
    guardian_phone: Mapped[str | None] = mapped_column(String(16))
    profile_notes: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class StudentStatusHistory(WorkspaceRecord, Base):
    __tablename__ = "student_status_history"
    __table_args__ = (
        scoped("student_id", "students", ondelete="CASCADE"),
        scoped("teacher_id", "workspace_memberships"),
        scoped("branch_id", "branches"),
        Index("ix_student_history_date", "student_id", "changed_at"),
    )

    student_id: Mapped[UUID]
    teacher_id: Mapped[UUID]
    branch_id: Mapped[UUID | None]
    status: Mapped[str] = mapped_column(String(8))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    effective_on: Mapped[date]


class LearningFormat(WorkspaceRecord, Base):
    __tablename__ = "learning_formats"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_format_scope"),
        UniqueConstraint("workspace_id", "preset", name="uq_format_preset"),
        Index("uq_format_name", "workspace_id", func.lower(text("name")), unique=True),
        CheckConstraint("capacity BETWEEN 1 AND 8", name="format_capacity"),
        CheckConstraint(
            "billing_mode IN ('MONTHLY', 'PER_LESSON')", name="format_billing_mode"
        ),
    )

    name: Mapped[str] = mapped_column(String(120))
    preset: Mapped[str | None] = mapped_column(String(12))
    capacity: Mapped[int]
    billing_mode: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(default=True)


class TeachingUnit(WorkspaceRecord, Base):
    __tablename__ = "teaching_units"
    __table_args__ = (
        scoped("format_id", "learning_formats"),
        scoped("teacher_id", "workspace_memberships"),
        scoped("branch_id", "branches"),
        UniqueConstraint("workspace_id", "id", name="uq_unit_scope"),
        Index("ix_unit_teacher", "workspace_id", "teacher_id"),
    )

    name: Mapped[str] = mapped_column(String(120))
    format_id: Mapped[UUID]
    teacher_id: Mapped[UUID]
    branch_id: Mapped[UUID | None]
    level: Mapped[str | None] = mapped_column(String(2))
    active: Mapped[bool] = mapped_column(default=True)


class Enrollment(WorkspaceRecord, Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        scoped("student_id", "students"),
        scoped("format_id", "learning_formats"),
        scoped("teacher_id", "workspace_memberships"),
        scoped("unit_id", "teaching_units"),
        UniqueConstraint(
            "workspace_id", "student_id", "id", name="uq_enrollment_student_scope"
        ),
        CheckConstraint(
            "ends_on IS NULL OR ends_on >= starts_on", name="enrollment_period"
        ),
        CheckConstraint(
            "(ends_on IS NULL AND closed_at IS NULL) OR "
            "(ends_on IS NOT NULL AND closed_at IS NOT NULL AND closed_at >= opened_at)",
            name="enrollment_timestamp_period",
        ),
        Index(
            "uq_open_enrollment",
            "workspace_id",
            "student_id",
            unique=True,
            postgresql_where=text("ends_on IS NULL"),
        ),
        Index("ix_enrollment_student_period", "student_id", "starts_on", "ends_on"),
        Index("ix_enrollment_unit_period", "unit_id", "starts_on", "ends_on"),
    )

    student_id: Mapped[UUID]
    teacher_id: Mapped[UUID]
    format_id: Mapped[UUID]
    unit_id: Mapped[UUID | None]
    starts_on: Mapped[date]
    ends_on: Mapped[date | None]
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
