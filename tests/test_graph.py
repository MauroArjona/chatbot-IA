from pathlib import Path

from app.agents.graph import build_graph
from app.config import Settings
from app.sites import Site


def test_graph_compiles_without_external_requests():
    graph = build_graph(Settings(gemini_api_key="test-key"))
    assert graph is not None


def test_graph_compiles_with_groq_fallback_configured():
    graph = build_graph(Settings(gemini_api_key="test-gemini", groq_api_key="test-groq"))
    assert graph is not None


def test_graph_compiles_with_fixed_site_for_studio():
    site = Site("sur-en-precios", "Sur en Precios", (), Path("documents/python-site"))
    graph = build_graph(Settings(gemini_api_key="test-key"), fixed_site=site)
    assert graph is not None
