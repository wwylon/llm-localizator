"""``llm-localizator compile`` — turn gettext ``.po`` catalogues into the files runtimes load (ADR-179)."""

from __future__ import annotations

import argparse

from ..catalog import catalog_for
from ..catalog.gettext_compile import compile_po_file
from ..projects import resolve

__all__ = ["run"]


def run(args: argparse.Namespace) -> int:
    cfg = resolve(args.project, args.config)
    if cfg.catalog_format not in ("po", "gettext"):
        print(f"compile works on gettext catalogues; this project uses {cfg.catalog_format}")
        return 64
    wordpress = {"yes": True, "no": False}.get(args.wordpress,
                                               cfg.catalog_path.replace("\\", "/").startswith("languages/"))
    catalog = catalog_for(cfg)
    locales = args.locale or [loc for loc in catalog.locales_present()
                              if args.include_source or loc != cfg.source_locale]
    namespaces = catalog.namespaces() or [None]
    total = 0
    for loc in locales:
        for ns in namespaces:
            po = catalog.path_for(loc, ns)
            if not po.is_file() or po.suffix != ".po":
                continue
            res = compile_po_file(po, wordpress=wordpress, domain=ns or None, locale=loc)
            total += 1
            skipped = f", {res.skipped} left out (fuzzy or untranslated)" if res.skipped else ""
            print(f"{po}: {res.entries} message(s){skipped}")
            for path in res.written:
                print(f"  wrote {path}")
    if not total:
        print("no .po files to compile")
        return 1
    return 0
