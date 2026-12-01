import asyncio
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.main import app, settings

settings.client_api_keys.update({
    "sur-en-precios": "test-sur-en-precios-key",
    "vue-node": "test-vue-node-key",
})

SUR_HEADERS = {"Authorization": "Bearer test-sur-en-precios-key"}
PUBLIC_HEADERS = {"Origin": "https://chatbot-ia-9cei.onrender.com"}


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
    response = request("POST", "/api/v1/chat", headers=SUR_HEADERS, json={"message": ""})
    assert response.status_code == 422


def test_oversized_message_is_rejected():
    response = request("POST", "/api/v1/chat", headers=SUR_HEADERS, json={"message": "x" * 4001})
    assert response.status_code == 413


def test_client_cannot_choose_another_site():
    response = request(
        "POST",
        "/api/v1/chat",
        headers=SUR_HEADERS,
        json={"site_id": "vue-node", "message": "hola"},
    )
    assert response.status_code == 422


def test_unconfigured_origin_is_rejected():
    response = request(
        "POST",
        "/api/v1/chat",
        headers={**SUR_HEADERS, "Origin": "https://unknown.example"},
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
    response = request("POST", "/api/v1/chat", headers=SUR_HEADERS, json={"message": "hola"})
    assert response.status_code == 200
    assert response.json()["site_id"] == "sur-en-precios"


def test_public_chat_returns_site_answer_without_exposing_api_key(monkeypatch):
    def fake_ask(site, question, session_id=None):
        return {
            "answer": f"Respuesta para: {question}",
            "sources": [{"title": "Ayuda", "url": "https://surenprecios.unp.edu.ar/ayuda"}],
            "session_id": session_id or uuid4(),
            "site_id": site.id,
        }

    monkeypatch.setattr(app.state.chat_service, "ask", fake_ask)
    monkeypatch.setattr(settings, "client_api_keys", {})
    response = request(
        "POST",
        "/api/v1/public/chat",
        headers=PUBLIC_HEADERS,
        json={"message": "¿Cómo funciona Sur en Precios?"},
    )
    assert response.status_code == 200
    assert response.json()["answer"] == "Respuesta para: ¿Cómo funciona Sur en Precios?"
    assert response.json()["site_id"] == "sur-en-precios"
    assert response.json()["sources"][0]["title"] == "Ayuda"


def test_public_chat_rejects_unlisted_origin():
    response = request(
        "POST",
        "/api/v1/public/chat",
        headers={"Origin": "https://unknown.example"},
        json={"message": "hola"},
    )
    assert response.status_code == 403


def test_public_chat_clears_the_site_session(monkeypatch):
    cleared = []
    session_id = uuid4()

    def fake_clear(site, cleared_session_id):
        cleared.append((site.id, cleared_session_id))

    monkeypatch.setattr(app.state.chat_service, "clear_session", fake_clear)
    response = request(
        "DELETE",
        f"/api/v1/public/chat?session_id={session_id}",
        headers=PUBLIC_HEADERS,
    )
    assert response.status_code == 204
    assert cleared == [("sur-en-precios", session_id)]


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
        "DELETE", f"/api/v1/chat/{session_id}", headers=SUR_HEADERS
    )
    assert response.status_code == 204
    assert cleared == [("sur-en-precios", session_id)]
