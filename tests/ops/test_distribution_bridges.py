"""D1–D5 distribution bridges: Action, pre-commit, Ops manifest, web UI wiring."""

from __future__ import annotations

from pathlib import Path

import yaml

from llm_localizator.cli.main import build_parser
from llm_localizator.ops.manifest import _OPS_EXCLUDED, build_commands_manifest

ROOT = Path(__file__).resolve().parents[2]
ACTION = ROOT / ".github" / "actions" / "check" / "action.yml"
HOOKS = ROOT / ".pre-commit-hooks.yaml"
STATIC = ROOT / "llm_localizator" / "web" / "static"
HELP_EN = ROOT / "llm_localizator" / "web" / "locales" / "help" / "en.json"


def test_github_action_declares_validate_and_hardcoded_inputs() -> None:
    data = yaml.safe_load(ACTION.read_text(encoding="utf-8"))
    assert data["runs"]["using"] == "composite"
    inputs = data["inputs"]
    for name in (
        "path", "python-version", "package", "validate-args",
        "hardcoded", "hardcoded-args", "fail-on-hardcoded",
    ):
        assert name in inputs, name
    steps = "\n".join(step.get("run", "") for step in data["runs"]["steps"])
    assert "llm-localizator validate" in steps
    assert "llm-localizator agent-hardcoded" in steps
    assert "fail-on-hardcoded" in steps


def test_pre_commit_hooks_cover_validate_doctor_hardcoded() -> None:
    hooks = yaml.safe_load(HOOKS.read_text(encoding="utf-8"))
    by_id = {h["id"]: h for h in hooks}
    assert set(by_id) >= {
        "llm-localizator-validate",
        "llm-localizator-doctor",
        "llm-localizator-hardcoded",
    }
    assert "--format github" in by_id["llm-localizator-validate"]["entry"]
    assert "--changed-only" in by_id["llm-localizator-hardcoded"]["entry"]
    assert "--format json" in by_id["llm-localizator-hardcoded"]["entry"]
    for hook in hooks:
        assert hook["pass_filenames"] is False
        assert hook["language"] == "python"


def test_manifest_exposes_git_scope_fields() -> None:
    commands = build_commands_manifest(build_parser())["commands"]
    for name in ("validate", "scan", "agent-hardcoded"):
        dests = {f["name"] for f in commands[name]["fields"]}
        assert "changed_only" in dests, name
        assert "since" in dests, name
        if name != "validate":
            assert "paths" in dests, name
    assert "demo" in _OPS_EXCLUDED
    assert "demo" not in commands


def test_operations_js_surfaces_changed_only_as_primary() -> None:
    text = (STATIC / "operations.js").read_text(encoding="utf-8")
    assert "op_f_changed_only" in text
    assert 'validate: ["check_layout", "check_numbers", "strict", "changed_only"' in text
    assert '"agent-hardcoded": ["changed_only", "since", "paths"' in text
    assert 'scan: ["out_dir", "adapter", "no_write", "strict", "changed_only"' in text


def test_hardcoded_js_has_changed_only_checkbox() -> None:
    text = (STATIC / "hardcoded.js").read_text(encoding="utf-8")
    assert "changedOnly" in text
    assert "hc_changed_only" in text
    assert "changed_only" in text
    assert 'helpBtn("hardcoded:general")' in text


def test_help_covers_hardcoded_and_scope_options() -> None:
    import json

    help_en = json.loads(HELP_EN.read_text(encoding="utf-8"))
    assert "hardcoded:general" in help_en
    for key in ("operations:validate", "operations:scan", "operations:agent-hardcoded"):
        assert "Changed only" in help_en[key]["body"], key
