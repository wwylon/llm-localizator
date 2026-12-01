"""Type-check ratchet: mypy on ``[tool.mypy] files`` must not report more errors than the baseline.

    python scripts/check_types.py            # fail when the error count rose
    python scripts/check_types.py --update   # write the lower count after fixing errors

The baseline lives in ``scripts/mypy_baseline.txt``. New code is checked from the first line; old errors are paid down
over time and the number can only go down.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

BASELINE = Path(__file__).with_name("mypy_baseline.txt")


def count_errors() -> tuple[int, str]:
    run = subprocess.run([sys.executable, "-m", "mypy"], capture_output=True, text=True)
    out = run.stdout + run.stderr
    match = re.search(r"Found (\d+) errors?", out)
    if match:
        return int(match.group(1)), out
    if "Success" in out:
        return 0, out
    return -1, out


def main(argv: list[str]) -> int:
    count, out = count_errors()
    if count < 0:
        print(out)
        print("mypy did not produce a result")
        return 2
    base = int(BASELINE.read_text(encoding="utf-8").strip()) if BASELINE.is_file() else None
    if "--update" in argv:
        BASELINE.write_text(f"{count}\n", encoding="utf-8")
        print(f"mypy baseline set to {count}")
        return 0
    if base is None:
        print("no baseline; run with --update first")
        return 2
    if count > base:
        print(out)
        print(f"mypy: {count} errors, baseline {base}: fix the new ones")
        return 1
    note = "" if count == base else f" (lower than baseline {base}: run with --update to lock it in)"
    print(f"mypy: {count} errors, baseline {base}{note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
