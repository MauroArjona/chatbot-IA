"""Bounded, process-local short-term conversation memory."""

from __future__ import annotations

from threading import RLock
from time import monotonic
from uuid import UUID


class ConversationMemory:
    def __init__(self, ttl_seconds: int = 3600, max_messages: int = 10, max_sessions: int = 1000):
        if ttl_seconds < 1 or max_messages < 2 or max_sessions < 1:
            raise ValueError("Conversation memory limits must be positive")
        self.ttl_seconds = ttl_seconds
        self.max_messages = max_messages
        self.max_sessions = max_sessions
        self._sessions: dict[tuple[str, UUID], tuple[float, list[dict[str, str]]]] = {}
        self._lock = RLock()

    def history(self, site_id: str, session_id: UUID) -> list[dict[str, str]]:
        now = monotonic()
        key = (site_id, session_id)
        with self._lock:
            self._remove_expired(now)
            entry = self._sessions.get(key)
            if entry is None:
                return []
            _, messages = entry
            self._sessions[key] = (now, messages)
            return list(messages)

    def append(self, site_id: str, session_id: UUID, question: str, answer: str) -> None:
        now = monotonic()
        key = (site_id, session_id)
        with self._lock:
            self._remove_expired(now)
            messages = list(self._sessions.get(key, (now, []))[1])
            messages.extend(({"role": "user", "content": question}, {"role": "assistant", "content": answer}))
            messages = messages[-self.max_messages :]
            self._sessions[key] = (now, messages)
            while len(self._sessions) > self.max_sessions:
                oldest = min(self._sessions, key=lambda item: self._sessions[item][0])
                del self._sessions[oldest]

    def clear(self, site_id: str, session_id: UUID) -> None:
        with self._lock:
            self._sessions.pop((site_id, session_id), None)

    def _remove_expired(self, now: float) -> None:
        expired = [key for key, (last_seen, _) in self._sessions.items() if now - last_seen >= self.ttl_seconds]
        for key in expired:
            del self._sessions[key]
