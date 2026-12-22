from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.foundation import (
    Branch,
    BranchMembership,
    Kind,
    Role,
    Room,
    User,
    Workspace,
    WorkspaceMembership,
)


class Organizations:
    def __init__(self, db: Session):
        self.db = db

    def access_row(self, workspace_id: UUID, user_id: UUID, *, lock: bool = False):
        query = (
            select(Workspace, WorkspaceMembership)
            .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
            .where(Workspace.id == workspace_id, WorkspaceMembership.user_id == user_id)
        )
        if lock:
            query = query.with_for_update(of=Workspace).execution_options(
                populate_existing=True
            )
        return self.db.execute(query).one_or_none()

    def for_user(self, user: User, *, active_only: bool = True):
        query = (
            select(Workspace, WorkspaceMembership.role)
            .join(WorkspaceMembership)
            .where(WorkspaceMembership.user_id == user.id, WorkspaceMembership.active)
            .where(
                (
                    (Workspace.kind == Kind.PERSONAL)
                    & (Workspace.owner_id == user.id)
                    & (WorkspaceMembership.role == Role.TEACHER)
                    & (user.role == Role.TEACHER)
                )
                | (
                    (Workspace.kind == Kind.SCHOOL)
                    & (WorkspaceMembership.role == user.role)
                )
            )
            .order_by(
                Workspace.kind,
                Workspace.active.desc(),
                func.lower(Workspace.name),
                Workspace.id,
            )
        )
        if active_only:
            query = query.where(Workspace.active)
        else:
            query = query.where(Workspace.kind == Kind.SCHOOL)
        return query

    def options(self, user: User):
        return self.db.execute(self.for_user(user)).all()

    def schools(self, user: User, offset: int, limit: int):
        return self.db.execute(
            self.for_user(user, active_only=False).offset(offset).limit(limit)
        ).all()

    def branch(self, workspace_id: UUID, branch_id: UUID) -> Branch | None:
        return self.db.scalar(
            select(Branch).where(
                Branch.workspace_id == workspace_id,
                Branch.id == branch_id,
            )
        )

    def branches(self, workspace_id: UUID, offset: int, limit: int):
        return self.db.scalars(
            select(Branch)
            .where(Branch.workspace_id == workspace_id)
            .order_by(Branch.active.desc(), func.lower(Branch.name), Branch.id)
            .offset(offset)
            .limit(limit)
        ).all()

    def room(self, workspace_id: UUID, room_id: UUID) -> Room | None:
        return self.db.scalar(
            select(Room).where(Room.workspace_id == workspace_id, Room.id == room_id)
        )

    def rooms(
        self, workspace_id: UUID, branch_id: UUID | None, offset: int, limit: int
    ):
        return self.db.scalars(
            select(Room)
            .where(Room.workspace_id == workspace_id, Room.branch_id == branch_id)
            .order_by(Room.active.desc(), func.lower(Room.name), Room.id)
            .offset(offset)
            .limit(limit)
        ).all()

    def teacher(self, workspace_id: UUID, membership_id: UUID):
        return self.db.execute(
            self.teacher_query(workspace_id).where(
                WorkspaceMembership.id == membership_id,
            )
        ).one_or_none()

    def teachers(self, workspace_id: UUID, offset: int, limit: int):
        query = self.teacher_query(workspace_id).order_by(
            WorkspaceMembership.active.desc(),
            func.lower(User.last_name),
            User.id,
        )
        return self.db.execute(query.offset(offset).limit(limit)).all()

    def teacher_query(self, workspace_id: UUID):
        return (
            select(WorkspaceMembership, User)
            .join(User)
            .where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.role == Role.TEACHER,
                User.role == Role.TEACHER,
            )
        )

    def assignments(
        self, workspace_id: UUID, member_ids: list[UUID]
    ) -> dict[UUID, list[UUID]]:
        result = {member_id: [] for member_id in member_ids}
        rows = self.db.execute(
            select(BranchMembership.membership_id, BranchMembership.branch_id)
            .where(
                BranchMembership.workspace_id == workspace_id,
                BranchMembership.membership_id.in_(member_ids),
            )
            .order_by(BranchMembership.branch_id)
        )
        for member_id, branch_id in rows:
            result[member_id].append(branch_id)
        return result

    def active_branches(self, workspace_id: UUID, ids: set[UUID] | None = None):
        query = select(Branch.id).where(
            Branch.workspace_id == workspace_id, Branch.active
        )
        if ids is not None:
            query = query.where(Branch.id.in_(ids))
        return query

    def has_active_assignment(self, workspace_id: UUID, branch_id: UUID) -> bool:
        return self.db.scalar(
            select(
                select(BranchMembership.branch_id)
                .join(
                    WorkspaceMembership,
                    WorkspaceMembership.id == BranchMembership.membership_id,
                )
                .where(
                    BranchMembership.workspace_id == workspace_id,
                    BranchMembership.branch_id == branch_id,
                    WorkspaceMembership.active,
                )
                .exists()
            )
        )

    def replace_assignments(self, member: WorkspaceMembership, branch_ids: set[UUID]):
        self.db.execute(
            delete(BranchMembership).where(
                BranchMembership.workspace_id == member.workspace_id,
                BranchMembership.membership_id == member.id,
            )
        )
        self.db.add_all(
            [
                BranchMembership(
                    workspace_id=member.workspace_id,
                    membership_id=member.id,
                    branch_id=branch_id,
                )
                for branch_id in branch_ids
            ]
        )

    def summary(self, workspace: Workspace, membership: WorkspaceMembership):
        branches = self.active_branches(workspace.id)
        if workspace.kind == Kind.SCHOOL and membership.role == Role.TEACHER:
            branches = branches.join(
                BranchMembership, BranchMembership.branch_id == Branch.id
            ).where(
                BranchMembership.membership_id == membership.id,
                BranchMembership.workspace_id == workspace.id,
            )
        rooms = select(Room.id).where(Room.workspace_id == workspace.id, Room.active)
        if workspace.kind == Kind.SCHOOL:
            rooms = rooms.where(Room.branch_id.in_(branches))

        result = {"rooms": self.count(rooms)}
        if workspace.kind == Kind.SCHOOL:
            result["branches"] = self.count(branches)
            if membership.role == Role.ADMIN:
                result["teachers"] = self.count(
                    select(WorkspaceMembership.id)
                    .join(User)
                    .where(
                        WorkspaceMembership.workspace_id == workspace.id,
                        WorkspaceMembership.role == Role.TEACHER,
                        WorkspaceMembership.active,
                        User.active,
                    )
                )
        return result

    def count(self, query) -> int:
        return (
            self.db.scalar(
                select(func.count()).select_from(query.order_by(None).subquery())
            )
            or 0
        )
