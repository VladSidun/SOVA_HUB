from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.api.dependencies import DB, CurrentUser
from app.repositories.organizations import Organizations
from app.schemas.organization import (
    NamedInput,
    Page,
    Record,
    RoomInput,
    RoomView,
    SchoolInput,
    Summary,
    TeacherCreate,
    TeacherInput,
    TeacherView,
    WorkspaceOption,
    WorkspaceView,
)
from app.services import organizations as service
from app.services.access import Scope, authorize_workspace, require_admin

router = APIRouter(tags=["organizations"])


def scope_for_request(workspace_id: UUID, db: DB, user: CurrentUser, request: Request):
    return authorize_workspace(db, user, workspace_id, lock=request.method != "GET")


def school_manager(scope: Annotated[Scope, Depends(scope_for_request)]):
    return scope.school_admin()


def room_manager(scope: Annotated[Scope, Depends(scope_for_request)]):
    return scope.room_manager()


def global_admin(user: CurrentUser):
    require_admin(user)
    return user


class Pagination:
    def __init__(
        self,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ):
        self.offset = offset
        self.limit = limit

    def response(self, items):
        return {"items": items[: self.limit], "has_more": len(items) > self.limit}


Paging = Annotated[Pagination, Depends()]
School = Annotated[Scope, Depends(school_manager)]
Rooms = Annotated[Scope, Depends(room_manager)]
WorkspaceScope = Annotated[Scope, Depends(scope_for_request)]
Admin = Annotated[CurrentUser, Depends(global_admin)]


@router.get("/workspaces", response_model=list[WorkspaceOption])
def list_workspaces(db: DB, user: CurrentUser):
    return [
        WorkspaceOption(
            **WorkspaceView.model_validate(workspace).model_dump(), role=role
        )
        for workspace, role in Organizations(db).options(user)
    ]


@router.get("/workspaces/{workspace_id}/summary", response_model=Summary)
def summary(db: DB, scope: WorkspaceScope):
    return Organizations(db).summary(scope.workspace, scope.membership)


@router.get("/schools/summary", response_model=Summary)
def school_summary(db: DB, user: Admin):
    repo = Organizations(db)
    return {"schools": repo.count(repo.for_user(user))}


@router.get("/schools", response_model=Page[WorkspaceView])
def list_schools(db: DB, user: Admin, page: Paging):
    rows = Organizations(db).schools(user, page.offset, page.limit + 1)
    return page.response([school for school, _role in rows])


@router.post("/schools", status_code=201, response_model=WorkspaceView)
def create_school(data: SchoolInput, db: DB, user: Admin):
    return service.create_school(db, user, data)


@router.put("/workspaces/{workspace_id}/school", response_model=WorkspaceView)
def update_school(data: SchoolInput, db: DB, scope: School):
    return service.update_school(db, scope, data)


@router.post("/workspaces/{workspace_id}/school/archive", response_model=WorkspaceView)
def archive_school(db: DB, scope: School):
    return service.update_school(db, scope, None)


@router.get("/workspaces/{workspace_id}/branches", response_model=Page[Record])
def list_branches(db: DB, scope: School, page: Paging):
    return page.response(
        Organizations(db).branches(scope.workspace.id, page.offset, page.limit + 1)
    )


@router.post(
    "/workspaces/{workspace_id}/branches", status_code=201, response_model=Record
)
def create_branch(data: NamedInput, db: DB, scope: School):
    return service.create_branch(db, scope, data.name)


@router.put("/workspaces/{workspace_id}/branches/{branch_id}", response_model=Record)
def update_branch(branch_id: UUID, data: NamedInput, db: DB, scope: School):
    return service.update_branch(db, scope, branch_id, data.name)


@router.post(
    "/workspaces/{workspace_id}/branches/{branch_id}/archive", response_model=Record
)
def archive_branch(branch_id: UUID, db: DB, scope: School):
    return service.update_branch(db, scope, branch_id, None)


@router.get("/workspaces/{workspace_id}/rooms", response_model=Page[RoomView])
def list_rooms(db: DB, scope: Rooms, page: Paging, branch_id: UUID | None = None):
    repo = Organizations(db)
    service.resolve_room_branch(repo, scope, branch_id, active=False)
    return page.response(
        repo.rooms(scope.workspace.id, branch_id, page.offset, page.limit + 1)
    )


@router.post(
    "/workspaces/{workspace_id}/rooms", status_code=201, response_model=RoomView
)
def create_room(data: RoomInput, db: DB, scope: Rooms):
    return service.create_room(db, scope, data)


@router.put("/workspaces/{workspace_id}/rooms/{room_id}", response_model=RoomView)
def update_room(room_id: UUID, data: RoomInput, db: DB, scope: Rooms):
    return service.update_room(db, scope, room_id, data)


@router.post(
    "/workspaces/{workspace_id}/rooms/{room_id}/archive", response_model=RoomView
)
def archive_room(room_id: UUID, db: DB, scope: Rooms):
    return service.update_room(db, scope, room_id, None)


@router.get("/workspaces/{workspace_id}/teachers", response_model=Page[TeacherView])
def list_teachers(db: DB, scope: School, page: Paging):
    repo = Organizations(db)
    records = repo.teachers(scope.workspace.id, page.offset, page.limit + 1)
    assignments = repo.assignments(
        scope.workspace.id, [member.id for member, _ in records]
    )
    return page.response(
        [
            service.teacher_view(member, user, assignments[member.id])
            for member, user in records
        ]
    )


@router.post(
    "/workspaces/{workspace_id}/teachers", status_code=201, response_model=TeacherView
)
def add_teacher(data: TeacherCreate, db: DB, scope: School):
    return service.add_teacher(db, scope, data)


@router.put(
    "/workspaces/{workspace_id}/teachers/{membership_id}", response_model=TeacherView
)
def update_teacher(membership_id: UUID, data: TeacherInput, db: DB, scope: School):
    return service.update_teacher(db, scope, membership_id, data)
