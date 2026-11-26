from app.agents.nodes import _response_text


def test_response_text_extracts_text_and_drops_provider_metadata():
    content = [
        {
            "type": "text",
            "text": "La plataforma es pública.",
            "index": 0,
            "extras": {"signature": "provider-only-secret"},
        },
        {"type": "image", "data": "provider-only-payload"},
    ]

    answer = _response_text(content)

    assert answer == "La plataforma es pública."
    assert "index" not in answer
    assert "signature" not in answer


def test_response_text_keeps_plain_text_content():
    assert _response_text("Respuesta normal") == "Respuesta normal"
