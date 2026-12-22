from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.foundation import AuthSession, User


class Accounts:
    def __init__(self, db: Session):
        self.db = db

    def by_email(self, email: str, *, lock: bool = False) -> User | None:
        query = select(User).where(User.email == email)
        return self.db.scalar(query.with_for_update() if lock else query)

    def lock(self, user_id: UUID) -> User | None:
        query = select(User).where(User.id == user_id).with_for_update()
        return self.db.scalar(query.execution_options(populate_existing=True))

    def authenticated(self, digest: str, now: datetime) -> User | None:
        return self.db.scalar(
            select(User)
            .join(AuthSession, AuthSession.user_id == User.id)
            .where(
                AuthSession.token_digest == digest,
                AuthSession.expires_at > now,
                User.active,
            )
        )

    def add(self, record: User | AuthSession):
        self.db.add(record)

    def revoke(self, digest: str):
        self.db.execute(delete(AuthSession).where(AuthSession.token_digest == digest))

    def revoke_all(self, user_id: UUID):
        self.db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))

    def remove_expired(self, now: datetime):
        self.db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
