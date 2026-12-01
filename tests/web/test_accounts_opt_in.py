"""ADR-166: accounts are off unless ``[web] accounts = true``; passwords reset from the CLI."""

from __future__ import annotations

from pathlib import Path

from llm_localizator.projects.accounts import AccountStore
from llm_localizator.projects.config import load_config
from llm_localizator.web.auth import actor_from_request

CONFIG = """
[project]
name = "demo"

[catalog]
path = "messages/{{locale}}/{{namespace}}.json"

[locales]
targets = ["pl"]

[state]
dir = "messages/.state"
{extra}
"""


def _cfg(tmp_path: Path, extra: str = ""):
    path = tmp_path / ".llm-localize.toml"
    path.write_text(CONFIG.format(extra=extra), encoding="utf-8")
    return load_config(path)


def test_accounts_default_off(tmp_path: Path) -> None:
    assert _cfg(tmp_path).web_accounts is False
    assert _cfg(tmp_path, "\n[web]\naccounts = true\n").web_accounts is True


def test_off_ignores_existing_users_and_sessions(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    store = AccountStore(cfg.state_root())
    store.register("owner", "password-1")
    session = store.create_session(store.find_by_username("owner"))
    # Our own page (shell token) is Admin even though a user exists.
    actor = actor_from_request(
        cfg, session_token=session, startup_token="start", provided_startup="shell",
        shell_token="shell",
    )
    assert actor.kind == "token_admin"
    # A stranger without either token is not.
    stranger = actor_from_request(
        cfg, session_token=None, startup_token="start", provided_startup="nope", shell_token="shell",
    )
    assert stranger.kind == "anonymous"


def test_on_keeps_team_mode(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "\n[web]\naccounts = true\n")
    store = AccountStore(cfg.state_root())
    store.register("owner", "password-1")
    actor = actor_from_request(
        cfg, session_token=None, startup_token="start", provided_startup="shell",
        shell_token="shell",
    )
    assert actor.kind == "anonymous"  # users exist: the shell token alone is no longer Admin


def test_reset_password_signs_out(tmp_path: Path) -> None:
    store = AccountStore(_cfg(tmp_path).state_root())
    store.register("owner", "password-1")
    session = store.create_session(store.find_by_username("owner"))
    assert store.set_password("Owner", "short")["ok"] is False
    assert store.set_password("owner", "password-2")["ok"] is True
    assert store.user_for_session(session) is None
    assert store.authenticate("owner", "password-2") is not None
    assert store.set_password("ghost", "password-3")["error"] == "user not found"


def test_users_cli(tmp_path: Path, capsys) -> None:
    from llm_localizator.cli.main import main

    cfg = _cfg(tmp_path)
    AccountStore(cfg.state_root()).register("owner", "password-1")
    toml = str(tmp_path / ".llm-localize.toml")
    assert main(["users", "list", "--config", toml]) == 0
    assert "owner" in capsys.readouterr().out
    assert main(["users", "reset-password", "--user", "owner", "--password", "password-9", "--config", toml]) == 0
    assert AccountStore(cfg.state_root()).authenticate("owner", "password-9") is not None
