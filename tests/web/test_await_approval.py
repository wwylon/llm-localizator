"""MCP await_human_approval (ADR-175): waits for a person to approve the agent's strings."""

from __future__ import annotations

from pathlib import Path

from llm_localizator.ops.agent_mcp import MAX_WAIT_S, await_human_approval, dispatch_mcp_tool
from llm_localizator.web import save

from .test_supervise import _app, _approve

GATED = '\n[review]\nrequire_approval_for = ["agent"]\n'


def _agent_save(app, key: str, value: str) -> None:
    assert save(app, "pl", "app", key, value, provider="agent", model="claude-code")["ok"]


def test_no_gate_means_nothing_to_wait_for(tmp_path: Path) -> None:
    app = _app(tmp_path)
    _agent_save(app, "greet", "Witaj {name}")
    assert await_human_approval(app.cfg, timeout_s=0)["status"] == "not_gated"


def test_pending_then_approved(tmp_path: Path) -> None:
    app = _app(tmp_path, GATED)
    _agent_save(app, "greet", "Witaj {name}")
    _agent_save(app, "bye", "Do widzenia")
    first = await_human_approval(app.cfg, locales=["pl"], timeout_s=0)
    assert first["status"] == "pending" and first["pendingCount"] == 2
    assert {row["key"] for row in first["pending"]} == {"greet", "bye"}
    _approve(app, "greet")
    scoped = await_human_approval(app.cfg, locales=["pl"], keys=["app.greet"], timeout_s=0)
    assert scoped["status"] == "approved"
    rest = await_human_approval(app.cfg, locales=["pl"], timeout_s=0)
    assert rest["pendingCount"] == 1 and rest["pending"][0]["key"] == "bye"


def test_waits_and_sees_the_approval_arrive(tmp_path: Path) -> None:
    app = _app(tmp_path, GATED)
    _agent_save(app, "greet", "Witaj {name}")
    now = [0.0]
    naps: list[float] = []

    def sleep(seconds: float) -> None:
        naps.append(seconds)
        now[0] += seconds
        if len(naps) == 2:
            _approve(app, "greet")  # the person clicks approve while the agent waits

    result = await_human_approval(app.cfg, timeout_s=30, sleep=sleep, clock=lambda: now[0])
    assert result["status"] == "approved" and len(naps) == 2


def test_wait_is_capped_and_the_tool_is_dispatched(tmp_path: Path) -> None:
    app = _app(tmp_path, GATED)
    _agent_save(app, "greet", "Witaj {name}")
    now = [0.0]
    result = await_human_approval(app.cfg, timeout_s=10_000,
                                  sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
    assert result["status"] == "pending" and result["waitedSeconds"] <= MAX_WAIT_S + 2
    out = dispatch_mcp_tool(app.cfg, "await_human_approval", {"timeout_seconds": 0})
    assert out["status"] == "pending"
    assert dispatch_mcp_tool(app.cfg, "await_human_approval", {"timeout_seconds": "soon"})["ok"] is False
