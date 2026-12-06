"""Run the browser runtime's node tests (ADR-118) inside pytest, so a broken JS suite fails the normal run."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
@pytest.mark.parametrize("suite", sorted(p.name for p in HERE.glob("*.test.mjs")))
def test_node_suite_passes(suite: str) -> None:
    run = subprocess.run([NODE, "--test", str(HERE / suite)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120)
    assert run.returncode == 0, run.stdout[-4000:] + run.stderr[-2000:]
