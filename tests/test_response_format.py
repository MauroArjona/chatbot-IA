from app.agents.nodes import _response_text


def test_response_text_extracts_text_and_drops_provider_metadata():
    content = [
        {
            "type": "text",
            "text": "Respuesta para el visitante.",
            "index": 0,
            "extras": {"signature": "provider-only-metadata"},
        }
    ]

    answer = _response_text(content)

    assert answer == "Respuesta para el visitante."
    assert "index" not in answer
    assert "signature" not in answer


def test_response_text_keeps_plain_text_content():
    assert _response_text("Respuesta normal") == "Respuesta normal"
