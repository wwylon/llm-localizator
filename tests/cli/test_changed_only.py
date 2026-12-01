"""``resolve_path_scope`` and CLI ``--changed-only`` exit behaviour."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from llm_localizator.cli.changed_only import resolve_path_scope
from llm_localizator.cli.main import main


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _repo_with_change(tmp_path: Path) -> Path:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "keep.txt").write_text("a\n", encoding="utf-8")
    _git(tmp_path, "add", "keep.txt")
    _git(tmp_path, "commit", "-m", "init")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "App.tsx").write_text("export const x = 1\n", encoding="utf-8")
    return tmp_path


def test_resolve_path_scope_none_without_flags(tmp_path: Path) -> None:
    assert resolve_path_scope(tmp_path) is None


def test_resolve_path_scope_explicit_paths(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.ts").write_text("a", encoding="utf-8")
    (tmp_path / "src" / "b.ts").write_text("b", encoding="utf-8")
    scoped = resolve_path_scope(tmp_path, paths=["src/a.ts", "missing.ts"])
    assert scoped == ["src/a.ts"]


def test_resolve_path_scope_changed_only(tmp_path: Path) -> None:
    root = _repo_with_change(tmp_path)
    scoped = resolve_path_scope(root, changed_only=True)
    assert scoped is not None and "src/App.tsx" in scoped


def test_resolve_path_scope_changed_only_clean_raises(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "a.txt").write_text("a\n", encoding="utf-8")
    _git(tmp_path, "add", "a.txt")
    _git(tmp_path, "commit", "-m", "init")
    with pytest.raises(ValueError, match="no changed source files"):
        resolve_path_scope(tmp_path, changed_only=True)


def test_cli_validate_changed_only_clean_exits_2(tmp_path: Path, monkeypatch) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / ".llm-localize.toml").write_text(
        '[project]\nname = "t"\nsource_locale = "en"\n\n'
        '[catalog]\nformat = "json-flat"\npath = "{locale}.json"\n\n'
        '[locales]\ntargets = ["pl"]\n',
        encoding="utf-8",
    )
    (tmp_path / "en.json").write_text('{"a": "A"}\n', encoding="utf-8")
    (tmp_path / "pl.json").write_text('{"a": "A"}\n', encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    monkeypatch.chdir(tmp_path)
    assert main(["validate", "--changed-only"]) == 2


def test_cli_agent_hardcoded_changed_only_clean_exits_2(tmp_path: Path, monkeypatch) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / ".llm-localize.toml").write_text(
        '[project]\nname = "t"\nsource_locale = "en"\n\n'
        '[catalog]\nformat = "json-flat"\npath = "{locale}.json"\n\n'
        '[locales]\ntargets = ["pl"]\n\n'
        '[scan]\nadapter = "react"\nsrc_dirs = ["src"]\n',
        encoding="utf-8",
    )
    (tmp_path / "en.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "App.tsx").write_text('export const t = "Hi"\n', encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    monkeypatch.chdir(tmp_path)
    assert main(["agent-hardcoded", "--changed-only", "--format", "json"]) == 2
