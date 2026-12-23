from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.dependencies import DB
from app.api.organizations import Paging, WorkspaceScope
from app.db.transactions import persist
from app.models.learning import LearningFormat, StudentStatus
from app.schemas.finance import TariffInput
from app.schemas.learning import (
    EnrollmentInput,
    EnrollmentView,
    FormatInput,
    FormatView,
    Level,
    StudentHistory,
    StudentInput,
    StudentView,
    UnitInput,
    UnitView,
)
from app.schemas.organization import Page
from app.services.billing import BillingService
from app.services.learning import LearningService

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["learning"])


def learning_service(db: DB, scope: WorkspaceScope):
    return LearningService(db, scope)


Learning = Annotated[LearningService, Depends(learning_service)]


class StudentFilters(BaseModel):
    q: str = Field(default="", max_length=200)
    status: StudentStatus | Literal["CURRENT", "ALL"] = "CURRENT"
    level: Level | None = None
    teacher_id: UUID | None = None
    branch_id: UUID | None = None
    format_id: UUID | None = None
    unit_id: UUID | None = None
    grouping: Literal["all", "grouped", "individual"] = "all"
    min_age: int | None = Field(default=None, ge=0)
    max_age: int | None = Field(default=None, ge=0)
    sort: Literal["name", "age", "level", "created"] = "name"
    descending: bool = False


class UnitFilters(BaseModel):
    q: str = Field(default="", max_length=200)
    teacher_id: UUID | None = None
    branch_id: UUID | None = None
    format_id: UUID | None = None
    state: Literal["active", "archived", "all"] = "active"
    kind: Literal["all", "pair", "group"] = "all"


class History(BaseModel):
    statuses: list[StudentHistory]
    enrollments: list[EnrollmentView]


class FormatChange(FormatInput):
    tariff: TariffInput | None = None


def save_format(service, data, format_id=None):
    record = service.update_format(
        FormatInput(**data.model_dump(exclude={"tariff"})), format_id, commit=False
    )
    if data.tariff:
        BillingService(service.db, service.scope).save_tariff(
            record.id, data.tariff, commit=False
        )
    persist(service.db)
    return record


@router.get("/learning-options")
def options(service: Learning):
    return service.options()


@router.get("/students", response_model=Page[StudentView])
def list_students(
    service: Learning, page: Paging, filters: Annotated[StudentFilters, Query()]
):
    return service.students(filters, page)


@router.post("/students", status_code=201, response_model=StudentView)
def create_student(data: StudentInput, service: Learning):
    return service.update_student(data)


@router.get("/students/{student_id}", response_model=StudentView)
def get_student(student_id: UUID, service: Learning):
    return service.student(student_id)


@router.put("/students/{student_id}", response_model=StudentView)
def update_student(student_id: UUID, data: StudentInput, service: Learning):
    return service.update_student(data, student_id)


@router.post("/students/{student_id}/status/{status}", response_model=StudentView)
def update_status(student_id: UUID, status: StudentStatus, service: Learning):
    return service.change_status(student_id, status)


@router.delete("/students/{student_id}", status_code=204)
def delete_student(student_id: UUID, service: Learning):
    service.delete_student(student_id)


@router.get("/students/{student_id}/history", response_model=History)
def student_history(student_id: UUID, service: Learning):
    return service.history(student_id)


@router.put("/students/{student_id}/enrollment", response_model=StudentView)
def assign_student(student_id: UUID, data: EnrollmentInput, service: Learning):
    return service.assign(student_id, data)


@router.get("/formats", response_model=Page[FormatView])
def formats(service: Learning, page: Paging):
    query = service.repo.records(LearningFormat).order_by(
        LearningFormat.name, LearningFormat.id
    )
    return page.response(
        service.db.scalars(query.offset(page.offset).limit(page.limit + 1)).all()
    )


@router.post("/formats", status_code=201, response_model=FormatView)
def create_format(data: FormatChange, service: Learning):
    return save_format(service, data)


@router.put("/formats/{format_id}", response_model=FormatView)
def update_format(format_id: UUID, data: FormatChange, service: Learning):
    return save_format(service, data, format_id)


@router.get("/units", response_model=Page[UnitView])
def list_units(
    service: Learning, page: Paging, filters: Annotated[UnitFilters, Query()]
):
    return service.units(filters, page)


@router.post("/units", status_code=201, response_model=UnitView)
def create_unit(data: UnitInput, service: Learning):
    return service.update_unit(data)


@router.put("/units/{unit_id}", response_model=UnitView)
def update_unit(unit_id: UUID, data: UnitInput, service: Learning):
    return service.update_unit(data, unit_id)


@router.get("/units/{unit_id}/members", response_model=list[StudentView])
def unit_members(unit_id: UUID, service: Learning):
    return service.unit_members(unit_id)
