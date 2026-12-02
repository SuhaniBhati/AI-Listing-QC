"""Review service: handles human reviewer decisions and status recalculation."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.repositories.finding_repository import finding_repository
from app.repositories.listing_repository import listing_repository
from app.schemas.review import ReviewCreate, ReviewRead
from app.services.routing_service import calculate_listing_status
from app.services.verification_service import VerificationResult, verification_service

logger = get_logger(__name__)


class ReviewService:
    def apply_review(
        self,
        db: Session,
        finding_id: str,
        review_data: ReviewCreate,
    ) -> ReviewRead:
        """Apply a reviewer decision to a finding and recalculate listing status."""

        db_finding = finding_repository.get_by_finding_id(db, finding_id)
        if not db_finding:
            raise NotFoundError(f"Finding '{finding_id}' not found.")

        # Save review record
        review = finding_repository.add_review(
            db,
            finding_id=finding_id,
            decision=review_data.decision.value,
            comment=review_data.comment,
            reviewer=review_data.reviewer,
        )

        # Update finding's review_status
        finding_repository.update_review_status(
            db, db_finding, status=review_data.decision.value
        )

        # Recalculate listing status
        self._recalculate_listing_status(db, db_finding.listing_id)

        return ReviewRead(
            id=review.id,
            finding_id=review.finding_id,
            decision=review.decision,
            comment=review.comment,
            reviewer=review.reviewer,
            created_at=review.created_at,
        )

    def _recalculate_listing_status(self, db: Session, listing_id: str) -> None:
        """After a review decision, recalculate and update the listing's QC status."""
        db_listing = listing_repository.get_by_listing_id(db, listing_id)
        if not db_listing:
            return

        db_findings = finding_repository.get_by_listing_id(db, listing_id)

        # Build VerificationResult objects from DB state
        vr_results = []
        for dbf in db_findings:
            # Build a minimal FindingCreate for routing
            from app.schemas.finding import FindingCreate, FindingCategory, FindingSeverity, FindingReviewStatus, Evidence, EvidenceSource, ListingLocation
            try:
                fc = FindingCreate(
                    finding_id=dbf.finding_id,
                    listing_id=dbf.listing_id,
                    category=FindingCategory(dbf.category),
                    severity=FindingSeverity(dbf.severity),
                    listing_location=ListingLocation(**dbf.listing_location),
                    evidence=[Evidence(source=EvidenceSource(e.get("source", "spec_sheet")), **{k: v for k, v in e.items() if k != "source"}) for e in (dbf.evidence or [])],
                    explanation=dbf.explanation,
                    suggested_fix=dbf.suggested_fix,
                    confidence_score=dbf.confidence_score,
                    detected_by=dbf.detected_by,
                    review_status=FindingReviewStatus(dbf.review_status),
                )
                # Skip rejected findings in routing (reviewer dismissed them)
                if dbf.review_status == "rejected":
                    continue
                vr = VerificationResult(fc, dbf.is_verified, [])
                vr_results.append(vr)
            except Exception as e:
                logger.warning("Could not rebuild finding for routing: %s", e)

        llm_status = getattr(db_listing, "llm_status", "ok") or "ok"
        new_status = calculate_listing_status(vr_results, llm_status=llm_status)
        listing_repository.update(db, db_listing, qc_status=new_status)
        logger.info("Listing '%s' status recalculated to: %s", listing_id, new_status)


review_service = ReviewService()
