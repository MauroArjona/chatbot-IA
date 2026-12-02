from typing import Literal, TypedDict

from langchain_core.documents import Document

from app.sites import Site


class AgentState(TypedDict, total=False):
    question: str
    history: list[dict[str, str]]
    site: Site
    route: Literal["knowledge", "web", "general"]
    web_query: str
    documents: list[Document]
    web_results: list[dict]
    answer: str
    sources: list[dict]
