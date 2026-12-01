"""Resolve git-changed paths for ``--changed-only`` / ``--diff-scope`` sugar."""

from __future__ import annotations

import subprocess
from pathlib import Path

__all__ = ["git_changed_paths", "normalize_repo_paths"]


def normalize_repo_paths(root: Path, paths: list[str] | list[Path]) -> list[str]:
    """Return paths relative to *root* as posix strings (existing files only)."""
    root = root.resolve()
    out: list[str] = []
    seen: set[str] = set()
    for raw in paths:
        p = Path(raw)
        if not p.is_absolute():
            p = root / p
        try:
            rel = p.resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        if rel in seen:
            continue
        seen.add(rel)
        if (root / rel).is_file():
            out.append(rel)
    return out


def git_changed_paths(root: Path, *, since: str | None = None) -> list[str]:
    """Files changed in the working tree (and vs *since* when set).

    Uses ``git diff --name-only`` against ``HEAD`` (unstaged + staged) and,
    when *since* is set, also ``git diff --name-only <since>...HEAD``.
    Returns paths relative to *root*. Empty list when git is unavailable or
    the directory is not a repository.
    """
    root = root.resolve()
    names: list[str] = []
    seen: set[str] = set()

    def _run(args: list[str]) -> None:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except OSError:
            return
        if proc.returncode != 0:
            return
        for line in proc.stdout.splitlines():
            rel = line.strip().replace("\\", "/")
            if not rel or rel in seen:
                continue
            seen.add(rel)
            if (root / rel).is_file():
                names.append(rel)

    # Unstaged + staged vs HEAD.
    _run(["diff", "--name-only", "HEAD"])
    _run(["diff", "--name-only", "--cached"])
    # Untracked files that are not ignored.
    _run(["ls-files", "--others", "--exclude-standard"])
    if since:
        _run(["diff", "--name-only", f"{since}...HEAD"])
    return names
