from langgraph.graph import END, START, StateGraph

from app.agents.nodes import make_answer_node, make_classifier, make_knowledge_search, make_web_search
from app.agents.state import AgentState
from app.config import Settings
from app.rag.embeddings import create_embeddings
from app.services.model_provider import create_chat_models


def build_graph(settings: Settings):
    primary, fallback = create_chat_models(settings)
    embeddings = create_embeddings(settings)
    workflow = StateGraph(AgentState)
    workflow.add_node("classify", make_classifier(primary, fallback))
    workflow.add_node("search_knowledge", make_knowledge_search(settings, embeddings))
    workflow.add_node("search_web", make_web_search(settings))
    workflow.add_node("answer", make_answer_node(primary, fallback))
    workflow.add_edge(START, "classify")
    workflow.add_conditional_edges(
        "classify",
        lambda state: state["route"],
        {"knowledge": "search_knowledge", "web": "search_web", "general": "answer"},
    )
    workflow.add_edge("search_knowledge", "answer")
    workflow.add_edge("search_web", "answer")
    workflow.add_edge("answer", END)
    return workflow.compile()
