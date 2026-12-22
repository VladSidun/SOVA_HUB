from datetime import datetime, time
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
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


class Role(StrEnum):
    TEACHER = "TEACHER"
    ADMIN = "ADMIN"


class Kind(StrEnum):
    PERSONAL = "PERSONAL"
    SCHOOL = "SCHOOL"


class Locale(StrEnum):
    UK = "uk"
    EN = "en"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="user_normalized_email"),
        CheckConstraint("role IN ('TEACHER', 'ADMIN')", name="user_role"),
        CheckConstraint("locale IN ('uk', 'en')", name="user_locale"),
        UniqueConstraint("email", name="uq_users_email"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(120))
    last_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    locale: Mapped[str] = mapped_column(String(2), default=Locale.UK)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    token_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint(
            "(kind = 'PERSONAL' AND owner_id IS NOT NULL) OR "
            "(kind = 'SCHOOL' AND owner_id IS NULL)",
            name="workspace_kind_owner",
        ),
        CheckConstraint("opens_at < closes_at", name="workspace_hours_order"),
        UniqueConstraint("owner_id", name="uq_personal_workspace_owner"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    kind: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(120))
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    timezone: Mapped[str] = mapped_column(String(80), default="Europe/Kyiv")
    opens_at: Mapped[time] = mapped_column(default=time(8))
    closes_at: Mapped[time] = mapped_column(default=time(20))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class WorkspaceMembership(Base):
    __tablename__ = "workspace_memberships"
    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id", name="uq_workspace_user"),
        UniqueConstraint("workspace_id", "id", name="uq_workspace_membership_scope"),
        CheckConstraint("role IN ('TEACHER', 'ADMIN')", name="membership_role"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    job_title: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


class Branch(Base):
    __tablename__ = "branches"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_workspace_branch_scope"),
        Index("uq_branch_name", "workspace_id", func.lower(text("name")), unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "branch_id"],
            ["branches.workspace_id", "branches.id"],
            name="fk_room_branch_scope",
        ),
        UniqueConstraint("workspace_id", "id", name="uq_room_scope"),
        Index(
            "uq_room_name",
            "workspace_id",
            "branch_id",
            func.lower(text("name")),
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id"))
    branch_id: Mapped[UUID | None]
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class BranchMembership(Base):
    __tablename__ = "branch_memberships"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "membership_id"],
            ["workspace_memberships.workspace_id", "workspace_memberships.id"],
            name="fk_assignment_membership_scope",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "branch_id"],
            ["branches.workspace_id", "branches.id"],
            name="fk_assignment_branch_scope",
        ),
        Index("ix_assignments_branch", "workspace_id", "branch_id"),
    )

    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    membership_id: Mapped[UUID] = mapped_column(primary_key=True)
    branch_id: Mapped[UUID] = mapped_column(primary_key=True)
