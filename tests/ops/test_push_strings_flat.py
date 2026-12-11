"""push-strings on a flat catalogue (one file per locale, namespace "") — found running the n8n node."""
from __future__ import annotations

import json
from pathlib import Path

from llm_localizator.ops.push_strings import PushStringsRequest, op_push_strings
from llm_localizator.projects.config import load_config

_CONFIG = """
[project]
name = "flat"
source_locale = "en"

[catalog]
format = "{fmt}"
path = "{path}"

[locales]
targets = ["pl"]

[provider]
kind = "null"

[state]
dir = "messages/.state"
"""


def _project(tmp_path: Path, fmt: str, path: str) -> Path:
    (tmp_path / ".llm-localize.toml").write_text(_CONFIG.format(fmt=fmt, path=path), encoding="utf-8")
    return tmp_path / ".llm-localize.toml"


def test_flat_catalogue_accepts_empty_namespace(tmp_path: Path) -> None:
    toml = _project(tmp_path, "json-flat", "messages/{locale}.json")
    (tmp_path / "messages").mkdir()
    (tmp_path / "messages" / "en.json").write_text('{"hi": "Hi"}', encoding="utf-8")
    result = op_push_strings(load_config(toml), PushStringsRequest(namespace="", strings={"bye": "Bye"}))
    assert result.ok, result.summary
    data = json.loads((tmp_path / "messages" / "en.json").read_text(encoding="utf-8"))
    assert data == {"hi": "Hi", "bye": "Bye"}


def test_namespaced_catalogue_still_requires_namespace(tmp_path: Path) -> None:
    toml = _project(tmp_path, "json-nested", "messages/{locale}/{namespace}.json")
    (tmp_path / "messages" / "en").mkdir(parents=True)
    (tmp_path / "messages" / "en" / "app.json").write_text('{"hi": "Hi"}', encoding="utf-8")
    result = op_push_strings(load_config(toml), PushStringsRequest(namespace="", strings={"bye": "Bye"}))
    assert not result.ok
    assert result.summary == "namespace is required"
