"""Key-level three-way merge of JSON catalogues (git-merge driver)."""

from __future__ import annotations

import json
from pathlib import Path

from llm_localizator.catalog.merge import merge3, merge_files


def test_independent_edits_merge_without_conflict() -> None:
    base = {"a": "A", "b": "B"}
    merged, conflicts = merge3(base, {"a": "A2", "b": "B", "x": "X"}, {"a": "A", "b": "B2", "y": "Y"})
    assert conflicts == [] and merged == {"a": "A2", "b": "B2", "x": "X", "y": "Y"}
    assert list(merged) == ["a", "b", "x", "y"]


def test_same_key_changed_differently_keeps_ours_and_reports() -> None:
    merged, conflicts = merge3({"a": "A"}, {"a": "mine"}, {"a": "theirs"})
    assert merged == {"a": "mine"} and conflicts == ["a"]


def test_identical_change_on_both_sides_is_not_a_conflict() -> None:
    assert merge3({"a": "A"}, {"a": "Z"}, {"a": "Z"}) == ({"a": "Z"}, [])


def test_deletions_and_nested_keys() -> None:
    base = {"n": {"p": "P", "q": "Q"}, "gone": "G", "kept": "K"}
    ours = {"n": {"p": "P2", "q": "Q"}, "kept": "K"}
    theirs = {"n": {"p": "P", "q": "Q2", "r": "R"}, "kept": "K"}
    merged, conflicts = merge3(base, ours, theirs)
    assert conflicts == []
    assert merged == {"n": {"p": "P2", "q": "Q2", "r": "R"}, "kept": "K"}


def test_edit_against_delete_keeps_the_edit_and_reports() -> None:
    merged, conflicts = merge3({"a": "A"}, {"a": "A2"}, {})
    assert merged == {"a": "A2"} and conflicts == ["a"]


def test_merge_files_writes_into_ours(tmp_path: Path) -> None:
    def put(name: str, data: dict) -> Path:
        path = tmp_path / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    base, ours, theirs = put("b.json", {"a": "A"}), put("o.json", {"a": "A", "x": "Zażółć"}), put("t.json", {"a": "A", "y": "Y"})
    assert merge_files(base, ours, theirs) == []
    text = ours.read_text(encoding="utf-8")
    assert json.loads(text) == {"a": "A", "x": "Zażółć", "y": "Y"} and "Zażółć" in text and text.endswith("\n")
