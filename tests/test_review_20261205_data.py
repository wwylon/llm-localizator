"""Code health review 2026-12-05: dropped CLI flags, lost sidecar records."""

from __future__ import annotations

import json
import os
import time

from llm_localizator.catalog import StateStore, make_entry
from llm_localizator.catalog._locale_json_store import LocaleJsonStore
from llm_localizator.catalog.import_formats import import_documents
from llm_localizator.cli import cmd_translate
from llm_localizator.cli.main import build_parser
from llm_localizator.ops import translate as ops_translate
from llm_localizator.ops.types import OpResult, TranslateRequest

from .conftest import setup_project


def _bump(path) -> None:
    newer = max(path.stat().st_mtime_ns + 1_000_000_000, time.time_ns())
    os.utime(path, ns=(newer, newer))


def _outside_write(path, payload) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")
    _bump(path)


def test_save_keeps_records_when_the_file_changed_underneath(tmp_path) -> None:
    store = LocaleJsonStore(tmp_path)
    store.load("pl")["keep"] = 1
    store.save("pl")
    store.load("pl")["mine"] = 2
    _outside_write(tmp_path / "pl.json", {"keep": 1, "theirs": 3})
    store.save("pl")
    assert json.loads((tmp_path / "pl.json").read_text()) == {"keep": 1, "mine": 2, "theirs": 3}


def test_a_second_record_after_an_outside_change_keeps_the_first(tmp_path) -> None:
    store = LocaleJsonStore(tmp_path)
    first = store.load("pl")
    first["a"] = 1
    _outside_write(tmp_path / "pl.json", {"theirs": 3})
    store.load("pl")["b"] = 2
    store.save("pl")
    assert json.loads((tmp_path / "pl.json").read_text()) == {"a": 1, "b": 2, "theirs": 3}


def test_translate_passes_manifest_and_multi_sample(tmp_path, make_config, monkeypatch) -> None:
    setup_project(tmp_path, {"greet": "Hello"})
    cfg = make_config(tmp_path)
    seen: list[TranslateRequest] = []
    monkeypatch.setattr(cmd_translate, "resolve", lambda *a: cfg)
    monkeypatch.setattr(ops_translate, "op_translate",
                        lambda c, req, **k: seen.append(req) or OpResult(ok=True, exit_code=0, command="translate", summary="x"))
    args = build_parser().parse_args(["translate", "--manifest", "work.json", "--multi-sample", "3"])
    cmd_translate.run_submit(args)
    assert seen[0].manifest == "work.json" and seen[0].multi_sample == 3


def test_submit_forwards_manifest_and_multi_sample(tmp_path, make_config, monkeypatch) -> None:
    setup_project(tmp_path, {"greet": "Hello"})
    cfg = make_config(tmp_path)
    seen: dict = {}
    monkeypatch.setattr(ops_translate, "check_ollama_model", lambda *a: None)
    monkeypatch.setattr(ops_translate, "enqueue_namespace_jobs",
                        lambda c, job, overrides, *a, **k: seen.update(overrides=overrides) or (True, [], ["t"]))
    ops_translate._submit(cfg, TranslateRequest(manifest="work.json", multi_sample=3))
    overrides = seen["overrides"]
    assert overrides["--multi-sample"] == "3" and overrides["--manifest"].endswith("work.json")


def test_import_holds_locked_keys_and_drops_the_stamp_on_new_text(tmp_path, make_config, make_catalog) -> None:
    setup_project(tmp_path, {"greet": "Hello", "bye": "Goodbye"}, existing={"greet": "Witaj", "bye": "Zegnaj"})
    cfg = make_config(tmp_path)
    catalog = make_catalog(cfg)
    state = StateStore(cfg.state_dir)
    state.record("pl", "app", "greet", {**make_entry("Hello", "m"), "locked": True})
    state.record("pl", "app", "bye", {**make_entry("Goodbye", "m"), "verified_at": "2026-12-01T00:00:00Z",
                                      "verified_by": "ann"})
    state.save("pl")
    doc = "namespace,key,pl\napp,greet,Czesc\napp,bye,Na razie\n"

    result = import_documents(cfg, catalog, [("in.csv", doc)], locales=["pl"], model="x")

    assert catalog.load("pl", "app") == {"greet": "Witaj", "bye": "Na razie"}
    assert any("locked" in str(e.get("error")) for e in result["errors"]), result
    assert "verified_at" not in StateStore(cfg.state_dir).entry("pl", "app", "bye")
