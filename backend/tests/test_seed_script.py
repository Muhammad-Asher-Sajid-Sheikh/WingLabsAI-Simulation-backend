"""Runs the REAL seed script end-to-end: real ai_service code, real prompts, real DB.
Only the HTTP call to Google is replaced by a canned response."""
import json
import sys

import httpx
from sqlalchemy import select

from app.models.course import Course, Page
from app.models.project import Project
from app.models.quiz import Question
from app.models.user import User


def gemini_http(model, body):
    prompt = body["contents"][0]["parts"][0]["text"]
    if "Write the lesson page" in prompt:          # check first: lesson prompts also mention "course outline"
        return _ok("Intro text that is long enough to pass the length check for a lesson page.\n\n## Example\n```python\nx = 1\n```\n\n## Key Takeaways\n- a\n- b\n- c")
    elif "Design a complete course outline" in prompt:
        data = {"title": "Python Basics", "description": "Learn Python.", "modules": [
            {"title": f"Module {m}", "pages": [{"title": f"Topic {m}.{p}"} for p in (1, 2)]} for m in (1, 2)]}
    elif "hands-on project" in prompt:
        data = {"title": "Calculator", "brief": "## Goal\nBuild one.", "rubric": [{"criterion": "Works", "max": 70}, {"criterion": "Clean", "max": 30}], "difficulty": 2}
    elif "multiple-choice" in prompt:
        n = abs(hash(prompt)) % 10_000
        data = {"questions": [{"page_index": 0, "question": f"Seed question {n}-{i}?", "options": ["a", "b", "c", "d"], "correct_index": i % 4, "explanation": "x"} for i in range(10)]}
    else:
        raise AssertionError("unexpected prompt: " + prompt[:80])
    return _ok("```json\n" + json.dumps(data) + "\n```")      # even wrapped in a code fence, like Gemini sometimes does


def _ok(text):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})


def test_seed_script_end_to_end(real_ai, monkeypatch, db):
    from app.core.config import settings
    from scripts import seed_courses

    monkeypatch.setattr(real_ai, "_post", gemini_http)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "k")
    monkeypatch.setattr(sys, "argv", ["seed", "--topics", "Python Basics", "--modules", "2", "--pages", "2", "--bank"])
    seed_courses.main()

    db.expire_all()
    course = db.scalar(select(Course).where(Course.slug == "python-basics"))
    assert course is not None and len(course.modules) == 2
    pages = db.scalars(select(Page)).all()
    assert len(pages) == 4 and all("Key Takeaways" in p.content_md for p in pages)
    assert db.scalar(select(Project)).title == "Calculator"
    assert len(db.scalars(select(Question)).all()) >= 20                  # bank filled for difficulty 1-3
    assert db.scalar(select(User).where(User.email == "demo@winglabs.ai")) is not None

    # running it again must not duplicate anything
    n_pages, n_q = len(pages), len(db.scalars(select(Question)).all())
    monkeypatch.setattr(sys, "argv", ["seed", "--topics", "Python Basics", "--modules", "2", "--pages", "2"])
    seed_courses.main()
    db.expire_all()
    assert len(db.scalars(select(Course)).all()) == 1 and len(db.scalars(select(Page)).all()) == n_pages
    assert len(db.scalars(select(Project)).all()) == 1
    assert len(db.scalars(select(Question)).all()) == n_q
