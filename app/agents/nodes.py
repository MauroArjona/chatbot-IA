from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.services.model_provider import use_fallback

from app.agents.prompts import (
    ANSWER_GENERAL,
    ANSWER_KNOWLEDGE,
    ANSWER_WEB,
    CLASSIFIER_SYSTEM,
    RouteDecision,
)
from app.agents.state import AgentState
from app.config import Settings
from app.tools.knowledge_search import search_site_knowledge
from app.tools.web_search import search_web


def _conversation_text(state: AgentState) -> str:
    return "\n".join(
        f"{item['role']}: {item['content']}" for item in state.get("history", [])[-10:]
    )


def _knowledge_question(state: AgentState) -> str:
    history = _conversation_text(state)
    return f"{history}\nuser: {state['question']}" if history else state["question"]


def _response_text(content: str | list) -> str:
    """Keep provider metadata (signatures, block indexes, etc.) out of chat output."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_blocks = [
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ]
        if text_blocks:
            return "\n".join(text_blocks)
    return "No pude generar una respuesta en texto en este momento. Probá de nuevo."


def make_classifier(primary: BaseChatModel, fallbacks: list[BaseChatModel]):
    classifier = primary.with_structured_output(RouteDecision, method="function_calling")
    if fallbacks:
        classifier = classifier.with_fallbacks([
            model.with_structured_output(RouteDecision, method="function_calling")
            for model in fallbacks
        ], exceptions_to_handle=(Exception,))

    def classify(state: AgentState) -> AgentState:
        decision = classifier.invoke([
            SystemMessage(content=CLASSIFIER_SYSTEM),
            *[
                (HumanMessage if item["role"] == "user" else AIMessage)(content=item["content"])
                for item in state.get("history", [])[-10:]
            ],
            HumanMessage(content=state["question"]),
        ])
        return {"route": decision.route}

    return classify


def make_knowledge_search(settings: Settings, embeddings, fixed_site=None):
    def retrieve(state: AgentState) -> AgentState:
        documents = search_site_knowledge(
            fixed_site or state["site"], embeddings, settings.vector_dir, _knowledge_question(state)
        )
        return {"documents": documents}

    return retrieve


def make_web_search(settings: Settings):
    def search(state: AgentState) -> AgentState:
        # Keep prior conversation out of the third-party web search query.
        return {"web_results": search_web(state["question"], settings)}

    return search


def make_answer_node(primary: BaseChatModel, fallbacks: list[BaseChatModel]):
    def answer(state: AgentState) -> AgentState:
        route = state["route"]
        documents = state.get("documents", [])
        results = state.get("web_results", [])
        if route == "knowledge" and not documents:
            return {
                "answer": "No encontré esa información en la documentación disponible de este sitio. Te recomiendo consultar su canal de soporte.",
                "sources": [],
            }
        if route == "web" and not results:
            return {"answer": "No pude obtener resultados web actualizados en este momento. Probá de nuevo más tarde.", "sources": []}

        if route == "knowledge":
            context = "\n\n".join(document.page_content for document in documents)
            system = f"{ANSWER_KNOWLEDGE}\n\nDocumentación:\n{context}"
            sources = [{
                "title": Path(document.metadata.get("source", "Documentación del sitio")).name,
                "url": None,
                "type": "site_documentation",
            } for document in documents]
        elif route == "web":
            context = "\n\n".join(
                f"{item.get('title', '')}: {item.get('content', '')} {item.get('url', '')}"
                for item in results
            )
            system = f"{ANSWER_WEB}\n\nResultados web:\n{context}"
            sources = [{
                "title": item.get("title", "Fuente web"),
                "url": item.get("url"),
                "type": "web",
            } for item in results if item.get("url")]
        else:
            system = ANSWER_GENERAL
            sources = []

        conversation = [
            (HumanMessage if item["role"] == "user" else AIMessage)(content=item["content"])
            for item in state.get("history", [])[-10:]
        ]
        response = use_fallback(primary, fallbacks).invoke([
            SystemMessage(content=system), *conversation, HumanMessage(content=state["question"])
        ])
        return {"answer": _response_text(response.content), "sources": sources}

    return answer


def make_history_node():
    """Append the latest exchange for LangGraph Studio's local thread view."""
    def remember(state: AgentState) -> AgentState:
        messages = [
            *state.get("history", []),
            {"role": "user", "content": state["question"]},
            {"role": "assistant", "content": state["answer"]},
        ]
        return {"history": messages[-10:]}

    return remember
