"""JobTrack MCP Server built with the official Python MCP SDK.

Supports both stdio (`python -m app.mcp_server.server --transport stdio`) and
Streamable HTTP (`--transport streamable-http`, or mounted in FastAPI at `/mcp`).
All user-specific tools require a verified user JWT and isolate data strictly
to that user's identity.
"""

import argparse
from uuid import UUID

from mcp.server import MCPServer

from app.adapters.registry import build_default_adapter_registry
from app.core.config import get_settings
from app.core.exceptions import JobTrackError
from app.schemas.application import ApplicationCreate, ApplicationStatus
from app.schemas.job import JobSearchQuery
from app.schemas.user import EmploymentType, ExperienceLevel, UserPreferencesIn, WorkMode
from app.services.matching.scorer import compute_skill_overlap_score
from app.services.mcp_context import UserScopedMCPService, open_user_scoped_session
from app.services.normalization.deduplicator import compute_job_fingerprint
from app.services.normalization.normalizer import build_normalized_job

mcp = MCPServer("JobTrack")
_registry = build_default_adapter_registry()


def _parse_uuid(raw_id: str, label: str) -> UUID:
    try:
        return UUID(raw_id.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid {label} UUID: '{raw_id}'.") from exc


# ------------------------------------------------------------------------------
# Public / Utility Tools
# ------------------------------------------------------------------------------
@mcp.tool()
def list_supported_job_sources() -> list[dict]:
    """List JobTrack job sources and their honest API integration availability."""
    return [cap.model_dump() for cap in _registry.list_capabilities()]


@mcp.tool()
def compute_dedup_fingerprint(title: str, company_name: str, location: str = "") -> str:
    """Compute a deterministic cross-platform deduplication fingerprint for a job listing."""
    return compute_job_fingerprint(title=title, company_name=company_name, location=location or None)


@mcp.tool()
def evaluate_skill_overlap(
    candidate_skills: list[str],
    job_title: str,
    company_name: str,
    required_skills: list[str],
) -> dict:
    """Compute deterministic skill overlap and skill gaps against a job's required skills."""
    job = build_normalized_job(
        source_slug="manual_evaluation",
        external_job_id="eval-preview",
        title=job_title,
        company_name=company_name,
        description="Skill evaluation preview",
        apply_url="https://example.invalid/apply",
        skills_required=required_skills,
    )
    score, matched, missing = compute_skill_overlap_score(candidate_skills, job)
    return {
        "skill_match_score": score,
        "matched_skills": matched,
        "missing_skills": missing,
    }


# ------------------------------------------------------------------------------
# Authenticated User-Scoped Tools: Resumes & Analysis
# ------------------------------------------------------------------------------
@mcp.tool()
def list_user_resumes(bearer_token: str = "") -> list[dict]:
    """List resumes uploaded by the authenticated user (without exposing other users' data)."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    settings = get_settings()
    with open_user_scoped_session() as db:
        return [r.model_dump(mode="json") for r in svc.list_resumes(db, settings)]


@mcp.tool()
def get_user_resume(resume_id: str, bearer_token: str = "") -> dict:
    """Retrieve structured resume insights and metadata for one owned resume."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    rid = _parse_uuid(resume_id, "resume_id")
    settings = get_settings()
    with open_user_scoped_session() as db:
        try:
            return svc.get_resume(db, rid, settings).model_dump(mode="json")
        except JobTrackError as exc:
            raise ValueError(exc.message) from exc


@mcp.tool()
async def analyze_user_resume(resume_id: str, bearer_token: str = "") -> dict:
    """Run Gemini structured analysis on an existing resume owned by the authenticated user."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    rid = _parse_uuid(resume_id, "resume_id")
    settings = get_settings()
    with open_user_scoped_session() as db:
        try:
            result = await svc.analyze_resume(db, rid, settings)
            return result.model_dump(mode="json")
        except JobTrackError as exc:
            raise ValueError(exc.message) from exc


# ------------------------------------------------------------------------------
# Authenticated User-Scoped Tools: Resume-Aware Job Search & Matching
# ------------------------------------------------------------------------------
@mcp.tool()
def search_user_jobs(
    query: str = "",
    locations: list[str] | None = None,
    work_modes: list[str] | None = None,
    experience_levels: list[str] | None = None,
    employment_types: list[str] | None = None,
    page: int = 1,
    page_size: int = 10,
    bearer_token: str = "",
) -> list[dict]:
    """Search normalized jobs visible to the authenticated user with filters and pagination."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    filters = JobSearchQuery(
        query=query or None,
        locations=locations or [],
        work_modes=[WorkMode(m) for m in (work_modes or [])],
        experience_levels=[ExperienceLevel(e) for e in (experience_levels or [])],
        employment_types=[EmploymentType(t) for t in (employment_types or [])],
        page=max(1, page),
        page_size=max(1, min(page_size, 50)),
    )
    with open_user_scoped_session() as db:
        jobs = svc.search_jobs(db, filters)
        return [job.model_dump(mode="json") for job in jobs]


@mcp.tool()
async def compute_user_job_matches(
    resume_id: str = "",
    use_gemini: bool = True,
    max_jobs: int = 15,
    bearer_token: str = "",
) -> list[dict]:
    """Match the authenticated user's resume & preferences against available jobs."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    rid = _parse_uuid(resume_id, "resume_id") if resume_id.strip() else None
    settings = get_settings()
    with open_user_scoped_session() as db:
        try:
            matches = await svc.compute_matches(
                db,
                settings,
                resume_id=rid,
                use_gemini=use_gemini,
                max_jobs=max(1, min(max_jobs, 50)),
            )
            return [m.model_dump(mode="json") for m in matches]
        except JobTrackError as exc:
            raise ValueError(exc.message) from exc


@mcp.tool()
def list_user_job_matches(min_score: float = 0.0, bearer_token: str = "") -> list[dict]:
    """List ranked job matches belonging strictly to the authenticated user."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    with open_user_scoped_session() as db:
        matches = svc.list_matches(db, min_score=min_score or None)
        return [match.model_dump(mode="json") for match in matches]


# ------------------------------------------------------------------------------
# Authenticated User-Scoped Tools: Saved Jobs
# ------------------------------------------------------------------------------
@mcp.tool()
def list_user_saved_jobs(bearer_token: str = "") -> list[dict]:
    """List jobs bookmarked by the authenticated user."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    with open_user_scoped_session() as db:
        return [item.model_dump(mode="json") for item in svc.list_saved_jobs(db)]


@mcp.tool()
def save_user_job(job_id: str, notes: str = "", bearer_token: str = "") -> dict:
    """Bookmark a visible job for the authenticated user."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    jid = _parse_uuid(job_id, "job_id")
    with open_user_scoped_session() as db:
        try:
            return svc.save_job(db, jid, notes or None).model_dump(mode="json")
        except JobTrackError as exc:
            raise ValueError(exc.message) from exc


@mcp.tool()
def remove_user_saved_job(job_id: str, bearer_token: str = "") -> dict:
    """Remove a bookmarked job belonging to the authenticated user."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    jid = _parse_uuid(job_id, "job_id")
    with open_user_scoped_session() as db:
        try:
            svc.remove_saved_job(db, jid)
            return {"removed": True, "job_id": str(jid)}
        except JobTrackError as exc:
            raise ValueError(exc.message) from exc


# ------------------------------------------------------------------------------
# Authenticated User-Scoped Tools: Application Tracker
# ------------------------------------------------------------------------------
@mcp.tool()
def list_user_applications(status: str = "", bearer_token: str = "") -> list[dict]:
    """List tracked job applications owned by the authenticated user."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    status_val = ApplicationStatus(status).value if status.strip() else None
    with open_user_scoped_session() as db:
        return [a.model_dump(mode="json") for a in svc.list_applications(db, status_val)]


@mcp.tool()
def create_user_application(
    job_title: str,
    company_name: str,
    status: str = "interested",
    job_id: str = "",
    source_name: str = "MCP Client",
    notes: str = "",
    bearer_token: str = "",
) -> dict:
    """Create a job application record for the authenticated user."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    jid = _parse_uuid(job_id, "job_id") if job_id.strip() else None
    payload = ApplicationCreate(
        job_id=jid,
        job_title=job_title,
        company_name=company_name,
        source_name=source_name or None,
        status=ApplicationStatus(status),
        notes=notes or None,
    )
    with open_user_scoped_session() as db:
        try:
            return svc.create_application(db, payload).model_dump(mode="json")
        except JobTrackError as exc:
            raise ValueError(exc.message) from exc


@mcp.tool()
def update_user_application_status(
    application_id: str,
    status: str,
    notes: str = "",
    bearer_token: str = "",
) -> dict:
    """Update the pipeline status and notes for an owned application."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    aid = _parse_uuid(application_id, "application_id")
    app_status = ApplicationStatus(status)
    with open_user_scoped_session() as db:
        try:
            return svc.update_application_status(
                db, aid, app_status, notes or None
            ).model_dump(mode="json")
        except JobTrackError as exc:
            raise ValueError(exc.message) from exc


# ------------------------------------------------------------------------------
# Authenticated User-Scoped Tools: Preferences
# ------------------------------------------------------------------------------
@mcp.tool()
def get_user_job_preferences(bearer_token: str = "") -> dict:
    """Read the authenticated user's configured job search preferences."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    with open_user_scoped_session() as db:
        return svc.get_preferences(db).model_dump(mode="json")


@mcp.tool()
def update_user_job_preferences(
    preferred_roles: list[str] | None = None,
    preferred_locations: list[str] | None = None,
    work_modes: list[str] | None = None,
    experience_levels: list[str] | None = None,
    employment_types: list[str] | None = None,
    skills: list[str] | None = None,
    preferred_industries: list[str] | None = None,
    salary_min: int | None = None,
    salary_max: int | None = None,
    salary_currency: str = "INR",
    bearer_token: str = "",
) -> dict:
    """Update the authenticated user's job search preferences."""
    svc = UserScopedMCPService.from_context_or_token(bearer_token or None)
    payload = UserPreferencesIn(
        preferred_roles=preferred_roles or [],
        preferred_locations=preferred_locations or [],
        work_modes=[WorkMode(m) for m in (work_modes or [])],
        experience_levels=[ExperienceLevel(e) for e in (experience_levels or [])],
        employment_types=[EmploymentType(t) for t in (employment_types or [])],
        skills=skills or [],
        preferred_industries=preferred_industries or [],
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=salary_currency,
    )
    with open_user_scoped_session() as db:
        return svc.update_preferences(db, payload).model_dump(mode="json")


def main() -> None:
    """Run the JobTrack MCP server over stdio or Streamable HTTP."""
    parser = argparse.ArgumentParser(description="JobTrack MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="MCP transport mode",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    if args.transport == "streamable-http":
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
