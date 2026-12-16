"""Page reads, course progress, activity calendar and leaderboard."""
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.course import Course, Module, Page
from app.models.progress import ActivityDay, Enrollment, PageRead
from app.models.user import User
from app.services import difficulty_service, points_service, streak_service
from app.utils.time import today_in_tz, utcnow


@dataclass
class ReadResult:
    already_read: bool
    points_awarded: int
    course_progress_percent: int
    course_completed: bool
    completion_bonus: int


def percent(done: int, total: int) -> int:
    return int(round(100 * done / total)) if total else 0


def course_totals(db: Session) -> dict[int, int]:
    """course_id -> number of pages."""
    rows = db.execute(
        select(Module.course_id, func.count(Page.id)).join(Page, Page.module_id == Module.id).group_by(Module.course_id)
    ).all()
    return {cid: n for cid, n in rows}


def user_course_reads(db: Session, user_id: int) -> dict[int, int]:
    """course_id -> number of pages this user has read."""
    rows = db.execute(
        select(Module.course_id, func.count(PageRead.id))
        .join(Page, Page.module_id == Module.id)
        .join(PageRead, PageRead.page_id == Page.id)
        .where(PageRead.user_id == user_id)
        .group_by(Module.course_id)
    ).all()
    return {cid: n for cid, n in rows}


def course_counts(db: Session, user_id: int, course_id: int) -> tuple[int, int]:
    """(pages read by the user, total pages) for one course."""
    total = course_totals(db).get(course_id, 0)
    read = user_course_reads(db, user_id).get(course_id, 0)
    return read, total


def read_page_ids(db: Session, user_id: int, course_id: int) -> set[int]:
    rows = db.scalars(
        select(PageRead.page_id)
        .join(Page, Page.id == PageRead.page_id)
        .join(Module, Module.id == Page.module_id)
        .where(PageRead.user_id == user_id, Module.course_id == course_id)
    ).all()
    return set(rows)


def get_enrollment(db: Session, user_id: int, course_id: int) -> Enrollment | None:
    return db.scalar(select(Enrollment).where(Enrollment.user_id == user_id, Enrollment.course_id == course_id))


def mark_page_read(db: Session, user: User, page: Page) -> ReadResult:
    """+POINTS_PER_PAGE the first time a user reads a page; reading it again gives nothing.
    Page read + points + streak + enrollment + completion bonus are saved in ONE transaction.
    If two requests race (double click, two tabs) the database constraints decide, and the loser retries."""
    course_id = page.module.course_id
    user_id, page_id = user.id, page.id

    def _existing() -> PageRead | None:
        return db.scalar(select(PageRead).where(PageRead.user_id == user_id, PageRead.page_id == page_id))

    def _already() -> ReadResult:
        read, total = course_counts(db, user_id, course_id)
        return ReadResult(True, 0, percent(read, total), False, 0)

    for _attempt in range(3):
        if _existing() is not None:
            return _already()

        try:
            db.add(PageRead(user_id=user_id, page_id=page_id))
            points = points_service.award_points(db, user, settings.POINTS_PER_PAGE, "page_read", ref_id=page_id)

            enrollment = get_enrollment(db, user_id, course_id)
            if enrollment is None:
                enrollment = Enrollment(user_id=user_id, course_id=course_id)
                db.add(enrollment)
            db.flush()  # a parallel request may have inserted the same rows: the DB raises IntegrityError here or at commit

            read, total = course_counts(db, user_id, course_id)
            completed_now, bonus = False, 0
            if total > 0 and read >= total and enrollment.completed_at is None:
                enrollment.completed_at = utcnow()
                bonus = points_service.award_points(db, user, settings.COURSE_COMPLETION_BONUS, "course_complete", ref_id=course_id)
                completed_now = True
            db.commit()
        except IntegrityError:
            # Lost a race (same page, the day's activity row, or the enrollment). Nothing was double counted: retry.
            db.rollback()
            continue

        db.refresh(user)
        return ReadResult(False, points + bonus, percent(read, total), completed_now, bonus)

    # Retries exhausted: the page must have been recorded by the parallel request.
    if _existing() is not None:
        return _already()
    raise RuntimeError("Could not record the page read; please try again")


def summary(db: Session, user: User) -> dict:
    totals = course_totals(db)
    reads = user_course_reads(db, user.id)
    courses = db.scalars(select(Course).where(Course.is_published.is_(True)).order_by(Course.id)).all()
    items = []
    for c in courses:
        total, read = totals.get(c.id, 0), reads.get(c.id, 0)
        items.append(
            {
                "course_id": c.id,
                "slug": c.slug,
                "title": c.title,
                "completed_pages": read,
                "total_pages": total,
                "progress_percent": percent(read, total),
                "is_completed": total > 0 and read >= total,
            }
        )
    streak, active_today = streak_service.effective_streak(user)
    level = difficulty_service.difficulty_for_user(db, user)
    return {
        "total_points": user.total_points,
        "current_streak": streak,
        "longest_streak": user.longest_streak,
        "active_today": active_today,
        "difficulty_level": level,
        "level_name": difficulty_service.level_name(level),
        "pages_read": sum(reads.values()),
        "courses": items,
    }


def activity(db: Session, user: User, days: int) -> list[dict]:
    """Points earned per day for the last `days` days (oldest first, zeros included) for a streak calendar."""
    today = today_in_tz(user.timezone)
    start = today - timedelta(days=days - 1)
    rows = db.execute(
        select(ActivityDay.day, ActivityDay.points_earned).where(ActivityDay.user_id == user.id, ActivityDay.day >= start)
    ).all()
    by_day = {d: p for d, p in rows}
    return [{"day": start + timedelta(days=i), "points": by_day.get(start + timedelta(days=i), 0)} for i in range(days)]


def leaderboard(db: Session, me: User | None, limit: int) -> list[dict]:
    users = db.scalars(
        select(User).where(User.is_active.is_(True)).order_by(User.total_points.desc(), User.id.asc()).limit(limit)
    ).all()
    out = []
    for i, u in enumerate(users, start=1):
        streak, _ = streak_service.effective_streak(u)
        out.append(
            {
                "rank": i,
                "user_id": u.id,
                "full_name": u.full_name,
                "total_points": u.total_points,
                "current_streak": streak,
                "is_me": me is not None and u.id == me.id,
            }
        )
    return out
