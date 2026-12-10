"""Authenticated Saved Jobs and Application Tracker endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_db
from app.schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationStatus,
    ApplicationUpdate,
    SavedJobCreate,
    SavedJobOut,
    SavedJobUpdate,
)
from app.services import tracker_service

router = APIRouter(tags=["Saved Jobs & Application Tracker"])


@router.get("/saved-jobs", response_model=list[SavedJobOut])
def list_saved_jobs(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SavedJobOut]:
    """List saved jobs owned by the authenticated user."""
    return tracker_service.list_saved_jobs(db, user_id=current_user.user_id)


@router.post("/saved-jobs", response_model=SavedJobOut, status_code=status.HTTP_201_CREATED)
def save_job(
    payload: SavedJobCreate,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SavedJobOut:
    """Bookmark a job for the authenticated user."""
    return tracker_service.save_job_for_user(db, user=current_user, payload=payload)


@router.patch("/saved-jobs/{job_id}", response_model=SavedJobOut)
def update_saved_job(
    job_id: UUID,
    payload: SavedJobUpdate,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SavedJobOut:
    """Update notes on a saved job."""
    return tracker_service.update_saved_job_notes(
        db, user_id=current_user.user_id, job_id=job_id, payload=payload
    )


@router.delete("/saved-jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_job(
    job_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Remove a saved job for the authenticated user."""
    tracker_service.remove_saved_job(db, user_id=current_user.user_id, job_id=job_id)


@router.get("/applications", response_model=list[ApplicationOut])
def list_applications(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
) -> list[ApplicationOut]:
    """List tracked job applications owned by the authenticated user."""
    return tracker_service.list_applications(
        db,
        user_id=current_user.user_id,
        status_filter=status_filter.value if status_filter else None,
    )


@router.post("/applications", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApplicationOut:
    """Create a new application tracker entry."""
    return tracker_service.create_application(db, user=current_user, payload=payload)


@router.patch("/applications/{application_id}", response_model=ApplicationOut)
def update_application(
    application_id: UUID,
    payload: ApplicationUpdate,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApplicationOut:
    """Update application status, notes, or follow-up reminder."""
    return tracker_service.update_application(
        db,
        user_id=current_user.user_id,
        application_id=application_id,
        payload=payload,
    )


@router.delete("/applications/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    application_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete an application tracker entry."""
    tracker_service.delete_application(
        db, user_id=current_user.user_id, application_id=application_id
    )
