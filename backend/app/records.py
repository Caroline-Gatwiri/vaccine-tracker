from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.children import not_found
from app.database import get_db
from app.deps import require_role
from app.engine import today_in_kenya
from app.schedule_service import ScheduleOut, get_schedule, sync_child_schedule_by_id

router = APIRouter(tags=["history"])

parent_only = require_role("parent")


class HistoryItem(BaseModel):
    record_id: int
    state: Literal["given", "not_given", "not_sure"]
    administered_date: date | None = None

    @model_validator(mode="after")
    def date_matches_state(self):
        if self.state == "given" and self.administered_date is None:
            raise ValueError("administered_date is required when state is given")
        if self.state != "given" and self.administered_date is not None:
            raise ValueError("administered_date is only allowed when state is given")
        return self


class HistoryIn(BaseModel):
    items: list[HistoryItem] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def no_duplicates(self):
        ids = [item.record_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("Each record_id may appear only once")
        return self


class RecordIn(BaseModel):
    state: Literal["given", "undo"]
    administered_date: date | None = None

    @model_validator(mode="after")
    def date_matches_state(self):
        if self.state == "given" and self.administered_date is None:
            raise ValueError("administered_date is required when state is given")
        if self.state == "undo" and self.administered_date is not None:
            raise ValueError("administered_date is not allowed when undoing")
        return self


def check_given_date(given_on: date, dob: date, today: date) -> None:
    if given_on < dob:
        raise HTTPException(status_code=422, detail="Date given cannot be before the date of birth")
    if given_on > today:
        raise HTTPException(status_code=422, detail="Date given cannot be in the future")


def provider_locked() -> HTTPException:
    # FR12: parents cannot change doses recorded by a health care provider
    return HTTPException(
        status_code=403,
        detail="A dose recorded by a health care provider cannot be changed",
    )


def apply_state(
    db: Session,
    record_id: int,
    state: str,
    given_on: date | None,
    user_id: int,
    due_date: date,
    today: date,
) -> None:
    if state == "given":
        status, administered, by = "given", given_on, user_id
    elif state == "not_given":
        status, administered, by = "pending", None, None
    elif state == "not_sure":
        status, administered, by = "not_sure", None, None
    else:  # undo: back to the starting status the engine would give this dose
        status = "not_sure" if due_date < today else "pending"
        administered, by = None, None

    db.execute(
        text(
            "UPDATE vaccination_records "
            "SET status = :status, administered_date = :administered, recorded_by = :by "
            "WHERE record_id = :record_id"
        ),
        {"status": status, "administered": administered, "by": by, "record_id": record_id},
    )


@router.put("/children/{child_id}/history", response_model=ScheduleOut)
def set_history(
    child_id: int,
    data: HistoryIn,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    child = db.execute(
        text(
            "SELECT child_id, date_of_birth FROM children "
            "WHERE child_id = :child_id AND parent_id = :parent_id"
        ),
        {"child_id": child_id, "parent_id": user["user_id"]},
    ).mappings().first()
    if child is None:
        raise not_found()

    existing = {
        row["record_id"]: row
        for row in db.execute(
            text(
                "SELECT rec.record_id, rec.due_date, u.role AS recorded_by_role "
                "FROM vaccination_records rec "
                "LEFT JOIN users u ON u.user_id = rec.recorded_by "
                "WHERE rec.child_id = :child_id"
            ),
            {"child_id": child_id},
        ).mappings()
    }

    today = today_in_kenya()
    # Check everything first, so one bad item changes nothing
    for item in data.items:
        record = existing.get(item.record_id)
        if record is None:
            raise HTTPException(
                status_code=422,
                detail=f"Record {item.record_id} does not belong to this child",
            )
        if record["recorded_by_role"] == "provider":
            raise provider_locked()
        if item.state == "given":
            check_given_date(item.administered_date, child["date_of_birth"], today)

    for item in data.items:
        apply_state(
            db,
            item.record_id,
            item.state,
            item.administered_date,
            user["user_id"],
            existing[item.record_id]["due_date"],
            today,
        )
    sync_child_schedule_by_id(db, child_id)

    db.commit()
    return get_schedule(db, child_id)


@router.patch("/records/{record_id}", response_model=ScheduleOut)
def change_record(
    record_id: int,
    data: RecordIn,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    record = db.execute(
        text(
            "SELECT rec.record_id, rec.child_id, rec.due_date, c.date_of_birth, "
            "       u.role AS recorded_by_role "
            "FROM vaccination_records rec "
            "JOIN children c ON c.child_id = rec.child_id "
            "LEFT JOIN users u ON u.user_id = rec.recorded_by "
            "WHERE rec.record_id = :record_id AND c.parent_id = :parent_id"
        ),
        {"record_id": record_id, "parent_id": user["user_id"]},
    ).mappings().first()
    if record is None:
        # 404, like children, so a parent cannot discover other parents' records
        raise HTTPException(status_code=404, detail="Record not found")
    if record["recorded_by_role"] == "provider":
        raise provider_locked()

    today = today_in_kenya()
    if data.state == "given":
        check_given_date(data.administered_date, record["date_of_birth"], today)
    apply_state(
        db,
        record["record_id"],
        data.state,
        data.administered_date,
        user["user_id"],
        record["due_date"],
        today,
    )
    sync_child_schedule_by_id(db, record["child_id"])

    db.commit()
    return get_schedule(db, record["child_id"])
