"""Per-string bakeoff details, and scoring in a second pass so two models never alternate per key."""

from __future__ import annotations

from types import SimpleNamespace

from llm_localizator.pipeline.bakeoff import Cell, KeyRow, run_cell


class Fake:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.stopped: list[str] = []

    def complete(self, request) -> str:
        self.calls.append(request.model)
        if request.model == "scorer":
            return "Save"
        # a lost placeholder for the second string
        return "Cześć" if "Hello" in request.prompt else "Zapisz"

    def stop(self, model: str) -> None:
        self.stopped.append(model)


CFG = SimpleNamespace(domain="an app", style_for=lambda loc: ("informal",), provider=SimpleNamespace(
    timeout_single_s=5))
KEYS = [KeyRow("btn.save", "Save", "buttons", "btn.save"),
        KeyRow("var.hi", "Hello, {name}", "variables", "var.hi")]


def _run(mode: str = "consumer"):
    provider = Fake()
    cell = Cell(model="translator", locale="pl", mode=mode, family="chat")
    result = run_cell(provider, cell, KEYS, cfg=CFG, glossary={}, score_model="scorer", report=lambda m: None)
    return provider, result


def test_every_string_has_a_row_with_status_and_text() -> None:
    _, result = _run()
    assert [r["key"] for r in result.rows] == ["btn.save", "var.hi"]
    ok, bad = result.rows
    assert ok["status"] == "ok" and ok["translation"] == "Zapisz" and ok["bucket"] == "buttons"
    assert ok["back"] == "Save" and 0 <= ok["score"] <= 1
    assert bad["status"] == "rejected" and bad["translation"] == "Cześć" and bad["reason"]
    assert bad["score"] is None
    assert result.out_map == {"btn.save": "Zapisz"}


def test_translates_everything_before_scoring_and_frees_the_translator() -> None:
    provider, result = _run()
    assert provider.calls == ["translator", "translator", "scorer"]
    assert provider.stopped == ["translator", "scorer"]
    assert result.translate_s <= result.wall


def test_self_scoring_does_not_unload() -> None:
    provider, _ = _run("stripped")
    assert provider.stopped == []
