"""Authenticated Profile, User Preferences, and Notification Preferences endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_db
from app.schemas.user import (
    NotificationPreferencesIn,
    NotificationPreferencesOut,
    ProfileOut,
    ProfileUpdateIn,
    UserPreferencesIn,
    UserPreferencesOut,
)
from app.services import user_service

router = APIRouter(tags=["User Profile & Preferences"])


@router.get("/profile", response_model=ProfileOut)
def read_profile(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProfileOut:
    """Return the authenticated user's profile."""
    return ProfileOut.model_validate(user_service.get_profile(db, current_user))


@router.put("/profile", response_model=ProfileOut)
@router.patch("/profile", response_model=ProfileOut)
def upsert_profile(
    payload: ProfileUpdateIn,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProfileOut:
    """Update the authenticated user's profile."""
    return ProfileOut.model_validate(user_service.update_profile(db, current_user, payload))


@router.get("/preferences", response_model=UserPreferencesOut)
def read_preferences(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserPreferencesOut:
    """Return the authenticated user's job search preferences."""
    return UserPreferencesOut.model_validate(user_service.get_user_preferences(db, current_user))


@router.put("/preferences", response_model=UserPreferencesOut)
def save_preferences(
    payload: UserPreferencesIn,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserPreferencesOut:
    """Save the authenticated user's job search preferences."""
    return UserPreferencesOut.model_validate(
        user_service.update_user_preferences(db, current_user, payload)
    )


@router.get("/notifications", response_model=NotificationPreferencesOut)
def read_notification_preferences(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationPreferencesOut:
    """Return the authenticated user's notification preferences."""
    return NotificationPreferencesOut.model_validate(
        user_service.get_notification_preferences(db, current_user)
    )


@router.put("/notifications", response_model=NotificationPreferencesOut)
def save_notification_preferences(
    payload: NotificationPreferencesIn,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NotificationPreferencesOut:
    """Save the authenticated user's notification preferences."""
    return NotificationPreferencesOut.model_validate(
        user_service.update_notification_preferences(db, current_user, payload)
    )
