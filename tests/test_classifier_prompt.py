from pathlib import Path
from types import SimpleNamespace

from app.agents.nodes import make_classifier
from app.agents.prompts import ANSWER_GENERAL, ANSWER_KNOWLEDGE, ANSWER_WEB
from app.sites import Site


class StubClassifier:
    def invoke(self, messages):
        self.messages = messages
        return SimpleNamespace(route="knowledge")


class StubModel:
    def __init__(self):
        self.classifier = StubClassifier()

    def with_structured_output(self, *args, **kwargs):
        return self.classifier


def test_site_app_question_is_classified_with_site_specific_context():
    model = StubModel()
    site = Site("sur-en-precios", "Sur en Precios", (), Path("documents/python-site"))
    classify = make_classifier(model, [], fixed_site=site)

    result = classify({"question": "¿Sur en Precios tiene una app para el celular?"})

    assert result["route"] == "knowledge"
    instructions = model.classifier.messages[0].content
    assert "Sur en Precios" in instructions
    assert "aplicación móvil" in instructions
    assert "elegí knowledge" in instructions


def test_responses_do_not_suggest_competitors_without_being_asked():
    for prompt in (ANSWER_GENERAL, ANSWER_KNOWLEDGE, ANSWER_WEB):
        assert "No recomiendes" in prompt
        assert "salvo que el usuario pida explícitamente" in prompt
