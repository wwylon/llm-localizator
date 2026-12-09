"""Regression tests for the GEN-11 review fixes (plan/external/external/11/intake.md)."""

from __future__ import annotations

import io
import json
import plistlib
import zipfile
from pathlib import Path

import pytest

from llm_localizator.catalog import build_catalog

SEP = "\x04"


def test_qt_context_with_attributes_gets_no_duplicate_block(tmp_path: Path) -> None:  # P9
    path = tmp_path / "app_pl.ts"
    path.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<TS version="2.1" language="pl">\n'
        '<context encoding="UTF-8">\n    <name>Main</name>\n    <message>\n'
        "        <source>Open</source>\n        <translation>Otwórz</translation>\n"
        "    </message>\n</context>\n</TS>\n", encoding="utf-8")
    cat = build_catalog("qt-ts", tmp_path, "app_{locale}.ts")
    cat.save("pl", None, {f"Main{SEP}Open": "Otwórz", f"Main{SEP}Close": "Zamknij"})
    text = path.read_text(encoding="utf-8")
    assert text.count("<context") == 1
    assert "Zamknij" in text


def test_resx_refuses_to_rewrite_unreadable_file(tmp_path: Path) -> None:  # P10
    path = tmp_path / "Strings.pl.resx"
    path.write_text("<root><data name='a'><value>x</value></root>", encoding="utf-8")
    cat = build_catalog("resx", tmp_path, "Strings.{locale}.resx")
    with pytest.raises(ValueError):
        cat.save("pl", None, {"a": "y"})
    assert "<value>x</value>" in path.read_text(encoding="utf-8")


def test_locales_present_sees_nested_namespaces(tmp_path: Path) -> None:  # P12
    for loc in ("en", "pl"):
        f = tmp_path / "messages" / loc / "admin" / "users.json"
        f.parent.mkdir(parents=True)
        f.write_text('{"a": "b"}', encoding="utf-8")
    cat = build_catalog("json-flat", tmp_path, "messages/{locale}/{namespace}.json")
    assert cat.locales_present() == ["pl"]


def test_stringsdict_maps_exact_zero_to_zero_category(tmp_path: Path) -> None:  # P13
    cat = build_catalog("ios-stringsdict", tmp_path, "{locale}.lproj/Localizable.stringsdict")
    cat.save("pl", None, {"files": "{n, plural, =0 {Brak} one {# plik} other {# plików}}"})
    data = plistlib.loads((tmp_path / "pl.lproj" / "Localizable.stringsdict").read_bytes())
    rule = data["files"]["n"]
    assert rule["zero"] == "Brak" and "=0" not in rule
    with pytest.raises(ValueError):
        cat.save("pl", None, {"files": "{n, plural, =5 {five} other {#}}"})


def test_csv_save_keeps_row_order(tmp_path: Path) -> None:  # P14
    path = tmp_path / "strings.csv"
    path.write_text("key,en,pl\nzeta,Z,Z-pl\nalpha,A,A-pl\n", encoding="utf-8")
    cat = build_catalog("csv", tmp_path, "strings.csv")
    cat.save("pl", None, {"zeta": "Z2", "alpha": "A2", "new": "N"})
    keys = [line.split(",")[0] for line in path.read_text(encoding="utf-8").splitlines()[1:]]
    assert keys == ["zeta", "alpha", "new"]


def test_merge_coverage_does_not_sum_totals() -> None:  # P4
    from llm_localizator.catalog.import_formats import _merge_coverage

    group = [{"locale": "pl", "before": 5, "after": 6, "total": 10}]
    merged = _merge_coverage([group, [{"locale": "pl", "before": 6, "after": 8, "total": 10}]])
    assert merged == [{"locale": "pl", "before": 5, "after": 8, "total": 10}]


def test_zip_cap_counts_bytes_read() -> None:  # P5
    from llm_localizator.catalog.import_formats import explode_import_file

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("pl.json", json.dumps({"a": "b"}))
    docs, err = explode_import_file("upload.zip", raw=buf.getvalue())
    assert err is None and docs and docs[0][1] == '{"a": "b"}'


def test_save_budgets_is_atomic(tmp_path: Path, monkeypatch) -> None:  # P6
    from llm_localizator.catalog import io as cat_io
    from llm_localizator.catalog.layout_budgets import load_budgets, save_budgets

    calls: list[Path] = []
    real = cat_io.atomic_write_text
    monkeypatch.setattr(cat_io, "atomic_write_text", lambda p, t: (calls.append(Path(p)), real(p, t)))
    save_budgets(tmp_path, "pl", {"k": {"max_px": 80}})
    assert calls and load_budgets(tmp_path, "pl") == {"k": {"max_px": 80}}


def test_po_header_edit_leaves_cache_alone(tmp_path: Path) -> None:  # P7
    path = tmp_path / "pl.po"
    path.write_text('msgid ""\nmsgstr ""\n"Language: pl\\n"\n\nmsgid "a"\nmsgstr "b"\n', encoding="utf-8")
    cat = build_catalog("po", tmp_path, "{locale}.po")
    existing, _ = cat._read("pl", None)
    header = cat._header_entry(existing, "pl", "nplurals=3; plural=(n==1 ? 0 : 1);")
    assert "Plural-Forms:" in header.msgstr
    live = next(e for e in existing if e.msgid == "")
    assert "Plural-Forms:" not in live.msgstr


def test_flag_store_counts_malformed_lines(tmp_path: Path) -> None:  # P8
    from llm_localizator.catalog.flags import FlagStore

    path = tmp_path / "flags.jsonl"
    path.write_text('{"locale": "pl", "namespace": "", "key": "a"}\nnot json\n', encoding="utf-8")
    store = FlagStore(path)
    assert len(store.rows()) == 1 and store.malformed == 1


def test_fragment_cache_is_keyed_by_prompt() -> None:  # P3
    from llm_localizator.pipeline import translate_icu

    class _Cfg:
        class provider:  # noqa: N801
            timeout_single_s = 1

    class _Provider:
        def __init__(self) -> None:
            self.calls = 0

        def complete(self, request) -> str:
            self.calls += 1
            return f"answer {self.calls}"

    translate_icu.clear_fragment_cache()
    provider = _Provider()
    a = translate_icu._complete_span(provider, "prompt A", "Save", "pl", "local", _Cfg)
    b = translate_icu._complete_span(provider, "prompt B (strict)", "Save", "pl", "local", _Cfg)
    again = translate_icu._complete_span(provider, "prompt A", "Save", "pl", "local", _Cfg)
    assert (a, b, again, provider.calls) == ("answer 1", "answer 2", "answer 1", 2)
    translate_icu.clear_fragment_cache()
