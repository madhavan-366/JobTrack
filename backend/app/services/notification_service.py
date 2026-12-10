"""Notification digest builder and retry-safe email delivery providers."""

import asyncio
import logging
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import Application, Job, JobMatch, JobSource, NotificationPreference, Profile

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DigestPayload:
    user_id: UUID
    recipient_email: str
    recipient_name: str
    digest_frequency: str
    min_match_score: int
    top_matches: list[dict[str, Any]]
    upcoming_follow_ups: list[dict[str, Any]]
    subject: str
    text_body: str
    html_body: str


class EmailDeliveryError(Exception):
    """Raised when an upstream email provider fails after retries."""


class BaseEmailProvider(ABC):
    """Abstract interface for email transport providers."""

    @abstractmethod
    async def send_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> str:
        """Send an email and return provider message identifier."""


class ResendEmailProvider(BaseEmailProvider):
    """Resend HTTP API provider (`https://api.resend.com/emails`)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def send_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> str:
        headers = {
            "Authorization": f"Bearer {self._settings.resend_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "from": self._settings.email_from_address,
            "to": [to_email],
            "subject": subject,
            "text": text_body,
            "html": html_body,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post("https://api.resend.com/emails", headers=headers, json=payload)
        if resp.status_code >= 500:
            raise EmailDeliveryError(f"Resend temporary error ({resp.status_code})")
        if resp.status_code >= 400:
            raise EmailDeliveryError(f"Resend rejected email ({resp.status_code})")
        return str(resp.json().get("id", "resend_sent"))


class SMTPEmailProvider(BaseEmailProvider):
    """Standard TLS SMTP provider (e.g., Mailgun/Postmark/Gmail App SMTP)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _send_sync(self, msg: EmailMessage) -> None:
        with smtplib.SMTP(self._settings.smtp_host, self._settings.smtp_port, timeout=10) as smtp:
            if self._settings.smtp_use_tls:
                smtp.starttls()
            if self._settings.smtp_username:
                smtp.login(self._settings.smtp_username, self._settings.smtp_password)
            smtp.send_message(msg)

    async def send_email(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> str:
        msg = EmailMessage()
        msg["From"] = self._settings.email_from_address
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")
        try:
            await asyncio.to_thread(self._send_sync, msg)
            return "smtp_sent"
        except (smtplib.SMTPException, OSError) as exc:
            raise EmailDeliveryError(f"SMTP error: {type(exc).__name__}") from exc


def build_email_provider(settings: Settings) -> BaseEmailProvider | None:
    """Return a configured provider ONLY if email delivery is explicitly verified."""
    if not settings.is_email_ready:
        return None
    if settings.email_provider == "resend":
        return ResendEmailProvider(settings)
    if settings.email_provider == "smtp":
        return SMTPEmailProvider(settings)
    return None


def build_user_digest(db: Session, *, user_id: UUID) -> DigestPayload | None:
    """Build a personalized job & follow-up digest strictly respecting user preferences."""
    profile = db.get(Profile, user_id)
    notif = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user_id)
    )
    if profile is None or notif is None:
        return None

    if not notif.email_digest_enabled or notif.digest_frequency == "off":
        return None

    match_rows = db.execute(
        select(JobMatch, Job, JobSource)
        .join(Job, JobMatch.job_id == Job.id)
        .join(JobSource, Job.source_id == JobSource.id)
        .where(
            JobMatch.user_id == user_id,
            JobMatch.overall_score >= notif.min_match_score_alert,
            Job.is_active.is_(True),
        )
        .order_by(JobMatch.overall_score.desc())
        .limit(10)
    ).all()

    top_matches = [
        {
            "job_id": str(job.id),
            "title": job.title,
            "company_name": job.company_name,
            "location": job.location or "Flexible",
            "source_name": source.name,
            "overall_score": float(match.overall_score),
            "apply_url": job.apply_url,
        }
        for match, job, source in match_rows
    ]

    upcoming_follow_ups: list[dict[str, Any]] = []
    if notif.follow_up_reminders_enabled:
        horizon = datetime.now(UTC) + timedelta(days=3)
        app_rows = db.scalars(
            select(Application)
            .where(
                Application.user_id == user_id,
                Application.next_follow_up_at.is_not(None),
                Application.next_follow_up_at <= horizon,
            )
            .order_by(Application.next_follow_up_at.asc())
            .limit(5)
        ).all()
        upcoming_follow_ups = [
            {
                "application_id": str(app.id),
                "job_title": app.job_title,
                "company_name": app.company_name,
                "status": app.status,
                "next_follow_up_at": app.next_follow_up_at.isoformat()
                if app.next_follow_up_at
                else None,
            }
            for app in app_rows
        ]

    name = profile.full_name or "there"
    subject = f"JobTrack {notif.digest_frequency.title()} Digest: {len(top_matches)} matching roles"

    lines = [f"Hi {name},", ""]
    if top_matches:
        lines.append(
            f"Here are your top job matches scoring {notif.min_match_score_alert}% or higher:"
        )
        for item in top_matches:
            lines.append(
                f"- {item['title']} at {item['company_name']} ({item['overall_score']:.0f}% match, {item['source_name']})"
            )
    else:
        lines.append(
            f"No new jobs currently exceed your {notif.min_match_score_alert}% match threshold."
        )

    if upcoming_follow_ups:
        lines.extend(["", "Upcoming application follow-ups:"])
        for item in upcoming_follow_ups:
            lines.append(
                f"- {item['job_title']} at {item['company_name']} ({item['status']})"
            )

    text_body = "\n".join(lines)
    html_items = "".join(
        f"<li><strong>{m['title']}</strong> at {m['company_name']} — {m['overall_score']:.0f}% ({m['source_name']})</li>"
        for m in top_matches
    )
    html_body = (
        f"<p>Hi {name},</p>"
        f"<p>Top matches (&ge;{notif.min_match_score_alert}%):</p>"
        f"<ul>{html_items or '<li>No new matches above threshold.</li>'}</ul>"
    )

    return DigestPayload(
        user_id=user_id,
        recipient_email=profile.email,
        recipient_name=name,
        digest_frequency=notif.digest_frequency,
        min_match_score=notif.min_match_score_alert,
        top_matches=top_matches,
        upcoming_follow_ups=upcoming_follow_ups,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )


async def send_email_with_retry(
    provider: BaseEmailProvider,
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    max_attempts: int = 3,
) -> str:
    """Attempt email delivery with exponential backoff on transient errors."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await provider.send_email(
                to_email=to_email,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
            )
        except EmailDeliveryError as exc:
            last_exc = exc
            logger.warning(
                "Email delivery attempt %d/%d failed: %s", attempt, max_attempts, exc
            )
            if attempt < max_attempts:
                await asyncio.sleep(0.25 * (2 ** (attempt - 1)))
    assert last_exc is not None
    raise last_exc


async def dispatch_notification_digests(
    db: Session,
    settings: Settings,
    *,
    frequency_filter: str | None = None,
    provider_override: BaseEmailProvider | None = None,
) -> dict[str, Any]:
    """Generate and deliver digests only to opted-in users when email is verified."""
    provider = provider_override or build_email_provider(settings)
    stmt = select(NotificationPreference).where(
        NotificationPreference.email_digest_enabled.is_(True),
        NotificationPreference.digest_frequency != "off",
    )
    if frequency_filter:
        stmt = stmt.where(NotificationPreference.digest_frequency == frequency_filter)

    prefs = db.scalars(stmt).all()
    if provider is None:
        logger.info(
            "Email provider not verified/configured; skipping real transmission for %d eligible users.",
            len(prefs),
        )
        return {
            "status": "skipped_unverified_config",
            "eligible_users": len(prefs),
            "sent_count": 0,
            "failed_count": 0,
        }

    sent = 0
    failed = 0
    skipped_empty = 0

    for pref in prefs:
        digest = build_user_digest(db, user_id=pref.user_id)
        if digest is None or (not digest.top_matches and not digest.upcoming_follow_ups):
            skipped_empty += 1
            continue
        if "@" not in digest.recipient_email or digest.recipient_email.endswith(".local"):
            skipped_empty += 1
            continue
        try:
            await send_email_with_retry(
                provider,
                to_email=digest.recipient_email,
                subject=digest.subject,
                text_body=digest.text_body,
                html_body=digest.html_body,
            )
            sent += 1
        except EmailDeliveryError:
            failed += 1

    return {
        "status": "completed",
        "eligible_users": len(prefs),
        "sent_count": sent,
        "skipped_empty_count": skipped_empty,
        "failed_count": failed,
    }
