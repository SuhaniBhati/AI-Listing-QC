"""Listing service: orchestrates the full QC workflow for a single listing."""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.agents.qc_agent import qc_agent
from app.core.logging import get_logger
from app.repositories.finding_repository import finding_repository
from app.repositories.listing_repository import listing_repository
from app.schemas.finding import FindingCreate, FindingSummary, FindingCategory, FindingSeverity
from app.schemas.listing import ListingCheckResponse, QCStatus, ProcessingStatus
from app.services.parser_service import ParsedListing
from app.services.routing_service import calculate_listing_status
from app.services.verification_service import verification_service
from app.utils.id_generator import generate_listing_id

logger = get_logger(__name__)


class ListingService:
    def run_qc(
        self,
        db: Session,
        listing_text: str,
        parsed_listing: ParsedListing,
        spec_sheet: dict[str, Any],
        sku: str | None = None,
    ) -> ListingCheckResponse:
        """Run the full QC pipeline and persist the result."""

        listing_id = generate_listing_id(sku, listing_text)
        product_name = parsed_listing.title or None

        # Replace previous QC run for the same listing_id if re-checked
        existing = listing_repository.get_by_listing_id(db, listing_id)
        if existing:
            listing_repository.delete(db, existing)

        # --- Create DB record (processing) ---
        db_listing = listing_repository.create(
            db,
            listing_id=listing_id,
            product_name=product_name,
            sku=sku,
            original_content=listing_text,
            spec_sheet=spec_sheet,
            qc_status="pending",
            processing_status="processing",
        )

        try:
            # --- Run QC agent ---
            findings: list[FindingCreate] = qc_agent.run(parsed_listing, spec_sheet, listing_id)
            llm_status = getattr(qc_agent, "last_llm_status", "ok")

            # --- Verify evidence ---
            vr_results = verification_service.verify_findings(
                findings, spec_sheet, listing_text, parsed_listing=parsed_listing
            )

            # --- Persist findings with verification results ---
            for vr in vr_results:
                vr.finding.finding_id  # ensure it's set
            db_findings = finding_repository.create_many(db, [vr.finding for vr in vr_results])

            # Update verification status
            for db_finding, vr in zip(db_findings, vr_results):
                finding_repository.update_verification(
                    db,
                    db_finding,
                    is_verified=vr.is_verified,
                    notes=vr.note_text if not vr.is_verified else None,
                )

            # --- Calculate listing status ---
            qc_status = calculate_listing_status(vr_results, llm_status=llm_status)

            # --- Update DB listing ---
            listing_repository.update(
                db, db_listing,
                qc_status=qc_status,
                processing_status="completed",
                llm_status=llm_status,
            )

            # --- Build response ---
            summary = _build_summary(findings)
            from app.schemas.finding import FindingRead
            finding_reads = [
                FindingRead(
                    id=dbf.id,
                    finding_id=dbf.finding_id,
                    listing_id=dbf.listing_id,
                    category=dbf.category,
                    severity=dbf.severity,
                    listing_location=dbf.listing_location,
                    evidence=dbf.evidence,
                    explanation=dbf.explanation,
                    suggested_fix=dbf.suggested_fix,
                    confidence_score=dbf.confidence_score,
                    detected_by=dbf.detected_by,
                    review_status=dbf.review_status,
                    is_verified=dbf.is_verified,
                    verification_notes=dbf.verification_notes,
                    created_at=dbf.created_at,
                )
                for dbf in db_findings
            ]

            msg = (
                "LLM unavailable: semantic checks skipped"
                if llm_status != "ok"
                else f"QC complete. {len(findings)} finding(s) detected."
            )

            return ListingCheckResponse(
                listing_id=listing_id,
                product_name=product_name,
                sku=sku,
                qc_status=QCStatus(qc_status),
                processing_status=ProcessingStatus.completed,
                llm_status=llm_status,
                summary=summary,
                findings=finding_reads,
                message=msg,
            )

        except Exception as e:
            logger.error("QC pipeline failed for listing '%s': %s", listing_id, e)
            listing_repository.update(
                db, db_listing,
                qc_status="blocked",
                processing_status="failed",
            )
            raise


def _build_summary(findings: list[FindingCreate]) -> FindingSummary:
    total = len(findings)
    critical = sum(1 for f in findings if f.severity == FindingSeverity.critical)
    major = sum(1 for f in findings if f.severity == FindingSeverity.major)
    minor = sum(1 for f in findings if f.severity == FindingSeverity.minor)
    by_cat: dict[str, int] = {}
    for f in findings:
        cat = f.category.value if hasattr(f.category, 'value') else str(f.category)
        by_cat[cat] = by_cat.get(cat, 0) + 1
    return FindingSummary(total=total, critical=critical, major=major, minor=minor, by_category=by_cat)


listing_service = ListingService()
