"""V43: text that belongs to the prompt, not to the translation (ADR-204).

Models copy the notes the prompt puts after a source text (``[key: …] [role: …] [context: …]``) into
the answer, usually with the note itself translated: ``[clé : …]``, ``[klucz: …]``, ``(ns.key)``. A word
list cannot catch that, so these checks look at the shape and compare with the source.
"""

from __future__ import annotations

import re

__all__ = ["COPIED", "check_copied_notes", "check_loop", "strip_copied_notes"]

#: Every reason starts with this; ``classify_failure`` maps it to V43.
COPIED = "copied from the prompt"

# ``[label: anything``: closed or cut off. French puts a (non-breaking) space before the colon.
_LABELLED = re.compile(r"\[[^\W\d_][^\[\]:：]{0,40}[:：]")
# ``some text [a note]`` at the end, a full stop after it allowed. A value that starts with a bracket is not
# meant here: pseudo-locales write ``[Šåṽé]``.
_TRAILING = re.compile(r"(?<=\S)\s+\[[^\[\]]*\][\s.。]*\Z")
# A message key: ``core.legalTitle``. Segments of three letters or more keep ``z.B.`` and ``e.g.`` out.
_KEY = r"[^\W\d_]\w{2,}(?:\.[^\W\d_]\w{2,})+"
_WRAPPED_KEY = re.compile(rf"[(\[«“„\"{{]\s*(?:[^\W\d_]+\s?[:：]\s*)?({_KEY})\s*[)\]»”“\"}}]")
_WHOLE_KEY = re.compile(rf"\s*({_KEY})\s*(?:=\s|\Z)")
_DOMAIN_ENDS = frozenset({"com", "org", "net", "info", "dev", "app", "html", "json", "txt", "pdf"})
_PLAIN_NAME = re.compile(r"\{\s*[A-Za-z0-9_]+\s*\}")
# The same words four times or more in a row: a model that got stuck.
_LOOP = re.compile(r"(?=\S*[^\W\d_])(\S.{5,60}?)\1{3,}", re.DOTALL)
_LOOP_WINDOW = 1500


def _message_key(source: str, translated: str) -> str | None:
    found = [m.group(1) for m in _WRAPPED_KEY.finditer(translated)]
    whole = _WHOLE_KEY.match(translated)
    if whole and not re.search(_KEY, source):  # "Chess.com" may be written in another alphabet
        found.append(whole.group(1))
    for key in found:
        if key not in source and key.rsplit(".", 1)[1].lower() not in _DOMAIN_ENDS:
            return key
    return None


def check_copied_notes(source: str, translated: str) -> str | None:
    """The reason *translated* holds prompt text the source does not have, or None."""
    source, translated = source or "", translated or ""
    if "[" not in source and (_LABELLED.search(translated) or _TRAILING.search(translated)):
        return f"{COPIED}: a note in [brackets] that the source does not have"
    if "." in translated and _message_key(source, translated):
        return f"{COPIED}: the name of a message"
    if "{" not in source and "{" in _PLAIN_NAME.sub("", translated):  # ``{n}`` is an extra placeholder (V02)
        return f"{COPIED}: braces {{…}} that the source does not have"
    return None


def check_loop(source: str, translated: str) -> str | None:
    """The reason when *translated* repeats the same words over and over, or None."""
    source = source or ""
    loop = _LOOP.search((translated or "")[:_LOOP_WINDOW])
    if loop and loop.group(1) * 3 not in source:
        return f"{COPIED}: the same words over and over"
    return None


def strip_copied_notes(source: str, translated: str) -> str:
    """*translated* without notes at its end, when a real text stands before them.

    Only notes with a label are cut (``[clé : …]``). Anything less clear is left to the check, which rejects it.
    """
    if "[" in (source or "") or "[" not in translated:
        return translated
    first = _LABELLED.search(translated)
    if not first:
        return translated
    text, notes = translated[: first.start()].rstrip(), translated[first.start():].rstrip()
    if not text or "[" in text or not notes.endswith("]"):
        return translated
    return text
