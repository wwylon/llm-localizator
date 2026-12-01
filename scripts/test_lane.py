"""Run the test suite in one of two lanes (hermetic, no model, no network).

    python scripts/test_lane.py quick   # skips tests marked slow; for every edit
    python scripts/test_lane.py full    # everything the default run covers; before a commit that touches the scanner
    python scripts/test_lane.py quick tests/test_doctor.py -k strict   # extra pytest arguments pass through

Both lanes run in parallel (pytest-xdist, one worker per core, files kept together).
"""

from __future__ import annotations

import subprocess
import sys

BASE = ["-q", "-n", "auto", "--dist", "loadgroup"]  # loadgroup honours xdist_group (serial_web)
MARKERS = {
    "quick": "not slow and not ollama and not live_bridge and not browser",
    "full": "not ollama and not live_bridge and not browser",
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in MARKERS:
        print(__doc__)
        return 2
    cmd = [sys.executable, "-m", "pytest", *BASE, "-m", MARKERS[argv[0]], *argv[1:]]
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
