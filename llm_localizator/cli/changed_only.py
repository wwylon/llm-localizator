"""Shared ``--changed-only`` / ``--since`` resolution for scan commands."""

from __future__ import annotations

from pathlib import Path

from ..ops.git_scope import git_changed_paths, normalize_repo_paths

__all__ = ["resolve_path_scope"]


def resolve_path_scope(
    root: Path,
    *,
    changed_only: bool = False,
    since: str | None = None,
    paths: list[str] | None = None,
) -> list[str] | None:
    """Return relative paths to scan, or None for a full-tree run.

    Raises ``ValueError`` when ``--changed-only`` finds no git changes (or git
    is unavailable) so the CLI can exit with a clear message.
    """
    explicit = list(paths or [])
    if not changed_only and not since and not explicit:
        return None
    collected: list[str] = []
    if changed_only or since:
        collected.extend(git_changed_paths(root, since=since))
    if explicit:
        collected.extend(normalize_repo_paths(root, explicit))
    scoped = normalize_repo_paths(root, collected)
    if changed_only and not scoped:
        raise ValueError(
            "no changed source files in git "
            "(working tree clean, or not a git repository)"
        )
    return scoped
