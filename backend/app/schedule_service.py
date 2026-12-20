from datetime import date

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.engine import (
    DoseState,
    Rule,
    apply_intervals,
    classify,
    due_date_for,
    plan_schedule,
    today_in_kenya,
)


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
    batch_number: str | None = None
    facility_name: str | None = None   # where a provider recorded the dose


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
    - doses that no longer apply are removed, unless they are marked given
      (a recorded dose is never deleted)
    - due dates are recalculated from the date of birth and from the dates
      earlier doses were given (minimum interval between doses)
    """
    rules = {r.rule_id: r for r in load_rules(db, country_code)}
    planned = {
        p.rule_id: p
        for p in plan_schedule(dob, list(rules.values()), regional_enabled, today_in_kenya())
    }
    existing = {
        row["rule_id"]: row
        for row in db.execute(
            text(
                "SELECT record_id, rule_id, status, due_date, administered_date "
                "FROM vaccination_records WHERE child_id = :child_id"
            ),
            {"child_id": child_id},
        ).mappings()
    }

    # Doses that will exist afterwards: everything planned, plus given doses
    keep = set(planned) | {
        rule_id for rule_id, record in existing.items() if record["status"] == "given"
    }
    states = []
    for rule_id in keep:
        rule = rules.get(rule_id)
        if rule is None:
            continue
        if rule_id in planned:
            nominal = planned[rule_id].due_date
        else:
            nominal = due_date_for(dob, rule.offset_value, rule.offset_unit)
        record = existing.get(rule_id)
        states.append(
            DoseState(
                rule_id=rule_id,
                vaccine_code=rule.vaccine_code,
                dose_number=rule.dose_number,
                nominal_due=nominal,
                min_interval_days=rule.min_interval_days,
                status=record["status"] if record else planned[rule_id].status,
                administered_date=record["administered_date"] if record else None,
            )
        )
    due_dates = apply_intervals(states)

    for rule_id, record in existing.items():
        if rule_id not in keep:
            db.execute(
                text("DELETE FROM vaccination_records WHERE record_id = :id"),
                {"id": record["record_id"]},
            )
        elif rule_id in due_dates and record["due_date"] != due_dates[rule_id]:
            db.execute(
                text("UPDATE vaccination_records SET due_date = :due WHERE record_id = :id"),
                {"due": due_dates[rule_id], "id": record["record_id"]},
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
                    "due": due_dates[rule_id],
                    "status": plan.status,
                },
            )


def sync_child_schedule_by_id(db: Session, child_id: int) -> None:
    """Same as sync_child_schedule, reading the child's details from the database."""
    child = db.execute(
        text(
            "SELECT date_of_birth, country_code, regional_vaccines_enabled "
            "FROM children WHERE child_id = :child_id"
        ),
        {"child_id": child_id},
    ).mappings().one()
    sync_child_schedule(
        db,
        child_id,
        child["date_of_birth"],
        child["country_code"],
        child["regional_vaccines_enabled"],
    )


SOURCE_LABELS = {"parent": "parent-reported", "provider": "provider-recorded"}


def get_schedule(db: Session, child_id: int) -> ScheduleOut:
    rows = db.execute(
        text(
            """
            SELECT rec.record_id, v.code AS vaccine_code, v.name AS vaccine_name,
                   v.category, r.dose_number, rec.due_date, rec.status,
                                      rec.administered_date, u.role AS recorded_by_role,
                   rec.batch_number, fa.name AS facility_name
            FROM vaccination_records rec
            JOIN schedule_rules r ON r.rule_id = rec.rule_id
            JOIN vaccines v ON v.vaccine_id = r.vaccine_id
            LEFT JOIN users u ON u.user_id = rec.recorded_by
            LEFT JOIN facilities fa ON fa.facility_id = rec.facility_id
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
            batch_number=row["batch_number"],
            facility_name=row["facility_name"],
        )
        groups[classify(row["status"], row["due_date"], today)].append(item)
    return ScheduleOut(**groups)
