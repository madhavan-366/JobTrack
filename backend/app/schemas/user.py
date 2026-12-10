"""User profile, preferences, and notification schemas."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WorkMode(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"


class ExperienceLevel(StrEnum):
    FRESHER = "fresher"
    INTERNSHIP = "internship"
    EXPERIENCED = "experienced"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    INTERNSHIP = "internship"


class ProfileUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=250)
    phone: str | None = Field(default=None, max_length=40)
    current_location: str | None = Field(default=None, max_length=160)
    years_of_experience: int | None = Field(default=None, ge=0, le=60)
    avatar_url: str | None = None
    onboarding_completed: bool | None = None


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str | None = None
    headline: str | None = None
    phone: str | None = None
    current_location: str | None = None
    years_of_experience: int | None = None
    avatar_url: str | None = None
    onboarding_completed: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserPreferencesIn(BaseModel):
    """Multi-user configurable job preferences."""

    preferred_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    work_modes: list[WorkMode] = Field(default_factory=list)
    experience_levels: list[ExperienceLevel] = Field(default_factory=list)
    employment_types: list[EmploymentType] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    preferred_industries: list[str] = Field(default_factory=list)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str = Field(default="INR", max_length=10)

    @model_validator(mode="after")
    def validate_salary_range(self) -> "UserPreferencesIn":
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("salary_max must be greater than or equal to salary_min.")
        return self


class UserPreferencesOut(UserPreferencesIn):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    updated_at: datetime | None = None


class NotificationPreferencesIn(BaseModel):
    email_digest_enabled: bool = True
    digest_frequency: str = Field(default="daily", pattern="^(instant|daily|weekly|off)$")
    min_match_score_alert: int = Field(default=75, ge=0, le=100)
    follow_up_reminders_enabled: bool = True


class NotificationPreferencesOut(NotificationPreferencesIn):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    updated_at: datetime | None = None
