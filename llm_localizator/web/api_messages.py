"""Localised API error payloads for the dogfood review UI.

Handlers return ``error_key`` (catalogue id) plus an English ``error`` for
logs. ``static/api.js`` rewrites ``error`` through ``uiT(error_key)`` so the
browser shows the active UI locale without the server needing cookies.

Owns the EN web-UI catalogue loader so handlers can import this module without
pulling ``translator`` → ``server`` (circular during ``server`` init).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..catalog.io import read_json

__all__ = ["err_payload", "en_msg", "_load_web_ui_en", "web_ui_locales_dir"]

_WEB_UI_EN: tuple[int, dict[str, str]] | None = None


def web_ui_locales_dir() -> Path:
    return Path(__file__).parent / "locales"


def _load_web_ui_en() -> dict[str, str]:
    global _WEB_UI_EN
    path = web_ui_locales_dir() / "en.json"
    try:
        mtime = path.stat().st_mtime_ns
    except OSError:
        mtime = -1
    if _WEB_UI_EN is not None and _WEB_UI_EN[0] == mtime:
        return _WEB_UI_EN[1]
    data = read_json(path)
    parsed = {k: str(v) for k, v in data.items()}
    _WEB_UI_EN = (mtime, parsed)
    return parsed


def en_msg(key: str, **fmt: Any) -> str:
    """English catalogue text for *key* (logs / fallbacks)."""
    text = _load_web_ui_en().get(key, key)
    if fmt:
        try:
            return text.format(**fmt)
        except (KeyError, ValueError, IndexError):
            return text
    return text


def err_payload(key: str, **fmt: Any) -> dict[str, Any]:
    """``{ok: False, error, error_key, error_args?}`` for JSON API replies."""
    payload: dict[str, Any] = {
        "ok": False,
        "error": en_msg(key, **fmt),
        "error_key": key,
    }
    if fmt:
        payload["error_args"] = {k: str(v) for k, v in fmt.items()}
    return payload
