"""Authenticated AI job matching endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_db
from app.schemas.job import JobMatchDetailOut, MatchComputeIn
from app.services.matching import service as matching_service

router = APIRouter(prefix="/matches", tags=["AI Job Matches"])


@router.get("", response_model=list[JobMatchDetailOut])
def list_matches(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    min_score: float | None = Query(default=None, ge=0, le=100),
) -> list[JobMatchDetailOut]:
    """Return ranked job matches computed for the authenticated user."""
    return matching_service.list_matches_for_user(
        db, user_id=current_user.user_id, min_score=min_score
    )


@router.post("/compute", response_model=list[JobMatchDetailOut])
async def compute_matches(
    payload: MatchComputeIn,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[JobMatchDetailOut]:
    """Compute and store match scores and explanations for the user's resume & preferences."""
    return await matching_service.compute_matches_for_user(
        db, user=current_user, settings=settings, payload=payload
    )
