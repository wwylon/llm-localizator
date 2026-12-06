"""Add a project from the web UI (ADR-167): register an existing one or set up a new one.

``POST /api/projects/add`` (Admin). The body names a folder on this machine. Without
``confirm`` it only previews what would happen (nothing is written); with ``confirm`` it
registers the folder, writing ``.llm-localize.toml`` first when the folder has none.

The folder must exist and be a directory. It is resolved before use, so ``..`` segments
and symlinks end up at a real path that is shown back to the Admin in the preview.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..projects import CONFIG_FILENAME, ConfigError, load_config, register_project
from ..projects.init_layout import detect_layout, suggest_scan_only, survey_layout
from ..projects.registry import load_registry

__all__ = ["add_project"]


def _error(message: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "error": message, **extra}


def _clash(name: str, root: Path) -> str | None:
    """Why the registry would refuse this name/root, or None."""
    for other, entry in load_registry().items():
        same_root = Path(entry.root).resolve() == root
        if other == name and not same_root:
            return f"the name {name!r} is already used for {entry.root}"
        if other != name and same_root:
            return f"this folder is already registered as {other!r}"
    return None


def add_project(body: dict[str, Any]) -> dict[str, Any]:
    raw = str(body.get("directory") or "").strip().strip('"')
    if not raw:
        return _error("enter the folder of the project")
    try:
        root = Path(raw).expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        return _error(f"folder not found: {raw}")
    if not root.is_dir():
        return _error(f"not a folder: {root}")
    source_locale = str(body.get("source_locale") or "en").strip() or "en"
    config_path = root / CONFIG_FILENAME
    existing = config_path.is_file()

    preview: dict[str, Any] = {"directory": str(root), "existing": existing}
    if existing:
        try:
            cfg = load_config(config_path)
        except (ConfigError, OSError, ValueError) as exc:
            return _error(f"{CONFIG_FILENAME} in that folder could not be read: {exc}", **preview)
        name = str(body.get("name") or "").strip() or cfg.name
        preview.update(
            name=name, catalog_path=cfg.catalog_path, source_locale=cfg.source_locale,
            targets=list(cfg.targets),
        )
    else:
        detected = detect_layout(root, source_locale)
        name = str(body.get("name") or "").strip() or root.name
        if detected is None:
            # Not localized yet: set it up to find hardcoded texts first, rather than refuse.
            plan = suggest_scan_only(root, source_locale)
            if not plan["ui_files"] and not plan["code_files"]:
                return _error(
                    f"no '{source_locale}' message files and no source code found in that folder", **preview,
                )
            preview.update(
                name=name, scan_only=True, catalog_format=plan["catalog_format"],
                catalog_path=plan["catalog_path"], source_locale=source_locale, targets=[], namespaces=0,
                src_dirs=plan["src_dirs"], adapter=plan["adapter"],
            )
        else:
            fmt, template, _scanner = detected
            namespaces, locales = survey_layout(root, template, fmt, source_locale)
            preview.update(
                name=name, catalog_format=fmt, catalog_path=template, source_locale=source_locale,
                targets=[loc for loc in locales if loc != source_locale], namespaces=len(namespaces),
            )
    clash = _clash(name, root)
    if clash:
        return _error(clash, **preview)
    if not body.get("confirm"):
        return {"ok": True, "preview": True, **preview}

    if not existing:
        from ..ops.init import op_init
        from ..ops.types import InitRequest

        result = op_init(InitRequest(
            directory=str(root), name=name, source_locale=source_locale, no_register=True,
            scan_only=bool(preview.get("scan_only")),
        ))
        if not result.ok:
            return _error(result.summary, lines=result.lines, **preview)
    try:
        register_project(name, root)
    except ConfigError as exc:
        return _error(str(exc), **preview)
    return {"ok": True, "preview": False, "registered": name, **preview}
