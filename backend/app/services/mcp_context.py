"""User-scoped service facade for authenticated MCP tool invocations.

Every operation verifies the caller's Supabase JWT via `verify_supabase_token`
and scopes all database reads/writes strictly to `AuthenticatedUser.user_id`.
No service-role credentials or unrestricted table scans are exposed.
"""

import os
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

import jwt
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, verify_supabase_token
from app.db.session import get_engine
from app.schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationStatus,
    ApplicationUpdate,
    SavedJobCreate,
    SavedJobOut,
)
from app.schemas.job import JobMatchDetailOut, JobOut, JobSearchQuery, MatchComputeIn
from app.schemas.resume import ResumeOut
from app.schemas.user import UserPreferencesIn, UserPreferencesOut
from app.services import job_service, resume_service, tracker_service, user_service
from app.services.matching import service as matching_service

# Set by Streamable HTTP ASGI auth middleware when Authorization: Bearer <jwt> is verified
mcp_authenticated_user: ContextVar[AuthenticatedUser | None] = ContextVar(
    "mcp_authenticated_user", default=None
)


def parse_user_from_token(bearer_token: str, settings: Settings | None = None) -> AuthenticatedUser:
    """Validate a Supabase user JWT and return AuthenticatedUser."""
    cfg = settings or get_settings()
    token = bearer_token.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token:
        raise ValueError("Missing authentication bearer token.")

    try:
        payload = verify_supabase_token(token, cfg)
    except jwt.PyJWTError as exc:
        raise ValueError("Invalid or expired authentication token.") from exc

    subject = payload.get("sub")
    if not subject:
        raise ValueError("Token missing user subject claim.")

    return AuthenticatedUser(
        user_id=UUID(subject),
        email=payload.get("email"),
        role=payload.get("role", "authenticated"),
    )


@dataclass(frozen=True)
class UserScopedMCPService:
    """Executes JobTrack operations scoped strictly to a single verified user identity."""

    user: AuthenticatedUser

    @classmethod
    def from_context_or_token(
        cls,
        bearer_token: str | None = None,
        settings: Settings | None = None,
    ) -> "UserScopedMCPService":
        """Resolve user identity from explicit bearer_token, HTTP auth context, or user token env."""
        if bearer_token and bearer_token.strip():
            return cls(user=parse_user_from_token(bearer_token, settings))

        ctx_user = mcp_authenticated_user.get()
        if ctx_user is not None:
            return cls(user=ctx_user)

        env_token = os.getenv("JOBTRACK_MCP_TOKEN", "").strip()
        if env_token:
            return cls(user=parse_user_from_token(env_token, settings))

        raise ValueError(
            "Authentication required. Provide a valid user Supabase JWT via "
            "Authorization header (HTTP) or bearer_token (stdio)."
        )

    @classmethod
    def from_bearer_token(
        cls, bearer_token: str, settings: Settings | None = None
    ) -> "UserScopedMCPService":
        return cls(user=parse_user_from_token(bearer_token, settings))

    # --- Resumes & Gemini Analysis ---
    def list_resumes(self, db: Session, settings: Settings) -> list[ResumeOut]:
        return resume_service.list_user_resumes(
            db, user_id=self.user.user_id, settings=settings
        )

    def get_resume(self, db: Session, resume_id: UUID, settings: Settings) -> ResumeOut:
        return resume_service.get_user_resume(
            db, user_id=self.user.user_id, resume_id=resume_id, settings=settings
        )

    async def analyze_resume(
        self, db: Session, resume_id: UUID, settings: Settings
    ) -> ResumeOut:
        return await resume_service.reanalyze_user_resume(
            db, user_id=self.user.user_id, resume_id=resume_id, settings=settings
        )

    # --- Resume-Aware Job Search & Matching ---
    def search_jobs(self, db: Session, filters: JobSearchQuery) -> list[JobOut]:
        page = job_service.search_jobs_for_user(db, user_id=self.user.user_id, filters=filters)
        return page.items

    async def compute_matches(
        self,
        db: Session,
        settings: Settings,
        *,
        resume_id: UUID | None = None,
        use_gemini: bool = True,
        max_jobs: int = 20,
    ) -> list[JobMatchDetailOut]:
        return await matching_service.compute_matches_for_user(
            db,
            user=self.user,
            settings=settings,
            payload=MatchComputeIn(
                resume_id=resume_id,
                use_gemini=use_gemini,
                max_jobs=max_jobs,
            ),
        )

    def list_matches(self, db: Session, min_score: float | None = None) -> list[JobMatchDetailOut]:
        return matching_service.list_matches_for_user(
            db, user_id=self.user.user_id, min_score=min_score
        )

    # --- Saved Jobs ---
    def list_saved_jobs(self, db: Session) -> list[SavedJobOut]:
        return tracker_service.list_saved_jobs(db, user_id=self.user.user_id)

    def save_job(self, db: Session, job_id: UUID, notes: str | None = None) -> SavedJobOut:
        return tracker_service.save_job_for_user(
            db, user=self.user, payload=SavedJobCreate(job_id=job_id, notes=notes)
        )

    def remove_saved_job(self, db: Session, job_id: UUID) -> None:
        tracker_service.remove_saved_job(db, user_id=self.user.user_id, job_id=job_id)

    # --- Application Tracker ---
    def list_applications(
        self, db: Session, status_filter: str | None = None
    ) -> list[ApplicationOut]:
        return tracker_service.list_applications(
            db, user_id=self.user.user_id, status_filter=status_filter
        )

    def create_application(self, db: Session, payload: ApplicationCreate) -> ApplicationOut:
        return tracker_service.create_application(db, user=self.user, payload=payload)

    def update_application_status(
        self,
        db: Session,
        application_id: UUID,
        status: ApplicationStatus,
        notes: str | None = None,
    ) -> ApplicationOut:
        return tracker_service.update_application(
            db,
            user_id=self.user.user_id,
            application_id=application_id,
            payload=ApplicationUpdate(status=status, notes=notes),
        )

    # --- User Job Preferences ---
    def get_preferences(self, db: Session) -> UserPreferencesOut:
        prefs = user_service.get_user_preferences(db, self.user)
        return UserPreferencesOut.model_validate(prefs)

    def update_preferences(self, db: Session, payload: UserPreferencesIn) -> UserPreferencesOut:
        prefs = user_service.update_user_preferences(db, self.user, payload)
        return UserPreferencesOut.model_validate(prefs)


def open_user_scoped_session() -> Session:
    """Open a scoped SQLAlchemy session for MCP tool execution."""
    engine = get_engine()
    if engine is None:
        raise RuntimeError("Database is not configured.")
    return Session(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
