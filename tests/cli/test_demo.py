"""``llm-localizator demo`` resolves the fixture and runs smoke checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from llm_localizator.cli.cmd_demo import resolve_demo_root
from llm_localizator.cli.main import main


def test_resolve_demo_root_finds_examples() -> None:
    root = resolve_demo_root()
    assert (root / ".llm-localize.toml").is_file()
    assert (root / "src" / "App.tsx").is_file()


def test_resolve_demo_root_explicit(tmp_path: Path) -> None:
    root = resolve_demo_root()
    assert resolve_demo_root(root) == root.resolve()
    missing = tmp_path / "empty"
    missing.mkdir()
    with pytest.raises(FileNotFoundError, match=".llm-localize.toml"):
        resolve_demo_root(missing)


def test_resolve_demo_root_writable_copies_package_fixture(tmp_path: Path, monkeypatch) -> None:
    from llm_localizator.cli import cmd_demo

    fixture = resolve_demo_root()
    dest = tmp_path / "llm_localizator_demo_app"
    monkeypatch.setattr(cmd_demo.tempfile, "gettempdir", lambda: str(tmp_path))
    # Force the packaged-fixture path by skipping repo-relative candidates.
    monkeypatch.setattr(cmd_demo, "_REPO_REL", Path("_no_such_demo_app"))
    monkeypatch.setattr(cmd_demo, "_PACKAGE_FIXTURE", fixture)
    copied = resolve_demo_root(writable=True)
    assert copied == dest.resolve()
    assert (copied / ".llm-localize.toml").is_file()
    assert copied != fixture.resolve()


def test_demo_smoke_exits_zero() -> None:
    assert main(["demo"]) == 0


def test_demo_help_lists_web_flag() -> None:
    import argparse

    from llm_localizator.cli.main import build_parser

    sub = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    text = sub.choices["demo"].format_help()
    assert "--web" in text and "--root" in text
