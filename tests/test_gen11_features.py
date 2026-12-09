"""GEN-11 P26 features: badge and review-html (ADR-177)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from llm_localizator.catalog.export_formats import render_export
from llm_localizator.catalog.import_formats import import_json
from llm_localizator.ops.badge import badge_numbers, badge_svg

from .pipeline.test_translate import setup_project


def test_badge_counts_active_targets(project_root, make_config, make_catalog) -> None:
    setup_project(project_root, {"a": "A", "b": "B"}, existing={"a": "Ą"})
    cfg = make_config(project_root)
    from llm_localizator.ops.status import collect

    numbers = badge_numbers(cfg, make_catalog(cfg))
    row = collect(cfg, make_catalog(cfg))[0]
    assert numbers["locales"] == 1 and numbers["coverage"] == pytest.approx(row.coverage)  # same as status
    svg = badge_svg(cfg, catalog=make_catalog(cfg))
    assert svg.startswith("<svg") and f"1 locale · {int(row.coverage * 100)}%" in svg


def test_review_html_round_trips_through_import(project_root, make_config, make_catalog) -> None:
    setup_project(project_root, {"greet": "Hello", "evil": "</script><b>x"}, existing={"greet": "Cześć"})
    cfg = make_config(project_root)
    catalog = make_catalog(cfg)
    body, ctype, name, _report = render_export(cfg, catalog, locales=["pl"], fmt="review-html")
    html = body.decode("utf-8")
    assert ctype.startswith("text/html") and name.endswith(".html")
    data_block = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S).group(1)
    assert "</script" not in data_block  # the source text cannot close the block
    data = json.loads(data_block)
    assert {r["key"] for r in data["rows"]} == {"greet", "evil"}
    # what the page's download button writes: only the changed rows
    review = {"format": "llm-localizator-handoff", "version": 1, "source_locale": "en", "locales": ["pl"],
              "rows": [{"namespace": r["namespace"], "key": "greet", "source": "Hello", "targets": {"pl": "Witaj"}}
                       for r in data["rows"] if r["key"] == "greet"]}
    result = import_json(cfg, catalog, json.dumps(review))
    assert result["accepted"] == 1, result


def test_review_html_script_parses(project_root, make_config, make_catalog, tmp_path) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH")
    setup_project(project_root, {"greet": "Hello"})
    cfg = make_config(project_root)
    body, *_ = render_export(cfg, make_catalog(cfg), locales=["pl"], fmt="review-html")
    script = re.findall(r"<script>(.*?)</script>", body.decode("utf-8"), re.S)[0]
    path = tmp_path / "page.js"
    path.write_text(script, encoding="utf-8")
    proc = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
