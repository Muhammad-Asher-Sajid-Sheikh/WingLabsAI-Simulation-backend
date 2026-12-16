from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.course import Course
from app.models.progress import PointsLedger
from app.models.project import Project, ProjectSubmission
from app.models.user import User
from app.schemas.project import ProjectOut, SubmissionIn, SubmissionOut
from app.services import project_service
from app.services.ai_service import AIServiceError

router = APIRouter(prefix="/projects", tags=["projects"])


def _submission_out(s: ProjectSubmission, points_awarded: int = 0) -> SubmissionOut:
    return SubmissionOut(
        id=s.id,
        project_id=s.project_id,
        repo_url=s.repo_url,
        notes=s.notes,
        status=s.status,
        ai_score=s.ai_score,
        ai_feedback=s.ai_feedback,
        points_awarded=points_awarded,
        created_at=s.created_at,
    )


def _get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(course_slug: str | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(Project).order_by(Project.id)
    if course_slug:
        stmt = stmt.join(Course, Course.id == Project.course_id).where(Course.slug == course_slug)
    return db.scalars(stmt).all()


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _get_project(db, project_id)


@router.post("/{project_id}/submit", response_model=SubmissionOut, status_code=status.HTTP_201_CREATED)
def submit(project_id: int, payload: SubmissionIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Submit your work. The AI reviews it against the rubric straight away (score 0-100 + feedback).
    If the AI is busy, the submission is still saved with status 'submitted'; retry via /submissions/{id}/review."""
    project = _get_project(db, project_id)
    before = user.total_points
    submission = project_service.submit_project(db, user, project, payload.notes, payload.repo_url)
    return _submission_out(submission, max(0, user.total_points - before))


@router.get("/{project_id}/submissions", response_model=list[SubmissionOut])
def my_submissions(
    project_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    _get_project(db, project_id)
    rows = db.scalars(
        select(ProjectSubmission)
        .where(
            ProjectSubmission.project_id == project_id,
            ProjectSubmission.user_id == user.id
        )
        .order_by(ProjectSubmission.id.desc())
    ).all()
    # Retrieve actual project points from the points ledger
    points_awarded = db.scalar(
        select(func.coalesce(func.sum(PointsLedger.points), 0)).where(
            PointsLedger.user_id == user.id,
            PointsLedger.reason == "project",
            PointsLedger.ref_id == project_id
        )
    )
    return [
        _submission_out(s, int(points_awarded))
        for s in rows
    ]


@router.post("/submissions/{submission_id}/review", response_model=SubmissionOut)
def retry_review(submission_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    submission = db.get(ProjectSubmission, submission_id)
    if submission is None or submission.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Submission not found")
    if submission.status == "reviewed":
        return _submission_out(submission)
    before = user.total_points
    try:
        submission = project_service.review_submission(db, user, submission)
    except AIServiceError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    return _submission_out(submission, max(0, user.total_points - before))