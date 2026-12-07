"""V34 for right-to-left locales: directional controls must pair up (GAM-10 P17)."""

from __future__ import annotations

import pytest

from llm_localizator.core.validate import bidi_unbalanced, check_locale_typography

FSI, PDI, RLE, PDF = (chr(c) for c in (0x2068, 0x2069, 0x202B, 0x202C))


@pytest.mark.parametrize("text, expected", [
    ("plain", False),
    (f"مرحبا {FSI}Ann{PDI}", False),
    (f"{RLE}text{PDF}", False),
    (f"مرحبا {FSI}Ann", True),
    (f"Ann{PDI} مرحبا", True),
    (f"{RLE}{FSI}x{PDI}", True),
    ("", False),
])
def test_balance(text: str, expected: bool) -> None:
    assert bidi_unbalanced(text) is expected


def test_only_rtl_locales_are_checked() -> None:
    broken = f"مرحبا {FSI}Ann"
    assert "unbalanced bidi" in (check_locale_typography(broken, "ar") or "")
    assert "unbalanced bidi" in (check_locale_typography(broken, "he") or "")
    assert check_locale_typography(f"hello {FSI}Ann", "de") is None
    assert check_locale_typography(f"مرحبا {FSI}Ann{PDI}", "ar") is None
