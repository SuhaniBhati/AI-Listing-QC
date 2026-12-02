"""Tests for listing ingestion and Markdown/JSON parsing."""

import pytest
from app.core.exceptions import FileValidationError, ParseError, SpecSheetError
from app.services.ingestion_service import ingest_listing_file, ingest_spec_file
from app.services.parser_service import listing_parser


def test_parse_valid_markdown(sample_listing_text):
    parsed = listing_parser.parse(sample_listing_text)
    assert parsed.title.startswith("Nuvo Buds X2")
    assert "about_this_item" in parsed.sections
    assert "description" in parsed.sections
    assert "in_the_box" in parsed.sections
    assert "warranty" in parsed.sections
    assert parsed.price_info["mrp"] == 3999.0
    assert parsed.price_info["selling_price"] == 2799.0
    assert parsed.price_info["claimed_discount_pct"] == 35.0
    assert len(parsed.bullet_features) >= 5


def test_parse_missing_sections_gracefully():
    minimal_md = "# BrandX Widget\n\nJust a short description."
    parsed = listing_parser.parse(minimal_md)
    assert parsed.title == "BrandX Widget"
    assert parsed.get_section_text("warranty") == ""
    assert parsed.get_section_text("in_the_box") == ""


def test_parse_empty_listing_raises():
    with pytest.raises(ParseError):
        listing_parser.parse("   ")


def test_quote_location_extraction(sample_listing_text):
    parsed = listing_parser.parse(sample_listing_text)
    loc = parsed.find_quote_location("40 hours total playback time")
    assert loc["section"] == "about_this_item"
    assert loc["quote"] == "40 hours total playback time"


def test_invalid_json_spec_raises():
    with pytest.raises(ParseError):
        ingest_spec_file("spec.json", b"{not valid json")


def test_missing_required_spec_field_raises():
    with pytest.raises(SpecSheetError):
        ingest_spec_file("spec.json", b'{"product_name": "Test"}')


def test_invalid_file_extension_raises():
    with pytest.raises(FileValidationError):
        ingest_listing_file("listing.txt", b"# Test")
    with pytest.raises(FileValidationError):
        ingest_spec_file("spec.yaml", b"brand: Test")
