"""Hugo ``i18n/{locale}.toml`` adapter (ADR-179)."""

from __future__ import annotations

import json
import tomllib

import pytest

from llm_localizator.catalog import build_catalog

SOURCE = '''home = "Home"

[readingTime]
one = "One minute to read"
other = "{{ .Count }} minutes to read"
description = "Shown under the post title"

[onlyOther]
other = "Just one form"

[legacy]
translation = "Old style"
'''


@pytest.fixture
def cat(tmp_path):
    (tmp_path / "i18n").mkdir()
    (tmp_path / "i18n" / "en.toml").write_text(SOURCE, encoding="utf-8")
    return build_catalog("hugo", tmp_path, "i18n/{locale}.toml")


def test_load_shapes(cat):
    m = cat.load("en")
    assert m["home"] == "Home"
    assert json.loads(m["readingTime"]) == {"one": "One minute to read", "other": "{{ .Count }} minutes to read"}
    assert m["onlyOther"] == "Just one form"
    assert m["legacy"] == "Old style"


def test_save_keeps_description_order_and_shapes(cat, tmp_path):
    m = cat.load("en")
    pl = dict(m)
    pl["home"] = "Start"
    pl["readingTime"] = json.dumps({"one": "Minuta czytania", "few": "{{ .Count }} minuty czytania",
                                    "many": "{{ .Count }} minut czytania", "other": "{{ .Count }} minuty"},
                                   ensure_ascii=False, sort_keys=True)
    pl["legacy"] = "Stary styl"
    cat.save("en", None, m)  # unchanged source: still the same values
    assert cat.load("en") == m
    raw_en = tomllib.loads((tmp_path / "i18n" / "en.toml").read_text(encoding="utf-8"))
    assert raw_en["readingTime"]["description"] == "Shown under the post title"
    assert list(raw_en) == ["home", "readingTime", "onlyOther", "legacy"]

    cat.save("pl", None, pl)
    assert cat.load("pl") == pl
    raw_pl = tomllib.loads((tmp_path / "i18n" / "pl.toml").read_text(encoding="utf-8"))
    assert raw_pl["readingTime"]["few"] == "{{ .Count }} minuty czytania"
    assert raw_pl["home"] == "Start"


def test_plain_value_replacing_a_table_stays_valid_toml(cat, tmp_path):
    cat.save("en", None, {"readingTime": "No plural now", "zeta": "Z", "alpha": "A"})
    text = (tmp_path / "i18n" / "en.toml").read_text(encoding="utf-8")
    raw = tomllib.loads(text)
    assert raw["readingTime"] == {"other": "No plural now", "description": "Shown under the post title"}
    assert raw["alpha"] == "A" and raw["zeta"] == "Z"


def test_malformed_file_names_the_path(tmp_path):
    (tmp_path / "i18n").mkdir()
    (tmp_path / "i18n" / "en.toml").write_text("home = \n", encoding="utf-8")
    with pytest.raises(ValueError, match="en.toml"):
        build_catalog("toml", tmp_path, "i18n/{locale}.toml").load("en")
