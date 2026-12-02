from app.config import Settings
from app.rag import embeddings


def test_gemini_embeddings_use_document_and_query_task_types(monkeypatch):
    calls = []

    class FakeGeminiEmbeddings:
        def __init__(self, **kwargs):
            calls.append(("init", kwargs))

        def embed_documents(self, texts, *, task_type):
            calls.append(("documents", texts, task_type))
            return [[1.0, 0.0] for _ in texts]

        def embed_query(self, text, *, task_type):
            calls.append(("query", text, task_type))
            return [1.0, 0.0]

    monkeypatch.setattr(embeddings, "GoogleGenerativeAIEmbeddings", FakeGeminiEmbeddings)
    provider = embeddings.create_embeddings(
        Settings(_env_file=None, gemini_api_key="test-key")
    )

    assert provider.embed_documents(["doc"]) == [[1.0, 0.0]]
    assert provider.embed_query("question") == [1.0, 0.0]
    assert calls == [
        ("init", {"model": "gemini-embedding-001", "google_api_key": "test-key"}),
        ("documents", ["doc"], "RETRIEVAL_DOCUMENT"),
        ("query", "question", "RETRIEVAL_QUERY"),
    ]


def test_gemini_embeddings_require_api_key():
    try:
        embeddings.create_embeddings(Settings(_env_file=None))
    except RuntimeError as exc:
        assert "GEMINI_API_KEY" in str(exc)
    else:
        raise AssertionError("Expected missing Gemini key to be rejected")
