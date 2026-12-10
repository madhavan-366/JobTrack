"""Domain exceptions and FastAPI error handlers."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class JobTrackError(Exception):
    """Base domain exception for JobTrack."""

    def __init__(
        self,
        message: str,
        code: str = "jobtrack_error",
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class NotFoundError(JobTrackError):
    """Raised when a user-owned or public resource cannot be found."""

    def __init__(self, resource: str) -> None:
        super().__init__(
            message=f"{resource} not found.",
            code="not_found",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class AdapterNotConfiguredError(JobTrackError):
    """Raised when a job source adapter lacks credentials or partner provisioning."""

    def __init__(self, source_slug: str, reason: str) -> None:
        super().__init__(
            message=f"Job source '{source_slug}' is not active: {reason}",
            code="adapter_not_configured",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.source_slug = source_slug


class PartnerAccessRequiredError(JobTrackError):
    """Raised when a platform has no public API and requires official partner access."""

    def __init__(self, source_slug: str, details: str) -> None:
        super().__init__(
            message=f"Job source '{source_slug}' requires official partner integration: {details}",
            code="partner_access_required",
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
        )
        self.source_slug = source_slug


class AIServiceNotConfiguredError(JobTrackError):
    """Raised when Gemini API credentials are missing."""

    def __init__(self) -> None:
        super().__init__(
            message="Gemini AI service is not configured. Set GEMINI_API_KEY in backend/.env.",
            code="ai_not_configured",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class AIServiceExecutionError(JobTrackError):
    """Raised when Gemini API returns an error or invalid response."""

    def __init__(self, detail: str = "Gemini AI request failed.") -> None:
        super().__init__(
            message=detail,
            code="ai_execution_error",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach structured JSON exception handlers to the FastAPI application."""

    @app.exception_handler(JobTrackError)
    async def handle_jobtrack_error(_: Request, exc: JobTrackError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                }
            },
        )
