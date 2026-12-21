"""Application-level exceptions and their HTTP mapping."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base class for expected, client-facing errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    default_detail: str = "Request could not be processed"

    def __init__(self, detail: str | None = None, headers: dict[str, str] | None = None) -> None:
        self.detail = detail or self.default_detail
        self.headers = headers
        super().__init__(self.detail)


class UnsupportedFileTypeError(AppError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    default_detail = "Unsupported file type"


class FileTooLargeError(AppError):
    status_code = status.HTTP_413_CONTENT_TOO_LARGE
    default_detail = "File exceeds the maximum allowed size"


class InvalidFileError(AppError):
    """The file's content does not match its declared type, or is unreadable."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "The file is invalid or corrupted"


class ExtractionError(AppError):
    """Text could not be extracted from an otherwise valid document."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "Text could not be extracted from the document"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state"


class InvalidAssigneeError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "Conversations can only be assigned to the owner or an active team member"


class InvalidRangeError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "Invalid date range"


class InvalidInviteError(AppError):
    """Unknown, expired or already used invite (deliberately not distinguished)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This invitation is invalid or has expired"


class RateLimitedError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "Too many requests. Please slow down and try again shortly"


class ConversationLimitError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "This conversation has reached its message limit"


class ProviderNotConfiguredError(AppError):
    """An external AI service has no credentials / endpoint configured."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The AI service is not configured"


class ProviderError(AppError):
    """An external AI service failed or returned an unusable response."""

    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "The AI service request failed"


class VectorStoreError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "The vector store is unavailable"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=exc.headers,
        )
