"""W5 findings page: hits of the stored scan with decision ids, without scanning."""

from __future__ import annotations

import json
from pathlib import Path

from llm_localizator.catalog.scan_decisions import ScanDecisions, hit_id
from llm_localizator.ops.agent_hardcoded import cached_hit_rows
from llm_localizator.projects.config import load_config

BASE = (
    '[project]\nname = "demo"\nsource_locale = "en"\n\n'
    '[catalog]\nformat = "json-flat"\npath = "{locale}.json"\n\n'
    '[locales]\ntargets = ["pl"]\n'
)


def seed_scan_cache(cfg, hits: list[dict]) -> None:
    path = cfg.state_root() / "scan_cache.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"key": "k", "hits": hits, "ts": "2026-11-14T00:00:00+00:00",
                                "filesScanned": 3}), encoding="utf-8")


def test_no_cache_is_an_empty_state(tmp_path: Path) -> None:
    (tmp_path / ".llm-localize.toml").write_text(BASE, encoding="utf-8")
    cfg = load_config(tmp_path / ".llm-localize.toml")
    out = cached_hit_rows(cfg)
    assert out["cached"] is False and out["hits"] == [] and out["total"] == 0


def test_hits_are_paged(tmp_path: Path) -> None:
    (tmp_path / ".llm-localize.toml").write_text(BASE, encoding="utf-8")
    cfg = load_config(tmp_path / ".llm-localize.toml")
    hits = [
        {"file": f"src/{i}.js", "line": 1, "text": f"T{i}", "confidence": "high" if i < 3 else "low"}
        for i in range(6)
    ]
    seed_scan_cache(cfg, hits)
    page = cached_hit_rows(cfg, offset=0, limit=2, confidence="high")
    assert page["total"] == 6 and page["filteredTotal"] == 3
    assert len(page["hits"]) == 2 and page["hits"][0]["text"] == "T0"
    page2 = cached_hit_rows(cfg, offset=2, limit=2, confidence="high")
    assert len(page2["hits"]) == 1


def test_hits_carry_decision_ids(tmp_path: Path) -> None:
    (tmp_path / ".llm-localize.toml").write_text(BASE, encoding="utf-8")
    cfg = load_config(tmp_path / ".llm-localize.toml")
    hits = [
        {"file": "src/a.js", "line": 3, "text": "Save changes", "confidence": "high"},
        {"file": "src/b.js", "line": 9, "text": "Cancel", "confidence": "low"},
    ]
    seed_scan_cache(cfg, hits)
    ScanDecisions.for_project(cfg).decide(hit_id("src/b.js", "Cancel"), "ignored")
    out = cached_hit_rows(cfg)
    assert out["cached"] and out["filesScanned"] == 3
    by_text = {h["text"]: h for h in out["hits"]}
    assert by_text["Save changes"]["id"] == hit_id("src/a.js", "Save changes")
    assert by_text["Save changes"]["decision"] is None
    # Ignored hits stay listed so the page can show and undo them.
    assert by_text["Cancel"]["decision"] == "ignored"


def test_undecided_only_filters_before_paging_and_counts_match(tmp_path: Path) -> None:
    """Tier "High (2)" with both ignored showed an empty list: counts and list must use the same set."""
    (tmp_path / ".llm-localize.toml").write_text(BASE, encoding="utf-8")
    cfg = load_config(tmp_path / ".llm-localize.toml")
    hits = [{"file": f"src/{i}.js", "line": 1, "text": f"T{i}", "confidence": "high"} for i in range(5)]
    hits.append({"file": "src/z.js", "line": 1, "text": "Low one", "confidence": "low"})
    seed_scan_cache(cfg, hits)
    for i in range(3):
        ScanDecisions.for_project(cfg).decide(hit_id(f"src/{i}.js", f"T{i}"), "ignored")
    out = cached_hit_rows(cfg, offset=0, limit=2, confidence="high", undecided_only=True)
    assert out["undecided"] == {"high": 2, "medium": 0, "low": 1}
    assert out["filteredTotal"] == 2
    assert [h["text"] for h in out["hits"]] == ["T3", "T4"]  # the first page is not swallowed by decided hits
    shown_all = cached_hit_rows(cfg, confidence="high")
    assert shown_all["filteredTotal"] == 5


def test_batch_prompt_covers_every_shown_finding_with_its_code(tmp_path: Path) -> None:
    from llm_localizator.ops.explain_scan import BATCH_MAX, batch_prompt

    (tmp_path / ".llm-localize.toml").write_text(BASE, encoding="utf-8")
    cfg = load_config(tmp_path / ".llm-localize.toml")
    (tmp_path / "app.js").write_text('a();\nel("p", "", "Save changes");\nb();\n', encoding="utf-8")
    hits = [{"file": "app.js", "line": 2, "text": "Save changes", "confidence": "high", "reason": "el(…) shows it"},
            {"file": "gone.js", "line": 9, "text": "Missing file", "confidence": "low"}]
    prompt = batch_prompt(cfg, hits, "Use uiT(key, fallback).")
    assert "2 finding(s) in 2 file(s)" in prompt and "Use uiT(key, fallback)." in prompt
    assert "## 1. app.js:2" in prompt and '> 2 | el("p", "", "Save changes");' in prompt
    assert "## 2. gone.js:9" in prompt and "'Missing file'" in prompt  # no code, still listed
    assert prompt.count("If users see it:") == 1  # the rules once, not per finding
    many = [{"file": "app.js", "line": 2, "text": f"T{i}", "confidence": "low"} for i in range(BATCH_MAX + 5)]
    capped = batch_prompt(cfg, many)
    assert f"first {BATCH_MAX} of {BATCH_MAX + 5}" in capped and f"## {BATCH_MAX + 1}." not in capped
    assert batch_prompt(cfg, []) == ""


def test_hits_route_and_page_are_registered() -> None:
    from llm_localizator.web.get_policy import policy_for_get
    from llm_localizator.web.server import _Handler
    from llm_localizator.web.shell import route_for_path

    assert policy_for_get("/api/scan/hits") == "auth"
    assert _Handler._GET_ROUTES["/api/scan/hits"] == "_get_scan_hits"
    assert route_for_path("/app/hardcoded").id == "hardcoded"
