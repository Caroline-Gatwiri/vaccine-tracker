from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    try:
        row = db.execute(
            text(
                """
                INSERT INTO users (full_name, email, password_hash, role)
                VALUES (:full_name, :email, :hash, 'parent')
                RETURNING user_id, full_name, email, role, facility_id
                """
            ),
            {
                "full_name": data.full_name,
                "email": data.email.lower(),
                "hash": hash_password(data.password),
            },
        ).mappings().one()
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    return dict(row)


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    invalid = HTTPException(status_code=401, detail="Invalid email, password or role")

    user = db.execute(
        text(
            "SELECT user_id, password_hash, role, failed_login_attempts, locked_until "
            "FROM users WHERE email = :email"
        ),
        {"email": data.email.lower()},
    ).mappings().first()

    if user is None:
        verify_password(data.password, DUMMY_HASH)
        raise invalid

    now = datetime.now(timezone.utc)
    if user["locked_until"] is not None and user["locked_until"] > now:
        raise HTTPException(
            status_code=423, detail="Too many failed attempts. Try again later."
        )

    if not verify_password(data.password, user["password_hash"]):
        attempts = user["failed_login_attempts"] + 1
        if attempts >= MAX_FAILED_ATTEMPTS:
            db.execute(
                text(
                    "UPDATE users SET failed_login_attempts = 0, locked_until = :until "
                    "WHERE user_id = :id"
                ),
                {"until": now + timedelta(minutes=LOCK_MINUTES), "id": user["user_id"]},
            )
        else:
            db.execute(
                text("UPDATE users SET failed_login_attempts = :n WHERE user_id = :id"),
                {"n": attempts, "id": user["user_id"]},
            )
        db.commit()
        raise invalid

    if user["role"] != data.role:
        raise invalid

    if user["failed_login_attempts"] or user["locked_until"] is not None:
        db.execute(
            text(
                "UPDATE users SET failed_login_attempts = 0, locked_until = NULL "
                "WHERE user_id = :id"
            ),
            {"id": user["user_id"]},
        )
        db.commit()

    return TokenOut(
        access_token=create_access_token(user["user_id"], user["role"]),
        role=user["role"],
    )


@router.get("/me", response_model=UserOut)
def me(user: dict = Depends(get_current_user)):
    return user
