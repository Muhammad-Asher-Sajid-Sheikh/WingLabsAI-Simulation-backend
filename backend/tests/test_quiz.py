from sqlalchemy import select

from app.models.course import Page
from app.models.quiz import Question, UserSeenQuestion
from app.schemas import ai as ai_schemas
from app.services import difficulty_service, quiz_service
from app.models.user import User
from tests.conftest import all_page_ids


def start(client, auth, **extra):
    r = client.post("/api/v1/quiz/start", json={"course_slug": "fake-course", **extra}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def correct_answers(db, quiz, wrong=False, only=None):
    out = []
    for q in quiz["questions"]:
        idx = db.get(Question, q["id"]).correct_index
        out.append({"question_id": q["id"], "selected_index": (idx + 1) % 4 if wrong else idx})
    return out[:only] if only else out


def test_start_quiz_hides_answers_and_has_valid_questions(client, auth, course):
    quiz = start(client, auth)
    assert len(quiz["questions"]) == 5 and quiz["difficulty"] == 1
    for q in quiz["questions"]:
        assert "correct_index" not in q and "explanation" not in q
        assert len(q["options"]) == 4 and len(set(q["options"])) == 4


def test_user_never_sees_the_same_question_twice(client, auth, course, db):
    seen = []
    for _ in range(5):                                     # 25 questions in a row: forces several Gemini batches
        seen += [q["id"] for q in start(client, auth)["questions"]]
    assert len(seen) == 25 and len(set(seen)) == 25
    rows = db.scalars(select(UserSeenQuestion)).all()
    assert len(rows) == 25


def test_bank_is_reused_across_users_without_new_ai_calls(client, auth, auth2, course, fake_ai):
    start(client, auth)                                    # generates a batch of 10, serves 5
    batches = fake_ai.calls.count("MCQBatch")
    quiz2 = start(client, auth2)                           # second user: unseen questions already exist
    assert fake_ai.calls.count("MCQBatch") == batches
    assert len(quiz2["questions"]) == 5


def test_submit_grades_and_awards_points_once(client, auth, auth2, course, db):
    quiz = start(client, auth)
    r = client.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": correct_answers(db, quiz)}, headers=auth)
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["score"] == 5 and res["total"] == 5 and res["percent"] == 100
    assert res["points_awarded"] == 5 and res["total_points"] == 5
    assert all(x["is_correct"] and x["explanation"] for x in res["results"])

    # cannot submit the same quiz twice, or somebody else's quiz
    assert client.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": []}, headers=auth).status_code == 409
    quiz_b = start(client, auth2)
    assert client.post(f"/api/v1/quiz/{quiz_b['attempt_id']}/submit", json={"answers": []}, headers=auth).status_code == 404
    assert client.post("/api/v1/quiz/99999/submit", json={"answers": []}, headers=auth).status_code == 404


def test_wrong_and_missing_answers_score_zero(client, auth, course, db):
    quiz = start(client, auth)
    answers = correct_answers(db, quiz, wrong=True, only=3)          # 3 wrong, 2 left unanswered
    res = client.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": answers}, headers=auth).json()
    assert res["score"] == 0 and res["points_awarded"] == 0 and res["total"] == 5
    assert sum(1 for r in res["results"] if r["selected_index"] is None) == 2
    assert all(r["correct_index"] in range(4) for r in res["results"])    # answers are revealed only after submit


def test_cheating_attempts_are_rejected(client, auth, course, db):
    quiz = start(client, auth)
    other = db.scalars(select(Question).where(Question.id.not_in([q["id"] for q in quiz["questions"]]))).first()
    r = client.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": [{"question_id": other.id, "selected_index": 0}]}, headers=auth)
    assert r.status_code == 422                                      # answer for a question that was not in this quiz
    r = client.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": [{"question_id": quiz["questions"][0]["id"], "selected_index": 7}]}, headers=auth)
    assert r.status_code == 422                                      # option index out of range


def test_difficulty_adapts_to_performance(client, auth, course, db):
    quiz = start(client, auth)
    res = client.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": correct_answers(db, quiz)}, headers=auth).json()
    assert res["difficulty"] == 1 and res["next_difficulty"] == 2    # perfect score => harder next time
    harder = start(client, auth)
    assert harder["difficulty"] == 2 and all(q["difficulty"] == 2 for q in harder["questions"])
    # failing the harder test brings it back down
    client.post(f"/api/v1/quiz/{harder['attempt_id']}/submit", json={"answers": correct_answers(db, harder, wrong=True)}, headers=auth)
    assert start(client, auth)["difficulty"] == 1


def test_difficulty_levels_from_points():
    f = difficulty_service.level_from_points
    assert [f(0), f(19), f(20), f(59), f(60), f(119), f(120), f(249), f(250), f(5000)] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]


def test_difficulty_is_clamped(db, client, auth):
    user = db.scalar(select(User))
    user.total_points = 10_000
    db.commit()
    assert difficulty_service.difficulty_for_user(db, user) == 5


def test_page_scoped_quiz_only_uses_that_page(client, auth, course, db):
    page_id = all_page_ids(client)[1]
    quiz = start(client, auth, page_id=page_id, count=3)
    assert len(quiz["questions"]) == 3
    assert all(db.get(Question, q["id"]).page_id == page_id for q in quiz["questions"])
    other_course = client.post("/api/v1/quiz/start", json={"course_slug": "fake-course", "page_id": 99999}, headers=auth)
    assert other_course.status_code == 404


def test_custom_question_count_and_validation(client, auth, course):
    assert len(start(client, auth, count=2)["questions"]) == 2
    assert client.post("/api/v1/quiz/start", json={"course_slug": "fake-course", "count": 0}, headers=auth).status_code == 422
    assert client.post("/api/v1/quiz/start", json={"course_slug": "fake-course", "count": 99}, headers=auth).status_code == 422
    assert client.post("/api/v1/quiz/start", json={"course_slug": "nope"}, headers=auth).status_code == 404


def test_gemini_outage_gives_clean_503_not_a_crash(client, auth, course, fake_ai):
    fake_ai.fail = True
    r = client.post("/api/v1/quiz/start", json={"course_slug": "fake-course"}, headers=auth)
    assert r.status_code == 503 and "AI service is unavailable" in r.json()["detail"]


def test_outage_still_serves_questions_already_in_the_bank(client, auth, auth2, course, fake_ai):
    start(client, auth)                                    # fills the bank
    fake_ai.fail = True
    assert len(start(client, auth2)["questions"]) == 5     # works without Gemini


def test_invalid_ai_questions_are_filtered_and_duplicates_dropped(db, course, fake_ai, monkeypatch):
    good = ai_schemas.GeneratedMCQ(question="What is 2+2?", options=["3", "4", "5", "6"], correct_index=1, explanation="math")
    batch = ai_schemas.MCQBatch(questions=[
        good,
        good,                                                                                                       # exact duplicate
        ai_schemas.GeneratedMCQ(question="What is  2+2??", options=["3", "4", "5", "6"], correct_index=1),            # same after normalising
        ai_schemas.GeneratedMCQ(question="Only 3 options", options=["a", "b", "c"], correct_index=0),
        ai_schemas.GeneratedMCQ(question="Repeated option", options=["a", "a", "b", "c"], correct_index=0),
        ai_schemas.GeneratedMCQ(question="Bad index", options=["a", "b", "c", "d"], correct_index=9),
        ai_schemas.GeneratedMCQ(question="", options=["a", "b", "c", "d"], correct_index=0),
        ai_schemas.GeneratedMCQ(question="Letter prefixes", options=["A) red", "B) green", "C) blue", "D) pink"], correct_index=2),
    ])
    monkeypatch.setattr(fake_ai, "json", lambda *a, **k: batch)
    from app.services import ai_service
    monkeypatch.setattr(ai_service, "generate_json", lambda *a, **k: batch)
    created = quiz_service.generate_questions(db, course, 1, 10)
    assert created == 2
    stored = {q.question_text: q for q in db.scalars(select(Question)).all()}
    assert set(stored) == {"What is 2+2?", "Letter prefixes"}
    q = stored["Letter prefixes"]
    assert sorted(q.options) == ["blue", "green", "pink", "red"] and q.options[q.correct_index] == "blue"   # prefixes stripped, answer tracked after shuffle
    # asking again with the same batch adds nothing
    assert quiz_service.generate_questions(db, course, 1, 10) == 0


def test_quiz_history(client, auth, course, db):
    quiz = start(client, auth)
    client.post(f"/api/v1/quiz/{quiz['attempt_id']}/submit", json={"answers": correct_answers(db, quiz, only=2)}, headers=auth)
    start(client, auth)
    h = client.get("/api/v1/quiz/history", headers=auth).json()
    assert len(h) == 2 and h[0]["submitted"] is False and h[1]["submitted"] is True and h[1]["score"] == 2
