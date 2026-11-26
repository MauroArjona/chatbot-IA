from pathlib import Path

from langchain_core.embeddings import Embeddings

from app.rag.vector_store import open_site_store
from app.sites import Site


class FixedEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0, 0.0]


def test_new_site_collection_uses_cosine_and_indexes_documents(tmp_path: Path):
    documents_dir = tmp_path / "documents"
    documents_dir.mkdir()
    (documents_dir / "manual.md").write_text("Guía de uso del sitio", encoding="utf-8")
    site = Site("test-site", "Test", (), documents_dir)

    store = open_site_store(site, FixedEmbeddings(), tmp_path / "chroma")
    matches = store.similarity_search_with_relevance_scores("guía de uso", k=1)

    assert store._collection.metadata == {"hnsw:space": "cosine"}
    assert len(matches) == 1
    assert matches[0][1] >= 0.25
