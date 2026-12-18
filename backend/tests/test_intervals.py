"""Tests for the minimum-interval rule (Part B: 'or 4 weeks after the previous dose').

Child born 10 March 2026. Normal due dates (see test_engine.py):
  6 weeks 21 April, 10 weeks 19 May, 14 weeks 16 June.
"""
from datetime import date

from app.engine import DoseState, apply_intervals, plan_schedule
from tests.test_engine import DOB, RULES

RULE_BY_ID = {r.rule_id: r for r in RULES}


def states(given=None, not_given=()):
    """DoseStates for a national-only child. given = {(code, dose): date given}."""
    given = given or {}
    result = []
    for p in plan_schedule(DOB, RULES, False, today=DOB):
        rule = RULE_BY_ID[p.rule_id]
        key = (p.vaccine_code, p.dose_number)
        result.append(
            DoseState(
                rule_id=p.rule_id,
                vaccine_code=p.vaccine_code,
                dose_number=p.dose_number,
                nominal_due=p.due_date,
                min_interval_days=rule.min_interval_days,
                status="given" if key in given else "pending",
                administered_date=given.get(key),
            )
        )
    return result


def due(result, code, dose):
    rule_id = next(r.rule_id for r in RULES if r.vaccine_code == code and r.dose_number == dose)
    return result[rule_id]


def test_child_with_nothing_given_keeps_the_normal_dates():
    st = states()
    result = apply_intervals(st)
    assert result == {s.rule_id: s.nominal_due for s in st}


def test_doses_given_on_time_change_nothing():
    on_time = {
        ("DPT_HEPB_HIB", 1): date(2026, 4, 21),
        ("DPT_HEPB_HIB", 2): date(2026, 5, 19),
    }
    result = apply_intervals(states(on_time))
    assert due(result, "DPT_HEPB_HIB", 2) == date(2026, 5, 19)
    assert due(result, "DPT_HEPB_HIB", 3) == date(2026, 6, 16)


def test_late_first_dose_pushes_the_next_doses():
    # Dose 1 given at 11 weeks (26 May) instead of 6 weeks
    result = apply_intervals(states({("DPT_HEPB_HIB", 1): date(2026, 5, 26)}))
    assert due(result, "DPT_HEPB_HIB", 1) == date(2026, 4, 21)   # the dose itself is not moved
    assert due(result, "DPT_HEPB_HIB", 2) == date(2026, 6, 23)   # 26 May + 28 days
    assert due(result, "DPT_HEPB_HIB", 3) == date(2026, 7, 21)   # 23 June + 28 days


def test_next_dose_counts_from_the_date_the_previous_dose_was_given():
    result = apply_intervals(states({
        ("DPT_HEPB_HIB", 1): date(2026, 5, 26),
        ("DPT_HEPB_HIB", 2): date(2026, 6, 30),
    }))
    assert due(result, "DPT_HEPB_HIB", 3) == date(2026, 7, 28)   # 30 June + 28 days


def test_a_dose_given_early_does_not_pull_later_doses_earlier():
    result = apply_intervals(states({("DPT_HEPB_HIB", 1): date(2026, 4, 1)}))
    assert due(result, "DPT_HEPB_HIB", 2) == date(2026, 5, 19)
    assert due(result, "DPT_HEPB_HIB", 3) == date(2026, 6, 16)


def test_exactly_the_minimum_interval_is_allowed():
    # 21 April + 28 days is 19 May, the normal date
    result = apply_intervals(states({("DPT_HEPB_HIB", 1): date(2026, 4, 21)}))
    assert due(result, "DPT_HEPB_HIB", 2) == date(2026, 5, 19)


def test_each_vaccine_is_adjusted_on_its_own_series():
    result = apply_intervals(states({("DPT_HEPB_HIB", 1): date(2026, 5, 26)}))
    assert due(result, "OPV", 2) == date(2026, 5, 19)
    assert due(result, "PCV10", 2) == date(2026, 5, 19)
    assert due(result, "ROTA", 2) == date(2026, 5, 19)


def test_doses_without_a_minimum_interval_are_never_pushed():
    # OPV 1 has no interval in Part B, so a late OPV 0 does not move it
    result = apply_intervals(states({("OPV", 0): date(2026, 5, 26)}))
    assert due(result, "OPV", 1) == date(2026, 4, 21)
    # but OPV 2 does count from a late OPV 1
    result = apply_intervals(states({("OPV", 1): date(2026, 5, 26)}))
    assert due(result, "OPV", 2) == date(2026, 6, 23)


def test_undoing_the_late_dose_restores_the_normal_dates():
    result = apply_intervals(states())          # dose 1 no longer given
    assert due(result, "DPT_HEPB_HIB", 2) == date(2026, 5, 19)
    assert due(result, "DPT_HEPB_HIB", 3) == date(2026, 6, 16)


def test_a_missing_dose_in_the_series_does_not_break_the_chain():
    st = [s for s in states({("DPT_HEPB_HIB", 1): date(2026, 5, 26)})
          if not (s.vaccine_code == "DPT_HEPB_HIB" and s.dose_number == 2)]
    result = apply_intervals(st)
    assert due(result, "DPT_HEPB_HIB", 3) == date(2026, 6, 23)   # counts from dose 1


def test_order_of_the_input_does_not_matter():
    st = states({("DPT_HEPB_HIB", 1): date(2026, 5, 26)})
    assert apply_intervals(list(reversed(st))) == apply_intervals(st)
