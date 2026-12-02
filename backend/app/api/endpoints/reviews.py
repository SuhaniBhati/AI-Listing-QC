"""Reviews API endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFoundError, bad_request, not_found
from app.schemas.review import ReviewCreate, ReviewRead
from app.services.review_service import review_service

router = APIRouter()


@router.patch("/findings/{finding_id}/review", response_model=ReviewRead, tags=["Reviews"])
def review_finding(
    finding_id: str,
    review_data: ReviewCreate,
    db: Session = Depends(get_db),
):
    """Submit a reviewer decision (approved/rejected) for a finding."""
    try:
        return review_service.apply_review(db, finding_id, review_data)
    except NotFoundError as e:
        raise not_found("Finding", finding_id)
    except Exception as e:
        raise bad_request(str(e))
