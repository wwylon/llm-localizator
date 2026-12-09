"""Distribution surfaces: Marketplace action, MCP registry manifest, sitemap dates, guides."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from llm_localizator.web.static_site import PAGE_DIRS, StaticSite, build_site

ROOT = Path(__file__).resolve().parents[1]


def test_server_json_matches_the_package_version() -> None:
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    pkg = server["packages"][0]
    assert server["version"] == pkg["version"] == project["version"]
    assert pkg["identifier"] == project["name"] and pkg["transport"] == {"type": "stdio"}
    assert [a["value"] for a in pkg["packageArguments"]] == ["mcp"]


def test_root_action_is_a_marketplace_action() -> None:
    text = (ROOT / "action.yml").read_text(encoding="utf-8")
    assert "branding:" in text and "using: composite" in text
    inner = (ROOT / ".github" / "actions" / "check" / "action.yml").read_text(encoding="utf-8")
    steps = lambda t: t[t.index("runs:"):]  # noqa: E731
    assert steps(text) == steps(inner), "root action.yml must run the same steps as .github/actions/check"


def test_sitemap_uses_the_content_date_and_lists_the_guides(tmp_path: Path) -> None:
    build_site(tmp_path, StaticSite(base_path="/", site_url="https://example.test"))
    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    dates = set(re.findall(r"<lastmod>([^<]+)</lastmod>", sitemap))
    assert len(dates) == 1 and re.fullmatch(r"\d{4}-\d\d-\d\d", dates.pop())
    for rid in ("guide-nextjs-ollama", "guide-pseudo-localization"):
        assert f"https://example.test/{PAGE_DIRS[rid]}" in sitemap
        assert (tmp_path / PAGE_DIRS[rid] / "index.html").is_file()


def test_faq_jsonld_matches_the_visible_page_and_old_slug_redirects(tmp_path: Path) -> None:
    build_site(tmp_path, StaticSite(base_path="/", site_url="https://example.test"))
    html = (tmp_path / PAGE_DIRS["faq"] / "index.html").read_text(encoding="utf-8")
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html)
    faq = next(json.loads(b) for b in blocks if '"FAQPage"' in b)
    assert len(faq["mainEntity"]) == 4
    for item in faq["mainEntity"]:
        assert item["name"] in html.replace("&#x27;", "'") and item["acceptedAnswer"]["text"]
    stub = (tmp_path / "vs-lokalise" / "index.html").read_text(encoding="utf-8")
    assert "noindex" in stub and "https://example.test/vs/hosted-tms/" in stub
    assert (tmp_path / "vs" / "hosted-tms" / "index.html").is_file()


def test_image_sitemap_lists_screenshots_shown_on_pages(tmp_path: Path) -> None:
    build_site(tmp_path, StaticSite(base_path="/", site_url="https://example.test"))
    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert "xmlns:image=" in sitemap
    locs = re.findall(r"<image:loc>([^<]+)</image:loc>", sitemap)
    assert locs and all(loc.startswith("https://example.test/docs/assets/") for loc in locs)


def test_server_json_meets_registry_rules() -> None:
    """The MCP registry caps the description and checks for an ``mcp-name`` marker in the PyPI README."""
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert len(server["description"]) <= 100
    assert f"mcp-name: {server['name']} -->" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_root_action_description_fits_the_marketplace_limit() -> None:
    text = (ROOT / "action.yml").read_text(encoding="utf-8")
    line = re.search(r"^description: (.+)$", text, re.M)
    assert line and line[1] != ">" and len(line[1]) < 125


def test_action_examples_pin_the_current_version() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    for name in ("README.md", "docs/ci.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        pins = re.findall(r"wwylon/llm-localizator[\w./-]*@v([\d.]+)", text)
        assert pins and set(pins) == {version}, (name, pins)
