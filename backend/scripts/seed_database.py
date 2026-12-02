"""Seed the PostgreSQL database with the sample Nuvo Buds X2 product.

Usage (from backend/):
    python scripts/seed_database.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.repositories.listing_repository import listing_repository
from app.services.listing_service import listing_service
from app.services.parser_service import listing_parser
import app.models  # noqa: F401


def main() -> None:
    Base.metadata.create_all(bind=engine)
    sample_dir = settings.DATA_DIR / "samples" / "NVB-X2-BLK"
    spec = json.loads((sample_dir / "spec_sheet.json").read_text(encoding="utf-8"))
    listing_text = (sample_dir / "listing.md").read_text(encoding="utf-8")

    db = SessionLocal()
    try:
        sku = spec.get("sku", "NVB-X2-BLK")
        existing = listing_repository.get_by_listing_id(db, sku)
        if existing:
            print(f"Listing '{sku}' already exists (status={existing.qc_status}). Skipping.")
            return

        parsed = listing_parser.parse(listing_text)
        result = listing_service.run_qc(
            db=db,
            listing_text=listing_text,
            parsed_listing=parsed,
            spec_sheet=spec,
            sku=sku,
        )
        print(
            f"Seeded listing '{result.listing_id}' | "
            f"qc_status={result.qc_status.value} | "
            f"findings={result.summary.total}"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
