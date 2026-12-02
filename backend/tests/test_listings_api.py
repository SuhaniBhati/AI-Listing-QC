"""API tests for /api/listings endpoints."""

import json


def _upload_sample(client, sample_listing_text, sample_spec_dict):
    return client.post(
        "/api/listings/check",
        files={
            "listing_file": ("listing.md", sample_listing_text.encode("utf-8"), "text/markdown"),
            "spec_file": ("spec_sheet.json", json.dumps(sample_spec_dict).encode("utf-8"), "application/json"),
        },
    )


def test_check_listing_endpoint(client, sample_listing_text, sample_spec_dict):
    resp = _upload_sample(client, sample_listing_text, sample_spec_dict)
    assert resp.status_code == 200
    data = resp.json()
    assert data["listing_id"] == "NVB-X2-BLK"
    assert data["qc_status"] == "blocked"
    assert data["processing_status"] == "completed"
    assert data["summary"]["total"] >= 5
    assert len(data["findings"]) == data["summary"]["total"]


def test_list_listings_pagination(client, sample_listing_text, sample_spec_dict):
    _upload_sample(client, sample_listing_text, sample_spec_dict)
    resp = client.get("/api/listings?page=1&per_page=10")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 1
    assert data["meta"]["total"] == 1


def test_get_listing_detail_and_delete(client, sample_listing_text, sample_spec_dict):
    _upload_sample(client, sample_listing_text, sample_spec_dict)

    resp = client.get("/api/listings/NVB-X2-BLK")
    assert resp.status_code == 200
    assert resp.json()["listing_id"] == "NVB-X2-BLK"
    assert len(resp.json()["findings"]) >= 5

    del_resp = client.delete("/api/listings/NVB-X2-BLK")
    assert del_resp.status_code == 204

    resp_after = client.get("/api/listings/NVB-X2-BLK")
    assert resp_after.status_code == 404
