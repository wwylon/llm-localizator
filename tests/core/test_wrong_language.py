"""V53: output in another language is rejected, at translate time and by validate."""

from __future__ import annotations

import pytest

from llm_localizator.core.validate import classify_failure, validate_translation
from llm_localizator.core.wrong_language import check_wrong_language

SRC = "Lighting does not show the finding in both slices."


@pytest.mark.parametrize("locale,text", [
    ("sv", "재대전"),
    ("pt-BR", "Rodada 라운드"),
    ("sv", "Rond 次"),
    ("ar", "انضم إلى الطاولة 次级人员"),
    ("uk", "Zmiana nie jest widoczna na obu przekrojach."),
    ("bg", "Pod kazdym snimkem je vzdy jedna linie."),
    ("nl", "Die Änderung ist nicht in beiden Schichten zu sehen."),
    ("sv", "Zmiana nie jest widoczna na obu przekrojach."),
    ("it", "Les insignes ne sont pas dans les deux coupes."),
    ("el", "Voie gastro-intestinale des organes"),
])
def test_rejects_another_language(locale: str, text: str) -> None:
    ok, reason = validate_translation(SRC, text, locale, {})
    assert not ok
    assert classify_failure(reason) == "V53", reason


@pytest.mark.parametrize("source,locale,text", [
    (SRC, "pl", "Zmiana nie jest widoczna na obu przekrojach."),
    (SRC, "nl", "De bevinding is niet in beide coupes te zien."),
    (SRC, "de", "Der Befund ist nicht in beiden Schichten an derselben Stelle."),
    (SRC, "uk", "Знахідку не видно на обох зрізах."),
    (SRC, "es", "El hallazgo no se ve en los dos cortes del sur."),
    (SRC, "it", "Il reperto non è visibile in o dopo il taglio al centro."),
    (SRC, "sv", "Fyndet syns inte i båda snitten."),
    (SRC, "zh", "两个切面上均未见该病灶。"),
    (SRC, "ja", "両方の断面で所見は見られません。"),
    ("Chinese sample: 在胆囊上放置标记", "de", "Chinesisches Beispiel: 在胆囊上放置标记"),
    ("pip install llm-localizator", "ar", "pip install llm-localizator"),
    ("Visit Wrocław and Łódź", "de", "Besuchen Sie Wrocław und Łódź"),
])
def test_accepts_the_target_language(source: str, locale: str, text: str) -> None:
    assert check_wrong_language(source, text, locale) is None


def test_translate_acceptance_gate_discards_another_language() -> None:
    """The one gate every generate, refine and import path uses."""
    from llm_localizator.pipeline.candidates import accept_candidate

    text, reason = accept_candidate(SRC, "Die Änderung ist nicht in beiden Schichten zu sehen.", "nl", {})
    assert text is None and classify_failure(reason) == "V53"
