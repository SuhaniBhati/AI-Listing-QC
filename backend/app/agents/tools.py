"""Tool wrappers and Groq tool schemas exposed to the QC agent."""

from __future__ import annotations

from typing import Any

from app.services.retrieval_service import get_listing_rules, get_spec_field, search_policy


AGENT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_spec_field",
            "description": "Look up a specification field by dot-notation path in the seller's spec sheet.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Dot-notation path, e.g. 'battery.total_with_case_hours' or 'compatibility.alexa'",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_policy",
            "description": "Search the marketplace content policy and listing rules by keyword or policy ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query, e.g. 'waterproof', 'P4', 'medical claim'",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_listing_rules",
            "description": "Return the machine-readable listing_rules.yaml thresholds and prohibited phrases.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_deterministic_checks",
            "description": "Run deterministic Python validators on the listing and return already-detected rule findings.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
]


def tool_get_spec_field(spec_sheet: dict[str, Any], path: str) -> dict[str, Any]:
    """Retrieve a spec field by dot-notation path."""
    return get_spec_field(spec_sheet, path)


def tool_search_policy(query: str) -> list[dict[str, Any]]:
    """Search the marketplace policy documents."""
    return search_policy(query)


def tool_get_listing_rules() -> dict[str, Any]:
    """Return the full listing_rules.yaml config."""
    return get_listing_rules()


def tool_run_deterministic_checks(
    parsed_listing: Any,
    spec_sheet: dict[str, Any],
    listing_id: str,
) -> list[dict[str, Any]]:
    """Run deterministic validators and return compact finding summaries."""
    from app.services.deterministic_validator import deterministic_validator

    protos = deterministic_validator.validate(parsed_listing, spec_sheet, listing_id)
    return [
        {
            "category": p["category"].value if hasattr(p["category"], "value") else str(p["category"]),
            "severity": p["severity"].value if hasattr(p["severity"], "value") else str(p["severity"]),
            "section": p.get("listing_location", {}).get("section", "unknown"),
            "quote": p.get("listing_location", {}).get("quote", ""),
            "explanation": p.get("explanation", ""),
        }
        for p in protos
    ]
