"""Scheduled background ATS board synchronization with retries and deduplication."""

import asyncio
import contextlib
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import JobTrackError
from app.db.session import get_engine
from app.schemas.job import ATSSyncIn
from app.services.job_service import sync_public_ats_board

logger = logging.getLogger(__name__)


async def sync_ats_board_with_retry(
    db: Session,
    *,
    provider: str,
    board_token: str,
    limit: int = 25,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """Sync one Greenhouse or Lever board with bounded exponential retry."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = await sync_public_ats_board(
                db, ATSSyncIn(provider=provider, board_token=board_token, limit=limit)
            )
            return res.model_dump()
        except JobTrackError as exc:
            last_exc = exc
            # Do not retry permanent 404 board-not-found errors
            if exc.status_code == 404:
                break
            logger.warning(
                "ATS sync %s:%s attempt %d/%d failed: %s",
                provider,
                board_token,
                attempt,
                max_attempts,
                exc.message,
            )
            if attempt < max_attempts:
                await asyncio.sleep(0.25 * (2 ** (attempt - 1)))

    return {
        "provider": provider,
        "board_token": board_token,
        "error": last_exc.message if isinstance(last_exc, JobTrackError) else "sync_failed",
    }


async def run_scheduled_ats_sync(
    db: Session,
    settings: Settings,
    *,
    boards_override: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Run deduplicated ingestion across all configured Greenhouse and Lever boards."""
    boards = boards_override if boards_override is not None else settings.parsed_ats_sync_boards
    if not boards:
        return {"status": "no_boards_configured", "results": []}

    results: list[dict[str, Any]] = []
    for provider, token in boards:
        result = await sync_ats_board_with_retry(db, provider=provider, board_token=token)
        results.append(result)
        logger.info("Scheduled ATS sync result for %s:%s -> %s", provider, token, result)

    return {"status": "completed", "boards_processed": len(results), "results": results}


class BackgroundSchedulerRunner:
    """Lightweight asyncio periodic runner started in FastAPI lifespan when enabled."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._task: asyncio.Task | None = None

    async def _loop(self) -> None:
        interval_seconds = max(60, self._settings.ats_sync_interval_minutes * 60)
        while True:
            await asyncio.sleep(interval_seconds)
            engine = get_engine()
            if engine is None:
                continue
            try:
                with Session(bind=engine, autocommit=False, autoflush=False) as db:
                    await run_scheduled_ats_sync(db, self._settings)
            except Exception:
                logger.exception("Background ATS sync iteration failed")

    def start(self) -> None:
        if self._settings.enable_background_scheduler and self._task is None:
            self._task = asyncio.create_task(self._loop(), name="jobtrack-ats-scheduler")
            logger.info(
                "Background ATS scheduler started (interval=%d min).",
                self._settings.ats_sync_interval_minutes,
            )

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
