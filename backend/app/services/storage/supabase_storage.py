"""Supabase client and private per-user resume storage service."""

from uuid import UUID

import httpx
from storage3.exceptions import StorageException
from supabase import Client, create_client

from app.core.config import Settings, get_settings


def get_supabase_admin_client(settings: Settings | None = None) -> Client | None:
    """Initialize server-side Supabase client using the service-role/secret key."""
    cfg = settings or get_settings()
    if not cfg.is_supabase_admin_configured:
        return None
    return create_client(cfg.supabase_url, cfg.supabase_service_role_key)


def get_supabase_public_client(settings: Settings | None = None) -> Client | None:
    """Initialize Supabase client using the publishable/anon key."""
    cfg = settings or get_settings()
    if not cfg.is_supabase_configured:
        return None
    return create_client(cfg.supabase_url, cfg.supabase_anon_key)


class SupabaseResumeStorage:
    """Manages private resume storage under `{user_id}/{resume_id}/{filename}`."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client: Client | None = None

    @property
    def bucket_name(self) -> str:
        return self._settings.supabase_resume_bucket

    def _get_admin_client(self) -> Client:
        if self._client is None:
            client = get_supabase_admin_client(self._settings)
            if client is None:
                raise RuntimeError(
                    "Supabase admin storage client is not configured "
                    "(requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY)."
                )
            self._client = client
        return self._client

    @staticmethod
    def build_object_path(user_id: UUID, resume_id: UUID, filename: str) -> str:
        """Build a user-prefixed storage path compatible with Supabase Storage RLS policies."""
        safe_name = filename.replace("\\", "/").split("/")[-1].strip()
        if not safe_name or safe_name in {".", ".."}:
            raise ValueError("Invalid resume filename.")
        return f"{user_id}/{resume_id}/{safe_name}"

    def check_bucket_status(self) -> tuple[bool, str]:
        """Check whether the private resume bucket exists and is reachable."""
        if not self._settings.is_supabase_admin_configured:
            return False, "not_configured"
        try:
            buckets = self._get_admin_client().storage.list_buckets()
            matching = [b for b in buckets if b.name == self.bucket_name]
            if not matching:
                return False, "bucket_missing"
            if matching[0].public:
                return True, "warning_public_bucket"
            return True, "private_bucket_ready"
        except (StorageException, httpx.HTTPError, OSError) as exc:  # pragma: no cover - runtime network guard
            return False, f"error: {type(exc).__name__}"

    def ensure_private_bucket(self) -> None:
        """Create the private resume bucket if it does not yet exist."""
        client = self._get_admin_client()
        buckets = client.storage.list_buckets()
        if not any(b.name == self.bucket_name for b in buckets):
            client.storage.create_bucket(
                self.bucket_name,
                options={"public": False, "file_size_limit": 5 * 1024 * 1024},
            )

    def upload_resume(
        self,
        *,
        user_id: UUID,
        resume_id: UUID,
        filename: str,
        content: bytes,
        mime_type: str,
    ) -> str:
        """Upload a resume file privately under the user's scoped path."""
        path = self.build_object_path(user_id, resume_id, filename)
        self._get_admin_client().storage.from_(self.bucket_name).upload(
            path=path,
            file=content,
            file_options={"content-type": mime_type, "upsert": "true"},
        )
        return path

    def create_signed_download_url(self, storage_path: str, expires_in_seconds: int = 300) -> str:
        """Generate a short-lived signed URL for a private resume object."""
        res = self._get_admin_client().storage.from_(self.bucket_name).create_signed_url(
            storage_path, expires_in_seconds
        )
        return res.get("signedURL") or res.get("signedUrl") or ""

    def delete_resume(self, storage_path: str) -> None:
        """Delete a resume object from private storage."""
        self._get_admin_client().storage.from_(self.bucket_name).remove([storage_path])
