"""Queue page daemon check: read tqdaemon's ``daemon.pid`` in the format it writes."""

from __future__ import annotations

import os

from llm_localizator.ops.queue import daemon_running


def test_pid_with_start_time_is_running(tmp_path) -> None:
    # tqdaemon writes "<pid>:<process start time>"; the Queue page said "not running" for it.
    (tmp_path / "daemon.pid").write_text(f"{os.getpid()}:1796384501.753", encoding="utf-8")
    assert daemon_running(tmp_path)


def test_plain_pid_is_running(tmp_path) -> None:
    (tmp_path / "daemon.pid").write_text(f"{os.getpid()}\n", encoding="utf-8")
    assert daemon_running(tmp_path)


def test_missing_garbled_or_dead_pid_is_down(tmp_path) -> None:
    assert not daemon_running(tmp_path)
    (tmp_path / "daemon.pid").write_text("not-a-pid", encoding="utf-8")
    assert not daemon_running(tmp_path)
    (tmp_path / "daemon.pid").write_text("0:1.0", encoding="utf-8")
    assert not daemon_running(tmp_path)
