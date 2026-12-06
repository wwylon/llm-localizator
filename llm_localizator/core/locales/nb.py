"""Norwegian (Bokmal)."""

from __future__ import annotations

from .base import LocaleProfile

PROFILE = LocaleProfile(
    code="nb",
    name="Norwegian (Bokmal)",
    stopwords=frozenset("og ikke det er til med av en et som på kan eller dette din dine du den".split()),
    letters="æøåéòô",
    markers=frozenset("av etter ble finnes enhet åpne velg brukere mellom".split()),
    decimal_mark=",",
    english_word_collisions=frozenset({"for", "is", "to"}),
    typography_prompt="Use « » for quotation marks.",
)
