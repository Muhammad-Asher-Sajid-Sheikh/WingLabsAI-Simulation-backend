from datetime import date

from pydantic import BaseModel


class PageReadOut(BaseModel):
    already_read: bool
    points_awarded: int          # points earned by THIS call (0 if the page was already read)
    total_points: int
    current_streak: int
    longest_streak: int
    course_progress_percent: int
    course_completed: bool       # true only on the call that finished the course
    completion_bonus: int


class CourseProgress(BaseModel):
    course_id: int
    slug: str
    title: str
    completed_pages: int
    total_pages: int
    progress_percent: int
    is_completed: bool


class ProgressSummary(BaseModel):
    total_points: int
    current_streak: int
    longest_streak: int
    active_today: bool
    difficulty_level: int
    level_name: str
    pages_read: int
    courses: list[CourseProgress]


class ActivityDayOut(BaseModel):
    day: date
    points: int


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: int
    full_name: str
    total_points: int
    current_streak: int
    is_me: bool = False
