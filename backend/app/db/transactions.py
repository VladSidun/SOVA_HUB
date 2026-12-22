from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError

CONFLICTS = {
    "uq_users_email": ("email_taken", "email"),
    "uq_workspace_user": ("teacher_exists", "email"),
    "uq_branch_name": ("name_taken", "name"),
    "uq_room_name": ("name_taken", "name"),
}


def persist(db: Session, *, commit: bool = True):
    try:
        if commit:
            db.commit()
        else:
            db.flush()
    except IntegrityError as error:
        db.rollback()
        conflict = CONFLICTS.get(
            getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        )
        if not conflict:
            raise
        code, field = conflict
        raise AppError(409, code, {field: code}) from error
