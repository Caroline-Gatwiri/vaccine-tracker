"""Regression tests for the backend fixes. They use the separate test database."""
import datetime
import os

import pytest

from app.engine import add_months
from tests.test_api_security import world  # noqa: F401  (shared fixture)

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="set TEST_DATABASE_URL (a separate test database) to run the API tests",
)


def add_child(world, dob):
    return world.client.post(
        "/children", headers=world.B, json={"name": "Fix test", "date_of_birth": str(dob)}
    )


# ---------- Step 1: birth to 59 months ----------
def test_age_scope_is_birth_to_59_months(world):
    assert add_child(world, add_months(world.today, -60)).status_code == 422
    assert add_child(world, add_months(world.today, -59)).status_code == 201


# ---------- Step 2: one row per child in the provider's list ----------
def test_provider_sees_a_child_once_after_two_codes(world):
    child = add_child(world, world.today - datetime.timedelta(days=50)).json()["child_id"]
    for _ in range(2):
        code = world.client.post(f"/children/{child}/access-codes", headers=world.B).json()["code"]
        r = world.client.post("/access/redeem", headers=world.P2, json={"code": code})
        assert r.status_code == 200
    grants = world.client.get("/provider/grants", headers=world.P2).json()
    assert [g["child"]["child_id"] for g in grants].count(child) == 1


# ---------- Step 3: doses stay in the right tab and never disappear ----------
@pytest.mark.parametrize("status,old,new,expected", [
    ("not_sure", -10, 5, "pending"),      # moved into the future: upcoming
    ("not_sure", -10, 0, "pending"),      # due today is not past due
    ("pending", 10, -5, "not_sure"),      # moved into the past: ask the parent
    ("pending", -10, -5, "pending"),      # "not given" stays overdue
    ("not_sure", -10, -5, "not_sure"),
    ("given", -10, 5, "given"),
])
def test_status_after_move(status, old, new, expected):
    from app.engine import status_after_move

    today = datetime.date(2026, 12, 24)
    day = datetime.timedelta(days=1)
    assert status_after_move(status, today + old * day, today + new * day, today) == expected


def new_child(world, days_old):
    r = add_child(world, world.today - datetime.timedelta(days=days_old))
    assert r.status_code == 201, r.text
    return r.json()["child_id"]


def doses(world, child):
    tabs = world.client.get(f"/children/{child}/schedule", headers=world.B).json()
    return {
        (d["vaccine_code"], d["dose_number"]): {**d, "tab": tab}
        for tab, items in tabs.items() for d in items
    }


def mark_given(world, child, code, dose, days_ago):
    record_id = doses(world, child)[(code, dose)]["record_id"]
    given_on = world.today - datetime.timedelta(days=days_ago)
    r = world.client.patch(
        f"/records/{record_id}", headers=world.B,
        json={"state": "given", "administered_date": str(given_on)},
    )
    assert r.status_code == 200, r.text
    return given_on


@pytest.mark.parametrize("before,after", [(0, 150), (150, 0)])
def test_correcting_the_date_of_birth_matches_a_fresh_child(world, before, after):
    child = new_child(world, before)
    dob = str(world.today - datetime.timedelta(days=after))
    r = world.client.patch(f"/children/{child}", headers=world.B, json={"date_of_birth": dob})
    assert r.status_code == 200
    edited = {k: (d["tab"], d["due_date"]) for k, d in doses(world, child).items()}
    fresh = {k: (d["tab"], d["due_date"]) for k, d in doses(world, new_child(world, after)).items()}
    assert edited == fresh


def test_next_dose_becomes_upcoming_after_a_late_first_dose(world):
    child = new_child(world, 150)
    given_on = mark_given(world, child, "DPT_HEPB_HIB", 1, days_ago=3)
    dose2 = doses(world, child)[("DPT_HEPB_HIB", 2)]
    assert dose2["tab"] == "upcoming"
    assert dose2["due_date"] == str(given_on + datetime.timedelta(days=28))


def child_who_started_rotavirus_and_is_now_over_12_months(world):
    from sqlalchemy import text

    child = new_child(world, 60)
    mark_given(world, child, "ROTA", 1, days_ago=10)
    with world.engine.begin() as conn:      # stands in for the months passing
        conn.execute(
            text("UPDATE children SET date_of_birth = :d WHERE child_id = :c"),
            {"d": world.today - datetime.timedelta(days=380), "c": child},
        )
    return child


def rotavirus(world, child):
    return sorted(dose for code, dose in doses(world, child) if code == "ROTA")


def test_started_series_is_not_deleted_after_the_age_cut_off(world):
    child = child_who_started_rotavirus_and_is_now_over_12_months(world)
    mark_given(world, child, "MR", 1, days_ago=5)
    assert rotavirus(world, child) == [1, 2, 3]
    r = world.client.patch(
        f"/children/{child}", headers=world.B, json={"regional_vaccines_enabled": True}
    )
    assert r.status_code == 200
    assert rotavirus(world, child) == [1, 2, 3]


def test_undo_never_makes_a_dose_disappear(world):
    child = child_who_started_rotavirus_and_is_now_over_12_months(world)
    record_id = doses(world, child)[("ROTA", 1)]["record_id"]
    r = world.client.patch(f"/records/{record_id}", headers=world.B, json={"state": "undo"})
    assert r.status_code == 200
    assert rotavirus(world, child) == [1, 2, 3]

