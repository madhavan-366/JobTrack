"""Phase 1 & integration smoke tests for health, sources, config, JWT, and MCP tools."""

from uuid import uuid4

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import verify_supabase_token
from app.main import app
from app.mcp_server.server import (
    compute_dedup_fingerprint,
    evaluate_skill_overlap,
    list_supported_job_sources,
)
from app.services.normalization.deduplicator import compute_job_fingerprint
from app.services.storage.supabase_storage import SupabaseResumeStorage

client = TestClient(app)


def test_root_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "JobTrack API"
    assert set(payload["dependencies"].keys()) == {
        "database",
        "supabase_auth",
        "supabase_storage",
        "gemini_ai",
        "redis",
        "email",
    }
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("x-request-id")


def test_v1_health_returns_ok() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_auth_me_requires_bearer_token() -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_hs256_jwt_verification_succeeds_for_authenticated_audience() -> None:
    secret = "test-unit-secret-at-least-32-bytes-long"
    user_id = str(uuid4())
    token = jwt.encode(
        {"sub": user_id, "email": "user@example.com", "role": "authenticated", "aud": "authenticated"},
        secret,
        algorithm="HS256",
    )
    settings = Settings(supabase_jwt_secret=secret, supabase_url="")
    decoded = verify_supabase_token(token, settings)
    assert decoded["sub"] == user_id
    assert decoded["email"] == "user@example.com"


def test_database_url_normalizes_to_psycopg_driver() -> None:
    settings = Settings(database_url="postgresql://postgres:pass@localhost:5432/postgres")
    assert settings.normalized_database_url.startswith("postgresql+psycopg://")


def test_resume_storage_path_sanitizes_directory_traversal() -> None:
    uid = uuid4()
    rid = uuid4()
    path = SupabaseResumeStorage.build_object_path(uid, rid, "../../my_resume.pdf")
    assert path == f"{uid}/{rid}/my_resume.pdf"


def test_sources_registry_lists_all_platforms_honestly() -> None:
    response = client.get("/api/v1/sources")
    assert response.status_code == 200
    sources = {item["slug"]: item for item in response.json()}
    partner_gated = {
        "naukri",
        "linkedin",
        "foundit",
        "indeed_india",
        "apna",
        "wellfound",
        "jobright",
    }
    assert partner_gated.issubset(sources.keys())
    for slug in partner_gated:
        assert sources[slug]["is_enabled"] is False
        assert sources[slug]["has_public_api"] is False
        assert sources[slug]["requires_partner_approval"] is True

    assert sources["greenhouse"]["is_enabled"] is True
    assert sources["greenhouse"]["has_public_api"] is True
    assert sources["lever"]["is_enabled"] is True
    assert sources["lever"]["has_public_api"] is True


def test_dedup_fingerprint_is_deterministic_across_formatting() -> None:
    fp1 = compute_job_fingerprint("Software Engineer (Backend)", "Acme Labs Pvt. Ltd.", "Bengaluru")
    fp2 = compute_job_fingerprint("  software engineer backend ", "acme labs pvt ltd", "Bengaluru, KA")
    assert fp1 == fp2


def test_mcp_tools_execute_cleanly() -> None:
    sources = list_supported_job_sources()
    assert len(sources) >= 9
    fp = compute_dedup_fingerprint("Python Developer", "JobTrack", "Remote")
    assert len(fp) == 64
    overlap = evaluate_skill_overlap(
        candidate_skills=["Python", "FastAPI", "PostgreSQL"],
        job_title="Backend Engineer",
        company_name="Example Corp",
        required_skills=["Python", "FastAPI", "Docker"],
    )
    assert overlap["matched_skills"] == ["FastAPI", "Python"]
    assert overlap["missing_skills"] == ["Docker"]
    assert overlap["skill_match_score"] == 66.67
