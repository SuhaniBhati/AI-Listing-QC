"""Utility helpers for generating deterministic IDs."""

import uuid
import hashlib
from datetime import datetime, timezone


def generate_listing_id(sku: str | None = None, content: str | None = None) -> str:
    """Generate a stable listing ID.

    If a SKU is provided it is used directly (uppercased, cleaned).
    Otherwise, a UUID4 is generated.
    """
    if sku:
        clean = sku.strip().upper().replace(" ", "-")
        return clean
    if content:
        h = hashlib.sha256(content.encode()).hexdigest()[:12].upper()
        return f"LST-{h}"
    return f"LST-{uuid.uuid4().hex[:12].upper()}"


def generate_finding_id(listing_id: str, sequence: int) -> str:
    """Generate a finding ID such as NVB-X2-BLK-F-0001."""
    return f"{listing_id}-F-{sequence:04d}"


def generate_batch_id() -> str:
    """Generate a batch job ID."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"BATCH-{ts}-{uuid.uuid4().hex[:6].upper()}"
