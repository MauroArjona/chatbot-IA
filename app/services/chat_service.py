import logging
from uuid import UUID, uuid4

from app.agents.graph import build_graph
from app.config import Settings
from app.sites import Site
from app.services.conversation_memory import ConversationMemory

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._graph = None
        self._memory = ConversationMemory(
            ttl_seconds=settings.conversation_ttl_seconds,
            max_messages=settings.conversation_max_messages,
            max_sessions=settings.conversation_max_sessions,
        )

    def ask(self, site: Site, question: str, session_id: UUID | None = None) -> dict:
        if self._graph is None:
            self._graph = build_graph(self.settings)
        resolved_session_id = session_id or uuid4()
        history = self._memory.history(site.id, resolved_session_id)
        try:
            result = self._graph.invoke({"question": question, "site": site, "history": history})
        except Exception as exc:
            logger.error("Chat execution failed: %s", type(exc).__name__)
            raise RuntimeError("The assistant could not answer right now") from exc
        self._memory.append(site.id, resolved_session_id, question, result["answer"])
        return {
            "answer": result["answer"],
            "sources": result.get("sources", []),
            "products": result.get("products", []),
            "add_to_cart": result.get("add_to_cart", False),
            "requested_quantity": result.get("requested_quantity", 1),
            "session_id": resolved_session_id,
            "site_id": site.id,
        }

    def clear_session(self, site: Site, session_id: UUID) -> None:
        self._memory.clear(site.id, session_id)
