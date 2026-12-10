"""SQLAlchemy ORM models mirroring the Supabase PostgreSQL schema."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Profile(Base, TimestampMixin):
    """User profile linked 1:1 with Supabase auth.users(id)."""

    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    full_name: Mapped[str | None] = mapped_column(String(200))
    headline: Mapped[str | None] = mapped_column(String(250))
    phone: Mapped[str | None] = mapped_column(String(40))
    current_location: Mapped[str | None] = mapped_column(String(160))
    years_of_experience: Mapped[int | None] = mapped_column(Integer)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    resumes: Mapped[list["Resume"]] = relationship(back_populates="profile", cascade="all, delete-orphan")
    preferences: Mapped["UserPreference | None"] = relationship(
        back_populates="profile", cascade="all, delete-orphan", uselist=False
    )
    notification_preferences: Mapped["NotificationPreference | None"] = relationship(
        back_populates="profile", cascade="all, delete-orphan", uselist=False
    )


class Resume(Base, TimestampMixin):
    """Uploaded user resume metadata and Gemini-extracted structured insights."""

    __tablename__ = "resumes"
    __table_args__ = (
        Index("ix_resumes_user_active", "user_id", "is_primary"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    parse_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    ai_analysis: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    extracted_skills: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=list, nullable=False)
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    profile: Mapped["Profile"] = relationship(back_populates="resumes")


class UserPreference(Base, TimestampMixin):
    """Per-user job search preferences (never hardcoded globally)."""

    __tablename__ = "user_preferences"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    preferred_roles: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list, nullable=False)
    preferred_locations: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list, nullable=False)
    work_modes: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list, nullable=False)
    experience_levels: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list, nullable=False)
    employment_types: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list, nullable=False)
    skills: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=list, nullable=False)
    preferred_industries: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list, nullable=False)
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_max: Mapped[int | None] = mapped_column(Integer)
    salary_currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)

    profile: Mapped["Profile"] = relationship(back_populates="preferences")


class JobSource(Base, TimestampMixin):
    """Registry of supported and planned job platforms and their integration status."""

    __tablename__ = "job_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    integration_type: Mapped[str] = mapped_column(String(60), nullable=False)
    integration_status: Mapped[str] = mapped_column(String(60), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    official_docs_url: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Job(Base, TimestampMixin):
    """Normalized job listing schema across all permitted job sources."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source_id", "external_job_id", name="uq_jobs_source_external_id"),
        Index("ix_jobs_fingerprint", "dedup_fingerprint"),
        Index("ix_jobs_posted_at", "posted_at"),
        Index("ix_jobs_work_mode_emp_type", "work_mode", "employment_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("job_sources.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    external_job_id: Mapped[str] = mapped_column(String(200), nullable=False)
    dedup_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    work_mode: Mapped[str | None] = mapped_column(String(40))
    experience_level: Mapped[str | None] = mapped_column(String(40))
    employment_type: Mapped[str | None] = mapped_column(String(40))
    industry: Mapped[str | None] = mapped_column(String(120))
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_max: Mapped[int | None] = mapped_column(Integer)
    salary_currency: Mapped[str | None] = mapped_column(String(10))
    skills_required: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=list, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    apply_url: Mapped[str] = mapped_column(Text, nullable=False)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    imported_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    raw_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class JobMatch(Base, TimestampMixin):
    """Per-user AI + rule-based relevance match score against a normalized job."""

    __tablename__ = "job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", "resume_id", name="uq_job_matches_user_job_resume"),
        Index("ix_job_matches_user_score", "user_id", "overall_score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="SET NULL")
    )
    overall_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    skill_match_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    preference_match_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    matched_skills: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=list, nullable=False)
    missing_skills: Mapped[list[str]] = mapped_column(ARRAY(String(100)), default=list, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text)
    ai_model_used: Mapped[str | None] = mapped_column(String(80))


class SavedJob(Base, TimestampMixin):
    """Bookmarked jobs isolated per user."""

    __tablename__ = "saved_jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_saved_jobs_user_job"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text)


class Application(Base, TimestampMixin):
    """Per-user job application tracker pipeline."""

    __tablename__ = "applications"
    __table_args__ = (
        Index("ix_applications_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL")
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="SET NULL")
    )
    job_title: Mapped[str] = mapped_column(String(250), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_name: Mapped[str | None] = mapped_column(String(80))
    job_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40), default="interested", nullable=False)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    status_history: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)


class NotificationPreference(Base, TimestampMixin):
    """Per-user notification cadence and channel settings."""

    __tablename__ = "notification_preferences"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    email_digest_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    digest_frequency: Mapped[str] = mapped_column(String(30), default="daily", nullable=False)
    min_match_score_alert: Mapped[int] = mapped_column(Integer, default=75, nullable=False)
    follow_up_reminders_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    profile: Mapped["Profile"] = relationship(back_populates="notification_preferences")
