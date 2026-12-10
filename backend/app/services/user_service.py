"""User-scoped profile, preferences, and notification database services."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AuthenticatedUser
from app.db.models import NotificationPreference, Profile, UserPreference
from app.schemas.user import (
    NotificationPreferencesIn,
    ProfileUpdateIn,
    UserPreferencesIn,
)


def ensure_user_profile(
    db: Session,
    *,
    user_id: UUID,
    email: str | None = None,
) -> Profile:
    """Return the user's Profile row, provisioning starter records only if missing."""
    profile = db.get(Profile, user_id)
    if profile is not None:
        return profile

    profile = Profile(
        id=user_id,
        email=email or f"{user_id}@placeholder.local",
    )
    db.add(profile)
    db.flush()

    if db.scalar(select(UserPreference).where(UserPreference.user_id == user_id)) is None:
        db.add(UserPreference(user_id=user_id))

    if (
        db.scalar(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        )
        is None
    ):
        db.add(NotificationPreference(user_id=user_id))

    db.commit()
    db.refresh(profile)
    return profile


def get_profile(db: Session, user: AuthenticatedUser) -> Profile:
    """Fetch the authenticated user's profile."""
    return ensure_user_profile(db, user_id=user.user_id, email=user.email)


def update_profile(
    db: Session,
    user: AuthenticatedUser,
    payload: ProfileUpdateIn,
) -> Profile:
    """Update mutable profile fields for the authenticated user."""
    profile = ensure_user_profile(db, user_id=user.user_id, email=user.email)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile


def get_user_preferences(db: Session, user: AuthenticatedUser) -> UserPreference:
    """Fetch the authenticated user's job search preferences."""
    ensure_user_profile(db, user_id=user.user_id, email=user.email)
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == user.user_id))
    assert prefs is not None
    return prefs


def update_user_preferences(
    db: Session,
    user: AuthenticatedUser,
    payload: UserPreferencesIn,
) -> UserPreference:
    """Replace the authenticated user's job search preferences."""
    prefs = get_user_preferences(db, user)
    prefs.preferred_roles = [r.strip() for r in payload.preferred_roles if r.strip()]
    prefs.preferred_locations = [loc.strip() for loc in payload.preferred_locations if loc.strip()]
    prefs.work_modes = [str(m.value) for m in payload.work_modes]
    prefs.experience_levels = [str(lvl.value) for lvl in payload.experience_levels]
    prefs.employment_types = [str(emp.value) for emp in payload.employment_types]
    prefs.skills = [s.strip() for s in payload.skills if s.strip()]
    prefs.preferred_industries = [ind.strip() for ind in payload.preferred_industries if ind.strip()]
    prefs.salary_min = payload.salary_min
    prefs.salary_max = payload.salary_max
    prefs.salary_currency = payload.salary_currency
    db.commit()
    db.refresh(prefs)
    return prefs


def get_notification_preferences(
    db: Session, user: AuthenticatedUser
) -> NotificationPreference:
    """Fetch the authenticated user's notification preferences."""
    ensure_user_profile(db, user_id=user.user_id, email=user.email)
    notif = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.user_id)
    )
    assert notif is not None
    return notif


def update_notification_preferences(
    db: Session,
    user: AuthenticatedUser,
    payload: NotificationPreferencesIn,
) -> NotificationPreference:
    """Update the authenticated user's notification preferences."""
    notif = get_notification_preferences(db, user)
    notif.email_digest_enabled = payload.email_digest_enabled
    notif.digest_frequency = payload.digest_frequency
    notif.min_match_score_alert = payload.min_match_score_alert
    notif.follow_up_reminders_enabled = payload.follow_up_reminders_enabled
    db.commit()
    db.refresh(notif)
    return notif
