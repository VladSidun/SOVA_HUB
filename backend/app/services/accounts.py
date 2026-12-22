from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import dummy_hash, passwords, token_digest, verifies
from app.db.transactions import persist
from app.models.foundation import (
    AuthSession,
    Kind,
    Role,
    User,
    Workspace,
    WorkspaceMembership,
)
from app.repositories.accounts import Accounts
from app.schemas.account import Login, PasswordUpdate, ProfileUpdate, Signup
from app.services.learning import seed_formats

SESSION_AGE = timedelta(hours=12)


def signup(db: Session, data: Signup, past_token: str | None) -> tuple[User, str]:
    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email,
        password_hash=passwords.hash(data.password),
        locale=data.locale,
        role=Role.TEACHER,
    )
    Accounts(db).add(user)
    persist(db, commit=False)
    workspace = Workspace(
        kind=Kind.PERSONAL,
        name=f"{user.first_name} {user.last_name}"[:120],
        owner_id=user.id,
    )
    db.add(workspace)
    persist(db, commit=False)
    seed_formats(db, workspace.id)
    db.add(
        WorkspaceMembership(
            workspace_id=workspace.id, user_id=user.id, role=Role.TEACHER
        )
    )
    token = issue_session(db, user, past_token)
    persist(db)
    return user, token


def login(db: Session, data: Login, past_token: str | None) -> tuple[User, str]:
    user = Accounts(db).by_email(data.email, lock=True)
    valid = verifies(user.password_hash if user else dummy_hash, data.password)
    if not user or not user.active or not valid:
        raise AppError(401, "invalid_credentials")
    if passwords.check_needs_rehash(user.password_hash):
        user.password_hash = passwords.hash(data.password)
    token = issue_session(db, user, past_token)
    persist(db)
    return user, token


def issue_session(db: Session, user: User, past_token: str | None) -> str:
    repo = Accounts(db)
    now = datetime.now(UTC)
    repo.remove_expired(now)
    if past_token:
        repo.revoke(token_digest(past_token))
    token = token_urlsafe(32)
    repo.add(
        AuthSession(
            token_digest=token_digest(token),
            user_id=user.id,
            expires_at=now + SESSION_AGE,
        )
    )
    return token


def authorize(db: Session, token: str | None) -> User:
    if token and len(token) == 43:
        user = Accounts(db).authenticated(token_digest(token), datetime.now(UTC))
        if user:
            return user
    raise AppError(401, "session_required")


def logout(db: Session, token: str | None):
    if token:
        Accounts(db).revoke(token_digest(token))
        persist(db)


def update_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    user.first_name = data.first_name
    user.last_name = data.last_name
    user.email = data.email
    persist(db)
    return user


def update_password(db: Session, user: User, data: PasswordUpdate):
    repo = Accounts(db)
    locked = repo.lock(user.id)
    if not locked or not locked.active:
        raise AppError(401, "session_required")
    if not verifies(locked.password_hash, data.current_password):
        raise AppError(400, "wrong_password", {"current_password": "wrong_password"})
    locked.password_hash = passwords.hash(data.password)
    repo.revoke_all(locked.id)
    persist(db)
