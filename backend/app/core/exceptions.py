"""Centralized exception definitions for the QC Agent backend."""

from fastapi import HTTPException, status


class QCAgentError(Exception):
    """Base exception for all QC Agent errors."""
    def __init__(self, message: str, detail: str | None = None):
        self.message = message
        self.detail = detail
        super().__init__(message)


class FileValidationError(QCAgentError):
    """Raised when an uploaded file fails validation."""


class ParseError(QCAgentError):
    """Raised when a listing or spec sheet cannot be parsed."""


class SpecSheetError(QCAgentError):
    """Raised when the spec sheet is missing required fields."""


class RetrievalError(QCAgentError):
    """Raised when a retrieval operation fails."""


class GroqClientError(QCAgentError):
    """Raised when the Groq API call fails."""


class VerificationError(QCAgentError):
    """Raised when evidence verification encounters an unexpected error."""


class RoutingError(QCAgentError):
    """Raised when listing status routing fails."""


class NotFoundError(QCAgentError):
    """Raised when a requested resource is not found."""


class BatchError(QCAgentError):
    """Raised when batch processing encounters an error."""


class DatabaseError(QCAgentError):
    """Raised when a database operation fails."""


# ---------------------------------------------------------------------------
# HTTP exception factories
# ---------------------------------------------------------------------------

def not_found(resource: str, resource_id: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{resource} '{resource_id}' not found.",
    )


def bad_request(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=detail,
    )


def internal_error(detail: str = "An internal error occurred.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=detail,
    )
