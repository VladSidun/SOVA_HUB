from datetime import date, datetime, time
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, SMALLINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.learning import WorkspaceRecord, scoped


class LessonStatus(StrEnum):
    PLANNED = "PLANNED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    RESCHEDULED = "RESCHEDULED"


class AttendanceStatus(StrEnum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    LATE = "LATE"
    RESCHEDULED = "RESCHEDULED"
    NOT_MARKED = "NOT_MARKED"


class LessonFields:
    teacher_id: Mapped[UUID]
    student_id: Mapped[UUID | None]
    unit_id: Mapped[UUID | None]
    branch_id: Mapped[UUID | None]
    room_id: Mapped[UUID | None]
    title: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(7))
    online_url: Mapped[str | None] = mapped_column(String(2048))
    description: Mapped[str] = mapped_column(Text)


def lesson_constraints():
    return (
        scoped("teacher_id", "workspace_memberships"),
        scoped("student_id", "students"),
        scoped("unit_id", "teaching_units"),
        scoped("branch_id", "branches"),
        scoped("room_id", "rooms"),
    )


class LessonSeries(WorkspaceRecord, LessonFields, Base):
    __tablename__ = "lesson_series"
    __table_args__ = (
        *lesson_constraints(),
        UniqueConstraint("workspace_id", "id", name="uq_series_scope"),
        Index("ix_series_period", "workspace_id", "starts_on", "ends_on"),
    )

    lineage_id: Mapped[UUID]
    timezone: Mapped[str] = mapped_column(String(80))
    starts_on: Mapped[date]
    ends_on: Mapped[date | None]
    start_time: Mapped[time]
    end_time: Mapped[time]
    weekdays: Mapped[list[int]] = mapped_column(ARRAY(SMALLINT))


class LessonOccurrence(WorkspaceRecord, LessonFields, Base):
    __tablename__ = "lesson_occurrences"
    __table_args__ = (
        *lesson_constraints(),
        scoped("series_id", "lesson_series"),
        UniqueConstraint("workspace_id", "id", name="uq_occurrence_scope"),
        UniqueConstraint(
            "workspace_id",
            "lineage_id",
            "recurrence_date",
            name="uq_occurrence_recurrence",
        ),
        CheckConstraint("starts_at < ends_at", name="occurrence_time_order"),
        CheckConstraint(
            "status IN ('PLANNED','COMPLETED','CANCELLED','RESCHEDULED')",
            name="occurrence_status",
        ),
        Index("ix_occurrence_period", "workspace_id", "starts_at", "ends_at"),
    )

    series_id: Mapped[UUID | None]
    lineage_id: Mapped[UUID | None]
    recurrence_date: Mapped[date | None]
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    original_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    original_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(12), default=LessonStatus.PLANNED)
    exception: Mapped[bool] = mapped_column(default=False)
    topic: Mapped[str] = mapped_column(String(120), default="")


class LessonParticipant(WorkspaceRecord, Base):
    __tablename__ = "lesson_participants"
    __table_args__ = (
        scoped("occurrence_id", "lesson_occurrences", ondelete="CASCADE"),
        scoped("student_id", "students"),
        ForeignKeyConstraint(
            ["workspace_id", "student_id", "enrollment_id"],
            ["enrollments.workspace_id", "enrollments.student_id", "enrollments.id"],
        ),
        UniqueConstraint("workspace_id", "id", name="uq_participant_scope"),
        UniqueConstraint(
            "workspace_id", "occurrence_id", "student_id", name="uq_lesson_participant"
        ),
        Index("ix_participant_student", "workspace_id", "student_id"),
    )

    occurrence_id: Mapped[UUID]
    student_id: Mapped[UUID]
    enrollment_id: Mapped[UUID | None]
    name: Mapped[str] = mapped_column(String(360))


class Attendance(WorkspaceRecord, Base):
    __tablename__ = "attendance"
    __table_args__ = (
        scoped("participant_id", "lesson_participants", ondelete="CASCADE"),
        UniqueConstraint(
            "workspace_id", "participant_id", name="uq_attendance_participant"
        ),
        CheckConstraint(
            "status IN ('PRESENT','ABSENT','LATE','RESCHEDULED')",
            name="attendance_status",
        ),
    )

    participant_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(String(12))


class LessonNote(WorkspaceRecord, Base):
    __tablename__ = "lesson_notes"
    __table_args__ = (
        scoped("occurrence_id", "lesson_occurrences", ondelete="CASCADE"),
        scoped("participant_id", "lesson_participants", ondelete="CASCADE"),
        Index("ix_lesson_notes_occurrence", "occurrence_id"),
    )

    occurrence_id: Mapped[UUID]
    participant_id: Mapped[UUID | None]
    body: Mapped[str] = mapped_column(Text)
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
