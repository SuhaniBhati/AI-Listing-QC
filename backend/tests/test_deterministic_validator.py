"""Tests for deterministic (rule-based) validation checks."""

from app.schemas.finding import FindingCategory
from app.services.deterministic_validator import deterministic_validator
from app.services.parser_service import listing_parser


def test_discount_floor_rounding_and_mismatch(sample_listing_text, sample_spec_dict):
    parsed = listing_parser.parse(sample_listing_text)
    findings = deterministic_validator.validate(parsed, sample_spec_dict, "NVB-X2-BLK")
    price_findings = [f for f in findings if f["category"] == FindingCategory.price_numbers]
    assert len(price_findings) >= 1
    assert "30%" in price_findings[0]["explanation"]


def test_correct_discount_not_flagged(sample_spec_dict):
    md = (
        "# Nuvo Buds X2\n\n## Price\n~~₹3,999~~ **₹2,799** — **30% off**\n\n"
        "## In the Box\n- Earbuds\n\n## Warranty\n1 year\n\n## Country of Origin\nIndia\n"
    )
    parsed = listing_parser.parse(md)
    findings = deterministic_validator.validate(parsed, sample_spec_dict, "NVB-X2-BLK")
    price_findings = [f for f in findings if f["category"] == FindingCategory.price_numbers]
    assert len(price_findings) == 0


def test_numeric_spec_mismatch(sample_listing_text, sample_spec_dict):
    parsed = listing_parser.parse(sample_listing_text)
    findings = deterministic_validator.validate(parsed, sample_spec_dict, "NVB-X2-BLK")
    spec_mismatches = [f for f in findings if f["category"] == FindingCategory.spec_mismatch]
    paths = [ev["path"] for f in spec_mismatches for ev in f["evidence"]]
    assert "battery.total_with_case_hours" in paths
    assert "driver_size_mm" in paths
    assert "weight_grams" in paths


def test_title_char_limit_and_brand_prefix(sample_spec_dict):
    long_title = "Generic " + ("A" * 160)
    md = f"# {long_title}\n\n## In the Box\n- Buds\n\n## Warranty\n1 year\n\n## Country of Origin\nIndia\n"
    parsed = listing_parser.parse(md)
    findings = deterministic_validator.validate(parsed, sample_spec_dict, "TEST-1")
    explanations = " ".join(f["explanation"] for f in findings)
    assert "exceeding the maximum" in explanations
    assert "brand name" in explanations


def test_waterproof_anc_prohibited_and_missing_fields(sample_listing_text, sample_spec_dict):
    parsed = listing_parser.parse(sample_listing_text)
    findings = deterministic_validator.validate(parsed, sample_spec_dict, "NVB-X2-BLK")
    categories = [f["category"] for f in findings]
    explanations = " ".join(f["explanation"].lower() for f in findings)

    assert FindingCategory.policy_violation in categories
    assert FindingCategory.missing_info in categories
    assert "waterproof" in explanations
    assert "anc" in explanations
    assert "country_of_origin" in explanations
    assert "doctor recommended" in explanations
