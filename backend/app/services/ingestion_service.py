"""Ingestion service: validates uploaded files and returns parsed content."""

from __future__ import annotations

import json
from typing import Any

from app.core.exceptions import FileValidationError, ParseError, SpecSheetError
from app.core.logging import get_logger
from app.services.parser_service import listing_parser, ParsedListing
from app.utils.file_validation import validate_listing_file, validate_spec_file

logger = get_logger(__name__)

REQUIRED_SPEC_FIELDS = ["brand"]  # Minimum required; spec must at least have a brand


def ingest_listing_file(filename: str, content: bytes) -> ParsedListing:
    """Validate and parse an uploaded Markdown listing file."""
    validate_listing_file(filename, content)
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ParseError(f"Could not decode listing file: {e}")
    return listing_parser.parse(text)


def ingest_spec_file(filename: str, content: bytes) -> dict[str, Any]:
    """Validate and parse an uploaded JSON spec sheet file."""
    validate_spec_file(filename, content)
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ParseError(f"Could not decode spec file: {e}")
    try:
        spec = json.loads(text)
    except json.JSONDecodeError as e:
        raise ParseError(f"Spec sheet is not valid JSON: {e}")
    if not isinstance(spec, dict):
        raise SpecSheetError("Spec sheet must be a JSON object ({}), not an array or primitive.")
    _validate_required_spec_fields(spec)
    return spec


def ingest_spec_dict(spec: dict[str, Any]) -> dict[str, Any]:
    """Validate a spec sheet provided as a dict (e.g. from batch input)."""
    if not isinstance(spec, dict):
        raise SpecSheetError("Spec sheet must be a JSON object.")
    _validate_required_spec_fields(spec)
    return spec


def _validate_required_spec_fields(spec: dict[str, Any]) -> None:
    for field in REQUIRED_SPEC_FIELDS:
        if field not in spec or spec[field] is None:
            raise SpecSheetError(
                f"Spec sheet is missing required field: '{field}'."
            )
