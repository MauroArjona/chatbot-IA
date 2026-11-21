from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_site_is_rejected():
    response = client.post("/api/v1/chat", json={"site_id": "unknown", "message": "hello"})
    assert response.status_code == 404


def test_empty_message_is_rejected():
    response = client.post("/api/v1/chat", json={"site_id": "vue-node", "message": ""})
    assert response.status_code == 422


def test_oversized_message_is_rejected():
    response = client.post("/api/v1/chat", json={"site_id": "vue-node", "message": "x" * 4001})
    assert response.status_code == 413


def test_unconfigured_origin_is_rejected():
    response = client.post(
        "/api/v1/chat",
        headers={"Origin": "https://unknown.example"},
        json={"site_id": "vue-node", "message": "hello"},
    )
    assert response.status_code == 403
