#!/usr/bin/env python3
"""Fail if this repo's UI catalogues are not fully translated (publish gate).

Active targets in ``.llm-localize.toml`` must have zero missing, stale, or
unrecorded keys. ``validate`` must report zero errors (warnings are OK).
When ``en-XX.json`` exists, its key count must match English.

    python scripts/dogfood_l10n_gate.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_localizator.catalog import catalog_for  # noqa: E402
from llm_localizator.ops.agent_hardcoded import _en_xx_chrome_status  # noqa: E402
from llm_localizator.ops.status import collect  # noqa: E402
from llm_localizator.ops.types import ValidateRequest  # noqa: E402
from llm_localizator.ops.validate import op_validate  # noqa: E402
from llm_localizator.projects import load_config  # noqa: E402


def main() -> int:
    cfg = load_config(ROOT / ".llm-localize.toml")
    catalog = catalog_for(cfg)
    rows = collect(cfg, catalog)
    bad: list[str] = []
    for r in rows:
        if r.frozen:
            continue
        if r.missing or r.stale or r.no_record:
            bad.append(
                f"{r.locale}: coverage={r.coverage:.1%} "
                f"missing={r.missing} stale={r.stale} unrecorded={r.no_record}"
            )
    if bad:
        print("dogfood l10n gate FAIL — active locales must be fully translated:")
        for line in bad:
            print(f"  {line}")
        print(
            "Fix: llm-localizator adopt && llm-localizator translate && "
            "llm-localizator pseudo --locale en-XX"
        )
        return 1

    result = op_validate(cfg, ValidateRequest(detail="summary"), catalog=catalog)
    errors = int((result.data or {}).get("errors") or 0)
    if errors or result.exit_code == 1:
        print(f"dogfood l10n gate FAIL — validate: {result.summary}")
        for line in (result.lines or [])[:20]:
            print(f"  {line}")
        return 1

    xx = _en_xx_chrome_status(cfg)
    if xx.get("lagging"):
        print(
            "dogfood l10n gate FAIL — en-XX lags EN "
            f"(en={xx.get('enKeyCount')}, en-XX={xx.get('keyCount')}); "
            "run: llm-localizator pseudo --locale en-XX"
        )
        return 1

    print(
        f"dogfood l10n gate OK — {len(rows)} locale(s), "
        f"{rows[0].total if rows else 0} source key(s), "
        f"validate errors=0 (exit={result.exit_code})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
