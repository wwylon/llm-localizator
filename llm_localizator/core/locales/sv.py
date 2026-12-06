"""Swedish."""

from __future__ import annotations

from .base import LocaleProfile

PROFILE = LocaleProfile(
    code="sv",
    name="Swedish",
    stopwords=frozenset("och inte det är till med av en ett som på kan eller din dina för du den".split()),
    letters="åäöé",
    decimal_mark=",",
    english_word_collisions=frozenset({"is"}),
    typography_prompt="Use ” ” (the same closing mark on both sides) for quotation marks.",
)
