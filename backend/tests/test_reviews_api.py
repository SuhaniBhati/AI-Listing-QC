"""API tests for /api/findings/{id}/review endpoint."""

import json


def test_review_approve_and_reject(client, sample_listing_text, sample_spec_dict):
    check_resp = client.post(
        "/api/listings/check",
        files={
            "listing_file": ("listing.md", sample_listing_text.encode("utf-8"), "text/markdown"),
            "spec_file": ("spec_sheet.json", json.dumps(sample_spec_dict).encode("utf-8"), "application/json"),
        },
    )
    findings = check_resp.json()["findings"]
    f1_id = findings[0]["finding_id"]
    f2_id = findings[1]["finding_id"]

    # Approve first finding
    r1 = client.patch(
        f"/api/findings/{f1_id}/review",
        json={"decision": "approved", "comment": "Confirmed against spec"},
    )
    assert r1.status_code == 200
    assert r1.json()["decision"] == "approved"
    assert client.get(f"/api/findings/{f1_id}").json()["review_status"] == "approved"

    # Reject second finding
    r2 = client.patch(
        f"/api/findings/{f2_id}/review",
        json={"decision": "rejected", "comment": "False positive"},
    )
    assert r2.status_code == 200
    assert r2.json()["decision"] == "rejected"
    assert client.get(f"/api/findings/{f2_id}").json()["review_status"] == "rejected"


def test_invalid_review_decision_returns_422(client, sample_listing_text, sample_spec_dict):
    check_resp = client.post(
        "/api/listings/check",
        files={
            "listing_file": ("listing.md", sample_listing_text.encode("utf-8"), "text/markdown"),
            "spec_file": ("spec_sheet.json", json.dumps(sample_spec_dict).encode("utf-8"), "application/json"),
        },
    )
    f1_id = check_resp.json()["findings"][0]["finding_id"]

    resp = client.patch(
        f"/api/findings/{f1_id}/review",
        json={"decision": "maybe"},
    )
    assert resp.status_code == 422
