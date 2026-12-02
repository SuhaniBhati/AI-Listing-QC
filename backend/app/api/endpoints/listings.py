"""Listings API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import FileValidationError, ParseError, SpecSheetError, bad_request, not_found
from app.repositories.listing_repository import listing_repository
from app.schemas.listing import ListingCheckResponse, ListingRead, ListingDetail
from app.schemas.common import PaginationMeta
from app.services.ingestion_service import ingest_listing_file, ingest_spec_file
from app.services.listing_service import listing_service

router = APIRouter()


@router.post("/listings/check", response_model=ListingCheckResponse, tags=["Listings"])
async def check_listing(
    listing_file: UploadFile = File(..., description="Markdown product listing (.md)"),
    spec_file: UploadFile = File(..., description="JSON specification sheet (.json)"),
    sku: str | None = Form(None, description="Optional product SKU"),
    db: Session = Depends(get_db),
):
    """Upload a listing and spec sheet, run QC, and return structured findings."""
    listing_bytes = await listing_file.read()
    spec_bytes = await spec_file.read()

    try:
        parsed_listing = ingest_listing_file(listing_file.filename, listing_bytes)
        spec_sheet = ingest_spec_file(spec_file.filename, spec_bytes)
    except (FileValidationError, ParseError, SpecSheetError) as e:
        raise bad_request(str(e.message))

    clean_sku = sku.strip() if sku and sku.strip().lower() not in ("", "string", "none", "null") else None
    effective_sku = clean_sku or spec_sheet.get("sku")

    try:
        result = listing_service.run_qc(
            db=db,
            listing_text=listing_bytes.decode("utf-8"),
            parsed_listing=parsed_listing,
            spec_sheet=spec_sheet,
            sku=effective_sku,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"QC pipeline error: {str(e)}",
        )

    return result


@router.get("/listings", tags=["Listings"])
def list_listings(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Return paginated listing history."""
    skip = (page - 1) * per_page
    items, total = listing_repository.get_all(db, skip=skip, limit=per_page)
    total_pages = max(1, (total + per_page - 1) // per_page)
    listing_reads = [
        ListingRead.model_validate(item) for item in items
    ]
    return {
        "items": listing_reads,
        "meta": PaginationMeta(
            total=total, page=page, per_page=per_page, total_pages=total_pages
        ),
    }


@router.get("/listings/{listing_id}", response_model=ListingDetail, tags=["Listings"])
def get_listing(listing_id: str, db: Session = Depends(get_db)):
    """Return a listing with all its findings."""
    db_listing = listing_repository.get_by_listing_id(db, listing_id)
    if not db_listing:
        raise not_found("Listing", listing_id)
    return ListingDetail.model_validate(db_listing)


@router.delete("/listings/{listing_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Listings"])
def delete_listing(listing_id: str, db: Session = Depends(get_db)):
    """Delete a listing and all related findings (cascaded)."""
    db_listing = listing_repository.get_by_listing_id(db, listing_id)
    if not db_listing:
        raise not_found("Listing", listing_id)
    listing_repository.delete(db, db_listing)
