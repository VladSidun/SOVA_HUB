from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import passwords
from app.models.foundation import AuthSession, BranchMembership, Role, User
from app.services.accounts import Accounts

pytestmark = pytest.mark.integration
PASSWORD = token_urlsafe(16)
PREFIX = "/api/v1"


def register(client, email="teacher@example.test", **fields):
    return client.post(
        PREFIX + "/auth/register",
        json={
            "first_name": "Demo",
            "last_name": "Teacher",
            "email": email,
            "password": PASSWORD,
            "password_confirmation": PASSWORD,
            **fields,
        },
    )


def login(client, email, password=PASSWORD):
    return client.post(
        PREFIX + "/auth/login", json={"email": email, "password": password}
    )


def options(client):
    response = client.get(PREFIX + "/workspaces")
    assert response.status_code == 200, response.text
    return response.json()


def directory(client, path):
    response = client.get(PREFIX + path)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def add_admin(database, factory, email="admin@example.test"):
    session, _ = database
    with session() as db:
        db.add(
            User(
                email=email,
                first_name="Demo",
                last_name="Admin",
                role=Role.ADMIN,
                password_hash=passwords.hash(PASSWORD),
            )
        )
        db.commit()
    client = factory()
    assert login(client, email).status_code == 200
    return client


def add_school(admin, name):
    result = admin.post(PREFIX + "/schools", json={"name": name})
    assert result.status_code == 201, result.text
    return result.json()["id"]


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


def test_unexpected_api_error_preserves_public_contract(client_factory, monkeypatch):
    client = client_factory(raise_server_exceptions=False)
    assert register(client).status_code == 201

    def unavailable(*args, **kwargs):
        raise RuntimeError("internal database detail")

    monkeypatch.setattr(Accounts, "authenticated", unavailable)
    response = client.get(PREFIX + "/me")

    assert_error(response, 500, "server_error")
    assert response.json()["error"]["fields"] == {}
    assert "internal database detail" not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_registration_unique_personal_and_verified_login(client_factory):
    first, second = client_factory(), client_factory()
    assert_error(first.get(PREFIX + "/me"), 401, "session_required")
    assert_error(first.get(PREFIX + "/workspaces"), 401, "session_required")
    response = register(first, "Teacher@EXAMPLE.TEST")
    assert response.status_code == 201, response.text
    assert response.json()["email"] == "teacher@example.test"
    assert response.json()["role"] == "TEACHER"
    assert (
        "HttpOnly" in response.headers["set-cookie"]
        and "SameSite=strict" in response.headers["set-cookie"]
    )
    assert response.headers["cache-control"] == "no-store"
    assert_error(register(second, "teacher@example.test"), 409, "email_taken")
    assert register(second, "another@example.test").status_code == 201
    (one,) = options(first)
    (two,) = options(second)
    assert one["kind"] == two["kind"] == "PERSONAL"
    assert one["id"] != two["id"]
    assert_error(
        second.get(f"{PREFIX}/workspaces/{one['id']}/summary"),
        404,
        "workspace_unavailable",
    )
    assert_error(
        login(client_factory(), "teacher@example.test", "incorrect"),
        401,
        "invalid_credentials",
    )
    assert login(client_factory(), " teacher@example.test ").status_code == 200


def test_signup_rejects_admin_and_forged_mutation(client_factory):
    client = client_factory()
    assert_error(register(client, role="ADMIN"), 422, "validation_error")
    assert_error(
        client.post(
            PREFIX + "/auth/login", headers={"Origin": "http://other.test"}, json={}
        ),
        403,
        "csrf_rejected",
    )
    assert_error(
        client.post(PREFIX + "/auth/login", headers={"X-Sova-Request": ""}, json={}),
        403,
        "csrf_rejected",
    )
    assert register(client).status_code == 201
    assert_error(
        client.post(PREFIX + "/schools", json={"name": "Forbidden"}),
        403,
        "permission_denied",
    )


def test_logout_and_expiry_are_server_side(database, client_factory):
    client = client_factory()
    assert register(client).status_code == 201
    token = client.cookies.get("sova_session")
    assert client.post(PREFIX + "/auth/logout").status_code == 204
    assert_error(
        client.get(PREFIX + "/me", headers={"Cookie": f"sova_session={token}"}),
        401,
        "session_required",
    )
    assert login(client, "teacher@example.test").status_code == 200
    session, _ = database
    with session() as db:
        saved = db.scalar(select(AuthSession))
        saved.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert_error(client.get(PREFIX + "/me"), 401, "session_required")


def test_profile_locale_and_password(database, client_factory):
    first, other = client_factory(), client_factory()
    assert register(first).status_code == 201
    assert login(other, "teacher@example.test").status_code == 200
    response = first.patch(
        PREFIX + "/me",
        json={
            "first_name": "Updated",
            "last_name": "Teacher",
            "email": "updated@example.test",
        },
    )
    assert response.json()["first_name"] == "Updated"
    assert (
        first.patch(PREFIX + "/me/locale", json={"locale": "en"}).json()["locale"]
        == "en"
    )
    changed = token_urlsafe(16)
    payload = {
        "current_password": PASSWORD,
        "password": changed,
        "password_confirmation": changed,
    }
    assert_error(
        first.put(PREFIX + "/me/password", json=payload | {"current_password": "bad"}),
        400,
        "wrong_password",
    )
    assert first.put(PREFIX + "/me/password", json=payload).status_code == 204
    for client in (first, other):
        assert_error(client.get(PREFIX + "/me"), 401, "session_required")
    assert_error(login(first, "updated@example.test"), 401, "invalid_credentials")
    assert login(first, "updated@example.test", changed).status_code == 200
    session, _ = database
    with session() as db:
        user = db.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != changed


def test_admin_two_schools_branch_membership_and_isolation(database, client_factory):
    admin = add_admin(database, client_factory)
    outsider = add_admin(database, client_factory, "other-admin@example.test")
    teacher = client_factory()
    assert register(teacher).status_code == 201
    (personal,) = options(teacher)
    first, second = [add_school(admin, name) for name in ("School One", "School Two")]
    paths = [f"/workspaces/{workspace_id}" for workspace_id in (first, second)]
    branch1, branch2 = [directory(admin, path + "/branches")[0]["id"] for path in paths]
    assert {space["id"] for space in options(admin)} == {first, second}
    assert options(outsider) == []
    assert_error(
        outsider.get(PREFIX + paths[0] + "/branches"), 404, "workspace_unavailable"
    )
    assert_error(
        admin.get(f"{PREFIX}/workspaces/{personal['id']}/summary"),
        404,
        "workspace_unavailable",
    )
    membership = {
        "email": "teacher@example.test",
        "branch_ids": [branch1],
        "job_title": "Instructor",
    }
    assert_error(
        admin.post(
            PREFIX + paths[0] + "/teachers", json=membership | {"branch_ids": []}
        ),
        422,
        "branch_required",
    )
    assert_error(
        admin.post(
            PREFIX + paths[0] + "/teachers", json=membership | {"branch_ids": [branch2]}
        ),
        422,
        "branch_unavailable",
    )
    added = admin.post(PREFIX + paths[0] + "/teachers", json=membership)
    assert added.status_code == 201, added.text
    member_id = added.json()["id"]
    second_branch = admin.post(PREFIX + paths[0] + "/branches", json={"name": "Annex"})
    assert second_branch.status_code == 201
    assert_error(
        admin.post(PREFIX + paths[0] + f"/branches/{branch1}/archive"),
        409,
        "branch_has_teachers",
    )
    assert teacher.get(PREFIX + paths[0] + "/summary").json()["branches"] == 1
    assert_error(
        admin.post(PREFIX + paths[0] + "/teachers", json=membership),
        409,
        "teacher_exists",
    )
    assert {space["id"] for space in options(teacher)} == {personal["id"], first}
    assert_error(teacher.get(PREFIX + paths[0] + "/teachers"), 403, "permission_denied")
    assert_error(
        teacher.get(PREFIX + paths[1] + "/summary"), 404, "workspace_unavailable"
    )
    assert_error(
        admin.put(
            PREFIX + paths[1] + f"/teachers/{member_id}", json={"branch_ids": [branch2]}
        ),
        404,
        "teacher_unavailable",
    )
    assert (
        admin.post(
            PREFIX + paths[1] + "/teachers", json=membership | {"branch_ids": [branch2]}
        ).status_code
        == 201
    )
    assert {space["id"] for space in options(teacher)} == {
        personal["id"],
        first,
        second,
    }
    updated = admin.put(
        PREFIX + paths[0] + f"/teachers/{member_id}",
        json={
            "branch_ids": [branch1],
            "active": False,
            "notes": "Synthetic staff note",
        },
    )
    assert (
        updated.status_code == 200 and updated.json()["notes"] == "Synthetic staff note"
    )
    assert {space["id"] for space in options(teacher)} == {personal["id"], second}
    assert_error(
        teacher.get(PREFIX + paths[0] + "/summary"), 404, "workspace_unavailable"
    )
    with database[1].begin_nested(), pytest.raises(IntegrityError):
        with database[0]() as db:
            db.add(
                BranchMembership(
                    workspace_id=first, membership_id=member_id, branch_id=branch2
                )
            )
            db.flush()


def test_location_lifecycle_and_pagination(database, client_factory):
    admin = add_admin(database, client_factory)
    school = add_school(admin, "Location School")
    base = PREFIX + f"/workspaces/{school}"
    branch1 = directory(admin, f"/workspaces/{school}/branches")[0]["id"]
    assert_error(admin.post(base + f"/branches/{branch1}/archive"), 409, "last_branch")
    added_branch = admin.post(base + "/branches", json={"name": "Second Branch"})
    assert added_branch.status_code == 201, added_branch.text
    branch2 = added_branch.json()["id"]
    assert_error(
        admin.post(base + "/branches", json={"name": "second branch"}),
        409,
        "name_taken",
    )
    assert (
        admin.put(
            base + f"/branches/{branch2}", json={"name": "City Branch"}
        ).status_code
        == 200
    )
    assert_error(
        admin.post(
            base + "/rooms", json={"name": "Auditorium", "branch_id": str(uuid4())}
        ),
        404,
        "branch_unavailable",
    )
    room = admin.post(
        base + "/rooms", json={"name": "Auditorium", "branch_id": branch2}
    )
    assert room.status_code == 201, room.text
    room_id = room.json()["id"]
    assert (
        admin.put(
            base + f"/rooms/{room_id}", json={"name": "Hall", "branch_id": branch1}
        ).status_code
        == 200
    )
    assert admin.post(base + f"/rooms/{room_id}/archive").json()["active"] is False
    first_page = admin.get(base + "/branches?limit=1").json()
    second_page = admin.get(base + "/branches?limit=1&offset=1").json()
    assert first_page["has_more"] and not second_page["has_more"]
    assert len(first_page["items"]) == len(second_page["items"]) == 1
    assert admin.post(base + f"/branches/{branch2}/archive").json()["active"] is False
    assert (
        admin.put(base + "/school", json={"name": "Renamed"}).json()["name"]
        == "Renamed"
    )
    assert admin.post(base + "/school/archive").json()["active"] is False
    assert options(admin) == []
    assert directory(admin, "/schools")[0]["active"] is False


def test_personal_rooms_keep_school_data_separate(client_factory):
    teacher = client_factory()
    assert register(teacher).status_code == 201
    (personal,) = options(teacher)
    base = PREFIX + f"/workspaces/{personal['id']}"
    assert teacher.post(base + "/rooms", json={"name": "Study"}).status_code == 201
    assert_error(
        teacher.post(base + "/rooms", json={"name": "study"}), 409, "name_taken"
    )
    assert teacher.get(base + "/summary").json()["rooms"] == 1
