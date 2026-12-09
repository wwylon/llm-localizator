"""Back up, restore and relocate projects from the web UI (ADR-174). Every route here is Admin.

Restore reads a ``.llmpack`` file already on this machine and previews before it writes,
the same two steps as adding a project (ADR-167).
"""

from __future__ import annotations

import base64
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from ..projects import ConfigError
from ..projects.packfile import PACK_SUFFIX, PackError, pack_projects, plan_unpack, unpack
from ..projects.registry import load_registry, relocate_project

__all__ = ["pack_download", "restore_pack", "relocate", "project_rows"]


def _path(value: object) -> Path | None:
    text = str(value or "").strip().strip('"')
    return Path(text).expanduser() if text else None


def project_rows(names) -> list[dict[str, Any]]:
    """``/api/projects`` rows; ``exists`` is false when a registered config file is gone.

    ``root`` is the project folder, so an editor can match its open folder to a project.
    """
    registry = load_registry()
    return [
        {
            "name": n,
            "exists": n not in registry or registry[n].config_path.is_file(),
            "root": str(registry[n].root) if n in registry else None,
        }
        for n in names
    ]


def pack_download(body: dict[str, Any]) -> dict[str, Any]:
    registry = load_registry()
    names = sorted(registry) if body.get("all") else [str(body.get("name") or "")]
    # A project whose folder is gone can still be saved, but only its engine data.
    data_only = any(n in registry and not registry[n].config_path.is_file() for n in names)
    label = "projects" if body.get("all") else names[0]
    filename = f"{label}-{datetime.now():%Y%m%d}{PACK_SUFFIX}"
    try:
        with tempfile.TemporaryDirectory(prefix="llmpack-web-") as tmp:
            out = Path(tmp) / "download.llmpack"
            report = pack_projects(names, out, data_only=data_only)
            data = out.read_bytes()
    except (PackError, ConfigError, OSError) as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "filename": filename, "content_type": "application/zip",
            "file_base64": base64.b64encode(data).decode("ascii"), "skipped": report["skipped"]}


def restore_pack(body: dict[str, Any]) -> dict[str, Any]:
    file = _path(body.get("file"))
    if file is None or not file.is_file():
        return {"ok": False, "error": "enter the full path of a .llmpack file on this computer"}
    options = {"dest": _path(body.get("dest")), "as_name": str(body.get("as_name") or "").strip() or None,
               "replace": bool(body.get("replace"))}
    try:
        if not body.get("confirm"):
            plans = [p.to_dict() for p in plan_unpack(file, **options)]
            blocked = not options["replace"] and any(p["clashes"] for p in plans)
            return {"ok": True, "preview": True, "blocked": blocked, "projects": plans}
        return {"ok": True, "preview": False, **unpack(file, **options)}
    except (PackError, ConfigError, OSError) as exc:
        return {"ok": False, "error": str(exc)}


def relocate(body: dict[str, Any]) -> dict[str, Any]:
    try:
        root = relocate_project(str(body.get("name") or ""), str(body.get("folder") or ""))
    except (ConfigError, OSError) as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "name": body.get("name"), "root": str(root)}
