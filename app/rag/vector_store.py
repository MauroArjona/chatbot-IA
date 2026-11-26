from __future__ import annotations

from pathlib import Path
from threading import RLock
from typing import TYPE_CHECKING

from app.rag.embeddings import LocalMultilingualEmbeddings

from app.sites import Site

if TYPE_CHECKING:
    from langchain_chroma import Chroma

_stores: dict[tuple[str, str], Chroma] = {}
_stores_lock = RLock()


def open_site_store(site: Site, embeddings: LocalMultilingualEmbeddings, storage_dir: Path) -> Chroma:
    from langchain_chroma import Chroma
    from langchain_core.documents import Document
    from app.rag.document_loader import load_site_documents

    key = (site.id, str(storage_dir.resolve()))
    with _stores_lock:
        if key not in _stores:
            store = Chroma(
                # Version the collection so old indexes created with Chroma's
                # default squared-L2 metric are not reused for cosine scores.
                collection_name=f"site_{site.id}_cosine_v2",
                embedding_function=embeddings,
                persist_directory=str(storage_dir),
                collection_metadata={"hnsw:space": "cosine"},
            )
            chunks: list[Document] = load_site_documents(site.documents_dir)
            if chunks and not store.get().get("ids"):
                store.add_documents(chunks)
            _stores[key] = store
        return _stores[key]
