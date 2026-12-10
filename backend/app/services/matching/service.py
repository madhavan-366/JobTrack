"""User-isolated AI + rule-based job matching and ranking service."""

from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import (
    AIServiceExecutionError,
    AIServiceNotConfiguredError,
    JobTrackError,
    NotFoundError,
)
from app.core.security import AuthenticatedUser
from app.db.models import Application, Job, JobMatch, JobSource, Resume, SavedJob
from app.schemas.job import (
    JobMatchDetailOut,
    MatchComputeIn,
    NormalizedJobSchema,
)
from app.schemas.resume import ResumeAnalysisResult
from app.schemas.user import EmploymentType, ExperienceLevel, UserPreferencesIn, WorkMode
from app.services.ai.gemini import GeminiAIService
from app.services.job_service import _to_job_out
from app.services.matching.scorer import (
    compute_preference_alignment,
    compute_skill_overlap_score,
)
from app.services.user_service import ensure_user_profile, get_user_preferences


def classify_eligibility(score: float) -> str:
    if score >= 75:
        return "Strong Fit"
    if score >= 45:
        return "Partial Fit"
    return "Needs Review"


def _build_normalized_from_orm(job: Job, source: JobSource) -> NormalizedJobSchema:
    return NormalizedJobSchema(
        source_slug=source.slug,
        external_job_id=job.external_job_id,
        dedup_fingerprint=job.dedup_fingerprint,
        title=job.title,
        company_name=job.company_name,
        location=job.location,
        work_mode=WorkMode(job.work_mode) if job.work_mode in {"remote", "hybrid", "onsite"} else None,
        experience_level=(
            ExperienceLevel(job.experience_level)
            if job.experience_level in {"fresher", "internship", "experienced"}
            else None
        ),
        employment_type=(
            EmploymentType(job.employment_type)
            if job.employment_type in {"full_time", "internship"}
            else None
        ),
        industry=job.industry,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        skills_required=job.skills_required or [],
        description=job.description,
        apply_url=job.apply_url,
        posted_at=job.posted_at,
        raw_metadata=job.raw_metadata,
    )


async def compute_matches_for_user(
    db: Session,
    *,
    user: AuthenticatedUser,
    settings: Settings,
    payload: MatchComputeIn,
) -> list[JobMatchDetailOut]:
    """Compute and persist user-isolated job matches against active visible jobs."""
    ensure_user_profile(db, user_id=user.user_id, email=user.email)
    prefs_orm = get_user_preferences(db, user)

    resume: Resume | None = None
    if payload.resume_id is not None:
        resume = db.scalar(
            select(Resume).where(Resume.id == payload.resume_id, Resume.user_id == user.user_id)
        )
        if resume is None:
            raise NotFoundError("Resume")
    else:
        resume = db.scalar(
            select(Resume)
            .where(Resume.user_id == user.user_id)
            .order_by(Resume.is_primary.desc(), Resume.created_at.desc())
        )

    prefs_in = UserPreferencesIn(
        preferred_roles=prefs_orm.preferred_roles or [],
        preferred_locations=prefs_orm.preferred_locations or [],
        work_modes=[WorkMode(m) for m in (prefs_orm.work_modes or []) if m in {"remote", "hybrid", "onsite"}],
        experience_levels=[
            ExperienceLevel(e)
            for e in (prefs_orm.experience_levels or [])
            if e in {"fresher", "internship", "experienced"}
        ],
        employment_types=[
            EmploymentType(t)
            for t in (prefs_orm.employment_types or [])
            if t in {"full_time", "internship"}
        ],
        skills=prefs_orm.skills or [],
        preferred_industries=prefs_orm.preferred_industries or [],
        salary_min=prefs_orm.salary_min,
        salary_max=prefs_orm.salary_max,
        salary_currency=prefs_orm.salary_currency,
    )

    if resume and resume.ai_analysis:
        resume_analysis = ResumeAnalysisResult.model_validate(resume.ai_analysis)
    elif resume:
        resume_analysis = ResumeAnalysisResult(
            summary=(resume.extracted_text or resume.title)[:500],
            skills=resume.extracted_skills or [],
        )
    else:
        if not prefs_in.skills and not prefs_in.preferred_roles:
            raise JobTrackError(
                "Upload a resume or configure your skills and preferred roles in Profile & Settings first.",
                code="missing_candidate_context",
            )
        resume_analysis = ResumeAnalysisResult(
            summary=f"Candidate targeting {', '.join(prefs_in.preferred_roles) or 'software roles'}.",
            detected_roles=prefs_in.preferred_roles,
            skills=prefs_in.skills,
        )

    job_stmt = (
        select(Job, JobSource)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(
            Job.is_active.is_(True),
            or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == user.user_id),
        )
    )
    if payload.job_ids:
        job_stmt = job_stmt.where(Job.id.in_(payload.job_ids))

    job_rows = db.execute(job_stmt.order_by(Job.created_at.desc()).limit(payload.max_jobs)).all()
    if not job_rows:
        return []

    gemini_service = GeminiAIService(settings)
    candidate_skills = list(dict.fromkeys([*resume_analysis.skills, *prefs_in.skills]))
    resume_id = resume.id if resume else None

    for job, source in job_rows:
        normalized = _build_normalized_from_orm(job, source)
        skill_score, matched, missing = compute_skill_overlap_score(candidate_skills, normalized)
        pref_score = compute_preference_alignment(prefs_in, normalized)
        overall = round((skill_score * 0.7) + (pref_score * 0.3), 2) if normalized.skills_required else pref_score
        explanation = (
            f"Matched {len(matched)} of {len(normalized.skills_required)} listed skills; "
            f"preference alignment {pref_score:.0f}%."
            if normalized.skills_required
            else f"Preference alignment {pref_score:.0f}% (no explicit skills listed on job)."
        )
        model_used = "deterministic_rules"

        if payload.use_gemini and settings.is_gemini_configured:
            try:
                ai_match = await gemini_service.explain_job_match(
                    resume_analysis, prefs_in, normalized
                )
                overall = ai_match.overall_score
                skill_score = ai_match.skill_match_score if ai_match.skill_match_score is not None else skill_score
                pref_score = ai_match.preference_match_score if ai_match.preference_match_score is not None else pref_score
                matched = ai_match.matched_skills
                missing = ai_match.missing_skills
                explanation = ai_match.explanation or explanation
                model_used = settings.gemini_model
            except (AIServiceNotConfiguredError, AIServiceExecutionError):
                model_used = "deterministic_fallback"

        match_filter = [
            JobMatch.user_id == user.user_id,
            JobMatch.job_id == job.id,
            JobMatch.resume_id == resume_id if resume_id is not None else JobMatch.resume_id.is_(None),
        ]
        existing_match = db.scalar(select(JobMatch).where(and_(*match_filter)))
        if existing_match is None:
            existing_match = JobMatch(
                user_id=user.user_id,
                job_id=job.id,
                resume_id=resume_id,
                overall_score=overall,
                skill_match_score=skill_score,
                preference_match_score=pref_score,
                matched_skills=matched,
                missing_skills=missing,
                explanation=explanation,
                ai_model_used=model_used,
            )
            db.add(existing_match)
        else:
            existing_match.overall_score = overall
            existing_match.skill_match_score = skill_score
            existing_match.preference_match_score = pref_score
            existing_match.matched_skills = matched
            existing_match.missing_skills = missing
            existing_match.explanation = explanation
            existing_match.ai_model_used = model_used

    db.commit()
    return list_matches_for_user(db, user_id=user.user_id)


def list_matches_for_user(
    db: Session,
    *,
    user_id: UUID,
    min_score: float | None = None,
) -> list[JobMatchDetailOut]:
    """List ranked job matches strictly owned by user_id."""
    stmt = (
        select(JobMatch, Job, JobSource)
        .join(Job, JobMatch.job_id == Job.id)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(
            JobMatch.user_id == user_id,
            or_(Job.imported_by_user_id.is_(None), Job.imported_by_user_id == user_id),
        )
    )
    if min_score is not None:
        stmt = stmt.where(JobMatch.overall_score >= min_score)

    rows = db.execute(stmt.order_by(JobMatch.overall_score.desc(), JobMatch.updated_at.desc())).all()

    saved_ids = set(db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == user_id)).all())
    app_rows = db.execute(
        select(Application.job_id, Application.status).where(
            Application.user_id == user_id,
            Application.job_id.is_not(None),
        )
    ).all()
    app_map = {jid: st for jid, st in app_rows if jid is not None}

    results: list[JobMatchDetailOut] = []
    for match, job, source in rows:
        score = float(match.overall_score)
        results.append(
            JobMatchDetailOut(
                id=match.id,
                job_id=match.job_id,
                resume_id=match.resume_id,
                overall_score=score,
                skill_match_score=(
                    float(match.skill_match_score) if match.skill_match_score is not None else None
                ),
                preference_match_score=(
                    float(match.preference_match_score)
                    if match.preference_match_score is not None
                    else None
                ),
                matched_skills=match.matched_skills or [],
                missing_skills=match.missing_skills or [],
                explanation=match.explanation,
                ai_model_used=match.ai_model_used,
                eligibility=classify_eligibility(score),
                job=_to_job_out(
                    job,
                    source,
                    is_saved=job.id in saved_ids,
                    application_status=app_map.get(job.id),
                ),
                updated_at=match.updated_at,
            )
        )
    return results
