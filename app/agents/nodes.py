from pathlib import Path
import re
import unicodedata

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
import httpx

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
from app.rag.document_loader import load_site_documents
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


def _panalera_catalog_override(question: str) -> tuple[str, str] | None:
    normalized = unicodedata.normalize("NFD", question.casefold())
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    if re.search(r"\bcorta\s*unas?\b", normalized):
        return "cortaúñas", "accesorios"
    return None


def _panalera_diaper_override(question: str) -> tuple[str, str, str] | None:
    normalized = unicodedata.normalize("NFD", question.casefold())
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    has_diaper = bool(re.search(r"\bpanales?\b", normalized))
    size_match = re.search(r"\b(xxxg|xxg|xg|xxxl|xxl|xl|rn|p|m|g|j)\b", normalized)
    size_only_text = re.sub(r"\b(xxxg|xxg|xg|xxxl|xxl|xl|rn|p|m|g|j)\b", " ", normalized)
    size_only_text = re.sub(r"\b(?:talle|talla|el|de|por|favor|busco|buscame|buscame|tenes|tienen|hay)\b", " ", size_only_text)
    size_only = bool(size_match) and not size_only_text.strip()
    if not has_diaper and not size_only:
        return None

    size = size_match.group(1).upper() if size_match else ""
    query = re.sub(r"\bpanales?\b|\b(xxxg|xxg|xg|xxxl|xxl|xl|rn|p|m|g|j)\b", " ", normalized)
    query = re.sub(r"\b(?:tienen|tenemos|venden|vendemos|ofrecen|ofrecemos|busco|buscar|quiero|necesito|hay|de|para|talle|talla|el|los|un|unos|unas)\b", " ", query)
    query = " ".join(query.split())
    return query, "panales", size


def _panalera_catalog_overview(question: str) -> bool:
    normalized = unicodedata.normalize("NFD", question.casefold())
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    patterns = (
        r"\bque (?:productos? )?(?:venden|vendemos|tenemos|tienen|ofrecen|ofrecemos|hay)\b",
        r"\bque vendemos\b",
        r"\bque puedo comprar\b",
        r"\bque productos (?:hay|ofrecen|ofrecemos)\b",
        r"\b(?:mostrame|muestrame|decime) (?:lo )?que (?:venden|vendemos|tienen|tenemos|ofrecen|ofrecemos)\b",
    )
    return any(re.search(pattern, normalized) for pattern in patterns)


def _catalog_search_terms(query: str, section: str) -> list[str]:
    if section == "accesorios" and query.casefold() == "cortaúñas":
        return ["cortaúñas", "corta uñas", "cortaunas"]
    return [query]


def make_classifier(primary: BaseChatModel, fallbacks: list[BaseChatModel]):
    classifier = primary.with_structured_output(RouteDecision, method="function_calling")
    if fallbacks:
        classifier = classifier.with_fallbacks([
            model.with_structured_output(RouteDecision, method="function_calling")
            for model in fallbacks
        ], exceptions_to_handle=(Exception,))

    def classify(state: AgentState) -> AgentState:
        site = state.get("site")
        if site and site.id == "panalera-gianluca" and _panalera_catalog_overview(state["question"]):
            return {
                "route": "catalog",
                "catalog_query": "",
                "catalog_section": "",
                "catalog_overview": True,
                "add_to_cart": False,
                "requested_quantity": 1,
            }
        if site and site.id == "panalera-gianluca":
            diaper_override = _panalera_diaper_override(state["question"])
            if diaper_override:
                return {
                    "route": "catalog",
                    "catalog_query": diaper_override[0],
                    "catalog_section": diaper_override[1],
                    "catalog_size": diaper_override[2],
                    "catalog_overview": False,
                    "add_to_cart": False,
                    "requested_quantity": 1,
                }
        classifier_system = CLASSIFIER_SYSTEM
        if site and site.id == "panalera-gianluca":
            classifier_system += (
                "\nEste asistente es exclusivamente para Panalera Gianluca. Consultas sobre cómo usar la tienda, "
                "el carrito, las compras, los pedidos y el contacto van a knowledge. Consultas sobre productos, "
                "marcas, talles, presentaciones, precios o stock van a catalog. No uses web. Cualquier tema ajeno "
                "a la tienda, sus productos o esas acciones va a general. ‘¿Qué podés hacer?’ pregunta por las "
                "funciones de la tienda y va a knowledge."
            )
        decision = classifier.invoke([
            SystemMessage(content=classifier_system),
            *[
                (HumanMessage if item["role"] == "user" else AIMessage)(content=item["content"])
                for item in state.get("history", [])[-10:]
            ],
            HumanMessage(content=state["question"]),
        ])
        result = {"route": decision.route}
        if decision.route == "catalog":
            result["catalog_query"] = (decision.catalog_query or "").strip()
            result["catalog_section"] = decision.catalog_section or ""
            result["add_to_cart"] = decision.add_to_cart
            result["requested_quantity"] = max(1, min(20, decision.requested_quantity))
        if site and site.id == "panalera-gianluca":
            override = _panalera_catalog_override(state["question"])
            if override:
                result.update({
                    "route": "catalog",
                    "catalog_query": override[0],
                    "catalog_section": override[1],
                    "add_to_cart": decision.add_to_cart,
                    "requested_quantity": max(1, min(20, decision.requested_quantity)),
                })
        return result

    return classify


def make_knowledge_search(settings: Settings, embeddings, fixed_site=None):
    def retrieve(state: AgentState) -> AgentState:
        site = fixed_site or state["site"]
        if site.id == "panalera-gianluca":
            # The Panalera knowledge base is small and static. Keyword loading avoids
            # downloading a large local embedding model into Render's memory/disk.
            documents = load_site_documents(site.documents_dir)
        else:
            documents = search_site_knowledge(site, embeddings, settings.vector_dir, _knowledge_question(state))
        return {"documents": documents}

    return retrieve


def make_web_search(settings: Settings):
    def search(state: AgentState) -> AgentState:
        # Keep prior conversation out of the third-party web search query.
        return {"web_results": search_web(state["question"], settings)}

    return search


def make_catalog_search(settings: Settings):
    def search(state: AgentState) -> AgentState:
        base_url = settings.panalera_api_base_url.rstrip("/")
        if not base_url:
            return {"catalog_products": [], "catalog_categories": []}
        if state.get("catalog_overview"):
            try:
                response = httpx.get(
                    f"{base_url}/v1/catalog/categorias",
                    timeout=httpx.Timeout(8.0, connect=3.0),
                )
                response.raise_for_status()
                payload = response.json()
                categories = payload.get("data", [])
                names = []
                for category in (categories if isinstance(categories, list) else []):
                    if not isinstance(category, dict):
                        continue
                    names.append(str(category.get("nombre", "")).strip())
                unique_names = list(dict.fromkeys(name for name in names if name))
                return {"catalog_products": [], "catalog_categories": unique_names}
            except (httpx.HTTPError, ValueError) as exc:
                return {"catalog_products": [], "catalog_categories": [], "catalog_error": type(exc).__name__}
        query = (state.get("catalog_query") or "").strip()
        section = state.get("catalog_section") or ""
        size = (state.get("catalog_size") or "").strip().casefold()
        if not query and not section:
            return {"catalog_products": [], "catalog_categories": []}
        if size:
            params = {"page": 1, "perPage": 1000, "section": section}
            if query:
                params["search"] = query
            try:
                response = httpx.get(
                    f"{base_url}/v1/products",
                    params=params,
                    timeout=httpx.Timeout(8.0, connect=3.0),
                )
                response.raise_for_status()
                payload = response.json()
                products = payload.get("data", [])
                matches = []
                for product in (products if isinstance(products, list) else []):
                    variants = product.get("talles", []) if isinstance(product, dict) else []
                    matching_variants = [
                        variant for variant in variants
                        if isinstance(variant, dict) and str(variant.get("talle", "")).strip().casefold() == size
                    ] if isinstance(variants, list) else []
                    if matching_variants:
                        matches.append({
                            **product,
                            "talles": matching_variants,
                            "talle": ", ".join(dict.fromkeys(str(variant.get("talle", "")).strip() for variant in matching_variants)),
                            "stock": sum(int(variant.get("stock", 0) or 0) for variant in matching_variants),
                            "price": min(float(variant.get("price", product.get("price", 0)) or 0) for variant in matching_variants),
                        })
                return {"catalog_products": matches[:8]}
            except (httpx.HTTPError, ValueError, TypeError) as exc:
                return {"catalog_products": [], "catalog_error": type(exc).__name__}

        search_terms = _catalog_search_terms(query, section)
        for term in search_terms:
            params = {"page": 1, "perPage": 8 if query else 1000}
            if section:
                params["section"] = section
            if term:
                params["search"] = term
            try:
                response = httpx.get(
                    f"{base_url}/v1/products",
                    params=params,
                    timeout=httpx.Timeout(8.0, connect=3.0),
                )
                response.raise_for_status()
                payload = response.json()
                products = payload.get("data", [])
                if isinstance(products, list) and products:
                    return {"catalog_products": products[:8]}
            except (httpx.HTTPError, ValueError) as exc:
                return {"catalog_products": [], "catalog_error": type(exc).__name__}
        return {"catalog_products": []}

    return search


def make_answer_node(primary: BaseChatModel, fallbacks: list[BaseChatModel]):
    def answer(state: AgentState) -> AgentState:
        route = state["route"]
        documents = state.get("documents", [])
        results = state.get("web_results", [])
        catalog_products = state.get("catalog_products", [])
        catalog_categories = state.get("catalog_categories", [])
        if route == "catalog" and state.get("catalog_overview"):
            if catalog_categories:
                answer_text = "En la tienda encontrás: " + ", ".join(catalog_categories[:-1])
                if len(catalog_categories) > 1:
                    answer_text += " y " + catalog_categories[-1]
                else:
                    answer_text = "En la tienda encontrás: " + catalog_categories[0]
                answer_text += ". Si querés, decime cuál te interesa y te muestro las opciones disponibles."
            elif state.get("catalog_error"):
                answer_text = "Perdón, no pude cargar las categorías de la tienda ahora. ¿Querés que lo intente de nuevo?"
            else:
                answer_text = "Perdón, no pude cargar las categorías de la tienda ahora. ¿Querés que lo intente de nuevo?"
            return {
                "answer": answer_text,
                "sources": [{"title": "Catálogo de Panalera Gianluca", "url": None, "type": "live_catalog"}],
                "products": [],
                "add_to_cart": False,
                "requested_quantity": 1,
            }
        if route == "catalog" and not catalog_products:
            query = (state.get("catalog_query") or "ese producto").strip()
            if state.get("catalog_error"):
                answer_text = "Perdón, no pude completar la búsqueda ahora. ¿Querés que lo intente de nuevo?"
            else:
                answer_text = f"Perdón, no encontré “{query}” en la tienda. ¿Querés que busque otro producto?"
            return {
                "answer": answer_text,
                "sources": [{"title": "Catálogo de Panalera Gianluca", "url": None, "type": "live_catalog"}],
                "products": [],
                "add_to_cart": False,
                "requested_quantity": 1,
            }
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
            if state.get("site") and state["site"].id == "panalera-gianluca":
                system += (
                    "\n\nFormato para este chat: respondé en texto plano, sin Markdown ni asteriscos. "
                    "Organizá la respuesta con una frase inicial breve y, si hay pasos, una lista numerada "
                    "con un paso por renglón. Para datos relacionados, usá viñetas simples (•). "
                    "Dejá una línea en blanco entre secciones y mantené la respuesta breve."
                )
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
        elif route == "catalog":
            if catalog_products:
                context = "\n".join(
                    f"Producto: {item.get('name')}; precio: {item.get('price')}; stock total: {item.get('stock')}; "
                    f"marca informada: {item.get('marca')}; categoría: {item.get('category')}; subcategoría: {item.get('subcategory')}; "
                    f"variantes: {item.get('talles', [])}"
                    for item in catalog_products
                )
                system = (
                    "Respondé como asistente de compras de Panalera Gianluca usando exclusivamente el catálogo actual adjunto. "
                    "Informá nombre, precio y stock tal como aparecen. Solo menciona la marca si el campo 'marca informada' tiene un valor; no deduzcas marcas del nombre. "
                    "Si hay varias coincidencias, mostralas para que el cliente elija. No supongas talle, presentación ni disponibilidad. "
                    "No afirmes que agregaste nada al carrito; este paso solo consulta el catálogo. "
                    "Si una variante tiene stock cero, indicá que no está disponible.\n\nCatálogo actual:\n" + context
                )
            else:
                system = "No encontré coincidencias en el catálogo actual o la API de la tienda no está disponible. Decilo claramente y pedí otro nombre o marca. No inventes productos, precios ni stock."
            sources = [{"title": "Catálogo de Panalera Gianluca", "url": None, "type": "live_catalog"}]
        else:
            system = (
                "Sos el asistente de la tienda online Panalera Gianluca. Respondé amablemente que solo podés "
                "ayudar con productos, pañales, higiene, accesorios, uso de la tienda, carrito, pedidos y contacto. "
                "Invitá al usuario a preguntar algo de esos temas. No respondas la consulta ajena al negocio."
                if state.get("site") and state["site"].id == "panalera-gianluca"
                else ANSWER_GENERAL
            )
            sources = []

        conversation = [
            (HumanMessage if item["role"] == "user" else AIMessage)(content=item["content"])
            for item in state.get("history", [])[-10:]
        ]
        response = use_fallback(primary, fallbacks).invoke([
            SystemMessage(content=system), *conversation, HumanMessage(content=state["question"])
        ])
        return {
            "answer": _response_text(response.content),
            "sources": sources,
            "products": catalog_products if route == "catalog" else [],
            "add_to_cart": bool(state.get("add_to_cart")) if route == "catalog" else False,
            "requested_quantity": int(state.get("requested_quantity", 1)) if route == "catalog" else 1,
        }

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
