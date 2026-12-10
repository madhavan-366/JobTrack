"""Authenticated Resume upload, Gemini analysis, listing, and deletion endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_db
from app.schemas.resume import ResumeOut, ResumeUpdateIn
from app.services import resume_service

router = APIRouter(prefix="/resumes", tags=["Resumes"])


@router.get("", response_model=list[ResumeOut])
def list_resumes(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[ResumeOut]:
    """List all resumes owned by the authenticated user."""
    return resume_service.list_user_resumes(db, user_id=current_user.user_id, settings=settings)


@router.post("", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form()] = None,
    is_primary: Annotated[bool, Form()] = True,
    analyze: Annotated[bool, Form()] = True,
) -> ResumeOut:
    """Upload a PDF/DOCX/TXT resume to private storage and analyze via Gemini."""
    content = await file.read()
    return await resume_service.upload_and_analyze_resume(
        db,
        user=current_user,
        settings=settings,
        filename=file.filename or "resume.pdf",
        mime_type=file.content_type or "application/octet-stream",
        content=content,
        title=title,
        is_primary=is_primary,
        run_analysis=analyze,
    )


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(
    resume_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ResumeOut:
    """Fetch a single owned resume including a short-lived signed download URL."""
    return resume_service.get_user_resume(
        db, user_id=current_user.user_id, resume_id=resume_id, settings=settings
    )


@router.post("/{resume_id}/analyze", response_model=ResumeOut)
async def analyze_existing_resume(
    resume_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ResumeOut:
    """Run Gemini structured analysis on an existing owned resume."""
    return await resume_service.reanalyze_user_resume(
        db, user_id=current_user.user_id, resume_id=resume_id, settings=settings
    )


@router.patch("/{resume_id}", response_model=ResumeOut)
def update_resume(
    resume_id: UUID,
    payload: ResumeUpdateIn,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ResumeOut:
    """Update resume title or primary flag."""
    return resume_service.update_user_resume(
        db,
        user_id=current_user.user_id,
        resume_id=resume_id,
        payload=payload,
        settings=settings,
    )


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: UUID,
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Delete an owned resume from Supabase Storage and PostgreSQL."""
    resume_service.delete_user_resume(
        db, user_id=current_user.user_id, resume_id=resume_id, settings=settings
    )
