"""Translated people's guides for the web Help panel (help/i18n/human.<lang>.md)."""

from __future__ import annotations

import re

import pytest

from llm_localizator.help import I18N_DIR, guide_text

_SECTION = re.compile(r"^## ", re.MULTILINE)
_FENCE = re.compile(r"```.*?```", re.DOTALL)
LANGS = ("pl", "de", "fr", "ar")


@pytest.mark.parametrize("lang", LANGS)
def test_translation_has_every_section_and_command_block(lang: str) -> None:
    english = guide_text("human")
    translated = guide_text("human", lang)
    assert translated != english
    assert len(_SECTION.findall(translated)) == len(_SECTION.findall(english))
    # Commands are not translated: every code block is identical to the English one.
    assert _FENCE.findall(translated) == _FENCE.findall(english)


def test_unknown_language_falls_back_to_english() -> None:
    assert guide_text("human", "ja") == guide_text("human")
    assert guide_text("human", "../agent") == guide_text("human")
    assert guide_text("agent", "pl") == guide_text("agent")


def test_every_translation_file_is_tested() -> None:
    found = {p.stem.split(".")[1] for p in I18N_DIR.glob("human.*.md")}
    assert found == set(LANGS)
