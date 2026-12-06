"""Danish."""

from __future__ import annotations

from .base import LocaleProfile

PROFILE = LocaleProfile(
    code="da",
    name="Danish",
    stopwords=frozenset("og ikke det er til med af en et som på kan eller dette din dine du den".split()),
    letters="æøåé",
    markers=frozenset("af efter blev findes enhed åbne vælg brugere mellem".split()),
    decimal_mark=",",
    english_word_collisions=frozenset({"for", "have", "is", "to"}),
    typography_prompt="Use » « (or „ “) for quotation marks.",
)
