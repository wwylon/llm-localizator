"""Side files for the hardcoded-scan cache key stay inside ``[scan] src_dirs`` (plus the root)."""

from __future__ import annotations

from pathlib import Path

from llm_localizator.ops.agent_hardcoded import _collect_side_sigs


def _touch(path: Path, text: str = "{}") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_src_dirs_limit_the_walk(tmp_path: Path) -> None:
    _touch(tmp_path / "package.json")
    _touch(tmp_path / "app" / "ios" / "Localizable.strings", '"a" = "b";')
    _touch(tmp_path / "experiments" / "corpus" / "package.json")
    everything = _collect_side_sigs(tmp_path)
    assert set(everything) == {
        "package.json", "app/ios/Localizable.strings", "experiments/corpus/package.json",
    }
    scoped = _collect_side_sigs(tmp_path, ["app"])
    assert set(scoped) == {"package.json", "app/ios/Localizable.strings"}
    # Same relative keys either way, so a cache written by one walk still matches the other.
    assert scoped["app/ios/Localizable.strings"] == everything["app/ios/Localizable.strings"]


def test_missing_src_dir_is_ignored(tmp_path: Path) -> None:
    _touch(tmp_path / "go.mod", "module x")
    assert set(_collect_side_sigs(tmp_path, ["nope"])) == {"go.mod"}
