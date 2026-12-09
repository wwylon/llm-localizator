"""``llm-localizator badge`` — write a README coverage badge (SVG)."""

from __future__ import annotations

import argparse
from pathlib import Path

from ..catalog.io import atomic_write_text
from ..ops.badge import badge_svg
from ..projects import resolve

__all__ = ["run"]


def run(args: argparse.Namespace) -> int:
    cfg = resolve(args.project, args.config)
    svg = badge_svg(cfg, label=args.label)
    if not args.out:
        print(svg, end="")
        return 0
    out = Path(args.out)
    atomic_write_text(out, svg)
    print(f"wrote {out}")
    return 0
