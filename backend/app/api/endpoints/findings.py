"""Findings API endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import not_found
from app.repositories.finding_repository import finding_repository
from app.schemas.finding import FindingRead

router = APIRouter()


@router.get("/findings/{finding_id}", response_model=FindingRead, tags=["Findings"])
def get_finding(finding_id: str, db: Session = Depends(get_db)):
    """Return a specific finding by its ID."""
    dbf = finding_repository.get_by_finding_id(db, finding_id)
    if not dbf:
        raise not_found("Finding", finding_id)
    return FindingRead.model_validate(dbf)


@router.get("/listings/{listing_id}/findings", response_model=list[FindingRead], tags=["Findings"])
def get_findings_for_listing(
    listing_id: str,
    category: str | None = Query(None),
    severity: str | None = Query(None),
    review_status: str | None = Query(None),
    is_verified: bool | None = Query(None),
    db: Session = Depends(get_db),
):
    """Return all findings for a listing, with optional filters."""
    findings = finding_repository.get_by_listing_id(
        db,
        listing_id=listing_id,
        category=category,
        severity=severity,
        review_status=review_status,
        is_verified=is_verified,
    )
    return [FindingRead.model_validate(f) for f in findings]
