#!/usr/bin/env python3
"""Fail when hot modules grow past soft line budgets (deep-health Wave 4).

Run: ``python scripts/check_module_budgets.py`` from the repo root.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Soft caps after Wave 2 splits. Raise deliberately when a justified growth
# lands; prefer extracting a sibling module instead.
BUDGETS: dict[str, int] = {
    "llm_localizator/web/static/editor.js": 1300,  # core; panes live in editor-*.js
    "llm_localizator/web/static/editor-pane.js": 900,
    "llm_localizator/pipeline/translate.py": 1600,
    "llm_localizator/cli/main.py": 1400,
    "llm_localizator/web/server.py": 1400,
    "llm_localizator/web/server_logic.py": 1200,
    "llm_localizator/projects/config_load.py": 1200,
    "llm_localizator/ops/agent_hardcoded.py": 1200,
    "llm_localizator/ops/dispatch_cmds.py": 1200,  # git-scope / ops parity flags
    "llm_localizator/web/handlers_get.py": 800,
    "llm_localizator/ops/console.py": 1100,
}


def main() -> int:
    failed = 0
    for rel, cap in sorted(BUDGETS.items()):
        path = ROOT / rel
        if not path.is_file():
            print(f"MISSING {rel}", file=sys.stderr)
            failed += 1
            continue
        lines = sum(1 for _ in path.open(encoding="utf-8", errors="ignore"))
        status = "OK" if lines <= cap else "OVER"
        print(f"{status:4} {lines:5d}/{cap:<5d} {rel}")
        if lines > cap:
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
