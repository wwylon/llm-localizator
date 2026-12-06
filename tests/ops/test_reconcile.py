"""Tests for the reconcile op (web Sync, ADR-168)."""

from __future__ import annotations

from llm_localizator.catalog import StateStore, make_entry
from llm_localizator.core.hash import src_hash
from llm_localizator.ops.reconcile import op_reconcile
from llm_localizator.ops.types import AdoptRequest

from tests.pipeline.test_translate import setup_project


def _entry(source: str, target: str, status: str = "machine") -> dict:
    entry = make_entry(source, "llama", status, provider="ollama")
    entry["tgt_sha"] = src_hash(target)
    return entry


def _project(project_root, make_config):
    setup_project(
        project_root,
        {"new": "New", "rewritten": "Hello there", "old": "Bye now", "copy": "Save", "typed": "Yes"},
        existing={"new": "Nowe", "rewritten": "Czesc tam", "old": "Pa", "copy": "Save", "typed": "Tak!"},
    )
    cfg = make_config(project_root)
    store = StateStore(cfg.state_dir)
    store.record("pl", "app", "rewritten", _entry("Hello", "Czesc"))   # English and translation changed
    store.record("pl", "app", "old", _entry("Bye", "Pa"))              # only English changed
    store.record("pl", "app", "typed", _entry("Yes", "Tak", "human"))  # a person's string was changed
    store.save("pl")
    return cfg


def test_preview_classifies_and_writes_nothing(project_root, make_config) -> None:
    cfg = _project(project_root, make_config)
    result = op_reconcile(cfg, AdoptRequest(locales=["pl"], dry_run=True))
    assert result.data["totals"] == {"record": 2, "outdated": 1, "conflict": 1, "same_as_source": 1}
    assert StateStore(cfg.state_dir).entry("pl", "app", "new") is None


def test_records_new_and_rewritten_only(project_root, make_config) -> None:
    cfg = _project(project_root, make_config)
    op_reconcile(cfg, AdoptRequest(locales=["pl"]))
    store = StateStore(cfg.state_dir)
    assert store.entry("pl", "app", "new")["status"] == "agent"
    rewritten = store.entry("pl", "app", "rewritten")
    assert rewritten["status"] == "agent"
    assert rewritten["src_sha"] == src_hash("Hello there")
    assert store.entry("pl", "app", "old")["src_sha"] == src_hash("Bye")
    assert store.entry("pl", "app", "typed")["status"] == "human"
    assert store.entry("pl", "app", "copy") is None
    assert op_reconcile(cfg, AdoptRequest(locales=["pl"])).data["totals"]["record"] == 0
