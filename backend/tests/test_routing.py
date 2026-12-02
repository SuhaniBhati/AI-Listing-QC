"""Tests for conservative human-in-the-loop routing rules."""

from app.schemas.finding import (
    Evidence,
    EvidenceSource,
    FindingCategory,
    FindingCreate,
    FindingSeverity,
    ListingLocation,
)
from app.services.routing_service import calculate_listing_status
from app.services.verification_service import VerificationResult


def _vr(severity: FindingSeverity, is_verified: bool, confidence: float = 0.95) -> VerificationResult:
    fc = FindingCreate(
        finding_id="TEST-F-0001",
        listing_id="TEST-1",
        category=FindingCategory.spec_mismatch,
        severity=severity,
        listing_location=ListingLocation(section="title", quote="sample"),
        evidence=[Evidence(source=EvidenceSource.spec_sheet, path="brand", value="Nuvo")],
        explanation="test",
        suggested_fix="fix",
        confidence_score=confidence,
    )
    return VerificationResult(fc, is_verified=is_verified, notes=[])


def test_empty_findings_ready_to_publish():
    assert calculate_listing_status([]) == "ready_to_publish"


def test_critical_verified_blocks_listing():
    assert calculate_listing_status([_vr(FindingSeverity.critical, True)]) == "blocked"


def test_major_verified_requires_manual_review():
    assert calculate_listing_status([_vr(FindingSeverity.major, True)]) == "manual_review"


def test_low_confidence_requires_manual_review():
    assert calculate_listing_status([_vr(FindingSeverity.minor, True, confidence=0.55)]) == "manual_review"


def test_unverified_finding_never_clean_pass():
    assert calculate_listing_status([_vr(FindingSeverity.minor, False, confidence=0.99)]) == "manual_review"


def test_minor_verified_high_confidence_passes():
    assert calculate_listing_status([_vr(FindingSeverity.minor, True, confidence=0.95)]) == "ready_to_publish"
