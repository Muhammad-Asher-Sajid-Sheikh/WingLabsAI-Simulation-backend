"""Single place where points are awarded: ledger row + user total + streak, in the caller's transaction.
After the caller commits it should db.refresh(user) to see the new total."""
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.progress import PointsLedger
from app.models.user import User
from app.services import streak_service


def award_points(db: Session, user: User, points: int, reason: str, ref_id: int | None = None) -> int:
    """Adds points and updates the streak. Does NOT commit; the caller commits so that everything
    (page read + points + streak) succeeds or fails together."""
    if points <= 0:
        return 0
    db.add(PointsLedger(user_id=user.id, points=points, reason=reason, ref_id=ref_id))
    # Atomic in the database, so two simultaneous requests can never overwrite each other's points.
    db.execute(update(User).where(User.id == user.id).values(total_points=User.total_points + points))
    streak_service.register_activity(db, user, points)
    return points
