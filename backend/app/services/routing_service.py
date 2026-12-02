"""Routing service: determines overall listing QC status.

Rules applied in this order:
1. Any critical VERIFIED finding -> blocked
2. Any major VERIFIED finding -> manual_review (at minimum)
3. Any finding with confidence < threshold -> manual_review
4. Any UNVERIFIED finding -> manual_review (never a clean pass)
5. No critical/major/unverified findings -> ready_to_publish
"""

from __future__ import annotations

from app.core.config import settings
from app.core.logging import get_logger
from app.schemas.finding import FindingSeverity
from app.services.verification_service import VerificationResult

logger = get_logger(__name__)


def calculate_listing_status(
    verification_results: list[VerificationResult],
    llm_status: str = "ok",
) -> str:
    """Return one of: blocked | manual_review | ready_to_publish.

    This function is conservative: unresolved, unverified, or llm_status=='failed'
    issues never produce a clean 'ready_to_publish' result.
    """
    has_critical_verified = False
    has_major_verified = False
    has_low_confidence = False
    has_unverified = False

    for vr in verification_results:
        finding = vr.finding
        is_verified = vr.is_verified

        if not is_verified:
            has_unverified = True

        if finding.confidence_score < settings.LOW_CONFIDENCE_THRESHOLD:
            has_low_confidence = True

        if is_verified:
            if finding.severity == FindingSeverity.critical:
                has_critical_verified = True
            elif finding.severity == FindingSeverity.major:
                has_major_verified = True

    # Rule 1: Critical verified finding blocks listing
    if has_critical_verified:
        logger.info("Routing: BLOCKED (critical verified finding present)")
        return "blocked"

    # Rule 2: Failed LLM never results in ready_to_publish
    if llm_status != "ok":
        logger.info("Routing: MANUAL_REVIEW (llm_status=%s)", llm_status)
        return "manual_review"

    # Rule 3+4+5: Any concern -> manual review
    if has_major_verified or has_low_confidence or has_unverified:
        logger.info(
            "Routing: MANUAL_REVIEW (major=%s, low_conf=%s, unverified=%s)",
            has_major_verified, has_low_confidence, has_unverified,
        )
        return "manual_review"

    # Rule 6: Clean pass
    logger.info("Routing: READY_TO_PUBLISH")
    return "ready_to_publish"
