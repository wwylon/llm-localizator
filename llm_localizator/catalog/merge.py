"""Three-way merge of JSON message catalogues, key by key (the ``git-merge`` driver).

A line merge corrupts JSON when two branches add keys next to each other. Here the three versions are parsed and
merged per key, so independent edits never collide and only a real clash (both sides changed one key to different
text) is a conflict. On a clash the *ours* text is kept and the key is reported; nothing is silently dropped.
Key order follows *ours*; keys only *theirs* added are appended in their order.
"""

from __future__ import annotations

import json
from pathlib import Path

from .io import atomic_write_text

__all__ = ["merge3", "merge_files"]

_MISSING = object()


def merge3(base: dict, ours: dict, theirs: dict, _path: str = "") -> tuple[dict, list[str]]:
    """Merge ``theirs`` and ``ours`` against their common ``base``; return ``(merged, conflicting key paths)``."""
    merged: dict = {}
    conflicts: list[str] = []
    for key in [*ours, *(k for k in theirs if k not in ours)]:
        path = f"{_path}.{key}" if _path else key
        b, o, t = base.get(key, _MISSING), ours.get(key, _MISSING), theirs.get(key, _MISSING)
        if isinstance(o, dict) and isinstance(t, dict):
            sub, sub_conflicts = merge3(b if isinstance(b, dict) else {}, o, t, path)
            merged[key] = sub
            conflicts += sub_conflicts
            continue
        if o == t:
            value = o
        elif o == b:
            value = t
        elif t == b:
            value = o
        else:
            value = o
            conflicts.append(path)
        if value is not _MISSING:
            merged[key] = value
    return merged, conflicts


def _load(path: Path) -> dict:
    text = path.read_text(encoding="utf-8").strip()
    data = json.loads(text) if text else {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: a catalogue must be a JSON object")
    return data


def merge_files(base: Path, ours: Path, theirs: Path) -> list[str]:
    """Merge three catalogue files; the result replaces ``ours``. Returns the conflicting key paths."""
    merged, conflicts = merge3(_load(base), _load(ours), _load(theirs))
    atomic_write_text(ours, json.dumps(merged, ensure_ascii=False, indent=2) + "\n")
    return conflicts
