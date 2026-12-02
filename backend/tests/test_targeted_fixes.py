"""Targeted tests for schema invariance, falsy spec values, section-scoped verification, and in-the-box diff."""

import json
from app.core.config import settings
from app.services.deterministic_validator import deterministic_validator
from app.services.parser_service import listing_parser
from app.services.retrieval_service import get_prohibited_claims, get_spec_field, invalidate_policy_cache
from app.services.verification_service import verification_service
from app.schemas.finding import (
    Evidence,
    EvidenceSource,
    FindingCategory,
    FindingCreate,
    FindingSeverity,
    ListingLocation,
)


def test_boolean_false_and_zero_preserved():
    spec = {"compatibility": {"alexa": False}, "count": 0, "notes": ""}
    r_false = get_spec_field(spec, "compatibility.alexa")
    assert r_false["verified"] is True
    assert r_false["value"] is False

    r_zero = get_spec_field(spec, "count")
    assert r_zero["verified"] is True
    assert r_zero["value"] == 0

    r_empty = get_spec_field(spec, "notes")
    assert r_empty["verified"] is True
    assert r_empty["value"] == ""


def test_schema_invariance_appendix_vs_nested():
    from app.agents.qc_agent import qc_agent
    appendix_dir = settings.DATA_DIR / "samples" / "NVB-X2-BLK-appendix"
    nested_dir = settings.DATA_DIR / "samples" / "NVB-X2-BLK"

    listing_md = (appendix_dir / "listing.md").read_text(encoding="utf-8")
    appendix_spec = json.loads((appendix_dir / "spec_sheet.json").read_text(encoding="utf-8"))
    nested_spec = json.loads((nested_dir / "spec_sheet.json").read_text(encoding="utf-8"))

    parsed = listing_parser.parse(listing_md)
    f_appendix = qc_agent.run(parsed, appendix_spec, "NVB-X2-BLK")
    f_nested = qc_agent.run(parsed, nested_spec, "NVB-X2-BLK")

    sig_a = {(f.category.value, f.listing_location.section) for f in f_appendix}
    sig_n = {(f.category.value, f.listing_location.section) for f in f_nested}
    assert sig_a == sig_n


def test_section_scoped_verification_rejects_wrong_section(sample_listing_text, sample_spec_dict):
    parsed = listing_parser.parse(sample_listing_text)
    # "2-year manufacturer warranty" is in warranty section, NOT in title
    fc = FindingCreate(
        finding_id="TEST-F-0001",
        listing_id="TEST-1",
        category=FindingCategory.spec_mismatch,
        severity=FindingSeverity.major,
        listing_location=ListingLocation(section="title", quote="2-year manufacturer warranty"),
        evidence=[Evidence(source=EvidenceSource.spec_sheet, path="warranty.duration", value="1 year", verified=True)],
        explanation="Warranty mismatch",
        suggested_fix="Fix warranty",
        confidence_score=0.95,
    )
    res = verification_service.verify_one(fc, sample_spec_dict, sample_listing_text, parsed_listing=parsed)
    assert res.is_verified is False
    assert "section 'title'" in res.note_text


def test_prohibited_claims_fallback_without_yaml_block(monkeypatch):
    import app.services.retrieval_service as rs
    monkeypatch.setattr(rs, "_load_listing_rules", lambda: {"title": {"max_chars": 150}})
    prohibited = get_prohibited_claims()
    assert "superlatives" in prohibited
    assert "medical" in prohibited
    assert "scarcity" in prohibited
    assert any("best" in t.lower() for t in prohibited["superlatives"])


def test_swagger_placeholder_sku_ignored(client, sample_listing_text, sample_spec_dict):
    resp = client.post(
        "/api/listings/check",
        data={"sku": "string"},
        files={
            "listing_file": ("listing.md", sample_listing_text.encode("utf-8"), "text/markdown"),
            "spec_file": ("spec_sheet.json", json.dumps(sample_spec_dict).encode("utf-8"), "application/json"),
        },
    )
    assert resp.status_code == 200
    assert resp.json()["listing_id"] == "NVB-X2-BLK"


def test_coordinated_claim_split():
    from app.agents.output_parser import _split_coordinated_claims
    md = "# BrandX Speaker\n\n## About this item\n- Built-in FM radio and USB music playback.\n"
    parsed = listing_parser.parse(md)
    fc = FindingCreate(
        finding_id="TEST-F-0001",
        listing_id="TEST-1",
        category=FindingCategory.unsupported_claim,
        severity=FindingSeverity.major,
        listing_location=ListingLocation(section="about_this_item", quote="FM radio and USB music playback"),
        evidence=[Evidence(source=EvidenceSource.content_policy, policy_id="P9", verified=True)],
        explanation="Unsupported features",
        suggested_fix="Remove FM radio and USB music playback",
        confidence_score=0.9,
    )
    split = _split_coordinated_claims(fc, parsed)
    assert len(split) == 2
    assert split[0].listing_location.quote == "FM radio"
    assert split[1].listing_location.quote == "USB music playback"


def test_duplicate_policy_merges_llm_and_rule():
    from app.agents.qc_agent import qc_agent
    r = FindingCreate(
        finding_id="T-F-0001",
        listing_id="T",
        category=FindingCategory.policy_violation,
        severity=FindingSeverity.critical,
        listing_location=ListingLocation(section="title", quote="IPX7 Waterproof"),
        evidence=[Evidence(source=EvidenceSource.content_policy, policy_id="P4", verified=True)],
        explanation="Waterproof violation",
        suggested_fix="Fix",
        confidence_score=1.0,
        detected_by="rule",
    )
    l = FindingCreate(
        finding_id="T-F-0002",
        listing_id="T",
        category=FindingCategory.policy_violation,
        severity=FindingSeverity.critical,
        listing_location=ListingLocation(section="title", quote="IPX7 Waterproof"),
        evidence=[Evidence(source=EvidenceSource.content_policy, policy_id="P4", verified=True)],
        explanation="Waterproof violation",
        suggested_fix="Fix",
        confidence_score=0.9,
        detected_by="llm",
    )
    merged = qc_agent._merge_rule_and_llm([r], [l])
    assert len(merged) == 1
    assert merged[0].detected_by == "llm+rule"


def test_llm_failure_routes_clean_listing_to_manual_review(client, monkeypatch):
    from app.core.exceptions import GroqClientError

    class FailingClient:
        last_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        def chat(self, *args, **kwargs):
            raise GroqClientError("json_validate_failed")

    monkeypatch.setattr("app.agents.qc_agent.get_ai_client", lambda: FailingClient())

    clean_md = (
        "# BrandX Bottle\n\nMRP: ₹1,000 | Price: ₹700 | 30% off\n\n"
        "## About this item\n- Stainless steel bottle.\n\n"
        "## In the box\n- BrandX Bottle\n\n## Warranty\n1 year\n\n## Country of Origin\nIndia\n"
    )
    clean_spec = {
        "sku": "CLEAN-FAIL-1",
        "brand": "BrandX",
        "mrp_inr": 1000,
        "selling_price_inr": 700,
        "in_the_box": ["BrandX Bottle"],
        "warranty": "1 year",
        "country_of_origin": "India",
    }
    resp = client.post(
        "/api/listings/check",
        files={
            "listing_file": ("listing.md", clean_md.encode("utf-8"), "text/markdown"),
            "spec_file": ("spec_sheet.json", json.dumps(clean_spec).encode("utf-8"), "application/json"),
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["llm_status"] == "failed"
    assert data["qc_status"] == "manual_review"
    assert "LLM unavailable" in data["message"]


def test_groq_empty_completion_retries_without_response_format(monkeypatch):
    from types import SimpleNamespace
    from app.agents.groq_client import GroqClient

    calls = []

    class FakeCompletions:
        def create(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                # Empty content with json_mode=True
                return SimpleNamespace(
                    choices=[SimpleNamespace(finish_reason="length", message=SimpleNamespace(content=""))],
                    usage=SimpleNamespace(prompt_tokens=100, completion_tokens=50, total_tokens=150, completion_tokens_details=SimpleNamespace(reasoning_tokens=50)),
                )
            # Second call (without response_format) succeeds
            return SimpleNamespace(
                choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content='{"findings": []}'))],
                usage=SimpleNamespace(prompt_tokens=110, completion_tokens=10, total_tokens=120, completion_tokens_details=None),
            )

    monkeypatch.setattr("app.core.config.settings.GROQ_API_KEY", "test-key")
    gc = GroqClient()
    gc._client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    out = gc.chat("sys", "user")
    assert out == '{"findings": []}'
    assert len(calls) == 2
    assert "response_format" in calls[0]
    assert "response_format" not in calls[1]


def test_garbled_quotes_rejected_by_verification():
    from app.utils.text_utils import quote_exists_in_text
    section_text = "- 1000 charge cycles for 3 years of daily use\n- Best power bank in India — No. 1 selling on all major platforms"
    # Mid-word quote fails
    assert quote_exists_in_text("es for 3 years of daily use", section_text) is False
    assert quote_exists_in_text("est power bank", section_text) is False
    # Multi-bullet quote fails
    assert quote_exists_in_text("daily use\n- Best power bank", section_text) is False
    # Exact word-bounded single-line quote passes
    assert quote_exists_in_text("Best power bank in India", section_text) is True
    assert quote_exists_in_text("No. 1 selling on all major platforms", section_text) is True


def test_cross_section_contradictions_and_fast_charge_exclusion():
    md = (
        "# BrandX Audio – 40H Playtime | IPX7 Waterproof\n\n"
        "## About this item\n"
        "- Fast charging: 10 minutes of charging gives up to 1.5 hours of playback.\n"
        "- IPX4 splash resistant.\n\n"
        "## Description\n"
        "Backed by a 2-year warranty and 32 hours total playback.\n\n"
        "## Specifications\n"
        "| Field | Value |\n|---|---|\n| Warranty | 1 year |\n| Water resistance | IPX4 |\n"
    )
    spec = {
        "brand": "BrandX",
        "battery": {"total_with_case_hours": 32},
        "water_resistance": "IPX4",
        "warranty": "1 year",
    }
    parsed = listing_parser.parse(md)
    findings = deterministic_validator.validate(parsed, spec, "BX-1")
    inc = [f for f in findings if f["category"] == FindingCategory.internal_inconsistency]
    assert len(inc) >= 3  # warranty, ip_rating, battery_total_hours
    # Fast-charge 1.5 hours must NOT appear in battery_total_hours explanation
    bat_findings = [
        f for f in findings
        if f["category"] == FindingCategory.spec_mismatch
        and any(e["path"] == "battery.total_with_case_hours" for e in f["evidence"])
    ]
    assert len(bat_findings) == 1
    assert "1.5 hours" not in bat_findings[0]["explanation"]


def test_generic_boolean_false_scanner_positive_and_negative():
    md = (
        "# BrandX Speaker\n\n"
        "## About this item\n"
        "- Built-in FM radio for local stations.\n"
        "- Fast USB charging port (not wireless).\n"
        "- Has Bluetooth and a radio-frequency shield.\n"
    )
    spec = {
        "brand": "BrandX",
        "features": {"fm_radio": True, "usb_playback": False},
        "nfc": False,
    }
    # Positive: features.fm_radio = False
    spec_pos = {"brand": "BrandX", "features": {"fm_radio": False, "usb_playback": False}}
    parsed = listing_parser.parse(md)
    pos_findings = deterministic_validator.validate(parsed, spec_pos, "BX-2")
    pos_paths = {e["path"] for f in pos_findings for e in f["evidence"] if f["category"] == FindingCategory.unsupported_claim}
    assert "features.fm_radio" in pos_paths
    # Negative: 'usb' and 'playback' do NOT co-occur in the same bullet
    assert "features.usb_playback" not in pos_paths
    # Negative: 'nfc' does not appear
    assert "nfc" not in pos_paths


def test_p5_scope_reclassification_and_code_confidence():
    from app.agents.qc_agent import qc_agent
    p5_wrong = FindingCreate(
        finding_id="T-F-0001",
        listing_id="T",
        category=FindingCategory.policy_violation,
        severity=FindingSeverity.critical,
        listing_location=ListingLocation(section="about_this_item", quote="noise-cancelling microphone"),
        evidence=[Evidence(source=EvidenceSource.content_policy, policy_id="P5", verified=True)],
        explanation="Uses noise-cancelling microphone",
        suggested_fix="Remove",
        confidence_score=0.90,
        detected_by="llm",
    )
    out = qc_agent._postprocess_llm_findings([p5_wrong], {"brand": "BrandX"})
    assert len(out) == 1
    assert out[0].category == FindingCategory.unsupported_claim
    assert out[0].severity == FindingSeverity.minor
    assert out[0].confidence_score == 0.65
    assert out[0].evidence[0].policy_id == "P9"


def test_tpd_429_fails_immediately_without_sleep(monkeypatch):
    import time
    from types import SimpleNamespace
    import httpx
    from groq import RateLimitError
    from app.agents.groq_client import GroqClient
    from app.core.exceptions import GroqClientError

    slept = []
    monkeypatch.setattr(time, "sleep", lambda s: slept.append(s))
    monkeypatch.setattr("app.core.config.settings.GROQ_API_KEY", "test-key")

    class FakeCompletions:
        def create(self, **kwargs):
            req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
            resp = httpx.Response(429, request=req)
            raise RateLimitError(
                message="Rate limit reached for model on tokens per day (TPD): Limit 200000, Used 199500",
                response=resp,
                body={"error": {"message": "tokens per day (TPD) Limit 200000"}},
            )

    gc = GroqClient()
    gc._client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    t0 = time.perf_counter()
    try:
        gc.chat("sys", "user")
        assert False, "Expected GroqClientError"
    except GroqClientError as exc:
        assert "TPD" in str(exc) or "quota" in str(exc).lower()
    elapsed = time.perf_counter() - t0
    assert elapsed < 5.0
    assert slept == []


def test_quote_extraction_word_boundary_and_clean_endings():
    from app.services.deterministic_validator import _extract_clause_around

    md = (
        "# BrandX Best Earbuds in India (Midnight Black)\n\n"
        "MRP: ₹3,999 | Price: ₹2,799 | 35% off (Limited Time Offer)\n\n"
        "## About this item\n"
        "- 12 mm premium dynamic drivers for deep bass.\n"
        "- Dedicated NVIDIA GeForce graphics card for gaming and\n"
    )
    spec = {"brand": "BrandX", "driver_size_mm": 10}
    parsed = listing_parser.parse(md)
    findings = deterministic_validator.validate(parsed, spec, "Q-1")

    driver_f = [f for f in findings if f["category"] == FindingCategory.spec_mismatch]
    assert len(driver_f) == 1
    assert driver_f[0]["listing_location"]["quote"].endswith("drivers")

    p6_f = [
        f for f in findings
        if f["category"] == FindingCategory.policy_violation
        and any(e.get("policy_id") == "P6" for e in f["evidence"])
    ]
    assert len(p6_f) == 1
    assert p6_f[0]["listing_location"]["quote"] in ("Limited Time", "Limited Time Offer")
    assert "35% off" not in p6_f[0]["listing_location"]["quote"]

    p2_f = [
        f for f in findings
        if f["category"] == FindingCategory.policy_violation
        and any(e.get("policy_id") == "P2" for e in f["evidence"])
    ]
    assert len(p2_f) == 1
    assert "(" not in p2_f[0]["listing_location"]["quote"]

    txt = "Dedicated NVIDIA GeForce graphics card for gaming and"
    cleaned = _extract_clause_around(txt, 0, len(txt), max_len=60)
    assert not cleaned.endswith(" and")
    assert _extract_clause_around("Great sound (extra", 0, 11, max_len=60) == "Great sound"


def test_fast_charge_regression_and_40h_cross_section():
    md = (
        "# BrandX Audio – 40H Playtime\n\n"
        "## About this item\n"
        "- Up to 10 hours battery life with fast charging support.\n"
        "- 10 minutes of charging gives 1.5 hours of playback.\n\n"
        "## Description\n"
        "Enjoy 32 hours total playtime on a full charge.\n"
    )
    spec = {"brand": "BrandX", "battery": {"total_with_case_hours": 8}}
    parsed = listing_parser.parse(md)
    findings = deterministic_validator.validate(parsed, spec, "FC-1")

    bat_f = [
        f for f in findings
        if f["category"] == FindingCategory.spec_mismatch
        and any(e.get("path") == "battery.total_with_case_hours" for e in f["evidence"])
    ]
    assert len(bat_f) == 1
    assert "10 hours" in bat_f[0]["explanation"]
    assert "1.5 hours" not in bat_f[0]["explanation"]

    inc_f = [f for f in findings if f["category"] == FindingCategory.internal_inconsistency]
    assert any(
        "40H" in f["listing_location"]["quote"] or "40h" in f["listing_location"]["quote"].lower()
        for f in inc_f
    )


def test_boolean_false_filler_words_and_coordinated_split():
    md = (
        "# BrandX Cleaner\n\n"
        "## About this item\n"
        "- Includes wet mopping tank for hard floors.\n"
        "- Built-in FM radio and USB music playback.\n"
    )
    spec = {
        "brand": "BrandX",
        "features": {"mop_feature": False, "fm_radio": False, "usb_playback": False},
    }
    parsed = listing_parser.parse(md)
    findings = deterministic_validator.validate(parsed, spec, "BF-1")
    unsup = [f for f in findings if f["category"] == FindingCategory.unsupported_claim]
    paths = {e["path"] for f in unsup for e in f["evidence"]}
    assert "features.mop_feature" in paths
    assert "features.fm_radio" in paths
    assert "features.usb_playback" in paths

    fm_q = next(f["listing_location"]["quote"] for f in unsup if any(e["path"] == "features.fm_radio" for e in f["evidence"]))
    usb_q = next(f["listing_location"]["quote"] for f in unsup if any(e["path"] == "features.usb_playback" for e in f["evidence"]))
    assert fm_q != usb_q
    assert "USB" not in fm_q
    assert "FM" not in usb_q


def test_battery_cycles_and_postprocess_category_override():
    from app.agents.qc_agent import qc_agent

    md = "# BrandX Power\n\n## About this item\n- Rated for 1000 charge cycles.\n"
    spec = {"brand": "BrandX", "battery_cycles": 500}
    parsed = listing_parser.parse(md)
    findings = deterministic_validator.validate(parsed, spec, "BC-1")
    assert any(
        f["category"] == FindingCategory.spec_mismatch
        and any(e.get("path") == "battery_cycles" for e in f["evidence"])
        for f in findings
    )

    llm_cycles = FindingCreate(
        finding_id="T-F-0001",
        listing_id="T",
        category=FindingCategory.unsupported_claim,
        severity=FindingSeverity.minor,
        listing_location=ListingLocation(section="about_this_item", quote="1000 charge cycles"),
        evidence=[Evidence(source=EvidenceSource.spec_sheet, path="battery_cycles", value=500, verified=True)],
        explanation="Listing claims 1000 charge cycles but spec says 500.",
        suggested_fix="Update to 500.",
        confidence_score=0.6,
        detected_by="llm",
    )
    out = qc_agent._postprocess_llm_findings([llm_cycles], spec)
    assert out[0].category == FindingCategory.spec_mismatch
    assert out[0].confidence_score == 0.90


def test_cached_ai_client_replays_by_prompt_hash(tmp_path):
    from app.agents.groq_client import CachedAIClient

    calls = []

    class CountingClient:
        last_usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        def chat(self, sys_p, usr_p, **kwargs):
            calls.append((sys_p, usr_p))
            return '{"findings": []}'

    cached = CachedAIClient(CountingClient(), tmp_path)
    r1 = cached.chat("sys", "user prompt 1")
    r2 = cached.chat("sys", "user prompt 1")
    assert r1 == '{"findings": []}'
    assert r2 == '{"findings": []}'
    assert len(calls) == 1


def _to_finding_create(proto: dict, fid: str) -> FindingCreate:
    return FindingCreate(
        finding_id=fid,
        listing_id=proto["listing_id"],
        category=proto["category"],
        severity=proto["severity"],
        listing_location=ListingLocation(**proto["listing_location"]),
        evidence=[Evidence(**e) for e in proto["evidence"]],
        explanation=proto["explanation"],
        suggested_fix=proto["suggested_fix"],
        confidence_score=proto["confidence_score"],
        detected_by=proto["detected_by"],
    )


def test_p1_missing_brand_prefix_verified_word_bounded_and_minor():
    title = (
        "Insulated Stainless Steel Lunch Box with 3 Compartments, "
        "Leakproof Silicone Seal and Cutlery Set for School and Office"
    )
    assert len(title) > 100
    md = f"# {title}\n\n## Warranty\n1 year\n\n## In the box\n- Box\n\n## Country of Origin\nIndia\n"
    spec = {"brand": "AcmeHome", "warranty": "1 year", "in_the_box": ["Box"], "country_of_origin": "India"}
    parsed = listing_parser.parse(md)
    p1 = [
        f for f in deterministic_validator.validate(parsed, spec, "P1-TEST-1")
        if any(e.get("policy_id") == "P1" for e in f["evidence"])
    ]
    assert len(p1) == 1
    assert p1[0]["severity"] == FindingSeverity.minor
    assert "AcmeHome" in p1[0]["explanation"]
    q = p1[0]["listing_location"]["quote"]
    assert len(q) <= 60
    assert q in parsed.title
    assert not q.endswith(("with", "and", "for", ",", "-"))
    vr = verification_service.verify_one(_to_finding_create(p1[0], "P1-1"), spec, md, parsed_listing=parsed)
    assert vr.is_verified is True


def test_p1_valid_brand_and_length_emits_no_p1_finding():
    title = "AcmeHome Insulated Stainless Steel Lunch Box 3 Compartments"
    md = f"# {title}\n\n## Warranty\n1 year\n\n## In the box\n- Box\n\n## Country of Origin\nIndia\n"
    spec = {"brand": "AcmeHome", "warranty": "1 year", "in_the_box": ["Box"], "country_of_origin": "India"}
    parsed = listing_parser.parse(md)
    p1 = [
        f for f in deterministic_validator.validate(parsed, spec, "P1-TEST-2")
        if any(e.get("policy_id") == "P1" for e in f["evidence"])
    ]
    assert p1 == []


def test_p1_over_max_chars_with_brand_emits_only_length_verified_minor():
    title = (
        "AcmeHome Insulated Stainless Steel Lunch Box Set with 3 Compartments, "
        "Leakproof Silicone Seal, Microwave Safe Inner Tray and Carrying Bag for Daily Travel Use"
    )
    assert len(title) > 150
    md = f"# {title}\n\n## Warranty\n1 year\n\n## In the box\n- Box\n\n## Country of Origin\nIndia\n"
    spec = {"brand": "AcmeHome", "warranty": "1 year", "in_the_box": ["Box"], "country_of_origin": "India"}
    parsed = listing_parser.parse(md)
    p1 = [
        f for f in deterministic_validator.validate(parsed, spec, "P1-TEST-3")
        if any(e.get("policy_id") == "P1" for e in f["evidence"])
    ]
    assert len(p1) == 1
    assert p1[0]["severity"] == FindingSeverity.minor
    assert "exceeding the maximum" in p1[0]["explanation"]
    q = p1[0]["listing_location"]["quote"]
    assert len(q) <= 60
    assert q in parsed.title
    vr = verification_service.verify_one(_to_finding_create(p1[0], "P1-2"), spec, md, parsed_listing=parsed)
    assert vr.is_verified is True


def test_policy_as_data_p10_and_new_prohibited_phrase(tmp_path, monkeypatch):
    import shutil
    from app.agents.qc_agent import qc_agent
    from app.services.retrieval_service import get_all_policies, get_policy_by_id

    pol_dir = tmp_path / "policies"
    pol_dir.mkdir(parents=True)
    shutil.copy(settings.CONTENT_POLICY_PATH, pol_dir / "content_policy.md")
    shutil.copy(settings.LISTING_RULES_PATH, pol_dir / "listing_rules.yaml")

    # Append P10 to temp content_policy.md and a new phrase + policy mapping to temp listing_rules.yaml
    with (pol_dir / "content_policy.md").open("a", encoding="utf-8") as f:
        f.write("\n---\n\n**P10 — Prohibited Environmental Claims**\n\n- Do not claim \"100% biodegradable\" without certification.\n")
    with (pol_dir / "listing_rules.yaml").open("a", encoding="utf-8") as f:
        f.write("\nprohibited_policy_map:\n  greenwashing: P10\n")
    yaml_text = (pol_dir / "listing_rules.yaml").read_text(encoding="utf-8")
    yaml_text = yaml_text.replace(
        "  scarcity:",
        "  greenwashing:\n    - 100% biodegradable\n\n  scarcity:",
    )
    (pol_dir / "listing_rules.yaml").write_text(yaml_text, encoding="utf-8")

    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    invalidate_policy_cache()
    try:
        all_ids = [p["policy_id"] for p in get_all_policies(exclude_ids={"P1"})]
        assert "P10" in all_ids
        assert get_policy_by_id("P10") is not None

        md = (
            "# AcmeHome Eco Bottle\n\n"
            "## About this item\n"
            "- Made from 100% biodegradable polymer.\n\n"
            "## Warranty\n1 year\n\n## In the box\n- Bottle\n\n## Country of Origin\nIndia\n"
        )
        spec = {"brand": "AcmeHome", "warranty": "1 year", "in_the_box": ["Bottle"], "country_of_origin": "India"}
        parsed = listing_parser.parse(md)
        findings = deterministic_validator.validate(parsed, spec, "P10-1")
        p10_hits = [f for f in findings if any(e.get("policy_id") == "P10" for e in f["evidence"])]
        assert len(p10_hits) == 1
        assert p10_hits[0]["listing_location"]["quote"] == "100% biodegradable"

        # Also verify QCAgent prompt dynamically includes P10 without hardcoded range(2, 10)
        captured_prompts = []

        class PromptCaptureClient:
            last_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
            def chat(self, sys_p, usr_p, **kwargs):
                captured_prompts.append(usr_p)
                return '{"findings": []}'

        monkeypatch.setattr("app.agents.qc_agent.get_ai_client", lambda: PromptCaptureClient())
        qc_agent.run(parsed, spec, "P10-1")
        assert captured_prompts and "P10" in captured_prompts[0]
    finally:
        invalidate_policy_cache()


def test_bounded_tool_calling_loop_executes_tools_and_fallback(monkeypatch):
    from types import SimpleNamespace
    from app.agents.groq_client import GroqClient
    from app.agents.qc_agent import qc_agent

    monkeypatch.setattr("app.core.config.settings.GROQ_API_KEY", "test-key")
    step_calls = []

    class FakeToolCompletions:
        def create(self, **kwargs):
            step_calls.append(kwargs)
            if len(step_calls) == 1:
                tc = SimpleNamespace(
                    id="call_1",
                    function=SimpleNamespace(name="get_spec_field", arguments='{"path": "compatibility.alexa"}'),
                )
                return SimpleNamespace(
                    choices=[SimpleNamespace(finish_reason="tool_calls", message=SimpleNamespace(content="", tool_calls=[tc]))],
                    usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20, total_tokens=120, completion_tokens_details=None),
                )
            if len(step_calls) == 2:
                tc2 = SimpleNamespace(
                    id="call_2",
                    function=SimpleNamespace(name="search_policy", arguments='{"query": "P9"}'),
                )
                return SimpleNamespace(
                    choices=[SimpleNamespace(finish_reason="tool_calls", message=SimpleNamespace(content="", tool_calls=[tc2]))],
                    usage=SimpleNamespace(prompt_tokens=120, completion_tokens=20, total_tokens=140, completion_tokens_details=None),
                )
            return SimpleNamespace(
                choices=[SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(content='{"findings": []}', tool_calls=None),
                )],
                usage=SimpleNamespace(prompt_tokens=150, completion_tokens=15, total_tokens=165, completion_tokens_details=None),
            )

    gc = GroqClient()
    gc._client = SimpleNamespace(chat=SimpleNamespace(completions=FakeToolCompletions()))
    monkeypatch.setattr("app.agents.qc_agent.get_ai_client", lambda: gc)

    md = "# AcmeHome Speaker\n\n## Warranty\n1 year\n\n## In the box\n- Speaker\n\n## Country of Origin\nIndia\n"
    spec = {"brand": "AcmeHome", "compatibility": {"alexa": False}, "warranty": "1 year", "in_the_box": ["Speaker"], "country_of_origin": "India"}
    parsed = listing_parser.parse(md)
    qc_agent.run(parsed, spec, "TOOL-1")

    assert len(step_calls) == 3
    assert [t["tool"] for t in qc_agent.last_tool_trace] == ["get_spec_field", "search_policy"]
    assert qc_agent.last_usage["total_tokens"] == 425


def test_fabricated_findings_caught_by_full_vs_missed_by_no_verify(monkeypatch):
    from app.agents.qc_agent import qc_agent
    from app.services.routing_service import calculate_listing_status

    fabricated_json = json.dumps({
        "findings": [
            {
                "category": "spec_mismatch",
                "severity": "major",
                "section": "about_this_item",
                "quote": "Completely fabricated quote not in listing",
                "spec_path": "brand",
                "explanation": "Fake quote",
                "suggested_fix": "Fix",
                "confidence_score": 0.95,
            },
            {
                "category": "unsupported_claim",
                "severity": "major",
                "section": "about_this_item",
                "quote": "Stainless steel body",
                "evidence": [{"source": "spec_sheet", "path": "brand", "value": "WrongBrand", "verified": True}],
                "explanation": "Fake spec value",
                "suggested_fix": "Fix",
                "confidence_score": 0.95,
            },
            {
                "category": "policy_violation",
                "severity": "major",
                "section": "about_this_item",
                "quote": "Stainless steel body",
                "policy_id": "P999",
                "explanation": "Nonexistent policy ID",
                "suggested_fix": "Fix",
                "confidence_score": 0.95,
            },
        ]
    })

    class FabricatingClient:
        last_usage = {"prompt_tokens": 50, "completion_tokens": 50, "total_tokens": 100}
        def chat(self, *args, **kwargs):
            return fabricated_json

    monkeypatch.setattr("app.agents.qc_agent.get_ai_client", lambda: FabricatingClient())

    md = (
        "# AcmeHome Bottle\n\n## About this item\n- Stainless steel body.\n\n"
        "## Warranty\n1 year\n\n## In the box\n- Bottle\n\n## Country of Origin\nIndia\n"
    )
    spec = {"brand": "AcmeHome", "warranty": "1 year", "in_the_box": ["Bottle"], "country_of_origin": "India"}
    parsed = listing_parser.parse(md)

    # Full mode (enable_repair=True, skip_verification=False): drops fabricated quote & nonexistent policy, fixes spec value
    full_findings = qc_agent.run(parsed, spec, "FAB-1", enable_repair=True, skip_verification=False)
    assert not any(f.listing_location.quote == "Completely fabricated quote not in listing" for f in full_findings)
    assert not any(any(e.policy_id == "P999" for e in f.evidence) for f in full_findings)
    assert not any(any(e.value == "WrongBrand" for e in f.evidence) for f in full_findings)

    # no_verify mode: skips snapping/dropping, verification_service, and routing gates -> all 3 pass through
    noverify_findings = qc_agent.run(parsed, spec, "FAB-1", enable_repair=False, skip_verification=True)
    assert any(f.listing_location.quote == "Completely fabricated quote not in listing" for f in noverify_findings)
    assert any(any(e.value == "WrongBrand" for e in f.evidence) for f in noverify_findings)
    assert any(any(e.policy_id == "P999" for e in f.evidence) for f in noverify_findings)

    # Verification service catches all 3 when audited externally
    vrs = verification_service.verify_findings(noverify_findings, spec, md, parsed_listing=parsed)
    assert any(not vr.is_verified for vr in vrs)
    assert calculate_listing_status(vrs) != "ready_to_publish"


def test_blank_and_placeholder_groq_key_falls_back_to_mock(client, monkeypatch):
    from app.agents.groq_client import MockAIClient, get_ai_client

    monkeypatch.setattr(settings, "MOCK_AI", False)
    for bad_key in ("", "   ", "your_groq_api_key_here", "YOUR_KEY"):
        monkeypatch.setattr(settings, "GROQ_API_KEY", bad_key)
        assert settings.EFFECTIVE_MOCK_AI is True
        assert isinstance(get_ai_client(), MockAIClient)
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["mock_ai"] is True

    monkeypatch.setattr(settings, "GROQ_API_KEY", "gsk_real_looking_key_123")
    assert settings.EFFECTIVE_MOCK_AI is False


def test_policy_mtime_cache_reloads_without_restart(tmp_path, monkeypatch):
    import os
    import shutil
    from app.services.retrieval_service import get_prohibited_claims

    pol_dir = tmp_path / "policies"
    pol_dir.mkdir(parents=True)
    shutil.copy(settings.CONTENT_POLICY_PATH, pol_dir / "content_policy.md")
    shutil.copy(settings.LISTING_RULES_PATH, pol_dir / "listing_rules.yaml")

    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    assert "zero-defect magic" not in get_prohibited_claims().get("superlatives", [])

    # Edit file and bump mtime without calling invalidate_policy_cache()
    rules_path = pol_dir / "listing_rules.yaml"
    txt = rules_path.read_text(encoding="utf-8").replace("    - best\n", "    - best\n    - zero-defect magic\n")
    rules_path.write_text(txt, encoding="utf-8")
    st = rules_path.stat()
    os.utime(rules_path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))

    assert "zero-defect magic" in get_prohibited_claims().get("superlatives", [])
