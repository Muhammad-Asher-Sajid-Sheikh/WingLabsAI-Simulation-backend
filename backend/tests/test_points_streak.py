import datetime as dt

from sqlalchemy import select

from app.models.progress import ActivityDay, Enrollment, PageRead, PointsLedger
from app.services import progress_service, streak_service
from tests.conftest import all_page_ids


def read(client, auth, page_id):
    r = client.post(f"/api/v1/progress/pages/{page_id}/read", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def test_plus_two_per_new_page_and_no_double_counting(client, auth, course, db):
    ids = all_page_ids(client)
    r1 = read(client, auth, ids[0])
    assert r1["points_awarded"] == 2 and r1["total_points"] == 2 and r1["already_read"] is False
    assert r1["course_progress_percent"] == 25

    again = read(client, auth, ids[0])                       # refresh / re-open the same page
    assert again["already_read"] is True and again["points_awarded"] == 0 and again["total_points"] == 2

    r2 = read(client, auth, ids[1])
    assert r2["total_points"] == 4 and r2["course_progress_percent"] == 50

    assert len(db.scalars(select(PageRead)).all()) == 2
    assert sum(l.points for l in db.scalars(select(PointsLedger)).all()) == 4   # ledger matches the total


def test_course_completion_bonus_once(client, auth, course):
    ids = all_page_ids(client)
    for pid in ids[:3]:
        read(client, auth, pid)
    last = read(client, auth, ids[3])
    assert last["course_completed"] is True and last["completion_bonus"] == 20
    assert last["points_awarded"] == 22 and last["total_points"] == 8 + 20
    assert last["course_progress_percent"] == 100
    again = read(client, auth, ids[3])
    assert again["course_completed"] is False and again["points_awarded"] == 0 and again["total_points"] == 28


def test_unknown_page_and_auth_required(client, auth):
    assert client.post("/api/v1/progress/pages/424242/read", headers=auth).status_code == 404
    assert client.post("/api/v1/progress/pages/1/read").status_code == 401


def test_users_have_independent_progress(client, auth, auth2, course):
    ids = all_page_ids(client)
    read(client, auth, ids[0])
    r = read(client, auth2, ids[0])
    assert r["already_read"] is False and r["points_awarded"] == 2     # second user still earns the points


def test_enrollment_created_on_first_read(client, auth, course, db):
    read(client, auth, all_page_ids(client)[0])
    assert len(db.scalars(select(Enrollment)).all()) == 1


def test_streak_grows_holds_breaks_and_restarts(client, auth, course, monkeypatch, db):
    clock = {"d": dt.date(2026, 1, 10)}
    monkeypatch.setattr(streak_service, "today_in_tz", lambda tz: clock["d"])
    monkeypatch.setattr(progress_service, "today_in_tz", lambda tz: clock["d"])
    ids = all_page_ids(client)

    r = read(client, auth, ids[0])                           # day 10
    assert r["current_streak"] == 1

    clock["d"] = dt.date(2026, 1, 11)                        # next day
    assert client.get("/api/v1/profile", headers=auth).json()["active_today"] is False
    r = read(client, auth, ids[1])
    assert r["current_streak"] == 2 and r["longest_streak"] == 2

    r = read(client, auth, ids[2])                           # same day again: streak must not double count
    assert r["current_streak"] == 2
    p = client.get("/api/v1/profile", headers=auth).json()
    assert p["current_streak"] == 2 and p["active_today"] is True

    clock["d"] = dt.date(2026, 1, 12)                        # missed nothing yet: streak is still alive
    p = client.get("/api/v1/profile", headers=auth).json()
    assert p["current_streak"] == 2 and p["active_today"] is False

    clock["d"] = dt.date(2026, 1, 13)                        # a full day skipped: broken, even before returning
    p = client.get("/api/v1/profile", headers=auth).json()
    assert p["current_streak"] == 0 and p["longest_streak"] == 2
    assert client.get("/api/v1/progress/summary", headers=auth).json()["current_streak"] == 0

    r = read(client, auth, ids[3])                           # comes back: restarts at 1, longest remembered
    assert r["current_streak"] == 1 and r["longest_streak"] == 2

    cal = client.get("/api/v1/progress/activity?days=5", headers=auth).json()
    assert [c["day"] for c in cal] == ["2026-01-09", "2026-01-10", "2026-01-11", "2026-01-12", "2026-01-13"]
    assert [c["points"] for c in cal] == [0, 2, 4, 0, 22]    # 22 = 2 for the page + 20 completion bonus
    assert len(db.scalars(select(ActivityDay)).all()) == 3


def test_streak_uses_the_users_own_timezone(client, auth, course, monkeypatch):
    seen = []
    monkeypatch.setattr(streak_service, "today_in_tz", lambda tz: seen.append(tz) or dt.date(2026, 3, 1))
    client.patch("/api/v1/profile", json={"timezone": "America/New_York"}, headers=auth)
    read(client, auth, all_page_ids(client)[0])
    assert "America/New_York" in seen


def test_summary_and_leaderboard(client, auth, auth2, course):
    ids = all_page_ids(client)
    read(client, auth, ids[0])
    read(client, auth, ids[1])
    read(client, auth2, ids[0])
    s = client.get("/api/v1/progress/summary", headers=auth).json()
    assert s["total_points"] == 4 and s["pages_read"] == 2 and s["courses"][0]["progress_percent"] == 50

    board = client.get("/api/v1/progress/leaderboard", headers=auth).json()
    assert [b["rank"] for b in board] == [1, 2]
    assert board[0]["total_points"] == 4 and board[0]["is_me"] is True and board[1]["is_me"] is False
    assert client.get("/api/v1/progress/leaderboard").status_code == 200      # public
    assert len(client.get("/api/v1/progress/leaderboard?limit=1").json()) == 1
