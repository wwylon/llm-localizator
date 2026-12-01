"""Coverage ratchet: total line+branch coverage on the quick lane may not drop.

    python scripts/coverage_gate.py            # measure and compare with the floor
    python scripts/coverage_gate.py --update   # raise the floor to today's number

Runs serially: coverage does not follow pytest-xdist workers without pytest-cov.
The floor lives in ``scripts/coverage_floor.txt`` (one number, percent).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOOR = ROOT / "scripts" / "coverage_floor.txt"
MARKERS = "not slow and not ollama and not live_bridge and not browser"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, text=True)


def measure() -> float:
    _run("coverage", "erase")
    tests = _run("coverage", "run", "--parallel-mode", "-m", "pytest", "-q", "-p", "no:cacheprovider",
                 "-m", MARKERS)
    if tests.returncode != 0:
        print(tests.stdout[-2000:], file=sys.stderr)
        raise SystemExit("tests failed; coverage not measured")
    _run("coverage", "combine", "-q")
    report = _run("coverage", "report", "--format=total")
    return float(report.stdout.strip())


def main() -> int:
    total = measure()
    floor = float(FLOOR.read_text(encoding="utf-8").strip()) if FLOOR.exists() else 0.0
    if "--update" in sys.argv:
        FLOOR.write_text(f"{int(total)}\n", encoding="utf-8")
        print(f"coverage {total:.1f}% -> floor set to {int(total)}%")
        return 0
    print(f"coverage {total:.1f}% (floor {floor:.0f}%)")
    if total + 1e-9 < floor:
        print(f"coverage dropped below the floor ({floor:.0f}%): add tests", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
