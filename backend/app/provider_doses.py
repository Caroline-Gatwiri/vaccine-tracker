from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.audit import log_event
from app.database import get_db
from app.deps import require_role
from app.engine import check_dose_timing, today_in_kenya
from app.schedule_service import ScheduleOut, get_schedule, sync_child_schedule_by_id

router = APIRouter(tags=["provider dose recording"])

provider_only = require_role("provider")

Batch = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class DoseIn(BaseModel):
    record_id: int
    administered_date: date
    batch_number: Batch | None = None
    notes: Notes | None = None


class DoseWarning(BaseModel):
    code: str
    message: str


class DoseCheckOut(BaseModel):
    warnings: list[DoseWarning]


class DoseRecordedOut(BaseModel):
    warnings: list[DoseWarning]
    schedule: ScheduleOut


def evaluate(db: Session, child_id: int, provider_id: int, data: DoseIn) -> tuple[list[dict], dict]:
    """Run every check for recording a dose.

    Returns (warnings, the dose's record details); raises on a hard error.
    """
    # The provider must hold an active grant for this child. Same 404 whether or not the
    # child exists, so providers cannot probe for children.
    grant = db.execute(
        text(
            "SELECT 1 FROM access_grants WHERE child_id = :child_id AND provider_id = :provider_id "
            "AND revoked_at IS NULL AND expires_at > now() LIMIT 1"
        ),
        {"child_id": child_id, "provider_id": provider_id},
    ).first()
    if grant is None:
        raise HTTPException(status_code=404, detail="Child not found")

    record = db.execute(
        text(
            """
            SELECT rec.record_id, rec.status, rec.administered_date, ub.role AS recorded_by_role,
                   r.vaccine_id, r.dose_number, r.due_offset_value, r.due_offset_unit,
                   r.min_interval_days, v.code AS vaccine_code
            FROM vaccination_records rec
            JOIN schedule_rules r ON r.rule_id = rec.rule_id
            JOIN vaccines v ON v.vaccine_id = r.vaccine_id
            LEFT JOIN users ub ON ub.user_id = rec.recorded_by
            WHERE rec.record_id = :record_id AND rec.child_id = :child_id
            """
        ),
        {"record_id": data.record_id, "child_id": child_id},
    ).mappings().first()
    if record is None:
        raise HTTPException(status_code=404, detail="Dose not found for this child")

        # FR12: a provider may confirm or correct a dose the parent reported.
    # A dose already recorded by a provider is not recorded twice.
    if record["status"] == "given" and record["recorded_by_role"] != "parent":
        raise HTTPException(status_code=409, detail="This dose has already been recorded")

    dob = db.execute(
        text("SELECT date_of_birth FROM children WHERE child_id = :child_id"),
        {"child_id": child_id},
    ).scalar()
    if data.administered_date < dob:
        raise HTTPException(status_code=422, detail="Date given cannot be before the date of birth")
    if data.administered_date > today_in_kenya():
        raise HTTPException(status_code=422, detail="Date given cannot be in the future")

    previous = db.execute(
        text(
            """
            SELECT rec.administered_date
            FROM vaccination_records rec JOIN schedule_rules r ON r.rule_id = rec.rule_id
            WHERE rec.child_id = :child_id AND r.vaccine_id = :vaccine_id
              AND r.dose_number < :dose_number
              AND rec.status = 'given' AND rec.administered_date IS NOT NULL
            ORDER BY r.dose_number DESC LIMIT 1
            """
        ),
        {
            "child_id": child_id,
            "vaccine_id": record["vaccine_id"],
            "dose_number": record["dose_number"],
        },
    ).scalar()

    warnings = check_dose_timing(
        dob,
        data.administered_date,
        record["due_offset_value"],
        record["due_offset_unit"],
        record["min_interval_days"],
        previous,
    )
    return warnings, dict(record)


@router.post("/provider/children/{child_id}/doses/check", response_model=DoseCheckOut)
def check_dose(
    child_id: int,
    data: DoseIn,
    user: dict = Depends(provider_only),
    db: Session = Depends(get_db),
):
    """Preview the warnings for a dose without recording anything."""
    warnings, _ = evaluate(db, child_id, user["user_id"], data)
    return {"warnings": warnings}


@router.post("/provider/children/{child_id}/doses", response_model=DoseRecordedOut)
def record_dose(
    child_id: int,
    data: DoseIn,
    user: dict = Depends(provider_only),
    db: Session = Depends(get_db),
):
    """Record an administered dose, labelled provider-recorded (FR11).

    Warnings are returned but never block the recording: the health worker decides.
    """
    warnings, record = evaluate(db, child_id, user["user_id"], data)

    db.execute(
        text(
            """
            UPDATE vaccination_records
            SET status = 'given', administered_date = :given_on, recorded_by = :provider_id,
                facility_id = :facility_id, batch_number = :batch, notes = :notes
            WHERE record_id = :record_id
            """
        ),
        {
            "given_on": data.administered_date,
            "provider_id": user["user_id"],
            "facility_id": user["facility_id"],
            "batch": data.batch_number,
            "notes": data.notes,
            "record_id": data.record_id,
        },
    )
    detail = f"{record['vaccine_code']} dose {record['dose_number']} on {data.administered_date.isoformat()}"
        if record["status"] == "given":     # the parent had reported this dose
        if record["administered_date"] == data.administered_date:
            detail += "; confirmed the parent's report"
        else:
            detail += f"; parent had reported {record['administered_date'].isoformat()}"
    if warnings:
        detail += f"; {len(warnings)} warning(s)"
    log_event(db, user["user_id"], child_id, "DOSE_RECORDED", detail)
    sync_child_schedule_by_id(db, child_id)
    db.commit()
    return {"warnings": warnings, "schedule": get_schedule(db, child_id)}
