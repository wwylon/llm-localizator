"""Compile gettext ``.po`` files into the files runtimes load (ADR-179).

* ``.mo``: the GNU binary catalogue every gettext runtime reads (PHP, Python, C, WordPress).
* ``.l10n.php``: WordPress 6.5+ loads this PHP array before the ``.mo`` (faster, no parsing).
* ``{domain}-{locale}-{md5}.json``: Jed 1.x JSON that ``wp_set_script_translations`` reads for one script; the
  md5 is of the script path as written in the ``#:`` reference (what ``wp i18n make-json`` does without a map).

Fuzzy, obsolete and untranslated entries are left out, as ``msgfmt`` does, so the runtime falls back to the
source text instead of showing an empty or unchecked string.
"""

from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass
from pathlib import Path

from .gettext_po import CONTEXT_SEPARATOR, PoEntry, parse_po
from .io import atomic_write_text

_JS_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")


@dataclass
class Compiled:
    key: str            # msgctxt\x04msgid, or msgid; plural: msgid\x00msgid_plural
    value: str          # translation; plural forms joined by \x00
    entry: PoEntry


def _usable(entry: PoEntry) -> bool:
    if entry.obsolete or "fuzzy" in entry.flags:
        return False
    if entry.msgid_plural is not None:
        return bool(entry.msgstr_plural) and all(entry.msgstr_plural.values())
    return bool(entry.msgstr)


def compiled_entries(entries: list[PoEntry]) -> tuple[str, list[Compiled]]:
    """The header text and the translated entries, sorted by key (the order ``.mo`` lookup needs)."""
    header = ""
    out: list[Compiled] = []
    for e in entries:
        if e.msgid == "" and not e.msgctxt:
            header = e.msgstr
            continue
        if not _usable(e):
            continue
        key = e.msgid if e.msgid_plural is None else f"{e.msgid}\x00{e.msgid_plural}"
        if e.msgctxt:
            key = f"{e.msgctxt}{CONTEXT_SEPARATOR}{key}"
        value = e.msgstr if e.msgid_plural is None else "\x00".join(
            e.msgstr_plural[i] for i in sorted(e.msgstr_plural))
        out.append(Compiled(key, value, e))
    out.sort(key=lambda c: c.key.encode("utf-8"))
    return header, out


def header_field(header: str, name: str) -> str | None:
    for line in header.split("\n"):
        if line.lower().startswith(name.lower() + ":"):
            return line.split(":", 1)[1].strip()
    return None


def mo_bytes(header: str, items: list[Compiled]) -> bytes:
    """A little-endian GNU ``.mo`` file (revision 0, no hash table)."""
    pairs = [("", header)] + [(c.key, c.value) for c in items] if header else [(c.key, c.value) for c in items]
    pairs.sort(key=lambda p: p[0].encode("utf-8"))
    ids = [k.encode("utf-8") for k, _ in pairs]
    strs = [v.encode("utf-8") for _, v in pairs]
    n = len(pairs)
    key_table_at = 7 * 4
    value_table_at = key_table_at + n * 8
    data_at = value_table_at + n * 8
    key_table: list[tuple[int, int]] = []
    value_table: list[tuple[int, int]] = []
    data = b""
    for blob, table in ((ids, key_table), (strs, value_table)):
        for b in blob:
            table.append((len(b), data_at + len(data)))
            data += b + b"\x00"
    head = struct.pack("<7I", 0x950412DE, 0, n, key_table_at, value_table_at, 0, data_at)
    tables = b"".join(struct.pack("<2I", *t) for t in key_table + value_table)
    return head + tables + data


def _php_str(s: str) -> str:
    out = []
    for ch in s:
        if ch in '\\"$':
            out.append("\\" + ch)
        elif ch == "\n":
            out.append("\\n")
        elif ord(ch) < 0x20 or ch == "\x7f":
            out.append(f"\\x{ord(ch):02x}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def l10n_php(header: str, items: list[Compiled], domain: str | None) -> str:
    """WordPress ``.l10n.php``: ``return ['messages' => [...], ...];``."""
    meta = [("domain", domain or "messages"), ("plural-forms", header_field(header, "Plural-Forms") or ""),
            ("language", header_field(header, "Language") or ""), ("x-generator", "llm-localizator")]
    lines = ["<?php", "return ["]
    lines += [f"    {_php_str(k)} => {_php_str(v)}," for k, v in meta if v]
    lines.append("    \"messages\" => [")
    lines += [f"        {_php_str(c.key)} => {_php_str(c.value)}," for c in items]
    lines += ["    ],", "];", ""]
    return "\n".join(lines)


def _script_refs(entry: PoEntry) -> set[str]:
    refs: set[str] = set()
    for line in entry.references:
        for ref in line.split():
            path = ref.rsplit(":", 1)[0] if ":" in ref else ref
            if path.lower().endswith(_JS_SUFFIXES):
                refs.add(path)
    return refs


def wp_script_json(header: str, items: list[Compiled], domain: str, locale: str) -> dict[str, dict]:
    """Script path -> Jed JSON document, for entries whose ``#:`` references name a script file."""
    by_script: dict[str, list[Compiled]] = {}
    for c in items:
        for script in _script_refs(c.entry):
            by_script.setdefault(script, []).append(c)
    docs: dict[str, dict] = {}
    for script, entries in sorted(by_script.items()):
        messages: dict[str, object] = {"": {"domain": "messages", "lang": header_field(header, "Language") or locale,
                                           "plural-forms": header_field(header, "Plural-Forms") or "nplurals=2; plural=(n != 1);"}}
        for c in entries:
            jkey = c.key.split("\x00", 1)[0]  # Jed keys by the singular (with its context prefix)
            messages[jkey] = c.value.split("\x00")
        docs[script] = {"translation-revision-date": header_field(header, "PO-Revision-Date") or "",
                        "generator": "llm-localizator", "domain": "messages",
                        "locale_data": {"messages": messages}}
    return docs


@dataclass
class CompileResult:
    written: list[Path]
    entries: int
    skipped: int


def compile_po_file(po: Path, *, wordpress: bool = False, domain: str | None = None,
                    locale: str | None = None) -> CompileResult:
    """Write ``.mo`` next to *po*; with *wordpress* also ``.l10n.php`` and the per-script JSON files."""
    entries = parse_po(po.read_text(encoding="utf-8-sig"))
    header, items = compiled_entries(entries)
    real = [e for e in entries if not (e.msgid == "" and not e.msgctxt) and not e.obsolete]
    written: list[Path] = []
    mo = po.with_suffix(".mo")
    tmp = mo.with_name(mo.name + ".tmp")
    tmp.write_bytes(mo_bytes(header, items))
    tmp.replace(mo)
    written.append(mo)
    if wordpress:
        php = po.with_suffix(".l10n.php")
        atomic_write_text(php, l10n_php(header, items, domain))
        written.append(php)
        loc = locale or header_field(header, "Language") or po.stem.rsplit("-", 1)[-1]
        stem = po.stem  # "{domain}-{locale}"
        for script, doc in wp_script_json(header, items, domain or "messages", loc).items():
            digest = hashlib.md5(script.encode("utf-8")).hexdigest()  # noqa: S324 - WordPress file naming, not security
            out = po.with_name(f"{stem}-{digest}.json")
            atomic_write_text(out, json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
            written.append(out)
    return CompileResult(written, len(items), len(real) - len(items))
