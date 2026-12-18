from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import LOCK_MINUTES, MAX_FAILED_ATTEMPTS
from app.database import get_db
from app.deps import get_current_user, require_role
from app.security import hash_password, verify_password

router = APIRouter(prefix="/account", tags=["account"])


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class DeleteAccountIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


def check_password(db: Session, user_id: int, password: str) -> None:
    """Confirm the user's password before a sensitive action.

    A wrong password counts towards the same lockout as a failed login, so a
    stolen token cannot be used to guess the password.
    """
    row = db.execute(
        text(
            "SELECT password_hash, failed_login_attempts, locked_until "
            "FROM users WHERE user_id = :id"
        ),
        {"id": user_id},
    ).mappings().one()

    now = datetime.now(timezone.utc)
    if row["locked_until"] is not None and row["locked_until"] > now:
        raise HTTPException(
            status_code=423, detail="Too many failed attempts. Try again later."
        )

    if verify_password(password, row["password_hash"]):
        if row["failed_login_attempts"]:
            db.execute(
                text("UPDATE users SET failed_login_attempts = 0 WHERE user_id = :id"),
                {"id": user_id},
            )
        return

    attempts = row["failed_login_attempts"] + 1
    if attempts >= MAX_FAILED_ATTEMPTS:
        db.execute(
            text(
                "UPDATE users SET failed_login_attempts = 0, locked_until = :until "
                "WHERE user_id = :id"
            ),
            {"until": now + timedelta(minutes=LOCK_MINUTES), "id": user_id},
        )
    else:
        db.execute(
            text("UPDATE users SET failed_login_attempts = :n WHERE user_id = :id"),
            {"n": attempts, "id": user_id},
        )
    db.commit()
    raise HTTPException(status_code=400, detail="Password is incorrect")


@router.post("/change-password", status_code=204)
def change_password(
    data: ChangePasswordIn,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_password(db, user["user_id"], data.current_password)
    if data.new_password == data.current_password:
        raise HTTPException(
            status_code=400, detail="New password must be different from the current one"
        )
    db.execute(
        text("UPDATE users SET password_hash = :hash WHERE user_id = :id"),
        {"hash": hash_password(data.new_password), "id": user["user_id"]},
    )
    db.commit()
    return Response(status_code=204)


@router.post("/delete", status_code=204)
def delete_account(
    data: DeleteAccountIn,
    user: dict = Depends(require_role("parent")),
    db: Session = Depends(get_db),
):
    """Delete the parent's account and everything under it (FR17).

    The database removes the children, their vaccination records and their
    access grants. Audit log rows are kept, with the user and child emptied.
    """
    check_password(db, user["user_id"], data.password)
    db.execute(text("DELETE FROM users WHERE user_id = :id"), {"id": user["user_id"]})
    db.commit()
    return Response(status_code=204)
