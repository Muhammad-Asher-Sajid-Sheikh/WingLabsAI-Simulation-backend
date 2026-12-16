"""Adaptive difficulty: more points => harder questions, nudged by recent quiz accuracy."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.quiz import QuizAttempt
from app.models.user import User

# A user reaches level N when total_points >= POINT_THRESHOLDS[N-1]
POINT_THRESHOLDS = [0, 20, 60, 120, 250]
LEVEL_NAMES = {1: "Beginner", 2: "Learner", 3: "Intermediate", 4: "Advanced", 5: "Expert"}


def level_from_points(points: int) -> int:
    level = 1
    for i, threshold in enumerate(POINT_THRESHOLDS, start=1):
        if points >= threshold:
            level = i
    return level


def level_name(level: int) -> str:
    return LEVEL_NAMES.get(level, "Beginner")


def recent_accuracy(db: Session, user_id: int, last_n: int = 3) -> float | None:
    """Accuracy over the user's last submitted attempts (unsubmitted attempts are ignored)."""
    attempts = db.scalars(
        select(QuizAttempt).where(QuizAttempt.user_id == user_id).order_by(QuizAttempt.id.desc()).limit(25)
    ).all()
    submitted = [a for a in attempts if (a.details or {}).get("submitted") and a.total > 0][:last_n]
    if not submitted:
        return None
    return sum(a.score for a in submitted) / sum(a.total for a in submitted)


def difficulty_for_user(db: Session, user: User) -> int:
    level = level_from_points(user.total_points or 0)
    acc = recent_accuracy(db, user.id)
    if acc is not None:
        if acc >= 0.8:
            level += 1
        elif acc <= 0.4:
            level -= 1
    return max(1, min(5, level))
