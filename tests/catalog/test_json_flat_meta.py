"""Paraglide/inlang message files carry a "$schema" key: metadata, never a message."""

from __future__ import annotations

import json

from llm_localizator.catalog.json_flat import JsonFlatCatalog

SCHEMA = "https://inlang.com/schema/inlang-message-format"


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_schema_key_is_not_a_message(tmp_path):
    _write(tmp_path / "messages" / "en.json", {"$schema": SCHEMA, "greeting": "Hello"})
    cat = JsonFlatCatalog(tmp_path, "messages/{locale}.json")
    assert cat.load("en") == {"greeting": "Hello"}


def test_new_language_file_gets_the_schema_and_keeps_it(tmp_path):
    _write(tmp_path / "messages" / "en.json", {"$schema": SCHEMA, "greeting": "Hello"})
    cat = JsonFlatCatalog(tmp_path, "messages/{locale}.json")
    cat.save("de", None, {"greeting": "Hallo"})
    data = json.loads((tmp_path / "messages" / "de.json").read_text(encoding="utf-8"))
    assert list(data) == ["$schema", "greeting"] and data["$schema"] == SCHEMA
    cat.save("de", None, {"greeting": "Hallo!", "$schema": "ignored"})
    data = json.loads((tmp_path / "messages" / "de.json").read_text(encoding="utf-8"))
    assert data == {"$schema": SCHEMA, "greeting": "Hallo!"}


def test_source_file_save_keeps_its_schema(tmp_path):
    _write(tmp_path / "messages" / "en.json", {"$schema": SCHEMA, "greeting": "Hello"})
    cat = JsonFlatCatalog(tmp_path, "messages/{locale}.json")
    cat.save("en", None, {"greeting": "Hi"})
    data = json.loads((tmp_path / "messages" / "en.json").read_text(encoding="utf-8"))
    assert data == {"$schema": SCHEMA, "greeting": "Hi"}
