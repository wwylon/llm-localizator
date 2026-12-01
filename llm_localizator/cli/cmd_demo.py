"""``llm-localizator demo`` — smoke the bundled demo-app or open its Web UI."""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from ..projects import load_config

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


def run(args: argparse.Namespace) -> int:
    want_web = bool(getattr(args, "web", False))
    try:
        root = resolve_demo_root(getattr(args, "root", None), writable=want_web)
    except FileNotFoundError as exc:
        print(str(exc))
        return 2

    print(f"demo project: {root}")

    if want_web:
        from ..web import serve

        cfg = load_config(root / ".llm-localize.toml")
        return serve(
            cfg,
            port=int(getattr(args, "port", 8770)),
            open_browser=not bool(getattr(args, "no_browser", False)),
            marketing_port=None,
        )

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
