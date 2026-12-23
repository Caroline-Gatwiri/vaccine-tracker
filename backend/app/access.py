import secrets
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import log_event
from app.database import get_db
from app.deps import require_role
from app.schedule_service import ScheduleOut, get_schedule

CODE_WINDOW_HOURS = 24          # how long a code stays valid
MAX_ACTIVE_CODES_PER_CHILD = 3  # unrevoked, unexpired codes at one time
MAX_WRONG_CODES = 5             # wrong codes allowed per provider ...
WRONG_CODE_WINDOW_MINUTES = 15  # ... within this many minutes

parent_only = require_role("parent")
provider_only = require_role("provider")

parent_router = APIRouter(tags=["access codes (parent)"])
provider_router = APIRouter(tags=["access (provider)"])


# ---------- shapes ----------
class AccessCodeOut(BaseModel):
    grant_id: int
    code: str
    expires_at: datetime


class AccessGrantOut(BaseModel):
    grant_id: int
    status: str                       # waiting, in_use, expired or revoked
    code: str | None = None           # shown only while waiting for a provider
    expires_at: datetime
    redeemed_at: datetime | None = None
    revoked_at: datetime | None = None
    provider_name: str | None = None
    facility_name: str | None = None


class AccessLogItem(BaseModel):
    log_id: int
    action: str
    detail: str | None = None
    created_at: datetime
    user_name: str | None = None
    user_role: str | None = None
    facility_name: str | None = None


class RedeemIn(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class ChildSummary(BaseModel):
    child_id: int
    name: str
    date_of_birth: date
    sex: str | None = None
    regional_vaccines_enabled: bool


class RedeemOut(BaseModel):
    child: ChildSummary
    access_expires_at: datetime


class ProviderGrantOut(BaseModel):
    child: ChildSummary
    access_expires_at: datetime


class ProviderChildView(BaseModel):
    child: ChildSummary
    access_expires_at: datetime
    schedule: ScheduleOut


CHILD_SUMMARY_SQL = (
    "SELECT child_id, name, date_of_birth, sex, regional_vaccines_enabled "
    "FROM children WHERE child_id = :child_id"
)


def require_own_child(db: Session, child_id: int, parent_id: int) -> None:
    found = db.execute(
        text("SELECT 1 FROM children WHERE child_id = :child_id AND parent_id = :parent_id"),
        {"child_id": child_id, "parent_id": parent_id},
    ).first()
    if found is None:
        # 404, not 403, so a parent cannot discover another parent's children
        raise HTTPException(status_code=404, detail="Child not found")


# ---------- parent ----------
@parent_router.post(
    "/children/{child_id}/access-codes", response_model=AccessCodeOut, status_code=201
)
def create_code(
    child_id: int,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    require_own_child(db, child_id, user["user_id"])

    active = db.execute(
        text(
            "SELECT count(*) FROM access_grants "
            "WHERE child_id = :child_id AND revoked_at IS NULL AND expires_at > now()"
        ),
        {"child_id": child_id},
    ).scalar()
    if active >= MAX_ACTIVE_CODES_PER_CHILD:
        raise HTTPException(
            status_code=409,
            detail="This child already has the maximum number of active codes. Revoke one first.",
        )

    for _ in range(10):
        code = f"{secrets.randbelow(1_000_000):06d}"
        try:
            row = db.execute(
                text(
                    """
                    INSERT INTO access_grants (child_id, created_by, code, expires_at)
                    VALUES (:child_id, :created_by, :code,
                            now() + make_interval(hours => CAST(:hours AS integer)))
                    RETURNING grant_id, code, expires_at
                    """
                ),
                {
                    "child_id": child_id,
                    "created_by": user["user_id"],
                    "code": code,
                    "hours": CODE_WINDOW_HOURS,
                },
            ).mappings().one()
            break
        except IntegrityError:
            # another unrevoked grant already uses this code: try a new one
            db.rollback()
    else:
        raise HTTPException(status_code=503, detail="Could not create a code. Try again.")

    log_event(db, user["user_id"], child_id, "GRANT_CREATED", f"valid for {CODE_WINDOW_HOURS} hours")
    db.commit()
    return dict(row)


@parent_router.get("/children/{child_id}/access-codes", response_model=list[AccessGrantOut])
def list_codes(
    child_id: int,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    require_own_child(db, child_id, user["user_id"])
    rows = db.execute(
        text(
            """
            SELECT g.grant_id,
                   CASE WHEN g.revoked_at IS NOT NULL THEN 'revoked'
                        WHEN g.expires_at <= now() THEN 'expired'
                        WHEN g.provider_id IS NOT NULL THEN 'in_use'
                        ELSE 'waiting' END AS status,
                   CASE WHEN g.revoked_at IS NULL AND g.expires_at > now()
                             AND g.provider_id IS NULL THEN g.code END AS code,
                   g.expires_at, g.redeemed_at, g.revoked_at,
                   u.full_name AS provider_name, f.name AS facility_name
            FROM access_grants g
            LEFT JOIN users u ON u.user_id = g.provider_id
            LEFT JOIN facilities f ON f.facility_id = u.facility_id
            WHERE g.child_id = :child_id
            ORDER BY g.grant_id DESC
            LIMIT 50
            """
        ),
        {"child_id": child_id},
    ).mappings().all()
    return [dict(row) for row in rows]


@parent_router.post("/access-codes/{grant_id}/revoke", status_code=204)
def revoke_code(
    grant_id: int,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    grant = db.execute(
        text(
            "SELECT child_id, revoked_at FROM access_grants "
            "WHERE grant_id = :grant_id AND created_by = :user_id"
        ),
        {"grant_id": grant_id, "user_id": user["user_id"]},
    ).mappings().first()
    if grant is None:
        raise HTTPException(status_code=404, detail="Code not found")
    if grant["revoked_at"] is None:
        db.execute(
            text("UPDATE access_grants SET revoked_at = now() WHERE grant_id = :grant_id"),
            {"grant_id": grant_id},
        )
        log_event(db, user["user_id"], grant["child_id"], "GRANT_REVOKED", None)
        db.commit()
    return Response(status_code=204)


@parent_router.get("/children/{child_id}/access-log", response_model=list[AccessLogItem])
def access_log(
    child_id: int,
    limit: int = Query(100, ge=1, le=200),
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    require_own_child(db, child_id, user["user_id"])
    rows = db.execute(
        text(
            """
            SELECT a.log_id, a.action, a.detail, a.created_at,
                   u.full_name AS user_name, u.role AS user_role, f.name AS facility_name
            FROM audit_log a
            LEFT JOIN users u ON u.user_id = a.user_id
            LEFT JOIN facilities f ON f.facility_id = u.facility_id
            WHERE a.child_id = :child_id
            ORDER BY a.log_id DESC
            LIMIT :limit
            """
        ),
        {"child_id": child_id, "limit": limit},
    ).mappings().all()
    return [dict(row) for row in rows]


# ---------- provider ----------
@provider_router.post("/access/redeem", response_model=RedeemOut)
def redeem_code(
    data: RedeemIn,
    user: dict = Depends(provider_only),
    db: Session = Depends(get_db),
):
    provider_id = user["user_id"]

    recent_failures = db.execute(
        text(
            "SELECT count(*) FROM audit_log "
            "WHERE user_id = :user_id AND action = 'CODE_FAILED' "
            "AND created_at > now() - make_interval(mins => CAST(:minutes AS integer))"
        ),
        {"user_id": provider_id, "minutes": WRONG_CODE_WINDOW_MINUTES},
    ).scalar()
    if recent_failures >= MAX_WRONG_CODES:
        raise HTTPException(status_code=423, detail="Too many wrong codes. Try again later.")

    # First use of a valid code: claim it for this provider (one-time)
    grant = db.execute(
        text(
            """
            UPDATE access_grants SET provider_id = :provider_id, redeemed_at = now()
            WHERE code = :code AND revoked_at IS NULL AND expires_at > now()
              AND provider_id IS NULL
            RETURNING grant_id, child_id, expires_at
            """
        ),
        {"provider_id": provider_id, "code": data.code},
    ).mappings().first()
    newly_redeemed = grant is not None

    if grant is None:
        # The same provider may enter a code they already redeemed (for example on a new phone)
        grant = db.execute(
            text(
                """
                SELECT grant_id, child_id, expires_at FROM access_grants
                WHERE code = :code AND provider_id = :provider_id
                  AND revoked_at IS NULL AND expires_at > now()
                """
            ),
            {"provider_id": provider_id, "code": data.code},
        ).mappings().first()

    if grant is None:
        log_event(db, provider_id, None, "CODE_FAILED", None)
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid or expired code")

    if newly_redeemed:
        facility = db.execute(
            text(
                "SELECT f.name FROM users u JOIN facilities f ON f.facility_id = u.facility_id "
                "WHERE u.user_id = :user_id"
            ),
            {"user_id": provider_id},
        ).scalar()
        log_event(db, provider_id, grant["child_id"], "GRANT_REDEEMED", f"facility: {facility}")

    child = db.execute(text(CHILD_SUMMARY_SQL), {"child_id": grant["child_id"]}).mappings().one()
    db.commit()
    return {"child": dict(child), "access_expires_at": grant["expires_at"]}


@provider_router.get("/provider/grants", response_model=list[ProviderGrantOut])
def my_active_grants(
    user: dict = Depends(provider_only),
    db: Session = Depends(get_db),
):
    """The children this provider currently has access to (no browsing or searching)."""
    rows = db.execute(
        text(
            """
            SELECT c.child_id, c.name, c.date_of_birth, c.sex, c.regional_vaccines_enabled,
                   max(g.expires_at) AS access_expires_at
            FROM access_grants g JOIN children c ON c.child_id = g.child_id
            WHERE g.provider_id = :provider_id AND g.revoked_at IS NULL AND g.expires_at > now()
            GROUP BY c.child_id
            ORDER BY access_expires_at
            """
        ),
        {"provider_id": user["user_id"]},
    ).mappings().all()
    return [
        {
            "child": {k: row[k] for k in (
                "child_id", "name", "date_of_birth", "sex", "regional_vaccines_enabled")},
            "access_expires_at": row["access_expires_at"],
        }
        for row in rows
    ]


@provider_router.get("/provider/children/{child_id}", response_model=ProviderChildView)
def open_child(
    child_id: int,
    user: dict = Depends(provider_only),
    db: Session = Depends(get_db),
):
    grant = db.execute(
        text(
            """
            SELECT expires_at FROM access_grants
            WHERE child_id = :child_id AND provider_id = :provider_id
              AND revoked_at IS NULL AND expires_at > now()
            ORDER BY expires_at DESC LIMIT 1
            """
        ),
        {"child_id": child_id, "provider_id": user["user_id"]},
    ).mappings().first()
    if grant is None:
        # Same answer whether the child exists or not: providers cannot probe for children
        raise HTTPException(status_code=404, detail="Child not found")

    child = db.execute(text(CHILD_SUMMARY_SQL), {"child_id": child_id}).mappings().one()
    schedule = get_schedule(db, child_id)
    log_event(db, user["user_id"], child_id, "RECORD_VIEWED", "schedule and history")
    db.commit()
    return {"child": dict(child), "access_expires_at": grant["expires_at"], "schedule": schedule}

