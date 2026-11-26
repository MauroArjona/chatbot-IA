"""LangGraph Studio entrypoint, fixed to one site per local Studio session."""

from pathlib import Path

from app.agents.graph import build_graph
from app.config import get_settings
from app.sites import load_sites

settings = get_settings()
root = Path(__file__).resolve().parent.parent
sites_config = settings.sites_config if settings.sites_config.is_absolute() else root / settings.sites_config
documents_dir = settings.documents_dir if settings.documents_dir.is_absolute() else root / settings.documents_dir
sites = load_sites(sites_config.resolve(), documents_dir.resolve())

site_id = settings.langgraph_studio_site_id
if not site_id:
    site_id = "sur-en-precios" if "sur-en-precios" in sites else next(iter(sites))
if site_id not in sites:
    raise ValueError(f"LANGGRAPH_STUDIO_SITE_ID is not configured in sites.json: {site_id}")

graph = build_graph(settings, fixed_site=sites[site_id])
