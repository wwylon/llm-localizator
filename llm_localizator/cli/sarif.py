"""SARIF 2.1.0 output for ``validate``, ``scan`` and ``agent-hardcoded`` (``--format sarif``).

GitHub Code Scanning, GitLab and the VS Code SARIF viewer read this format, so problems show up inline on a pull
request. Pure functions: they turn the findings the ops already return into one SARIF document.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .. import __version__

__all__ = ["sarif_document", "validate_results", "hardcoded_results", "dumps"]

SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
INFO_URI = "https://github.com/wwylon/llm-localizator"
SEVERITY_ERROR = "error"


def _uri(file: str, root: Path | None) -> str:
    """A forward-slash path relative to the project root when the file lies under it."""
    path = Path(file)
    if root is not None and path.is_absolute():
        try:
            path = path.relative_to(root)
        except ValueError:
            pass
    return path.as_posix()


def _location(file: str | None, line: int | None, root: Path | None) -> list[dict[str, Any]]:
    if not file:
        return []
    physical: dict[str, Any] = {"artifactLocation": {"uri": _uri(file, root)}}
    if line and line > 0:
        physical["region"] = {"startLine": int(line)}
    return [{"physicalLocation": physical}]


def validate_results(findings: list[dict[str, Any]], root: Path | None = None) -> list[dict[str, Any]]:
    """One SARIF result per validate finding; the check id (``V13``...) is the rule id."""
    out: list[dict[str, Any]] = []
    for f in findings:
        where = ".".join(str(f[k]) for k in ("namespace", "key") if f.get(k))
        label = f"{f.get('locale', '')}/{where}".strip("/")
        message = str(f.get("message", "")).replace("\n", " ")
        out.append({
            "ruleId": str(f.get("check") or "validate"),
            "level": "error" if f.get("severity") == SEVERITY_ERROR else "warning",
            "message": {"text": f"{label}: {message}" if label else message},
            "locations": _location(f.get("file"), f.get("line"), root),
        })
    return out


def hardcoded_results(hits: list[dict[str, Any]], root: Path | None = None) -> list[dict[str, Any]]:
    """One SARIF result per hardcoded string; the rule id is ``hardcoded-string``."""
    out: list[dict[str, Any]] = []
    for h in hits:
        reason = str(h.get("reason") or "hardcoded string")
        confidence = h.get("confidence")
        out.append({
            "ruleId": "hardcoded-string",
            "level": "warning" if confidence in (None, "high", "medium") else "note",
            "message": {"text": f"{reason}: {h.get('text', '')!r}"},
            "locations": _location(h.get("file"), h.get("line"), root),
        })
    return out


def sarif_document(results: list[dict[str, Any]]) -> dict[str, Any]:
    rule_ids = sorted({r["ruleId"] for r in results})
    return {
        "$schema": SCHEMA,
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "llm-localizator",
                "version": __version__,
                "informationUri": INFO_URI,
                "rules": [{"id": rid, "shortDescription": {"text": rid}} for rid in rule_ids],
            }},
            "results": results,
        }],
    }


def dumps(results: list[dict[str, Any]]) -> str:
    return json.dumps(sarif_document(results), indent=2, ensure_ascii=False)
