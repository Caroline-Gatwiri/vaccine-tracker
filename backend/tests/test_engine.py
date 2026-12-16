"""Unit tests for the schedule engine against the Part B reference table (NFR7).

PART_B below is typed by hand from Part B of the documentation. It is kept
separate from the seed script on purpose, so the tests can catch a mistake in
either one.
"""
import os
from datetime import date

import pytest

from app.engine import (
    Rule,
    add_months,
    classify,
    due_date_for,
    plan_schedule,
)

# vaccine code, dose, offset value, unit, coverage, status, min interval days, max start age months
PART_B = [
    ("BCG", 1, 0, "weeks", "national", "confirmed", None, 59),
    ("OPV", 0, 0, "weeks", "national", "confirmed", None, None),
    ("OPV", 1, 6, "weeks", "national", "confirmed", None, None),
    ("OPV", 2, 10, "weeks", "national", "confirmed", 28, None),
    ("OPV", 3, 14, "weeks", "national", "confirmed", 28, None),
    ("DPT_HEPB_HIB", 1, 6, "weeks", "national", "confirmed", None, None),
    ("DPT_HEPB_HIB", 2, 10, "weeks", "national", "confirmed", 28, None),
    ("DPT_HEPB_HIB", 3, 14, "weeks", "national", "confirmed", 28, None),
    ("PCV10", 1, 6, "weeks", "national", "confirmed", None, None),
    ("PCV10", 2, 10, "weeks", "national", "confirmed", 28, None),
    ("PCV10", 3, 14, "weeks", "national", "confirmed", 28, None),
    ("ROTA", 1, 6, "weeks", "national", "confirmed", None, 12),
    ("ROTA", 2, 10, "weeks", "national", "confirmed", 28, None),
    ("ROTA", 3, 14, "weeks", "national", "confirmed", 28, None),
    ("IPV", 1, 14, "weeks", "national", "confirmed", None, None),
    ("IPV", 2, 9, "months", "national", "to_confirm", None, None),
    ("VIT_A", 1, 6, "months", "national", "confirmed", None, None),
    ("VIT_A", 2, 12, "months", "national", "confirmed", None, None),
    ("VIT_A", 3, 18, "months", "national", "confirmed", None, None),
    ("MALARIA", 1, 6, "months", "selected_areas", "confirmed", None, None),
    ("MALARIA", 2, 7, "months", "selected_areas", "confirmed", None, None),
    ("MALARIA", 3, 9, "months", "selected_areas", "confirmed", None, None),
    ("MALARIA", 4, 24, "months", "selected_areas", "confirmed", None, None),
    ("MR", 1, 9, "months", "national", "confirmed", None, None),
    ("MR", 2, 18, "months", "national", "confirmed", None, None),
    ("YF", 1, 9, "months", "selected_areas", "confirmed", None, None),
    ("TCV", 1, 9, "months", "national", "to_confirm", None, None),
]


def make_rules(table=PART_B):
    return [
        Rule(
            rule_id=i,
            vaccine_code=code,
            vaccine_name=code,
            category="supplement" if code == "VIT_A" else "vaccine",
            dose_number=dose,
            offset_value=value,
            offset_unit=unit,
            coverage=coverage,
            status=status,
            min_interval_days=interval,
            max_start_age_months=max_age,
        )
        for i, (code, dose, value, unit, coverage, status, interval, max_age) in enumerate(table, start=1)
    ]


RULES = make_rules()

DOB = date(2026, 3, 10)

# Expected due dates for a child born on 10 March 2026, worked out by hand
EXPECTED_DUE_DATES = {
    ("BCG", 1): date(2026, 3, 10),
    ("OPV", 0): date(2026, 3, 10),
    ("OPV", 1): date(2026, 4, 21),
    ("DPT_HEPB_HIB", 1): date(2026, 4, 21),
    ("PCV10", 1): date(2026, 4, 21),
    ("ROTA", 1): date(2026, 4, 21),
    ("OPV", 2): date(2026, 5, 19),
    ("DPT_HEPB_HIB", 2): date(2026, 5, 19),
    ("PCV10", 2): date(2026, 5, 19),
    ("ROTA", 2): date(2026, 5, 19),
    ("OPV", 3): date(2026, 6, 16),
    ("DPT_HEPB_HIB", 3): date(2026, 6, 16),
    ("PCV10", 3): date(2026, 6, 16),
    ("IPV", 1): date(2026, 6, 16),
    ("ROTA", 3): date(2026, 6, 16),
    ("VIT_A", 1): date(2026, 9, 10),
    ("MALARIA", 1): date(2026, 9, 10),
    ("MALARIA", 2): date(2026, 10, 10),
    ("MR", 1): date(2026, 12, 10),
    ("YF", 1): date(2026, 12, 10),
    ("MALARIA", 3): date(2026, 12, 10),
    ("VIT_A", 2): date(2027, 3, 10),
    ("MR", 2): date(2027, 9, 10),
    ("VIT_A", 3): date(2027, 9, 10),
    ("MALARIA", 4): date(2028, 3, 10),
}
REGIONAL_ONLY = {("MALARIA", 1), ("MALARIA", 2), ("MALARIA", 3), ("MALARIA", 4), ("YF", 1)}
NATIONAL_EXPECTED = {k: v for k, v in EXPECTED_DUE_DATES.items() if k not in REGIONAL_ONLY}


def as_dates(planned):
    return {(p.vaccine_code, p.dose_number): p.due_date for p in planned}


# ---- due dates against Part B ----
def test_part_b_due_dates_with_regional_vaccines():
    planned = plan_schedule(DOB, RULES, True, today=DOB)
    assert as_dates(planned) == EXPECTED_DUE_DATES
    assert len(planned) == 25


def test_part_b_due_dates_national_only():
    planned = plan_schedule(DOB, RULES, False, today=DOB)
    assert as_dates(planned) == NATIONAL_EXPECTED
    assert len(planned) == 20


def test_regional_vaccines_absent_when_flag_off():
    codes = {p.vaccine_code for p in plan_schedule(DOB, RULES, False, today=DOB)}
    assert "MALARIA" not in codes and "YF" not in codes


def test_to_confirm_rules_are_never_generated():
    planned = as_dates(plan_schedule(DOB, RULES, True, today=DOB))
    assert ("TCV", 1) not in planned
    assert ("IPV", 2) not in planned


def test_schedule_is_sorted_by_due_date():
    dates = [p.due_date for p in plan_schedule(DOB, RULES, True, today=DOB)]
    assert dates == sorted(dates)


def test_vitamin_a_is_a_supplement():
    vit_a = [r for r in RULES if r.vaccine_code == "VIT_A"]
    assert vit_a and all(r.category == "supplement" for r in vit_a)


# ---- starting status ----
def test_doses_already_past_due_start_as_not_sure():
    planned = plan_schedule(DOB, RULES, False, today=date(2026, 5, 1))
    status = {(p.vaccine_code, p.dose_number): p.status for p in planned}
    assert status[("BCG", 1)] == "not_sure"
    assert status[("OPV", 0)] == "not_sure"
    assert status[("DPT_HEPB_HIB", 1)] == "not_sure"      # due 21 April
    assert status[("DPT_HEPB_HIB", 2)] == "pending"       # due 19 May


def test_dose_due_today_is_pending_not_past_due():
    planned = plan_schedule(DOB, RULES, False, today=date(2026, 4, 21))
    status = {(p.vaccine_code, p.dose_number): p.status for p in planned}
    assert status[("DPT_HEPB_HIB", 1)] == "pending"
    assert status[("BCG", 1)] == "not_sure"


def test_newborn_has_everything_pending():
    planned = plan_schedule(DOB, RULES, True, today=DOB)
    assert {p.status for p in planned} == {"pending"}


# ---- month and week arithmetic ----
def test_weeks_offset():
    assert due_date_for(date(2026, 3, 10), 6, "weeks") == date(2026, 4, 21)
    assert due_date_for(date(2026, 3, 10), 14, "weeks") == date(2026, 6, 16)


def test_months_offset_simple():
    assert add_months(date(2026, 3, 10), 6) == date(2026, 9, 10)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)


def test_months_offset_clamps_to_end_of_short_month():
    assert add_months(date(2026, 8, 31), 6) == date(2027, 2, 28)
    assert add_months(date(2023, 8, 31), 6) == date(2024, 2, 29)   # leap year
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)


def test_unknown_unit_is_rejected():
    with pytest.raises(ValueError):
        due_date_for(DOB, 1, "days")


# ---- eligibility cut-offs ----
def test_bcg_allowed_up_to_59_months():
    dob = date(2021, 1, 15)               # 59 months later is 15 December 2025
    on_limit = {p.vaccine_code for p in plan_schedule(dob, RULES, False, date(2025, 12, 15))}
    after_limit = {p.vaccine_code for p in plan_schedule(dob, RULES, False, date(2025, 12, 16))}
    assert "BCG" in on_limit
    assert "BCG" not in after_limit


def test_rotavirus_not_started_after_12_months():
    on_limit = {p.vaccine_code for p in plan_schedule(DOB, RULES, False, date(2027, 3, 10))}
    after_limit = {p.vaccine_code for p in plan_schedule(DOB, RULES, False, date(2027, 3, 11))}
    assert "ROTA" in on_limit
    assert "ROTA" not in after_limit


def test_late_child_still_gets_other_vaccines():
    after = plan_schedule(DOB, RULES, False, date(2027, 6, 1))
    codes = {p.vaccine_code for p in after}
    assert "ROTA" not in codes
    assert {"OPV", "DPT_HEPB_HIB", "PCV10", "MR", "VIT_A"} <= codes


# ---- tabs ----
def test_classify_groups():
    today = date(2026, 5, 1)
    assert classify("given", date(2026, 1, 1), today) == "given"
    assert classify("not_sure", date(2026, 1, 1), today) == "not_sure"
    assert classify("pending", date(2026, 4, 30), today) == "overdue"
    assert classify("pending", date(2026, 5, 1), today) == "upcoming"
    assert classify("pending", date(2026, 6, 1), today) == "upcoming"


# ---- rules are data (NFR8) ----
def test_another_country_needs_no_code_change():
    other = make_rules([
        ("BCG", 1, 0, "weeks", "national", "confirmed", None, None),
        ("MEASLES", 1, 8, "months", "national", "confirmed", None, None),
    ])
    assert as_dates(plan_schedule(DOB, other, False, DOB)) == {
        ("BCG", 1): date(2026, 3, 10),
        ("MEASLES", 1): date(2026, 11, 10),
    }


# ---- the seeded database matches Part B (skipped when no database is configured) ----
@pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not os.path.exists(".env"),
                    reason="no database configured")
def test_seeded_rules_match_part_b():
    from sqlalchemy import text

    from app.database import SessionLocal

    with SessionLocal() as db:
        rows = db.execute(text(
            "SELECT v.code, r.dose_number, r.due_offset_value, r.due_offset_unit, "
            "r.coverage, r.status, r.min_interval_days, r.max_start_age_months "
            "FROM schedule_rules r JOIN vaccines v USING (vaccine_id) "
            "WHERE r.country_code = 'KE'"
        )).all()
    assert sorted(tuple(r) for r in rows) == sorted(PART_B)
