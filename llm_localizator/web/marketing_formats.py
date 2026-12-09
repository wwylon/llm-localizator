"""One public landing page per catalogue format (SEO), plus a hub at /formats/.

Facts come from docs/catalog-adapters.md (format id, aliases, typical layout, notes in file, plural shape).
Names, aliases and paths are proper nouns or code, not prose; every sentence is a UI-catalogue key
(``mkt_fp_*``) with ``{name}``-style slots, so each page exists in every site language.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FormatPage:
    fmt: str            # config value: format = "<fmt>"
    name: str           # proper name shown in titles
    aliases: tuple[str, ...]
    layout: str         # typical files path pattern
    notes_in_file: bool
    plurals: str        # how the file stores plurals


FORMAT_PAGES: tuple[FormatPage, ...] = (
    FormatPage("po", "gettext .po", ("gettext", "Django", "WordPress"),
               "locale/{locale}/LC_MESSAGES/{namespace}.po", True, "msgid_plural + msgstr[0..N]"),
    FormatPage("xliff", "XLIFF", ("xlf", "Angular"), "i18n/{namespace}.{locale}.xlf", True, ""),
    FormatPage("json-nested", "nested JSON", ("next-intl", "react-intl"),
               "messages/{locale}/{namespace}.json", False, "ICU"),
    FormatPage("json-flat", "flat JSON", ("i18next",), "public/locales/{locale}/{namespace}.json", False, "ICU"),
    FormatPage("yaml", "YAML", ("vue-i18n", "Rails"), "config/locales/{locale}/{namespace}.yml", False, "ICU"),
    FormatPage("arb", "Flutter ARB", ("flutter",), "lib/l10n/{namespace}_{locale}.arb", True, "ICU"),
    FormatPage("android-xml", "Android strings.xml", ("android",), "res/values-{locale}/{namespace}.xml", True,
               '<plurals><item quantity="one">'),
    FormatPage("ios-strings", "iOS .strings", ("Xcode",), "{locale}.lproj/{namespace}.strings", True, ""),
    FormatPage("ios-stringsdict", "iOS .stringsdict", ("Xcode",), "{locale}.lproj/Localizable.stringsdict", False,
               "NSStringPluralRuleType"),
    FormatPage("xcstrings", "Xcode String Catalog (.xcstrings)", ("Xcode 15+",), "Localizable.xcstrings", True,
               "variations.plural"),
    FormatPage("qt-ts", "Qt Linguist .ts", ("qt", "linguist"), "translations/app_{locale}.ts", True,
               ""),
    FormatPage("chrome-messages", "Chrome extension messages.json", ("chrome", "webextension"),
               "_locales/{locale}/messages.json", True, ""),
    FormatPage("resx", ".NET .resx", ("dotnet",), "Resources/{namespace}.{locale}.resx", True, ""),
    FormatPage("properties", "Java .properties", ("Spring",), "src/main/resources/{namespace}_{locale}.properties",
               False, ""),
    FormatPage("php-array", "PHP / Laravel lang files", ("laravel",), "lang/{locale}/{namespace}.php", False,
               ""),
    FormatPage("go-i18n", "go-i18n", ("Go",), "active.{locale}.json", False, ""),
    FormatPage("toml", "Hugo TOML", ("hugo",), "i18n/{locale}.toml", False, "one / other tables"),
    FormatPage("csv", "CSV", ("spreadsheet",), "i18n/{namespace}.csv", False, ""),
    FormatPage("multilang-json", "multi-language JSON", ("glossary",), "i18n/{namespace}.json", False, ""),
)

FORMAT_BY_ID = {page.fmt: page for page in FORMAT_PAGES}


def format_route(fmt: str) -> str:
    return f"format-{fmt}"


def format_page_dirs() -> dict[str, str]:
    """Renderer id -> path, for static_site.PAGE_DIRS."""
    return {"formats": "formats/", **{format_route(p.fmt): f"formats/{p.fmt}/" for p in FORMAT_PAGES}}
