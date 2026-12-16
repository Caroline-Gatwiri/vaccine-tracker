from datetime import date

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.engine import Rule, classify, plan_schedule, today_in_kenya


class ScheduleItem(BaseModel):
    record_id: int
    vaccine_code: str
    vaccine_name: str
    category: str                      # 'vaccine' or 'supplement'
    dose_number: int
    due_date: date
    status: str
    administered_date: date | None = None
    source: str | None = None          # 'parent-reported', 'provider-recorded' or None


class ScheduleOut(BaseModel):
    overdue: list[ScheduleItem]
    upcoming: list[ScheduleItem]
    given: list[ScheduleItem]
    not_sure: list[ScheduleItem]


def load_rules(db: Session, country_code: str) -> list[Rule]:
    rows = db.execute(
        text(
            """
            SELECT r.rule_id, v.code AS vaccine_code, v.name AS vaccine_name, v.category,
                   r.dose_number, r.due_offset_value, r.due_offset_unit,
                   r.min_interval_days, r.max_start_age_months, r.coverage, r.status
            FROM schedule_rules r
            JOIN vaccines v ON v.vaccine_id = r.vaccine_id
            WHERE r.country_code = :country_code
            """
        ),
        {"country_code": country_code},
    ).mappings().all()
    return [
        Rule(
            rule_id=row["rule_id"],
            vaccine_code=row["vaccine_code"],
            vaccine_name=row["vaccine_name"],
            category=row["category"],
            dose_number=row["dose_number"],
            offset_value=row["due_offset_value"],
            offset_unit=row["due_offset_unit"],
            coverage=row["coverage"],
            status=row["status"],
            min_interval_days=row["min_interval_days"],
            max_start_age_months=row["max_start_age_months"],
        )
        for row in rows
    ]


def sync_child_schedule(
    db: Session,
    child_id: int,
    dob: date,
    country_code: str,
    regional_enabled: bool,
) -> None:
    """Make the child's vaccination_records match the rules (does not commit).

    - missing doses are added
    - due dates are recalculated if the date of birth changed
    - doses that no longer apply are removed, unless they are marked given
      (a recorded dose is never deleted)
    """
    planned = {
        p.rule_id: p
        for p in plan_schedule(dob, load_rules(db, country_code), regional_enabled, today_in_kenya())
    }
    existing = {
        row["rule_id"]: row
        for row in db.execute(
            text(
                "SELECT record_id, rule_id, status, due_date "
                "FROM vaccination_records WHERE child_id = :child_id"
            ),
            {"child_id": child_id},
        ).mappings()
    }

    for rule_id, record in existing.items():
        plan = planned.get(rule_id)
        if plan is None:
            if record["status"] != "given":
                db.execute(
                    text("DELETE FROM vaccination_records WHERE record_id = :id"),
                    {"id": record["record_id"]},
                )
        elif record["due_date"] != plan.due_date:
            db.execute(
                text("UPDATE vaccination_records SET due_date = :due WHERE record_id = :id"),
                {"due": plan.due_date, "id": record["record_id"]},
            )

    for rule_id, plan in planned.items():
        if rule_id not in existing:
            db.execute(
                text(
                    "INSERT INTO vaccination_records (child_id, rule_id, due_date, status) "
                    "VALUES (:child_id, :rule_id, :due, :status)"
                ),
                {
                    "child_id": child_id,
                    "rule_id": rule_id,
                    "due": plan.due_date,
                    "status": plan.status,
                },
            )


SOURCE_LABELS = {"parent": "parent-reported", "provider": "provider-recorded"}


def get_schedule(db: Session, child_id: int) -> ScheduleOut:
    rows = db.execute(
        text(
            """
            SELECT rec.record_id, v.code AS vaccine_code, v.name AS vaccine_name,
                   v.category, r.dose_number, rec.due_date, rec.status,
                   rec.administered_date, u.role AS recorded_by_role
            FROM vaccination_records rec
            JOIN schedule_rules r ON r.rule_id = rec.rule_id
            JOIN vaccines v ON v.vaccine_id = r.vaccine_id
            LEFT JOIN users u ON u.user_id = rec.recorded_by
            WHERE rec.child_id = :child_id
            ORDER BY rec.due_date, v.code, r.dose_number
            """
        ),
        {"child_id": child_id},
    ).mappings().all()

    today = today_in_kenya()
    groups = {"overdue": [], "upcoming": [], "given": [], "not_sure": []}
    for row in rows:
        item = ScheduleItem(
            record_id=row["record_id"],
            vaccine_code=row["vaccine_code"],
            vaccine_name=row["vaccine_name"],
            category=row["category"],
            dose_number=row["dose_number"],
            due_date=row["due_date"],
            status=row["status"],
            administered_date=row["administered_date"],
            source=SOURCE_LABELS.get(row["recorded_by_role"]),
        )
        groups[classify(row["status"], row["due_date"], today)].append(item)
    return ScheduleOut(**groups)
