from typing import Annotated

from fastapi import Cookie, Depends, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models.foundation import User
from app.services.accounts import authorize

COOKIE_NAME = "sova_session"
DB = Annotated[Session, Depends(get_db)]
SessionToken = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


def current_user(db: DB, token: SessionToken = None) -> User:
    return authorize(db, token)


CurrentUser = Annotated[User, Depends(current_user)]


def protect_mutations(request: Request):
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    if (
        request.headers.get("origin") not in settings.allowed_origins
        or request.headers.get("x-sova-request") != "1"
    ):
        raise AppError(403, "csrf_rejected")
