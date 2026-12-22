from datetime import time
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.core.validation import Email, LocalTime, Name, Timezone
from app.models.foundation import Kind, Role
from app.schemas.account import InputModel


class SchoolInput(InputModel):
    name: Name
    timezone: Timezone = "Europe/Kyiv"
    opens_at: LocalTime = time(8)
    closes_at: LocalTime = time(20)

    @model_validator(mode="after")
    def ordered_hours(self) -> Self:
        if self.opens_at >= self.closes_at:
            raise PydanticCustomError(
                "hours_order",
                "Closing must follow opening",
                {"error_code": "hours_order"},
            )
        return self


class NamedInput(InputModel):
    name: Name


class RoomInput(NamedInput):
    branch_id: UUID | None = None


class TeacherInput(InputModel):
    branch_ids: Annotated[set[UUID], Field(max_length=100)]
    job_title: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=120)
    ] = ""
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = (
        ""
    )
    active: bool = True


class TeacherCreate(TeacherInput):
    email: Email


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    active: bool


class WorkspaceView(Record):
    kind: Kind
    timezone: str
    opens_at: time
    closes_at: time


class WorkspaceOption(WorkspaceView):
    role: Role


class RoomView(Record):
    branch_id: UUID | None


class TeacherView(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    email: str
    branch_ids: list[UUID]
    job_title: str
    notes: str
    active: bool


class Summary(BaseModel):
    schools: int | None = None
    branches: int | None = None
    rooms: int | None = None
    teachers: int | None = None


class Page[T](BaseModel):
    items: list[T]
    has_more: bool
