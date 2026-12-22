from datetime import time
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.core.errors import AppError
from app.core.validation import normalize_email
from app.models.foundation import Kind, Role, User, Workspace, WorkspaceMembership
from app.schemas.account import Signup
from app.schemas.organization import SchoolInput
from app.services.access import check_access, require_admin

SIGNUP = {
    "first_name": "  Demo  ",
    "last_name": " Tester ",
    "email": "  Demo@EXAMPLE.TEST ",
    "password": "example-password",
    "password_confirmation": "example-password",
}


def test_normalize_email():
    assert normalize_email("  Demo@EXAMPLE.TEST ") == "demo@example.test"


def test_signup_trims_identity():
    data = Signup(**SIGNUP)
    assert (data.first_name, data.last_name, data.email, data.locale) == (
        "Demo",
        "Tester",
        "demo@example.test",
        "uk",
    )


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("first_name", " "),
        ("last_name", "x" * 121),
        ("email", "bad-email"),
        ("password", "short"),
        ("password_confirmation", "different-password"),
        ("role", "ADMIN"),
        ("active", False),
        ("locale", "fr"),
    ],
)
def test_signup_rejects_invalid_input(key, value):
    with pytest.raises(ValidationError):
        Signup(**(SIGNUP | {key: value}))


def personal_scope():
    user = User(id=uuid4(), role=Role.TEACHER, active=True)
    workspace = Workspace(id=uuid4(), kind=Kind.PERSONAL, owner_id=user.id, active=True)
    member = WorkspaceMembership(
        workspace_id=workspace.id, user_id=user.id, active=True, role=Role.TEACHER
    )
    return user, workspace, member


def test_owner_manages_personal_rooms():
    scope = check_access(*personal_scope())
    assert scope.room_manager() is scope
    with pytest.raises(AppError, match="permission_denied"):
        scope.school_admin()


@pytest.mark.parametrize(
    ("record", "field", "value"),
    [
        (0, "active", False),
        (0, "role", Role.ADMIN),
        (1, "active", False),
        (1, "owner_id", uuid4()),
        (2, "user_id", uuid4()),
        (2, "workspace_id", uuid4()),
        (2, "active", False),
        (2, "role", Role.ADMIN),
    ],
)
def test_scope_rejects_unauthorized_membership(record, field, value):
    scope_data = personal_scope()
    setattr(scope_data[record], field, value)
    with pytest.raises(AppError, match="workspace_unavailable") as error:
        check_access(*scope_data)
    assert error.value.status == 404


def test_school_teacher_cannot_manage_organization():
    user, workspace, member = personal_scope()
    workspace.kind = Kind.SCHOOL
    scope = check_access(user, workspace, member)
    with pytest.raises(AppError, match="permission_denied"):
        scope.room_manager()
    with pytest.raises(AppError, match="permission_denied"):
        require_admin(user)


def test_school_hours_valid():
    assert SchoolInput(name=" Portfolio School ").opens_at == time(8)


@pytest.mark.parametrize(
    "data",
    [
        {"timezone": "No/SuchZone"},
        {"opens_at": "20:00"},
        {"closes_at": "07:00"},
        {"opens_at": "08:00+03:00"},
        {"opens_at": "08:00:01"},
    ],
)
def test_school_settings_reject_invalid_time(data):
    with pytest.raises(ValidationError):
        SchoolInput(name="Sample School", **data)
