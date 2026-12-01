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


def test_route_is_admin_only() -> None:
    from llm_localizator.web.post_policy import POST_POLICY

    assert POST_POLICY["/api/projects/add"] == "admin"
