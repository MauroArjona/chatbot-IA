from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.config import Settings


class GeminiEmbeddings(Embeddings):
    """Use Gemini's hosted embedding API for documents and retrieval queries."""

    def __init__(self, model_name: str, api_key: str):
        self._client = GoogleGenerativeAIEmbeddings(
            model=model_name,
            google_api_key=api_key,
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._client.embed_documents(texts, task_type="RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._client.embed_query(text, task_type="RETRIEVAL_QUERY")


def create_embeddings(settings: Settings) -> GeminiEmbeddings:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is required for embeddings")
    return GeminiEmbeddings(
        model_name=settings.gemini_embedding_model,
        api_key=settings.gemini_api_key,
    )
