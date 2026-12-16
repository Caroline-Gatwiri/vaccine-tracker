from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_role
from app.schedule_service import ScheduleOut, get_schedule, sync_child_schedule
from app.schemas import ChildIn, ChildOut, ChildUpdate

router = APIRouter(prefix="/children", tags=["children"])

parent_only = require_role("parent")

COLUMNS = (
    "child_id, name, date_of_birth, sex, country_code, "
    "regional_vaccines_enabled, created_at"
)


def not_found() -> HTTPException:
    # 404 (not 403) so a parent cannot discover that another parent's child exists
    return HTTPException(status_code=404, detail="Child not found")


@router.post("", response_model=ChildOut, status_code=201)
def add_child(
    data: ChildIn,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    row = db.execute(
        text(
            f"""
            INSERT INTO children (parent_id, name, date_of_birth, sex, regional_vaccines_enabled)
            VALUES (:parent_id, :name, :dob, :sex, :regional)
            RETURNING {COLUMNS}
            """
        ),
        {
            "parent_id": user["user_id"],
            "name": data.name,
            "dob": data.date_of_birth,
            "sex": data.sex,
            "regional": data.regional_vaccines_enabled,
        },
    ).mappings().one()
    sync_child_schedule(
        db,
        row["child_id"],
        row["date_of_birth"],
        row["country_code"],
        row["regional_vaccines_enabled"],
    )
    db.commit()
    return dict(row)


@router.get("", response_model=list[ChildOut])
def list_children(
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(
            f"SELECT {COLUMNS} FROM children "
            "WHERE parent_id = :parent_id ORDER BY created_at, child_id"
        ),
        {"parent_id": user["user_id"]},
    ).mappings().all()
    return [dict(row) for row in rows]


@router.get("/{child_id}", response_model=ChildOut)
def get_child(
    child_id: int,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    row = db.execute(
        text(
            f"SELECT {COLUMNS} FROM children "
            "WHERE child_id = :child_id AND parent_id = :parent_id"
        ),
        {"child_id": child_id, "parent_id": user["user_id"]},
    ).mappings().first()
    if row is None:
        raise not_found()
    return dict(row)


@router.get("/{child_id}/schedule", response_model=ScheduleOut)
def child_schedule(
    child_id: int,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    owned = db.execute(
        text("SELECT 1 FROM children WHERE child_id = :child_id AND parent_id = :parent_id"),
        {"child_id": child_id, "parent_id": user["user_id"]},
    ).first()
    if owned is None:
        raise not_found()
    return get_schedule(db, child_id)


@router.patch("/{child_id}", response_model=ChildOut)
def edit_child(
    child_id: int,
    data: ChildUpdate,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No fields to update")

    # Column names come from the ChildUpdate model above, never from the client
    set_clause = ", ".join(f"{column} = :{column}" for column in changes)
    row = db.execute(
        text(
            f"UPDATE children SET {set_clause} "
            f"WHERE child_id = :child_id AND parent_id = :parent_id "
            f"RETURNING {COLUMNS}"
        ),
        {**changes, "child_id": child_id, "parent_id": user["user_id"]},
    ).mappings().first()
    if row is None:
        db.rollback()
        raise not_found()
    if "date_of_birth" in changes or "regional_vaccines_enabled" in changes:
        sync_child_schedule(
            db,
            row["child_id"],
            row["date_of_birth"],
            row["country_code"],
            row["regional_vaccines_enabled"],
        )
    db.commit()
    return dict(row)


@router.delete("/{child_id}", status_code=204)
def delete_child(
    child_id: int,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    deleted = db.execute(
        text(
            "DELETE FROM children "
            "WHERE child_id = :child_id AND parent_id = :parent_id "
            "RETURNING child_id"
        ),
        {"child_id": child_id, "parent_id": user["user_id"]},
    ).first()
    if deleted is None:
        db.rollback()
        raise not_found()
    db.commit()
    return Response(status_code=204)
