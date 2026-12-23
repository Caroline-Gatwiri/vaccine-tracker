"""Automated security, privacy and accuracy tests for the API (NFR1, NFR2, NFR7).

These replace the manual 401, 403 and 404 checks. They run against the database in
TEST_DATABASE_URL only.
"""
import datetime
import os
import re
import uuid
from zoneinfo import ZoneInfo

import jwt
import pytest
from sqlalchemy import create_engine, text

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="set TEST_DATABASE_URL (a separate test database) to run the API tests",
)

PARENT_PASSWORD = "parentpass1"
PROVIDER_PASSWORD = "providerpass1"
D = datetime.timedelta

# Every protected route must be listed here. test_every_protected_route_is_classified
# fails when someone adds a new endpoint without deciding who may call it.
PARENT_ONLY = {
    ("POST", "/account/delete"),
    ("POST", "/children"),
    ("GET", "/children"),
    ("GET", "/children/{child_id}"),
    ("PATCH", "/children/{child_id}"),
    ("DELETE", "/children/{child_id}"),
    ("GET", "/children/{child_id}/schedule"),
    ("PUT", "/children/{child_id}/history"),
    ("PATCH", "/records/{record_id}"),
    ("POST", "/children/{child_id}/access-codes"),
    ("GET", "/children/{child_id}/access-codes"),
    ("POST", "/access-codes/{grant_id}/revoke"),
    ("GET", "/children/{child_id}/access-log"),
    ("GET", "/children/{child_id}/report"),
    ("GET", "/reports/upcoming"),
}
PROVIDER_ONLY = {
    ("POST", "/access/redeem"),
    ("GET", "/provider/grants"),
    ("GET", "/provider/children/{child_id}"),
    ("POST", "/provider/children/{child_id}/doses"),
    ("POST", "/provider/children/{child_id}/doses/check"),
    ("GET", "/provider/children/{child_id}/report"),
    ("GET", "/provider/reports/facility-doses"),
}
ANY_LOGGED_IN = {
    ("GET", "/auth/me"),
    ("POST", "/account/change-password"),
}


class World:
    """Users and a child created for the tests, removed afterwards."""


@pytest.fixture(scope="module")
def world():
    from fastapi.testclient import TestClient

    from app.main import app
    from app.security import hash_password

    w = World()
    w.app = app
    w.client = TestClient(app)
    w.engine = create_engine(
        os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+psycopg://", 1)
    )
    w.tag = uuid.uuid4().hex[:8].translate(str.maketrans("0123456789", "ghijklmnop"))
    w.today = datetime.datetime.now(ZoneInfo("Africa/Nairobi")).date()

    def email(name):
        # the app stores emails in lower case
        return f"pytest-{w.tag}-{name}@example.com".lower()

    w.email = email
    with w.engine.begin() as conn:
        w.facility_id = conn.execute(
            text("INSERT INTO facilities (name, county) VALUES (:n, 'Test') RETURNING facility_id"),
            {"n": f"pytest facility {w.tag}"},
        ).scalar()
        for name in ("prov1", "prov2", "prov3"):
            conn.execute(
                text(
                    "INSERT INTO users (full_name, email, password_hash, role, facility_id) "
                    "VALUES (:n, :e, :h, 'provider', :f)"
                ),
                {"n": f"Test {name}", "e": email(name), "h": hash_password(PROVIDER_PASSWORD), "f": w.facility_id},
            )
    for name in ("parentA", "parentB", "locktest"):
        r = w.client.post(
            "/auth/register",
            json={"full_name": f"Test {name}", "email": email(name), "password": PARENT_PASSWORD},
        )
        assert r.status_code == 201, r.text

    def login(name, role="parent", password=None):
        r = w.client.post(
            "/auth/login",
            json={
                "email": email(name),
                "password": password or (PARENT_PASSWORD if role == "parent" else PROVIDER_PASSWORD),
                "role": role,
            },
        )
        return r

    def headers(name, role="parent"):
        r = login(name, role)
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    w.login = login
    w.headers = headers
    w.A = headers("parentA")
    w.B = headers("parentB")
    w.P1 = headers("prov1", "provider")
    w.P2 = headers("prov2", "provider")

    dob = w.today - D(days=30)
    w.dob = dob
    child = w.client.post("/children", headers=w.A, json={"name": "Test child", "date_of_birth": str(dob)})
    assert child.status_code == 201, child.text
    w.child_id = child.json()["child_id"]

    def one(sql, **params):
        with w.engine.connect() as conn:
            return conn.execute(text(sql), params).scalar()

    w.one = one
    w.record_id = lambda code, dose, child_id=None: one(
        "SELECT rec.record_id FROM vaccination_records rec "
        "JOIN schedule_rules r USING (rule_id) JOIN vaccines v USING (vaccine_id) "
        "WHERE rec.child_id = :c AND v.code = :code AND r.dose_number = :d",
        c=child_id or w.child_id, code=code, d=dose,
    )

    yield w

    with w.engine.begin() as conn:
        like = f"pytest-{w.tag}-%"
        conn.execute(text("DELETE FROM audit_log WHERE user_id IN (SELECT user_id FROM users WHERE email LIKE :l) "
                          "OR child_id IN (SELECT child_id FROM children WHERE parent_id IN "
                          "(SELECT user_id FROM users WHERE email LIKE :l))"), {"l": like})
        conn.execute(text("DELETE FROM users WHERE email LIKE :l AND role = 'parent'"), {"l": like})
        conn.execute(text("DELETE FROM users WHERE email LIKE :l"), {"l": like})
        conn.execute(text("DELETE FROM facilities WHERE facility_id = :f"), {"f": w.facility_id})


def protected_routes(app):
    routes = set()
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            if operation.get("security"):
                routes.add((method.upper(), path))
    return routes


def url_for(path):
    return re.sub(r"\{[^}]+\}", "1", path)


def call(client, method, path, **kwargs):
    return client.request(method, url_for(path), **kwargs)


# ---------- every protected route is classified and guarded ----------
def test_every_protected_route_is_classified(world):
    assert protected_routes(world.app) == PARENT_ONLY | PROVIDER_ONLY | ANY_LOGGED_IN


@pytest.mark.parametrize("method,path", sorted(PARENT_ONLY | PROVIDER_ONLY | ANY_LOGGED_IN))
def test_no_token_is_refused_with_401(world, method, path):
    assert call(world.client, method, path, json={}).status_code == 401


@pytest.mark.parametrize("method,path", sorted(PARENT_ONLY))
def test_provider_token_is_refused_on_parent_routes(world, method, path):
    assert call(world.client, method, path, json={}, headers=world.P1).status_code == 403


@pytest.mark.parametrize("method,path", sorted(PROVIDER_ONLY))
def test_parent_token_is_refused_on_provider_routes(world, method, path):
    assert call(world.client, method, path, json={}, headers=world.A).status_code == 403


# ---------- a parent cannot reach another parent's data ----------
def test_another_parent_gets_404_on_every_child_route(world):
    c, B, cid = world.client, world.B, world.child_id
    rid = world.record_id("BCG", 1)
    requests = [
        ("GET", f"/children/{cid}", None),
        ("PATCH", f"/children/{cid}", {"name": "Hacked"}),
        ("DELETE", f"/children/{cid}", None),
        ("GET", f"/children/{cid}/schedule", None),
        ("PUT", f"/children/{cid}/history", {"items": [{"record_id": rid, "state": "not_sure"}]}),
        ("POST", f"/children/{cid}/access-codes", None),
        ("GET", f"/children/{cid}/access-codes", None),
        ("GET", f"/children/{cid}/access-log", None),
        ("GET", f"/children/{cid}/report", None),
        ("PATCH", f"/records/{rid}", {"state": "undo"}),
    ]
    for method, path, body in requests:
        r = c.request(method, path, headers=B, json=body) if body is not None else c.request(method, path, headers=B)
        assert r.status_code == 404, f"{method} {path} gave {r.status_code}"
    assert c.get(f"/children/{cid}", headers=world.A).status_code == 200      # still intact


def test_another_parent_cannot_revoke_a_code(world):
    grant = world.client.post(f"/children/{world.child_id}/access-codes", headers=world.A).json()
    assert world.client.post(f"/access-codes/{grant['grant_id']}/revoke", headers=world.B).status_code == 404
    assert world.client.post(f"/access-codes/{grant['grant_id']}/revoke", headers=world.A).status_code == 204


# ---------- providers see only what they were given ----------
def test_provider_without_a_valid_code_is_refused(world):
    c, cid = world.client, world.child_id
    rid = world.record_id("BCG", 1)
    body = {"record_id": rid, "administered_date": str(world.today)}
    assert c.get(f"/provider/children/{cid}", headers=world.P1).status_code == 404
    assert c.get(f"/provider/children/{cid}/report", headers=world.P1).status_code == 404
    assert c.post(f"/provider/children/{cid}/doses", headers=world.P1, json=body).status_code == 404
    assert c.post(f"/provider/children/{cid}/doses/check", headers=world.P1, json=body).status_code == 404
    assert c.get("/provider/children/999999", headers=world.P1).status_code == 404
    assert c.get("/provider/grants", headers=world.P1).json() == []


def test_access_code_lifecycle_expiry_and_one_time_use(world):
    c, cid = world.client, world.child_id
    code = c.post(f"/children/{cid}/access-codes", headers=world.A).json()
    assert re.fullmatch(r"\d{6}", code["code"])
    assert c.post("/access/redeem", headers=world.P1, json={"code": code["code"]}).status_code == 200
    assert c.post("/access/redeem", headers=world.P2, json={"code": code["code"]}).status_code == 400   # one-time
    assert c.get(f"/provider/children/{cid}", headers=world.P1).status_code == 200
    assert c.get(f"/provider/children/{cid}", headers=world.P2).status_code == 404
    # expiry
    with world.engine.begin() as conn:
        conn.execute(text("UPDATE access_grants SET expires_at = now() - interval '1 minute' WHERE grant_id = :g"),
                     {"g": code["grant_id"]})
    assert c.get(f"/provider/children/{cid}", headers=world.P1).status_code == 404
    # a new code, then revoke
    fresh = c.post(f"/children/{cid}/access-codes", headers=world.A).json()
    assert c.post("/access/redeem", headers=world.P1, json={"code": fresh["code"]}).status_code == 200
    assert c.get(f"/provider/children/{cid}", headers=world.P1).status_code == 200
    assert c.post(f"/access-codes/{fresh['grant_id']}/revoke", headers=world.A).status_code == 204
    assert c.get(f"/provider/children/{cid}", headers=world.P1).status_code == 404
    assert c.post("/access/redeem", headers=world.P1, json={"code": fresh["code"]}).status_code == 400


def test_wrong_codes_lock_the_provider_out(world):
    c = world.client
    prov3 = world.headers("prov3", "provider")
    codes = [c.post("/access/redeem", headers=prov3, json={"code": "000000"}).status_code for _ in range(6)]
    assert codes == [400, 400, 400, 400, 400, 423]


# ---------- passwords and tokens ----------
def test_wrong_password_locks_the_account_after_five_attempts(world):
    c = world.client
    codes = [world.login("locktest", "parent", "wrong-password").status_code for _ in range(7)]
    assert codes == [401, 401, 401, 401, 401, 423, 423]
    assert world.login("locktest", "parent").status_code == 423      # even the right password


def test_login_errors_do_not_reveal_which_part_was_wrong(world):
    c = world.client
    unknown = c.post("/auth/login", json={"email": world.email("nobody"), "password": "x" * 9, "role": "parent"})
    wrong_pw = world.login("parentA", "parent", "wrong-password")
    wrong_role = world.login("parentA", "provider")
    assert {r.status_code for r in (unknown, wrong_pw, wrong_role)} == {401}
    assert unknown.json() == wrong_pw.json() == wrong_role.json()


def test_passwords_are_stored_as_salted_hashes(world):
    for name in ("parentA", "parentB", "prov1"):
        stored = world.one("SELECT password_hash FROM users WHERE email = :e", e=world.email(name))
        assert stored.startswith("$argon2id$")
        assert PARENT_PASSWORD not in stored and PROVIDER_PASSWORD not in stored
    hashes = {world.one("SELECT password_hash FROM users WHERE email = :e", e=world.email(n)) for n in ("parentA", "parentB")}
    assert len(hashes) == 2          # same password, different salt


def test_bad_tokens_are_refused(world):
    from app.security import ALGORITHM, SECRET_KEY

    c = world.client
    user_id = world.one("SELECT user_id FROM users WHERE email = :e", e=world.email("parentA"))
    now = datetime.datetime.now(datetime.timezone.utc)

    def token(key=SECRET_KEY, exp=now + D(minutes=5), sub=str(user_id), algorithm=ALGORITHM):
        return {"Authorization": "Bearer " + jwt.encode({"sub": sub, "role": "parent", "exp": exp}, key, algorithm=algorithm)}

    assert c.get("/auth/me", headers=token()).status_code == 200                       # control
    assert c.get("/auth/me", headers=token(exp=now - D(minutes=1))).status_code == 401  # expired
    assert c.get("/auth/me", headers=token(key="x" * 40)).status_code == 401            # wrong key
    assert c.get("/auth/me", headers=token(sub="999999999")).status_code == 401         # unknown user
    assert c.get("/auth/me", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401
    tampered = world.A["Authorization"][:-3] + "abc"
    assert c.get("/auth/me", headers={"Authorization": tampered}).status_code == 401
    assert c.get("/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401


def test_deleted_account_loses_access_at_once(world):
    c = world.client
    r = c.post("/auth/register", json={"full_name": "Temp", "email": world.email("temp"), "password": PARENT_PASSWORD})
    assert r.status_code == 201
    headers = world.headers("temp")
    child = c.post("/children", headers=headers, json={"name": "T", "date_of_birth": str(world.today)}).json()["child_id"]
    assert c.post("/account/delete", headers=headers, json={"password": "wrong-password"}).status_code == 400
    assert c.post("/account/delete", headers=headers, json={"password": PARENT_PASSWORD}).status_code == 204
    assert c.get("/auth/me", headers=headers).status_code == 401
    assert world.one("SELECT count(*) FROM children WHERE child_id = :c", c=child) == 0
    assert world.one("SELECT count(*) FROM vaccination_records WHERE child_id = :c", c=child) == 0


# ---------- dose protection (FR12) ----------
def test_provider_recorded_doses_are_protected(world):
    c, cid = world.client, world.child_id
    code = c.post(f"/children/{cid}/access-codes", headers=world.A).json()["code"]
    assert c.post("/access/redeem", headers=world.P1, json={"code": code}).status_code == 200
    bcg, opv0 = world.record_id("BCG", 1), world.record_id("OPV", 0)
    # the parent reports OPV 0; the provider records BCG
    assert c.patch(f"/records/{opv0}", headers=world.A, json={"state": "given", "administered_date": str(world.dob)}).status_code == 200
    r = c.post(f"/provider/children/{cid}/doses", headers=world.P1, json={"record_id": bcg, "administered_date": str(world.dob), "batch_number": "T-1"})
    assert r.status_code == 200
    assert c.post(f"/provider/children/{cid}/doses", headers=world.P1, json={"record_id": opv0, "administered_date": str(world.today)}).status_code == 409
    assert c.post(f"/provider/children/{cid}/doses", headers=world.P1, json={"record_id": bcg, "administered_date": str(world.today)}).status_code == 409
    assert c.patch(f"/records/{bcg}", headers=world.A, json={"state": "undo"}).status_code == 403
    assert c.put(f"/children/{cid}/history", headers=world.A, json={"items": [{"record_id": bcg, "state": "not_given"}]}).status_code == 403
    schedule = c.get(f"/children/{cid}/schedule", headers=world.A).json()
    sources = {i["vaccine_code"] + str(i["dose_number"]): i["source"] for i in schedule["given"]}
    assert sources == {"BCG1": "provider-recorded", "OPV0": "parent-reported"}


# ---------- audit log (NFR2) ----------
def test_every_provider_read_and_write_is_logged(world):
    c, cid = world.client, world.child_id
    fresh = c.post(f"/children/{cid}/access-codes", headers=world.A).json()

    def count(action):
        return world.one("SELECT count(*) FROM audit_log WHERE action = :a AND child_id = :c", a=action, c=cid)

    before = {a: count(a) for a in ("GRANT_CREATED", "GRANT_REDEEMED", "RECORD_VIEWED", "DOSE_RECORDED", "GRANT_REVOKED")}
    assert c.post("/access/redeem", headers=world.P2, json={"code": fresh["code"]}).status_code == 200
    assert c.get(f"/provider/children/{cid}", headers=world.P2).status_code == 200
    assert c.get(f"/provider/children/{cid}/report", headers=world.P2).status_code == 200
    dpt1 = world.record_id("DPT_HEPB_HIB", 1)
    r = c.post(f"/provider/children/{cid}/doses", headers=world.P2, json={"record_id": dpt1, "administered_date": str(world.today)})
    assert r.status_code == 200
    assert c.post(f"/access-codes/{fresh['grant_id']}/revoke", headers=world.A).status_code == 204
    after = {a: count(a) for a in before}
    assert after["GRANT_REDEEMED"] - before["GRANT_REDEEMED"] == 1
    assert after["RECORD_VIEWED"] - before["RECORD_VIEWED"] == 2
    assert after["DOSE_RECORDED"] - before["DOSE_RECORDED"] == 1
    assert after["GRANT_REVOKED"] - before["GRANT_REVOKED"] == 1
    # a check (preview) writes nothing
    dpt2 = world.record_id("DPT_HEPB_HIB", 2)
    again = c.post(f"/children/{cid}/access-codes", headers=world.A).json()
    c.post("/access/redeem", headers=world.P2, json={"code": again["code"]})
    n = count("DOSE_RECORDED")
    assert c.post(f"/provider/children/{cid}/doses/check", headers=world.P2, json={"record_id": dpt2, "administered_date": str(world.today)}).status_code == 200
    assert count("DOSE_RECORDED") == n
    # the parent can see who did what, and no access code is ever written to the log
    log = c.get(f"/children/{cid}/access-log", headers=world.A).json()
    assert {"GRANT_REDEEMED", "RECORD_VIEWED", "DOSE_RECORDED"} <= {i["action"] for i in log}
    assert world.one(
        "SELECT count(*) FROM audit_log WHERE child_id = :c AND detail ~ '(^|[^0-9])[0-9]{6}([^0-9]|$)'", c=cid
    ) == 0


# ---------- accuracy through the API (NFR7) ----------
def test_added_child_gets_the_part_b_schedule(world):
    c = world.client
    dob = world.today - D(days=30)
    child = c.post("/children", headers=world.B, json={"name": "Schedule check", "date_of_birth": str(dob)}).json()["child_id"]
    schedule = c.get(f"/children/{child}/schedule", headers=world.B).json()
    items = {(i["vaccine_code"], i["dose_number"]): i for tab in schedule.values() for i in tab}
    assert len(items) == 20                                    # national doses only
    assert items[("BCG", 1)]["due_date"] == str(dob)
    assert items[("OPV", 0)]["due_date"] == str(dob)
    assert items[("DPT_HEPB_HIB", 1)]["due_date"] == str(dob + D(weeks=6))
    assert items[("DPT_HEPB_HIB", 2)]["due_date"] == str(dob + D(weeks=10))
    assert items[("OPV", 3)]["due_date"] == str(dob + D(weeks=14))
    assert items[("VIT_A", 1)]["category"] == "supplement"
    assert ("MALARIA", 1) not in items and ("TCV", 1) not in items and ("IPV", 2) not in items
    assert {i["status"] for i in schedule["not_sure"]} == {"not_sure"}
    assert all(i["due_date"] < str(world.today) for i in schedule["not_sure"])
    assert all(i["due_date"] >= str(world.today) for i in schedule["upcoming"])
