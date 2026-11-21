from pathlib import Path

from langchain_core.documents import Document
from app.rag.embeddings import LocalMultilingualEmbeddings

from app.rag.vector_store import open_site_store
from app.sites import Site


def search_site_knowledge(site: Site, embeddings: LocalMultilingualEmbeddings, vector_dir: Path, query: str) -> list[Document]:
    store = open_site_store(site, embeddings, vector_dir)
    matches = store.similarity_search_with_relevance_scores(query, k=4)
    return [document for document, score in matches if score >= 0.25]
