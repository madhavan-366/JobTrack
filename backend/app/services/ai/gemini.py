"""Google Gemini AI implementation using the official Google Gen AI Python SDK."""

import logging
from uuid import UUID

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, Field

from app.core.config import Settings
from app.core.exceptions import AIServiceExecutionError, AIServiceNotConfiguredError
from app.schemas.job import JobMatchOut, NormalizedJobSchema
from app.schemas.resume import ResumeAnalysisResult
from app.schemas.user import UserPreferencesIn
from app.services.ai.base import AIService
from app.services.matching.scorer import (
    compute_preference_alignment,
    compute_skill_overlap_score,
)

logger = logging.getLogger(__name__)

FALLBACK_GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-2.5-flash-lite")


class _GeminiMatchNarrative(BaseModel):
    semantic_adjustment: float = Field(ge=-15, le=15)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    explanation: str


class GeminiAIService(AIService):
    """Gemini-backed AI service using `google-genai` (no third-party paid LLMs)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._settings.is_gemini_configured:
            raise AIServiceNotConfiguredError()
        if self._client is None:
            self._client = genai.Client(api_key=self._settings.gemini_api_key)
        return self._client

    def _candidate_models(self) -> list[str]:
        configured = self._settings.gemini_model.strip()
        ordered = [configured] if configured else []
        for fallback in FALLBACK_GEMINI_MODELS:
            if fallback not in ordered:
                ordered.append(fallback)
        return ordered

    async def _generate_structured(
        self,
        *,
        prompt: str,
        response_schema: type[BaseModel],
    ) -> str:
        client = self._get_client()
        last_error: genai_errors.APIError | None = None

        for model_name in self._candidate_models():
            try:
                response = await client.aio.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=response_schema,
                        temperature=0.2,
                    ),
                )
                if not response.text:
                    raise AIServiceExecutionError("Gemini returned an empty structured response.")
                return response.text
            except genai_errors.APIError as exc:
                last_error = exc
                if exc.code == 404:
                    logger.warning(
                        "Gemini model '%s' returned 404; trying next fallback model.", model_name
                    )
                    continue
                logger.warning("Gemini APIError (%s): %s", model_name, exc.message)
                raise AIServiceExecutionError(
                    f"Gemini API rejected the request (status {exc.code})."
                ) from exc

        status_code = last_error.code if last_error else 404
        raise AIServiceExecutionError(
            f"No configured Gemini model succeeded (last status {status_code})."
        )

    async def analyze_resume(self, resume_text: str) -> ResumeAnalysisResult:
        """Analyze raw resume text into structured ResumeAnalysisResult using Gemini."""
        cleaned = resume_text.strip()
        if not cleaned:
            raise AIServiceExecutionError("Cannot analyze empty resume text.")

        prompt = (
            "Analyze the following resume text and return structured candidate insights. "
            "Extract only skills, education, roles, and experience grounded in the text; "
            "do not fabricate credentials.\n\n"
            f"Resume:\n{cleaned[:24000]}"
        )
        raw_json = await self._generate_structured(
            prompt=prompt,
            response_schema=ResumeAnalysisResult,
        )
        try:
            return ResumeAnalysisResult.model_validate_json(raw_json)
        except ValueError as exc:
            logger.warning("Gemini output validation failed: %s", exc)
            raise AIServiceExecutionError(
                "Gemini returned malformed structured output for resume analysis."
            ) from exc

    async def explain_job_match(
        self,
        resume_analysis: ResumeAnalysisResult,
        preferences: UserPreferencesIn,
        job: NormalizedJobSchema,
    ) -> JobMatchOut:
        """Combine deterministic skill/preference alignment with Gemini semantic rationale."""
        candidate_skills = list(
            dict.fromkeys([*resume_analysis.skills, *preferences.skills])
        )
        skill_score, matched, missing = compute_skill_overlap_score(candidate_skills, job)
        pref_score = compute_preference_alignment(preferences, job)
        baseline_score = round((skill_score * 0.7) + (pref_score * 0.3), 2)

        prompt = (
            "Evaluate how well this candidate matches the target job posting.\n"
            "Return:\n"
            "- semantic_adjustment (-15 to +15) based on role/domain alignment\n"
            "- matched_skills (skills from candidate relevant to this job)\n"
            "- missing_skills (important skills in job missing from candidate)\n"
            "- explanation (2-3 concise sentences explaining strengths and gaps).\n\n"
            f"Candidate Summary: {resume_analysis.summary}\n"
            f"Candidate Roles: {', '.join(resume_analysis.detected_roles)}\n"
            f"Candidate Skills: {', '.join(candidate_skills)}\n"
            f"Candidate Experience Years: {resume_analysis.experience_years}\n"
            f"Preferred Roles: {', '.join(preferences.preferred_roles)}\n"
            f"Preferred Locations: {', '.join(preferences.preferred_locations)}\n\n"
            f"Job Title: {job.title}\n"
            f"Company: {job.company_name}\n"
            f"Location: {job.location or 'Unspecified'}\n"
            f"Work Mode: {job.work_mode or 'Unspecified'}\n"
            f"Required Skills: {', '.join(job.skills_required)}\n"
            f"Job Description:\n{job.description[:6000]}"
        )
        raw_json = await self._generate_structured(
            prompt=prompt,
            response_schema=_GeminiMatchNarrative,
        )
        try:
            parsed = _GeminiMatchNarrative.model_validate_json(raw_json)
            final_score = round(
                max(0.0, min(100.0, baseline_score + parsed.semantic_adjustment)),
                2,
            )
            return JobMatchOut(
                job_id=UUID(int=0),
                overall_score=final_score,
                skill_match_score=skill_score,
                preference_match_score=pref_score,
                matched_skills=parsed.matched_skills or matched,
                missing_skills=parsed.missing_skills or missing,
                explanation=parsed.explanation,
            )
        except ValueError as exc:
            logger.warning("Gemini match validation failed: %s", exc)
            raise AIServiceExecutionError(
                "Gemini returned malformed structured output for job match."
            ) from exc
