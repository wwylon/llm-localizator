"""``llm-localizator web`` -- serve the local translation browser."""

from __future__ import annotations

import argparse

from ..projects import ConfigError, resolve
from ..projects.demo import DEMO_NAME, seed_demo
from ..projects.registry import load_registry
from ..web import DEFAULT_MARKETING_PORT, serve

__all__ = ["run"]


def run(args: argparse.Namespace) -> int:
    try:
        cfg = resolve(args.project, args.config)
    except ConfigError:
        # Nothing named and no project of the user's own: show the packed demo (ADR-174).
        if args.project or args.config or set(load_registry()) - {DEMO_NAME} or seed_demo() is None:
            raise
        print(f"no project of your own yet: opening the built-in demo ({DEMO_NAME})")
        cfg = resolve(DEMO_NAME, None)
    if getattr(args, "paranoid", False):
        cfg.allow_cloud = False
        cfg.overlay_edit = False
    marketing_port: int | None
    if getattr(args, "no_marketing", False):
        marketing_port = None
    else:
        marketing_port = int(getattr(args, "marketing_port", DEFAULT_MARKETING_PORT))
    return serve(
        cfg,
        port=args.port,
        open_browser=not args.no_browser,
        paranoid=bool(getattr(args, "paranoid", False)),
        marketing_port=marketing_port,
    )
