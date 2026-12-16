from sqlalchemy import select

from app.models.course import Course, Module, Page
from app.services import notes_service
from tests.conftest import all_page_ids


def test_generate_course_creates_structure_and_content(db, course, fake_ai):
    assert course.slug == "fake-course"
    pages = db.scalars(select(Page)).all()
    assert len(pages) == 4 and all(p.content_md.strip() for p in pages)
    assert "## Key Takeaways" in pages[0].content_md
    assert [m.order for m in course.modules] == [1, 2]


def test_generate_course_is_idempotent(db, course, fake_ai):
    calls_before = len(fake_ai.calls)
    again, stats = notes_service.generate_course(db, "Fake Course", num_modules=2, pages_per_module=2)
    assert again.id == course.id and stats["generated"] == 0
    assert len(fake_ai.calls) == calls_before                       # no Gemini calls at all
    assert db.scalars(select(Course)).all().__len__() == 1


def test_resume_after_gemini_failure(db, fake_ai, monkeypatch):
    # outline works, then Gemini goes down for the page texts
    original = fake_ai.text
    fake_ai.fail = False
    outline = notes_service.generate_outline("Fake Course", num_modules=2, pages_per_module=2)
    course = notes_service.create_course_from_outline(db, outline, "fake-course")
    fake_ai.fail = True
    stats = notes_service.fill_missing_pages(db, course, max_consecutive_failures=3)
    assert stats["generated"] == 0 and stats["failed"] == 3          # stops after 3 failures in a row
    fake_ai.fail = False
    stats = notes_service.fill_missing_pages(db, course)
    assert stats["generated"] == 4 and stats["failed"] == 0          # the re-run continues and finishes
    assert all(p.content_md for p in db.scalars(select(Page)).all())


def test_markdown_fence_is_removed():
    assert notes_service._clean_markdown("```markdown\n# Hi\ntext\n```") == "# Hi\ntext"
    assert notes_service._clean_markdown("plain") == "plain"
    assert notes_service.slugify("HTML & CSS: Basics!") == "html-css-basics"


def test_course_catalogue_and_detail_are_public(client, course):
    lst = client.get("/api/v1/courses").json()
    assert len(lst) == 1 and lst[0]["total_pages"] == 4 and lst[0]["progress_percent"] == 0
    d = client.get("/api/v1/courses/fake-course").json()
    assert [len(m["pages"]) for m in d["modules"]] == [2, 2]
    assert d["is_enrolled"] is False and d["is_completed"] is False
    assert client.get("/api/v1/courses/does-not-exist").status_code == 404


def test_page_endpoint_has_prev_next(client, course):
    ids = all_page_ids(client)
    first = client.get(f"/api/v1/courses/pages/{ids[0]}").json()
    last = client.get(f"/api/v1/courses/pages/{ids[-1]}").json()
    assert first["prev_page_id"] is None and first["next_page_id"] == ids[1]
    assert last["next_page_id"] is None and last["prev_page_id"] == ids[-2]
    assert first["content_md"] and first["course_slug"] == "fake-course"
    assert client.get("/api/v1/courses/pages/999999").status_code == 404


def test_unpublished_course_is_hidden(client, db, course):
    ids = all_page_ids(client)
    db.get(Course, course.id).is_published = False
    db.commit()
    assert client.get("/api/v1/courses").json() == []
    assert client.get("/api/v1/courses/fake-course").status_code == 404
    assert client.get(f"/api/v1/courses/pages/{ids[0]}").status_code == 404


def test_progress_shows_in_catalogue_when_logged_in(client, auth, course):
    ids = all_page_ids(client)
    client.post(f"/api/v1/progress/pages/{ids[0]}/read", headers=auth)
    lst = client.get("/api/v1/courses", headers=auth).json()
    assert lst[0]["completed_pages"] == 1 and lst[0]["progress_percent"] == 25
    d = client.get("/api/v1/courses/fake-course", headers=auth).json()
    assert d["is_enrolled"] is True
    assert [p["is_read"] for m in d["modules"] for p in m["pages"]] == [True, False, False, False]
    assert client.get(f"/api/v1/courses/pages/{ids[0]}", headers=auth).json()["is_read"] is True


def test_enroll_is_idempotent(client, auth, course):
    assert client.post("/api/v1/courses/fake-course/enroll", headers=auth).status_code == 201
    assert client.post("/api/v1/courses/fake-course/enroll", headers=auth).status_code == 201
    assert client.post("/api/v1/courses/fake-course/enroll").status_code == 401
