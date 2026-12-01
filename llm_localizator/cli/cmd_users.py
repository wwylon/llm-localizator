"""``llm-localizator users`` — list web accounts and reset a forgotten password (ADR-166).

There is no e-mail on a local tool, so password recovery is a terminal command: whoever can
run the CLI on the project's machine already owns its files.
"""

from __future__ import annotations

import argparse
import getpass

from ..projects import resolve
from ..projects.accounts import AccountStore

__all__ = ["run"]


def run(args: argparse.Namespace) -> int:
    cfg = resolve(args.project, args.config)
    store = AccountStore(cfg.state_root())
    if not getattr(cfg, "web_accounts", False):
        print("Note: accounts are off ([web] accounts = false), so the web UI ignores these users.")
    if args.action == "list":
        users = store.list_users()
        if not users:
            print("No accounts.")
        for user in users:
            role = user.role or "-"
            print(f"{user.username:<24} {role:<12} {user.status}")
        return 0
    if not args.username:
        print("reset-password needs --user NAME (see: llm-localizator users list)")
        return 2
    password = args.password
    if password is None:
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Repeat: "):
            print("Passwords do not match.")
            return 1
    result = store.set_password(args.username, password)
    if not result.get("ok"):
        print(result.get("error", "failed"))
        return 1
    print(f"Password changed for {args.username}; their open sessions were signed out.")
    return 0
