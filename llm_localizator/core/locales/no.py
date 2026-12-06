"""Norwegian."""

from __future__ import annotations

from .base import LocaleProfile

PROFILE = LocaleProfile(
    code="no",
    name="Norwegian",
    markers=frozenset("av etter ble finnes enhet åpne velg brukere mellom".split()),
    decimal_mark=",",
    english_word_collisions=frozenset({"for", "is", "to"}),
    typography_prompt="Use « » for quotation marks.",
)
