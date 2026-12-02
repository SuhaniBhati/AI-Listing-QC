"""Tests for specification lookup and policy retrieval."""

from app.services.retrieval_service import (
    get_spec_field,
    search_policy,
    get_listing_rules,
    invalidate_policy_cache,
)


def test_get_spec_field_nested(sample_spec_dict):
    res = get_spec_field(sample_spec_dict, "battery.total_with_case_hours")
    assert res["verified"] is True
    assert res["value"] == 32
    assert res["source"] == "spec_sheet"
    assert res["path"] == "battery.total_with_case_hours"


def test_get_spec_field_missing(sample_spec_dict):
    res = get_spec_field(sample_spec_dict, "battery.nonexistent_field")
    assert res["verified"] is False
    assert res["value"] is None


def test_search_policy_waterproof():
    hits = search_policy("waterproof claim")
    assert len(hits) > 0
    policy_ids = [h["policy_id"] for h in hits]
    assert "P4" in policy_ids
    p4 = next(h for h in hits if h["policy_id"] == "P4")
    assert p4["source"] == "content_policy"
    assert "IPX7" in p4["policy_text"]


def test_search_policy_prohibited_term():
    hits = search_policy("doctor recommended")
    assert len(hits) > 0
    assert any(h["source"] == "listing_rules" for h in hits)


def test_dynamic_yaml_loading():
    invalidate_policy_cache()
    rules = get_listing_rules()
    assert rules["title"]["max_chars"] == 150
    assert rules["title"]["must_start_with_brand"] is True
    assert rules["price"]["rounding"] == "floor"
    assert "warranty" in rules["required_fields"]
