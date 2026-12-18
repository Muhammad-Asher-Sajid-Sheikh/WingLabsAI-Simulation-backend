"""Study Lab: turns a request into a prompt that only uses the student's course, then runs it."""
from collections.abc import Iterator
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.course import Course, Module, Page
from app.models.progress import PageRead
from app.models.quiz import Question, UserSeenQuestion
from app.models.user import User
from app.prompts import lab as prompts
from app.schemas.lab import (
    ConceptBranchOut, ConceptTree, ConceptTreeOut, FlashcardDeck, FlashcardOut, LabIn, LabOut,
)
from app.services import ai_service
from app.services.ai_service import AIServiceError

MATERIAL_CHARS = 9000      # how much course text the AI gets
PER_PAGE_CHARS = 1200
MAX_MISTAKES = 12
MIN_CARDS, MAX_CARDS = 3, 12
MAX_BRANCHES, MAX_POINTS = 7, 5

NO_MISTAKES = {
    "english": "No wrong answers yet, so there is nothing to revise. Take a quiz on this course first, "
               "then come back and I will show you exactly what to review.",
    "roman_urdu": "Abhi koi ghalat jawab nahi hai, is liye revise karne ko kuch nahi. Pehle is course ka quiz do, "
                  "phir wapas aao, main bataunga ke kya dobara parhna hai.",
}


class LabError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail


@dataclass
class LabPlan:
    kind: str                     # "text" | "cards" | "tree"
    prompt: str = ""
    system: str = prompts.SYSTEM
    temperature: float = 0.7
    static_text: str | None = None  # answer that needs no AI call
    course_title: str = ""


def _pages(course: Course) -> list[tuple[Module, Page]]:
    return [(m, p) for m in course.modules for p in m.pages]


def _material(course: Course) -> str:
    """Outline of the whole course first, then lesson text until the budget is used."""
    pages = _pages(course)
    lines = [f"# {course.title}", course.description or ""]
    for m in course.modules:
        lines.append(f"## {m.title}: " + "; ".join(p.title for p in m.pages))
    out = "\n".join(l for l in lines if l)
    for m, p in pages:
        chunk = f"\n\n### {p.title} ({m.title})\n{(p.content_md or '').strip()[:PER_PAGE_CHARS]}"
        if len(out) + len(chunk) > MATERIAL_CHARS:
            break
        out += chunk
    return out


def _mistakes(db: Session, user: User, course: Course) -> list[str]:
    rows = db.execute(
        select(Question, UserSeenQuestion)
        .join(UserSeenQuestion, UserSeenQuestion.question_id == Question.id)
        .where(
            UserSeenQuestion.user_id == user.id,
            UserSeenQuestion.was_correct.is_(False),
            Question.course_id == course.id,
        )
        .order_by(UserSeenQuestion.seen_at.desc())
        .limit(MAX_MISTAKES)
    ).all()
    out = []
    for q, _ in rows:
        lesson = db.get(Page, q.page_id).title if q.page_id else (q.topic or "general")
        right = q.options[q.correct_index] if 0 <= q.correct_index < len(q.options) else "?"
        out.append(f"- Question: {q.question_text} | Correct answer: {right} | Lesson: {lesson}")
    return out


def _progress(db: Session, user: User, course: Course) -> str:
    read_ids = set(db.scalars(select(PageRead.page_id).where(PageRead.user_id == user.id)))
    lines = []
    done = total = 0
    for m in course.modules:
        for p in m.pages:
            total += 1
            done += p.id in read_ids
            lines.append(f"- {m.title} / {p.title}: {'finished' if p.id in read_ids else 'not read yet'}")
    mistakes = _mistakes(db, user, course)
    out = f"Lessons finished: {done} of {total}\n" + "\n".join(lines)
    out += "\nWrong quiz answers:\n" + ("\n".join(mistakes) if mistakes else "- none yet")
    return out


def prepare(db: Session, user: User, req: LabIn) -> LabPlan:
    """Everything that needs the database. Done BEFORE streaming starts."""
    course = db.scalar(select(Course).where(Course.slug == req.course_slug, Course.is_published.is_(True)))
    if course is None:
        raise LabError(404, "Course not found")
    if req.mode in prompts.NEEDS_TEXT and not req.text.strip():
        raise LabError(422, "Please type your message first.")

    kind = "cards" if req.mode == "flashcards" else "tree" if req.mode == "map" else "text"

    if req.mode == "weakness" and not _mistakes(db, user, course):
        return LabPlan(kind="text", static_text=NO_MISTAKES[req.language])

    progress = ""
    if req.mode == "roadmap":
        progress = _progress(db, user, course)
    elif req.mode == "weakness":
        progress = "Wrong quiz answers:\n" + "\n".join(_mistakes(db, user, course))

    prompt = prompts.build_prompt(
        req.mode, course.title, _material(course), req.language,
        student_text=req.text, history=[(t.role, t.text) for t in req.history if t.text.strip()], progress=progress,
    )
    return LabPlan(kind=kind, prompt=prompt, temperature=prompts.TEMPERATURE[req.mode], course_title=course.title)


def _cards(deck: FlashcardDeck) -> list[FlashcardOut]:
    seen, out = set(), []
    for c in deck.cards:
        q, a = c.q.strip(), c.a.strip()
        if not q or not a or q.lower() in seen:
            continue
        seen.add(q.lower())
        out.append(FlashcardOut(q=q, a=a))
    return out[:MAX_CARDS]


def _tree(tree: ConceptTree, fallback_title: str) -> ConceptTreeOut:
    branches = []
    for b in tree.branches:
        label = b.label.strip()
        points = [p.strip() for p in b.points if p.strip()][:MAX_POINTS]
        if label:
            branches.append(ConceptBranchOut(label=label, points=points))
    return ConceptTreeOut(title=tree.title.strip() or fallback_title, branches=branches[:MAX_BRANCHES])


def run(plan: LabPlan) -> LabOut:
    """Whole answer at once (flashcards, concept map and the non-streaming fallback)."""
    if plan.static_text is not None:
        return LabOut(result=plan.static_text)
    if plan.kind == "cards":
        deck = ai_service.generate_json(plan.prompt, FlashcardDeck, system=plan.system, temperature=plan.temperature)
        cards = _cards(deck)
        if len(cards) < MIN_CARDS:
            raise AIServiceError("The AI made too few flashcards, please try again")
        return LabOut(cards=cards)
    if plan.kind == "tree":
        tree = _tree(
            ai_service.generate_json(plan.prompt, ConceptTree, system=plan.system, temperature=plan.temperature),
            plan.course_title,
        )
        if not tree.branches:
            raise AIServiceError("The AI made an empty concept map, please try again")
        return LabOut(tree=tree)
    text = ai_service.generate_text(plan.prompt, system=plan.system, temperature=plan.temperature).strip()
    return LabOut(result=text)


def stream(plan: LabPlan) -> Iterator[str]:
    if plan.static_text is not None:
        yield plan.static_text
        return
    yield from ai_service.stream_text(plan.prompt, system=plan.system, temperature=plan.temperature)
