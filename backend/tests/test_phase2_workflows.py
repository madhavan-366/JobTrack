"""Phase 2 tests: auth, multi-user isolation, upload validation, Gemini errors, and DB persistence."""

import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import httpx
import pytest
from docx import Document
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from sqlalchemy import delete, text

from app.adapters.greenhouse import GreenhouseAdapter
from app.adapters.lever import LeverAdapter
from app.core.config import Settings, get_settings
from app.core.exceptions import AIServiceExecutionError, AIServiceNotConfiguredError, JobTrackError
from app.core.security import AuthenticatedUser, get_current_user
from app.db.models import Profile
from app.db.session import get_engine
from app.main import app
from app.schemas.resume import ResumeAnalysisResult
from app.services.ai.gemini import GeminiAIService
from app.services.resume_parser import extract_resume_text, validate_resume_upload

client = TestClient(app)


# ------------------------------------------------------------------------------
# 1. Authentication & Authorization Guards
# ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/profile"),
        ("GET", "/api/v1/preferences"),
        ("GET", "/api/v1/notifications"),
        ("GET", "/api/v1/resumes"),
        ("GET", "/api/v1/jobs"),
        ("GET", "/api/v1/matches"),
        ("GET", "/api/v1/saved-jobs"),
        ("GET", "/api/v1/applications"),
    ],
)
def test_protected_endpoints_reject_missing_token(method: str, path: str) -> None:
    resp = client.request(method, path)
    assert resp.status_code == 401


def test_protected_endpoint_rejects_invalid_token() -> None:
    resp = client.get("/api/v1/profile", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert resp.status_code == 401


# ------------------------------------------------------------------------------
# 2. Resume Upload Validation & Extraction (PDF, DOCX, TXT)
# ------------------------------------------------------------------------------
def test_resume_upload_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(JobTrackError) as exc_ext:
        validate_resume_upload("malware.exe", "application/octet-stream", b"MZ")
    assert exc_ext.value.code == "unsupported_file_type"

    with pytest.raises(JobTrackError) as exc_empty:
        validate_resume_upload("empty.pdf", "application/pdf", b"")
    assert exc_empty.value.code == "empty_file"

    with pytest.raises(JobTrackError) as exc_big:
        validate_resume_upload("huge.pdf", "application/pdf", b"%PDF" + b"0" * (5 * 1024 * 1024 + 10))
    assert exc_big.value.status_code == 413

    with pytest.raises(JobTrackError) as exc_fake_pdf:
        validate_resume_upload("fake.pdf", "application/pdf", b"NOT_A_PDF")
    assert exc_fake_pdf.value.code == "invalid_pdf"


def test_docx_text_extraction_succeeds() -> None:
    buf = io.BytesIO()
    doc = Document()
    doc.add_paragraph("Aarav Mehta - Backend Engineer")
    doc.add_paragraph("Skills: Python, FastAPI, PostgreSQL, Docker")
    doc.save(buf)
    content = buf.getvalue()

    ext = validate_resume_upload(
        "resume.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        content,
    )
    assert ext == ".docx"
    extracted = extract_resume_text(content, ext)
    assert "Aarav Mehta" in extracted
    assert "FastAPI" in extracted


def test_txt_text_extraction_strips_null_bytes() -> None:
    content = b"Python\x00 Developer\nExperience: 2 years"
    ext = validate_resume_upload("resume.txt", "text/plain", content)
    assert extract_resume_text(content, ext) == "Python Developer\nExperience: 2 years"


# ------------------------------------------------------------------------------
# 3. Gemini AI Error Handling
# ------------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_gemini_raises_not_configured_when_key_missing() -> None:
    service = GeminiAIService(Settings(gemini_api_key=""))
    with pytest.raises(AIServiceNotConfiguredError):
        await service.analyze_resume("Python developer resume text")


@pytest.mark.asyncio
async def test_gemini_handles_empty_text_and_upstream_api_error() -> None:
    service = GeminiAIService(Settings(gemini_api_key="dummy-key-for-unit-test"))
    with pytest.raises(AIServiceExecutionError):
        await service.analyze_resume("   ")

    mock_client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(
                generate_content=AsyncMock(
                    side_effect=genai_errors.APIError(
                        429, {"error": {"message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}}
                    )
                )
            )
        )
    )
    service._client = mock_client
    with pytest.raises(AIServiceExecutionError):
        await service.analyze_resume("Experienced Python & React engineer")


# ------------------------------------------------------------------------------
# 4. Greenhouse & Lever ATS Adapter Normalization (Mocked Upstream HTTP)
# ------------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_greenhouse_and_lever_adapters_normalize_cleanly() -> None:
    gh_payload = {
        "jobs": [
            {
                "id": 12345,
                "title": "Junior Backend Engineer (Remote)",
                "location": {"name": "Remote - India"},
                "absolute_url": "https://boards.greenhouse.io/acme/jobs/12345",
                "content": "<p>Build APIs with Python, FastAPI, and PostgreSQL.</p>",
                "updated_at": "2026-12-01T10:00:00Z",
            }
        ]
    }
    lever_payload = [
        {
            "id": "lev-99",
            "text": "Software Engineering Intern",
            "hostedUrl": "https://jobs.lever.co/acme/lev-99",
            "workplaceType": "hybrid",
            "categories": {"location": "Bengaluru", "commitment": "Intern", "team": "Platform"},
            "descriptionPlain": "Work with React, TypeScript, and Docker.",
            "createdAt": 1733000000000,
        }
    ]

    with patch("app.adapters.greenhouse.httpx.AsyncClient") as mock_gh_client:
        mock_gh_client.return_value.__aenter__.return_value.get = AsyncMock(
            return_value=httpx.Response(200, json=gh_payload)
        )
        gh_jobs = await GreenhouseAdapter().fetch_board_jobs("acme", limit=5)

    assert len(gh_jobs) == 1
    assert gh_jobs[0].source_slug == "greenhouse"
    assert gh_jobs[0].work_mode.value == "remote"
    assert gh_jobs[0].experience_level.value == "fresher"
    assert "Python" in gh_jobs[0].skills_required

    with patch("app.adapters.lever.httpx.AsyncClient") as mock_lever_client:
        mock_lever_client.return_value.__aenter__.return_value.get = AsyncMock(
            return_value=httpx.Response(200, json=lever_payload)
        )
        lever_jobs = await LeverAdapter().fetch_board_jobs("acme", limit=5)

    assert len(lever_jobs) == 1
    assert lever_jobs[0].source_slug == "lever"
    assert lever_jobs[0].employment_type.value == "internship"
    assert lever_jobs[0].work_mode.value == "hybrid"
    assert "React" in lever_jobs[0].skills_required


# ------------------------------------------------------------------------------
# 5. Live PostgreSQL Persistence & Multi-User Isolation End-to-End Test
# ------------------------------------------------------------------------------
def test_multi_user_persistence_and_isolation_end_to_end() -> None:
    """Verify full Phase 2 workflows against Supabase PostgreSQL and clean up test users."""
    settings = get_settings()
    if not settings.is_database_configured:
        pytest.skip("DATABASE_URL not configured")

    engine = get_engine()
    assert engine is not None

    user_a = AuthenticatedUser(user_id=uuid4(), email=f"test-a-{uuid4().hex[:8]}@example.com")
    user_b = AuthenticatedUser(user_id=uuid4(), email=f"test-b-{uuid4().hex[:8]}@example.com")
    active_user = {"current": user_a}

    # Profiles FK references auth.users(id) in Supabase, so insert temporary auth.users rows
    # and clean them up in finally (CASCADE deletes all test user records cleanly).
    with engine.begin() as conn:
        for u in (user_a, user_b):
            conn.execute(
                text(
                    "INSERT INTO auth.users (id, email, aud, role) "
                    "VALUES (:id, :email, 'authenticated', 'authenticated')"
                ),
                {"id": u.user_id, "email": u.email},
            )

    app.dependency_overrides[get_current_user] = lambda: active_user["current"]
    try:
        # 1. Profile, Preferences, Notifications CRUD for User A
        prof_resp = client.put(
            "/api/v1/profile",
            json={"full_name": "User Alpha", "current_location": "Pune", "years_of_experience": 1},
        )
        assert prof_resp.status_code == 200
        assert prof_resp.json()["full_name"] == "User Alpha"

        pref_resp = client.put(
            "/api/v1/preferences",
            json={
                "preferred_roles": ["Backend Engineer"],
                "preferred_locations": ["Pune", "Remote"],
                "work_modes": ["remote", "hybrid"],
                "experience_levels": ["fresher"],
                "employment_types": ["full_time"],
                "skills": ["Python", "FastAPI", "PostgreSQL"],
                "preferred_industries": ["SaaS"],
                "salary_min": 800000,
                "salary_max": 1400000,
                "salary_currency": "INR",
            },
        )
        assert pref_resp.status_code == 200
        assert "Python" in pref_resp.json()["skills"]

        notif_resp = client.put(
            "/api/v1/notifications",
            json={
                "email_digest_enabled": True,
                "digest_frequency": "weekly",
                "min_match_score_alert": 80,
                "follow_up_reminders_enabled": True,
            },
        )
        assert notif_resp.status_code == 200
        assert notif_resp.json()["digest_frequency"] == "weekly"

        # 2. Resume Upload + Mocked Gemini Analysis + List + Delete Check
        mocked_analysis = ResumeAnalysisResult(
            summary="Backend developer skilled in Python and FastAPI.",
            detected_roles=["Backend Engineer"],
            skills=["Python", "FastAPI", "PostgreSQL"],
            experience_years=1.0,
            education=["B.Tech CS"],
            strengths=["REST API design"],
            improvement_suggestions=["Add Docker benchmarks"],
        )
        with patch(
            "app.services.resume_service.GeminiAIService.analyze_resume",
            new=AsyncMock(return_value=mocked_analysis),
        ):
            upload_resp = client.post(
                "/api/v1/resumes",
                files={"file": ("alpha_resume.txt", b"Python FastAPI PostgreSQL developer", "text/plain")},
                data={"title": "Alpha Backend Resume", "is_primary": "true", "analyze": "true"},
            )
        assert upload_resp.status_code == 201
        resume_id = upload_resp.json()["id"]
        assert upload_resp.json()["parse_status"] == "completed"
        assert "FastAPI" in upload_resp.json()["extracted_skills"]

        # 3. Manual Job Import + Duplicate Detection Check
        import_1 = client.post(
            "/api/v1/jobs/import",
            json={
                "title": "Backend Engineer",
                "company_name": "Acme SaaS",
                "location": "Pune",
                "work_mode": "hybrid",
                "employment_type": "full_time",
                "experience_level": "fresher",
                "skills_required": ["Python", "FastAPI", "Docker"],
                "description": "Build Python FastAPI microservices with Docker.",
                "source_slug": "manual_import",
            },
        )
        assert import_1.status_code == 201
        job_1_id = import_1.json()["id"]

        import_2 = client.post(
            "/api/v1/jobs/import",
            json={
                "title": "Backend Engineer",
                "company_name": "Acme SaaS",
                "location": "Pune, India",
                "work_mode": "hybrid",
                "employment_type": "full_time",
                "experience_level": "fresher",
                "skills_required": ["Python", "FastAPI", "Docker"],
                "description": "Duplicate cross-posted entry.",
                "source_slug": "linkedin",
            },
        )
        assert import_2.status_code == 201
        assert import_2.json()["canonical_job_id"] == job_1_id

        # 4. AI Job Matching (Deterministic fallback tested cleanly without external latency)
        match_resp = client.post(
            "/api/v1/matches/compute",
            json={"resume_id": resume_id, "job_ids": [job_1_id], "use_gemini": False},
        )
        assert match_resp.status_code == 200
        matches = match_resp.json()
        assert len(matches) == 1
        assert matches[0]["overall_score"] > 50
        assert "Python" in matches[0]["matched_skills"]
        assert "Docker" in matches[0]["missing_skills"]

        # 5. Saved Jobs & Application Tracker Lifecycle
        save_resp = client.post("/api/v1/saved-jobs", json={"job_id": job_1_id, "notes": "Top pick"})
        assert save_resp.status_code == 201

        app_resp = client.post(
            "/api/v1/applications",
            json={
                "job_id": job_1_id,
                "resume_id": resume_id,
                "job_title": "Backend Engineer",
                "company_name": "Acme SaaS",
                "source_name": "Manual Import",
                "status": "interested",
            },
        )
        assert app_resp.status_code == 201
        application_id = app_resp.json()["id"]

        for next_stage in ("applied", "assessment", "interview", "offer"):
            patch_resp = client.patch(
                f"/api/v1/applications/{application_id}",
                json={"status": next_stage},
            )
            assert patch_resp.status_code == 200
            assert patch_resp.json()["status"] == next_stage
        assert len(patch_resp.json()["status_history"]) == 5

        # 6. Multi-User Isolation: Switch to User B and verify ZERO access to User A's records
        active_user["current"] = user_b
        assert client.get("/api/v1/resumes").json() == []
        assert client.get(f"/api/v1/resumes/{resume_id}").status_code == 404
        assert client.delete(f"/api/v1/resumes/{resume_id}").status_code == 404
        assert client.get(f"/api/v1/jobs/{job_1_id}").status_code == 404
        assert client.get("/api/v1/saved-jobs").json() == []
        assert client.get("/api/v1/applications").json() == []
        assert client.patch(
            f"/api/v1/applications/{application_id}",
            json={"status": "rejected"},
        ).status_code == 404
        assert client.get("/api/v1/matches").json() == []

        # Switch back to User A and delete resume (verifies Supabase Storage + DB cleanup)
        active_user["current"] = user_a
        assert client.delete(f"/api/v1/resumes/{resume_id}").status_code == 204
    finally:
        app.dependency_overrides.clear()
        with engine.begin() as conn:
            conn.execute(
                text("DELETE FROM auth.users WHERE id IN (:ua, :ub)"),
                {"ua": user_a.user_id, "ub": user_b.user_id},
            )
            conn.execute(delete(Profile).where(Profile.id.in_([UUID(str(user_a.user_id)), UUID(str(user_b.user_id))])))
