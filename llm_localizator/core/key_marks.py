"""Invisible key ids inside QA-locale text, so a browser crawl can find each string (ADR-170).

A marked value is ``START + id + text + END``. ``id`` is the key's hash written with the 16 Unicode
variation selectors (U+FE00..U+FE0F, one per hex digit). ``START`` (U+2063) and ``END`` (U+2064)
are invisible operators. All are zero-width, so the page keeps the layout of the unmarked text, and
ordinary catalogue text does not contain them. No I/O.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

__all__ = [
    "END", "ID_DIGITS", "START", "KeySpan", "decode_spans", "has_marks", "key_id", "mark",
    "strip_marks",
]

START = "⁣"
END = "⁤"
ID_DIGITS = 8  # 32 bits: about 0.05 % chance of any collision among 2,000 keys; checked by callers
_VS0 = 0xFE00
_MARK_CHARS = frozenset({START, END, *(chr(_VS0 + i) for i in range(16))})
_STRIP = {ord(ch): None for ch in _MARK_CHARS}


def key_id(namespace: str, key: str) -> str:
    """Stable id for one key: the first hex digits of a hash, so no registry is needed."""
    return hashlib.sha1(f"{namespace}\x00{key}".encode()).hexdigest()[:ID_DIGITS]


def _encode(hex_id: str) -> str:
    return "".join(chr(_VS0 + int(ch, 16)) for ch in hex_id)


def mark(text: str, hex_id: str) -> str:
    """Wrap *text* in invisible markers carrying *hex_id*. Empty text stays empty."""
    if not text:
        return text
    return START + _encode(hex_id) + text + END


def strip_marks(text: str) -> str:
    return text.translate(_STRIP) if text else text


def has_marks(text: str) -> bool:
    return bool(text) and any(ch in _MARK_CHARS for ch in text)


@dataclass(frozen=True)
class KeySpan:
    """One marked string found in rendered text: ``text[start:end]`` is its visible part.

    ``end`` is ``None`` when the closing marker is missing (the app cut the string off).
    """

    hex_id: str
    start: int
    end: int | None


def decode_spans(text: str) -> list[KeySpan]:
    """Every marked string in *text*, nested ones included, in order of their start."""
    spans: list[KeySpan] = []
    open_stack: list[tuple[str, int]] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == START:
            j = i + 1
            digits = []
            while j < n and _VS0 <= ord(text[j]) <= _VS0 + 15:
                digits.append(format(ord(text[j]) - _VS0, "x"))
                j += 1
            if len(digits) == ID_DIGITS:
                open_stack.append(("".join(digits), j))
            i = j
            continue
        if ch == END and open_stack:
            hex_id, start = open_stack.pop()
            spans.append(KeySpan(hex_id, start, i))
        i += 1
    spans.extend(KeySpan(hex_id, start, None) for hex_id, start in open_stack)
    return sorted(spans, key=lambda s: s.start)
