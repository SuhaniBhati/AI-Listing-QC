"""Tests for QCAgent, output_parser, and Groq/Mock AI client."""

from app.agents.groq_client import MockAIClient, get_ai_client
from app.agents.output_parser import parse_llm_response
from app.agents.qc_agent import qc_agent
from app.services.parser_service import listing_parser


def test_mock_ai_mode_returns_findings(sample_listing_text, sample_spec_dict):
    client = get_ai_client()
    assert isinstance(client, MockAIClient)

    parsed = listing_parser.parse(sample_listing_text)
    findings = qc_agent.run(parsed, sample_spec_dict, "NVB-X2-BLK")
    assert len(findings) >= 5
    for f in findings:
        assert len(f.evidence) >= 1
        assert 0.0 <= f.confidence_score <= 1.0


def test_output_parser_handles_malformed_json():
    valid, errors = parse_llm_response("This is not JSON at all", "LST-1")
    assert valid == []
    assert len(errors) > 0


def test_output_parser_filters_invalid_findings():
    raw = '''{
      "findings": [
        {
          "category": "unsupported_claim",
          "severity": "major",
          "listing_location": {"section": "about_this_item", "quote": "Alexa"},
          "evidence": [{"source": "spec_sheet", "path": "compatibility.alexa", "value": false}],
          "explanation": "Valid finding",
          "suggested_fix": "Remove Alexa",
          "confidence_score": 0.9
        },
        {
          "category": "invalid_category",
          "severity": "major",
          "listing_location": {"section": "title", "quote": "Bad"},
          "evidence": [{"source": "spec_sheet", "path": "brand", "value": "X"}],
          "explanation": "Invalid category",
          "suggested_fix": "Fix",
          "confidence_score": 0.9
        }
      ]
    }'''
    valid, errors = parse_llm_response(raw, "LST-1")
    assert len(valid) == 1
    assert len(errors) == 1
    assert valid[0].finding_id == "LST-1-F-0001"
