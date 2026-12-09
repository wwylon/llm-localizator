"""Framework presets for ``init --framework``: one entry per i18n library (ADR-178).

A preset says where the library keeps its message files, which catalogue adapter reads them, which scanner
reads the code, where the code lives, and which translate helpers the code calls. ``init`` uses it when it
finds no message files of its own; when it does find them, the detected layout wins and only the scan
settings come from the preset.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Preset:
    name: str
    title: str
    catalog_format: str
    catalog_path: str
    adapter: str
    src_dirs: tuple[str, ...]
    t_functions: tuple[str, ...] = ()
    notes: tuple[str, ...] = field(default_factory=tuple)


_WP_FUNCTIONS = (
    "__", "_e", "_x", "_ex", "_n", "_nx", "esc_html__", "esc_html_e", "esc_html_x",
    "esc_attr__", "esc_attr_e", "esc_attr_x",
)

PRESETS: dict[str, Preset] = {p.name: p for p in (
    Preset("next-intl", "next-intl (Next.js)", "json-nested", "messages/{locale}/{namespace}.json",
           "next-intl", ("app", "src", "components")),
    Preset("react-i18next", "react-i18next / i18next", "json-flat", "public/locales/{locale}/{namespace}.json",
           "source", ("src",), ("t", "i18n.t")),
    Preset("vue-i18n", "vue-i18n (Vue, Nuxt)", "json-nested", "src/locales/{locale}.json",
           "source", ("src",), ("t", "$t", "tc", "$tc")),
    Preset("laravel", "Laravel", "php-array", "lang/{locale}/{namespace}.php",
           "source", ("app", "resources/views"), ("__", "trans", "trans_choice", "@lang"),
           ("Laravel also reads lang/{locale}.json (sentence keys); add it as a second project if you use it.",)),
    Preset("wordpress", "WordPress theme or plugin", "po", "languages/{namespace}-{locale}.po",
           "source", (".",), _WP_FUNCTIONS,
           ("{namespace} is the text domain. After translating, run `llm-localizator compile`: it writes the "
            ".mo, .l10n.php and script JSON files WordPress loads.",)),
    Preset("hugo", "Hugo (static sites and blogs)", "toml", "i18n/{locale}.toml",
           "source", ("layouts", "themes"), ("i18n", "T")),
)}

#: ``detect_framework`` names (from package.json) -> preset name.
DETECTED_TO_PRESET: dict[str, str] = {
    "next-intl": "next-intl",
    "react-i18next": "react-i18next",
    "i18next": "react-i18next",
    "vue-i18n": "vue-i18n",
}


def preset_names() -> list[str]:
    return sorted(PRESETS)


def get_preset(name: str) -> Preset:
    try:
        return PRESETS[name]
    except KeyError:
        raise ValueError(f"unknown framework {name!r} (known: {', '.join(preset_names())})") from None


def has_source_files(root, preset: Preset, source_locale: str) -> bool:
    """True when the preset's message-file path already holds files for *source_locale*."""
    from pathlib import Path

    pattern = preset.catalog_path.format(locale=source_locale, namespace="*")
    return any(Path(root).glob(pattern))


def existing_src_dirs(root, preset: Preset) -> list[str]:
    """The preset's code folders that exist under *root*; the first one when none does."""
    from pathlib import Path

    found = [d for d in preset.src_dirs if (Path(root) / d).is_dir()]
    return found or [preset.src_dirs[0]]
