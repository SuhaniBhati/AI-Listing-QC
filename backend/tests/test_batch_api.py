"""API tests for /api/batch endpoints and SSE streaming."""

import json
from tests.conftest import TestingSessionLocal


def test_batch_create_status_and_sse(client, monkeypatch, sample_listing_text, sample_spec_dict):
    # Ensure batch background task uses the isolated test_qc schema
    monkeypatch.setattr("app.api.endpoints.batch.SessionLocal", TestingSessionLocal)

    payload = {
        "products": [
            {
                "listing_content": sample_listing_text,
                "spec_sheet": sample_spec_dict,
                "product_id": "BATCH-SKU-1",
            },
            {
                "listing_content": "# AquaLife Bottle\n\n## Warranty\n1 year\n\n## In the Box\n- Bottle\n\n## Country of Origin\nIndia",
                "spec_sheet": {"brand": "AquaLife", "sku": "BATCH-SKU-2"},
                "product_id": "BATCH-SKU-2",
            },
        ]
    }

    create_resp = client.post("/api/batch/check", json=payload)
    assert create_resp.status_code == 200
    batch_id = create_resp.json()["batch_id"]
    assert create_resp.json()["total_products"] == 2

    status_resp = client.get(f"/api/batch/{batch_id}")
    assert status_resp.status_code == 200
    assert status_resp.json()["batch_id"] == batch_id

    # SSE stream should emit events and terminate upon completion
    with client.stream("GET", f"/api/batch/{batch_id}/events") as sse_resp:
        assert sse_resp.status_code == 200
        events = []
        for line in sse_resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
        assert len(events) >= 1
        assert events[-1]["completed"] is True
        assert events[-1]["processed_products"] == 2


def test_batch_exceeding_max_size_rejected(client):
    products = [
        {"listing_content": "# X", "spec_sheet": {"brand": "X"}, "product_id": f"P-{i}"}
        for i in range(51)
    ]
    resp = client.post("/api/batch/check", json={"products": products})
    assert resp.status_code == 422


def test_batch_sse_falls_back_to_db_when_not_in_memory(client, db_session):
    from app.repositories.batch_repository import batch_repository
    from app.services.batch_service import _batch_progress

    bid = "BATCH-DB-FALLBACK-1"
    batch = batch_repository.create(db_session, batch_id=bid, total_products=3)
    batch_repository.update(db_session, batch, processed_products=3, successful_products=3, status="completed")
    _batch_progress.pop(bid, None)

    with client.stream("GET", f"/api/batch/{bid}/events") as sse_resp:
        assert sse_resp.status_code == 200
        events = [json.loads(line[6:]) for line in sse_resp.iter_lines() if line.startswith("data: ")]
        assert len(events) == 1
        assert events[0]["batch_id"] == bid
        assert events[0]["status"] == "completed"
        assert events[0]["completed"] is True


def test_startup_marks_stale_running_batches_interrupted(db_session):
    from app.repositories.batch_repository import batch_repository

    j1 = batch_repository.create(db_session, batch_id="BATCH-STALE-1", total_products=2)
    batch_repository.update(db_session, j1, status="processing")
    j2 = batch_repository.create(db_session, batch_id="BATCH-DONE-1", total_products=1)
    batch_repository.mark_completed(db_session, j2)

    count = batch_repository.mark_stale_interrupted(db_session)
    assert count == 1
    assert batch_repository.get_by_batch_id(db_session, "BATCH-STALE-1").status == "interrupted"
    assert batch_repository.get_by_batch_id(db_session, "BATCH-DONE-1").status == "completed"
