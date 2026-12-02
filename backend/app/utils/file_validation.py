"""File validation helpers for uploaded listing and spec-sheet files."""

from app.core.config import settings
from app.core.exceptions import FileValidationError


ALLOWED_LISTING_EXTENSIONS = {".md", ".markdown"}
ALLOWED_SPEC_EXTENSIONS = {".json"}


def validate_listing_file(filename: str, content: bytes) -> None:
    """Raise FileValidationError if the listing file is invalid."""
    ext = _get_extension(filename)
    if ext not in ALLOWED_LISTING_EXTENSIONS:
        raise FileValidationError(
            f"Invalid listing file extension '{ext}'. Allowed: {ALLOWED_LISTING_EXTENSIONS}"
        )
    if len(content) > settings.MAX_LISTING_SIZE_BYTES:
        raise FileValidationError(
            f"Listing file exceeds maximum size of {settings.MAX_LISTING_SIZE_BYTES} bytes."
        )
    if len(content) == 0:
        raise FileValidationError("Listing file is empty.")


def validate_spec_file(filename: str, content: bytes) -> None:
    """Raise FileValidationError if the spec file is invalid."""
    ext = _get_extension(filename)
    if ext not in ALLOWED_SPEC_EXTENSIONS:
        raise FileValidationError(
            f"Invalid spec file extension '{ext}'. Allowed: {ALLOWED_SPEC_EXTENSIONS}"
        )
    if len(content) > settings.MAX_SPEC_SIZE_BYTES:
        raise FileValidationError(
            f"Spec file exceeds maximum size of {settings.MAX_SPEC_SIZE_BYTES} bytes."
        )
    if len(content) == 0:
        raise FileValidationError("Spec sheet file is empty.")


def _get_extension(filename: str) -> str:
    from pathlib import PurePosixPath
    return PurePosixPath(filename).suffix.lower()
