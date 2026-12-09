"""SARIF 2.1.0 output (``--format sarif``)."""

from __future__ import annotations

import json
from pathlib import Path

from llm_localizator.cli.sarif import dumps, hardcoded_results, sarif_document, validate_results

ROOT = Path(__file__).resolve().parent  # any real absolute path


def test_validate_finding_becomes_a_located_result():
    findings = [{
        "check": "V13", "severity": "error", "locale": "de", "namespace": "app", "key": "title",
        "message": "placeholder {name} missing", "file": str(ROOT / "locales" / "de.json"),
    }]
    (result,) = validate_results(findings, ROOT)
    assert result["ruleId"] == "V13"
    assert result["level"] == "error"
    assert "de/app.title" in result["message"]["text"]
    loc = result["locations"][0]["physicalLocation"]["artifactLocation"]
    assert loc["uri"] == "locales/de.json"  # relative to the project root, forward slashes


def test_finding_without_a_file_has_no_location_and_warning_level():
    (result,) = validate_results([{"check": "V07", "severity": "warning", "message": "x"}], ROOT)
    assert result["level"] == "warning"
    assert result["locations"] == []


def test_hardcoded_hit_carries_line_and_confidence_level():
    hits = [
        {"file": "src/a.js", "line": 12, "text": "Hello", "reason": "JSX text", "confidence": "high"},
        {"file": "src/b.js", "line": 3, "text": "x", "reason": "literal", "confidence": "low"},
    ]
    high, low = hardcoded_results(hits, ROOT)
    assert high["ruleId"] == "hardcoded-string" and high["level"] == "warning"
    assert high["locations"][0]["physicalLocation"]["region"]["startLine"] == 12
    assert low["level"] == "note"


def test_document_is_valid_sarif_json():
    doc = json.loads(dumps(hardcoded_results([{"file": "a.js", "line": 1, "text": "Hi"}], ROOT)))
    assert doc["version"] == "2.1.0"
    run = doc["runs"][0]
    assert run["tool"]["driver"]["name"] == "llm-localizator"
    assert [r["id"] for r in run["tool"]["driver"]["rules"]] == ["hardcoded-string"]
    assert len(run["results"]) == 1


def test_empty_results_still_make_a_document():
    assert sarif_document([])["runs"][0]["results"] == []
