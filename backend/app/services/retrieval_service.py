"""Retrieval service: spec-sheet field lookup + policy keyword search.

Both tools load from files dynamically so policy changes take effect
without code changes. Includes schema normalization for flat & nested spec sheets.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Alias map between nested spec schema and PDF Appendix A flat/alternate schema
SPEC_PATH_ALIASES: dict[str, list[str]] = {
    "pricing.mrp": ["pricing.mrp", "mrp_inr", "mrp"],
    "mrp_inr": ["mrp_inr", "pricing.mrp", "mrp"],
    "pricing.selling_price": ["pricing.selling_price", "selling_price_inr", "selling_price"],
    "selling_price_inr": ["selling_price_inr", "pricing.selling_price", "selling_price"],
    "bluetooth.version": ["bluetooth.version", "bluetooth_version"],
    "bluetooth_version": ["bluetooth_version", "bluetooth.version"],
    "battery.per_earbud_hours": ["battery.per_earbud_hours", "battery.earbud_hours"],
    "battery.earbud_hours": ["battery.earbud_hours", "battery.per_earbud_hours"],
    "weight_grams": ["weight_grams", "weight_per_earbud_g", "weight_g"],
    "weight_per_earbud_g": ["weight_per_earbud_g", "weight_grams", "weight_g"],
    "warranty.duration": ["warranty.duration", "warranty"],
    "warranty": ["warranty", "warranty.duration"],
    "color": ["color", "colour"],
    "colour": ["colour", "color"],
    "noise_cancellation.anc": ["noise_cancellation.anc", "noise_cancellation"],
    "charging.fast_charge": ["charging.fast_charge", "battery.quick_charge_minutes"],
}


def _lookup_exact(spec_sheet: dict[str, Any], path: str) -> tuple[bool, Any]:
    """Traverse dot-notation path strictly. Preserves False, 0, and empty string."""
    keys = path.split(".")
    current: Any = spec_sheet
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return False, None
        current = current[key]
        if current is None:
            return False, None
    return True, current


def _derive_anc_bool(val: Any) -> bool:
    """Derive ANC boolean from a bool or descriptive string like 'ENC for calls only; no ANC'."""
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.lower()
        if re.search(r"\b(?:no|without|non[- ]?)\s*anc\b", low) or "no active noise" in low:
            return False
        if re.search(r"\banc\b|active noise cancel", low):
            return True
    return False


# ---------------------------------------------------------------------------
# Tool 1: get_spec_field
# ---------------------------------------------------------------------------

def get_spec_field(spec_sheet: dict[str, Any], path: str) -> dict[str, Any]:
    """Look up a dot-notation path in the spec sheet, with schema alias fallback.

    Preserves falsy values (False, 0, "") as verified=True when the key exists.
    Returns verified=False and value=None if the path does not exist.
    """
    found, val = _lookup_exact(spec_sheet, path)
    if found:
        if path == "noise_cancellation.anc" and not isinstance(val, bool):
            val = _derive_anc_bool(val)
        return {"path": path, "value": val, "source": "spec_sheet", "verified": True}

    for alt_path in SPEC_PATH_ALIASES.get(path, []):
        if alt_path == path:
            continue
        found_alt, val_alt = _lookup_exact(spec_sheet, alt_path)
        if found_alt:
            if path == "noise_cancellation.anc" and not isinstance(val_alt, bool):
                val_alt = _derive_anc_bool(val_alt)
            return {"path": path, "value": val_alt, "source": "spec_sheet", "verified": True}

    return {"path": path, "value": None, "source": "spec_sheet", "verified": False}


def resolve_spec_path(spec_sheet: dict[str, Any], path: str) -> Any:
    """Convenience: return only the value (or None)."""
    return get_spec_field(spec_sheet, path)["value"]


# ---------------------------------------------------------------------------
# Tool 2: search_policy & policy loaders
# ---------------------------------------------------------------------------

_policy_cache: tuple[Path, int, str] | None = None
_rules_cache: tuple[Path, int, dict[str, Any]] | None = None


def _load_content_policy() -> str:
    """Load content_policy.md, cached by (path, st_mtime_ns) so file edits apply without restart."""
    global _policy_cache
    p = settings.CONTENT_POLICY_PATH
    if not p.exists():
        logger.warning("content_policy.md not found at %s", p)
        return ""
    mtime = p.stat().st_mtime_ns
    if _policy_cache is not None and _policy_cache[0] == p and _policy_cache[1] == mtime:
        return _policy_cache[2]
    text = p.read_text(encoding="utf-8")
    _policy_cache = (p, mtime, text)
    return text


def _load_listing_rules() -> dict[str, Any]:
    """Load listing_rules.yaml, cached by (path, st_mtime_ns) so file edits apply without restart."""
    global _rules_cache
    p = settings.LISTING_RULES_PATH
    if not p.exists():
        logger.warning("listing_rules.yaml not found at %s", p)
        return {}
    mtime = p.stat().st_mtime_ns
    if _rules_cache is not None and _rules_cache[0] == p and _rules_cache[1] == mtime:
        return _rules_cache[2]
    with p.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    _rules_cache = (p, mtime, data)
    return data


def invalidate_policy_cache() -> None:
    """Clear cached policy/rules files (e.g. in tests)."""
    global _policy_cache, _rules_cache
    _policy_cache = None
    _rules_cache = None


def get_listing_rules() -> dict[str, Any]:
    """Return the parsed listing_rules.yaml."""
    return _load_listing_rules()


def get_all_policies(exclude_ids: set[str] | None = None) -> list[dict[str, str]]:
    """Return all policy blocks parsed dynamically from content_policy.md."""
    excl = {pid.strip().upper() for pid in (exclude_ids or set())}
    return [
        {
            "policy_id": b["policy_id"],
            "policy_text": b["text"],
            "source": "content_policy",
        }
        for b in _parse_policy_blocks(_load_content_policy())
        if b["policy_id"].upper() not in excl
    ]


def get_policy_by_id(policy_id: str) -> dict[str, str] | None:
    """Return {policy_id, policy_text, source} for an exact policy ID like 'P4'."""
    pid_upper = policy_id.strip().upper()
    blocks = _parse_policy_blocks(_load_content_policy())
    for b in blocks:
        if b["policy_id"].upper() == pid_upper:
            return {
                "policy_id": b["policy_id"],
                "policy_text": b["text"],
                "source": "content_policy",
            }
    return None


def get_prohibited_claims() -> dict[str, list[str]]:
    """Return prohibited claim phrases by category.

    Reads from listing_rules.yaml if present; otherwise derives phrases
    from quoted examples in content_policy.md (P2, P3, P6).
    """
    rules = _load_listing_rules()
    yaml_prohibited = rules.get("prohibited_claims")
    if isinstance(yaml_prohibited, dict) and any(yaml_prohibited.values()):
        return {
            k: [str(t) for t in v]
            for k, v in yaml_prohibited.items()
            if isinstance(v, list)
        }

    # Fallback: extract quoted examples from P2, P3, P6 in content_policy.md
    policy_map = {
        "superlatives": "P2",
        "medical": "P3",
        "scarcity": "P6",
    }
    derived: dict[str, list[str]] = {}
    for category, pid in policy_map.items():
        block = get_policy_by_id(pid)
        if block:
            quotes = re.findall(r'"([^"]+)"', block["policy_text"])
            if quotes:
                derived[category] = quotes
    return derived


def search_policy(query: str) -> list[dict[str, Any]]:
    """Keyword-based search through content_policy.md and listing_rules.yaml."""
    results: list[dict[str, Any]] = []
    policy_text = _load_content_policy()

    blocks = _parse_policy_blocks(policy_text)
    query_lower = query.lower()
    query_tokens = set(re.split(r"\W+", query_lower)) - {"", "the", "a", "an", "is", "in"}

    for block in blocks:
        block_text_lower = block["text"].lower()
        # Exact policy ID match gets top priority
        if block["policy_id"].lower() in query_tokens:
            results.append({
                "policy_id": block["policy_id"],
                "policy_text": block["text"],
                "source": "content_policy",
                "score": 2.0,
            })
            continue
        matched_tokens = sum(1 for t in query_tokens if t in block_text_lower)
        if matched_tokens > 0:
            results.append({
                "policy_id": block["policy_id"],
                "policy_text": block["text"],
                "source": "content_policy",
                "score": matched_tokens / max(len(query_tokens), 1),
            })

    prohibited = get_prohibited_claims()
    for category, terms in prohibited.items():
        for term in terms:
            if term.lower() in query_lower:
                results.append({
                    "policy_id": f"RULE-{category.upper()}",
                    "policy_text": f"Prohibited claim ({category}): '{term}'",
                    "source": "listing_rules",
                    "rule_id": category,
                    "score": 1.0,
                })

    seen: set[str] = set()
    deduped = []
    for r in sorted(results, key=lambda x: x.get("score", 0), reverse=True):
        pid = r["policy_id"]
        if pid not in seen:
            seen.add(pid)
            deduped.append(r)

    return deduped


def _parse_policy_blocks(policy_md: str) -> list[dict[str, str]]:
    """Parse content_policy.md into individual policy blocks (supports '**P1 — ...**' and 'P1. ...')."""
    blocks = []
    section_pattern = re.compile(r"(?:^|\*{2}|#{1,3}\s*)(P\d+)(?:\s*[.—–:-]|\*{2})", re.IGNORECASE)

    current_id: str | None = None
    current_lines: list[str] = []

    for line in policy_md.split("\n"):
        m = section_pattern.search(line.strip())
        if m:
            if current_id and current_lines:
                blocks.append({"policy_id": current_id, "text": "\n".join(current_lines).strip()})
            current_id = m.group(1).upper()
            current_lines = [line]
        else:
            if current_id:
                current_lines.append(line)

    if current_id and current_lines:
        blocks.append({"policy_id": current_id, "text": "\n".join(current_lines).strip()})

    return blocks
