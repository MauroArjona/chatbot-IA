from uuid import uuid4

from app.services.conversation_memory import ConversationMemory


def test_history_is_bounded_to_last_messages():
    memory = ConversationMemory(max_messages=4)
    session_id = uuid4()
    for index in range(3):
        memory.append("site-a", session_id, f"question {index}", f"answer {index}")
    assert memory.history("site-a", session_id) == [
        {"role": "user", "content": "question 1"},
        {"role": "assistant", "content": "answer 1"},
        {"role": "user", "content": "question 2"},
        {"role": "assistant", "content": "answer 2"},
    ]


def test_history_is_isolated_by_site_and_session():
    memory = ConversationMemory()
    session_id = uuid4()
    memory.append("site-a", session_id, "private to A", "answer")
    assert memory.history("site-b", session_id) == []
    assert memory.history("site-a", uuid4()) == []


def test_clear_removes_only_requested_site_session():
    memory = ConversationMemory()
    session_id = uuid4()
    memory.append("site-a", session_id, "question", "answer")
    memory.append("site-b", session_id, "other question", "other answer")
    memory.clear("site-a", session_id)
    assert memory.history("site-a", session_id) == []
    assert memory.history("site-b", session_id)


def test_expired_session_is_removed(monkeypatch):
    import app.services.conversation_memory as module

    ticks = iter((1.0, 4.0))
    monkeypatch.setattr(module, "monotonic", lambda: next(ticks))
    memory = ConversationMemory(ttl_seconds=2)
    session_id = uuid4()
    memory.append("site-a", session_id, "question", "answer")
    assert memory.history("site-a", session_id) == []
