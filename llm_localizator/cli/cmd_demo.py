"""``llm-localizator demo`` — smoke the bundled demo-app or open its Web UI."""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from ..projects import ConfigError, load_config
from ..projects.demo import DEMO_NAME, seed_demo
from ..projects.packfile import PackError

__all__ = ["run", "resolve_demo_root"]

_PACKAGE_FIXTURE = Path(__file__).resolve().parents[1] / "demo_app"
_REPO_REL = Path("examples") / "demo-app"


def resolve_demo_root(explicit: str | Path | None = None, *, writable: bool = False) -> Path:
    """Locate a runnable demo project directory.

    Order: ``--root``, ``./examples/demo-app``, repo-relative from this source
    tree, then the packaged ``llm_localizator/demo_app`` fixture (copied to a
    temp dir when *writable* so catalogue writes never touch site-packages).
    """
    if explicit:
        root = Path(explicit).expanduser().resolve()
        if not (root / ".llm-localize.toml").is_file():
            raise FileNotFoundError(f"no .llm-localize.toml under {root}")
        return root

    for candidate in (
        Path.cwd() / _REPO_REL,
        Path(__file__).resolve().parents[2] / _REPO_REL,
    ):
        if (candidate / ".llm-localize.toml").is_file():
            return candidate.resolve()

    if (_PACKAGE_FIXTURE / ".llm-localize.toml").is_file():
        if not writable:
            return _PACKAGE_FIXTURE.resolve()
        return _copy_fixture(_PACKAGE_FIXTURE)

    raise FileNotFoundError(
        "demo-app not found. Clone the repo (examples/demo-app) or reinstall "
        "llm_localizator so the packaged demo_app fixture is present."
    )


def _copy_fixture(src: Path) -> Path:
    dest = Path(tempfile.gettempdir()) / "llm_localizator_demo_app"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    return dest.resolve()


def _serve(args: argparse.Namespace, config: Path) -> int:
    from ..web import serve

    return serve(
        load_config(config),
        port=int(getattr(args, "port", 8770)),
        open_browser=not bool(getattr(args, "no_browser", False)),
        marketing_port=None,
    )


def run(args: argparse.Namespace) -> int:
    want_web = bool(getattr(args, "web", False))
    reset = bool(getattr(args, "reset", False))
    # ``--web`` opens the packed demo of llm-localizator itself (ADR-174); the smoke checks use demo-app.
    if (want_web or reset) and not getattr(args, "root", None):
        try:
            packed = seed_demo(reset=reset)
        except (PackError, ConfigError, OSError) as exc:
            print(f"error: {exc}")
            return 1
        if packed is not None:
            print(f"demo project: {packed.parent}")
            return _serve(args, packed) if want_web else 0
        print(f"the packed demo was removed or is not shipped; `demo --reset` restores {DEMO_NAME}")
    try:
        root = resolve_demo_root(getattr(args, "root", None), writable=want_web)
    except FileNotFoundError as exc:
        print(str(exc))
        return 2

    print(f"demo project: {root}")

    if want_web:
        return _serve(args, root / ".llm-localize.toml")

    from ..ops.agent_hardcoded import op_agent_hardcoded
    from ..ops.status import op_status
    from ..ops.types import AgentHardcodedRequest, StatusRequest, ValidateRequest
    from ..ops.validate import op_validate

    cfg = load_config(root / ".llm-localize.toml")
    status = op_status(cfg, StatusRequest())
    print(f"status: {status.summary}")
    for line in status.lines[:8]:
        print(f"  {line}")
    if not status.ok:
        return status.exit_code

    scan = op_agent_hardcoded(cfg, AgentHardcodedRequest(refresh=True))
    hits = len((scan.data or {}).get("hits") or [])
    print(f"agent-hardcoded: {scan.summary} ({hits} hit(s))")
    if not scan.ok:
        return scan.exit_code

    val = op_validate(cfg, ValidateRequest())
    print(f"validate: {val.summary}")
    for line in val.lines[:6]:
        print(f"  {line}")
    print("Next: llm-localizator demo --web")
    return 0 if val.ok else val.exit_code
