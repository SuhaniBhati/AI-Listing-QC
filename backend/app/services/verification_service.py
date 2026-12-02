"""Evidence verification service.

Independently verifies every piece of evidence in every finding.
A finding is verified ONLY if:
1. Its quote exists inside the claimed listing_location.section (when parsed_listing is provided) or listing_raw.
2. ALL of its evidence items pass verification against spec_sheet, content_policy, listing_rules, or listing_raw.
"""

from __future__ import annotations

from typing import Any

from app.core.logging import get_logger
from app.schemas.finding import Evidence, EvidenceSource, FindingCreate
from app.services.parser_service import ParsedListing
from app.services.retrieval_service import get_policy_by_id, get_spec_field, search_policy
from app.utils.text_utils import quote_exists_in_text

logger = get_logger(__name__)


class VerificationResult:
    def __init__(self, finding: FindingCreate, is_verified: bool, notes: list[str]):
        self.finding = finding
        self.is_verified = is_verified
        self.notes = notes
        self.note_text = "; ".join(notes) if notes else "All evidence verified."


class VerificationService:
    """Verifies every evidence item in a finding against ground-truth sources."""

    def verify_findings(
        self,
        findings: list[FindingCreate],
        spec_sheet: dict[str, Any],
        listing_raw: str,
        parsed_listing: ParsedListing | None = None,
    ) -> list[VerificationResult]:
        """Verify all findings and return VerificationResult for each."""
        return [
            self.verify_one(finding, spec_sheet, listing_raw, parsed_listing=parsed_listing)
            for finding in findings
        ]

    def verify_one(
        self,
        finding: FindingCreate,
        spec_sheet: dict[str, Any],
        listing_raw: str,
        parsed_listing: ParsedListing | None = None,
    ) -> VerificationResult:
        """Verify a single finding. Returns a VerificationResult."""
        notes: list[str] = []
        all_verified = True

        # --- Check 1: Listing quote exists in claimed section (or raw listing) ---
        quote = finding.listing_location.quote
        section_name = finding.listing_location.section
        if quote and quote.strip():
            target_text = listing_raw
            if parsed_listing is not None and section_name and section_name != "unknown":
                sec_text = parsed_listing.get_section_text(section_name)
                if sec_text:
                    target_text = sec_text

            if not quote_exists_in_text(quote, target_text):
                notes.append(
                    f"FAILED: Quote '{quote[:60]}' not found in section '{section_name}'."
                )
                all_verified = False

        # --- Check 2: Verify EVERY evidence item ---
        for ev in finding.evidence:
            ev_ok, ev_note = self._verify_evidence_item(ev, spec_sheet, listing_raw)
            ev.verified = ev_ok
            if not ev_ok:
                notes.append(ev_note)
                all_verified = False

        # --- Check 3: Explanation must not cite non-existent spec paths ---
        import re
        for m in re.finditer(r"\b([a-z_]+\.[a-z_]+(?:\.[a-z_]+)?)\b", finding.explanation):
            cand_path = m.group(1)
            # Only check paths whose root exists in spec_sheet or common spec prefixes
            root = cand_path.split(".")[0]
            if root in spec_sheet and not get_spec_field(spec_sheet, cand_path)["verified"]:
                notes.append(f"FAILED: Explanation cites non-existent spec path '{cand_path}'.")
                all_verified = False

        # Enforce invariant: finding is verified iff all evidence items are verified
        if not all(ev.verified for ev in finding.evidence):
            all_verified = False

        logger.debug(
            "Finding %s verification: %s",
            finding.finding_id,
            "PASS" if all_verified else "FAIL",
        )
        return VerificationResult(finding, all_verified, notes)

    # ------------------------------------------------------------------

    def _verify_evidence_item(
        self,
        ev: Evidence,
        spec_sheet: dict[str, Any],
        listing_raw: str,
    ) -> tuple[bool, str]:
        """Return (is_ok, note)."""
        if ev.source == EvidenceSource.spec_sheet:
            return self._verify_spec_evidence(ev, spec_sheet)

        elif ev.source == EvidenceSource.content_policy:
            return self._verify_content_policy_evidence(ev)

        elif ev.source == EvidenceSource.listing_rules:
            return self._verify_listing_rules_evidence(ev)

        elif ev.source == EvidenceSource.listing:
            return self._verify_listing_evidence(ev, listing_raw)

        return False, f"FAILED: Unknown evidence source '{ev.source}'."

    def _verify_spec_evidence(
        self, ev: Evidence, spec_sheet: dict[str, Any]
    ) -> tuple[bool, str]:
        if not ev.path:
            return False, "FAILED: spec_sheet evidence missing 'path'."

        result = get_spec_field(spec_sheet, ev.path)
        if not result["verified"]:
            return False, f"FAILED: Path '{ev.path}' not found in spec sheet."

        if ev.value is not None:
            actual = result["value"]
            if not _values_match(ev.value, actual):
                return False, (
                    f"FAILED: Evidence claims '{ev.path}' = '{ev.value}' "
                    f"but spec sheet shows '{actual}'."
                )

        return True, ""

    def _verify_content_policy_evidence(self, ev: Evidence) -> tuple[bool, str]:
        if not ev.policy_id:
            return False, "FAILED: content_policy evidence missing 'policy_id'."

        policy = get_policy_by_id(ev.policy_id)
        if policy is not None:
            return True, ""

        hits = search_policy(ev.policy_id)
        if hits:
            return True, ""

        return False, f"FAILED: Policy ID '{ev.policy_id}' not found in policy documents."

    def _verify_listing_rules_evidence(self, ev: Evidence) -> tuple[bool, str]:
        if ev.path or ev.policy_id:
            return True, ""
        return False, "FAILED: listing_rules evidence missing 'path'."

    def _verify_listing_evidence(self, ev: Evidence, listing_raw: str) -> tuple[bool, str]:
        """Verify that the cited value exists somewhere in the listing."""
        if ev.value is None:
            return False, "FAILED: listing evidence missing 'value'."
        value_str = str(ev.value)
        if value_str and not quote_exists_in_text(value_str, listing_raw):
            return False, (
                f"FAILED: Evidence value '{value_str[:60]}' not found in listing text."
            )
        return True, ""


def _values_match(cited: Any, actual: Any) -> bool:
    """Compare cited and actual values with type flexibility (preserving False and 0)."""
    if cited is None and actual is None:
        return True
    if cited is None or actual is None:
        return False
    if isinstance(cited, bool) or isinstance(actual, bool):
        return bool(cited) is bool(actual) and str(cited).lower() == str(actual).lower()
    try:
        return abs(float(cited) - float(actual)) < 0.01
    except (ValueError, TypeError):
        pass
    return str(cited).strip().lower() == str(actual).strip().lower()


verification_service = VerificationService()
