import logging
from uuid import UUID, uuid4

from app.agents.graph import build_graph
from app.config import Settings
from app.sites import Site

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._graph = None

    def ask(self, site: Site, question: str, session_id: UUID | None = None) -> dict:
        if self._graph is None:
            self._graph = build_graph(self.settings)
        try:
            result = self._graph.invoke({"question": question, "site": site})
        except Exception as exc:
            logger.error("Chat execution failed: %s", type(exc).__name__)
            raise RuntimeError("The assistant could not answer right now") from exc
        return {
            "answer": result["answer"],
            "sources": result.get("sources", []),
            "session_id": session_id or uuid4(),
            "site_id": site.id,
        }
