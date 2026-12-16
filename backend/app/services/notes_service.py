"""AI notes: generate a course outline, then the lesson page for each entry, and store them.
Designed to be re-runnable: if Gemini fails halfway (e.g. rate limit), run the seed again and it
continues with the pages that are still empty."""
import logging
import re
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.course import Course, Module, Page
from app.prompts import notes as prompts
from app.schemas.ai import CourseOutline
from app.services import ai_service
from app.services.ai_service import AIServiceError

log = logging.getLogger(__name__)


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:100] or "item"


def _clean_markdown(text: str) -> str:
    """Gemini sometimes wraps the whole answer in a ```markdown fence; remove it."""
    text = text.strip()
    m = re.match(r"^```(?:markdown|md)\s*\n(.*)\n```$", text, flags=re.DOTALL | re.IGNORECASE)
    return (m.group(1) if m else text).strip()


def generate_outline(topic: str, level: str = "beginner", num_modules: int = 3, pages_per_module: int = 3) -> CourseOutline:
    outline = ai_service.generate_json(
        prompts.outline_prompt(topic, level, num_modules, pages_per_module),
        CourseOutline,
        system=prompts.SYSTEM,
        temperature=0.5,
    )
    modules = [m for m in outline.modules if m.pages][:num_modules]
    if not modules:
        raise AIServiceError("Gemini returned an empty course outline")
    for m in modules:
        m.pages = m.pages[:pages_per_module]
    outline.modules = modules
    return outline


def create_course_from_outline(db: Session, outline: CourseOutline, slug: str) -> Course:
    course = Course(slug=slug, title=outline.title.strip(), description=outline.description.strip(), is_published=True)
    db.add(course)
    db.flush()
    for mi, mod in enumerate(outline.modules, start=1):
        module = Module(course_id=course.id, title=mod.title.strip(), order=mi)
        db.add(module)
        db.flush()
        for pi, pg in enumerate(mod.pages, start=1):
            db.add(Page(module_id=module.id, title=pg.title.strip(), slug=slugify(pg.title), content_md="", order=pi))
    db.commit()
    db.refresh(course)
    return course


def _outline_text(course: Course) -> str:
    lines = []
    for m in course.modules:
        lines.append(f"Module {m.order}: {m.title}")
        lines.extend(f"  - {p.title}" for p in m.pages)
    return "\n".join(lines)


def generate_page_content(course: Course, module: Module, page: Page, level: str = "beginner") -> str:
    text = ai_service.generate_text(
        prompts.page_prompt(course.title, module.title, page.title, _outline_text(course), level),
        system=prompts.SYSTEM,
        temperature=0.6,
    )
    cleaned = _clean_markdown(text)
    if len(cleaned) < 100:
        raise AIServiceError("Gemini returned a lesson that is too short")
    return cleaned


def fill_missing_pages(
    db: Session,
    course: Course,
    level: str = "beginner",
    progress: Callable[[str], None] | None = None,
    max_consecutive_failures: int = 3,
) -> dict:
    """Generate content for every page that is still empty. Commits after each page."""
    say = progress or (lambda msg: None)
    pages = db.scalars(
        select(Page)
        .join(Module, Module.id == Page.module_id)
        .where(Module.course_id == course.id, Page.content_md == "")
        .order_by(Module.order, Page.order)
    ).all()

    stats = {"generated": 0, "failed": 0, "total_missing": len(pages)}
    consecutive = 0
    for page in pages:
        say(f"  writing: {page.module.title} > {page.title}")
        try:
            page.content_md = generate_page_content(course, page.module, page, level)
            db.commit()
            stats["generated"] += 1
            consecutive = 0
        except AIServiceError as exc:
            db.rollback()
            stats["failed"] += 1
            consecutive += 1
            log.warning("Page '%s' failed: %s", page.title, exc)
            say(f"  ! failed: {exc}")
            if consecutive >= max_consecutive_failures:
                say("  ! stopping: too many failures in a row (rate limit?). Run the seed again later to continue.")
                break
    return stats


def generate_course(
    db: Session,
    topic: str,
    level: str = "beginner",
    num_modules: int = 3,
    pages_per_module: int = 3,
    progress: Callable[[str], None] | None = None,
) -> tuple[Course, dict]:
    """Create (or resume) a full course for `topic`."""
    say = progress or (lambda msg: None)
    slug = slugify(topic)
    course = db.scalar(select(Course).where(Course.slug == slug))
    if course is None:
        say(f"Creating outline for '{topic}' ...")
        outline = generate_outline(topic, level, num_modules, pages_per_module)
        course = create_course_from_outline(db, outline, slug)
    else:
        say(f"Course '{slug}' already exists; filling any empty pages ...")
    stats = fill_missing_pages(db, course, level, progress)
    return course, stats
