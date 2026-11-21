from langchain_core.embeddings import Embeddings

from app.config import Settings


class LocalMultilingualEmbeddings(Embeddings):
    """Local embeddings keep RAG available when a hosted LLM reaches its quota."""

    def __init__(self, model_name: str, cache_dir: str):
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._model = None

    def _get_model(self):
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name, cache_dir=self.cache_dir)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._get_model().passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(self._get_model().query_embed(text)).tolist()


def create_embeddings(settings: Settings) -> LocalMultilingualEmbeddings:
    return LocalMultilingualEmbeddings(
        model_name=settings.local_embedding_model,
        cache_dir=str(settings.vector_dir.parent / "embeddings"),
    )
