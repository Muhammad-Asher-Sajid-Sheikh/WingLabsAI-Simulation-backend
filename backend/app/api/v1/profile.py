from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import ProfileOut, ProfileUpdate
from app.services import difficulty_service, streak_service
from app.utils.time import is_valid_timezone

router = APIRouter(prefix="/profile", tags=["profile"])


def _profile_out(db: Session, user: User) -> ProfileOut:
    streak, active_today = streak_service.effective_streak(user)
    level = difficulty_service.difficulty_for_user(db, user)
    return ProfileOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        timezone=user.timezone,
        total_points=user.total_points,
        current_streak=streak,
        longest_streak=user.longest_streak,
        active_today=active_today,
        difficulty_level=level,
        level_name=difficulty_service.level_name(level),
        created_at=user.created_at,
    )


@router.get("", response_model=ProfileOut)
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Name, points, streak, level. The certificate takes the name from here."""
    return _profile_out(db, user)


@router.patch("", response_model=ProfileOut)
def update_profile(payload: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.timezone is not None:
        if not is_valid_timezone(payload.timezone):
            raise HTTPException(422, f"Unknown timezone: {payload.timezone}")
        user.timezone = payload.timezone
    db.commit()
    db.refresh(user)
    return _profile_out(db, user)
