from app.core.config import settings
from tests.conftest import all_page_ids

TEXT = "A variable is a named container that stores a value in memory."


def post(client, auth, path, **body):
    return client.post(f"/api/v1/ai/{path}", json=body, headers=auth)


def test_analogy_and_example_buttons(client, auth, course):
    pid = all_page_ids(client)[0]
    r = post(client, auth, "analogy", text=TEXT, page_id=pid)
    assert r.status_code == 200 and len(r.json()["result"]) > 20
    r = post(client, auth, "example", text=TEXT, language="roman_urdu")
    assert r.status_code == 200 and r.json()["result"]


def test_prompts_carry_language_and_lesson_context(client, auth, course, fake_ai, monkeypatch):
    seen = {}
    monkeypatch.setattr(fake_ai, "text", lambda prompt, system=None, temperature=0.7: seen.setdefault("p", prompt) or "ok")
    from app.services import ai_service
    monkeypatch.setattr(ai_service, "generate_text", lambda prompt, system=None, temperature=0.7: seen.__setitem__("p", prompt) or "answer text here")
    post(client, auth, "analogy", text=TEXT, page_id=all_page_ids(client)[0], language="roman_urdu")
    assert "Roman Urdu" in seen["p"] and "Fake Course" in seen["p"] and TEXT in seen["p"]


def test_quiz_from_highlighted_text(client, auth, course):
    r = post(client, auth, "quiz-from-text", text=TEXT)
    assert r.status_code == 200
    qs = r.json()["questions"]
    assert len(qs) == 3
    for q in qs:
        assert len(q["options"]) == 4 and 0 <= q["correct_index"] < 4 and q["explanation"] is not None


def test_ask_the_tutor_about_a_page(client, auth, course):
    pid = all_page_ids(client)[0]
    assert post(client, auth, "ask", question="What does print do?", page_id=pid).json()["result"]
    assert post(client, auth, "ask", question="What does print do?", page_id=99999).status_code == 404


def test_validation(client, auth):
    assert post(client, auth, "analogy", text="hi").status_code == 422                      # too short
    assert post(client, auth, "analogy", text="x" * 3001).status_code == 422               # too long
    assert post(client, auth, "analogy", text=TEXT, language="klingon").status_code == 422
    assert post(client, auth, "ask", question="hi", page_id=1).status_code == 422          # question too short


def test_requires_login(client):
    for path in ("analogy", "example", "quiz-from-text"):
        assert client.post(f"/api/v1/ai/{path}", json={"text": TEXT}).status_code == 401


def test_rate_limit_protects_the_gemini_key(client, auth, auth2, monkeypatch):
    monkeypatch.setattr(settings, "AI_CALLS_PER_MINUTE", 3)
    codes = [post(client, auth, "analogy", text=TEXT).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    r = post(client, auth, "analogy", text=TEXT)
    assert "Retry-After" in r.headers
    assert post(client, auth2, "analogy", text=TEXT).status_code == 200                      # limit is per user


def test_gemini_outage_is_a_clean_503(client, auth, fake_ai):
    fake_ai.fail = True
    r = post(client, auth, "example", text=TEXT)
    assert r.status_code == 503 and "unavailable" in r.json()["detail"]
