"""File-format damage found by the 2026-12-05 review: each test failed before its fix."""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import pytest

from llm_localizator.catalog import build_catalog

pytestmark = pytest.mark.filterwarnings("ignore::UserWarning")


def _cat(tmp_path: Path, fmt: str, template: str):
    return build_catalog(fmt, tmp_path, template, "en")


def _put(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _xliff(body: str, version: str = "1.2", root_attrs: str = "") -> str:
    inner = body if version == "2.0" else f"<body>\n{body}</body>"
    return f'<?xml version="1.0"?>\n<xliff version="{version}"{root_attrs}>\n<file id="f">\n{inner}\n</file>\n</xliff>\n'


def test_xliff2_multi_segment_unit_is_left_alone(tmp_path: Path) -> None:
    unit = (
        '<unit id="two">\n<segment><source>One. </source><target>A. </target></segment>\n'
        "<segment><source>Two.</source><target>B.</target></segment>\n</unit>\n"
        '<unit id="one">\n<segment><source>Hi</source><target>x</target></segment>\n</unit>\n'
    )
    path = _put(tmp_path, "app.pl.xlf", _xliff(unit, "2.0"))
    cat = _cat(tmp_path, "xliff", "app.{locale}.xlf")
    assert list(cat.load("pl")) == ["one"]
    cat.save("pl", None, {"one": "Czesc", "two": "Jeden. Dwa."})
    text = path.read_text(encoding="utf-8")
    assert text.count('id="two"') == 1
    assert "<target>A. </target>" in text and "<target>B.</target>" in text
    assert "Jeden" not in text and "Czesc" in text


def test_xliff_root_namespace_attribute_is_not_duplicated(tmp_path: Path) -> None:
    unit = '<trans-unit id="a" sdl:k="1"><source>Hi</source><target>x</target></trans-unit>\n'
    path = _put(tmp_path, "app.pl.xlf", _xliff(unit, root_attrs=' xmlns:sdl="urn:sdl"'))
    cat = _cat(tmp_path, "xliff", "app.{locale}.xlf")
    cat.save("pl", None, {"a": "Czesc"})
    text = path.read_text(encoding="utf-8")
    assert text.count('id="a"') == 1 and "Czesc" in text and 'sdl:k="1"' in text


def test_xliff_prefixed_elements_refuse_instead_of_duplicating(tmp_path: Path) -> None:
    body = (
        '<?xml version="1.0"?>\n<x:xliff version="1.2" xmlns:x="urn:x"><x:file><x:body>\n'
        '<x:trans-unit id="a"><x:source>Hi</x:source></x:trans-unit>\n</x:body></x:file></x:xliff>\n'
    )
    path = _put(tmp_path, "app.pl.xlf", body)
    cat = _cat(tmp_path, "xliff", "app.{locale}.xlf")
    with pytest.raises(ValueError):
        cat.save("pl", None, {"a": "Czesc"})
    assert path.read_text(encoding="utf-8") == body


def test_ios_escapes_and_commented_entries(tmp_path: Path) -> None:
    _put(tmp_path, "pl.lproj/app.strings",
         '/* "Old" = "dead"; */\n// "Older" = "dead";\n"k" = "It\\\'s \\U00e9 // not a comment";\n')
    cat = _cat(tmp_path, "ios-strings", "{locale}.lproj/{namespace}.strings")
    loaded = cat.load("pl", "app")
    assert loaded == {"k": "It's é // not a comment"}
    cat.save("pl", "app", loaded)
    assert cat.load("pl", "app") == loaded


def test_android_quotes_refs_and_markup_survive(tmp_path: Path) -> None:
    path = _put(tmp_path, "values-pl/app.xml",
                '<resources>\n'
                '    <string name="pad">"  spaced  "</string>\n'
                '    <string name="ref">@string/q</string>\n'
                '    <string name="bold">Tap <b>here</b> now</string>\n'
                '    <string name="plain">x</string>\n'
                '</resources>\n')
    cat = _cat(tmp_path, "android-xml", "values-{locale}/{namespace}.xml")
    loaded = cat.load("pl", "app")
    assert loaded == {"pad": "  spaced  ", "plain": "x"}
    cat.save("pl", "app", {**loaded, "plain": "y", "bold": "flattened"})
    text = path.read_text(encoding="utf-8")
    assert '<string name="ref">@string/q</string>' in text
    assert '<string name="bold">Tap <b>here</b> now</string>' in text
    assert text.count('name="bold"') == 1
    assert cat.load("pl", "app") == {"pad": "  spaced  ", "plain": "y"}


def test_php_dotted_keys_keep_their_shape(tmp_path: Path) -> None:
    _put(tmp_path, "en/app.php", "<?php\nreturn [\n    'We sent it. Check mail.' => 'x',\n    'a' => ['b' => 'c'],\n];\n")
    cat = _cat(tmp_path, "php-array", "{locale}/{namespace}.php")
    loaded = cat.load("en", "app")
    cat.save("pl", "app", loaded)  # new target file: shape comes from the source
    text = (tmp_path / "pl/app.php").read_text(encoding="utf-8")
    assert "'We sent it. Check mail.' => 'x'" in text
    assert "'b' => 'c'" in text and "'a.b'" not in text


def test_php_return_in_header_comment(tmp_path: Path) -> None:
    _put(tmp_path, "en/app.php", "<?php\n/** Strings we return to users */\n// return nothing\nreturn ['a' => 'b'];\n")
    cat = _cat(tmp_path, "php-array", "{locale}/{namespace}.php")
    assert cat.load("en", "app") == {"a": "b"}


def test_js_single_quotes_and_nested_new_keys(tmp_path: Path) -> None:
    path = _put(tmp_path, "pl.js", "export default {\n  a: 'it\\'s',\n  n: { x: \"iks\" },\n};\n")
    cat = _cat(tmp_path, "js-module", "{locale}.js")
    loaded = cat.load("pl")
    assert loaded == {"a": "it's", "n.x": "iks"}
    cat.save("pl", None, loaded)
    assert "a: 'it\\'s'," in path.read_text(encoding="utf-8")
    cat.save("pl", None, {**loaded, "n.y": "igrek"})
    text = path.read_text(encoding="utf-8")
    assert '"n.y"' not in text
    assert cat.load("pl") == {"a": "it's", "n.x": "iks", "n.y": "igrek"}


def test_po_keeps_obsolete_previous_and_unchanged_fuzzy(tmp_path: Path) -> None:
    path = _put(tmp_path, "app.pl.po",
                'msgid ""\nmsgstr "Content-Type: text/plain; charset=UTF-8\\n"\n\n'
                '#, fuzzy\n#| msgid "Old a"\nmsgid "a"\nmsgstr "A"\n\n'
                '#, fuzzy\nmsgid "b"\nmsgstr "B"\n\n'
                '#~ msgid "gone"\n#~ msgstr "poszlo"\n')
    cat = _cat(tmp_path, "po", "app.{locale}.po")
    cat.save("pl", None, {"a": "A", "b": "B2"})
    text = path.read_text(encoding="utf-8")
    assert '#, fuzzy\nmsgid "a"' in text.replace('#| msgid "Old a"\n', "")
    assert '#| msgid "Old a"' in text
    assert '#, fuzzy\nmsgid "b"' not in text
    assert '#~ msgid "gone"\n#~ msgstr "poszlo"' in text


def test_xcstrings_does_not_mark_english_as_translated(tmp_path: Path) -> None:
    path = _put(tmp_path, "L.xcstrings", json.dumps(
        {"sourceLanguage": "en", "version": "1.0", "strings": {"Save": {}, "Open": {}}}))
    cat = _cat(tmp_path, "xcstrings", "L.xcstrings")
    cat.write("pl", None, {"Save": "Zapisz"})
    strings = json.loads(path.read_text(encoding="utf-8"))["strings"]
    assert strings["Save"]["localizations"]["pl"]["stringUnit"]["value"] == "Zapisz"
    assert "pl" not in strings["Open"].get("localizations", {})


def test_json_flat_keeps_non_string_values(tmp_path: Path) -> None:
    path = _put(tmp_path, "pl.json", json.dumps({"n": 3, "a": "x", "list": ["q"], "o": {"k": 1}, "gone": "z"}))
    cat = _cat(tmp_path, "json-flat", "{locale}.json")
    cat.save("pl", None, {"a": "y"})
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"n": 3, "a": "y", "list": ["q"], "o": {"k": 1}}
    assert list(data) == ["n", "a", "list", "o"]


def test_csv_keeps_outer_spaces(tmp_path: Path) -> None:
    _put(tmp_path, "app.csv", 'key,en,pl\nk," lead",   \n')
    cat = _cat(tmp_path, "csv", "{namespace}.csv")
    with warnings.catch_warnings():
        assert cat.load("en", "app") == {"k": " lead"}
        assert cat.load("pl", "app") == {}
