"""ADR-167: add a project folder from the web (preview first, then confirm)."""

from __future__ import annotations

from pathlib import Path

from llm_localizator.projects.registry import load_registry
from llm_localizator.web.projects_add import add_project

from ..conftest import write_json


def _app_folder(tmp_path: Path, name: str = "shop") -> Path:
    root = tmp_path / name
    write_json(root / "locales" / "en" / "app.json", {"hello": "Hello"})
    write_json(root / "locales" / "pl" / "app.json", {"hello": "Cześć"})
    return root


def test_preview_writes_nothing(tmp_path: Path) -> None:
    root = _app_folder(tmp_path)
    out = add_project({"directory": str(root)})
    assert out["ok"] and out["preview"]
    assert out["existing"] is False
    assert out["name"] == "shop"
    assert out["targets"] == ["pl"]
    assert not (root / ".llm-localize.toml").exists()
    assert "shop" not in load_registry()


def test_confirm_writes_config_and_registers(tmp_path: Path) -> None:
    root = _app_folder(tmp_path)
    out = add_project({"directory": str(root), "name": "web-shop", "confirm": True})
    assert out["ok"] and out["registered"] == "web-shop", out
    assert (root / ".llm-localize.toml").is_file()
    assert Path(load_registry()["web-shop"].root) == root.resolve()


def test_existing_config_is_registered_as_is(tmp_path: Path) -> None:
    root = _app_folder(tmp_path)
    add_project({"directory": str(root), "confirm": True})
    before = (root / ".llm-localize.toml").read_text(encoding="utf-8")
    other = tmp_path / "copy"
    other.mkdir()
    (other / ".llm-localize.toml").write_text(before.replace('name = "shop"', 'name = "copy"'), encoding="utf-8")
    write_json(other / "locales" / "en" / "app.json", {"hello": "Hello"})
    out = add_project({"directory": str(other)})
    assert out["ok"] and out["existing"] is True and out["name"] == "copy"


def test_refusals(tmp_path: Path) -> None:
    assert add_project({"directory": ""})["ok"] is False
    assert "not found" in add_project({"directory": str(tmp_path / "nope")})["error"]
    empty = tmp_path / "empty"
    empty.mkdir()
    assert "no 'en' message files" in add_project({"directory": str(empty)})["error"]
    root = _app_folder(tmp_path)
    add_project({"directory": str(root), "confirm": True})
    again = add_project({"directory": str(root), "name": "other-name"})
    assert again["ok"] is False and "already registered" in again["error"]
    clash = _app_folder(tmp_path, "shop2")
    taken = add_project({"directory": str(clash), "name": "shop"})
    assert taken["ok"] is False and "already used" in taken["error"]


def test_app_without_message_files_is_set_up_to_find_texts_first(tmp_path: Path) -> None:
    """A not-yet-localized app was refused; now it is added to find its hardcoded texts first."""
    from llm_localizator.projects import load_config

    root = tmp_path / "hismap"
    (root / "frontend" / "src" / "components").mkdir(parents=True)
    (root / "frontend" / "src" / "components" / "Panel.tsx").write_text(
        "export const P = () => <h1>Historical maps</h1>;\n", encoding="utf-8")
    (root / "backend").mkdir()
    for i in range(3):
        (root / "backend" / f"api{i}.py").write_text("x = 1\n", encoding="utf-8")
    (root / "data" / "dump").mkdir(parents=True)  # a big data folder must not hide the UI folder
    for i in range(30):
        (root / "data" / "dump" / f"{i}.json").write_text("{}", encoding="utf-8")

    preview = add_project({"directory": str(root)})
    assert preview["ok"] and preview["preview"] and preview["scan_only"], preview
    assert preview["src_dirs"] == ["frontend"]  # UI files win over backend code
    assert preview["catalog_path"] == "frontend/src/locales/{locale}.json"
    assert not (root / ".llm-localize.toml").exists()

    done = add_project({"directory": str(root), "confirm": True})
    assert done["ok"] and done["registered"] == "hismap" and done["scan_only"], done
    cfg = load_config(root / ".llm-localize.toml")
    assert cfg.scan_adapter == "source" and cfg.scan_src_dirs == ["frontend"]
    assert cfg.catalog_path == "frontend/src/locales/{locale}.json"
    assert not (root / "frontend" / "src" / "locales").exists()  # nothing created until texts are accepted


def test_init_scan_only_and_guide_point_at_finding_texts(tmp_path: Path) -> None:
    from llm_localizator.ops.guide import _step_project
    from llm_localizator.ops.init import op_init
    from llm_localizator.ops.types import InitRequest
    from llm_localizator.projects import load_config

    root = tmp_path / "app"
    (root / "web").mkdir(parents=True)
    (root / "web" / "index.html").write_text("<h1>Welcome back</h1>\n", encoding="utf-8")
    refused = op_init(InitRequest(directory=str(root), no_register=True))
    assert not refused.ok and any("--scan-only" in line for line in refused.lines)
    done = op_init(InitRequest(directory=str(root), no_register=True, scan_only=True))
    assert done.ok, done.lines
    cfg = load_config(root / ".llm-localize.toml")
    assert cfg.scan_src_dirs == ["web"] and cfg.catalog_path == "web/locales/{locale}.json"
    step = _step_project(root, cfg)
    assert step.web == "/app/hardcoded" and "agent-hardcoded" in (step.cli or "")


def test_route_is_admin_only() -> None:
    from llm_localizator.web.post_policy import POST_POLICY

    assert POST_POLICY["/api/projects/add"] == "admin"
