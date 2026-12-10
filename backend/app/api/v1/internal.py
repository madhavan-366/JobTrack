"""Notification digest preview and cron-authenticated background job endpoints."""

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_db
from app.services import notification_service, scheduler_service
from app.services.user_service import ensure_user_profile

router = APIRouter(tags=["Notifications & Scheduled Jobs"])


def verify_cron_secret(
    settings: Annotated[Settings, Depends(get_settings)],
    x_cron_secret: Annotated[str | None, Header()] = None,
) -> None:
    """Enforce constant-time verification of `X-Cron-Secret` for automated schedulers."""
    if not settings.cron_secret.strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheduled cron endpoint is disabled (CRON_SECRET not configured).",
        )
    if not x_cron_secret or not secrets.compare_digest(x_cron_secret, settings.cron_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid cron secret.",
        )


@router.get("/notifications/digest-preview")
def preview_my_digest(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Preview the authenticated user's personalized job & follow-up digest without sending email."""
    ensure_user_profile(db, user_id=current_user.user_id, email=current_user.email)
    digest = notification_service.build_user_digest(db, user_id=current_user.user_id)
    if digest is None:
        return {
            "enabled": False,
            "reason": "Email digest is disabled or frequency is set to off.",
            "top_matches": [],
            "upcoming_follow_ups": [],
        }
    return {
        "enabled": True,
        "digest_frequency": digest.digest_frequency,
        "min_match_score": digest.min_match_score,
        "subject": digest.subject,
        "top_matches": digest.top_matches,
        "upcoming_follow_ups": digest.upcoming_follow_ups,
    }


@router.post("/internal/cron/sync-ats", dependencies=[Depends(verify_cron_secret)])
async def trigger_scheduled_ats_sync(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    """Trigger configured Greenhouse and Lever ATS synchronization (cron-authenticated)."""
    return await scheduler_service.run_scheduled_ats_sync(db, settings)


@router.post("/internal/cron/send-digests", dependencies=[Depends(verify_cron_secret)])
async def trigger_digest_dispatch(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    frequency: Annotated[str | None, Query(pattern="^(instant|daily|weekly)$")] = None,
) -> dict:
    """Generate and dispatch notification digests to opted-in users (cron-authenticated)."""
    return await notification_service.dispatch_notification_digests(
        db, settings, frequency_filter=frequency
    )
