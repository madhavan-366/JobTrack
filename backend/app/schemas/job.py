"""Common normalized job schema, search filter, import, ATS sync, and match schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.schemas.user import EmploymentType, ExperienceLevel, WorkMode


class NormalizedJobSchema(BaseModel):
    """Common normalized job representation across all job source adapters."""

    source_slug: str
    external_job_id: str
    dedup_fingerprint: str
    title: str
    company_name: str
    location: str | None = None
    work_mode: WorkMode | None = None
    experience_level: ExperienceLevel | None = None
    employment_type: EmploymentType | None = None
    industry: str | None = None
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str | None = "INR"
    skills_required: list[str] = Field(default_factory=list)
    description: str
    apply_url: HttpUrl | str
    posted_at: datetime | None = None
    expires_at: datetime | None = None
    raw_metadata: dict | None = None


class JobSearchQuery(BaseModel):
    """Filter and pagination parameters for job search."""

    query: str | None = None
    locations: list[str] = Field(default_factory=list)
    work_modes: list[WorkMode] = Field(default_factory=list)
    experience_levels: list[ExperienceLevel] = Field(default_factory=list)
    employment_types: list[EmploymentType] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    salary_min: int | None = Field(default=None, ge=0)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class ManualJobImportIn(BaseModel):
    """Import a job via URL and/or pasted description into the user's workspace."""

    title: str | None = Field(default=None, max_length=250)
    company_name: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    work_mode: WorkMode | None = None
    experience_level: ExperienceLevel | None = None
    employment_type: EmploymentType | None = None
    industry: str | None = Field(default=None, max_length=120)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default="INR", max_length=10)
    skills_required: list[str] = Field(default_factory=list)
    description: str | None = None
    apply_url: str | None = None
    source_slug: str = Field(default="manual_import", max_length=60)


class ATSSyncIn(BaseModel):
    """Trigger ingestion from a permitted public Greenhouse or Lever board."""

    provider: Literal["greenhouse", "lever"]
    board_token: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9._-]+$")
    limit: int = Field(default=25, ge=1, le=100)


class ATSSyncOut(BaseModel):
    provider: str
    board_token: str
    fetched_count: int
    inserted_count: int
    updated_count: int
    duplicates_linked: int


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    source_slug: str
    source_name: str
    external_job_id: str
    dedup_fingerprint: str
    canonical_job_id: UUID | None = None
    title: str
    company_name: str
    location: str | None = None
    work_mode: str | None = None
    experience_level: str | None = None
    employment_type: str | None = None
    industry: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    skills_required: list[str] = Field(default_factory=list)
    description: str
    apply_url: str
    posted_at: datetime | None = None
    is_active: bool = True
    imported_by_user_id: UUID | None = None
    is_saved: bool = False
    application_status: str | None = None
    created_at: datetime


class JobMatchOut(BaseModel):
    """Ranked match output between a user's resume/preferences and a job."""

    job_id: UUID
    overall_score: float = Field(ge=0, le=100)
    skill_match_score: float | None = Field(default=None, ge=0, le=100)
    preference_match_score: float | None = Field(default=None, ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    explanation: str | None = None


class JobMatchDetailOut(JobMatchOut):
    id: UUID
    resume_id: UUID | None = None
    ai_model_used: str | None = None
    eligibility: str
    job: JobOut
    updated_at: datetime


class MatchComputeIn(BaseModel):
    resume_id: UUID | None = None
    job_ids: list[UUID] | None = None
    use_gemini: bool = True
    max_jobs: int = Field(default=20, ge=1, le=50)


class JobSourceStatusOut(BaseModel):
    """Public capability metadata for a job platform adapter."""

    slug: str
    name: str
    integration_type: str
    integration_status: str
    is_enabled: bool
    has_public_api: bool
    requires_partner_approval: bool
    official_docs_url: str | None = None
    notes: str
