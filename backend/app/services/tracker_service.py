"""User-isolated Saved Jobs and Application Tracker database services."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.security import AuthenticatedUser
from app.db.models import Application, Job, JobSource, Resume, SavedJob
from app.schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationStatus,
    ApplicationUpdate,
    SavedJobCreate,
    SavedJobOut,
    SavedJobUpdate,
)
from app.services.user_service import ensure_user_profile


def _to_saved_job_out(
    saved: SavedJob,
    job: Job,
    source: JobSource,
    application_status: str | None = None,
) -> SavedJobOut:
    return SavedJobOut(
        id=saved.id,
        user_id=saved.user_id,
        job_id=saved.job_id,
        notes=saved.notes,
        created_at=saved.created_at,
        updated_at=saved.updated_at,
        job_title=job.title,
        company_name=job.company_name,
        location=job.location,
        work_mode=job.work_mode,
        employment_type=job.employment_type,
        source_slug=source.slug,
        source_name=source.name,
        apply_url=job.apply_url,
        skills_required=job.skills_required or [],
        application_status=application_status,
    )


def list_saved_jobs(db: Session, *, user_id: UUID) -> list[SavedJobOut]:
    """List saved jobs belonging strictly to user_id."""
    rows = db.execute(
        select(SavedJob, Job, JobSource)
        .join(Job, SavedJob.job_id == Job.id)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(
            SavedJob.user_id == user_id,
            or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == user_id),
        )
        .order_by(SavedJob.created_at.desc())
    ).all()

    app_rows = db.execute(
        select(Application.job_id, Application.status).where(
            Application.user_id == user_id, Application.job_id.is_not(None)
        )
    ).all()
    app_map = {jid: st for jid, st in app_rows if jid is not None}

    return [_to_saved_job_out(s, j, src, app_map.get(j.id)) for s, j, src in rows]


def save_job_for_user(
    db: Session,
    *,
    user: AuthenticatedUser,
    payload: SavedJobCreate,
) -> SavedJobOut:
    """Bookmark a visible job for the authenticated user (idempotent)."""
    ensure_user_profile(db, user_id=user.user_id, email=user.email)
    row = db.execute(
        select(Job, JobSource)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(
            Job.id == payload.job_id,
            or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == user.user_id),
        )
    ).first()
    if row is None:
        raise NotFoundError("Job")
    job, source = row

    saved = db.scalar(
        select(SavedJob).where(
            SavedJob.user_id == user.user_id, SavedJob.job_id == payload.job_id
        )
    )
    if saved is None:
        saved = SavedJob(user_id=user.user_id, job_id=payload.job_id, notes=payload.notes)
        db.add(saved)
    elif payload.notes is not None:
        saved.notes = payload.notes

    db.commit()
    db.refresh(saved)

    app_status = db.scalar(
        select(Application.status).where(
            Application.user_id == user.user_id, Application.job_id == payload.job_id
        )
    )
    return _to_saved_job_out(saved, job, source, app_status)


def update_saved_job_notes(
    db: Session,
    *,
    user_id: UUID,
    job_id: UUID,
    payload: SavedJobUpdate,
) -> SavedJobOut:
    """Update private notes on an owned saved job."""
    row = db.execute(
        select(SavedJob, Job, JobSource)
        .join(Job, SavedJob.job_id == Job.id)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(SavedJob.user_id == user_id, SavedJob.job_id == job_id)
    ).first()
    if row is None:
        raise NotFoundError("Saved Job")
    saved, job, source = row
    saved.notes = payload.notes
    db.commit()
    db.refresh(saved)
    return _to_saved_job_out(saved, job, source)


def remove_saved_job(db: Session, *, user_id: UUID, job_id: UUID) -> None:
    """Remove a saved job strictly owned by user_id."""
    saved = db.scalar(
        select(SavedJob).where(SavedJob.user_id == user_id, SavedJob.job_id == job_id)
    )
    if saved is None:
        raise NotFoundError("Saved Job")
    db.delete(saved)
    db.commit()


def list_applications(
    db: Session,
    *,
    user_id: UUID,
    status_filter: str | None = None,
) -> list[ApplicationOut]:
    """List application tracker records belonging strictly to user_id."""
    stmt = select(Application).where(Application.user_id == user_id)
    if status_filter:
        stmt = stmt.where(Application.status == status_filter)
    rows = db.scalars(stmt.order_by(Application.updated_at.desc())).all()
    return [ApplicationOut.model_validate(row) for row in rows]


def create_application(
    db: Session,
    *,
    user: AuthenticatedUser,
    payload: ApplicationCreate,
) -> ApplicationOut:
    """Create a new application entry (or return/update existing if same job_id)."""
    ensure_user_profile(db, user_id=user.user_id, email=user.email)

    if payload.resume_id is not None:
        owned_resume = db.scalar(
            select(Resume.id).where(Resume.id == payload.resume_id, Resume.user_id == user.user_id)
        )
        if owned_resume is None:
            raise NotFoundError("Resume")

    if payload.job_id is not None:
        visible_job = db.scalar(
            select(Job.id).where(
                Job.id == payload.job_id,
                or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == user.user_id),
            )
        )
        if visible_job is None:
            raise NotFoundError("Job")

        existing = db.scalar(
            select(Application).where(
                Application.user_id == user.user_id, Application.job_id == payload.job_id
            )
        )
        if existing is not None:
            return update_application(
                db,
                user_id=user.user_id,
                application_id=existing.id,
                payload=ApplicationUpdate(
                    status=payload.status,
                    resume_id=payload.resume_id,
                    next_follow_up_at=payload.next_follow_up_at,
                    notes=payload.notes,
                ),
            )

    now = datetime.now(UTC)
    history = [{"status": payload.status.value, "changed_at": now.isoformat(), "note": "Created"}]
    app_row = Application(
        user_id=user.user_id,
        job_id=payload.job_id,
        resume_id=payload.resume_id,
        job_title=payload.job_title.strip(),
        company_name=payload.company_name.strip(),
        source_name=payload.source_name,
        job_url=payload.job_url,
        status=payload.status.value,
        applied_at=now if payload.status == ApplicationStatus.APPLIED else None,
        next_follow_up_at=payload.next_follow_up_at,
        notes=payload.notes,
        status_history=history,
    )
    db.add(app_row)
    db.commit()
    db.refresh(app_row)
    return ApplicationOut.model_validate(app_row)


def update_application(
    db: Session,
    *,
    user_id: UUID,
    application_id: UUID,
    payload: ApplicationUpdate,
) -> ApplicationOut:
    """Update status, notes, or follow-up date on an owned application."""
    app_row = db.scalar(
        select(Application).where(Application.id == application_id, Application.user_id == user_id)
    )
    if app_row is None:
        raise NotFoundError("Application")

    if payload.resume_id is not None:
        owned_resume = db.scalar(
            select(Resume.id).where(Resume.id == payload.resume_id, Resume.user_id == user_id)
        )
        if owned_resume is None:
            raise NotFoundError("Resume")
        app_row.resume_id = payload.resume_id

    if payload.status is not None and payload.status.value != app_row.status:
        now = datetime.now(UTC)
        history = list(app_row.status_history or [])
        history.append(
            {
                "status": payload.status.value,
                "changed_at": now.isoformat(),
                "note": payload.status_note or f"Moved to {payload.status.value}",
            }
        )
        app_row.status = payload.status.value
        app_row.status_history = history
        if payload.status == ApplicationStatus.APPLIED and app_row.applied_at is None:
            app_row.applied_at = now

    if payload.next_follow_up_at is not None:
        app_row.next_follow_up_at = payload.next_follow_up_at

    if payload.notes is not None:
        app_row.notes = payload.notes

    db.commit()
    db.refresh(app_row)
    return ApplicationOut.model_validate(app_row)


def delete_application(db: Session, *, user_id: UUID, application_id: UUID) -> None:
    """Delete an application record strictly owned by user_id."""
    app_row = db.scalar(
        select(Application).where(Application.id == application_id, Application.user_id == user_id)
    )
    if app_row is None:
        raise NotFoundError("Application")
    db.delete(app_row)
    db.commit()
