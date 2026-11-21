from app.agents.graph import build_graph
from app.config import Settings


def test_graph_compiles_without_external_requests():
    graph = build_graph(Settings(gemini_api_key="test-key"))
    assert graph is not None


def test_graph_compiles_with_deepseek_fallback_configured():
    graph = build_graph(Settings(gemini_api_key="test-gemini", deepseek_api_key="test-deepseek"))
    assert graph is not None
