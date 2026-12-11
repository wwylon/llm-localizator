"""Laravel lang/: PHP array files plus lang/{locale}.json as the namespace "_json"."""

from __future__ import annotations

import json

from llm_localizator.catalog import build_catalog
from llm_localizator.catalog.laravel import JSON_NAMESPACE, LaravelCatalog
from llm_localizator.catalog.php_array import PhpArrayCatalog
from llm_localizator.ops.unused import unused_keys

TEMPLATE = "lang/{locale}/{namespace}.php"


def _app(tmp_path, with_json=True):
    (tmp_path / "lang" / "en").mkdir(parents=True)
    (tmp_path / "lang" / "en" / "auth.php").write_text(
        "<?php\n\nreturn [\n    'failed' => 'These credentials do not match.',\n];\n", encoding="utf-8")
    if with_json:
        (tmp_path / "lang" / "en.json").write_text(json.dumps({"Welcome back": "Welcome back"}), encoding="utf-8")
    return build_catalog("laravel", tmp_path, TEMPLATE)


def test_json_file_is_one_more_namespace(tmp_path):
    cat = _app(tmp_path)
    assert isinstance(cat, LaravelCatalog)
    assert cat.namespaces() == ["auth", JSON_NAMESPACE]
    assert cat.load("en", JSON_NAMESPACE) == {"Welcome back": "Welcome back"}
    assert cat.load("en", "auth") == {"failed": "These credentials do not match."}
    assert cat.path_for("de", JSON_NAMESPACE) == tmp_path / "lang" / "de.json"


def test_saving_a_language_writes_both_kinds_of_file(tmp_path):
    cat = _app(tmp_path)
    cat.save("de", JSON_NAMESPACE, {"Welcome back": "Willkommen zurück"})
    cat.save("de", "auth", {"failed": "Die Zugangsdaten stimmen nicht."})
    assert json.loads((tmp_path / "lang" / "de.json").read_text(encoding="utf-8")) == {"Welcome back": "Willkommen zurück"}
    assert "Die Zugangsdaten" in (tmp_path / "lang" / "de" / "auth.php").read_text(encoding="utf-8")
    cat.invalidate()
    assert cat.locales_present() == ["de"]


def test_a_language_with_only_the_json_file_is_found(tmp_path):
    cat = _app(tmp_path)
    (tmp_path / "lang" / "fr.json").write_text("{}", encoding="utf-8")
    assert cat.locales_present() == ["fr"]


def test_without_a_json_file_it_is_the_php_adapter(tmp_path):
    cat = _app(tmp_path, with_json=False)
    assert cat.namespaces() == ["auth"]
    assert isinstance(build_catalog("php-array", tmp_path, TEMPLATE), PhpArrayCatalog)


def test_bare_sentence_use_counts_for_the_json_namespace():
    catalogue = {JSON_NAMESPACE: ["Welcome back", "Never used"], "auth": ["failed"]}
    used = {("", "Welcome back"), ("", "auth.failed")}
    assert unused_keys(catalogue, used, []) == [(JSON_NAMESPACE, "Never used")]
