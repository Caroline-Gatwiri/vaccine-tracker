"""Tests for the dose timing warnings (FR11).

Child born 10 March 2026. Normal due dates: 6 weeks 21 April, 10 weeks 19 May.
"""
from datetime import date

from app.engine import check_dose_timing

DOB = date(2026, 3, 10)


def codes(warnings):
    return [w["code"] for w in warnings]


def test_a_dose_on_time_gives_no_warning():
    assert check_dose_timing(DOB, date(2026, 4, 21), 6, "weeks", None, None) == []


def test_a_late_dose_gives_no_warning():
    assert check_dose_timing(DOB, date(2026, 8, 1), 6, "weeks", None, None) == []


def test_a_dose_before_the_minimum_age_warns():
    result = check_dose_timing(DOB, date(2026, 4, 20), 6, "weeks", None, None)
    assert codes(result) == ["BELOW_MINIMUM_AGE"]
    assert "2026-04-21" in result[0]["message"]


def test_age_in_months_is_checked_too():
    # Measles-Rubella at 9 months: earliest 10 December 2026
    assert codes(check_dose_timing(DOB, date(2026, 12, 9), 9, "months", None, None)) == ["BELOW_MINIMUM_AGE"]
    assert check_dose_timing(DOB, date(2026, 12, 10), 9, "months", None, None) == []


def test_interval_allows_four_days_short_of_28():
    older_child = date(2026, 1, 1)      # old enough, so only the interval matters
    previous = date(2026, 4, 21)
    # 24 days after the previous dose is allowed (28 days minus the 4-day allowance)
    assert check_dose_timing(older_child, date(2026, 5, 15), 10, "weeks", 28, previous) == []


def test_interval_shorter_than_the_allowance_warns():
    previous = date(2026, 4, 21)
    result = check_dose_timing(date(2026, 1, 1), date(2026, 5, 14), 10, "weeks", 28, previous)   # 23 days
    assert codes(result) == ["BELOW_MINIMUM_INTERVAL"]
    assert "23 days" in result[0]["message"]


def test_both_warnings_can_appear_together():
    previous = date(2026, 4, 21)
    result = check_dose_timing(DOB, date(2026, 4, 30), 10, "weeks", 28, previous)
    assert codes(result) == ["BELOW_MINIMUM_AGE", "BELOW_MINIMUM_INTERVAL"]


def test_no_previous_dose_means_no_interval_warning():
    assert check_dose_timing(date(2026, 1, 1), date(2026, 5, 14), 10, "weeks", 28, None) == []


def test_doses_without_an_interval_rule_never_warn_about_it():
    assert check_dose_timing(date(2026, 1, 1), date(2026, 4, 22), 6, "weeks", None, date(2026, 4, 21)) == []