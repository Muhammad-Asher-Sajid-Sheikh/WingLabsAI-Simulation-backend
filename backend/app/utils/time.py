from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# Fixed-offset fallback (Pakistan, UTC+5) for machines without a timezone database.
_PKT = timezone(timedelta(hours=5))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def is_valid_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except Exception:
        return False


def get_tz(name: str):
    try:
        return ZoneInfo(name)
    except Exception:
        return _PKT


def today_in_tz(tz_name: str) -> date:
    """Current calendar date in the user's timezone (used for streaks)."""
    return datetime.now(get_tz(tz_name)).date()
