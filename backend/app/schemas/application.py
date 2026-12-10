"""Saved jobs and application tracker schemas."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ApplicationStatus(StrEnum):
    INTERESTED = "interested"
    APPLIED = "applied"
    ASSESSMENT = "assessment"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"


class StatusHistoryEntry(BaseModel):
    status: str
    changed_at: datetime
    note: str | None = None


class SavedJobCreate(BaseModel):
    job_id: UUID
    notes: str | None = None


class SavedJobUpdate(BaseModel):
    notes: str | None = None


class SavedJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    job_id: UUID
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    job_title: str | None = None
    company_name: str | None = None
    location: str | None = None
    work_mode: str | None = None
    employment_type: str | None = None
    source_slug: str | None = None
    source_name: str | None = None
    apply_url: str | None = None
    skills_required: list[str] = Field(default_factory=list)
    application_status: str | None = None


class ApplicationCreate(BaseModel):
    job_id: UUID | None = None
    resume_id: UUID | None = None
    job_title: str = Field(min_length=1, max_length=250)
    company_name: str = Field(min_length=1, max_length=200)
    source_name: str | None = None
    job_url: str | None = None
    status: ApplicationStatus = ApplicationStatus.INTERESTED
    next_follow_up_at: datetime | None = None
    notes: str | None = None


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    resume_id: UUID | None = None
    next_follow_up_at: datetime | None = None
    notes: str | None = None
    status_note: str | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    job_id: UUID | None = None
    resume_id: UUID | None = None
    job_title: str
    company_name: str
    source_name: str | None = None
    job_url: str | None = None
    status: str
    applied_at: datetime | None = None
    next_follow_up_at: datetime | None = None
    notes: str | None = None
    status_history: list[StatusHistoryEntry] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
