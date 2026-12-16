"""Race-condition tests (double clicks, two browser tabs). They need a real database that supports
row locks, so they only run on PostgreSQL:  TEST_DATABASE_URL=postgresql+psycopg://.../lms_test pytest"""
import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import engine
from app.main import app as fastapi_app
from app.models.progress import PageRead, PointsLedger
from app.models.quiz import Question
from tests.conftest import all_page_ids

pytestmark = pytest.mark.skipif(engine.dialect.name != "postgresql", reason="needs PostgreSQL row locking")


def run_parallel(fn, n):
    results, errors = [None] * n, []
    barrier = threading.Barrier(n)

    def worker(i):
        try:
            with TestClient(fastapi_app) as c:
                barrier.wait()
                results[i] = fn(c, i)
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors, errors
    return results


def test_same_page_read_in_parallel_awards_points_once(client, auth, course, db):
    pid = all_page_ids(client)[0]
    res = run_parallel(lambda c, i: c.post(f"/api/v1/progress/pages/{pid}/read", headers=auth), 8)
    assert all(r.status_code == 200 for r in res)
    bodies = [r.json() for r in res]
    assert sum(b["points_awarded"] for b in bodies) == 2          # exactly one request got the points
    assert sum(1 for b in bodies if not b["already_read"]) == 1
    assert client.get("/api/v1/profile", headers=auth).json()["total_points"] == 2
    assert len(db.scalars(select(PageRead)).all()) == 1 and len(db.scalars(select(PointsLedger)).all()) == 1


def test_different_pages_in_parallel_do_not_lose_points(client, auth, course, db):
    ids = all_page_ids(client)[:3]                                 # 3 of 4 pages: no completion bonus
    res = run_parallel(lambda c, i: c.post(f"/api/v1/progress/pages/{ids[i]}/read", headers=auth), 3)
    assert all(r.status_code == 200 for r in res)
    assert client.get("/api/v1/profile", headers=auth).json()["total_points"] == 6   # not 2 or 4 (lost update)
    assert len(db.scalars(select(PageRead)).all()) == 3
    assert sum(l.points for l in db.scalars(select(PointsLedger)).all()) == 6
    assert client.get("/api/v1/profile", headers=auth).json()["current_streak"] == 1


def test_double_click_on_submit_quiz_awards_points_once(client, auth, course, db):
    quiz = client.post("/api/v1/quiz/start", json={"course_slug": "fake-course"}, headers=auth).json()
    answers = [{"question_id": q["id"], "selected_index": db.get(Question, q["id"]).correct_index} for q in quiz["questions"]]
    res = run_parallel(lambda c, i: c.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": answers}, headers=auth), 4)
    codes = sorted(r.status_code for r in res)
    assert codes == [200, 409, 409, 409]
    assert client.get("/api/v1/profile", headers=auth).json()["total_points"] == 5


def test_double_click_on_certificate_issues_one(client, auth, course, db):
    for pid in all_page_ids(client):
        client.post(f"/api/v1/progress/pages/{pid}/read", headers=auth)
    res = run_parallel(lambda c, i: c.post("/api/v1/certificates/fake-course", headers=auth), 5)
    assert all(r.status_code == 201 for r in res)
    assert len({r.json()["code"] for r in res}) == 1
