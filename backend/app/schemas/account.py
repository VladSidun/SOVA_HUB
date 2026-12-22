from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.core.validation import Email, Name
from app.models.foundation import Locale, Role

Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
EnteredPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def confirm_password(value: str, info: ValidationInfo) -> str:
    if "password" in info.data and value != info.data["password"]:
        raise PydanticCustomError(
            "password_mismatch",
            "Passwords do not match",
            {"error_code": "password_mismatch"},
        )
    return value


class Signup(InputModel):
    first_name: Name
    last_name: Name
    email: Email
    password: Password
    password_confirmation: Password
    locale: Locale = Locale.UK

    confirm = field_validator("password_confirmation")(confirm_password)


class Login(InputModel):
    email: Email
    password: EnteredPassword


class ProfileUpdate(InputModel):
    first_name: Name
    last_name: Name
    email: Email


class LocaleUpdate(InputModel):
    locale: Locale


class PasswordUpdate(InputModel):
    current_password: EnteredPassword
    password: Password
    password_confirmation: Password

    confirm = field_validator("password_confirmation")(confirm_password)


class AccountView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    first_name: str
    last_name: str
    role: Role
    locale: Locale
