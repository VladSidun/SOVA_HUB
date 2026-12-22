import re
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

from app.core.validation import Email, Name
from app.models.learning import StudentStatus

Level = Literal["A0", "A1", "A2", "B1", "B2", "C1", "C2"]
BillingMode = Literal["MONTHLY", "PER_LESSON"]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


def normalize_phone(value: str) -> str:
    candidate = re.sub(r"[ .()\-]", "", value)
    if not re.fullmatch(r"\+?[0-9]{7,15}", candidate):
        raise PydanticCustomError(
            "phone", "Invalid phone", {"error_code": "invalid_phone"}
        )
    digits = candidate.removeprefix("+")
    if digits.startswith("00") and not candidate.startswith("+"):
        digits = digits[2:]
        if len(digits) < 7:
            raise PydanticCustomError(
                "phone", "Invalid phone", {"error_code": "invalid_phone"}
            )
    return "+" + digits if candidate.startswith(("+", "00")) else digits


Phone = Annotated[
    str, StringConstraints(max_length=40), AfterValidator(normalize_phone)
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Placement(Input):
    teacher_id: UUID | None = None
    branch_id: UUID | None = None


class StudentInput(Placement):
    first_name: Name
    last_name: Name
    middle_name: ShortText = ""
    birth_date: date
    level: Level | None = None
    education: ShortText = ""
    grade: ShortText = ""
    city: ShortText = ""
    email: Email | None = None
    phone: Phone | None = None
    guardian_phone: Phone | None = None
    profile_notes: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=4000)
    ] = ""
    status: StudentStatus = StudentStatus.ACTIVE


class StudentView(StudentInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    teacher_id: UUID
    age: int
    created_at: datetime
    format_id: UUID | None = None
    unit_id: UUID | None = None
    contact_warning: bool = False


class StudentHistory(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: StudentStatus
    teacher_id: UUID
    branch_id: UUID | None
    changed_at: datetime
    effective_on: date


class FormatInput(Input):
    name: Name
    capacity: Annotated[int, Field(ge=1, le=8)]
    billing_mode: BillingMode
    active: bool = True


class FormatView(FormatInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    preset: str | None


class UnitInput(Placement):
    name: Name
    format_id: UUID
    level: Level | None = None
    active: bool = True


class UnitView(UnitInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    teacher_id: UUID
    capacity: int
    member_count: int


class EnrollmentInput(Input):
    format_id: UUID | None = None
    unit_id: UUID | None = None


class EnrollmentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    teacher_id: UUID
    format_id: UUID
    unit_id: UUID | None
    starts_on: date
    ends_on: date | None
