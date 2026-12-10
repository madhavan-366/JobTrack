"""Authenticated job search, pagination, manual import, and ATS sync endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.job import (
    ATSSyncIn,
    ATSSyncOut,
    JobOut,
    JobSearchQuery,
    ManualJobImportIn,
)
from app.schemas.user import EmploymentType, ExperienceLevel, WorkMode
from app.services import job_service

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("", response_model=PaginatedResponse[JobOut])
def list_jobs(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    query: Annotated[str | None, Query()] = None,
    location: Annotated[list[str] | None, Query()] = None,
    work_mode: Annotated[list[WorkMode] | None, Query()] = None,
    experience_level: Annotated[list[ExperienceLevel] | None, Query()] = None,
    employment_type: Annotated[list[EmploymentType] | None, Query()] = None,
    source: Annotated[list[str] | None, Query()] = None,
    salary_min: Annotated[int | None, Query(ge=0)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[JobOut]:
    """Search and filter normalized jobs visible to the authenticated user."""
    filters = JobSearchQuery(
        query=query,
        locations=location or [],
        work_modes=work_mode or [],
        experience_levels=experience_level or [],
        employment_types=employment_type or [],
        sources=source or [],
        salary_min=salary_min,
        page=page,
        page_size=page_size,
    )
    return job_service.search_jobs_for_user(db, user_id=current_user.user_id, filters=filters)


@router.post("/import", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def import_job(
    payload: ManualJobImportIn,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobOut:
    """Import a job via manual description and/or public URL into the user's private workspace."""
    return await job_service.import_manual_job(db, user=current_user, payload=payload)


@router.post("/sync-ats", response_model=ATSSyncOut)
async def sync_ats_board(
    payload: ATSSyncIn,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ATSSyncOut:
    """Ingest normalized jobs from a permitted public Greenhouse or Lever board."""
    _ = current_user
    return await job_service.sync_public_ats_board(db, payload)


@router.get("/{job_id}", response_model=JobOut)
def get_job(
    job_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> JobOut:
    """Fetch a single job visible to the authenticated user."""
    return job_service.get_job_for_user(db, user_id=current_user.user_id, job_id=job_id)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_manual_job(
    job_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete a manually imported job owned by the authenticated user."""
    job_service.delete_manual_job_for_user(db, user_id=current_user.user_id, job_id=job_id)
