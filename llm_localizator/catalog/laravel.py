"""Laravel ``lang/`` folder: PHP array files plus the optional ``lang/{locale}.json``.

Laravel reads two kinds of files at once: ``lang/{locale}/{file}.php`` (short keys, ``__('auth.failed')``)
and ``lang/{locale}.json`` (the English sentence is the key, ``__('Welcome back')``). This adapter is the
PHP-array adapter with the JSON file added as one more namespace, ``_json``, when the source locale has it.
"""

from __future__ import annotations

from pathlib import Path

from .base import FlatMessages
from .json_flat import JsonFlatCatalog
from .php_array import PhpArrayCatalog

__all__ = ["LaravelCatalog", "JSON_NAMESPACE"]

#: Namespace name for ``lang/{locale}.json``. A PHP file cannot be named this way by accident.
JSON_NAMESPACE = "_json"


class LaravelCatalog(PhpArrayCatalog):
    def __init__(self, root, path_template: str, source_locale: str = "en") -> None:
        super().__init__(root, path_template, source_locale)
        # "lang/{locale}/{namespace}.php" -> "lang/{locale}.json" (next to the locale folders).
        head, sep, _ = path_template.partition("{locale}/")
        self._json = JsonFlatCatalog(root, f"{head}{{locale}}.json", source_locale) if sep else None

    def _json_source_exists(self) -> bool:
        return self._json is not None and self._json.path_for(self.source_locale).is_file()

    def namespaces(self) -> list[str]:
        names = super().namespaces()
        return names + [JSON_NAMESPACE] if self._json_source_exists() else names

    def path_for(self, locale: str, namespace: str | None = None) -> Path:
        if namespace == JSON_NAMESPACE and self._json is not None:
            return self._json.path_for(locale)
        return super().path_for(locale, namespace)

    def load(self, locale: str, namespace: str | None = None) -> FlatMessages:
        if namespace == JSON_NAMESPACE and self._json is not None:
            return self._json.load(locale)
        return super().load(locale, namespace)

    def save(self, locale: str, namespace: str | None, messages: FlatMessages) -> None:
        if namespace == JSON_NAMESPACE and self._json is not None:
            self._json.save(locale, None, messages)
            return
        super().save(locale, namespace, messages)

    def locales_present(self) -> list[str]:
        found = set(super().locales_present())
        if self._json is not None and self._json_source_exists():
            found.update(self._json.locales_present())
        return sorted(found)

    def invalidate(self) -> None:
        super().invalidate()
        if self._json is not None:
            self._json.invalidate()
