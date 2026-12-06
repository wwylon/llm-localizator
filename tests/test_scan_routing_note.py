"""[scan] routing_note: the project's own wording for how agents route a literal (wins over the scanner default)."""

from __future__ import annotations

from pathlib import Path

from llm_localizator.projects import load_config
from llm_localizator.scan import scanner_from_config

BASE = '[project]\nname = "demo"\n[scan]\nadapter = "raw-js"\nsrc_dirs = ["web"]\n'


def test_default_wording_without_the_key(tmp_path: Path) -> None:
    (tmp_path / ".llm-localize.toml").write_text(BASE, encoding="utf-8")
    scanner = scanner_from_config(load_config(tmp_path / ".llm-localize.toml"))
    assert "i18n.t()" in scanner.routing_note


def test_project_wording_wins(tmp_path: Path) -> None:
    (tmp_path / ".llm-localize.toml").write_text(BASE + 'routing_note = "Use uiT(key, fallback)."\n', encoding="utf-8")
    cfg = load_config(tmp_path / ".llm-localize.toml")
    assert cfg.scan_routing_note == "Use uiT(key, fallback)."
    assert scanner_from_config(cfg).routing_note == "Use uiT(key, fallback)."


def test_this_repo_tells_agents_to_use_uit() -> None:
    cfg = load_config(Path(__file__).resolve().parents[1] / ".llm-localize.toml")
    assert "uiT(" in scanner_from_config(cfg).routing_note
