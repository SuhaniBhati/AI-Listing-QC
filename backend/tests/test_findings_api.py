"""API tests for /api/findings and /api/listings/{id}/findings endpoints."""

import json


def test_findings_retrieval_and_filtering(client, sample_listing_text, sample_spec_dict):
    check_resp = client.post(
        "/api/listings/check",
        files={
            "listing_file": ("listing.md", sample_listing_text.encode("utf-8"), "text/markdown"),
            "spec_file": ("spec_sheet.json", json.dumps(sample_spec_dict).encode("utf-8"), "application/json"),
        },
    )
    assert check_resp.status_code == 200
    findings = check_resp.json()["findings"]
    first_id = findings[0]["finding_id"]

    # Get single finding
    single = client.get(f"/api/findings/{first_id}")
    assert single.status_code == 200
    assert single.json()["finding_id"] == first_id

    # Filter by severity=critical
    crit = client.get("/api/listings/NVB-X2-BLK/findings?severity=critical")
    assert crit.status_code == 200
    assert len(crit.json()) >= 1
    assert all(f["severity"] == "critical" for f in crit.json())

    # Filter by category=policy_violation
    pol = client.get("/api/listings/NVB-X2-BLK/findings?category=policy_violation")
    assert pol.status_code == 200
    assert all(f["category"] == "policy_violation" for f in pol.json())


def test_finding_not_found(client):
    resp = client.get("/api/findings/NONEXISTENT-F-9999")
    assert resp.status_code == 404
