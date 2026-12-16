"""Daily streak. A day counts when the user earns at least one point (page read, quiz, project).
Days are calendar days in the USER's timezone, so streaks match their real day."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.progress import ActivityDay
from app.models.user import User
from app.utils.time import today_in_tz


def effective_streak(user: User, today: date | None = None) -> tuple[int, bool]:
    """(streak to display, active_today). A streak whose last active day is older than
    yesterday is already broken, even if the user has not come back yet."""
    today = today or today_in_tz(user.timezone)
    last = user.last_active_date
    if last is None:
        return 0, False
    if last == today:
        return user.current_streak, True
    if last == today - timedelta(days=1):
        return user.current_streak, False
    return 0, False


def register_activity(db: Session, user: User, points: int) -> None:
    """Call whenever points are earned. Updates the day log and the streak (no commit)."""
    today = today_in_tz(user.timezone)

    day_row = db.scalar(select(ActivityDay).where(ActivityDay.user_id == user.id, ActivityDay.day == today))
    if day_row is None:
        db.add(ActivityDay(user_id=user.id, day=today, points_earned=points))
    else:
        day_row.points_earned += points

    last = user.last_active_date
    if last == today:
        return  # streak already counted today
    if last == today - timedelta(days=1):
        user.current_streak = (user.current_streak or 0) + 1
    else:
        user.current_streak = 1  # first ever day, or the streak was broken
    user.longest_streak = max(user.longest_streak or 0, user.current_streak)
    user.last_active_date = today
