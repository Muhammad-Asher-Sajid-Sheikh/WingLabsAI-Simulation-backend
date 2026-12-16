"""Project-based labs (Coursera-style): a brief + rubric per course, student submission, AI review."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.course import Course, Module, Page
from app.models.progress import PointsLedger
from app.models.project import Project, ProjectSubmission
from app.models.user import User
from app.prompts import project_review as prompts
from app.schemas.ai import ProjectDraft, ProjectReview
from app.services import ai_service, points_service
from app.services.ai_service import AIServiceError

log = logging.getLogger(__name__)


def generate_project(db: Session, course: Course) -> Project:
    """Ask Gemini for a project brief + rubric for the course and store it."""
    titles = db.scalars(
        select(Page.title).join(Module, Module.id == Page.module_id).where(Module.course_id == course.id).order_by(Module.order, Page.order)
    ).all()
    draft = ai_service.generate_json(
        prompts.project_prompt(course.title, list(titles)), ProjectDraft, system=prompts.SYSTEM, temperature=0.7
    )
    rubric = [{"criterion": r.criterion.strip(), "max": r.max} for r in draft.rubric if r.criterion.strip()]
    if not rubric:
        raise AIServiceError("Gemini returned a project without a rubric")
    project = Project(course_id=course.id, title=draft.title.strip(), brief=draft.brief.strip(), rubric=rubric, difficulty=draft.difficulty)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def _render_feedback(review: ProjectReview, rubric: list[dict], scores: dict[str, int]) -> str:
    lines = [review.summary.strip(), "", "### Rubric"]
    comments = {c.criterion.strip().lower(): c.comment.strip() for c in review.criteria}
    for item in rubric:
        key = item["criterion"].strip().lower()
        lines.append(f"- **{item['criterion']}**: {scores[item['criterion']]}/{item['max']}. {comments.get(key, '')}".rstrip())
    if review.improvements:
        lines += ["", "### How to improve"] + [f"- {i.strip()}" for i in review.improvements if i.strip()]
    return "\n".join(lines).strip()


def review_submission(db: Session, user: User, submission: ProjectSubmission) -> ProjectSubmission:
    """Score a submission with Gemini against the rubric. The numbers are computed HERE (clamped to each
    criterion's max), so the AI cannot hand out more than the rubric allows."""
    # Lock the row so two simultaneous review requests cannot both award points.
    locked = db.scalar(select(ProjectSubmission).where(ProjectSubmission.id == submission.id).with_for_update().execution_options(populate_existing=True))
    if locked is not None and locked.status == "reviewed":
        db.rollback()
        db.refresh(submission)
        return submission
    project = db.get(Project, submission.project_id)
    rubric = project.rubric or []
    if not rubric:
        raise AIServiceError("This project has no rubric to review against")

    review = ai_service.generate_json(
        prompts.review_prompt(project.title, project.brief, rubric, submission.notes, submission.repo_url),
        ProjectReview,
        system=prompts.SYSTEM,
        temperature=0.3,
    )
    given = {c.criterion.strip().lower(): c.score for c in review.criteria}
    scores = {item["criterion"]: max(0, min(int(given.get(item["criterion"].strip().lower(), 0)), item["max"])) for item in rubric}
    max_total = sum(item["max"] for item in rubric)
    percent = int(round(100 * sum(scores.values()) / max_total)) if max_total else 0

    submission.ai_score = percent
    submission.ai_feedback = _render_feedback(review, rubric, scores)
    submission.status = "reviewed"

    # Points only for the FIRST reviewed submission of each project, so resubmitting cannot farm points.
    already = db.scalar(
        select(PointsLedger.id).where(PointsLedger.user_id == user.id, PointsLedger.reason == "project", PointsLedger.ref_id == project.id)
    )
    if already is None:
        points_service.award_points(db, user, int(round(settings.PROJECT_POINTS_MAX * percent / 100)), "project", ref_id=project.id)
    db.commit()
    db.refresh(submission)
    db.refresh(user)
    return submission


def submit_project(db: Session, user: User, project: Project, notes: str, repo_url: str | None) -> ProjectSubmission:
    """Save the submission first (so it is never lost), then try the AI review.
    If Gemini is unavailable the submission stays 'submitted' and can be re-reviewed later."""
    submission = ProjectSubmission(project_id=project.id, user_id=user.id, notes=notes.strip(), repo_url=(repo_url or "").strip() or None)
    db.add(submission)
    db.commit()
    db.refresh(submission)
    try:
        return review_submission(db, user, submission)
    except AIServiceError as exc:
        db.rollback()
        log.warning("AI review failed for submission %s: %s", submission.id, exc)
        db.refresh(submission)
        return submission
