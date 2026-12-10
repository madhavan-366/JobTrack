"""Phase 3 tests: MCP auth & tools, cross-user isolation, ATS scheduler, digests, and Redis rate limiter."""

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import jwt
import pytest
import redis.asyncio as aioredis
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings, get_settings
from app.core.rate_limit import SlidingWindowRateLimitMiddleware
from app.core.security import AuthenticatedUser, get_current_user
from app.db.session import get_engine
from app.main import create_app
from app.mcp_server.server import (
    compute_user_job_matches,
    create_user_application,
    get_user_job_preferences,
    get_user_resume,
    list_user_applications,
    list_user_job_matches,
    list_user_resumes,
    list_user_saved_jobs,
    mcp,
    remove_user_saved_job,
    save_user_job,
    search_user_jobs,
    update_user_application_status,
    update_user_job_preferences,
)
from app.services import notification_service, scheduler_service
from app.services.notification_service import BaseEmailProvider, EmailDeliveryError

TEST_JWT_SECRET = "phase3-unit-test-secret-at-least-32-bytes"


def _make_hs256_token(user_id: str, email: str) -> str:
    return jwt.encode(
        {
            "sub": user_id,
            "email": email,
            "role": "authenticated",
            "aud": "authenticated",
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


# ------------------------------------------------------------------------------
# 1. MCP Tool Schemas & Auth Enforcement
# ------------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_mcp_server_registers_all_expected_tools() -> None:
    tools = await mcp.list_tools()
    tool_names = {tool.name for tool in tools}
    expected = {
        "list_supported_job_sources",
        "compute_dedup_fingerprint",
        "evaluate_skill_overlap",
        "list_user_resumes",
        "get_user_resume",
        "analyze_user_resume",
        "search_user_jobs",
        "compute_user_job_matches",
        "list_user_job_matches",
        "list_user_saved_jobs",
        "save_user_job",
        "remove_user_saved_job",
        "list_user_applications",
        "create_user_application",
        "update_user_application_status",
        "get_user_job_preferences",
        "update_user_job_preferences",
    }
    assert expected.issubset(tool_names)


def test_mcp_tools_reject_missing_and_invalid_tokens() -> None:
    with pytest.raises(ValueError, match="Authentication required"):
        list_user_resumes(bearer_token="")

    with pytest.raises(ValueError, match="Invalid or expired"):
        search_user_jobs(query="python", bearer_token="not-a-valid-jwt")


def test_mcp_streamable_http_endpoint_enforces_jwt_auth() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        unauth = client.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert unauth.status_code == 401

        bad = client.post(
            "/mcp/",
            headers={"Authorization": "Bearer invalid.jwt.token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert bad.status_code == 401

        token = _make_hs256_token(str(uuid4()), "mcp-http@example.com")
        with patch("app.mcp_server.http_transport.get_settings") as mock_get_settings:
            mock_get_settings.return_value = Settings(supabase_jwt_secret=TEST_JWT_SECRET, supabase_url="")
            ok = client.post(
                "/mcp/",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json, text/event-stream",
                },
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            )
        assert ok.status_code == 200
        body = ok.json()
        assert "result" in body
        assert any(t["name"] == "search_user_jobs" for t in body["result"]["tools"])


# ------------------------------------------------------------------------------
# 2. MCP Tools Live Persistence & Cross-User Isolation
# ------------------------------------------------------------------------------
def test_mcp_tools_end_to_end_and_cross_user_isolation() -> None:
    settings = get_settings()
    if not settings.is_database_configured:
        pytest.skip("DATABASE_URL not configured")

    engine = get_engine()
    assert engine is not None

    uid_a = uuid4()
    uid_b = uuid4()
    email_a = f"mcp-a-{uid_a.hex[:8]}@example.com"
    email_b = f"mcp-b-{uid_b.hex[:8]}@example.com"
    token_a = _make_hs256_token(str(uid_a), email_a)
    token_b = _make_hs256_token(str(uid_b), email_b)

    with engine.begin() as conn:
        for uid, email in ((uid_a, email_a), (uid_b, email_b)):
            conn.execute(
                text(
                    "INSERT INTO auth.users (id, email, aud, role) "
                    "VALUES (:id, :email, 'authenticated', 'authenticated')"
                ),
                {"id": uid, "email": email},
            )

    test_settings = Settings(
        database_url=settings.database_url,
        supabase_url="",
        supabase_jwt_secret=TEST_JWT_SECRET,
        gemini_api_key="",
    )

    test_app = create_app()
    user_a_ctx = AuthenticatedUser(user_id=uid_a, email=email_a)
    test_app.dependency_overrides[get_current_user] = lambda: user_a_ctx

    try:
        # Import a private manual job as User A via REST API
        with TestClient(test_app) as client:
            job_resp = client.post(
                "/api/v1/jobs/import",
                json={
                    "title": "MCP Python Engineer",
                    "company_name": "Espresso Labs",
                    "location": "Remote",
                    "work_mode": "remote",
                    "employment_type": "full_time",
                    "experience_level": "fresher",
                    "skills_required": ["Python", "FastAPI", "PostgreSQL"],
                    "description": "Python FastAPI MCP backend role.",
                },
            )
            assert job_resp.status_code == 201
            job_id = job_resp.json()["id"]

        with patch("app.services.mcp_context.get_settings", return_value=test_settings), patch(
            "app.mcp_server.server.get_settings", return_value=test_settings
        ):
            # Preferences via MCP
            updated_prefs = update_user_job_preferences(
                preferred_roles=["Backend Engineer"],
                preferred_locations=["Remote"],
                work_modes=["remote"],
                skills=["Python", "FastAPI"],
                bearer_token=token_a,
            )
            assert "Python" in updated_prefs["skills"]
            assert get_user_job_preferences(bearer_token=token_a)["preferred_roles"] == [
                "Backend Engineer"
            ]

            # Search & Matching via MCP
            found_jobs = search_user_jobs(query="MCP Python", bearer_token=token_a)
            assert any(j["id"] == job_id for j in found_jobs)

            matches = asyncio.run(
                compute_user_job_matches(use_gemini=False, max_jobs=5, bearer_token=token_a)
            )
            assert any(m["job_id"] == job_id for m in matches)
            listed_matches = list_user_job_matches(min_score=50.0, bearer_token=token_a)
            assert len(listed_matches) >= 1

            # Saved Jobs via MCP
            saved = save_user_job(job_id=job_id, notes="MCP saved", bearer_token=token_a)
            assert saved["job_id"] == job_id
            assert len(list_user_saved_jobs(bearer_token=token_a)) == 1

            # Application Tracker via MCP
            app_created = create_user_application(
                job_title="MCP Python Engineer",
                company_name="Espresso Labs",
                job_id=job_id,
                status="applied",
                bearer_token=token_a,
            )
            app_id = app_created["id"]
            app_updated = update_user_application_status(
                application_id=app_id, status="interview", notes="Round 1", bearer_token=token_a
            )
            assert app_updated["status"] == "interview"
            assert len(list_user_applications(status="interview", bearer_token=token_a)) == 1

            # Cross-User Isolation: User B cannot see or mutate ANY of User A's records
            assert search_user_jobs(query="MCP Python", bearer_token=token_b) == []
            assert list_user_resumes(bearer_token=token_b) == []
            assert list_user_saved_jobs(bearer_token=token_b) == []
            assert list_user_applications(bearer_token=token_b) == []
            assert list_user_job_matches(bearer_token=token_b) == []
            with pytest.raises(ValueError, match="not found"):
                get_user_resume(resume_id=str(uuid4()), bearer_token=token_b)
            with pytest.raises(ValueError, match="not found"):
                save_user_job(job_id=job_id, bearer_token=token_b)
            with pytest.raises(ValueError, match="not found"):
                update_user_application_status(
                    application_id=app_id, status="rejected", bearer_token=token_b
                )

            # Cleanup saved job via MCP
            removed = remove_user_saved_job(job_id=job_id, bearer_token=token_a)
            assert removed["removed"] is True
    finally:
        with engine.begin() as conn:
            conn.execute(
                text("DELETE FROM auth.users WHERE id IN (:ua, :ub)"),
                {"ua": uid_a, "ub": uid_b},
            )


# ------------------------------------------------------------------------------
# 3. Background ATS Scheduler & Retry Handling
# ------------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_scheduled_ats_sync_retries_transient_error() -> None:
    calls = {"count": 0}

    async def flaky_sync(_db, payload):
        calls["count"] += 1
        if calls["count"] == 1:
            raise httpx.HTTPError("temporary glitch")  # converted below if JobTrackError
        return SimpleNamespace(
            model_dump=lambda: {
                "provider": payload.provider,
                "board_token": payload.board_token,
                "fetched_count": 2,
                "inserted_count": 2,
                "updated_count": 0,
                "duplicates_linked": 0,
            }
        )

    from app.core.exceptions import JobTrackError

    async def flaky_jobtrack(_db, payload):
        calls["count"] += 1
        if calls["count"] == 1:
            raise JobTrackError("Upstream 502", code="ats_upstream_error", status_code=502)
        return SimpleNamespace(
            model_dump=lambda: {
                "provider": payload.provider,
                "board_token": payload.board_token,
                "fetched_count": 2,
                "inserted_count": 1,
                "updated_count": 1,
                "duplicates_linked": 1,
            }
        )

    _ = flaky_sync
    with patch("app.services.scheduler_service.sync_public_ats_board", side_effect=flaky_jobtrack):
        res = await scheduler_service.run_scheduled_ats_sync(
            MagicMock(),
            Settings(ats_sync_boards="greenhouse:stripe"),
        )
    assert calls["count"] == 2
    assert res["status"] == "completed"
    assert res["results"][0]["inserted_count"] == 1
    assert res["results"][0]["duplicates_linked"] == 1


def test_cron_endpoints_enforce_cron_secret() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        test_app.dependency_overrides[get_settings] = lambda: Settings(cron_secret="")
        resp_unconfigured = client.post("/api/v1/internal/cron/sync-ats")
        assert resp_unconfigured.status_code == 503

        test_app.dependency_overrides[get_settings] = lambda: Settings(
            cron_secret="top-secret-cron-token",
            ats_sync_boards="",
            email_verified=False,
        )
        resp_bad = client.post(
            "/api/v1/internal/cron/sync-ats",
            headers={"X-Cron-Secret": "wrong"},
        )
        assert resp_bad.status_code == 401

        resp_ok = client.post(
            "/api/v1/internal/cron/sync-ats",
            headers={"X-Cron-Secret": "top-secret-cron-token"},
        )
        assert resp_ok.status_code == 200
        assert resp_ok.json()["status"] == "no_boards_configured"


# ------------------------------------------------------------------------------
# 4. Notification Preferences, Digest Builder & Email Verification Safety
# ------------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_email_dispatch_never_sends_when_unverified() -> None:
    db = MagicMock()
    db.scalars.return_value.all.return_value = [SimpleNamespace(user_id=uuid4())]
    settings = Settings(email_provider="resend", email_verified=False, resend_api_key="re_test")

    result = await notification_service.dispatch_notification_digests(db, settings)
    assert result["status"] == "skipped_unverified_config"
    assert result["sent_count"] == 0


@pytest.mark.asyncio
async def test_email_dispatch_retries_and_respects_user_opt_out() -> None:
    class FlakyProvider(BaseEmailProvider):
        def __init__(self) -> None:
            self.attempts = 0
            self.sent_to: list[str] = []

        async def send_email(self, *, to_email: str, subject: str, text_body: str, html_body: str) -> str:
            _ = (subject, text_body, html_body)
            self.attempts += 1
            if self.attempts == 1:
                raise EmailDeliveryError("Temporary 503")
            self.sent_to.append(to_email)
            return "msg-123"

    uid = uuid4()
    provider = FlakyProvider()
    db = MagicMock()
    db.scalars.return_value.all.return_value = [SimpleNamespace(user_id=uid)]

    digest_stub = notification_service.DigestPayload(
        user_id=uid,
        recipient_email="candidate@example.com",
        recipient_name="Candidate",
        digest_frequency="daily",
        min_match_score=75,
        top_matches=[
            {
                "job_id": str(uuid4()),
                "title": "Backend Engineer",
                "company_name": "Acme",
                "location": "Remote",
                "source_name": "Greenhouse ATS",
                "overall_score": 88.0,
                "apply_url": "https://example.com/job",
            }
        ],
        upcoming_follow_ups=[],
        subject="JobTrack Daily Digest",
        text_body="Top matches",
        html_body="<p>Top matches</p>",
    )

    with patch("app.services.notification_service.build_user_digest", return_value=digest_stub):
        result = await notification_service.dispatch_notification_digests(
            db,
            Settings(email_verified=True, email_provider="resend", email_from_address="noreply@example.com"),
            provider_override=provider,
        )

    assert result["sent_count"] == 1
    assert provider.attempts == 2
    assert provider.sent_to == ["candidate@example.com"]


def test_build_user_digest_respects_disabled_preferences() -> None:
    uid = uuid4()
    db = MagicMock()
    db.get.return_value = SimpleNamespace(id=uid, email="u@example.com", full_name="User")
    db.scalar.return_value = SimpleNamespace(
        user_id=uid,
        email_digest_enabled=False,
        digest_frequency="daily",
        min_match_score_alert=75,
        follow_up_reminders_enabled=True,
    )
    assert notification_service.build_user_digest(db, user_id=uid) is None

    db.scalar.return_value.email_digest_enabled = True
    db.scalar.return_value.digest_frequency = "off"
    assert notification_service.build_user_digest(db, user_id=uid) is None


# ------------------------------------------------------------------------------
# 5. Redis Rate Limiter & Fallback Tests
# ------------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_redis_rate_limiter_enforces_limit_and_falls_back_on_error() -> None:
    dummy_app = AsyncMock()
    middleware = SlidingWindowRateLimitMiddleware(dummy_app, requests_per_minute=2, redis_url="")

    mock_pipe = MagicMock()
    mock_pipe.__aenter__ = AsyncMock(return_value=mock_pipe)
    mock_pipe.__aexit__ = AsyncMock(return_value=None)
    mock_pipe.execute = AsyncMock(side_effect=[[1, True], [2, True], [3, True]])

    mock_redis = MagicMock()
    mock_redis.pipeline.return_value = mock_pipe
    middleware._redis_client = mock_redis

    assert await middleware._check_redis_limit("1.2.3.4") == (True, 1)
    assert await middleware._check_redis_limit("1.2.3.4") == (True, 0)
    assert await middleware._check_redis_limit("1.2.3.4") == (False, 0)

    # Verify fallback to memory if Redis raises RedisError
    mock_pipe.execute = AsyncMock(side_effect=aioredis.RedisError("connection lost"))
    req = SimpleNamespace(
        url=SimpleNamespace(path="/api/v1/sources"),
        headers={},
        client=SimpleNamespace(host="9.8.7.6"),
    )
    resp = await middleware.dispatch(
        req,
        AsyncMock(return_value=SimpleNamespace(headers={}, status_code=200)),
    )
    assert resp.status_code == 200
    assert resp.headers["X-RateLimit-Remaining"] == "1"
    assert datetime.now(UTC) is not None
