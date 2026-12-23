import re
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.access import CHILD_SUMMARY_SQL, ChildSummary, require_own_child
from app.audit import log_event
from app.database import get_db
from app.deps import require_role
from app.engine import today_in_kenya
from app.schedule_service import ScheduleItem, get_schedule

parent_only = require_role("parent")
provider_only = require_role("provider")

parent_router = APIRouter(tags=["reports (parent)"])
provider_router = APIRouter(tags=["reports (provider)"])


# ---------- shapes ----------
class StatusTotals(BaseModel):
    given: int
    overdue: int
    upcoming: int
    not_sure: int
    total: int


class VaccineStatus(BaseModel):
    vaccine_code: str
    vaccine_name: str
    category: str
    given: int
    total: int


class StatusReport(BaseModel):
    child: ChildSummary
    as_of: date
    totals: StatusTotals
    by_vaccine: list[VaccineStatus]
    needs_follow_up: list[ScheduleItem]      # overdue first, then not sure, each by due date
    next_due: ScheduleItem | None = None


class UpcomingDose(BaseModel):
    child_id: int
    child_name: str
    record_id: int
    vaccine_code: str
    vaccine_name: str
    category: str
    dose_number: int
    due_date: date
    days_until: int


class UpcomingReport(BaseModel):
    from_date: date
    to_date: date
    days: int
    doses: list[UpcomingDose]


class FacilityRow(BaseModel):
    month: str                               # YYYY-MM
    vaccine_code: str
    vaccine_name: str
    category: str
    doses: int


class FacilityReport(BaseModel):
    facility_name: str
    month: str | None = None                 # the filter, if one was used
    rows: list[FacilityRow]
    total: int


# ---------- helpers ----------
def build_status_report(db: Session, child_id: int) -> dict:
    child = db.execute(text(CHILD_SUMMARY_SQL), {"child_id": child_id}).mappings().one()
    schedule = get_schedule(db, child_id)
    tabs = {
        "overdue": schedule.overdue,
        "upcoming": schedule.upcoming,
        "given": schedule.given,
        "not_sure": schedule.not_sure,
    }

    by_vaccine: dict[str, dict] = {}
    for tab, items in tabs.items():
        for item in items:
            entry = by_vaccine.setdefault(
                item.vaccine_code,
                {
                    "vaccine_code": item.vaccine_code,
                    "vaccine_name": item.vaccine_name,
                    "category": item.category,
                    "given": 0,
                    "total": 0,
                },
            )
            entry["total"] += 1
            if tab == "given":
                entry["given"] += 1

    follow_up = sorted(schedule.overdue, key=lambda i: (i.due_date, i.vaccine_code, i.dose_number))
    follow_up += sorted(schedule.not_sure, key=lambda i: (i.due_date, i.vaccine_code, i.dose_number))
    upcoming_sorted = sorted(schedule.upcoming, key=lambda i: (i.due_date, i.vaccine_code, i.dose_number))

    return {
        "child": dict(child),
        "as_of": today_in_kenya(),
        "totals": {
            "given": len(schedule.given),
            "overdue": len(schedule.overdue),
            "upcoming": len(schedule.upcoming),
            "not_sure": len(schedule.not_sure),
            "total": sum(len(items) for items in tabs.values()),
        },
        "by_vaccine": sorted(by_vaccine.values(), key=lambda e: e["vaccine_code"]),
        "needs_follow_up": follow_up,
        "next_due": upcoming_sorted[0] if upcoming_sorted else None,
    }


# ---------- FR13: child immunisation status ----------
@parent_router.get("/children/{child_id}/report", response_model=StatusReport)
def parent_status_report(
    child_id: int,
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    require_own_child(db, child_id, user["user_id"])
    return build_status_report(db, child_id)


@provider_router.get("/provider/children/{child_id}/report", response_model=StatusReport)
def provider_status_report(
    child_id: int,
    user: dict = Depends(provider_only),
    db: Session = Depends(get_db),
):
    grant = db.execute(
        text(
            "SELECT 1 FROM access_grants WHERE child_id = :child_id AND provider_id = :provider_id "
            "AND revoked_at IS NULL AND expires_at > now() LIMIT 1"
        ),
        {"child_id": child_id, "provider_id": user["user_id"]},
    ).first()
    if grant is None:
        raise HTTPException(status_code=404, detail="Child not found")
    report = build_status_report(db, child_id)
    log_event(db, user["user_id"], child_id, "RECORD_VIEWED", "status report")
    db.commit()
    return report


# ---------- FR14: upcoming doses across all of a parent's children ----------
@parent_router.get("/reports/upcoming", response_model=UpcomingReport)
def upcoming_report(
    days: int = Query(30, ge=1, le=90),
    user: dict = Depends(parent_only),
    db: Session = Depends(get_db),
):
    today = today_in_kenya()
    end = today + timedelta(days=days)
    rows = db.execute(
        text(
            """
            SELECT c.child_id, c.name AS child_name, rec.record_id,
                   v.code AS vaccine_code, v.name AS vaccine_name, v.category,
                   r.dose_number, rec.due_date
            FROM vaccination_records rec
            JOIN children c ON c.child_id = rec.child_id
            JOIN schedule_rules r ON r.rule_id = rec.rule_id
            JOIN vaccines v ON v.vaccine_id = r.vaccine_id
            WHERE c.parent_id = :parent_id
              AND rec.status = 'pending'
              AND rec.due_date BETWEEN :today AND :end
            ORDER BY rec.due_date, c.name, v.code, r.dose_number
            """
        ),
        {"parent_id": user["user_id"], "today": today, "end": end},
    ).mappings().all()
    doses = [{**dict(row), "days_until": (row["due_date"] - today).days} for row in rows]
    return {"from_date": today, "to_date": end, "days": days, "doses": doses}


# ---------- FR15: doses administered at the provider's facility ----------
@provider_router.get("/provider/reports/facility-doses", response_model=FacilityReport)
def facility_report(
    month: str | None = Query(None, description="Optional filter, YYYY-MM"),
    user: dict = Depends(provider_only),
    db: Session = Depends(get_db),
):
    if month is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(status_code=422, detail="month must look like 2026-12")

    facility_name = db.execute(
        text("SELECT name FROM facilities WHERE facility_id = :facility_id"),
        {"facility_id": user["facility_id"]},
    ).scalar()

    # Counts only: the report holds no child names or ids
    rows = db.execute(
        text(
            """
            SELECT to_char(rec.administered_date, 'YYYY-MM') AS month,
                   v.code AS vaccine_code, v.name AS vaccine_name, v.category,
                   count(*) AS doses
            FROM vaccination_records rec
            JOIN schedule_rules r ON r.rule_id = rec.rule_id
            JOIN vaccines v ON v.vaccine_id = r.vaccine_id
            WHERE rec.facility_id = :facility_id
              AND rec.status = 'given'
              AND (CAST(:month AS text) IS NULL
                   OR to_char(rec.administered_date, 'YYYY-MM') = CAST(:month AS text))
            GROUP BY 1, v.code, v.name, v.category
            ORDER BY 1 DESC, v.code
            """
        ),
        {"facility_id": user["facility_id"], "month": month},
    ).mappings().all()
    return {
        "facility_name": facility_name,
        "month": month,
        "rows": [dict(row) for row in rows],
        "total": sum(row["doses"] for row in rows),
    }
