from fastapi import APIRouter, Response

from app.api.dependencies import COOKIE_NAME, DB, CurrentUser, SessionToken
from app.db.transactions import persist
from app.schemas.account import (
    AccountView,
    LocaleUpdate,
    Login,
    PasswordUpdate,
    ProfileUpdate,
    Signup,
)
from app.services import accounts

router = APIRouter(tags=["accounts"])


def set_session(response: Response, token: str):
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="strict",
        path="/api/v1",
        max_age=int(accounts.SESSION_AGE.total_seconds()),
    )


def clear_session(response: Response):
    response.delete_cookie(
        COOKIE_NAME, path="/api/v1", httponly=True, samesite="strict"
    )


@router.post("/auth/register", status_code=201, response_model=AccountView)
def register(data: Signup, db: DB, response: Response, token: SessionToken = None):
    user, new_token = accounts.signup(db, data, token)
    set_session(response, new_token)
    return user


@router.post("/auth/login", response_model=AccountView)
def login(data: Login, db: DB, response: Response, token: SessionToken = None):
    user, new_token = accounts.login(db, data, token)
    set_session(response, new_token)
    return user


@router.post("/auth/logout", status_code=204)
def logout(db: DB, response: Response, token: SessionToken = None):
    accounts.logout(db, token)
    clear_session(response)


@router.get("/me", response_model=AccountView)
def me(user: CurrentUser):
    return user


@router.patch("/me", response_model=AccountView)
def update_me(data: ProfileUpdate, db: DB, user: CurrentUser):
    return accounts.update_profile(db, user, data)


@router.patch("/me/locale", response_model=AccountView)
def update_locale(data: LocaleUpdate, db: DB, user: CurrentUser):
    user.locale = data.locale
    persist(db)
    return user


@router.put("/me/password", status_code=204)
def update_password(
    data: PasswordUpdate, db: DB, user: CurrentUser, response: Response
):
    accounts.update_password(db, user, data)
    clear_session(response)
