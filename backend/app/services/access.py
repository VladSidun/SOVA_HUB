from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.foundation import Kind, Role, User, Workspace, WorkspaceMembership
from app.repositories.organizations import Organizations


@dataclass(frozen=True)
class Scope:
    workspace: Workspace
    membership: WorkspaceMembership

    def school_admin(self):
        if self.workspace.kind != Kind.SCHOOL or self.membership.role != Role.ADMIN:
            raise AppError(403, "permission_denied")
        return self

    def room_manager(self):
        if self.workspace.kind == Kind.PERSONAL:
            return self
        return self.school_admin()


def check_access(
    user: User, workspace: Workspace, member: WorkspaceMembership
) -> Scope:
    if (
        not user.active
        or not workspace.active
        or not member.active
        or member.user_id != user.id
        or member.workspace_id != workspace.id
        or member.role != user.role
        or (
            workspace.kind == Kind.PERSONAL
            and (workspace.owner_id != user.id or user.role != Role.TEACHER)
        )
    ):
        raise AppError(404, "workspace_unavailable")
    return Scope(workspace, member)


def authorize_workspace(
    db: Session, user: User, workspace_id: UUID, *, lock: bool = False
) -> Scope:
    row = Organizations(db).access_row(workspace_id, user.id, lock=lock)
    if row is None:
        raise AppError(404, "workspace_unavailable")
    return check_access(user, *row)


def require_admin(user: User):
    if user.role != Role.ADMIN:
        raise AppError(403, "permission_denied")
