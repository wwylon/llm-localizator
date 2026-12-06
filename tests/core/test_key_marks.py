"""Invisible key-id markers in QA-locale text (ADR-170)."""

from __future__ import annotations

import json

from llm_localizator.core.key_marks import (
    END, START, decode_spans, has_marks, key_id, mark, strip_marks,
)
from llm_localizator.core.source_quality import pseudo_text
from llm_localizator.ops.source_ops import op_pseudo
from llm_localizator.ops.types import PseudoRequest

from tests.conftest import setup_project


def test_key_id_is_stable_and_namespaced() -> None:
    assert key_id("app", "greet") == key_id("app", "greet")
    assert key_id("app", "greet") != key_id("other", "greet")
    assert len(key_id("app", "greet")) == 8


def test_mark_round_trip_keeps_visible_text() -> None:
    hex_id = key_id("app", "greet")
    marked = mark("XXXXX {name}", hex_id)
    assert marked.startswith(START) and marked.endswith(END)
    assert strip_marks(marked) == "XXXXX {name}"
    assert has_marks(marked) and not has_marks("XXXXX")
    [span] = decode_spans(marked)
    assert span.hex_id == hex_id
    assert marked[span.start:span.end] == "XXXXX {name}"
    assert mark("", hex_id) == ""


def test_decode_nested_and_cut_off_strings() -> None:
    outer, inner = key_id("app", "outer"), key_id("app", "inner")
    rendered = "Hi " + mark("Go to " + mark("Settings", inner) + " now", outer)
    spans = decode_spans(rendered)
    assert [s.hex_id for s in spans] == [outer, inner]
    assert strip_marks(rendered[spans[1].start:spans[1].end]) == "Settings"
    cut = mark("A long label", inner)[:-4]  # the app truncated the text and lost the end marker
    [span] = decode_spans(cut)
    assert span.end is None


def test_marked_pseudo_keeps_icu_and_tags() -> None:
    value = "{n, plural, one {<b>#</b> file} other {# files}}"
    plain = pseudo_text(value, {"n"}, style="xxxx")
    assert strip_marks(mark(plain, key_id("", "files"))) == plain


def test_op_pseudo_key_ids(tmp_path, make_config) -> None:
    setup_project(tmp_path, {"greet": "Hello {name}", "bye": "Bye"})
    cfg = make_config(tmp_path)
    result = op_pseudo(cfg, PseudoRequest(locale="en-XX", key_ids=True))
    assert result.ok and result.data["keyIds"] is True
    written = json.loads((tmp_path / "messages" / "en-XX" / "app.json").read_text(encoding="utf-8"))
    assert strip_marks(written["greet"]) == "XXXXX {name}"
    [span] = decode_spans(written["greet"])
    assert span.hex_id == key_id("app", "greet")
    plain = op_pseudo(cfg, PseudoRequest(locale="en-XX"))
    assert plain.data["keyIds"] is False
    written = json.loads((tmp_path / "messages" / "en-XX" / "app.json").read_text(encoding="utf-8"))
    assert written["greet"] == "XXXXX {name}"
