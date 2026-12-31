from typing import Literal, TypedDict

from langchain_core.documents import Document

from app.sites import Site


class AgentState(TypedDict, total=False):
    question: str
    history: list[dict[str, str]]
    site: Site
    route: Literal["knowledge", "catalog", "web", "general"]
    catalog_query: str
    catalog_section: str
    catalog_overview: bool
    catalog_size: str
    add_to_cart: bool
    requested_quantity: int
    catalog_products: list[dict]
    catalog_categories: list[str]
    products: list[dict]
    documents: list[Document]
    web_results: list[dict]
    answer: str
    sources: list[dict]
