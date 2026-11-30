"""Publish gate: dogfood UI catalogues must be fully translated."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dogfood_l10n_gate_script_exits_zero() -> None:
    # conftest isolates LLM_LOCALIZE_HOME for hermetic tests; the gate must see
    # the real engine data home where dogfood state lives.
    env = {k: v for k, v in os.environ.items() if k != "LLM_LOCALIZE_HOME"}
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "dogfood_l10n_gate.py")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "dogfood l10n gate OK" in proc.stdout
