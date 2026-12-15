import os

os.environ["DATABASE_URL"] = "sqlite:///./test_smoke.sqlite3"

from fastapi.testclient import TestClient  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
import app.models  # noqa: E402,F401
from app.main import app as fastapi_app  # noqa: E402


def test_health_register_login_profile():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    client = TestClient(fastapi_app)

    assert client.get("/health").json()["status"] == "ok"

    body = {"email": "Maira@example.com", "full_name": "Maira", "password": "supersecret1"}
    r = client.post("/api/v1/auth/register", json=body)
    assert r.status_code == 201, r.text
    assert client.post("/api/v1/auth/register", json=body).status_code == 409

    r = client.post("/api/v1/auth/login", json={"email": "maira@example.com", "password": "supersecret1"})
    token = r.json()["access_token"]

    r = client.get("/api/v1/profile", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Maira"
    assert r.json()["total_points"] == 0

    assert client.get("/api/v1/profile").status_code == 401
