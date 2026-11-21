from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def load_site_documents(directory: Path) -> list[Document]:
    if not directory.exists():
        return []
    documents: list[Document] = []
    for path in sorted(directory.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".md", ".txt"}:
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            if content.strip():
                documents.append(Document(page_content=content, metadata={"source": str(path)}))
    return RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120).split_documents(documents)
