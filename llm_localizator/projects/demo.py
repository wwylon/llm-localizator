"""The packed demo: llm-localizator localizing itself (ADR-174).

A wheel cannot run code at install time, so the pack is unpacked on first use. It is seeded once:
removing the project does not bring it back until ``demo --reset``.
"""

from __future__ import annotations

from pathlib import Path

from .packfile import unpack
from .registry import load_registry, registry_home

__all__ = ["DEMO_NAME", "DEMO_PACK", "seed_demo"]

DEMO_NAME = "llm-localizator-demo"
DEMO_PACK = Path(__file__).resolve().parents[1] / "demo_pack" / "demo.llmpack"


def seed_demo(*, reset: bool = False) -> Path | None:
    """Config path of the demo project, unpacking it if this is the first time.

    Returns ``None`` when there is no pack, or the user removed the demo (without ``reset``).
    """
    known = load_registry().get(DEMO_NAME)
    if known is not None and known.config_path.is_file() and not reset:
        return known.config_path
    marker = registry_home() / "demo" / ".seeded"
    if not DEMO_PACK.is_file() or (marker.exists() and not reset):
        return None
    unpack(DEMO_PACK, dest=registry_home() / "demo" / DEMO_NAME, replace=reset)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("seeded\n", encoding="utf-8")
    return load_registry()[DEMO_NAME].config_path
