"""TOML catalog adapter (Hugo ``i18n/{locale}.toml``, go-i18n v2 in TOML) — ADR-179.

Hugo accepts three shapes per message id::

    home = "Home"                     # plain string

    [readingTime]                     # plural table (CLDR categories)
    one = "One minute to read"
    other = "{{ .Count }} minutes to read"
    description = "Shown under the post title"

    [legacy]
    translation = "Old style"         # Hugo < 0.60 form

Like ``go-i18n``, a plural table is handed to the pipeline as a JSON string of its forms so the layers above treat
it as one opaque message; a table with only ``other`` is a plain string. On save, fields this adapter does not
model (``description``, ``hash``) and the order of existing ids are kept. Comments are not kept: the file is
rewritten, plain strings first (TOML needs them before any table).
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import tomlkit

from .base import Catalog, FlatMessages
from .go_i18n import _PLURAL_KEYS, _load_translation, _save_translation
from .io import atomic_write_text

__all__ = ["HugoTomlCatalog"]


def _entry_text(value) -> str | None:
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return None
    if isinstance(value.get("translation"), (str, dict)):
        return _load_translation(value["translation"])
    forms = {k: v for k, v in value.items() if k in _PLURAL_KEYS and isinstance(v, str)}
    if not forms:
        return None
    if set(forms) == {"other"}:
        return forms["other"]
    return _load_translation(forms)


class HugoTomlCatalog(Catalog):
    carries_notes = False

    def namespaces(self) -> list[str]:
        return self.discover_namespaces()

    def load(self, locale: str, namespace: str | None = None) -> FlatMessages:
        return self._cached_load(self.path_for(locale, namespace), self._parse)

    @staticmethod
    def _parse(path: Path) -> FlatMessages:
        if not path.exists():
            return {}
        try:
            raw = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except tomllib.TOMLDecodeError as exc:
            raise ValueError(f"{path} is not valid TOML: {exc}") from exc
        out: FlatMessages = {}
        for key, value in raw.items():
            text = _entry_text(value)
            if text is not None:
                out[key] = text
        return out

    def save(self, locale: str, namespace: str | None, messages: FlatMessages) -> None:
        path = self.path_for(locale, namespace)
        path.parent.mkdir(parents=True, exist_ok=True)
        old = tomlkit.parse(path.read_text(encoding="utf-8-sig")) if path.exists() else tomlkit.document()
        doc = tomlkit.document()
        order = [k for k in old if k in messages] + sorted(k for k in messages if k not in old)
        # Plain strings must come before any table in TOML.
        plain = [k for k in order if not isinstance(_save_translation(messages[k]), dict)
                 and not isinstance(old.get(k), dict)]
        tables = [k for k in order if k not in plain]
        for key in plain:
            doc[key] = messages[key]
        for key in tables:
            doc[key] = self._table(old.get(key), messages[key])
        atomic_write_text(path, tomlkit.dumps(doc))
        self._bust_cache(path)

    @staticmethod
    def _table(old, value: str):
        new = _save_translation(value)
        if isinstance(old, dict) and _entry_text(old) == value:
            return old
        table = tomlkit.table()
        extra = {k: v for k, v in (old or {}).items() if k not in _PLURAL_KEYS and k != "translation"} \
            if isinstance(old, dict) else {}
        if isinstance(old, dict) and "translation" in old and not isinstance(new, dict):
            table["translation"] = new
        else:
            forms = new if isinstance(new, dict) else {"other": new}
            for k in ("zero", "one", "two", "few", "many", "other"):
                if k in forms:
                    table[k] = forms[k]
        for k, v in extra.items():
            table[k] = v
        return table
