"""Screen titles, the capture waiting list and capture progress (ADR-171). No browser."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from llm_localizator.catalog.screens import (
    ScreenStore, run_progress, screen_id, ui_context_by_key, ui_context_line,
)
from llm_localizator.ops import capture_screens as op_mod
from llm_localizator.ops.capture_screens import op_capture_screens, progress_line
from llm_localizator.ops.types import CaptureScreensRequest

from tests.catalog.test_screens import _unit

CAPTURE_KEYS = Path(__file__).resolve().parents[2] / "experiments" / "visual_qa" / "capture_keys.py"


def _merged_store(root) -> ScreenStore:
    store = ScreenStore(root)
    run = store.new_run({}, [("en", "/"), ("pl", "/")])
    store.write_unit(run, _unit("en", "/", {"save": "Save"}))
    store.write_unit(run, _unit("pl", "/", {"save": "Zapisz"}))
    store.finish(run, "done")
    store.merge(run)
    return store


def test_notes_round_trip_reach_tiles_for_key_and_prompt(tmp_path) -> None:
    store = _merged_store(tmp_path)
    assert screen_id("/", 0) == "/#0" and screen_id("/a", "2") == "/a#2"
    note = store.set_note("/", 0, "  Home  ", "Where people start. Second sentence.", by="web")
    assert note["title"] == "Home" and note["by"] == "web"
    assert store.notes()["/#0"]["description"].startswith("Where people start")
    occ = store.for_key("app", "save")[0]
    assert occ["screen"] == "/#0" and occ["title"] == "Home"
    assert ui_context_by_key(tmp_path, "en") == {
        "app.save": 'button; on screen "Home — Where people start."; page /'}
    # Empty title and description delete the note, and the prompt line loses it.
    assert store.set_note("/", 0, "", " ") is None and store.notes() == {}
    assert ui_context_by_key(tmp_path, "en") == {"app.save": "button; page /"}
    assert ui_context_line({"role": "link"}, "/x", note={"title": "Menu"}) == 'link; on screen "Menu"; page /x'


def test_waiting_list_merges_duplicates_and_pops_in_order(tmp_path) -> None:
    store = ScreenStore(tmp_path)
    first, pos, merged = store.enqueue("all", ["/b", "/a"], ["pl", "en"], by="web")
    assert (pos, merged) == (1, False) and first["pages"] == ["/a", "/b"]
    again, pos, merged = store.enqueue("all", ["/a", "/b", "/a"], ["en", "pl"])
    assert (pos, merged, again["id"]) == (1, True, first["id"])
    second, pos, _ = store.enqueue("stale", [], ["de"])
    assert pos == 2 and len(store.waiting()) == 2
    assert not store.dequeue("nope") and store.dequeue(second["id"])
    assert store.pop_waiting()["id"] == first["id"] and store.pop_waiting() is None


def test_op_start_queues_while_running_and_note_dequeue(tmp_path, make_config, monkeypatch) -> None:
    from tests.conftest import setup_project

    setup_project(tmp_path, {"save": "Save"}, existing={"save": "Zapisz"})
    cfg = make_config(tmp_path)
    monkeypatch.setattr(op_mod, "_running", lambda store: {"id": "r1", "status": "running"})
    req = CaptureScreensRequest(action="start", queue=True, pages=["/"], locales=["en", "pl"], by="web")
    first = op_capture_screens(cfg, req)
    assert first.ok and first.data["position"] == 1 and not first.data["merged"]
    assert "queued (position 1)" in first.lines[0]
    again = op_capture_screens(cfg, req)
    assert again.data["merged"] and "already waiting" in again.lines[0]
    status = op_capture_screens(cfg, CaptureScreensRequest(action="status"))
    assert any(line.startswith("waiting ") for line in status.lines)
    refused = op_capture_screens(cfg, CaptureScreensRequest(action="start"))
    assert not refused.ok and "--queue" in refused.lines[0]
    rid = first.data["queued"]["id"]
    assert op_capture_screens(cfg, CaptureScreensRequest(action="dequeue", request=rid)).ok
    assert not op_capture_screens(cfg, CaptureScreensRequest(action="dequeue", request=rid)).ok
    noted = op_capture_screens(cfg, CaptureScreensRequest(action="note", page="/", step=1, title="Menu open"))
    assert noted.ok and noted.data["screen"] == "/#1"
    assert ScreenStore(cfg.data_root()).notes()["/#1"]["title"] == "Menu open"
    assert not op_capture_screens(cfg, CaptureScreensRequest(action="note")).ok


def test_run_progress_fraction_and_estimate() -> None:
    assert run_progress(None) is None and run_progress({"units": []}) is None
    run = {"status": "running", "units": [
        {"status": "done", "started": "2026-12-04T10:00:00Z", "ended": "2026-12-04T10:01:00Z"},
        {"status": "running"}, {"status": "pending"}, {"status": "pending"}],
        "progress": {"unit": "pl|/", "locale": "pl", "page": "/", "phase": "capture", "step": 1, "steps": 2}}
    p = run_progress(run)
    assert p["done"] == 1 and p["total"] == 4 and p["fraction"] == 0.375
    assert p["eta"] == 150  # 60 s per unit × 2.5 units left
    assert "pl" in progress_line(p) and "/" in progress_line(p)
    done = run_progress({**run, "status": "done", "progress": None})
    assert done["eta"] is None and done["fraction"] == 0.25


@pytest.mark.skipif(not CAPTURE_KEYS.is_file(), reason="needs experiments/visual_qa (dev checkout only)")
def test_waiting_args_keeps_project_options_and_applies_the_request() -> None:
    spec = importlib.util.spec_from_file_location("capture_keys_for_test", CAPTURE_KEYS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    argv = ["--project", "demo", "--mode", "new", "--pages", "/x", "--k", "3", "--no-serve", "--resume", "r1"]
    out = module.waiting_args({"mode": "all", "pages": ["/a", "/b"], "locales": ["en", "pl"]}, argv)
    assert out == ["--project", "demo", "--k", "3", "--no-serve",
                   "--mode", "all", "--pages", "/a,/b", "--locales", "en,pl"]
    assert module.waiting_args({}, []) == ["--mode", "all"]
