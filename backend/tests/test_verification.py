"""Tests for independent evidence verification."""

from app.schemas.finding import (
    Evidence,
    EvidenceSource,
    FindingCategory,
    FindingCreate,
    FindingSeverity,
    ListingLocation,
)
from app.services.verification_service import verification_service


def _make_finding(**overrides) -> FindingCreate:
    defaults = dict(
        finding_id="TEST-F-0001",
        listing_id="TEST-1",
        category=FindingCategory.spec_mismatch,
        severity=FindingSeverity.major,
        listing_location=ListingLocation(section="about_this_item", quote="40 hours total playback"),
        evidence=[
            Evidence(
                source=EvidenceSource.spec_sheet,
                path="battery.total_with_case_hours",
                value=32,
                verified=True,
            )
        ],
        explanation="40 hours claimed vs 32 hours in spec.",
        suggested_fix="Replace 40 hours with 32 hours.",
        confidence_score=0.95,
        detected_by="rule",
    )
    defaults.update(overrides)
    return FindingCreate(**defaults)


def test_valid_spec_evidence_passes(sample_listing_text, sample_spec_dict):
    finding = _make_finding()
    res = verification_service.verify_one(finding, sample_spec_dict, sample_listing_text)
    assert res.is_verified is True


def test_invalid_spec_path_fails(sample_listing_text, sample_spec_dict):
    finding = _make_finding(
        evidence=[
            Evidence(
                source=EvidenceSource.spec_sheet,
                path="nonexistent.path",
                value=99,
            )
        ]
    )
    res = verification_service.verify_one(finding, sample_spec_dict, sample_listing_text)
    assert res.is_verified is False
    assert "not found in spec sheet" in res.note_text


def test_wrong_cited_value_fails(sample_listing_text, sample_spec_dict):
    finding = _make_finding(
        evidence=[
            Evidence(
                source=EvidenceSource.spec_sheet,
                path="battery.total_with_case_hours",
                value=999,
            )
        ]
    )
    res = verification_service.verify_one(finding, sample_spec_dict, sample_listing_text)
    assert res.is_verified is False
    assert "999" in res.note_text


def test_fabricated_quote_fails(sample_listing_text, sample_spec_dict):
    finding = _make_finding(
        listing_location=ListingLocation(
            section="about_this_item",
            quote="This quote does not exist anywhere in the listing at all",
        )
    )
    res = verification_service.verify_one(finding, sample_spec_dict, sample_listing_text)
    assert res.is_verified is False
    assert "not found in section" in res.note_text


def test_invalid_policy_reference_fails(sample_listing_text, sample_spec_dict):
    finding = _make_finding(
        category=FindingCategory.policy_violation,
        evidence=[
            Evidence(
                source=EvidenceSource.content_policy,
                policy_id="P999",
            )
        ],
    )
    res = verification_service.verify_one(finding, sample_spec_dict, sample_listing_text)
    assert res.is_verified is False
    assert "P999" in res.note_text
