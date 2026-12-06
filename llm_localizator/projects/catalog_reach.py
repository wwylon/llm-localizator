"""Does the config reach the app's real message files?

A catalogue path that points at the wrong folder, or a short ``targets`` list, leaves
languages that no command ever reads, so nothing reports them as broken.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..core.locales import profile

__all__ = ["catalog_reach_warnings"]

_LOCALE_RE = re.compile(r"[a-z]{2,3}(?:[-_][A-Z]{2}|-X[XA])?")
_SKIP = {"node_modules", ".git", ".venv", "venv", "dist", "build", "__pycache__", ".llm-state"}
_SUFFIXES = (".json", ".js", ".po", ".yml", ".yaml", ".arb")


def _locale_names(folder: Path, suffix: str) -> set[str]:
    return {
        p.stem for p in folder.glob(f"*{suffix}")
        if _LOCALE_RE.fullmatch(p.stem) and profile(p.stem).name
    }


def catalog_reach_warnings(cfg) -> list[str]:
    """Only the ``dir/{locale}.ext`` layout is judged; other layouts return nothing."""
    pattern = str(getattr(cfg, "catalog_path", "") or "")
    path = Path(pattern)
    if path.stem != "{locale}" or "{" in str(path.parent):
        return []
    root = Path(cfg.root)
    folder = root / path.parent
    known = {cfg.source_locale, *cfg.targets, *(getattr(cfg, "frozen", None) or [])}
    here = _locale_names(folder, path.suffix)
    extra = sorted(n for n in here - known if not n.lower().endswith(("-xx", "-xa")))
    out: list[str] = []
    if extra:
        out.append(f"{path.parent.as_posix()} has languages missing from targets (never checked): {', '.join(extra)}")
    real = {n for n in here if n != cfg.source_locale and not n.lower().endswith(("-xx", "-xa"))}
    if real:
        return out
    # The configured folder holds no translation: look for sibling folders that do.
    for other in sorted(folder.parent.iterdir()) if folder.parent.is_dir() else []:
        if other == folder or not other.is_dir() or other.name in _SKIP:
            continue
        for suffix in _SUFFIXES:
            found = _locale_names(other, suffix)
            if cfg.source_locale in found and len(found) > 1:
                out.append(
                    f"[catalog] path holds no translations, but {other.relative_to(root).as_posix()} "
                    f"has {len(found)} *{suffix} language files: is that the real catalogue?"
                )
                return out
    return out
