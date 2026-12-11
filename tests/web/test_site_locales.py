"""Translated public site: one page set per language, linked with hreflang (GEN-11 M1)."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from llm_localizator.web.static_site import PAGE_DIRS, SITE_LOCALES, StaticSite, build_site


def test_every_language_gets_every_page_with_hreflang(tmp_path) -> None:
    build_site(tmp_path, StaticSite())
    for loc in SITE_LOCALES:
        prefix = "" if loc == "en" else f"{loc}/"
        for rid, rel in PAGE_DIRS.items():
            html = (tmp_path / prefix / rel / "index.html").read_text(encoding="utf-8")
            assert f'<html lang="{loc}"' in html, (loc, rid)
            canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1)
            assert canonical == f"https://llm-localizator.dev/{prefix}{rel}"
            langs = set(re.findall(r'<link rel="alternate" hreflang="([^"]+)"', html))
            assert langs == set(SITE_LOCALES) | {"x-default"}
            header = re.search(r'<header .*?</header>', html, re.S).group(0)
            assert header.count('hreflang=') == len(SITE_LOCALES) - 1, (loc, rid)
    assert 'dir="rtl"' in (tmp_path / "ar" / "index.html").read_text(encoding="utf-8")


def test_translated_page_uses_its_language(tmp_path) -> None:
    build_site(tmp_path, StaticSite())
    en = (tmp_path / "faq" / "index.html").read_text(encoding="utf-8")
    de = (tmp_path / "de" / "faq" / "index.html").read_text(encoding="utf-8")
    title = re.compile(r"<title>(.*?)</title>")
    assert title.search(en).group(1) != title.search(de).group(1)


def test_every_format_page_is_built_translated_and_linked(tmp_path) -> None:
    from llm_localizator.catalog import KNOWN_FORMATS
    from llm_localizator.web.marketing_formats import FORMAT_PAGES

    build_site(tmp_path, StaticSite())
    landing = (tmp_path / "index.html").read_text(encoding="utf-8")
    hub = (tmp_path / "formats" / "index.html").read_text(encoding="utf-8")
    for page in FORMAT_PAGES:
        assert page.fmt in KNOWN_FORMATS
        assert f'href="/formats/{page.fmt}/"' in landing and f'href="/formats/{page.fmt}/"' in hub
        en = (tmp_path / "formats" / page.fmt / "index.html").read_text(encoding="utf-8")
        assert f'format = &quot;{page.fmt}&quot;' in en and "{name}" not in en and "mkt_fp_" not in en
        for loc in SITE_LOCALES[1:]:
            html = (tmp_path / loc / "formats" / page.fmt / "index.html").read_text(encoding="utf-8")
            assert "{name}" not in html and "mkt_fp_" not in html
            assert re.search(r"<title>(.*?)</title>", html).group(1) != re.search(r"<title>(.*?)</title>", en).group(1)


def test_every_roadmap_item_is_translated_in_every_site_language() -> None:
    import json

    from llm_localizator.web.marketing_sections import _ROADMAP, _ROADMAP_I18N, roadmap_items

    ids = {i["id"] for i in json.loads(_ROADMAP.read_text(encoding="utf-8"))["items"]}
    i18n = json.loads(_ROADMAP_I18N.read_text(encoding="utf-8"))
    assert set(i18n) == set(SITE_LOCALES) - {"en"}
    en = {i["id"]: i["detail"] for i in roadmap_items("en")}
    for loc in SITE_LOCALES[1:]:
        assert set(i18n[loc]) == ids, loc
        for item in roadmap_items(loc):
            assert item["detail"] != en[item["id"]], (loc, item["id"])


def test_sitemap_lists_every_language_with_alternates(tmp_path) -> None:
    build_site(tmp_path, StaticSite())
    root = ET.fromstring((tmp_path / "sitemap.xml").read_text(encoding="utf-8"))
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}
    urls = root.findall("s:url", ns)
    assert len(urls) == len(SITE_LOCALES) * len(PAGE_DIRS)
    assert all(len(u.findall("x:link", ns)) == len(SITE_LOCALES) + 1 for u in urls)


def test_ui_catalogues_hold_no_code_fragments() -> None:
    import json
    from pathlib import Path

    locales = Path(__file__).resolve().parents[2] / "llm_localizator" / "web" / "locales"
    for path in sorted(locales.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        bad = [k for k, v in data.items() if isinstance(v, str) and "{escape(" in v]
        assert not bad, (path.name, bad)
