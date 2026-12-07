"""Machine-readable repair hints for validation findings.

An agent that reads a finding should know the next move without parsing prose: which
action fixes it and what the corrected value must keep. The text is deliberately short
and generic; the finding's own ``message`` carries the specifics (which placeholder,
which term).
"""

from __future__ import annotations

# check code -> (action, hint). ``retranslate`` = a forced retranslation can fix it,
# ``edit`` = change the value by hand or with `set`, ``source`` = fix the source text,
# ``prune`` = nothing to repair, the key goes on the next write.
_HINTS: dict[str, tuple[str, str]] = {
    "V01": ("retranslate", "Translate the key; the target locale has no value for it."),
    "V02": ("retranslate", "Keep every placeholder exactly as in the source, with no additions; only the words around them change."),
    "V03": ("retranslate", "Write every plural category the target language requires; keep the ICU keywords (plural, one, other) untranslated."),
    "V04": ("retranslate", "Keep do-not-translate terms verbatim and avoid forbidden variants."),
    "V05": ("retranslate", "Return only the translation: one line unless the source has line breaks, no explanation, not empty."),
    "V06": ("retranslate", "The value is identical to the source; translate it, or accept it if it is a name or code."),
    "V07": ("retranslate", "The source changed after this translation; retranslate against the current source."),
    "V08": ("retranslate", "The source's ICU structure changed; retranslate the whole value, do not patch the old one."),
    "V09": ("edit", "Shorten the value to the maxChars budget in the context note."),
    "V12": ("prune", "The source no longer has this key; it is pruned on the next write."),
    "V13": ("retranslate", "Use the glossary's approved translation for the term."),
    "V16": ("source", "Fix the source message syntax (unclosed token or unsupported plural form) before translating."),
    "V27": ("retranslate", "Keep every HTML tag from the source, no more and no fewer."),
    "V43": ("retranslate", "Remove prompt or key text left in the value; return only the translated string."),
    "V46": ("retranslate", "A tiny source grew into a long answer; return only the translation of the source."),
    "V47": ("retranslate", "Keep each ICU argument's kind and every select branch key from the source."),
    "V50": ("retranslate", "Remove markdown the source lacks and keep all text inside the ICU message."),
}


def repair_hint(check: str) -> dict[str, str] | None:
    """``{"action", "hint"}`` for a check code, or ``None`` when there is no generic advice."""
    found = _HINTS.get((check or "").upper())
    if found is None:
        return None
    return {"action": found[0], "hint": found[1]}
