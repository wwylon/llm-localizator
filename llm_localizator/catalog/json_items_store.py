"""One JSON file of ``{"version": 1, "items": {id: record}}`` (GEN-11 P24).

Shared by the drafts, discussion and scan-decision stores. A missing or unreadable file
reads as no items; writes are atomic. Callers hold the project mutation lock (ADR-24).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .io import atomic_write_text, read_json

__all__ = ["JsonItemsStore"]


class JsonItemsStore:
    VERSION = 1

    def __init__(self, path: Path) -> None:
        self.path = path

    def items(self) -> dict[str, dict[str, Any]]:
        try:
            raw = read_json(self.path)
        except (OSError, ValueError):
            return {}
        items = raw.get("items") if isinstance(raw, dict) else None
        return items if isinstance(items, dict) else {}

    def get(self, item_id: str) -> dict[str, Any] | None:
        return self.items().get(item_id)

    def _write(self, items: dict[str, dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": self.VERSION, "items": items}
        atomic_write_text(self.path, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    def _remove(self, item_id: str) -> bool:
        items = self.items()
        if item_id not in items:
            return False
        del items[item_id]
        self._write(items)
        return True
