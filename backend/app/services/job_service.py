"""Job ingestion, deduplication, manual import, and user-scoped search services."""

import json
import math
import re
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.adapters.greenhouse import GreenhouseAdapter
from app.adapters.helpers import infer_skills, strip_html
from app.adapters.lever import LeverAdapter
from app.core.exceptions import JobTrackError, NotFoundError
from app.core.security import AuthenticatedUser
from app.db.models import Application, Job, JobSource, SavedJob
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.job import (
    ATSSyncIn,
    ATSSyncOut,
    JobOut,
    JobSearchQuery,
    ManualJobImportIn,
    NormalizedJobSchema,
)
from app.services.normalization.normalizer import build_normalized_job
from app.services.user_service import ensure_user_profile


def _ensure_job_source(db: Session, slug: str) -> JobSource:
    source = db.scalar(select(JobSource).where(JobSource.slug == slug))
    if source is not None:
        return source
    # Defensive fallback if source slug isn't seeded yet
    source = JobSource(
        slug=slug,
        name=slug.replace("_", " ").title(),
        integration_type="user_submitted" if slug == "manual_import" else "public_ats_api",
        integration_status="active",
        is_enabled=True,
    )
    db.add(source)
    db.flush()
    return source


def _to_job_out(
    job: Job,
    source: JobSource,
    *,
    is_saved: bool = False,
    application_status: str | None = None,
) -> JobOut:
    return JobOut(
        id=job.id,
        source_id=job.source_id,
        source_slug=source.slug,
        source_name=source.name,
        external_job_id=job.external_job_id,
        dedup_fingerprint=job.dedup_fingerprint,
        canonical_job_id=job.canonical_job_id,
        title=job.title,
        company_name=job.company_name,
        location=job.location,
        work_mode=job.work_mode,
        experience_level=job.experience_level,
        employment_type=job.employment_type,
        industry=job.industry,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        skills_required=job.skills_required or [],
        description=job.description,
        apply_url=job.apply_url,
        posted_at=job.posted_at,
        is_active=job.is_active,
        imported_by_user_id=job.imported_by_user_id,
        is_saved=is_saved,
        application_status=application_status,
        created_at=job.created_at,
    )


def ingest_normalized_jobs(
    db: Session,
    items: list[NormalizedJobSchema],
    *,
    imported_by_user_id: UUID | None = None,
) -> tuple[int, int, int, list[Job]]:
    """Upsert normalized jobs into PostgreSQL and link cross-platform duplicates."""
    inserted = 0
    updated = 0
    duplicates_linked = 0
    persisted: list[Job] = []

    for item in items:
        source = _ensure_job_source(db, item.source_slug)
        existing = db.scalar(
            select(Job).where(
                Job.source_id == source.id,
                Job.external_job_id == item.external_job_id,
            )
        )

        # Find an existing canonical record with the same cross-platform fingerprint
        canonical = db.scalar(
            select(Job)
            .where(
                Job.dedup_fingerprint == item.dedup_fingerprint,
                Job.canonical_job_id.is_(None),
                or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == imported_by_user_id),
            )
            .order_by(Job.created_at.asc())
        )

        if existing is not None:
            existing.title = item.title
            existing.company_name = item.company_name
            existing.location = item.location
            existing.work_mode = str(item.work_mode.value) if item.work_mode else None
            existing.experience_level = (
                str(item.experience_level.value) if item.experience_level else None
            )
            existing.employment_type = (
                str(item.employment_type.value) if item.employment_type else None
            )
            existing.industry = item.industry
            existing.salary_min = item.salary_min
            existing.salary_max = item.salary_max
            existing.salary_currency = item.salary_currency
            existing.skills_required = item.skills_required
            existing.description = item.description
            existing.apply_url = str(item.apply_url)
            existing.posted_at = item.posted_at
            existing.raw_metadata = item.raw_metadata
            updated += 1
            persisted.append(existing)
        else:
            canonical_id = canonical.id if canonical is not None else None
            if canonical_id is not None:
                duplicates_linked += 1

            job = Job(
                source_id=source.id,
                external_job_id=item.external_job_id,
                dedup_fingerprint=item.dedup_fingerprint,
                canonical_job_id=canonical_id,
                title=item.title,
                company_name=item.company_name,
                location=item.location,
                work_mode=str(item.work_mode.value) if item.work_mode else None,
                experience_level=(
                    str(item.experience_level.value) if item.experience_level else None
                ),
                employment_type=(
                    str(item.employment_type.value) if item.employment_type else None
                ),
                industry=item.industry,
                salary_min=item.salary_min,
                salary_max=item.salary_max,
                salary_currency=item.salary_currency,
                skills_required=item.skills_required,
                description=item.description,
                apply_url=str(item.apply_url),
                posted_at=item.posted_at,
                imported_by_user_id=imported_by_user_id,
                raw_metadata=item.raw_metadata,
            )
            db.add(job)
            db.flush()
            inserted += 1
            persisted.append(job)

        source.last_synced_at = datetime.now(UTC)

    db.commit()
    for job in persisted:
        db.refresh(job)
    return inserted, updated, duplicates_linked, persisted


async def _extract_public_url_metadata(url: str) -> dict[str, str]:
    """Politely fetch public JobPosting JSON-LD or OpenGraph tags if accessible (HTTP 200)."""
    extracted: dict[str, str] = {}
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await client.get(
                url,
                headers={"User-Agent": "JobTrackBot/0.1 (+https://jobtrack.local)"},
            )
        if resp.status_code != 200 or "text/html" not in resp.headers.get("content-type", ""):
            return extracted

        html_text = resp.text[:250000]
        # Try schema.org JobPosting JSON-LD
        for match in re.finditer(
            r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
            html_text,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            try:
                data = json.loads(match.group(1).strip())
            except ValueError:
                continue
            nodes = data if isinstance(data, list) else [data]
            for node in nodes:
                if isinstance(node, dict) and node.get("@type") == "JobPosting":
                    if node.get("title"):
                        extracted["title"] = str(node["title"]).strip()
                    org = node.get("hiringOrganization")
                    if isinstance(org, dict) and org.get("name"):
                        extracted["company_name"] = str(org["name"]).strip()
                    if node.get("description"):
                        extracted["description"] = strip_html(str(node["description"]))
                    return extracted

        og_title = re.search(
            r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
            html_text,
            flags=re.IGNORECASE,
        )
        if og_title:
            extracted["title"] = og_title.group(1).strip()
        elif title_tag := re.search(
            r"<title[^>]*>(.*?)</title>", html_text, flags=re.IGNORECASE | re.DOTALL
        ):
            extracted["title"] = strip_html(title_tag.group(1))
    except httpx.HTTPError:
        return extracted
    return extracted


async def import_manual_job(
    db: Session,
    *,
    user: AuthenticatedUser,
    payload: ManualJobImportIn,
) -> JobOut:
    """Import a job via manual description and/or public URL into the user's private workspace."""
    ensure_user_profile(db, user_id=user.user_id, email=user.email)

    title = (payload.title or "").strip()
    company = (payload.company_name or "").strip()
    description = (payload.description or "").strip()
    apply_url = (payload.apply_url or "").strip()

    if apply_url and (not title or not description):
        url_meta = await _extract_public_url_metadata(apply_url)
        title = title or url_meta.get("title", "")
        company = company or url_meta.get("company_name", "")
        description = description or url_meta.get("description", "")

    if not title or not company:
        raise JobTrackError(
            "Please provide both job title and company name (the URL did not expose public job metadata).",
            code="missing_job_details",
        )

    final_description = description or f"{title} at {company}"
    skills = list(
        dict.fromkeys(
            [s.strip() for s in payload.skills_required if s.strip()]
            or infer_skills(f"{title}\n{final_description}")
        )
    )

    source_slug = payload.source_slug.strip() or "manual_import"
    normalized = build_normalized_job(
        source_slug=source_slug,
        external_job_id=f"manual:{user.user_id}:{uuid4()}",
        title=title,
        company_name=company,
        location=payload.location,
        work_mode=payload.work_mode,
        experience_level=payload.experience_level,
        employment_type=payload.employment_type,
        industry=payload.industry,
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        salary_currency=payload.salary_currency,
        skills_required=skills,
        description=final_description,
        apply_url=apply_url or "https://jobtrack.local/manual-entry",
        raw_metadata={"imported_manually": True},
    )
    normalized.posted_at = datetime.now(UTC)

    _, _, _, persisted = ingest_normalized_jobs(
        db, [normalized], imported_by_user_id=user.user_id
    )
    job = persisted[0]
    source = db.get(JobSource, job.source_id)
    assert source is not None
    return _to_job_out(job, source)


async def sync_public_ats_board(db: Session, payload: ATSSyncIn) -> ATSSyncOut:
    """Ingest jobs from a permitted public Greenhouse or Lever board."""
    if payload.provider == "greenhouse":
        adapter = GreenhouseAdapter()
    elif payload.provider == "lever":
        adapter = LeverAdapter()
    else:
        raise JobTrackError("Unsupported ATS provider.", code="unsupported_ats")

    jobs = await adapter.fetch_board_jobs(payload.board_token, limit=payload.limit)
    inserted, updated, duplicates_linked, _ = ingest_normalized_jobs(
        db, jobs, imported_by_user_id=None
    )
    return ATSSyncOut(
        provider=payload.provider,
        board_token=payload.board_token,
        fetched_count=len(jobs),
        inserted_count=inserted,
        updated_count=updated,
        duplicates_linked=duplicates_linked,
    )


def search_jobs_for_user(
    db: Session,
    *,
    user_id: UUID,
    filters: JobSearchQuery,
) -> PaginatedResponse[JobOut]:
    """Query jobs visible to user_id with filtering, pagination, and user status enrichment."""
    conditions = [
        Job.is_active.is_(True),
        or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == user_id),
    ]

    if filters.query and filters.query.strip():
        q = f"%{filters.query.strip()}%"
        conditions.append(
            or_(
                Job.title.ilike(q),
                Job.company_name.ilike(q),
                Job.description.ilike(q),
            )
        )

    if filters.locations:
        loc_clauses = [Job.location.ilike(f"%{loc.strip()}%") for loc in filters.locations if loc.strip()]
        if loc_clauses:
            conditions.append(or_(*loc_clauses))

    if filters.work_modes:
        conditions.append(Job.work_mode.in_([m.value for m in filters.work_modes]))

    if filters.experience_levels:
        conditions.append(Job.experience_level.in_([e.value for e in filters.experience_levels]))

    if filters.employment_types:
        conditions.append(Job.employment_type.in_([t.value for t in filters.employment_types]))

    if filters.salary_min is not None:
        conditions.append(or_(Job.salary_max.is_(None), Job.salary_max >= filters.salary_min))

    base_where = and_(*conditions)
    source_filter = (
        JobSource.slug.in_(filters.sources) if filters.sources else True
    )

    count_stmt = (
        select(func.count(Job.id))
        .select_from(Job)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(base_where, source_filter)
    )
    total_items = int(db.scalar(count_stmt) or 0)
    total_pages = math.ceil(total_items / filters.page_size) if total_items else 0
    offset = (filters.page - 1) * filters.page_size

    data_stmt = (
        select(Job, JobSource)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(base_where, source_filter)
        .order_by(Job.created_at.desc())
        .offset(offset)
        .limit(filters.page_size)
    )
    page_rows = db.execute(data_stmt).all()

    saved_job_ids = set(
        db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == user_id)).all()
    )
    app_rows = db.execute(
        select(Application.job_id, Application.status).where(
            Application.user_id == user_id,
            Application.job_id.is_not(None),
        )
    ).all()
    app_status_map = {job_id: status for job_id, status in app_rows if job_id is not None}

    items = [
        _to_job_out(
            job,
            source,
            is_saved=job.id in saved_job_ids,
            application_status=app_status_map.get(job.id),
        )
        for job, source in page_rows
    ]
    return PaginatedResponse(
        items=items,
        pagination=PaginationMeta(
            page=filters.page,
            page_size=filters.page_size,
            total_items=total_items,
            total_pages=total_pages,
        ),
    )


def get_job_for_user(db: Session, *, user_id: UUID, job_id: UUID) -> JobOut:
    """Return a single job if public or imported by user_id."""
    row = db.execute(
        select(Job, JobSource)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(
            Job.id == job_id,
            or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == user_id),
        )
    ).first()
    if row is None:
        raise NotFoundError("Job")
    job, source = row
    is_saved = (
        db.scalar(
            select(SavedJob.id).where(SavedJob.user_id == user_id, SavedJob.job_id == job_id)
        )
        is not None
    )
    app_status = db.scalar(
        select(Application.status).where(
            Application.user_id == user_id, Application.job_id == job_id
        )
    )
    return _to_job_out(job, source, is_saved=is_saved, application_status=app_status)


def delete_manual_job_for_user(db: Session, *, user_id: UUID, job_id: UUID) -> None:
    """Delete a manually imported job only if owned by user_id."""
    job = db.scalar(
        select(Job).where(Job.id == job_id, Job.imported_by_user_id == user_id)
    )
    if job is None:
        raise NotFoundError("Manual Job")
    db.delete(job)
    db.commit()
