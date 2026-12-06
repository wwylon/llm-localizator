"""``llm-localizator capture-screens`` — screenshots per string with layout checks (ADR-170)."""

from __future__ import annotations

import argparse
import json

from ..ops.capture_screens import ACTIONS, op_capture_screens
from ..ops.types import CaptureScreensRequest
from ..projects import resolve

__all__ = ["run"]


def run(args: argparse.Namespace) -> int:
    # `capture-screens --config X start`: with no project, argparse fills `project` first.
    if args.action == "status" and args.project in ACTIONS and args.config:
        args.action, args.project = args.project, None
    cfg = resolve(args.project, args.config)
    result = op_capture_screens(cfg, CaptureScreensRequest(
        action=args.action, mode=args.mode, pages=args.pages, locales=args.locales, keys=args.keys,
        k=args.k, quality=args.quality, serve=args.serve, wait=not args.background,
        dry_run=args.dry_run, queue=args.queue, page=args.page, step=args.step, title=args.title,
        description=args.description, request=args.request, by="cli",
    ))
    if args.fmt == "json":
        print(json.dumps(result.data, indent=2, ensure_ascii=False))
    else:
        for line in result.lines:
            print(line)
    return result.exit_code
