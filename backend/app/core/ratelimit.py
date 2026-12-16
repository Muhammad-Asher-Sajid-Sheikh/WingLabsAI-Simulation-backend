"""Tiny in-memory per-user rate limiter that protects the Gemini key (free tier has low RPM).
Fine for a single server process (hackathon). Use Redis if you ever run several workers."""
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, status

from app.core.config import settings
from app.core.deps import get_current_user
from app.models.user import User

_WINDOW_SECONDS = 60.0
_hits: dict[int, deque] = defaultdict(deque)


def reset() -> None:
    _hits.clear()


def limit_ai_calls(user: User = Depends(get_current_user)) -> User:
    now = time.monotonic()
    q = _hits[user.id]
    while q and now - q[0] > _WINDOW_SECONDS:
        q.popleft()
    if len(q) >= settings.AI_CALLS_PER_MINUTE:
        retry_after = max(1, int(_WINDOW_SECONDS - (now - q[0])))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many AI requests. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )
    q.append(now)
    return user
