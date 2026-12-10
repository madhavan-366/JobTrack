"""Reusable AI service interface so business logic stays decoupled from SDK specifics."""

from abc import ABC, abstractmethod

from app.schemas.job import JobMatchOut, NormalizedJobSchema
from app.schemas.resume import ResumeAnalysisResult
from app.schemas.user import UserPreferencesIn


class AIService(ABC):
    """Abstract interface for AI-powered resume analysis and job matching."""

    @abstractmethod
    async def analyze_resume(self, resume_text: str) -> ResumeAnalysisResult:
        """Extract structured skills, roles, education, and feedback from resume text."""

    @abstractmethod
    async def explain_job_match(
        self,
        resume_analysis: ResumeAnalysisResult,
        preferences: UserPreferencesIn,
        job: NormalizedJobSchema,
    ) -> JobMatchOut:
        """Evaluate and explain how well a job matches a candidate's resume and preferences."""
