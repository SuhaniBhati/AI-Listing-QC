"""Deterministic (rule-based) validation service.

All checks that can be computed reliably in Python are done here,
without calling the LLM. Purely driven by spec_sheet, content_policy.md,
and listing_rules.yaml — no product-specific strings.
"""

from __future__ import annotations

import difflib
import math
import re
from typing import Any, Callable

from app.schemas.finding import (
    EvidenceSource,
    FindingCategory,
    FindingSeverity,
)
from app.services.parser_service import ParsedListing
from app.services.retrieval_service import (
    get_listing_rules,
    get_policy_by_id,
    get_prohibited_claims,
    get_spec_field,
)
from app.utils.text_utils import strip_markdown_inline

ProtoFinding = dict[str, Any]

SECTION_ORDER = [
    "title",
    "price",
    "about_this_item",
    "description",
    "in_the_box",
    "technical_details",
    "specifications",
    "warranty",
    "country_of_origin",
]


def _policy_ev(policy_id: str) -> dict[str, Any]:
    """Build a verified content_policy evidence dict from content_policy.md."""
    info = get_policy_by_id(policy_id)
    if info:
        return {
            "source": EvidenceSource.content_policy,
            "policy_id": info["policy_id"],
            "policy_text": info["policy_text"],
            "verified": True,
        }
    return {
        "source": EvidenceSource.content_policy,
        "policy_id": policy_id,
        "policy_text": None,
        "verified": False,
    }


def _ordered_sections(listing: ParsedListing) -> list[tuple[str, str]]:
    """Return (section_name, clean_text) pairs in canonical section order."""
    seen = set()
    ordered: list[tuple[str, str]] = []
    for name in SECTION_ORDER:
        if name in listing.sections:
            ordered.append((name, listing.sections[name].content))
            seen.add(name)
    for name, sec in listing.sections.items():
        if name not in seen:
            ordered.append((name, sec.content))
    return ordered


class DeterministicValidator:
    """Runs all rule-based checks and returns a list of proto-findings."""

    def validate(
        self,
        parsed_listing: ParsedListing,
        spec_sheet: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        rules = get_listing_rules()
        findings: list[ProtoFinding] = []

        findings.extend(self._check_title(parsed_listing, spec_sheet, rules, listing_id))
        findings.extend(self._check_price_discount(parsed_listing, spec_sheet, rules, listing_id))
        findings.extend(self._check_required_fields(parsed_listing, spec_sheet, rules, listing_id))
        findings.extend(self._check_in_the_box_diff(parsed_listing, spec_sheet, listing_id))
        findings.extend(self._check_prohibited_claims(parsed_listing, listing_id))
        findings.extend(self._check_waterproof_claim(parsed_listing, spec_sheet, rules, listing_id))
        findings.extend(self._check_anc_claim(parsed_listing, spec_sheet, rules, listing_id))
        findings.extend(self._check_numeric_registry(parsed_listing, spec_sheet, listing_id))
        findings.extend(self._check_boolean_false_flags(parsed_listing, spec_sheet, listing_id))
        findings.extend(self._check_internal_contradictions(parsed_listing, listing_id))

        return findings

    def _check_internal_contradictions(
        self,
        parsed_listing: ParsedListing,
        listing_id: str,
    ) -> list[ProtoFinding]:
        """Emit internal_inconsistency findings directly from cross-section numeric/IP contradictions."""
        candidates = self.find_internal_contradiction_candidates(parsed_listing)
        findings: list[ProtoFinding] = []
        for c in candidates:
            findings.append(self._make_finding(
                listing_id=listing_id,
                category=FindingCategory.internal_inconsistency,
                severity=FindingSeverity.major,
                location={"section": c["section"], "quote": c["quote"]},
                evidence=[{
                    "source": EvidenceSource.listing,
                    "path": c["target_section"],
                    "value": c["target_quote"],
                    "verified": True,
                }],
                explanation=(
                    f"Section '{c['section']}' states '{c['quote']}', which contradicts "
                    f"section '{c['target_section']}' ('{c['target_quote']}')."
                ),
                suggested_fix=f"Align '{c['quote']}' in '{c['section']}' with '{c['target_quote']}' in '{c['target_section']}'.",
                confidence_score=0.85,
                detected_by="rule",
            ))
        return findings

    def _check_boolean_false_flags(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        """Scan every boolean-false leaf in spec_sheet and flag co-occurring listing claims."""
        findings: list[ProtoFinding] = []
        false_leaves = _collect_false_leaves(spec)
        sections = _ordered_sections(listing)
        container_prefixes = {"features", "compatibility", "connectivity", "battery", "graphics", "ports", "input"}
        filler_key_words = {
            "feature", "support", "supported", "enabled", "mode",
            "function", "built", "in", "has", "type",
        }
        negation_re = re.compile(r"\b(?:no|not|without|non[-\s])\s+", re.IGNORECASE)

        for path, _ in false_leaves:
            # Skip ANC (handled by P5 policy check)
            if path in ("noise_cancellation.anc",):
                continue

            parts = [p for p in path.split(".") if p not in container_prefixes]
            if not parts:
                parts = path.split(".")[-1:]
            raw_words = [
                w for p in parts for w in p.split("_")
                if len(w) >= 2 and w.lower() not in filler_key_words
            ]
            if not raw_words:
                raw_words = [w for p in parts for w in p.split("_") if len(w) >= 2]
            if not raw_words:
                continue

            # Build stemmed regex per keyword (e.g. charge -> charg(?:e|ing), mop -> mop(?:s|ping|ped)?)
            word_patterns = [_stem_word_pattern(w) for w in raw_words]

            matched = False
            for sec_name, sec_text in sections:
                if sec_name in ("in_the_box", "warranty", "country_of_origin"):
                    continue
                for line in sec_text.split("\n"):
                    clean_line = strip_markdown_inline(line).strip().lstrip("-*• ").strip()
                    if not clean_line:
                        continue
                    for sent in re.split(r"(?<=[.!?])\s+|\s+\|\s+", clean_line):
                        sent_s = sent.strip()
                        if not sent_s:
                            continue
                        matches = [wp.search(sent_s) for wp in word_patterns]
                        if all(m is not None for m in matches):
                            # Check for negation immediately before first matched word
                            min_start = min(m.start() for m in matches if m is not None)
                            max_end = max(m.end() for m in matches if m is not None)
                            prefix_win = sent_s[max(0, min_start - 20):min_start]
                            if negation_re.search(prefix_win):
                                continue
                            # Extract smallest word-bounded phrase containing the matched words
                            quote = _extract_clause_around(sent_s, min_start, max_end, max_len=60)
                            # Split coordinated "X and Y" claims so each false feature gets its own quote
                            if re.search(r"\s+and\s+", quote, re.IGNORECASE):
                                sub_parts = [sp.strip() for sp in re.split(r"\s+and\s+", quote, flags=re.IGNORECASE) if sp.strip()]
                                matching_subs = [sp for sp in sub_parts if all(wp.search(sp) for wp in word_patterns)]
                                if matching_subs:
                                    quote = matching_subs[0]
                            findings.append(self._make_finding(
                                listing_id=listing_id,
                                category=FindingCategory.unsupported_claim,
                                severity=FindingSeverity.major,
                                location={"section": sec_name, "quote": quote},
                                evidence=[{
                                    "source": EvidenceSource.spec_sheet,
                                    "path": path,
                                    "value": False,
                                    "verified": True,
                                }],
                                explanation=f"Listing claims '{quote}', but spec sheet '{path}' is false.",
                                suggested_fix=f"Remove the unsupported '{quote}' claim.",
                                confidence_score=0.75,
                                detected_by="rule",
                            ))
                            matched = True
                            break
                    if matched:
                        break
                if matched:
                    break

        return findings

    def find_internal_contradiction_candidates(
        self,
        parsed_listing: ParsedListing,
    ) -> list[dict[str, Any]]:
        """Collect attribute values across sections and return pairs that disagree."""
        sections = _ordered_sections(parsed_listing)
        attr_patterns: list[dict[str, Any]] = [
            {
                "attr": "warranty_years",
                "patterns": [r"\b(\d+(?:\.\d+)?)[-\s]+(year|yr|month|mo)s?\b(?:\s*(?:\w+\s+){0,2}warranty)?"],
                "extract": _parse_duration_match_years,
                "tol": 0.05,
                "context_filter": lambda sec, clean_sec, start, end: (
                    sec == "warranty" or "warranty" in clean_sec[max(0, start - 60):min(len(clean_sec), end + 40)].lower()
                ),
            },
            {
                "attr": "ip_rating",
                "patterns": [r"\b(ipx?\d+)\b(?:\s*waterproof|\s*water[- ]resistant)?"],
                "extract": lambda m: float(re.search(r"(\d+)", m.group(1)).group(1)),
                "tol": 0.1,
                "context_filter": None,
            },
            {
                "attr": "battery_total_hours",
                "patterns": [
                    r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\s*(?:of\s*)?(?:total\s*)?(?:playtime|playback|battery(?:\s*life)?|continuous\s*playback)",
                    r"\b(\d+(?:\.\d+)?)\s*h\b(?:\s+playtime)?",
                    r"battery\s*\(total\)\s*\|\s*(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)",
                ],
                "extract": lambda m: float(m.group(1)),
                "tol": 0.1,
                "context_filter": lambda sec, clean_sec, start, end: not _is_fast_or_single_charge_context(clean_sec, start, end),
            },
            {
                "attr": "battery_life_days",
                "patterns": [r"\b(\d+(?:\.\d+)?)[-\s]+days?\b(?:\s*battery)?"],
                "extract": lambda m: float(m.group(1)),
                "tol": 0.1,
                "context_filter": None,
            },
            {
                "attr": "case_capacity_mah",
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*mah\b"],
                "extract": lambda m: float(m.group(1)),
                "tol": 1.0,
                "context_filter": None,
            },
            {
                "attr": "max_output_watts",
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*w\b(?:\s*(?:super\s*)?(?:fast\s*charging|output|power|power delivery))?"],
                "extract": lambda m: float(m.group(1)),
                "tol": 0.5,
                "context_filter": lambda sec, clean_sec, start, end: (
                    "adapter" not in clean_sec[max(0, start - 60):min(len(clean_sec), end + 40)].lower()
                ),
            },
        ]

        candidates: list[dict[str, Any]] = []
        for rule in attr_patterns:
            occurrences: list[tuple[str, str, float]] = []
            for sec_name, sec_text in sections:
                clean_sec = strip_markdown_inline(sec_text)
                for pat in rule["patterns"]:
                    for m in re.finditer(pat, clean_sec, re.IGNORECASE):
                        if rule["context_filter"] and not rule["context_filter"](sec_name, clean_sec, m.start(), m.end()):
                            continue
                        val = rule["extract"](m)
                        if val is not None:
                            occurrences.append((sec_name, m.group(0).strip(), val))
                            break
            if len(occurrences) >= 2:
                first_sec, first_q, first_v = occurrences[0]
                for sec_b, q_b, v_b in occurrences[1:]:
                    if sec_b != first_sec and abs(v_b - first_v) > rule["tol"]:
                        candidates.append({
                            "attr": rule["attr"],
                            "section": first_sec,
                            "quote": first_q,
                            "target_section": sec_b,
                            "target_quote": q_b,
                        })
                        break
        return candidates

    # ------------------------------------------------------------------
    # Title (P1)
    # ------------------------------------------------------------------

    def _check_title(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        rules: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        findings: list[ProtoFinding] = []
        title_rules = rules.get("title", {})
        max_chars = title_rules.get("max_chars", 150)
        must_start_with_brand = title_rules.get("must_start_with_brand", True)
        title = listing.title
        title_quote = _title_prefix_quote(title)

        if len(title) > max_chars:
            findings.append(self._make_finding(
                listing_id=listing_id,
                category=FindingCategory.policy_violation,
                severity=FindingSeverity.minor,
                location={"section": "title", "quote": title_quote},
                evidence=[
                    _policy_ev("P1"),
                    {
                        "source": EvidenceSource.listing_rules,
                        "path": "title.max_chars",
                        "value": max_chars,
                        "verified": True,
                    },
                ],
                explanation=f"Title has {len(title)} characters, exceeding the maximum of {max_chars}.",
                suggested_fix=f"Shorten the title to {max_chars} characters or fewer.",
                confidence_score=1.0,
                detected_by="rule",
            ))

        if must_start_with_brand:
            brand_field = get_spec_field(spec, "brand")
            brand = brand_field["value"]
            if brand and title and not title.lower().startswith(str(brand).lower()):
                findings.append(self._make_finding(
                    listing_id=listing_id,
                    category=FindingCategory.policy_violation,
                    severity=FindingSeverity.minor,
                    location={"section": "title", "quote": title_quote},
                    evidence=[
                        _policy_ev("P1"),
                        {
                            "source": EvidenceSource.spec_sheet,
                            "path": "brand",
                            "value": brand,
                            "verified": True,
                        },
                    ],
                    explanation=f"Title does not start with the brand name '{brand}'.",
                    suggested_fix=f"Begin the title with '{brand}'.",
                    confidence_score=1.0,
                    detected_by="rule",
                ))

        return findings

    # ------------------------------------------------------------------
    # Price & Discount (P7) -> price_numbers
    # ------------------------------------------------------------------

    def _check_price_discount(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        rules: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        findings: list[ProtoFinding] = []
        price_rules = rules.get("price", {})
        rounding = price_rules.get("rounding", "floor")

        mrp_field = get_spec_field(spec, "pricing.mrp")
        sell_field = get_spec_field(spec, "pricing.selling_price")

        mrp = mrp_field["value"]
        selling_price = sell_field["value"]

        if mrp is None:
            mrp = listing.price_info.get("mrp")
        if selling_price is None:
            selling_price = listing.price_info.get("selling_price")

        claimed_pct = listing.price_info.get("claimed_discount_pct")

        if mrp and selling_price and claimed_pct is not None:
            raw_discount = (mrp - selling_price) / mrp * 100
            if rounding == "floor":
                actual_pct = math.floor(raw_discount)
            elif rounding == "ceil":
                actual_pct = math.ceil(raw_discount)
            else:
                actual_pct = round(raw_discount)

            min_overstatement = float(price_rules.get("max_discount_overstatement_pct", 1))
            if abs(claimed_pct - actual_pct) >= min_overstatement:
                # Grab exact quote from price section if possible
                price_text = strip_markdown_inline(listing.get_section_text("price") or listing.raw_content)
                m_quote = re.search(r"\b\d+(?:\.\d+)?\s*%\s*off\b", price_text, re.IGNORECASE)
                quote = m_quote.group(0) if m_quote else f"{int(claimed_pct)}% off"
                sec = "price" if listing.get_section_text("price") else "title"

                findings.append(self._make_finding(
                    listing_id=listing_id,
                    category=FindingCategory.price_numbers,
                    severity=FindingSeverity.major,
                    location={"section": sec, "quote": quote},
                    evidence=[
                        {
                            "source": EvidenceSource.spec_sheet,
                            "path": "pricing.mrp",
                            "value": mrp,
                            "verified": mrp_field["verified"],
                        },
                        {
                            "source": EvidenceSource.spec_sheet,
                            "path": "pricing.selling_price",
                            "value": selling_price,
                            "verified": sell_field["verified"],
                        },
                        _policy_ev("P7"),
                    ],
                    explanation=(
                        f"Listing claims {int(claimed_pct)}% discount, but the {rounding}-rounded "
                        f"discount from MRP ₹{mrp:,.0f} to ₹{selling_price:,.0f} is {actual_pct}%."
                    ),
                    suggested_fix=f"Replace '{quote}' with '{actual_pct}% off'.",
                    confidence_score=1.0,
                    detected_by="rule",
                ))

        return findings

    # ------------------------------------------------------------------
    # Required Fields (P8) -> missing_info
    # ------------------------------------------------------------------

    def _check_required_fields(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        rules: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        findings: list[ProtoFinding] = []
        required = rules.get("required_fields", ["warranty", "in_the_box", "country_of_origin"])
        field_map = {
            "warranty": ["warranty"],
            "in_the_box": ["in_the_box", "box_contents"],
            "country_of_origin": ["country_of_origin"],
        }

        for field_key in required:
            section_keys = field_map.get(field_key, [field_key])
            has_section = any(
                key in listing.sections and listing.sections[key].content.strip()
                for key in section_keys
            )
            # Also check inside specifications table or raw content for country_of_origin / warranty
            if not has_section and field_key == "country_of_origin":
                if re.search(r"\bcountry\s+of\s+origin\b", listing.raw_content, re.IGNORECASE):
                    has_section = True
            if not has_section and field_key == "warranty":
                spec_sec = listing.get_section_text("specifications")
                if spec_sec and re.search(r"\bwarranty\b", spec_sec, re.IGNORECASE):
                    has_section = True

            if not has_section:
                spec_val_field = get_spec_field(spec, field_key)
                evidence = [_policy_ev("P8")]
                if spec_val_field["verified"]:
                    evidence.append({
                        "source": EvidenceSource.spec_sheet,
                        "path": field_key,
                        "value": spec_val_field["value"],
                        "verified": True,
                    })
                findings.append(self._make_finding(
                    listing_id=listing_id,
                    category=FindingCategory.missing_info,
                    severity=FindingSeverity.major,
                    location={"section": field_key, "quote": ""},
                    evidence=evidence,
                    explanation=f"Required field '{field_key}' is missing from the listing.",
                    suggested_fix=f"Add a '{field_key.replace('_', ' ').title()}' section to the listing.",
                    confidence_score=1.0,
                    detected_by="rule",
                ))

        return findings

    # ------------------------------------------------------------------
    # In-the-Box List Diff (P8 missing_info / P9 unsupported_claim)
    # ------------------------------------------------------------------

    def _check_in_the_box_diff(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        findings: list[ProtoFinding] = []
        box_field = get_spec_field(spec, "in_the_box")
        if not box_field["verified"] or not isinstance(box_field["value"], list):
            return findings

        box_text = listing.get_section_text("in_the_box")
        if not box_text:
            return findings


        spec_items = [str(item).strip() for item in box_field["value"] if str(item).strip()]
        listing_items = [
            re.sub(r"^[-*•]\s+", "", ln.strip()).strip()
            for ln in box_text.split("\n")
            if re.match(r"^[-*•]\s+.+", ln.strip())
        ]
        if not listing_items:
            listing_items = [ln.strip() for ln in box_text.split("\n") if ln.strip()]

        matched_listing_indices: set[int] = set()
        missing_spec_items: list[str] = []

        for spec_item in spec_items:
            matched_idx = _find_best_item_match(spec_item, listing_items)
            if matched_idx is not None:
                matched_listing_indices.add(matched_idx)
            else:
                missing_spec_items.append(spec_item)

        if missing_spec_items:
            items_str = ", ".join(f"'{m}'" for m in missing_spec_items)
            findings.append(self._make_finding(
                listing_id=listing_id,
                category=FindingCategory.missing_info,
                severity=FindingSeverity.minor,
                location={"section": "in_the_box", "quote": ""},
                evidence=[
                    {
                        "source": EvidenceSource.spec_sheet,
                        "path": "in_the_box",
                        "value": box_field["value"],
                        "verified": True,
                    },
                    _policy_ev("P8"),
                ],
                explanation=f"Spec sheet 'in_the_box' includes item(s) missing from the listing's In the Box section: {items_str}.",
                suggested_fix=f"Add missing item(s) ({items_str}) to the In the Box section.",
                confidence_score=0.95,
                detected_by="rule",
            ))

        for idx, list_item in enumerate(listing_items):
            if idx in matched_listing_indices:
                continue
            if _find_best_item_match(list_item, spec_items) is not None:
                continue
            findings.append(self._make_finding(
                listing_id=listing_id,
                category=FindingCategory.unsupported_claim,
                severity=FindingSeverity.minor,
                location={"section": "in_the_box", "quote": list_item},
                evidence=[
                    {
                        "source": EvidenceSource.spec_sheet,
                        "path": "in_the_box",
                        "value": box_field["value"],
                        "verified": True,
                    },
                    _policy_ev("P9"),
                ],
                explanation=f"Listing's In the Box section includes '{list_item}', which is not listed in the spec sheet's in_the_box.",
                suggested_fix=f"Remove '{list_item}' from the In the Box section or confirm with the seller.",
                confidence_score=0.95,
                detected_by="rule",
            ))

        return findings

    # ------------------------------------------------------------------
    # Prohibited Claims (P2, P3, P6) -> policy_violation
    # ------------------------------------------------------------------

    def _check_prohibited_claims(
        self,
        listing: ParsedListing,
        listing_id: str,
    ) -> list[ProtoFinding]:
        findings: list[ProtoFinding] = []
        prohibited = get_prohibited_claims()

        severity_map = {
            "medical": FindingSeverity.critical,
            "superlatives": FindingSeverity.major,
            "scarcity": FindingSeverity.major,
        }
        rules = get_listing_rules()
        policy_map = {
            "superlatives": "P2",
            "medical": "P3",
            "scarcity": "P6",
            **{str(k): str(v) for k, v in (rules.get("prohibited_policy_map") or {}).items()},
        }

        sections = _ordered_sections(listing)
        seen_terms: set[str] = set()

        for category, terms in prohibited.items():
            sev = severity_map.get(category, FindingSeverity.minor)
            pid = policy_map.get(category, "P2")

            for term in terms:
                term_low = term.lower()
                if term_low in seen_terms:
                    continue

                pattern = re.compile(rf"\b{re.escape(term_low)}\b", re.IGNORECASE)
                for sec_name, sec_text in sections:
                    clean_sec = strip_markdown_inline(sec_text)
                    m = pattern.search(clean_sec)
                    if m:
                        seen_terms.add(term_low)
                        end_pos = m.end()
                        while end_pos < len(clean_sec) and clean_sec[end_pos].isalnum():
                            end_pos += 1
                        quote = clean_sec[m.start():end_pos].strip()
                        findings.append(self._make_finding(
                            listing_id=listing_id,
                            category=FindingCategory.policy_violation,
                            severity=sev,
                            location={"section": sec_name, "quote": quote},
                            evidence=[_policy_ev(pid)],
                            explanation=(
                                f"Listing contains prohibited {category} claim '{quote}' "
                                f"(matched rule term '{term}'), violating policy {pid}."
                            ),
                            suggested_fix=f"Remove or substantiate the claim '{quote}'.",
                            confidence_score=1.0,
                            detected_by="rule",
                        ))
                        break

        return findings

    # ------------------------------------------------------------------
    # Waterproof Claim (P4) -> policy_violation (critical)
    # ------------------------------------------------------------------

    def _check_waterproof_claim(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        rules: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        findings: list[ProtoFinding] = []
        min_ip = rules.get("claims", {}).get("waterproof_min_ip_rating", "IPX7")

        ip_field = get_spec_field(spec, "water_resistance")
        actual_ip = str(ip_field["value"] or "")
        if _ip_meets_minimum(actual_ip, min_ip):
            return findings

        for sec_name, sec_text in _ordered_sections(listing):
            clean_sec = strip_markdown_inline(sec_text)
            m = re.search(r"(?:ipx?\d+\s+)?waterproof\b", clean_sec, re.IGNORECASE)
            if m:
                quote = m.group(0).strip()
                findings.append(self._make_finding(
                    listing_id=listing_id,
                    category=FindingCategory.policy_violation,
                    severity=FindingSeverity.critical,
                    location={"section": sec_name, "quote": quote},
                    evidence=[
                        {
                            "source": EvidenceSource.spec_sheet,
                            "path": "water_resistance",
                            "value": actual_ip or "not specified",
                            "verified": ip_field["verified"],
                        },
                        _policy_ev("P4"),
                    ],
                    explanation=(
                        f"Listing uses '{quote}' but the spec sheet water resistance is "
                        f"'{actual_ip or 'not specified'}'. Policy P4 requires at least {min_ip} for 'waterproof'."
                    ),
                    suggested_fix=f"Replace '{quote}' with splash-resistant / water-resistant matching {actual_ip or 'the spec'}.",
                    confidence_score=1.0,
                    detected_by="rule",
                ))
                break

        return findings

    # ------------------------------------------------------------------
    # ANC Claim (P5) -> policy_violation (critical)
    # ------------------------------------------------------------------

    def _check_anc_claim(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        rules: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        findings: list[ProtoFinding] = []
        if not rules.get("claims", {}).get("anc_requires_spec_field", True):
            return findings

        anc_field = get_spec_field(spec, "noise_cancellation.anc")
        if anc_field["value"] is True:
            return findings

        for sec_name, sec_text in _ordered_sections(listing):
            clean_sec = strip_markdown_inline(sec_text)
            m = re.search(r"\b(?:active noise cancellation(?:\s*\(anc\))?|\banc\b)", clean_sec, re.IGNORECASE)
            if m:
                quote = m.group(0).strip()
                findings.append(self._make_finding(
                    listing_id=listing_id,
                    category=FindingCategory.policy_violation,
                    severity=FindingSeverity.critical,
                    location={"section": sec_name, "quote": quote},
                    evidence=[
                        {
                            "source": EvidenceSource.spec_sheet,
                            "path": "noise_cancellation.anc",
                            "value": anc_field["value"] if anc_field["verified"] else False,
                            "verified": anc_field["verified"],
                        },
                        _policy_ev("P5"),
                    ],
                    explanation=(
                        f"Listing claims '{quote}', but the spec sheet does not support ANC "
                        f"(value: {anc_field['value']}). Violates policy P5."
                    ),
                    suggested_fix="Remove the ANC claim and state only the noise reduction type supported by the spec sheet.",
                    confidence_score=1.0,
                    detected_by="rule",
                ))
                break

        return findings

    # ------------------------------------------------------------------
    # Generic Numeric Spec Registry -> spec_mismatch
    # ------------------------------------------------------------------

    def _check_numeric_registry(
        self,
        listing: ParsedListing,
        spec: dict[str, Any],
        listing_id: str,
    ) -> list[ProtoFinding]:
        """Generic table-driven numeric comparison across all sections."""
        findings: list[ProtoFinding] = []
        sections = _ordered_sections(listing)

        REGISTRY: list[dict[str, Any]] = [
            {
                "attr": "battery_total_hours",
                "spec_paths": ["battery.total_with_case_hours", "battery.playback_hours", "battery.life_hours"],
                "patterns": [
                    r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\s*(?:of\s*)?(?:total\s*)?(?:playtime|playback|battery(?:\s*life)?|continuous\s*playback)",
                    r"battery\s*\(total\)\s*\|\s*(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)",
                ],
                "unit": "hours",
                "tolerance": 0.1,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
                "context_filter": lambda sec_name, clean_sec, start, end: not _is_fast_or_single_charge_context(clean_sec, start, end),
            },
            {
                "attr": "battery_single_hours",
                "spec_paths": ["battery.per_earbud_hours", "battery.earbud_hours"],
                "patterns": [
                    r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\s*(?:on a single charge|per\s+\w+)",
                ],
                "unit": "hours",
                "tolerance": 0.1,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "driver_size_mm",
                "spec_paths": ["driver_size_mm"],
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*mm\s*(?:[\w\s]{0,30})?drivers?\b"],
                "unit": "mm",
                "tolerance": 0.1,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "weight_grams",
                "spec_paths": ["weight_grams", "weight_per_earbud_g"],
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*g(?:rams?)?\b(?:\s*(?:per\s+\w+|each))?"],
                "unit": "g",
                "tolerance": 0.1,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "bluetooth_range_m",
                "spec_paths": ["bluetooth.range_meters"],
                "patterns": [r"(?:up to|range(?:\s*of)?)\s*(\d+(?:\.\d+)?)\s*m(?:eters?)?\b"],
                "unit": "m",
                "tolerance": 0.1,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "bluetooth_version",
                "spec_paths": ["bluetooth.version", "bluetooth_version"],
                "patterns": [r"\bbluetooth\s*(?:v)?(\d+\.\d+)\b"],
                "unit": "",
                "tolerance": 0.05,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "warranty_years",
                "spec_paths": ["warranty.duration", "warranty"],
                "patterns": [r"\b(\d+(?:\.\d+)?)[-\s]+(year|yr|month|mo)s?\b(?:\s*(?:\w+\s+){0,2}warranty)?"],
                "unit": "years",
                "tolerance": 0.05,
                "extract_spec": _parse_duration_years,
                "extract_list": _parse_duration_match_years,
                "context_filter": lambda sec_name, full_match: (
                    sec_name == "warranty" or "warranty" in full_match.lower()
                ),
            },
            {
                "attr": "case_capacity_mah",
                "spec_paths": ["battery.case_capacity_mah", "battery.capacity_mah", "capacity_mah"],
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*mah\b"],
                "unit": "mAh",
                "tolerance": 1.0,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "battery_life_days",
                "spec_paths": ["battery.life_days"],
                "patterns": [r"\b(\d+(?:\.\d+)?)[-\s]+days?\b(?:\s*battery)?"],
                "unit": "days",
                "tolerance": 0.1,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "max_output_watts",
                "spec_paths": ["max_output_watts", "output_watts"],
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*w\b(?:\s*(?:super\s*)?(?:fast\s*charging|output|power))?"],
                "unit": "W",
                "tolerance": 0.5,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
                "context_filter": lambda sec_name, full_match: "adapter" not in full_match.lower(),
            },
            {
                "attr": "processor_boost_ghz",
                "spec_paths": ["processor.boost_ghz"],
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*ghz\b"],
                "unit": "GHz",
                "tolerance": 0.05,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "display_refresh_hz",
                "spec_paths": ["display.refresh_rate_hz"],
                "patterns": [r"\b(\d+(?:\.\d+)?)\s*hz\b"],
                "unit": "Hz",
                "tolerance": 1.0,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
            {
                "attr": "battery_cycles",
                "spec_paths": ["battery_cycles", "battery.cycles"],
                "patterns": [r"\b(\d+)\s*(?:charge\s*)?cycles\b"],
                "unit": "cycles",
                "tolerance": 0.1,
                "extract_spec": _extract_first_number,
                "extract_list": lambda m: float(m.group(1)),
            },
        ]

        for rule in REGISTRY:
            spec_field = None
            for sp in rule["spec_paths"]:
                cand = get_spec_field(spec, sp)
                if cand["verified"]:
                    spec_field = cand
                    break
            if not spec_field:
                continue

            spec_num = rule["extract_spec"](spec_field["value"])
            if spec_num is None:
                continue

            mismatches: list[tuple[str, str, float]] = []
            for sec_name, sec_text in sections:
                clean_sec = strip_markdown_inline(sec_text)
                for pat in rule["patterns"]:
                    for m in re.finditer(pat, clean_sec, re.IGNORECASE):
                        ctx_filter: Callable | None = rule.get("context_filter")
                        if ctx_filter:
                            if rule["attr"] == "battery_total_hours":
                                if not ctx_filter(sec_name, clean_sec, m.start(), m.end()):
                                    continue
                            else:
                                win_start = max(0, m.start() - 60)
                                win_end = min(len(clean_sec), m.end() + 40)
                                if not ctx_filter(sec_name, clean_sec[win_start:win_end]):
                                    continue

                        listed_num = rule["extract_list"](m)
                        if listed_num is None:
                            continue
                        if abs(listed_num - spec_num) > rule["tolerance"]:
                            end_pos = m.end()
                            while end_pos < len(clean_sec) and clean_sec[end_pos].isalnum():
                                end_pos += 1
                            quote = clean_sec[m.start():end_pos].strip()
                            mismatches.append((sec_name, quote, listed_num))

            if mismatches:
                first_sec, first_quote, first_val = mismatches[0]
                extra_locs = [f"{s} ('{q}')" for s, q, _ in mismatches[1:] if (s, q) != (first_sec, first_quote)]
                extra_note = f" Also appears in: {', '.join(extra_locs)}." if extra_locs else ""
                unit = rule["unit"]
                findings.append(self._make_finding(
                    listing_id=listing_id,
                    category=FindingCategory.spec_mismatch,
                    severity=FindingSeverity.major,
                    location={"section": first_sec, "quote": first_quote},
                    evidence=[{
                        "source": EvidenceSource.spec_sheet,
                        "path": spec_field["path"],
                        "value": spec_field["value"],
                        "verified": True,
                    }],
                    explanation=(
                        f"Listing claims '{first_quote}' ({first_val:g} {unit}). "
                        f"Spec sheet '{spec_field['path']}' specifies {spec_field['value']}.{extra_note}"
                    ).strip(),
                    suggested_fix=f"Update '{first_quote}' to match the spec value ({spec_field['value']}).",
                    confidence_score=0.98,
                    detected_by="rule",
                ))

        return findings

    @staticmethod
    def _make_finding(
        listing_id: str,
        category: FindingCategory,
        severity: FindingSeverity,
        location: dict,
        evidence: list[dict],
        explanation: str,
        suggested_fix: str,
        confidence_score: float,
        detected_by: str = "rule",
    ) -> ProtoFinding:
        return {
            "listing_id": listing_id,
            "category": category,
            "severity": severity,
            "listing_location": location,
            "evidence": evidence,
            "explanation": explanation,
            "suggested_fix": suggested_fix,
            "confidence_score": confidence_score,
            "detected_by": detected_by,
            "review_status": "pending",
        }


def _extract_first_number(val: Any) -> float | None:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    if isinstance(val, str):
        m = re.search(r"(\d+(?:\.\d+)?)", val.replace(",", ""))
        if m:
            return float(m.group(1))
    return None


def _parse_duration_years(val: Any) -> float | None:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    if isinstance(val, str):
        m = re.search(r"(\d+(?:\.\d+)?)\s*(year|yr|month|mo)s?", val, re.IGNORECASE)
        if m:
            num = float(m.group(1))
            unit = m.group(2).lower()
            return num / 12.0 if unit.startswith("mo") else num
    return None


def _parse_duration_match_years(m: re.Match) -> float | None:
    num = float(m.group(1))
    unit = m.group(2).lower()
    return num / 12.0 if unit.startswith("mo") else num


def _ip_meets_minimum(actual: str, minimum: str) -> bool:
    def _extract_ip_number(ip_str: str) -> int | None:
        m = re.search(r"ipx?(\d+)", ip_str, re.IGNORECASE)
        return int(m.group(1)) if m else None

    actual_n = _extract_ip_number(actual)
    min_n = _extract_ip_number(minimum)
    if actual_n is None or min_n is None:
        return False
    return actual_n >= min_n


def _title_prefix_quote(title: str, max_words: int = 6, max_chars: int = 60) -> str:
    """Return the first 4-6 whole words of title (<= max_chars), word-bounded with no trailing punctuation/conjunction."""
    words = list(re.finditer(r"\S+", title))
    if not words:
        return title.strip()[:max_chars]
    chosen = [w for w in words[:max_words] if w.end() <= max_chars]
    if not chosen:
        return _clean_phrase_ending(title[:max_chars]) or title[:max_chars].strip()
    raw_prefix = title[:chosen[-1].end()]
    cleaned = _clean_phrase_ending(raw_prefix)
    return cleaned or raw_prefix.strip()


def _clean_phrase_ending(phrase: str) -> str:
    """Strip trailing conjunctions/prepositions and unmatched trailing parentheses."""
    phrase = phrase.strip().strip(".,;:-—–| ")
    if phrase.count("(") > phrase.count(")"):
        phrase = phrase[:phrase.rfind("(")].strip()
    if phrase.endswith(")") and phrase.count(")") > phrase.count("("):
        phrase = phrase[:-1].strip()
    phrase = re.sub(
        r"\s+(?:and|or|for|with|of|to|in|on|at|by|from|a|an|the)\s*$",
        "",
        phrase,
        flags=re.IGNORECASE,
    )
    return phrase.strip().strip(".,;:-—–| ")


def _extract_clause_around(text: str, start: int, end: int, max_len: int = 60) -> str:
    """Extract the enclosing short phrase around a match, bounded by bullet/sentence/delimiters, <= max_len, word-bounded."""
    while start > 0 and text[start - 1].isalnum():
        start -= 1
    while end < len(text) and text[end].isalnum():
        end += 1

    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)

    # Trim bullet prefix if on that line
    line_raw = text[line_start:line_end]
    bullet_m = re.match(r"^\s*[-*•]\s+", line_raw)
    if bullet_m:
        line_start += bullet_m.end()

    # Split by sentence/clause delimiters: . ! ? | — – , ; " - " ":"
    delimiters = [". ", "! ", "? ", " | ", " — ", " – ", " - ", ", ", "; ", ": "]
    seg_start = line_start
    for d in delimiters:
        pos = text.rfind(d, line_start, start)
        if pos != -1:
            seg_start = max(seg_start, pos + len(d))

    seg_end = line_end
    for d in delimiters:
        pos = text.find(d, end, line_end)
        if pos != -1:
            seg_end = min(seg_end, pos)

    phrase = _clean_phrase_ending(text[seg_start:seg_end])
    if len(phrase) <= max_len:
        return phrase

    # If still > max_len, trim at word boundaries around [start:end]
    words = list(re.finditer(r"\S+", text[seg_start:seg_end]))
    rel_start = start - seg_start
    rel_end = end - seg_start
    # Find word indices covering the match
    match_indices = [i for i, w in enumerate(words) if w.end() > rel_start and w.start() < rel_end]
    if not match_indices:
        return _clean_phrase_ending(text[start:end])

    lo, hi = match_indices[0], match_indices[-1]
    while True:
        expanded = False
        if lo > 0 and words[hi].end() - words[lo - 1].start() <= max_len:
            lo -= 1
            expanded = True
        if hi + 1 < len(words) and words[hi + 1].end() - words[lo].start() <= max_len:
            hi += 1
            expanded = True
        if not expanded:
            break

    return _clean_phrase_ending(text[seg_start + words[lo].start() : seg_start + words[hi].end()])


def _normalize_box_item(text: str) -> set[str]:
    low = re.sub(r"\([^)]*\)", " ", text.lower())
    low = re.sub(r"[^a-z0-9\s]", " ", low)
    stop = {"the", "a", "an", "pair", "pairs", "of", "with", "type", "and"}
    tokens = set()
    for tok in low.split():
        if tok in stop:
            continue
        if len(tok) > 3 and tok.endswith("s"):
            tok = tok[:-1]
        tokens.add(tok)
    return tokens


def _find_best_item_match(target: str, candidates: list[str]) -> int | None:
    t_tokens = _normalize_box_item(target)
    t_clean = re.sub(r"\([^)]*\)", "", target).strip().lower()
    best_idx = None
    best_score = 0.0

    for idx, cand in enumerate(candidates):
        c_tokens = _normalize_box_item(cand)
        c_clean = re.sub(r"\([^)]*\)", "", cand).strip().lower()

        if t_tokens and c_tokens:
            overlap = len(t_tokens & c_tokens) / min(len(t_tokens), len(c_tokens))
        else:
            overlap = 0.0

        seq_ratio = difflib.SequenceMatcher(None, t_clean, c_clean).ratio()
        score = max(overlap, seq_ratio)
        if score >= 0.65 and score > best_score:
            best_score = score
            best_idx = idx

    return best_idx


def _is_fast_or_single_charge_context(text: str, match_start: int, match_end: int | None = None) -> bool:
    """Return True if a charge-duration phrase precedes the playback number in the same clause, or single-charge follows it."""
    line_start = text.rfind("\n", 0, match_start) + 1
    before = text[max(line_start, match_start - 80):match_start].lower()
    if re.search(r"\d+\s*(?:min(?:ute)?s?|sec(?:ond)?s?)\s*(?:of\s*)?charg", before):
        return True
    if match_end is not None:
        line_end = text.find("\n", match_end)
        if line_end == -1:
            line_end = len(text)
        after = text[match_end:min(line_end, match_end + 35)].lower()
        if re.match(r"\s*(?:(?:playtime|playback)\s+)?(?:(?:on\s+a\s+)?single\s+charge|per\s+(?:unit|piece|item|side|\w*bud))", after):
            return True
    return False


def _collect_false_leaves(obj: Any, prefix: str = "") -> list[tuple[str, bool]]:
    """Recursively collect all (dot_path, False) leaves from a spec dict."""
    leaves: list[tuple[str, bool]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else str(k)
            if v is False:
                leaves.append((path, False))
            elif isinstance(v, dict):
                leaves.extend(_collect_false_leaves(v, path))
    return leaves


def _stem_word_pattern(word: str) -> re.Pattern:
    """Build a word-boundary regex with light stemming (e.g. charge/charging, playback/play)."""
    w = word.lower()
    if w in ("charge", "charging"):
        return re.compile(r"\bcharg(?:e|es|ed|ing)\b", re.IGNORECASE)
    if w in ("feature", "features"):
        return re.compile(r"\bfeatur(?:e|es|ed|ing)\b", re.IGNORECASE)
    if w in ("mop", "mopping"):
        return re.compile(r"\bmop(?:s|ping|ped)?\b", re.IGNORECASE)
    if w in ("dedicated",):
        return re.compile(r"\bdedicated\b", re.IGNORECASE)
    return re.compile(rf"\b{re.escape(w)}\b", re.IGNORECASE)


deterministic_validator = DeterministicValidator()
