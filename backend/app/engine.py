"""Schedule engine: pure functions, no database access.

The rules arrive as data (rows of schedule_rules), so changing a dose age or
adding a country needs no change to this file (NFR8).
"""
import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

KENYA_TZ = ZoneInfo("Africa/Nairobi")


def today_in_kenya() -> date:
    return datetime.now(KENYA_TZ).date()


@dataclass(frozen=True)
class Rule:
    rule_id: int
    vaccine_code: str
    vaccine_name: str
    category: str            # 'vaccine' or 'supplement'
    dose_number: int
    offset_value: int
    offset_unit: str         # 'weeks' or 'months'
    coverage: str            # 'national' or 'selected_areas'
    status: str              # 'confirmed' or 'to_confirm'
    min_interval_days: int | None = None
    max_start_age_months: int | None = None


@dataclass(frozen=True)
class PlannedDose:
    rule_id: int
    vaccine_code: str
    dose_number: int
    due_date: date
    status: str              # 'pending' or 'not_sure'


def add_months(start: date, months: int) -> date:
    """Same day of the month, moved forward; clamped to the last day of a short month."""
    index = start.month - 1 + months
    year = start.year + index // 12
    month = index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def due_date_for(dob: date, value: int, unit: str) -> date:
    if unit == "weeks":
        return dob + timedelta(weeks=value)
    if unit == "months":
        return add_months(dob, value)
    raise ValueError(f"Unknown offset unit: {unit}")


def plan_schedule(
    dob: date,
    rules: list[Rule],
    regional_enabled: bool,
    today: date,
) -> list[PlannedDose]:
    """The doses to generate for a child, sorted by due date.

    - rules marked to_confirm are skipped
    - selected_areas rules apply only when the regional flag is on
    - a vaccine is skipped entirely once the child is past the latest start age
      (max_start_age_months) set on any of its rules
    - a dose already past due starts as not_sure (never assumed given or missed);
      a dose due today or later starts as pending
    """
    applicable = [
        r for r in rules
        if r.status == "confirmed" and (r.coverage == "national" or regional_enabled)
    ]

    start_limit: dict[str, int] = {}
    for r in applicable:
        if r.max_start_age_months is not None:
            current = start_limit.get(r.vaccine_code)
            start_limit[r.vaccine_code] = (
                r.max_start_age_months if current is None
                else min(current, r.max_start_age_months)
            )

    planned = []
    for r in applicable:
        limit = start_limit.get(r.vaccine_code)
        if limit is not None and today > add_months(dob, limit):
            continue
        due = due_date_for(dob, r.offset_value, r.offset_unit)
        status = "not_sure" if due < today else "pending"
        planned.append(PlannedDose(r.rule_id, r.vaccine_code, r.dose_number, due, status))

    planned.sort(key=lambda p: (p.due_date, p.vaccine_code, p.dose_number))
    return planned


def classify(status: str, due_date: date, today: date) -> str:
    """Which tab a dose belongs to: overdue, upcoming, given or not_sure."""
    if status == "given":
        return "given"
    if status == "not_sure":
        return "not_sure"
    return "overdue" if due_date < today else "upcoming"



@dataclass(frozen=True)
class DoseState:
    rule_id: int
    vaccine_code: str
    dose_number: int
    nominal_due: date                 # date of birth plus the rule's offset
    min_interval_days: int | None
    status: str                       # 'pending', 'given' or 'not_sure'
    administered_date: date | None


def apply_intervals(doses: list[DoseState]) -> dict[int, date]:
    """Due date of each dose after applying the minimum interval between doses.

    Part B: a later dose is due at its normal age, or the minimum interval after
    the previous dose of the same vaccine, whichever is later. The previous dose
    counts from the date it was given. If it has not been given, it counts from
    its own (adjusted) due date. Returns {rule_id: due_date}.
    """
    series: dict[str, list[DoseState]] = {}
    for dose in doses:
        series.setdefault(dose.vaccine_code, []).append(dose)

    result: dict[int, date] = {}
    for items in series.values():
        items.sort(key=lambda d: d.dose_number)
        reference: date | None = None
        for dose in items:
            due = dose.nominal_due
            if dose.min_interval_days and reference is not None:
                due = max(due, reference + timedelta(days=dose.min_interval_days))
            result[dose.rule_id] = due
            if dose.status == "given" and dose.administered_date is not None:
                reference = dose.administered_date
            else:
                reference = due
    return result


INTERVAL_ALLOWANCE_DAYS = 4   # Part B: minimum interval of 4 weeks, with a 4-day allowance


def check_dose_timing(
    dob: date,
    given_on: date,
    offset_value: int,
    offset_unit: str,
    min_interval_days: int | None,
    previous_given_on: date | None,
) -> list[dict]:
    """Warnings for a dose given too early (FR11). A warning never blocks recording.

    - minimum age: the dose is given before the age in its rule
    - minimum interval: the dose is given sooner after the previous dose than the
      rule allows, counting the 4-day allowance from Part B
    """
    warnings = []

    earliest_age = due_date_for(dob, offset_value, offset_unit)
    if given_on < earliest_age:
        warnings.append({
            "code": "BELOW_MINIMUM_AGE",
            "message": (
                f"Given before the minimum age for this dose (earliest {earliest_age.isoformat()}). "
                "The guidelines say a dose given too early may not be valid."
            ),
        })

    if min_interval_days and previous_given_on is not None:
        earliest_gap = previous_given_on + timedelta(days=min_interval_days - INTERVAL_ALLOWANCE_DAYS)
        if given_on < earliest_gap:
            days = (given_on - previous_given_on).days
            warnings.append({
                "code": "BELOW_MINIMUM_INTERVAL",
                "message": (
                    f"Given {days} days after the previous dose. The minimum interval is "
                    f"{min_interval_days} days, with a {INTERVAL_ALLOWANCE_DAYS}-day allowance. "
                    "The guidelines say a dose given too soon may not be valid."
                ),
            })
    return warnings
    

def status_after_move(status: str, old_due: date, new_due: date, today: date) -> str:
    """Status of a dose after its due date was recalculated.

    - due today or later: pending, so it shows as upcoming
    - was upcoming, now past due: not_sure, like any past-due dose (Appendix A3)
    - marked not given (pending, already past due): stays pending, so still overdue
    """
    if status == "given":
        return "given"
    if new_due >= today:
        return "pending"
    if old_due >= today:
        return "not_sure"
    return status
