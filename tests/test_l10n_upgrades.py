"""Gaps found by localizing real apps: wrong language, copies, unread files, key echoes."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from llm_localizator.core.validate import validate_translation
from llm_localizator.core.wrong_language import check_wrong_language
from llm_localizator.ops.status import untranslated_copy
from llm_localizator.projects.catalog_reach import catalog_reach_warnings
from llm_localizator.web_runtime import runtime_version

SRC = "This app cannot open the file you selected"
RUSSIAN = "Это приложение не может открыть файл, который вы выбрали"


@pytest.mark.parametrize("locale,text", [
    ("uk", RUSSIAN),
    ("bg", RUSSIAN),
    ("nb", "Du kan ikke åbne filen, fordi den ikke findes på din enhed"),
    ("pt", "No se puede abrir el archivo que usted ha seleccionado para los usuarios"),
])
def test_close_languages_are_told_apart(locale: str, text: str) -> None:
    assert check_wrong_language(SRC, text, locale)


@pytest.mark.parametrize("locale,text", [
    ("ru", RUSSIAN),
    ("uk", "Цей застосунок не може відкрити вибраний вами файл"),
    ("bg", "Това приложение не може да отвори избрания от вас файл"),
    ("da", "Du kan ikke åbne filen, fordi den ikke findes på din enhed"),
    ("nb", "Du kan ikke åpne filen, fordi den ikke finnes på din enhet"),
    ("pt", "Não é possível abrir o ficheiro que você selecionou para os utilizadores"),
    ("ro", "Întrebare de pas"),
    ("it", "Mai solo colore"),
])
def test_the_target_language_passes(locale: str, text: str) -> None:
    assert check_wrong_language(SRC, text, locale) is None


def test_bare_key_trailer_is_rejected() -> None:
    ok, reason = validate_translation("Save", "Zapisz [save_button]", "pl", {})
    assert not ok and "trailer" in reason
    assert validate_translation("Pick [file_name]", "Wybierz [file_name]", "pl", {})[0]


def test_untranslated_copy() -> None:
    assert untranslated_copy("Loading the model", "Loading the model", {}, "pl")
    assert not untranslated_copy("Search Console", "Search Console", {}, "pl")
    assert not untranslated_copy("Loading the model", "Loading the model", {"status": "intentional"}, "pl")


def _cfg(root: Path, path: str, targets: list[str]) -> SimpleNamespace:
    return SimpleNamespace(root=root, catalog_path=path, source_locale="en", targets=targets, frozen=[])


def test_unread_locale_files_are_reported(tmp_path: Path) -> None:
    for folder, names, suffix in (("web/flat", ["en"], "json"), ("web/locales", ["en", "de", "pl"], "js")):
        (tmp_path / folder).mkdir(parents=True)
        for name in names:
            (tmp_path / folder / f"{name}.{suffix}").write_text("{}", encoding="utf-8")
    wrong = catalog_reach_warnings(_cfg(tmp_path, "web/flat/{locale}.json", ["de"]))
    assert len(wrong) == 1 and "web/locales" in wrong[0]
    short = catalog_reach_warnings(_cfg(tmp_path, "web/locales/{locale}.js", ["de"]))
    assert short == ["web/locales has languages missing from targets (never checked): pl"]


def test_pre_rename_runtime_header_is_recognised() -> None:
    assert runtime_version("/*! llm-localize web runtime v1.0.0 */") == "1.0.0"


def test_file_glob_leaves_low_confidence_hits() -> None:
    from llm_localizator.ops.scan_decide import _select

    hits = [{"id": "a", "file": "x.py", "confidence": "high"}, {"id": "b", "file": "x.py", "confidence": "low"}]
    req = SimpleNamespace(ids=None, confidence=None, file="x.py", all_pending=False)
    assert [h["id"] for h in _select(hits, req, {})] == ["a"]


def test_key_trailer_is_v43() -> None:
    from llm_localizator.core.validate import classify_failure

    assert classify_failure(validate_translation("Save", "Zapisz [save_button]", "pl", {})[1]) == "V43"
