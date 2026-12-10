"""Resume upload and Gemini-powered resume analysis schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ResumeAnalysisResult(BaseModel):
    """Structured output contract returned by the Gemini resume analyzer."""

    summary: str
    detected_roles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    experience_years: float | None = Field(default=None, ge=0)
    education: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)


class ResumeUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    is_primary: bool | None = None


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    file_name: str
    storage_path: str
    mime_type: str
    file_size_bytes: int
    is_primary: bool
    parse_status: str
    extracted_skills: list[str] = Field(default_factory=list)
    extracted_text_preview: str | None = None
    ai_analysis: ResumeAnalysisResult | None = None
    download_url: str | None = None
    analyzed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
