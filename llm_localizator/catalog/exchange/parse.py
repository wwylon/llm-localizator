"""Import-side parsers: uploads to rows (CSV repair, XLIFF targets, zip/xlsx).

Moved out of ``import_formats.py`` (GEN-11 P22); that module re-exports every name."""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

from ..xlsx_exchange import xlsx_to_csv_text
from ...catalog.io import decode_import_bytes
from ..export_formats import (
    _fieldnames,
    _expected_width,
)


_IMPORT_SUFFIXES = {".csv", ".json", ".xliff", ".xlf", ".xlsx"}


def _strip_bom(text: str) -> str:
    """Drop a UTF-8 BOM, including one that sits after leading blank lines."""
    if text.startswith("﻿"):
        return text[1:]
    index = 0
    while index < len(text) and text[index] in "\r\n":
        index += 1
    if index and text[index:index + 1] == "﻿":
        return text[index + 1:]
    return text


_STATUS_TOKENS = {
    "", "missing", "stale", "untranslated", "intentional", "machine",
    "llm_reviewed", "human", "needs_better_model",
}


def _looks_like_score(cell: str) -> bool:
    text = (cell or "").strip()
    if not text:
        return True
    try:
        float(text)
    except ValueError:
        return False
    return True


def _positional_row(cells: list[str], locale: str) -> dict | None:
    """Map one headerless row onto export columns.

    A row whose translation or note contains an unquoted comma is wider than
    the export. Continuations of the translation start with whitespace; the
    note, when present, does not. Status and score stay at the end and are
    not imported.
    """
    if len(cells) < 4:
        return None
    expect = _expected_width(1)
    if len(cells) == expect:
        columns = _fieldnames([locale])
        return {columns[i]: cells[i] if i < len(columns) else "" for i in range(len(columns))}
    body = cells
    if (
        len(cells) >= 6
        and _looks_like_score(cells[-1])
        and cells[-2].strip() in _STATUS_TOKENS
    ):
        body = cells[:-2]
    if len(body) < 4:
        return None
    parts = [body[3]]
    note_taken = False
    for cell in body[4:]:
        stripped = (cell or "").strip()
        # Reject rows where a status token appears in an unexpected column: it
        # indicates the file has a different structure than a headerless export.
        if not note_taken and stripped in _STATUS_TOKENS and stripped:
            return None
        if not note_taken and cell[:1].isspace():
            # Continuation of a translation that contained an unquoted comma.
            parts.append(cell)
            continue
        if not note_taken:
            # Note slot: discarded on import because a note and a truncated
            # translation have the same shape without a header column.
            note_taken = True
            continue
        if stripped:
            return None
    return {
        "namespace": cells[0],
        "key": cells[1],
        "source": cells[2],
        locale: ",".join(parts),
    }


def _merge_overflow(
    cells: list[str], header: list[str], locales: list[str] | None, targets_known: set[str],
) -> list[str] | None:
    """Rejoin a translation whose unquoted commas made the row wider than the header.

    Only when exactly one locale column is in play and every extra cell starts with
    whitespace (``", uruchom ..."``), the same rule ``_positional_row`` uses. Anything else is
    ambiguous, so the caller rejects the row instead of guessing.
    """
    cols = list(locales) if locales else [c for c in header if c in targets_known]
    if len(cols) != 1 or cols[0] not in header:
        return None
    j = header.index(cols[0])
    extra = len(cells) - len(header)
    tail = cells[j + 1 : j + 1 + extra]
    if len(tail) != extra or not all(cell[:1].isspace() for cell in tail):
        return None
    return cells[:j] + [",".join(cells[j : j + 1 + extra])] + cells[j + 1 + extra :]


_FORMULA_TRIGGERS = frozenset({"=", "+", "@", "\t", "\r"})


def _parse_csv_table(
    text: str,
    locales: list[str] | None,
    targets_known: set[str],
) -> tuple[list[tuple[int, dict]], list[str], bool, bool, str | None]:
    """Return rows, locales, positional flag, repaired flag, structural error."""
    text = _strip_bom(text)
    parsed: list[tuple[int, list[str]]] = []
    for line_no, row in enumerate(csv.reader(io.StringIO(text)), start=1):
        # Undo export's formula-injection guard so a round trip is lossless.
        row = [
            cell[1:] if cell[:1] == "'" and cell[1:2] in _FORMULA_TRIGGERS else cell
            for cell in row
        ]
        parsed.append((line_no, row))
    while parsed and not any((cell or "").strip() for cell in parsed[0][1]):
        parsed.pop(0)
    if not parsed:
        return [], [], False, False, "empty file"
    header = [(cell or "").strip() for cell in parsed[0][1]]
    header_lower = [c.lower() for c in header]
    if "namespace" in header_lower and "key" in header_lower:
        rows: list[tuple[int, dict]] = []
        for line_no, cells in parsed[1:]:
            if not any((cell or "").strip() for cell in cells):
                continue
            merged = None
            if len(cells) > len(header):
                merged = _merge_overflow(cells, header, locales, targets_known)
                if merged is None:
                    rows.append((line_no, {
                        "__error__": (
                            f"row has {len(cells)} cells but the header has {len(header)}: "
                            "quote every field that contains a comma"
                        ),
                    }))
                    continue
            use = merged if merged is not None else cells
            data = {
                header[i]: (use[i] if i < len(use) else "")
                for i in range(len(header))
            }
            if merged is not None:
                data["__merged__"] = True
            rows.append((line_no, data))
        resolved = list(locales) if locales else [col for col in header if col in targets_known]
        if not resolved:
            return [], [], False, False, "select the locale this file is for"
        return rows, resolved, False, False, None

    if not locales or len(locales) != 1:
        return [], [], True, False, (
            "this file has no header; select exactly one locale "
            "(the language of the translation column)"
        )
    data_rows = [row for row in parsed if any((cell or "").strip() for cell in row[1])]
    if not data_rows:
        return [], [], True, False, "empty file"
    widths = {len(row[1]) for row in data_rows}
    expect = _expected_width(1)
    rows = []
    repaired = False
    for line_no, cells in data_rows:
        if len(cells) != expect:
            repaired = True
        data = _positional_row(cells, locales[0])
        if data is None:
            return [], [], True, False, (
                f"line {line_no} has {len(cells)} columns and could not be mapped "
                f"to a one-locale export (expected {expect}, or a translation "
                "whose extra commas are unquoted)"
            )
        rows.append((line_no, data))
    return rows, list(locales), True, repaired and widths != {expect}, None


def _file_target(file_el, root_target: str = "") -> str:
    """Target locale of a 1.2 ``file`` element, or the 2.0 root ``trgLang``."""
    return (
        file_el.get("target-language") or file_el.get("target_language")
        or file_el.get("trgLang") or root_target or ""
    )


def detect_format(name: str, text: str, explicit: str | None = None) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in {".xliff", ".xlf"}:
        return "xliff"
    if suffix == ".json":
        return "json"
    if suffix in {".csv", ".xlsx"}:  # a workbook is converted to CSV text on the way in
        return "csv"
    if explicit in {"csv", "xliff", "json"}:
        return explicit
    stripped = _strip_bom(text).lstrip()
    if stripped.startswith("<"):
        return "xliff"
    if stripped.startswith("{") or stripped.startswith("["):
        return "json"
    return "csv"


def explode_import_file(
    name: str,
    *,
    text: str | None = None,
    raw: bytes | None = None,
) -> tuple[list[tuple[str, str]], str | None]:
    """Expand one upload into ``(filename, text)`` documents."""
    lower = name.lower()
    if lower.endswith(".zip"):
        data = raw if raw is not None else (text or "").encode("utf-8")
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            return [], f"{name}: not a zip file"
        docs: list[tuple[str, str]] = []
        uncompressed = 0
        read_total = 0
        entries = 0
        for info in archive.infolist():
            entries += 1
            if entries > 100:
                return [], f"{name}: zip has more than 100 entries"
            uncompressed += info.file_size
            if uncompressed > 32 * 1024 * 1024:
                return [], f"{name}: zip uncompressed size exceeds 32 MiB"
            if info.is_dir() or info.filename.startswith("__MACOSX"):
                continue
            base = Path(info.filename).name
            if not base or base.startswith("."):
                continue
            if Path(base).suffix.lower() not in _IMPORT_SUFFIXES:
                continue
            if info.file_size > 8 * 1024 * 1024:
                return [], f"{name}: {base} exceeds 8 MiB"
            # read at most one byte past the cap: the declared size may lie
            with archive.open(info) as stream:
                payload = stream.read(8 * 1024 * 1024 + 1)
            if len(payload) > 8 * 1024 * 1024:
                return [], f"{name}: {base} exceeds 8 MiB"
            read_total += len(payload)
            if read_total > 32 * 1024 * 1024:
                return [], f"{name}: zip uncompressed size exceeds 32 MiB"
            label = f"{name}:{base}"
            if Path(base).suffix.lower() == ".xlsx":
                try:
                    docs.append((label, xlsx_to_csv_text(payload)))
                except ValueError as exc:
                    return [], f"{label}: {exc}"
                continue
            docs.append((label, decode_import_bytes(payload)))
        if not docs:
            return [], f"{name}: zip contains no csv, json, xlsx, or xliff files"
        return docs, None
    if lower.endswith(".xls"):
        return [], f"{name}: the old .xls format is not read; save it as .xlsx and import that"
    if lower.endswith(".xlsx"):
        data = raw if raw is not None else (text or "").encode("latin-1", "ignore")
        try:
            return [(name, xlsx_to_csv_text(data))], None
        except ValueError as exc:
            return [], f"{name}: {exc}"
    return [(name, text or "")], None
