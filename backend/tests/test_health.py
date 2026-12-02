"""Tests for health and root endpoints."""


def test_root_endpoint(client):
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert "message" in data
    assert data["health"] == "/api/health"


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("healthy", "degraded")
    assert data["mock_ai"] is True
    assert "GROQ_API_KEY" not in str(data)
