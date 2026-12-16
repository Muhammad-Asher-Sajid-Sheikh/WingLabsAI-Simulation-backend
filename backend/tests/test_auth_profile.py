import datetime as dt

from sqlalchemy import select

from app.models.user import User
from app.utils.time import today_in_tz
from tests.conftest import make_user


def test_register_login_profile(client):
    body = {"email": "Maira@Example.com", "full_name": "  Maira  ", "password": "supersecret1"}
    r = client.post("/api/v1/auth/register", json=body)
    assert r.status_code == 201
    assert client.post("/api/v1/auth/register", json=body).status_code == 409                      # duplicate
    assert client.post("/api/v1/auth/register", json={**body, "email": "MAIRA@example.com"}).status_code == 409  # case-insensitive

    r = client.post("/api/v1/auth/login", json={"email": "maira@example.com", "password": "supersecret1"})
    assert r.status_code == 200
    token = r.json()["access_token"]

    p = client.get("/api/v1/profile", headers={"Authorization": f"Bearer {token}"}).json()
    assert p["full_name"] == "Maira" and p["email"] == "maira@example.com"
    assert p["total_points"] == 0 and p["current_streak"] == 0 and p["active_today"] is False
    assert p["difficulty_level"] == 1 and p["level_name"] == "Beginner"


def test_bad_logins_and_validation(client):
    make_user(client)
    assert client.post("/api/v1/auth/login", json={"email": "maira@example.com", "password": "wrong-pass"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "supersecret1"}).status_code == 401
    assert client.post("/api/v1/auth/register", json={"email": "x@y.com", "full_name": "X", "password": "short"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={"email": "not-an-email", "full_name": "X", "password": "supersecret1"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={"email": "z@y.com", "full_name": "", "password": "supersecret1"}).status_code == 422


def test_password_is_hashed_and_token_tamper_rejected(client, db):
    headers = make_user(client)
    user = db.scalar(select(User).where(User.email == "maira@example.com"))
    assert user.hashed_password != "supersecret1" and user.hashed_password.startswith("$2")
    bad = {"Authorization": headers["Authorization"][:-3] + "abc"}
    assert client.get("/api/v1/profile", headers=bad).status_code == 401
    assert client.get("/api/v1/profile", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_update_profile_name_and_timezone(client, auth):
    r = client.patch("/api/v1/profile", json={"full_name": "Maira Khan", "timezone": "Asia/Dubai"}, headers=auth)
    assert r.status_code == 200 and r.json()["full_name"] == "Maira Khan" and r.json()["timezone"] == "Asia/Dubai"
    assert client.patch("/api/v1/profile", json={"timezone": "Mars/Phobos"}, headers=auth).status_code == 422
    assert client.patch("/api/v1/profile", json={"full_name": ""}, headers=auth).status_code == 422


def test_timezone_helper_never_crashes():
    assert isinstance(today_in_tz("Not/AZone"), dt.date)   # falls back instead of raising (Windows without tzdata)
    assert isinstance(today_in_tz("Asia/Karachi"), dt.date)
