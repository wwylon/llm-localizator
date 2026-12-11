"""``llm-localizator compile`` — turn gettext ``.po`` catalogues into the files runtimes load (ADR-179)."""

from __future__ import annotations

import argparse

from ..ops.compile import CompileRequest, op_compile
from ..projects import resolve

__all__ = ["run"]


def run(args: argparse.Namespace) -> int:
    cfg = resolve(args.project, args.config)
    res = op_compile(cfg, CompileRequest(locales=args.locale, wordpress=args.wordpress,
                                         include_source=args.include_source))
    for line in res.lines:
        print(line)
    if not res.ok or not res.lines:
        print(res.summary)
    return res.exit_code
