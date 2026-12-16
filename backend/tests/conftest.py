"""Test setup.

SAFETY: tests NEVER touch your real database or Gemini.
- They use a throw-away SQLite file (or TEST_DATABASE_URL if you set one, and its name must contain 'test').
- Any real Gemini HTTP call is blocked; AI answers come from a deterministic fake.
"""
import itertools
import os

_test_url = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_lms.sqlite3")
if not _test_url.startswith("sqlite") and "test" not in _test_url.rsplit("/", 1)[-1].lower():
    raise RuntimeError("TEST_DATABASE_URL must point to a database whose name contains 'test' (tests wipe all tables!)")
os.environ["DATABASE_URL"] = _test_url
os.environ["GEMINI_API_KEY"] = "test-key-not-real"
os.environ["GEMINI_MIN_INTERVAL_SECONDS"] = "0"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.core import ratelimit  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
from app.schemas import ai as ai_schemas  # noqa: E402
from app.services import ai_service  # noqa: E402


# The real functions, saved before any test replaces them (used by test_ai_service.py)
REAL_GENERATE_TEXT = ai_service.generate_text
REAL_GENERATE_JSON = ai_service.generate_json


class FakeAI:
    """Deterministic stand-in for Gemini. Every MCQ it makes is unique, like a real generator."""

    def __init__(self):
        self.counter = itertools.count(1)
        self.calls: list[str] = []
        self.fail = False  # set True to simulate Gemini being down

    def text(self, prompt, system=None, temperature=0.7):
        self.calls.append("text")
        if self.fail:
            raise ai_service.AIServiceError("fake outage")
        n = next(self.counter)
        return (
            f"Intro paragraph number {n} explaining the lesson in a friendly way so students understand.\n\n"
            f"## Example\n```python\nprint('hello {n}')\n```\nThis prints a greeting.\n\n## Key Takeaways\n- one\n- two\n- three"
        )

    def json(self, prompt, schema, system=None, temperature=0.8):
        self.calls.append(schema.__name__)
        if self.fail:
            raise ai_service.AIServiceError("fake outage")
        name = schema.__name__
        if name == "CourseOutline":
            return ai_schemas.CourseOutline(
                title="Fake Course",
                description="A fake course.",
                modules=[
                    ai_schemas.OutlineModule(title=f"Module {m}", pages=[ai_schemas.OutlinePage(title=f"Lesson {m}.{p}") for p in (1, 2)])
                    for m in (1, 2)
                ],
            )
        if name == "MCQBatch":
            qs = []
            for _ in range(10):
                n = next(self.counter)
                qs.append(
                    ai_schemas.GeneratedMCQ(
                        page_index=n % 2,
                        question=f"What is the answer to unique question {n}?",
                        options=[f"A{n}", f"B{n}", f"C{n}", f"D{n}"],
                        correct_index=n % 4,
                        explanation=f"Because {n}.",
                    )
                )
            return ai_schemas.MCQBatch(questions=qs)
        if name == "ProjectDraft":
            return ai_schemas.ProjectDraft(
                title="Build a thing",
                brief="## Goal\nBuild it.",
                rubric=[ai_schemas.RubricItem(criterion="Correctness", max=60), ai_schemas.RubricItem(criterion="Code quality", max=40)],
                difficulty=2,
            )
        if name == "ProjectReview":
            return ai_schemas.ProjectReview(
                criteria=[
                    ai_schemas.CriterionReview(criterion="Correctness", score=999, comment="Works."),  # over max on purpose: must be clamped
                    ai_schemas.CriterionReview(criterion="code quality", score=20, comment="Okay."),  # different case on purpose
                ],
                summary="Good effort.",
                improvements=["Add tests"],
            )
        raise AssertionError(f"FakeAI does not know schema {name}")


@pytest.fixture(autouse=True)
def fake_ai(monkeypatch):
    fake = FakeAI()
    monkeypatch.setattr(ai_service, "generate_text", fake.text)
    monkeypatch.setattr(ai_service, "generate_json", fake.json)

    def _blocked(*a, **k):
        raise AssertionError("Tests must never call the real Gemini API")

    monkeypatch.setattr(ai_service, "_post", _blocked)
    return fake


@pytest.fixture(autouse=True)
def clean_db():
    ratelimit.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    return TestClient(fastapi_app)


def make_user(client: TestClient, email="maira@example.com", name="Maira Test", password="supersecret1") -> dict:
    r = client.post("/api/v1/auth/register", json={"email": email, "full_name": name, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return make_user(client)


@pytest.fixture
def auth2(client):
    return make_user(client, email="second@example.com", name="Second User")


@pytest.fixture
def course(db):
    """A seeded 2-module / 4-page course (built through the real notes service with the fake AI)."""
    from app.services import notes_service

    course, stats = notes_service.generate_course(db, "Fake Course", num_modules=2, pages_per_module=2)
    assert stats["generated"] == 4 and stats["failed"] == 0
    return course


def all_page_ids(client, slug="fake-course") -> list[int]:
    detail = client.get(f"/api/v1/courses/{slug}").json()
    return [p["id"] for m in detail["modules"] for p in m["pages"]]


@pytest.fixture
def real_ai(monkeypatch):
    """Use the REAL ai_service logic (retries, JSON cleaning) with a mocked HTTP layer."""
    monkeypatch.setattr(ai_service, "generate_text", REAL_GENERATE_TEXT)
    monkeypatch.setattr(ai_service, "generate_json", REAL_GENERATE_JSON)
    monkeypatch.setattr(ai_service.time, "sleep", lambda *_: None)
    return ai_service
