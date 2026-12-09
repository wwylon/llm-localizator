"""``badge``: a README SVG with the project's translation coverage (GEN-11 P26, ADR-177).

Plain static SVG in the shields.io flat style, written by the project itself: no service,
no network, nothing to host. The numbers are the same as ``status`` (active targets only;
frozen locales are left out because nobody is translating them).
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from ..catalog import catalog_for
from ..projects import ProjectConfig
from .status import collect

__all__ = ["badge_numbers", "render_badge"]

_GREEN, _YELLOW, _RED = "#3a7d44", "#b08800", "#b42318"


def _text_width(text: str) -> int:
    # Verdana 11px averages about 6.5 px a character; close enough for a badge.
    return int(len(text) * 6.5) + 10


def render_badge(label: str, message: str, color: str) -> str:
    left, right = _text_width(label), _text_width(message)
    total = left + right
    label_x, message_x = left * 5, (left + right / 2) * 10
    title = escape(f"{label}: {message}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" aria-label="{title}">'
        f"<title>{title}</title>"
        f'<linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        f'<stop offset="1" stop-opacity=".1"/></linearGradient>'
        f'<clipPath id="r"><rect width="{total}" height="20" rx="3" fill="#fff"/></clipPath>'
        f'<g clip-path="url(#r)"><rect width="{left}" height="20" fill="#555"/>'
        f'<rect x="{left}" width="{right}" height="20" fill="{color}"/>'
        f'<rect width="{total}" height="20" fill="url(#s)"/></g>'
        f'<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
        f'font-size="110" transform="scale(.1)">'
        f'<text x="{label_x}" y="140">{escape(label)}</text>'
        f'<text x="{int(message_x)}" y="140">{escape(message)}</text></g></svg>\n'
    )


def badge_numbers(cfg: ProjectConfig, catalog=None) -> dict:
    """``{"locales": n, "coverage": 0..1, "lowest": (locale, coverage) | None}`` over active targets."""
    rows = [r for r in collect(cfg, catalog or catalog_for(cfg)) if not r.frozen]
    total = sum(r.total for r in rows)
    done = sum(r.translated for r in rows)
    lowest = min(rows, key=lambda r: r.coverage) if rows else None
    return {
        "locales": len(rows),
        "coverage": done / total if total else 0.0,
        "lowest": (lowest.locale, lowest.coverage) if lowest else None,
    }


def badge_svg(cfg: ProjectConfig, *, label: str = "i18n", catalog=None) -> str:
    n = badge_numbers(cfg, catalog)
    pct = int(n["coverage"] * 100)  # floor: never show 100% while a key is missing
    color = _GREEN if pct >= 95 else _YELLOW if pct >= 70 else _RED
    word = "locale" if n["locales"] == 1 else "locales"
    return render_badge(label, f"{n['locales']} {word} · {pct}%", color)
