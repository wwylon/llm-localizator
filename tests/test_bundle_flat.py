"""The content bundle for a catalogue with one file per locale (its namespace is "")."""

from __future__ import annotations

import json

from llm_localizator.projects.config import load_config
from llm_localizator.web.bundle import bundle_payload


def test_one_file_per_locale_is_not_empty(tmp_path):
    toml = "\n".join([
        "[project]", 'name = "flat"', 'source_locale = "en"', "",
        "[catalog]", 'format = "json-flat"', 'path = "messages/{locale}.json"', "",
        "[locales]", 'targets = ["de"]', "", "[provider]", 'kind = "null"', "",
    ])
    (tmp_path / ".llm-localize.toml").write_text(toml, encoding="utf-8")
    (tmp_path / "messages").mkdir()
    for locale, text in (("en", "One"), ("de", "Eins")):
        (tmp_path / "messages" / f"{locale}.json").write_text(json.dumps({"a": text}), encoding="utf-8")

    payload = bundle_payload(load_config(tmp_path / ".llm-localize.toml"), locale="de")

    assert payload["messages"] == {"": {"a": "Eins"}}
