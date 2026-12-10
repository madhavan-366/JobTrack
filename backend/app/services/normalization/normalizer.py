"""Normalize raw platform payloads into JobTrack's NormalizedJobSchema."""

from app.schemas.job import NormalizedJobSchema
from app.schemas.user import EmploymentType, ExperienceLevel, WorkMode
from app.services.normalization.deduplicator import compute_job_fingerprint


def build_normalized_job(
    *,
    source_slug: str,
    external_job_id: str,
    title: str,
    company_name: str,
    description: str,
    apply_url: str,
    location: str | None = None,
    work_mode: WorkMode | None = None,
    experience_level: ExperienceLevel | None = None,
    employment_type: EmploymentType | None = None,
    industry: str | None = None,
    salary_min: int | None = None,
    salary_max: int | None = None,
    salary_currency: str | None = "INR",
    skills_required: list[str] | None = None,
    raw_metadata: dict | None = None,
) -> NormalizedJobSchema:
    """Create a validated NormalizedJobSchema with a computed dedup fingerprint."""
    fingerprint = compute_job_fingerprint(
        title=title,
        company_name=company_name,
        location=location,
    )
    return NormalizedJobSchema(
        source_slug=source_slug,
        external_job_id=external_job_id,
        dedup_fingerprint=fingerprint,
        title=title.strip(),
        company_name=company_name.strip(),
        location=location.strip() if location else None,
        work_mode=work_mode,
        experience_level=experience_level,
        employment_type=employment_type,
        industry=industry,
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=salary_currency,
        skills_required=sorted({skill.strip() for skill in (skills_required or []) if skill.strip()}),
        description=description.strip(),
        apply_url=apply_url,
        raw_metadata=raw_metadata,
    )
