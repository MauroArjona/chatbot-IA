from pathlib import Path

from langchain_core.documents import Document
from langchain_core.messages import AIMessage

from app.agents.nodes import make_answer_node
from app.sites import Site


def sur_site():
    return Site(
        id="sur-en-precios",
        name="Sur en Precios",
        allowed_origins=(),
        documents_dir=Path("documents/python-site"),
        contact={
            "email": "observatorioFCE@gmail.com",
            "instagram": "@observatoriofce.unpsjb",
            "phone": "(0297) 537-2525",
            "hours": "Lunes a viernes de 9:00 a 18:00",
            "url": "https://surenprecios.unp.edu.ar/ayuda",
        },
    )


def test_missing_knowledge_returns_site_contact_without_calling_llm():
    answer = make_answer_node(None, [], fixed_site=sur_site())

    result = answer({"route": "knowledge", "question": "¿Tiene app móvil?"})

    assert "No encontré esa información" in result["answer"]
    assert "observatorioFCE@gmail.com" in result["answer"]
    assert "@observatoriofce.unpsjb" in result["answer"]
    assert "(0297) 537-2525" in result["answer"]
    assert result["sources"][0]["url"] == "https://surenprecios.unp.edu.ar/ayuda"


def test_retrieved_knowledge_prompt_includes_contact_for_unanswered_questions():
    class StubModel:
        def invoke(self, messages):
            self.messages = messages
            return AIMessage(content="No encontré esa información. Contactá al equipo.")

    model = StubModel()
    answer = make_answer_node(model, [], fixed_site=sur_site())
    result = answer({
        "route": "knowledge",
        "question": "¿Tiene app móvil?",
        "documents": [Document(page_content="El sitio permite buscar y comparar precios.")],
    })

    system_prompt = model.messages[0].content
    assert "Si la documentación no tiene la información" in system_prompt
    assert "observatorioFCE@gmail.com" in system_prompt
    assert "@observatoriofce.unpsjb" in system_prompt
    assert "(0297) 537-2525" in system_prompt
    assert result["answer"] == "No encontré esa información. Contactá al equipo."
