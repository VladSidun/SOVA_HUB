from datetime import time
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BeforeValidator, StringConstraints
from pydantic_core import PydanticCustomError


def normalize_email(value: str) -> str:
    try:
        email = validate_email(
            value.strip(),
            check_deliverability=False,
            test_environment=True,
            allow_smtputf8=False,
        ).normalized.lower()
    except EmailNotValidError as error:
        raise PydanticCustomError(
            "email", "Invalid email", {"error_code": "invalid_email"}
        ) from error
    if len(email) > 254:
        raise PydanticCustomError(
            "email", "Invalid email", {"error_code": "invalid_email"}
        )
    return email


def check_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise PydanticCustomError(
            "timezone", "Invalid timezone", {"error_code": "invalid_timezone"}
        ) from error
    return value


def check_local_time(value: time) -> time:
    if value.tzinfo is not None or value.second or value.microsecond:
        raise PydanticCustomError(
            "time", "Use local hours and minutes", {"error_code": "invalid_time"}
        )
    return value


def strip_value(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


Email = Annotated[
    str, StringConstraints(max_length=320), AfterValidator(normalize_email)
]
Name = Annotated[
    str, BeforeValidator(strip_value), StringConstraints(min_length=1, max_length=120)
]
Timezone = Annotated[
    str, StringConstraints(min_length=1, max_length=80), AfterValidator(check_timezone)
]
LocalTime = Annotated[time, AfterValidator(check_local_time)]
