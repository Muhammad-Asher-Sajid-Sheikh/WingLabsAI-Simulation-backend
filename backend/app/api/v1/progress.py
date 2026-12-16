from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_optional_user
from app.db.session import get_db
from app.models.course import Page
from app.models.user import User
from app.schemas.progress import ActivityDayOut, LeaderboardEntry, PageReadOut, ProgressSummary
from app.services import progress_service, streak_service

router = APIRouter(prefix="/progress", tags=["progress"])


@router.post("/pages/{page_id}/read", response_model=PageReadOut)
def read_page(page_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Call when the user has read a lesson. +2 points the first time only; updates streak and course progress."""
    page = db.get(Page, page_id)
    if page is None or not page.module.course.is_published:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Page not found")
    result = progress_service.mark_page_read(db, user, page)
    streak, _ = streak_service.effective_streak(user)
    return PageReadOut(
        already_read=result.already_read,
        points_awarded=result.points_awarded,
        total_points=user.total_points,
        current_streak=streak,
        longest_streak=user.longest_streak,
        course_progress_percent=result.course_progress_percent,
        course_completed=result.course_completed,
        completion_bonus=result.completion_bonus,
    )


@router.get("/summary", response_model=ProgressSummary)
def get_summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return progress_service.summary(db, user)


@router.get("/activity", response_model=list[ActivityDayOut])
def get_activity(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Points per day for the last N days (zeros included), ready for a streak calendar."""
    return progress_service.activity(db, user, days)


@router.get("/leaderboard", response_model=list[LeaderboardEntry])
def get_leaderboard(limit: int = Query(10, ge=1, le=100), db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return progress_service.leaderboard(db, user, limit)
