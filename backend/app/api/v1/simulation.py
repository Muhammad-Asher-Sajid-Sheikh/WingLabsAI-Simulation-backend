
"""Endpoints used by the Unity airplane simulation."""

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.simulation import SimulationResult, SimulationScenarioResult, SimulationScore
from app.models.user import User
from app.schemas.simulation import (
    SimResultIn,
    SimResultOut,
    SimScenarioResultIn,
    SimScenarioResultOut,
    SimScoreIn,
    SimScoreOut,
    SimUserOut,
)


def require_sim_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = settings.SIM_API_KEY
    if not expected:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "SIM_API_KEY is not configured on the server",
        )
    if x_api_key is None or not secrets.compare_digest(
        x_api_key.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or missing X-API-Key",
        )


# No router-wide API key dependency.
router = APIRouter(prefix="/simulation", tags=["simulation"])


@router.get(
    "/users",
    response_model=list[SimUserOut],
    dependencies=[Depends(require_sim_key)],
)
def list_users(db: Session = Depends(get_db)):
    """List active registered users for the existing Unity flow."""
    return list(
        db.scalars(
            select(User)
            .where(User.is_active.is_(True))
            .order_by(User.id)
        )
    )


@router.post(
    "/scores",
    response_model=SimScoreOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_sim_key)],
)
def post_score(payload: SimScoreIn, db: Session = Depends(get_db)):
    """Store a score using the existing shared-key flow."""
    user = db.get(User, payload.user_id)

    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    if payload.email and payload.email.lower() != user.email.lower():
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Email does not match this user",
        )

    previous_best = db.scalar(
        select(func.max(SimulationScore.score)).where(
            SimulationScore.user_id == user.id
        )
    )

    row = SimulationScore(
        user_id=user.id,
        player_name=user.full_name,
        player_email=user.email,
        score=payload.score,
    )

    db.add(row)
    db.commit()
    db.refresh(row)

    return SimScoreOut(
        id=row.id,
        user_id=user.id,
        user_name=row.player_name,
        score=row.score,
        best_score=max(row.score, previous_best)
        if previous_best is not None
        else row.score,
        is_personal_best=previous_best is None or row.score > previous_best,
        created_at=row.created_at,
    )


@router.post(
    "/results",
    response_model=SimResultOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_simulation_result(
    payload: SimResultIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save Unity's AI-evaluated result for the authenticated user."""
    result = SimulationResult(
        user_id=current_user.id,
        score=payload.score,
        notes=payload.notes,
    )

    db.add(result)
    db.commit()
    db.refresh(result)

    return result


@router.post(
    "/scenario-results",
    response_model=SimScenarioResultOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_sim_key)],
)
def post_scenario_result(payload: SimScenarioResultIn, db: Session = Depends(get_db)):
    """Store a numbered scenario attempt using the existing shared-key Unity flow."""
    user = db.get(User, payload.user_id)

    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    result = SimulationScenarioResult(
        user_id=user.id,
        scenario_id=payload.scenario_id,
        score=payload.score,
        notes=payload.notes,
    )

    db.add(result)
    db.commit()
    db.refresh(result)

    return result
