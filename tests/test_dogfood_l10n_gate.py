"""Publish gate: dogfood UI catalogues must be fully translated."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dogfood_l10n_gate_script_exits_zero() -> None:
    # conftest isolates LLM_LOCALIZE_HOME for hermetic tests; the gate must see
    # the real engine data home where dogfood state lives. Public mirrors export
    # catalogues without that state (denied from publish); pre_release runs the
    # script privately instead.
    import pytest

    from llm_localizator.projects import load_config

    # conftest sets LLM_LOCALIZE_HOME to a temp tree; probe the real engine home.
    saved = os.environ.pop("LLM_LOCALIZE_HOME", None)
    try:
        cfg = load_config(ROOT / ".llm-localize.toml")
        state_dir = cfg.state_root()
        has_state = state_dir.is_dir() and any(state_dir.glob("*.json"))
    finally:
        if saved is not None:
            os.environ["LLM_LOCALIZE_HOME"] = saved
    if not has_state:
        pytest.skip("dogfood engine state not present (public checkout)")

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
