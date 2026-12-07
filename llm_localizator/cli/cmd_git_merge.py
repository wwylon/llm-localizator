"""``llm-localizator git-merge`` — git merge driver for JSON catalogues (key-level three-way merge)."""

from __future__ import annotations

import argparse
from pathlib import Path

from ..catalog.merge import merge_files

__all__ = ["run"]


def run(args: argparse.Namespace) -> int:
    try:
        conflicts = merge_files(Path(args.base), Path(args.ours), Path(args.theirs))
    except (OSError, ValueError) as exc:
        print(f"git-merge: {exc}")
        return 2
    for key in conflicts:
        print(f"conflict: {key} (kept ours)")
    return 1 if conflicts else 0
