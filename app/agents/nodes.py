import re
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableLambda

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
from app.sites import Site
from app.tools.knowledge_search import search_site_knowledge
from app.tools.web_search import search_web


def _conversation_text(state: AgentState) -> str:
    return "\n".join(
        f"{item['role']}: {item['content']}" for item in state.get("history", [])[-10:]
    )


def _knowledge_question(state: AgentState) -> str:
    history = _conversation_text(state)
    return f"{history}\nuser: {state['question']}" if history else state["question"]


def _is_place_followup(question: str) -> bool:
    """Recognize short place/date clarifications that inherit the prior user topic."""
    normalized = " ".join(question.lower().strip().split())
    return len(normalized.split()) <= 10 and bool(
        re.match(r"^(?:y\s+)?(?:(?:hoy|ahora)\s+)?(?:en|para|desde)\b", normalized)
    )


def _web_query(state: AgentState) -> str:
    question = state["question"].strip()
    previous_user_questions = [
        item["content"].strip()
        for item in state.get("history", [])
        if item.get("role") == "user" and item.get("content", "").strip()
    ]
    if previous_user_questions and _is_place_followup(question):
        # Preserve the user's topic, not any possibly incorrect prior assistant answer.
        return f"{previous_user_questions[-1]} {question}"
    return state.get("web_query") or question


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


def _require_text_response(response):
    content = response.content
    if isinstance(content, str) and content.strip():
        return response
    if isinstance(content, list) and any(
        isinstance(block, dict)
        and block.get("type") == "text"
        and isinstance(block.get("text"), str)
        and block["text"].strip()
        for block in content
    ):
        return response
    raise RuntimeError("Model returned an empty response")


def _validate_text_output(model):
    return model | RunnableLambda(_require_text_response)


def _contact_details(site: Site) -> tuple[str, list[dict]]:
    contact = site.contact
    labels = (
        ("email", "Correo"),
        ("instagram", "Instagram"),
        ("phone", "Teléfono"),
        ("hours", "Horario"),
        ("address", "Dirección"),
    )
    lines = [f"- {label}: {contact[key]}" for key, label in labels if contact.get(key)]
    url = contact.get("url")
    if url:
        lines.append(f"- Más información: {url}")
    sources = ([{
        "title": f"Contacto de {site.name}",
        "url": url,
        "type": "site_contact",
    }] if lines else [])
    return "\n".join(lines), sources


def _document_source_title(document) -> str:
    filename = Path(document.metadata.get("source", "")).name
    friendly_titles = {
        "faq.md": "Preguntas frecuentes",
        "manual.md": "Manual de usuario",
    }
    fallback_title = Path(filename).stem.replace("_", " ").replace("-", " ").title()
    return friendly_titles.get(filename.casefold(), fallback_title or "Documentación del sitio")


def _unique_sources(sources: list[dict]) -> list[dict]:
    unique = []
    seen = set()
    for source in sources:
        key = (source.get("type"), source.get("title"), source.get("url"))
        if key not in seen:
            seen.add(key)
            unique.append(source)
    return unique


def make_classifier(
    primary: BaseChatModel,
    fallbacks: list[BaseChatModel],
    fixed_site: Site | None = None,
):
    classifier = primary.with_structured_output(RouteDecision, method="function_calling")
    if fallbacks:
        classifier = classifier.with_fallbacks([
            model.with_structured_output(RouteDecision, method="function_calling")
            for model in fallbacks
        ], exceptions_to_handle=(Exception,))

    def classify(state: AgentState) -> AgentState:
        site = fixed_site or state.get("site")
        classifier_instructions = CLASSIFIER_SYSTEM.format(
            site_name=site.name if site else "sitio actual"
        )
        decision = classifier.invoke([
            SystemMessage(content=classifier_instructions),
            *[
                (HumanMessage if item["role"] == "user" else AIMessage)(content=item["content"])
                for item in state.get("history", [])[-10:]
            ],
            HumanMessage(content=state["question"]),
        ])
        result = {"route": decision.route}
        if decision.route == "web":
            result["web_query"] = getattr(decision, "web_query", None) or ""
        return result

    return classify


def make_knowledge_search(settings: Settings, embeddings, fixed_site: Site | None = None):
    def retrieve(state: AgentState) -> AgentState:
        documents = search_site_knowledge(
            fixed_site or state["site"], embeddings, settings.vector_dir, _knowledge_question(state)
        )
        return {"documents": documents}

    return retrieve


def make_web_search(settings: Settings):
    def search(state: AgentState) -> AgentState:
        return {"web_results": search_web(_web_query(state), settings)}

    return search


def make_answer_node(
    primary: BaseChatModel,
    fallbacks: list[BaseChatModel],
    fixed_site: Site | None = None,
):
    def answer(state: AgentState) -> AgentState:
        route = state["route"]
        site = fixed_site or state.get("site")
        documents = state.get("documents", [])
        results = state.get("web_results", [])
        if route == "knowledge" and not documents:
            contact_text, contact_sources = _contact_details(site) if site else ("", [])
            answer = "No encontré esa información en la documentación disponible de este sitio."
            if contact_text:
                answer += f"\n\nPodés consultar al equipo por estos canales:\n{contact_text}"
            else:
                answer += " No tengo un canal de contacto configurado para este sitio."
            return {
                "answer": answer,
                "sources": contact_sources,
            }
        if route == "web" and not results:
            return {"answer": "No pude obtener resultados web actualizados en este momento. Probá de nuevo más tarde.", "sources": []}

        if route == "knowledge":
            context = "\n\n".join(document.page_content for document in documents)
            contact_text, contact_sources = _contact_details(site) if site else ("", [])
            contact_context = contact_text or "No hay canales de contacto configurados para este sitio."
            system = (
                f"{ANSWER_KNOWLEDGE}\n\nDocumentación:\n{context}"
                f"\n\nCanales de contacto verificados:\n{contact_context}"
            )
            sources = [{
                "title": _document_source_title(document),
                "url": None,
                "type": "site_documentation",
            } for document in documents] + contact_sources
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
        response = use_fallback(
            _validate_text_output(primary),
            [_validate_text_output(model) for model in fallbacks],
        ).invoke([
            SystemMessage(content=system), *conversation, HumanMessage(content=state["question"])
        ])
        return {"answer": _response_text(response.content), "sources": _unique_sources(sources)}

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
