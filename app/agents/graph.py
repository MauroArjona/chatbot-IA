from langgraph.graph import END, START, StateGraph

from app.agents.nodes import make_answer_node, make_classifier, make_history_node, make_knowledge_search, make_web_search
from app.agents.state import AgentState
from app.config import Settings
from app.rag.embeddings import create_embeddings
from app.services.model_provider import create_chat_models
from app.sites import Site


def build_graph(settings: Settings, fixed_site: Site | None = None):
    primary, fallbacks = create_chat_models(settings)
    embeddings = create_embeddings(settings)
    workflow = StateGraph(AgentState)
    workflow.add_node("classify", make_classifier(primary, fallbacks, fixed_site))
    workflow.add_node("search_knowledge", make_knowledge_search(settings, embeddings, fixed_site))
    workflow.add_node("search_web", make_web_search(settings))
    workflow.add_node("answer", make_answer_node(primary, fallbacks, fixed_site))
    workflow.add_edge(START, "classify")
    workflow.add_conditional_edges(
        "classify",
        lambda state: state["route"],
        {"knowledge": "search_knowledge", "web": "search_web", "general": "answer"},
    )
    workflow.add_edge("search_knowledge", "answer")
    workflow.add_edge("search_web", "answer")
    if fixed_site is None:
        workflow.add_edge("answer", END)
        return workflow.compile()

    workflow.add_node("remember_history", make_history_node())
    workflow.add_edge("answer", "remember_history")
    workflow.add_edge("remember_history", END)
    # LangGraph API provides the checkpointer for Studio/dev threads itself.
    return workflow.compile()
