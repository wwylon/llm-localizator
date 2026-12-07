"""Validation findings carry a machine-readable repair hint (GAM-10 B2)."""

from __future__ import annotations

import json

from llm_localizator.core.repair_hints import repair_hint
from llm_localizator.ops.agent_mcp import dispatch_mcp_tool
from llm_localizator.ops.types import ValidateRequest
from llm_localizator.ops.validate import op_validate


def _project(tmp_path, make_config):
    (tmp_path / "locales").mkdir()
    (tmp_path / "locales" / "en.json").write_text(json.dumps({"a.items": "You have {count} items"}), encoding="utf-8")
    (tmp_path / "locales" / "pl.json").write_text(json.dumps({"a.items": "Masz elementy"}), encoding="utf-8")
    return make_config(tmp_path, catalog_format="json-flat", catalog_path="locales/{locale}.json",
                       targets=["pl"], state_dir=tmp_path / ".state")


def test_every_hint_names_an_action() -> None:
    for code in ("V01", "V02", "V03", "V04", "V47"):
        hint = repair_hint(code)
        assert hint and hint["action"] in {"retranslate", "edit", "source", "prune"} and hint["hint"]
    assert repair_hint("V999") is None


def test_dropped_placeholder_finding_has_a_repair(tmp_path, make_config) -> None:
    cfg = _project(tmp_path, make_config)
    findings = op_validate(cfg, ValidateRequest(locales=["pl"])).data["findings"]
    v02 = [f for f in findings if f["check"] == "V02"]
    assert v02 and "count" in v02[0]["message"]
    assert v02[0]["repair"]["action"] == "retranslate"


def test_mcp_validate_pages_and_filters(tmp_path, make_config) -> None:
    cfg = _project(tmp_path, make_config)
    en = {f"a.k{i}": "Hi {n}" for i in range(5)}
    (tmp_path / "locales" / "en.json").write_text(json.dumps(en), encoding="utf-8")
    (tmp_path / "locales" / "pl.json").write_text(json.dumps({k: "Czesc" for k in en}), encoding="utf-8")
    first = dispatch_mcp_tool(cfg, "validate_catalogue", {"locales": "pl", "checks": "v02", "limit": 2})["data"]
    assert len(first["findings"]) == 2 and first["matched"] == 5 and first["nextCursor"] == "2"
    assert all(f["check"] == "V02" for f in first["findings"])
    last = dispatch_mcp_tool(cfg, "validate_catalogue",
                             {"locales": "pl", "checks": "V02", "limit": 2, "cursor": "4"})["data"]
    assert len(last["findings"]) == 1 and last["nextCursor"] is None
    none = dispatch_mcp_tool(cfg, "validate_catalogue", {"locales": "pl", "severity": "warning", "checks": "V47"})
    assert none["data"]["findings"] == [] and none["data"]["matched"] == 0
    bad = dispatch_mcp_tool(cfg, "validate_catalogue", {"limit": "many"})
    assert bad["ok"] is False


def test_mcp_validate_carries_the_repair(tmp_path, make_config) -> None:
    cfg = _project(tmp_path, make_config)
    data = dispatch_mcp_tool(cfg, "validate_catalogue", {"locales": "pl"})["data"]
    assert any("repair" in f for f in data["findings"])
