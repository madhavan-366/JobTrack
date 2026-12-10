"""User-isolated resume upload, storage, Gemini analysis, and lifecycle services."""

import logging
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session
from storage3.exceptions import StorageException

from app.core.config import Settings
from app.core.exceptions import AIServiceExecutionError, AIServiceNotConfiguredError, NotFoundError
from app.core.security import AuthenticatedUser
from app.db.models import Resume
from app.schemas.resume import ResumeAnalysisResult, ResumeOut, ResumeUpdateIn
from app.services.ai.gemini import GeminiAIService
from app.services.resume_parser import extract_resume_text, validate_resume_upload
from app.services.storage.supabase_storage import SupabaseResumeStorage
from app.services.user_service import ensure_user_profile

logger = logging.getLogger(__name__)


def _to_resume_out(
    resume: Resume,
    *,
    storage: SupabaseResumeStorage | None = None,
    include_download_url: bool = False,
) -> ResumeOut:
    download_url = None
    if include_download_url and storage is not None and resume.storage_path:
        try:
            download_url = storage.create_signed_download_url(resume.storage_path)
        except Exception:  # noqa: BLE001 - signed URL failure should not break metadata read
            download_url = None

    analysis = (
        ResumeAnalysisResult.model_validate(resume.ai_analysis) if resume.ai_analysis else None
    )
    preview = (resume.extracted_text or "")[:600] or None

    return ResumeOut(
        id=resume.id,
        user_id=resume.user_id,
        title=resume.title,
        file_name=resume.file_name,
        storage_path=resume.storage_path,
        mime_type=resume.mime_type,
        file_size_bytes=resume.file_size_bytes,
        is_primary=resume.is_primary,
        parse_status=resume.parse_status,
        extracted_skills=resume.extracted_skills or [],
        extracted_text_preview=preview,
        ai_analysis=analysis,
        download_url=download_url,
        analyzed_at=resume.analyzed_at,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
    )


async def upload_and_analyze_resume(
    db: Session,
    *,
    user: AuthenticatedUser,
    settings: Settings,
    filename: str,
    mime_type: str,
    content: bytes,
    title: str | None = None,
    is_primary: bool = True,
    run_analysis: bool = True,
) -> ResumeOut:
    """Validate, extract text, upload to private Supabase Storage, and analyze via Gemini."""
    ensure_user_profile(db, user_id=user.user_id, email=user.email)
    ext = validate_resume_upload(filename, mime_type, content)
    extracted_text = extract_resume_text(content, ext)

    resume_id = uuid4()
    storage = SupabaseResumeStorage(settings)
    try:
        storage_path = storage.upload_resume(
            user_id=user.user_id,
            resume_id=resume_id,
            filename=filename,
            content=content,
            mime_type=mime_type or "application/octet-stream",
        )
    except StorageException:
        storage.ensure_private_bucket()
        storage_path = storage.upload_resume(
            user_id=user.user_id,
            resume_id=resume_id,
            filename=filename,
            content=content,
            mime_type=mime_type or "application/octet-stream",
        )

    if is_primary:
        db.execute(
            update(Resume)
            .where(Resume.user_id == user.user_id, Resume.is_primary.is_(True))
            .values(is_primary=False)
        )

    parse_status = "pending"
    ai_analysis_dict = None
    extracted_skills: list[str] = []
    analyzed_at = None

    if run_analysis:
        try:
            analysis = await GeminiAIService(settings).analyze_resume(extracted_text)
            ai_analysis_dict = analysis.model_dump()
            extracted_skills = [s.strip() for s in analysis.skills if s.strip()]
            parse_status = "completed"
            analyzed_at = datetime.now(UTC)
        except (AIServiceNotConfiguredError, AIServiceExecutionError):
            parse_status = "failed"

    resume = Resume(
        id=resume_id,
        user_id=user.user_id,
        title=(title or filename).strip()[:200],
        file_name=filename,
        storage_path=storage_path,
        mime_type=mime_type or "application/octet-stream",
        file_size_bytes=len(content),
        is_primary=is_primary,
        parse_status=parse_status,
        extracted_text=extracted_text,
        ai_analysis=ai_analysis_dict,
        extracted_skills=extracted_skills,
        analyzed_at=analyzed_at,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _to_resume_out(resume, storage=storage, include_download_url=True)


def list_user_resumes(
    db: Session,
    *,
    user_id: UUID,
    settings: Settings,
) -> list[ResumeOut]:
    """List all resumes belonging strictly to the authenticated user."""
    rows = db.scalars(
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.is_primary.desc(), Resume.created_at.desc())
    ).all()
    storage = SupabaseResumeStorage(settings) if settings.is_supabase_admin_configured else None
    return [_to_resume_out(row, storage=storage, include_download_url=False) for row in rows]


def get_user_resume(
    db: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    settings: Settings,
) -> ResumeOut:
    """Return a single resume only if owned by user_id."""
    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if resume is None:
        raise NotFoundError("Resume")
    storage = SupabaseResumeStorage(settings) if settings.is_supabase_admin_configured else None
    return _to_resume_out(resume, storage=storage, include_download_url=True)


async def reanalyze_user_resume(
    db: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    settings: Settings,
) -> ResumeOut:
    """Run Gemini analysis again on an owned resume."""
    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if resume is None:
        raise NotFoundError("Resume")
    if not resume.extracted_text:
        raise AIServiceExecutionError("Resume has no extracted text to analyze.")

    analysis = await GeminiAIService(settings).analyze_resume(resume.extracted_text)
    resume.ai_analysis = analysis.model_dump()
    resume.extracted_skills = [s.strip() for s in analysis.skills if s.strip()]
    resume.parse_status = "completed"
    resume.analyzed_at = datetime.now(UTC)
    db.commit()
    db.refresh(resume)
    storage = SupabaseResumeStorage(settings) if settings.is_supabase_admin_configured else None
    return _to_resume_out(resume, storage=storage, include_download_url=True)


def update_user_resume(
    db: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    payload: ResumeUpdateIn,
    settings: Settings,
) -> ResumeOut:
    """Update resume title or mark as primary for the authenticated user."""
    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if resume is None:
        raise NotFoundError("Resume")

    if payload.is_primary:
        db.execute(
            update(Resume)
            .where(Resume.user_id == user_id, Resume.id != resume_id)
            .values(is_primary=False)
        )
        resume.is_primary = True
    elif payload.is_primary is False:
        resume.is_primary = False

    if payload.title is not None:
        resume.title = payload.title.strip()

    db.commit()
    db.refresh(resume)
    storage = SupabaseResumeStorage(settings) if settings.is_supabase_admin_configured else None
    return _to_resume_out(resume, storage=storage, include_download_url=False)


def delete_user_resume(
    db: Session,
    *,
    user_id: UUID,
    resume_id: UUID,
    settings: Settings,
) -> None:
    """Delete an owned resume from both Supabase Storage and PostgreSQL."""
    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if resume is None:
        raise NotFoundError("Resume")

    storage_path = resume.storage_path
    db.delete(resume)
    db.commit()

    if storage_path and settings.is_supabase_admin_configured:
        try:
            SupabaseResumeStorage(settings).delete_resume(storage_path)
        except Exception as exc:  # noqa: BLE001 - DB record already deleted; log orphaned storage error
            logger.warning("Failed to delete storage object %s: %s", storage_path, exc)
