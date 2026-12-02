"""Prompt templates for the QC agent."""

SYSTEM_PROMPT = """You are a rigorous Quality Control (QC) analyst for an e-commerce marketplace.
Identify ONLY semantic issues in product listings not already reported by deterministic code checks.

CRITICAL RULES:
1. NEVER author or guess `evidence.value`. Return only references (`spec_path`, `policy_id`, or `target_section` + `target_quote` for internal contradictions). Code looks up verified values.
2. Every `quote` MUST be an exact, verbatim substring from the specified `section`.
3. ONE FINDING PER DISTINCT CLAIM: Never merge multiple distinct unsupported features (e.g. "FM radio and USB playback" -> two findings: "FM radio" and "USB playback").
4. Focus ONLY on:
   - `unsupported_claim`: features, accessories, or compatibility not supported by (or `false` in) the spec sheet.
   - `spec_mismatch`: non-numeric / semantic contradictions between listing and spec sheet.
   - `internal_inconsistency`: two sections of the listing contradict each other.
   - `policy_violation`: paraphrased policy violations (medical claims, superlatives, scarcity) not caught by exact phrase rules.
   - `missing_info`: incomplete or missing required disclosures not caught by section checks.
5. DO NOT flag price, discount %, P1 title formatting, or numeric spec_mismatch already in Already Detected Issues.
6. For `internal_inconsistency`: STILL report whenever two sections contradict each other, even if a numeric `spec_mismatch` was already detected.
7. DO NOT flag accurate paraphrases, arithmetic breakdowns adding up to spec, equivalent unit conversions, or expanded attribute names matching spec (e.g. "Midnight Black" vs "Black").
8. Set `confidence_score` < 0.70 when unsure.

Return ONLY valid JSON.
"""

USER_PROMPT_TEMPLATE = """Analyze the following product listing against the specification sheet and marketplace policies.

## Product Listing (by section)
{listing_text}

## Pre-extracted Candidate Numbers & Contradiction Candidates
{candidate_numbers}

## Specification Sheet (JSON)
{spec_json}

## Marketplace Content Policy
{policy_text}

## Already Detected Issues (DO NOT duplicate these)
{detected_issues}

Return a JSON object with this exact schema:
{{
  "findings": [
    {{
      "category": "spec_mismatch|unsupported_claim|internal_inconsistency|missing_info|policy_violation",
      "severity": "critical|major|minor",
      "section": "exact section key from the listing above",
      "quote": "exact verbatim substring from that section",
      "spec_path": "dot.notation.path in spec sheet if applicable, else null",
      "policy_id": "policy ID (e.g. P2, P9) if applicable, else null",
      "target_section": "for internal_inconsistency only: the other contradicting section key, else null",
      "target_quote": "for internal_inconsistency only: exact verbatim substring from target_section, else null",
      "explanation": "clear explanation",
      "suggested_fix": "specific correction",
      "confidence_score": 0.90
    }}
  ]
}}

If no additional issues exist, return: {{"findings": []}}
"""

REPAIR_PROMPT_TEMPLATE = """The following finding(s) failed quote verification because the quote was not found verbatim in the claimed section.
Fix each quote so it is an EXACT verbatim substring of the claimed section, or omit the finding if it is not actually in the listing.

## Listing Sections
{listing_text}

## Failing Findings
{failing_json}

Return ONLY valid JSON with the same schema: {{"findings": [...]}}
"""
