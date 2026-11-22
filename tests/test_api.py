import asyncio
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.main import app, settings

settings.client_api_keys.update({
    "python-site": "test-python-site-key",
    "vue-node": "test-vue-node-key",
})

PYTHON_HEADERS = {"Authorization": "Bearer test-python-site-key"}


def request(method: str, path: str, **kwargs):
    async def send():
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_health_is_public():
    response = request("GET", "/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_api_key_is_rejected():
    response = request("POST", "/api/v1/chat", json={"message": "hola"})
    assert response.status_code == 401


def test_invalid_api_key_is_rejected():
    response = request(
        "POST",
        "/api/v1/chat",
        headers={"Authorization": "Bearer invalid"},
        json={"message": "hola"},
    )
    assert response.status_code == 401


def test_empty_message_is_rejected():
    response = request("POST", "/api/v1/chat", headers=PYTHON_HEADERS, json={"message": ""})
    assert response.status_code == 422


def test_oversized_message_is_rejected():
    response = request("POST", "/api/v1/chat", headers=PYTHON_HEADERS, json={"message": "x" * 4001})
    assert response.status_code == 413


def test_client_cannot_choose_another_site():
    response = request(
        "POST",
        "/api/v1/chat",
        headers=PYTHON_HEADERS,
        json={"site_id": "vue-node", "message": "hola"},
    )
    assert response.status_code == 422


def test_unconfigured_origin_is_rejected():
    response = request(
        "POST",
        "/api/v1/chat",
        headers={**PYTHON_HEADERS, "Origin": "https://unknown.example"},
        json={"message": "hola"},
    )
    assert response.status_code == 403


def test_api_key_selects_its_site(monkeypatch):
    def fake_ask(site, question, session_id=None):
        return {
            "answer": "respuesta de prueba",
            "sources": [],
            "session_id": session_id or uuid4(),
            "site_id": site.id,
        }

    monkeypatch.setattr(app.state.chat_service, "ask", fake_ask)
    response = request("POST", "/api/v1/chat", headers=PYTHON_HEADERS, json={"message": "hola"})
    assert response.status_code == 200
    assert response.json()["site_id"] == "python-site"


def test_clear_session_requires_authentication():
    response = request("DELETE", f"/api/v1/chat/{uuid4()}")
    assert response.status_code == 401


def test_clear_session_is_site_scoped(monkeypatch):
    cleared = []

    def fake_clear(site, session_id):
        cleared.append((site.id, session_id))

    monkeypatch.setattr(app.state.chat_service, "clear_session", fake_clear)
    session_id = uuid4()
    response = request(
        "DELETE", f"/api/v1/chat/{session_id}", headers=PYTHON_HEADERS
    )
    assert response.status_code == 204
    assert cleared == [("python-site", session_id)]
