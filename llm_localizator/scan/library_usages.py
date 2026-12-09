"""Key references for i18n libraries the framework scanners do not cover (ADR-180).

The generic ``source`` scanner finds hardcoded text in every language; this pass adds the *used keys* so
backreferences and the unused-key check (V41) work for:

* i18next / react-i18next: ``useTranslation('ns')`` (or ``['ns', ...]``), ``t('key')``, ``t('ns:key')``,
  ``i18n.t('key')``, ``<Trans i18nKey="key">``;
* vue-i18n: ``$t('key')``, ``t('key')``, ``$tc``/``tc``, ``<i18n-t keypath="key">``;
* svelte-i18n: ``$_('key')``;
* Laravel: ``__('file.key')``, ``trans('file.key')``, ``trans_choice('file.key', n)``, ``@lang('file.key')``;
* WordPress: ``__('Text', 'domain')`` and the ``_e``/``_x``/``_n``/``esc_html__`` family (the key is the text, the
  namespace is the text domain, ``_x`` keys carry their context like gettext);
* Hugo templates: ``{{ T "key" }}``, ``{{ i18n "key" }}``.

A key with no known namespace is emitted with namespace ``""`` and the full dotted key; the unused-key check compares
``namespace.key`` strings, so ``auth.failed`` matches namespace ``auth`` / key ``failed`` and a single-file
catalogue's key ``nav.home`` alike. Only literal string arguments count: a key built at run time is never guessed.
"""

from __future__ import annotations

import re

from .base import ScanResult, Usage

__all__ = ["add_library_usages", "library_usages"]

_Q = r"""(?P<q>["'`])(?P<key>(?:\\.|(?!(?P=q))[^\\\n])+)(?P=q)"""

_JS_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro")
_PHP_SUFFIXES = (".php",)
_TEMPLATE_SUFFIXES = (".html", ".htm", ".gohtml", ".tmpl")

_I18NEXT_NS = re.compile(r"""\buseTranslation\(\s*\[?\s*["']([\w./-]+)["']""")
_JS_CALL = re.compile(r"""(?<![\w$.])(?:i18n\.t|i18next\.t|\$t|\$tc|tc|t|\$_)\(\s*""" + _Q)
_JS_ATTR = re.compile(r"""\b(?:i18nKey|keypath)\s*=\s*(?:\{\s*)?""" + _Q)

_WP_SIMPLE = ("__", "_e", "esc_html__", "esc_html_e", "esc_attr__", "esc_attr_e")
_WP_CONTEXT = ("_x", "_ex", "esc_html_x", "esc_attr_x")
_PHP_STR = r"""(?:'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)")"""
_PHP_CALL = re.compile(r"""(?<![\w>$:])(@?[A-Za-z_]+)\(\s*""" + _PHP_STR + r"""\s*(?:,\s*""" + _PHP_STR
                       + r""")?\s*(?:,\s*""" + _PHP_STR + r""")?""")
_LARAVEL = ("__", "trans", "trans_choice", "@lang")

_HUGO = re.compile(r"""\{\{-?\s*(?:T|i18n)\s+"((?:\\.|[^"\\])+)\"""")


def _php_text(single: str | None, double: str | None) -> str | None:
    if single is not None:
        return single.replace("\\'", "'").replace("\\\\", "\\")
    if double is not None:
        return double.replace('\\"', '"').replace("\\\\", "\\")
    return None


def _js_usages(lines: list[str]) -> list[tuple[int, str, str]]:
    namespaces: list[str] = []
    for line in lines:
        namespaces += _I18NEXT_NS.findall(line)
    default_ns = namespaces[0] if len(set(namespaces)) == 1 else None
    out: list[tuple[int, str, str]] = []
    for lineno, line in enumerate(lines, 1):
        for rx in (_JS_CALL, _JS_ATTR):
            for m in rx.finditer(line):
                if m.group("q") == "`" and "${" in m.group("key"):
                    continue
                key = m.group("key")
                if ":" in key and not key.startswith(":") and " " not in key:
                    ns, bare = key.split(":", 1)
                    out.append((lineno, ns, bare))
                elif default_ns is not None:
                    out.append((lineno, default_ns, key))
                else:
                    out.append((lineno, "", key))
    return out


def _php_usages(lines: list[str]) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    for lineno, line in enumerate(lines, 1):
        for m in _PHP_CALL.finditer(line):
            fn = m.group(1)
            first = _php_text(m.group(2), m.group(3))
            second = _php_text(m.group(4), m.group(5))
            third = _php_text(m.group(6), m.group(7))
            if not first:
                continue
            if fn in _WP_SIMPLE and second:
                out.append((lineno, second, first))
            elif fn in _WP_CONTEXT and second and third:
                out.append((lineno, third, f"{second}\x04{first}"))
            elif fn in _LARAVEL:
                out.append((lineno, "", first))
    return out


def _template_usages(lines: list[str]) -> list[tuple[int, str, str]]:
    return [(lineno, "", m.group(1)) for lineno, line in enumerate(lines, 1) for m in _HUGO.finditer(line)]


def library_usages(rel: str, lines: list[str]) -> list[tuple[int, str, str]]:
    """``(line, namespace, key)`` for every literal key reference in one file."""
    low = rel.lower()
    if low.endswith(_PHP_SUFFIXES):
        return _php_usages(lines)
    if low.endswith(_JS_SUFFIXES):
        return _js_usages(lines)
    if low.endswith(_TEMPLATE_SUFFIXES):
        return _template_usages(lines)
    return []


def add_library_usages(rel: str, lines: list[str], result: ScanResult, start: int) -> None:
    """Append usages not already reported for the same line by a framework scanner (from index *start*)."""
    seen = {(u.line, u.namespace + "." + u.key if u.namespace else u.key) for u in result.usages[start:]
            if u.file == rel}
    for lineno, ns, key in library_usages(rel, lines):
        sk = f"{ns}.{key}" if ns else key
        if (lineno, sk) in seen:
            continue
        seen.add((lineno, sk))
        result.usages.append(Usage(ns, key, rel, lineno))
