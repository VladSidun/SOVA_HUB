from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.transactions import persist
from app.models.foundation import (
    Branch,
    Kind,
    Locale,
    Role,
    Room,
    User,
    Workspace,
    WorkspaceMembership,
)
from app.repositories.accounts import Accounts
from app.repositories.organizations import Organizations
from app.schemas.organization import (
    RoomInput,
    SchoolInput,
    TeacherCreate,
    TeacherInput,
    TeacherView,
)
from app.services.access import Scope
from app.services.learning import seed_formats


def create_school(db: Session, admin: User, data: SchoolInput) -> Workspace:
    school = Workspace(kind=Kind.SCHOOL, **data.model_dump())
    db.add(school)
    persist(db, commit=False)
    seed_formats(db, school.id)
    db.add_all(
        [
            WorkspaceMembership(
                workspace_id=school.id, user_id=admin.id, role=Role.ADMIN
            ),
            Branch(
                workspace_id=school.id,
                name="Основна філія" if admin.locale == Locale.UK else "Main branch",
            ),
        ]
    )
    persist(db)
    return school


def update_school(db: Session, scope: Scope, data: SchoolInput | None):
    school = scope.workspace
    if data is None:
        school.active = False
    else:
        school.name = data.name
        school.timezone = data.timezone
        school.opens_at = data.opens_at
        school.closes_at = data.closes_at
    persist(db)
    return school


def get_branch(repo: Organizations, scope: Scope, branch_id: UUID) -> Branch:
    branch = repo.branch(scope.workspace.id, branch_id)
    if not branch:
        raise AppError(404, "branch_unavailable")
    return branch


def create_branch(db: Session, scope: Scope, name: str):
    branch = Branch(workspace_id=scope.workspace.id, name=name)
    db.add(branch)
    persist(db)
    return branch


def update_branch(db: Session, scope: Scope, branch_id: UUID, name: str | None):
    repo = Organizations(db)
    branch = get_branch(repo, scope, branch_id)
    if not branch.active:
        raise AppError(409, "branch_archived")
    if name is None:
        if repo.count(repo.active_branches(scope.workspace.id)) <= 1:
            raise AppError(409, "last_branch")
        if repo.has_active_assignment(scope.workspace.id, branch.id):
            raise AppError(409, "branch_has_teachers")
        branch.active = False
    else:
        branch.name = name
    persist(db)
    return branch


def resolve_room_branch(
    repo: Organizations, scope: Scope, branch_id: UUID | None, *, active: bool
):
    if scope.workspace.kind == Kind.PERSONAL:
        if branch_id is not None:
            raise AppError(
                422, "branch_unavailable", {"branch_id": "branch_unavailable"}
            )
        return
    if branch_id is None:
        raise AppError(422, "branch_required", {"branch_id": "branch_required"})
    if active and not get_branch(repo, scope, branch_id).active:
        raise AppError(409, "branch_archived")
    if not active:
        get_branch(repo, scope, branch_id)


def create_room(db: Session, scope: Scope, data: RoomInput):
    resolve_room_branch(Organizations(db), scope, data.branch_id, active=True)
    room = Room(workspace_id=scope.workspace.id, **data.model_dump())
    db.add(room)
    persist(db)
    return room


def update_room(db: Session, scope: Scope, room_id: UUID, data: RoomInput | None):
    repo = Organizations(db)
    room = repo.room(scope.workspace.id, room_id)
    if not room:
        raise AppError(404, "room_unavailable")
    if not room.active:
        raise AppError(409, "room_archived")
    if data is None:
        resolve_room_branch(repo, scope, room.branch_id, active=True)
        room.active = False
    else:
        resolve_room_branch(repo, scope, room.branch_id, active=True)
        resolve_room_branch(repo, scope, data.branch_id, active=True)
        room.name = data.name
        room.branch_id = data.branch_id
    persist(db)
    return room


def teacher_view(
    member: WorkspaceMembership, user: User, branch_ids: list[UUID]
) -> TeacherView:
    return TeacherView(
        id=member.id,
        first_name=user.first_name,
        last_name=user.last_name,
        email=user.email,
        job_title=member.job_title,
        notes=member.notes,
        active=member.active,
        branch_ids=branch_ids,
    )


def validate_assignment(
    repo: Organizations, scope: Scope, data: TeacherInput, previous: set[UUID]
):
    if data.active and not data.branch_ids:
        raise AppError(422, "branch_required", {"branch_ids": "branch_required"})
    required_active = data.branch_ids if data.active else data.branch_ids - previous
    valid = set(
        repo.db.scalars(repo.active_branches(scope.workspace.id, required_active))
    )
    if required_active != valid:
        raise AppError(422, "branch_unavailable", {"branch_ids": "branch_unavailable"})


def add_teacher(db: Session, scope: Scope, data: TeacherCreate) -> TeacherView:
    teacher = Accounts(db).by_email(data.email)
    if not teacher or teacher.role != Role.TEACHER or not teacher.active:
        raise AppError(404, "teacher_unavailable", {"email": "teacher_unavailable"})
    repo = Organizations(db)
    validate_assignment(repo, scope, data, set())
    member = WorkspaceMembership(
        workspace_id=scope.workspace.id, user_id=teacher.id, role=Role.TEACHER
    )
    db.add(member)
    persist(db, commit=False)
    return save_teacher(repo, member, teacher, data)


def update_teacher(
    db: Session, scope: Scope, membership_id: UUID, data: TeacherInput
) -> TeacherView:
    repo = Organizations(db)
    row = repo.teacher(scope.workspace.id, membership_id)
    if row is None:
        raise AppError(404, "teacher_unavailable")
    member, teacher = row
    previous = set(repo.assignments(scope.workspace.id, [membership_id])[membership_id])
    validate_assignment(repo, scope, data, previous)
    return save_teacher(repo, member, teacher, data)


def save_teacher(
    repo: Organizations, member: WorkspaceMembership, teacher: User, data: TeacherInput
):
    member.active = data.active
    member.job_title = data.job_title
    member.notes = data.notes
    repo.replace_assignments(member, data.branch_ids)
    persist(repo.db)
    return teacher_view(member, teacher, sorted(data.branch_ids))
