"""Top-level API v1 router."""

from fastapi import APIRouter

from app.api.v1 import auth, health, internal, jobs, matches, resumes, sources, tracker, users

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(resumes.router)
api_v1_router.include_router(jobs.router)
api_v1_router.include_router(matches.router)
api_v1_router.include_router(tracker.router)
api_v1_router.include_router(internal.router)
api_v1_router.include_router(sources.router)
