"""Optimistic concurrency on a web save: a changed stored value is refused (GAM-10 P16)."""

from __future__ import annotations

from pathlib import Path

from llm_localizator.projects.config import load_config
from llm_localizator.web import build_state
from llm_localizator.web.key_edits import save

from .conftest import write_json

CONFIG = """
[project]
name = "demo"
source_locale = "en"

[catalog]
format = "json-nested"
path = "messages/{locale}/{namespace}.json"

[locales]
targets = ["pl"]

[provider]
kind = "null"

[state]
dir = "messages/.state"
"""


def _state(tmp_path: Path):
    (tmp_path / ".llm-localize.toml").write_text(CONFIG, encoding="utf-8")
    write_json(tmp_path / "messages" / "en" / "app.json", {"greet": "Hello"})
    write_json(tmp_path / "messages" / "pl" / "app.json", {"greet": "Czesc"})
    return build_state(load_config(tmp_path / ".llm-localize.toml"))


def _stored(tmp_path: Path) -> str:
    import json

    return json.loads((tmp_path / "messages" / "pl" / "app.json").read_text(encoding="utf-8"))["greet"]


def test_matching_expected_value_saves(tmp_path: Path) -> None:
    st = _state(tmp_path)
    result = save(st, "pl", "app", "greet", "Witaj", expected="Czesc")
    assert result["ok"] and _stored(tmp_path) == "Witaj"


def test_changed_value_is_refused_and_nothing_is_written(tmp_path: Path) -> None:
    st = _state(tmp_path)
    write_json(tmp_path / "messages" / "pl" / "app.json", {"greet": "Hej (agent)"})  # someone else wrote it
    result = save(st, "pl", "app", "greet", "Witaj", expected="Czesc")
    assert result["ok"] is False and result["conflict"] is True and result["current"] == "Hej (agent)"
    assert _stored(tmp_path) == "Hej (agent)"


def test_no_expected_value_keeps_the_old_behaviour(tmp_path: Path) -> None:
    st = _state(tmp_path)
    assert save(st, "pl", "app", "greet", "Witaj")["ok"] and _stored(tmp_path) == "Witaj"
