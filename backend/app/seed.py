import argparse

from pydantic import SecretStr, ValidationError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import passwords
from app.db.session import SessionLocal
from app.db.transactions import persist
from app.models.foundation import Locale, Role, User
from app.repositories.accounts import Accounts
from app.schemas.account import Signup


def create_admin(db: Session, data: Signup) -> User:
    user = User(
        email=data.email,
        first_name=data.first_name,
        last_name=data.last_name,
        role=Role.ADMIN,
        locale=Locale.UK,
        password_hash=passwords.hash(data.password),
    )
    Accounts(db).add(user)
    persist(db)
    return user


def seed_admin():
    password = SecretStr(settings.sova_admin_password).get_secret_value()
    try:
        data = Signup(
            first_name=settings.sova_admin_first_name,
            last_name=settings.sova_admin_last_name,
            email=settings.sova_admin_email,
            password=password,
            password_confirmation=password,
        )
    except ValidationError:
        raise SystemExit(
            "Set a valid SOVA_ADMIN_EMAIL and an SOVA_ADMIN_PASSWORD of 8–128 characters."
        )
    with SessionLocal() as db:
        existing = Accounts(db).by_email(data.email)
        if existing:
            if existing.role != Role.ADMIN:
                raise SystemExit(
                    "This email belongs to a teacher. Choose a separate admin address."
                )
            print("Administrator already exists.")
            return
        create_admin(db, data)
    print("Administrator created.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Create the locally configured administrator."
    )
    parser.parse_args()
    seed_admin()
