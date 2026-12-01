"""Web Ops handlers pass ``changed_only`` / ``paths`` into scan requests."""

from __future__ import annotations

import subprocess
from pathlib import Path

from llm_localizator.ops import dispatch_cmds
from llm_localizator.projects.config import load_config


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _project(tmp_path: Path) -> object:
    (tmp_path / ".llm-localize.toml").write_text(
        '[project]\nname = "t"\nsource_locale = "en"\n\n'
        '[catalog]\nformat = "json-flat"\npath = "{locale}.json"\n\n'
        '[locales]\ntargets = ["pl"]\n\n'
        '[scan]\nadapter = "react"\nsrc_dirs = ["src"]\n',
        encoding="utf-8",
    )
    (tmp_path / "en.json").write_text('{"hi": "Hi"}\n', encoding="utf-8")
    (tmp_path / "pl.json").write_text('{"hi": "Czesc"}\n', encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "App.tsx").write_text('export const label = "Save"\n', encoding="utf-8")
    return load_config(tmp_path / ".llm-localize.toml")


def test_agent_hardcoded_dispatch_passes_paths(monkeypatch, tmp_path: Path) -> None:
    cfg = _project(tmp_path)
    seen = {}

    class _Result:
        def to_dict(self) -> dict:
            return {"ok": True}

    def _capture(cfg, req):
        seen["req"] = req
        return _Result()

    monkeypatch.setattr(dispatch_cmds, "op_agent_hardcoded", _capture)
    out = dispatch_cmds._REGISTRY["agent_hardcoded"](
        cfg, {"paths": "src/App.tsx", "format": "json"}, None,
    )
    assert out["ok"] is True
    assert seen["req"].paths == ["src/App.tsx"]


def test_agent_hardcoded_dispatch_changed_only_empty(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    cfg = _project(tmp_path)
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    out = dispatch_cmds._REGISTRY["agent_hardcoded"](
        cfg, {"changed_only": True, "format": "json"}, None,
    )
    assert out["ok"] is False and out["exit_code"] == 2
    assert "no changed source files" in out["summary"]


def test_scan_dispatch_changed_only_resolves_git(monkeypatch, tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    cfg = _project(tmp_path)
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    (tmp_path / "src" / "New.tsx").write_text('export const n = "New"\n', encoding="utf-8")
    seen = {}

    class _Result:
        def to_dict(self) -> dict:
            return {"ok": True}

    def _capture(cfg, req):
        seen["req"] = req
        return _Result()

    monkeypatch.setattr(dispatch_cmds, "op_scan", _capture)
    out = dispatch_cmds._REGISTRY["scan"](cfg, {"changed_only": True}, None)
    assert out["ok"] is True
    assert seen["req"].paths == ["src/New.tsx"]


def test_validate_dispatch_merges_changed_only_into_diff_scope(monkeypatch, tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    cfg = _project(tmp_path)
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    (tmp_path / "src" / "New.tsx").write_text("x\n", encoding="utf-8")
    seen = {}

    class _Result:
        def to_dict(self) -> dict:
            return {"ok": True}

    def _capture(cfg, req, catalog=None):
        seen["req"] = req
        return _Result()

    monkeypatch.setattr(dispatch_cmds, "op_validate", _capture)
    out = dispatch_cmds._REGISTRY["validate"](cfg, {"changed_only": True}, None)
    assert out["ok"] is True
    scope = [Path(p).name for p in (seen["req"].diff_scope or [])]
    assert "New.tsx" in scope
