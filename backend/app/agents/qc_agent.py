"""Main QC Agent: bounded tool-calling / verification-repair loop."""

from __future__ import annotations

import json
import re
from typing import Any

from app.agents.groq_client import get_ai_client
from app.agents.output_parser import parse_llm_response
from app.agents.prompts import REPAIR_PROMPT_TEMPLATE, SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from app.agents.tools import (
    AGENT_TOOLS,
    tool_get_listing_rules,
    tool_get_spec_field,
    tool_run_deterministic_checks,
    tool_search_policy,
)
from app.core.logging import get_logger
from app.schemas.finding import Evidence, EvidenceSource, FindingCategory, FindingCreate, FindingSeverity, ListingLocation
from app.services.deterministic_validator import SECTION_ORDER, deterministic_validator
from app.services.parser_service import ParsedListing
from app.services.retrieval_service import get_all_policies, get_policy_by_id
from app.utils.id_generator import generate_finding_id
from app.utils.text_utils import strip_markdown_inline

logger = get_logger(__name__)


class QCAgent:
    """Orchestrates deterministic checks + bounded LLM tool-calling + quote snapping/repair."""

    def __init__(self) -> None:
        self.last_usage: dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        self.last_timings: dict[str, float] = {"det_ms": 0.0, "llm_ms": 0.0}
        self.last_llm_status: str = "ok"
        self.last_tool_trace: list[dict[str, Any]] = []

    def run(
        self,
        parsed_listing: ParsedListing,
        spec_sheet: dict[str, Any],
        listing_id: str,
        enable_repair: bool = True,
        skip_verification: bool = False,
    ) -> list[FindingCreate]:
        """Run the full QC analysis and return sorted, ID-assigned findings."""
        import time
        self.last_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        self.last_timings = {"det_ms": 0.0, "llm_ms": 0.0}
        self.last_llm_status = "ok"

        # Step 1: Deterministic checks
        t0 = time.perf_counter()
        det_protos = deterministic_validator.validate(parsed_listing, spec_sheet, listing_id)
        det_findings = self._protos_to_findings(det_protos, listing_id, start_seq=1)
        contradiction_candidates = deterministic_validator.find_internal_contradiction_candidates(parsed_listing)
        self.last_timings["det_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        logger.info("Deterministic validation found %d issue(s) in %.1fms", len(det_findings), self.last_timings["det_ms"])

        # Step 2: Semantic LLM checks
        t1 = time.perf_counter()
        llm_findings = self._run_llm_checks(
            parsed_listing,
            spec_sheet,
            listing_id,
            det_findings,
            contradiction_candidates=contradiction_candidates,
            enable_repair=enable_repair and not skip_verification,
            skip_verification=skip_verification,
        )
        self.last_timings["llm_ms"] = round((time.perf_counter() - t1) * 1000, 2)
        logger.info("LLM analysis produced %d valid finding(s) in %.1fms", len(llm_findings), self.last_timings["llm_ms"])

        # Step 3: Post-process LLM findings (skipped in true no_verify ablation)
        if not skip_verification:
            llm_findings = self._postprocess_llm_findings(llm_findings, spec_sheet)

        # Step 4: Merge rule + LLM duplicates as detected_by="llm+rule"
        merged = self._merge_rule_and_llm(det_findings, llm_findings)

        # Step 5: Sort by canonical section order and assign stable IDs
        sorted_findings = self._sort_and_assign_ids(merged, listing_id)
        logger.info("Total findings after merge & sort: %d", len(sorted_findings))
        return sorted_findings

    def _postprocess_llm_findings(
        self,
        llm_findings: list[FindingCreate],
        spec_sheet: dict[str, Any],
    ) -> list[FindingCreate]:
        """Enforce P5 scope, compute confidence in code from evidence strength, and deduplicate."""
        from app.services.retrieval_service import get_all_policies, get_policy_by_id, get_spec_field

        processed: list[FindingCreate] = []
        seen_sec_quotes: list[tuple[str, str]] = []

        for f in llm_findings:
            q_low = f.listing_location.quote.lower().strip()
            sec = f.listing_location.section

            # Deduplicate overlapping quotes in the same section
            if any(
                s == sec and q_low and sq and (q_low in sq or sq in q_low)
                for s, sq in seen_sec_quotes
            ):
                continue
            seen_sec_quotes.append((sec, q_low))

            # Enforce P5 scope: P5 applies ONLY to 'Active Noise Cancellation' / 'ANC'
            cites_p5 = any(e.policy_id == "P5" for e in f.evidence)
            if cites_p5 and not re.search(r"\b(?:active noise cancellation|anc)\b", q_low):
                f.category = FindingCategory.unsupported_claim
                f.severity = FindingSeverity.minor
                p9 = get_policy_by_id("P9")
                f.evidence = [Evidence(
                    source=EvidenceSource.content_policy,
                    policy_id="P9",
                    policy_text=p9["policy_text"] if p9 else None,
                    verified=bool(p9),
                )]

            # Derive category & confidence in code from spec evidence (never trust LLM self-score)
            spec_evs = [
                (e, get_spec_field(spec_sheet, e.path))
                for e in f.evidence
                if e.source == EvidenceSource.spec_sheet and e.path
            ]
            verified_spec_evs = [(e, res) for e, res in spec_evs if res["verified"]]
            has_contradicting_spec = bool(verified_spec_evs)
            has_policy = any(e.source == EvidenceSource.content_policy and e.policy_id for e in f.evidence)

            # Check if a verified numeric spec value conflicts with a number in quote/explanation
            numeric_conflict = False
            false_spec_match = False
            for _, res in verified_spec_evs:
                val = res["value"]
                if isinstance(val, bool):
                    if val is False:
                        false_spec_match = True
                elif isinstance(val, (int, float)):
                    text_nums = [
                        float(n)
                        for n in re.findall(r"\b(\d+(?:\.\d+)?)\b", f"{f.listing_location.quote} {f.explanation}")
                    ]
                    if any(abs(n - float(val)) > 1e-6 for n in text_nums):
                        numeric_conflict = True
                        break

            if numeric_conflict:
                f.category = FindingCategory.spec_mismatch
                f.confidence_score = 0.90
            elif f.category == FindingCategory.internal_inconsistency:
                f.confidence_score = 0.85
            elif false_spec_match:
                f.category = FindingCategory.unsupported_claim
                f.confidence_score = 0.65
            elif has_contradicting_spec:
                f.confidence_score = 0.90
            elif f.category == FindingCategory.policy_violation and has_policy:
                f.confidence_score = 0.90
            elif f.category == FindingCategory.unsupported_claim and not has_contradicting_spec:
                # Spec silent on feature -> <0.70 triggers manual_review
                f.confidence_score = 0.65
            else:
                f.confidence_score = 0.75

            processed.append(f)

        return processed

    # ------------------------------------------------------------------

    def _protos_to_findings(
        self,
        protos: list[dict],
        listing_id: str,
        start_seq: int,
    ) -> list[FindingCreate]:
        findings: list[FindingCreate] = []
        for i, proto in enumerate(protos):
            finding_id = generate_finding_id(listing_id, start_seq + i)
            evidence_items: list[Evidence] = []
            for ev in proto.get("evidence", []):
                try:
                    source = EvidenceSource(ev.get("source", "spec_sheet"))
                except ValueError:
                    source = EvidenceSource.spec_sheet
                evidence_items.append(Evidence(
                    source=source,
                    path=ev.get("path"),
                    value=ev.get("value"),
                    policy_id=ev.get("policy_id"),
                    policy_text=ev.get("policy_text"),
                    verified=bool(ev.get("verified", True)),
                ))

            if not evidence_items:
                continue

            loc = proto.get("listing_location", {})
            try:
                findings.append(FindingCreate(
                    finding_id=finding_id,
                    listing_id=listing_id,
                    category=proto["category"],
                    severity=proto["severity"],
                    listing_location=ListingLocation(
                        section=loc.get("section", "unknown"),
                        quote=str(loc.get("quote", "")),
                    ),
                    evidence=evidence_items,
                    explanation=proto.get("explanation", ""),
                    suggested_fix=proto.get("suggested_fix", ""),
                    confidence_score=float(proto.get("confidence_score", 1.0)),
                    detected_by=proto.get("detected_by", "rule"),
                    review_status="pending",
                ))
            except Exception as e:
                logger.warning("Failed to build finding from proto: %s", e)

        return findings

    def _run_llm_checks(
        self,
        parsed_listing: ParsedListing,
        spec_sheet: dict[str, Any],
        listing_id: str,
        det_findings: list[FindingCreate],
        contradiction_candidates: list[dict[str, Any]] | None = None,
        enable_repair: bool = True,
        skip_verification: bool = False,
    ) -> list[FindingCreate]:
        try:
            client = get_ai_client()
        except Exception as e:
            logger.error("Could not initialize AI client: %s", e)
            self.last_llm_status = "failed"
            return []

        # Build sectioned listing text for exact section/quote targeting
        sectioned_text = "\n\n".join(
            f"[{sec_name}]\n{strip_markdown_inline(sec.content)}"
            for sec_name, sec in parsed_listing.sections.items()
        ) or parsed_listing.raw_content[:4000]

        candidate_payload = {
            "numbers_by_section": _extract_candidate_numbers_by_section(parsed_listing),
            "internal_contradiction_candidates": contradiction_candidates or [],
        }

        # Load compact policy lines dynamically from content_policy.md (excluding P1 handled deterministically)
        policy_lines = []
        for p in get_all_policies(exclude_ids={"P1"}):
            lines = [
                ln.strip().replace("**", "")
                for ln in p["policy_text"].splitlines()
                if ln.strip() and ln.strip() != "---"
            ]
            if lines:
                policy_lines.append(" ".join(lines[:2]))
        policy_text = "\n".join(policy_lines) or "No policy text loaded."

        # Trim spec to fields whose keys appear in listing text, plus top-level scalars
        listing_lower = sectioned_text.lower()
        spec_filtered = _filter_spec_for_prompt(spec_sheet, listing_lower)

        already_detected = (
            "\n".join(
                f"- [{f.category.value}] ({f.listing_location.section}): {f.listing_location.quote}"
                for f in det_findings
            )
            if det_findings
            else "None"
        )

        user_prompt = USER_PROMPT_TEMPLATE.format(
            listing_text=sectioned_text[:4000],
            candidate_numbers=json.dumps(candidate_payload, separators=(",", ":")),
            spec_json=json.dumps(spec_filtered, separators=(",", ":"))[:2000],
            policy_text=policy_text,
            detected_issues=already_detected,
        )
        estimated_tokens = len(user_prompt) // 4
        logger.debug("Prompt estimated tokens: %d", estimated_tokens)

        self.last_tool_trace = []

        def _tool_executor(tool_name: str, args: dict[str, Any]) -> Any:
            if tool_name == "get_spec_field":
                result: Any = tool_get_spec_field(spec_sheet, str(args.get("path", "")))
            elif tool_name == "search_policy":
                result = tool_search_policy(str(args.get("query", "")))
            elif tool_name == "get_listing_rules":
                result = tool_get_listing_rules()
            elif tool_name == "run_deterministic_checks":
                result = tool_run_deterministic_checks(parsed_listing, spec_sheet, listing_id)
            else:
                result = {"error": f"Unknown tool '{tool_name}'"}
            res_len = len(json.dumps(result, separators=(",", ":")))
            self.last_tool_trace.append({
                "tool": tool_name,
                "args": args,
                "result_chars": res_len,
            })
            return result

        try:
            try:
                raw_response = client.chat(
                    SYSTEM_PROMPT,
                    user_prompt,
                    tools=AGENT_TOOLS,
                    tool_executor=_tool_executor,
                    max_steps=6,
                )
            except TypeError:
                # Backwards-compatible fallback for simple test doubles accepting (sys, usr)
                raw_response = client.chat(SYSTEM_PROMPT, user_prompt)
            self.last_usage = dict(getattr(client, "last_usage", self.last_usage))
        except Exception as e:
            logger.error("LLM call failed: %s", e)
            self.last_llm_status = "failed"
            return []

        valid, failed = parse_llm_response(
            raw_response,
            listing_id,
            start_sequence=len(det_findings) + 1,
            parsed_listing=None if skip_verification else parsed_listing,
            spec_sheet=spec_sheet,
            skip_verification=skip_verification,
        )

        # 1 repair retry if any LLM findings failed quote snapping (skipped in no_verify mode)
        if enable_repair and failed and any("error" not in item for item in failed):
            repair_items = [item for item in failed if "error" not in item]
            repair_prompt = REPAIR_PROMPT_TEMPLATE.format(
                listing_text=sectioned_text[:5000],
                failing_json=json.dumps({"findings": repair_items}, indent=2),
            )
            try:
                repair_raw = client.chat(SYSTEM_PROMPT, repair_prompt)
                for k in self.last_usage:
                    self.last_usage[k] += getattr(client, "last_usage", {}).get(k, 0)
                repaired, _ = parse_llm_response(
                    repair_raw,
                    listing_id,
                    start_sequence=len(det_findings) + len(valid) + 1,
                    parsed_listing=parsed_listing,
                    spec_sheet=spec_sheet,
                )
                valid.extend(repaired)
            except Exception as e:
                logger.warning("Repair retry failed: %s", e)
        elif not enable_repair and failed:
            # In no-repair ablation mode, still parse un-snapped raw items so verifier can measure them
            raw_fallback, _ = parse_llm_response(
                raw_response,
                listing_id,
                start_sequence=len(det_findings) + 1,
                parsed_listing=None,
                spec_sheet=spec_sheet,
            )
            existing_ids = {f.finding_id for f in valid}
            for f in raw_fallback:
                if f.finding_id not in existing_ids:
                    valid.append(f)

        return valid

    def _merge_rule_and_llm(
        self,
        det_findings: list[FindingCreate],
        llm_findings: list[FindingCreate],
    ) -> list[FindingCreate]:
        """Merge LLM findings that overlap a rule finding into 'llm+rule', keeping rule evidence."""
        merged = list(det_findings)
        for lf in llm_findings:
            matched_rule = None
            lf_q = lf.listing_location.quote.lower()
            lf_paths = {e.path for e in lf.evidence if e.path}
            lf_pols = {e.policy_id for e in lf.evidence if e.policy_id}

            for df in merged:
                df_q = df.listing_location.quote.lower()
                df_paths = {e.path for e in df.evidence if e.path}
                df_pols = {e.policy_id for e in df.evidence if e.policy_id}
                same_path = bool(lf_paths and df_paths and (lf_paths & df_paths))
                same_pol = bool(
                    lf_pols and df_pols and (lf_pols & df_pols)
                    and df.category == FindingCategory.policy_violation
                )
                same_sec = df.listing_location.section == lf.listing_location.section
                quote_overlap = bool(lf_q and df_q and (lf_q in df_q or df_q in lf_q))
                if (
                    ((same_path or same_pol) and df.category == lf.category)
                    or (same_sec and quote_overlap and df.category == lf.category)
                ):
                    matched_rule = df
                    break

            if matched_rule is not None:
                matched_rule.detected_by = "llm+rule"
                if matched_rule.category == FindingCategory.internal_inconsistency:
                    matched_rule.confidence_score = 0.95
                elif matched_rule.category == FindingCategory.unsupported_claim:
                    matched_rule.confidence_score = 0.90
            else:
                merged.append(lf)
        return merged

    def _sort_and_assign_ids(
        self, findings: list[FindingCreate], listing_id: str
    ) -> list[FindingCreate]:
        order_idx = {name: i for i, name in enumerate(SECTION_ORDER)}
        findings_sorted = sorted(
            findings,
            key=lambda f: (
                order_idx.get(f.listing_location.section, 99),
                f.category.value if hasattr(f.category, "value") else str(f.category),
                f.listing_location.quote,
            ),
        )
        for idx, f in enumerate(findings_sorted, start=1):
            f.finding_id = generate_finding_id(listing_id, idx)
        return findings_sorted


def _extract_candidate_numbers_by_section(parsed_listing: ParsedListing) -> dict[str, list[str]]:
    """Pre-extract numeric+unit tokens per section to aid LLM internal-consistency checks."""
    out: dict[str, list[str]] = {}
    pat = re.compile(r"\b\d+(?:\.\d+)?\s*(?:hours?|hrs?|h|mm|g|grams?|m|meters?|mah|mah|years?|yrs?|months?|%|w|mah)\b", re.IGNORECASE)
    for sec_name, sec in parsed_listing.sections.items():
        clean = strip_markdown_inline(sec.content)
        matches = pat.findall(clean)
        if matches:
            out[sec_name] = matches[:15]
    return out


def _filter_spec_for_prompt(spec: dict[str, Any], listing_lower: str) -> dict[str, Any]:
    """Return a compact spec dict containing top-level scalars and nested keys relevant to the listing."""
    def _key_matches(k: str) -> bool:
        tokens = [t for t in k.lower().split("_") if len(t) >= 3]
        return any(t in listing_lower for t in tokens) or k.lower() in listing_lower

    def _has_matching_leaf(obj: Any, depth: int = 0) -> bool:
        if isinstance(obj, dict) and depth < 4:
            for k, v in obj.items():
                if _key_matches(k):
                    return True
                if isinstance(v, dict) and _has_matching_leaf(v, depth + 1):
                    return True
                if isinstance(v, str) and len(v) >= 3 and any(w in listing_lower for w in v.lower().split() if len(w) >= 4):
                    return True
        return False

    def _filter_dict(obj: Any, depth: int = 0) -> Any:
        if not isinstance(obj, dict):
            return obj
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if depth == 0 and not isinstance(v, (dict, list)):
                out[k] = v
                continue
            if _key_matches(k) or (isinstance(v, dict) and _has_matching_leaf(v, depth + 1)):
                out[k] = _filter_dict(v, depth + 1) if isinstance(v, dict) else v
        return out

    return _filter_dict(spec)


qc_agent = QCAgent()
