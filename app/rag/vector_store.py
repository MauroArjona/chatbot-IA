from __future__ import annotations

import hashlib
from pathlib import Path
from threading import RLock
from typing import TYPE_CHECKING

from app.rag.embeddings import LocalMultilingualEmbeddings

from app.sites import Site

if TYPE_CHECKING:
    from langchain_chroma import Chroma

_stores: dict[tuple[str, str], Chroma] = {}
_stores_lock = RLock()


def _sync_site_documents(store: Chroma, site: Site) -> None:
    from app.rag.document_loader import load_site_documents

    chunks = load_site_documents(site.documents_dir)
    desired = [
        (
            hashlib.sha256(
                (
                    f"{document.metadata.get('source', '')}\0{index}\0"
                    f"{document.page_content}"
                ).encode("utf-8")
            ).hexdigest(),
            document,
        )
        for index, document in enumerate(chunks)
    ]
    existing_ids = set(store.get(include=["metadatas"]).get("ids", []))
    desired_ids = {document_id for document_id, _ in desired}

    stale_ids = existing_ids - desired_ids
    if stale_ids:
        store.delete(ids=list(stale_ids))

    missing = [
        (document_id, document)
        for document_id, document in desired
        if document_id not in existing_ids
    ]
    if missing:
        store.add_documents(
            [document for _, document in missing],
            ids=[document_id for document_id, _ in missing],
        )


def open_site_store(site: Site, embeddings: LocalMultilingualEmbeddings, storage_dir: Path) -> Chroma:
    """Open the site's index and sync it to the current Markdown/text files."""
    from langchain_chroma import Chroma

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
            _stores[key] = store
        store = _stores[key]
        _sync_site_documents(store, site)
        return store
