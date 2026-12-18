"""Tests for the Unity endpoints: GET /simulation/users and POST /simulation/scores."""
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.simulation import SimulationScenarioResult, SimulationScore
from app.models.user import User
from tests.conftest import make_user

KEY = "test-sim-key"
USERS = "/api/v1/simulation/users"
SCORES = "/api/v1/simulation/scores"
SCENARIO_RESULTS = "/api/v1/simulation/scenario-results"


@pytest.fixture
def sim(monkeypatch):
    """Configure the shared secret for the test and return the headers Unity would send."""
    monkeypatch.setattr(settings, "SIM_API_KEY", KEY)
    return {"X-API-Key": KEY}


def _user_id(client, sim, email):
    users = client.get(USERS, headers=sim).json()
    return next(u["id"] for u in users if u["email"] == email)


# ---------- API key protection ----------

def test_endpoints_need_the_api_key(client, sim):
    make_user(client)
    assert client.get(USERS).status_code == 401
    assert client.get(USERS, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post(SCORES, json={"user_id": 1, "score": 10}).status_code == 401
    assert client.post(SCORES, json={"user_id": 1, "score": 10}, headers={"X-API-Key": "wrong"}).status_code == 401
    # a normal user JWT is NOT accepted instead of the key
    jwt_headers = make_user(client, email="other@example.com", name="Other")
    assert client.get(USERS, headers=jwt_headers).status_code == 401


def test_refuses_everything_when_key_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "SIM_API_KEY", "")
    assert client.get(USERS, headers={"X-API-Key": ""}).status_code == 503
    assert client.get(USERS, headers={"X-API-Key": "anything"}).status_code == 503


# ---------- GET /simulation/users ----------

def test_list_users_empty_then_filled(client, sim):
    assert client.get(USERS, headers=sim).json() == []
    make_user(client, email="ali@example.com", name="Ali Khan")
    make_user(client, email="sara@example.com", name="Sara Ahmed")
    r = client.get(USERS, headers=sim)
    assert r.status_code == 200
    users = r.json()
    assert [u["full_name"] for u in users] == ["Ali Khan", "Sara Ahmed"]
    assert [u["email"] for u in users] == ["ali@example.com", "sara@example.com"]
    assert all(isinstance(u["id"], int) for u in users)


def test_list_users_never_leaks_secrets(client, sim):
    make_user(client)
    user = client.get(USERS, headers=sim).json()[0]
    assert set(user.keys()) == {"id", "full_name", "email"}


def test_inactive_users_are_hidden(client, sim, db):
    make_user(client, email="gone@example.com", name="Gone")
    make_user(client, email="here@example.com", name="Here")
    db.scalar(select(User).where(User.email == "gone@example.com")).is_active = False
    db.commit()
    names = [u["full_name"] for u in client.get(USERS, headers=sim).json()]
    assert names == ["Here"]


# ---------- POST /simulation/scores ----------

def test_post_score_happy_path(client, sim, db):
    make_user(client, email="ali@example.com", name="Ali Khan")
    uid = _user_id(client, sim, "ali@example.com")
    r = client.post(SCORES, json={"user_id": uid, "user_name": "Ali Khan", "email": "ali@example.com", "score": 1234.5}, headers=sim)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["user_id"] == uid and body["user_name"] == "Ali Khan"
    assert body["score"] == 1234.5 and body["best_score"] == 1234.5 and body["is_personal_best"] is True
    assert body["id"] > 0 and body["created_at"]

    rows = db.scalars(select(SimulationScore)).all()
    assert len(rows) == 1
    assert rows[0].user_id == uid and rows[0].score == 1234.5
    assert rows[0].player_name == "Ali Khan" and rows[0].player_email == "ali@example.com"


def test_only_user_id_and_score_are_required(client, sim):
    make_user(client)
    uid = _user_id(client, sim, "maira@example.com")
    assert client.post(SCORES, json={"user_id": uid, "score": 0}, headers=sim).status_code == 201  # 0 is a valid score


def test_unity_style_blank_strings_are_accepted(client, sim):
    """Unity's JsonUtility sends "" instead of null for a missing email/name."""
    make_user(client)
    uid = _user_id(client, sim, "maira@example.com")
    r = client.post(SCORES, json={"user_id": uid, "user_name": "", "email": "  ", "score": 50}, headers=sim)
    assert r.status_code == 201, r.text


def test_name_and_email_come_from_our_database_not_the_client(client, sim, db):
    make_user(client, email="ali@example.com", name="Ali Khan")
    uid = _user_id(client, sim, "ali@example.com")
    r = client.post(SCORES, json={"user_id": uid, "user_name": "Fake Name", "email": "ALI@example.com", "score": 5}, headers=sim)
    assert r.status_code == 201                                  # email match is case-insensitive
    assert r.json()["user_name"] == "Ali Khan"
    assert db.scalars(select(SimulationScore)).one().player_name == "Ali Khan"


def test_personal_best_tracking_and_history_is_kept(client, sim, db):
    make_user(client)
    uid = _user_id(client, sim, "maira@example.com")

    def post(score):
        r = client.post(SCORES, json={"user_id": uid, "score": score}, headers=sim)
        assert r.status_code == 201, r.text
        return r.json()

    a = post(100)
    assert (a["best_score"], a["is_personal_best"]) == (100, True)
    b = post(50)
    assert (b["best_score"], b["is_personal_best"]) == (100, False)
    c = post(100)                                                # equal to best is not a NEW best
    assert (c["best_score"], c["is_personal_best"]) == (100, False)
    d = post(150)
    assert (d["best_score"], d["is_personal_best"]) == (150, True)
    assert len(db.scalars(select(SimulationScore)).all()) == 4   # every attempt stored


def test_best_score_is_per_player(client, sim):
    make_user(client, email="a@example.com", name="A")
    make_user(client, email="b@example.com", name="B")
    a, b = _user_id(client, sim, "a@example.com"), _user_id(client, sim, "b@example.com")
    client.post(SCORES, json={"user_id": a, "score": 900}, headers=sim)
    r = client.post(SCORES, json={"user_id": b, "score": 10}, headers=sim)
    assert r.json()["best_score"] == 10 and r.json()["is_personal_best"] is True


def test_unknown_or_inactive_user_is_404_and_nothing_stored(client, sim, db):
    make_user(client)
    assert client.post(SCORES, json={"user_id": 9999, "score": 10}, headers=sim).status_code == 404
    uid = _user_id(client, sim, "maira@example.com")
    db.scalar(select(User).where(User.id == uid)).is_active = False
    db.commit()
    assert client.post(SCORES, json={"user_id": uid, "score": 10}, headers=sim).status_code == 404
    assert db.scalars(select(SimulationScore)).all() == []


def test_email_mismatch_is_409_and_nothing_stored(client, sim, db):
    make_user(client)
    uid = _user_id(client, sim, "maira@example.com")
    r = client.post(SCORES, json={"user_id": uid, "email": "someone.else@example.com", "score": 10}, headers=sim)
    assert r.status_code == 409
    assert db.scalars(select(SimulationScore)).all() == []


@pytest.mark.parametrize("bad_body", [
    {"user_id": 1},                                  # score missing
    {"score": 10},                                   # user_id missing
    {"user_id": 1, "score": -1},                     # negative
    {"user_id": 1, "score": 1e12},                   # absurdly large
    {"user_id": 1, "score": "abc"},                  # not a number
    {"user_id": 0, "score": 10},                     # ids start at 1
    {"user_id": "abc", "score": 10},                 # id not a number
    {"user_id": 1, "score": 10, "user_name": "x" * 121},  # name too long
])
def test_invalid_payloads_are_422_and_nothing_stored(client, sim, db, bad_body):
    make_user(client)
    assert client.post(SCORES, json=bad_body, headers=sim).status_code == 422
    assert db.scalars(select(SimulationScore)).all() == []


@pytest.mark.parametrize("raw", ['{"user_id": 1, "score": NaN}', '{"user_id": 1, "score": Infinity}'])
def test_nan_and_infinity_are_rejected(client, sim, db, raw):
    make_user(client)
    r = client.post(SCORES, content=raw, headers={**sim, "Content-Type": "application/json"})
    assert r.status_code == 422
    assert db.scalars(select(SimulationScore)).all() == []


def test_full_unity_flow_register_list_login_by_name_post_score(client, sim, db):
    """What Unity will do: fetch users, find the typed name, post the score with that user's id."""
    client.post("/api/v1/auth/register", json={"email": "pilot@example.com", "full_name": "Captain Pilot", "password": "supersecret1"})
    users = client.get(USERS, headers=sim).json()
    me = next(u for u in users if u["full_name"].lower() == "captain pilot")          # name-only "login"
    r = client.post(SCORES, json={"user_id": me["id"], "user_name": me["full_name"], "email": me["email"], "score": 777}, headers=sim)
    assert r.status_code == 201
    saved = db.scalars(select(SimulationScore)).one()
    assert saved.user_id == me["id"] and saved.score == 777


# ---------- POST /simulation/scenario-results ----------

def test_post_scenario_result_fetches_valid_user_id_and_saves(client, sim, db):
    """External/Unity client flow: GET users, choose an id, then POST scenario results."""
    make_user(client, email="pilot@example.com", name="Scenario Pilot")

    users = client.get(USERS, headers=sim)
    assert users.status_code == 200
    user_id = next(u["id"] for u in users.json() if u["email"] == "pilot@example.com")

    r = client.post(
        SCENARIO_RESULTS,
        json={"user_id": user_id, "scenario_id": 2, "score": 875.25, "notes": "  Good approach and recovery.  "},
        headers=sim,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["user_id"] == user_id
    assert body["scenario_id"] == 2
    assert body["score"] == 875.25
    assert body["notes"] == "Good approach and recovery."
    assert body["id"] > 0
    assert body["created_at"]

    saved = db.scalars(select(SimulationScenarioResult)).one()
    assert saved.user_id == user_id
    assert saved.scenario_id == 2
    assert saved.score == 875.25
    assert saved.notes == "Good approach and recovery."


@pytest.mark.parametrize("scenario_id", [0, 4])
def test_post_scenario_result_rejects_invalid_scenario_id(client, sim, db, scenario_id):
    make_user(client)
    user_id = _user_id(client, sim, "maira@example.com")

    r = client.post(
        SCENARIO_RESULTS,
        json={"user_id": user_id, "scenario_id": scenario_id, "score": 100, "notes": "Test"},
        headers=sim,
    )
    assert r.status_code == 422
    assert db.scalars(select(SimulationScenarioResult)).all() == []


def test_post_scenario_result_requires_api_key(client, sim):
    make_user(client)
    payload = {"user_id": 1, "scenario_id": 1, "score": 100, "notes": "Test"}

    assert client.post(SCENARIO_RESULTS, json=payload).status_code == 401
    assert client.post(
        SCENARIO_RESULTS,
        json=payload,
        headers={"X-API-Key": "wrong"},
    ).status_code == 401


def test_post_scenario_result_rejects_nonexistent_user(client, sim, db):
    r = client.post(
        SCENARIO_RESULTS,
        json={"user_id": 9999, "scenario_id": 3, "score": 100, "notes": "Test"},
        headers=sim,
    )
    assert r.status_code == 404
    assert db.scalars(select(SimulationScenarioResult)).all() == []