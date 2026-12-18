from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.security import ALGORITHM, create_password_reset_token


def test_google_login_creates_new_user(client, db, monkeypatch):
    monkeypatch.setattr(
        "app.api.v1.auth.verify_google_id_token",
        lambda token, client_id: {
            "sub": "google-new-123",
            "email": "Google.User@example.com",
            "email_verified": True,
            "name": "Google User",
        },
    )
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client")

    r = client.post("/api/v1/auth/google", json={"id_token": "valid-token"})
    assert r.status_code == 200
    assert r.json()["access_token"]

    from sqlalchemy import select
    from app.models.user import User

    user = db.scalar(select(User).where(User.email == "google.user@example.com"))
    assert user is not None
    assert user.google_id == "google-new-123"
    assert user.auth_provider == "google"
    assert user.hashed_password is None


def test_google_login_links_existing_user(client, monkeypatch, db):
    register = client.post(
        "/api/v1/auth/register",
        json={"email": "linked@example.com", "full_name": "Linked User", "password": "supersecret1"},
    )
    assert register.status_code == 201

    monkeypatch.setattr(
        "app.api.v1.auth.verify_google_id_token",
        lambda token, client_id: {
            "sub": "google-linked-123",
            "email": "linked@example.com",
            "email_verified": True,
            "name": "Linked User",
        },
    )
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client")

    r = client.post("/api/v1/auth/google", json={"id_token": "valid-token"})
    assert r.status_code == 200

    from sqlalchemy import select
    from app.models.user import User

    user = db.scalar(select(User).where(User.email == "linked@example.com"))
    assert user.google_id == "google-linked-123"
    assert user.auth_provider == "local"
    assert user.hashed_password is not None


def test_google_login_requires_verified_valid_token(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client")
    monkeypatch.setattr(
        "app.api.v1.auth.verify_google_id_token",
        lambda token, client_id: (_ for _ in ()).throw(ValueError("invalid")),
    )
    r = client.post("/api/v1/auth/google", json={"id_token": "invalid"})
    assert r.status_code == 401

    monkeypatch.setattr(
        "app.api.v1.auth.verify_google_id_token",
        lambda token, client_id: {
            "sub": "google-123",
            "email": "unverified@example.com",
            "email_verified": False,
        },
    )
    r = client.post("/api/v1/auth/google", json={"id_token": "unverified"})
    assert r.status_code == 401


def test_change_password_success_and_wrong_current_password(client, auth):
    r = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "supersecret1", "new_password": "newsecret123"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json() == {"message": "Password updated successfully."}
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "maira@example.com", "password": "newsecret123"},
    ).status_code == 200

    r = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong-password", "new_password": "anothersecret123"},
        headers=auth,
    )
    assert r.status_code == 400


def test_change_password_rejects_google_only_user(client, db):
    from app.models.user import User

    google_user = User(
        email="google-only@example.com",
        full_name="Google Only",
        hashed_password=None,
        auth_provider="google",
        google_id="google-only-123",
    )
    db.add(google_user)
    db.commit()
    db.refresh(google_user)

    from app.core.security import create_access_token

    headers = {"Authorization": f"Bearer {create_access_token(str(google_user.id))}"}
    r = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "whatever", "new_password": "newsecret123"},
        headers=headers,
    )
    assert r.status_code == 400


def test_change_password_rejects_same_password(client, auth):
    r = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "supersecret1", "new_password": "supersecret1"},
        headers=auth,
    )
    assert r.status_code == 400


def test_forgot_password_same_response_existing_and_unknown(client, auth, monkeypatch):
    sent = []
    monkeypatch.setattr(
        "app.api.v1.auth.send_password_reset_email",
        lambda email, token: sent.append((email, token)) or True,
    )
    existing = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "maira@example.com"},
    )
    unknown = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "unknown@example.com"},
    )
    assert existing.status_code == 200
    assert unknown.status_code == 200
    assert existing.json() == unknown.json()
    assert len(sent) == 1
    assert sent[0][0] == "maira@example.com"


def test_reset_password_valid_and_login_with_new_password(client, auth):
    token = create_password_reset_token("1")
    r = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "resetsecret123"},
    )
    assert r.status_code == 200
    assert r.json() == {"message": "Password has been reset successfully."}
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "maira@example.com", "password": "resetsecret123"},
    ).status_code == 200


@pytest.mark.parametrize("token", ["not-a-jwt", ""])
def test_reset_password_rejects_invalid_tokens(client, token):
    r = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "resetsecret123"},
    )
    assert r.status_code == 400


def test_reset_password_rejects_expired_and_wrong_type(client):
    expired = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            "type": "password_reset",
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    wrong_type = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
            "type": "access",
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    for token in (expired, wrong_type):
        r = client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "resetsecret123"},
        )
        assert r.status_code == 400
