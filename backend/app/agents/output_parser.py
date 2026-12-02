"""Parse and validate LLM output, snapping quotes and filling verified evidence."""

from __future__ import annotations

import difflib
import json
import re
from typing import Any

from pydantic import ValidationError

from app.core.logging import get_logger
from app.schemas.finding import (
    Evidence,
    EvidenceSource,
    FindingCreate,
    ListingLocation,
)
from app.services.parser_service import ParsedListing
from app.services.retrieval_service import get_policy_by_id, get_spec_field
from app.utils.text_utils import strip_markdown_inline

logger = get_logger(__name__)


def snap_quote_to_section(
    quote: str,
    section_text: str,
    min_ratio: float = 0.60,
) -> str | None:
    """Snap an LLM-provided quote to the closest real substring of section_text.

    1. Exact case-insensitive / markdown-stripped match -> returns original substring.
    2. Line/clause difflib fuzzy match -> returns best matching line/clause if ratio >= min_ratio.
    3. Returns None if no reliable match is found.
    """
    if not quote or not quote.strip() or not section_text:
        return None

    q_clean = strip_markdown_inline(quote).strip()
    sec_clean = strip_markdown_inline(section_text)

    # 1. Direct case-insensitive substring match
    idx = sec_clean.lower().find(q_clean.lower())
    if idx != -1:
        return sec_clean[idx : idx + len(q_clean)]

    # 2. Fuzzy match against individual lines/sentences in the section
    candidates: list[str] = []
    for line in sec_clean.split("\n"):
        line_s = line.strip().lstrip("-*• ").strip()
        if line_s:
            candidates.append(line_s)
            # Also split sentences
            for sent in re.split(r"[.;|]", line_s):
                sent_s = sent.strip()
                if len(sent_s) >= 8:
                    candidates.append(sent_s)

    best_cand = None
    best_ratio = 0.0
    q_low = q_clean.lower()
    for cand in candidates:
        ratio = difflib.SequenceMatcher(None, q_low, cand.lower()).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_cand = cand

    if best_cand and best_ratio >= min_ratio:
        return best_cand

    return None


def parse_llm_response(
    raw_response: str,
    listing_id: str,
    start_sequence: int = 1,
    parsed_listing: ParsedListing | None = None,
    spec_sheet: dict[str, Any] | None = None,
    skip_verification: bool = False,
) -> tuple[list[FindingCreate], list[dict[str, Any]]]:
    """Parse the LLM's JSON response into FindingCreate objects.

    Code snaps quotes to the real listing text and populates evidence values
    from get_spec_field / get_policy_by_id / listing sections so the LLM never
    authors evidence values.

    Returns (valid_findings, failed_raw_items).
    """
    valid: list[FindingCreate] = []
    failed: list[dict[str, Any]] = []

    json_text = _extract_json(raw_response)
    if json_text is None:
        return valid, [{"error": "LLM response did not contain valid JSON."}]

    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as e:
        return valid, [{"error": f"JSON decode error: {e}"}]

    findings_raw = data.get("findings", [])
    if not isinstance(findings_raw, list):
        return valid, [{"error": "'findings' key is not a list."}]

    for i, raw in enumerate(findings_raw):
        if not isinstance(raw, dict):
            continue
        seq = start_sequence + i
        finding_id = f"{listing_id}-F-{seq:04d}"
        try:
            fc, snap_ok = _build_finding_create(
                raw, listing_id, finding_id, parsed_listing, spec_sheet, skip_verification=skip_verification
            )
            if snap_ok or skip_verification:
                if skip_verification:
                    valid.append(fc)
                else:
                    valid.extend(_split_coordinated_claims(fc, parsed_listing))
            else:
                failed.append(raw)
        except (ValidationError, ValueError, KeyError, TypeError) as e:
            logger.warning("Finding #%d validation failed: %s", seq, e)
            failed.append({**raw, "_error": str(e)})

    return valid, failed


def _split_coordinated_claims(
    fc: FindingCreate,
    parsed_listing: ParsedListing | None,
) -> list[FindingCreate]:
    """Split an unsupported_claim with 'X and Y' in its quote into two findings when both parts exist in the section."""
    cat = fc.category.value if hasattr(fc.category, "value") else str(fc.category)
    if cat != "unsupported_claim" or parsed_listing is None:
        return [fc]

    quote = fc.listing_location.quote
    if " and " not in quote.lower():
        return [fc]

    # Avoid splitting pairs that are a single phrase like "Alexa and Google Assistant" unless separate
    parts = [p.strip(" .,-") for p in re.split(r"\s+and\s+", quote, flags=re.IGNORECASE) if p.strip()]
    if len(parts) != 2 or any(len(p) < 4 for p in parts):
        return [fc]

    sec_text = parsed_listing.get_section_text(fc.listing_location.section)
    if not sec_text:
        return [fc]

    snapped_parts = [snap_quote_to_section(p, sec_text) for p in parts]
    if not all(snapped_parts):
        return [fc]

    # Only split if each part is a distinct feature/claim (not e.g. "splash and sweat")
    # Heuristic: at least 2 words or >= 6 chars each
    if any(len(sp) < 5 for sp in snapped_parts):  # type: ignore[arg-type]
        return [fc]

    out: list[FindingCreate] = []
    for idx, sp in enumerate(snapped_parts, start=1):
        copy_fc = fc.model_copy(deep=True)
        copy_fc.finding_id = f"{fc.finding_id}-{idx}"
        copy_fc.listing_location = ListingLocation(
            section=fc.listing_location.section,
            quote=sp,  # type: ignore[arg-type]
        )
        out.append(copy_fc)
    return out


def _extract_json(text: str) -> str | None:
    """Strip code fences and extract the first balanced {...} JSON object."""
    cleaned = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE).replace("```", "").strip()
    start = cleaned.find("{")
    if start == -1:
        return None
    depth = 0
    in_str = False
    escape = False
    for idx in range(start, len(cleaned)):
        ch = cleaned[idx]
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return cleaned[start : idx + 1]
    return None


def _build_finding_create(
    raw: dict[str, Any],
    listing_id: str,
    finding_id: str,
    parsed_listing: ParsedListing | None,
    spec_sheet: dict[str, Any] | None,
    skip_verification: bool = False,
) -> tuple[FindingCreate, bool]:
    """Build a FindingCreate, snapping quotes and filling evidence from ground truth."""
    # Support both new flat schema (section, quote) and legacy nested (listing_location)
    loc = raw.get("listing_location")
    if isinstance(loc, dict):
        section = str(loc.get("section", raw.get("section", "unknown")))
        raw_quote = str(loc.get("quote", raw.get("quote", "")))
    else:
        section = str(raw.get("section", "unknown"))
        raw_quote = str(raw.get("quote", ""))

    snap_ok = True
    snapped_quote = raw_quote
    if not skip_verification and parsed_listing is not None and raw_quote.strip():
        sec_text = parsed_listing.get_section_text(section)
        if not sec_text:
            # Try finding which section actually contains the quote
            found_loc = parsed_listing.find_quote_location(raw_quote)
            if found_loc["section"] != "unknown":
                section = found_loc["section"]
                sec_text = parsed_listing.get_section_text(section)
        if sec_text:
            snapped = snap_quote_to_section(raw_quote, sec_text)
            if snapped:
                snapped_quote = snapped
            else:
                snap_ok = False
        else:
            snap_ok = False

    # Build evidence programmatically from ground truth (or pass raw through in skip_verification mode)
    evidence_list: list[Evidence] = []
    category = str(raw.get("category", ""))

    if skip_verification:
        if isinstance(raw.get("evidence"), list):
            for ev_raw in raw["evidence"]:
                if isinstance(ev_raw, dict):
                    try:
                        src = EvidenceSource(ev_raw.get("source", "spec_sheet"))
                    except ValueError:
                        src = EvidenceSource.spec_sheet
                    evidence_list.append(Evidence(
                        source=src,
                        path=ev_raw.get("path"),
                        value=ev_raw.get("value"),
                        policy_id=ev_raw.get("policy_id"),
                        policy_text=ev_raw.get("policy_text"),
                        verified=bool(ev_raw.get("verified", False)),
                    ))
        if not evidence_list and raw.get("spec_path"):
            evidence_list.append(Evidence(
                source=EvidenceSource.spec_sheet,
                path=str(raw["spec_path"]),
                value=raw.get("spec_value"),
                verified=False,
            ))
        if not evidence_list and raw.get("policy_id"):
            evidence_list.append(Evidence(
                source=EvidenceSource.content_policy,
                policy_id=str(raw["policy_id"]),
                policy_text=raw.get("policy_text"),
                verified=False,
            ))
        if not evidence_list and raw.get("target_section"):
            evidence_list.append(Evidence(
                source=EvidenceSource.listing,
                path=str(raw["target_section"]),
                value=raw.get("target_quote"),
                verified=False,
            ))
        if not evidence_list:
            evidence_list.append(Evidence(
                source=EvidenceSource.listing,
                path=section,
                value=raw_quote,
                verified=False,
            ))
    else:
        # 1. Spec sheet evidence (if spec_path provided and exists in spec_sheet)
        spec_path = raw.get("spec_path")
        if spec_path and spec_sheet is not None:
            sf = get_spec_field(spec_sheet, str(spec_path))
            if sf["verified"]:
                evidence_list.append(Evidence(
                    source=EvidenceSource.spec_sheet,
                    path=sf["path"],
                    value=sf["value"],
                    verified=True,
                ))

        # 2. Policy evidence (if policy_id provided, or fallback P9 for unsupported_claim)
        policy_id = raw.get("policy_id")
        if not policy_id and category == "unsupported_claim" and not evidence_list:
            policy_id = "P9"
        if policy_id:
            pol = get_policy_by_id(str(policy_id))
            if pol:
                evidence_list.append(Evidence(
                    source=EvidenceSource.content_policy,
                    policy_id=pol["policy_id"],
                    policy_text=pol["policy_text"],
                    verified=True,
                ))

        # 3. Internal inconsistency: snap target_quote from target_section verbatim
        target_sec = raw.get("target_section")
        target_quote = raw.get("target_quote")
        if category == "internal_inconsistency" and parsed_listing is not None:
            t_sec_text = parsed_listing.get_section_text(str(target_sec or ""))
            if t_sec_text and target_quote:
                snapped_target = snap_quote_to_section(str(target_quote), t_sec_text)
                if snapped_target:
                    evidence_list.append(Evidence(
                        source=EvidenceSource.listing,
                        path=str(target_sec),
                        value=snapped_target,
                        verified=True,
                    ))
                else:
                    snap_ok = False

    # 4. Legacy fallback if raw["evidence"] was passed directly (e.g. unit tests)
    if not evidence_list and isinstance(raw.get("evidence"), list):
        for ev_raw in raw["evidence"]:
            if not isinstance(ev_raw, dict):
                continue
            source_str = ev_raw.get("source", "spec_sheet")
            try:
                source = EvidenceSource(source_str)
            except ValueError:
                source = EvidenceSource.spec_sheet
            val = ev_raw.get("value")
            path = ev_raw.get("path")
            if source == EvidenceSource.spec_sheet and path and spec_sheet is not None:
                sf = get_spec_field(spec_sheet, path)
                if sf["verified"]:
                    val = sf["value"]
            evidence_list.append(Evidence(
                source=source,
                path=path,
                value=val,
                policy_id=ev_raw.get("policy_id"),
                policy_text=ev_raw.get("policy_text"),
                verified=bool(ev_raw.get("verified", False)),
            ))

    if not evidence_list:
        raise ValueError("No verifiable evidence references provided in finding.")

    confidence = float(raw.get("confidence_score", 0.5))
    confidence = max(0.0, min(1.0, confidence))

    fc = FindingCreate(
        finding_id=finding_id,
        listing_id=listing_id,
        category=raw["category"],
        severity=raw["severity"],
        listing_location=ListingLocation(
            section=section,
            quote=snapped_quote,
        ),
        evidence=evidence_list,
        explanation=str(raw.get("explanation", "")),
        suggested_fix=str(raw.get("suggested_fix", "")),
        confidence_score=confidence,
        detected_by=str(raw.get("detected_by", "llm")),
        review_status="pending",
    )
    return fc, snap_ok
