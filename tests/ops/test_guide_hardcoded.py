"""The hardcoded review step counts only findings that still wait for a decision."""

from __future__ import annotations

import json

from llm_localizator.catalog.scan_decisions import IGNORED, ScanDecisions, hit_id
from llm_localizator.ops import agent_hardcoded, guide


def test_status_counts_undecided_hits(project_root, make_config) -> None:
    cfg = make_config(project_root)
    cfg.state_root().mkdir(parents=True, exist_ok=True)
    hits = [{"file": "a.js", "line": n, "text": text, "confidence": "high"} for n, text in ((1, "Save"), (2, "Cancel"))]
    (cfg.state_root() / "scan_cache.json").write_text(
        json.dumps({"key": "k", "filesScanned": 1, "hits": hits}), encoding="utf-8")
    ScanDecisions.for_project(cfg).decide(hit_id("a.js", "Save"), IGNORED)
    status = agent_hardcoded.scan_cache_status(cfg)
    assert status["counts"]["high"] == 2 and status["undecided"]["high"] == 1


def test_step_is_done_when_every_finding_is_decided(project_root, make_config, monkeypatch) -> None:
    cfg = make_config(project_root, scan_adapter="raw-js")
    monkeypatch.setattr(agent_hardcoded, "scan_cache_status", lambda cfg: {
        "cached": True, "stale": False, "counts": {"high": 2}, "undecided": {"high": 0, "medium": 0},
    })
    assert guide._step_hardcoded_loop(cfg).status == "done"
