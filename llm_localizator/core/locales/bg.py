"""Bulgarian."""

from __future__ import annotations

from .base import LocaleProfile

PROFILE = LocaleProfile(
    code="bg",
    name="Bulgarian",
    stopwords=frozenset("и на за се не да от с по при или са това като".split()),
    script="cyrillic",
    typography_prompt="Use „ “ for quotation marks.",
    letters="абвгдежзийклмнопрстуфхцчшщъьюя",
)
