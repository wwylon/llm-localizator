"""ADR-174: pack and unpack projects."""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest

from llm_localizator.projects import load_config, register_project
from llm_localizator.projects.packfile import PackError, pack_projects, plan_unpack, unpack
from llm_localizator.projects.registry import load_registry, relocate_project



def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

CONFIG = '''[project]
name = "shop"
source_locale = "en"

[catalog]
format = "json-flat"
path = "locales/{locale}.json"

[locales]
targets = ["pl"]
'''


@pytest.fixture
def homes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def use(name: str) -> Path:
        monkeypatch.setenv("LLM_LOCALIZE_HOME", str(tmp_path / name))
        return tmp_path / name

    use("home-a")
    return use


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "shop"
    write_json(root / "locales" / "en.json", {"hello": "Hello"})
    write_json(root / "locales" / "pl.json", {"hello": "Cześć"})
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text("secret source\n", encoding="utf-8")
    (root / ".llm-localize.toml").write_text(CONFIG, encoding="utf-8")
    register_project("shop", root)
    cfg = load_config(root / ".llm-localize.toml")
    write_json(cfg.state_root() / "pl.json", {"k": 1})
    for secret in ("users.json", "sessions.json", "web.token", ".mutation.lock", "scan_cache.json"):
        (cfg.state_root() / secret).write_text("x", encoding="utf-8")
    (cfg.data_root() / "screens" / "img").mkdir(parents=True)
    (cfg.data_root() / "screens" / "img" / "a.webp").write_bytes(b"img")
    return root


def _tree(base: Path) -> dict[str, bytes]:
    return {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob("*") if p.is_file()}


def _packed(tmp_path: Path) -> Path:
    _project(tmp_path)
    out = tmp_path / "shop.llmpack"
    pack_projects(["shop"], out)
    return out


def test_round_trip_to_another_computer(tmp_path: Path, homes) -> None:
    pack = _packed(tmp_path)
    names = zipfile.ZipFile(pack).namelist()
    assert "projects/shop/repo/locales/pl.json" in names
    assert "projects/shop/data/screens/img/a.webp" in names
    for forbidden in ("users.json", "sessions.json", "web.token", ".lock", "scan_cache", "app.py"):
        assert not any(forbidden in n for n in names), forbidden
    home = homes("home-b")
    unpack(pack)
    entry = load_registry()["shop"]
    assert entry.root == (home / "projects" / "shop").resolve()
    cfg = load_config(entry.config_path)
    assert json.loads((cfg.state_root() / "pl.json").read_text()) == {"k": 1}
    assert (cfg.data_root() / "screens" / "img" / "a.webp").read_bytes() == b"img"


def test_existing_project_stops_and_writes_nothing(tmp_path: Path, homes) -> None:
    pack = _packed(tmp_path)
    home = homes("home-a")
    (tmp_path / "shop" / "locales" / "pl.json").write_text('{"hello": "Hej"}', encoding="utf-8")
    before = (_tree(home), _tree(tmp_path / "shop"))
    with pytest.raises(PackError, match="already registered"):
        unpack(pack)
    with pytest.raises(PackError, match="differ"):
        unpack(pack, dest=tmp_path / "shop")
    assert (_tree(home), _tree(tmp_path / "shop")) == before


def test_replace_backs_up_and_keeps_app_source(tmp_path: Path, homes) -> None:
    pack = _packed(tmp_path)
    pl = tmp_path / "shop" / "locales" / "pl.json"
    pl.write_text('{"hello": "Hej"}', encoding="utf-8")
    result = unpack(pack, replace=True)
    backup = Path(result["projects"][0]["backup"])
    assert "Cześć" in pl.read_text(encoding="utf-8")
    assert (tmp_path / "shop" / "src" / "app.py").is_file()
    unpack(backup, replace=True)
    assert "Hej" in pl.read_text(encoding="utf-8")


def test_as_makes_a_second_independent_copy(tmp_path: Path, homes) -> None:
    pack = _packed(tmp_path)
    unpack(pack, as_name="shop2")
    cfg = load_config(load_registry()["shop2"].config_path)
    assert cfg.name == "shop2" and cfg.data_root().name == "shop2"
    assert (cfg.state_root() / "pl.json").is_file()
    assert load_registry()["shop"].root == (tmp_path / "shop").resolve()


def _hostile(tmp_path: Path, path: str, *, data: bytes = b"x", sha: str | None = None) -> Path:
    import hashlib

    out = tmp_path / "bad.llmpack"
    record = {"path": path, "size": len(data), "sha256": sha or hashlib.sha256(data).hexdigest()}
    manifest = {"schema": 1, "projects": [{"name": "bad", "data_name": "bad", "data_home": "engine",
                                           "config": "", "files": [record]}]}
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("pack.json", json.dumps(manifest))
        zf.writestr(f"projects/bad/{path}", data)
    return out


@pytest.mark.parametrize("path", ["data/../../evil", "repo//etc/passwd", "repo/C:/evil", "data/a\\b",
                                  "repo/.git/hooks/x", "repo/.env", "data/.llm-state/users.json", "other/x", "repo",
                                  "data/.llm-state/Users.json", "repo/.GIT/hooks/x", "repo/Web.Token", "repo/.Env",
                                  "repo/GIT~1/hooks/x", "repo/locales/NUL.json", "data/stop"])
def test_hostile_paths_are_refused(tmp_path: Path, homes, path: str) -> None:
    with pytest.raises(PackError):
        plan_unpack(_hostile(tmp_path, path))


def test_damaged_file_writes_nothing(tmp_path: Path, homes) -> None:
    home = homes("home-c")
    with pytest.raises(PackError, match="damaged"):
        unpack(_hostile(tmp_path, "data/.llm-state/pl.json", sha="0" * 64))
    assert not (home / "data").exists()


def test_missing_folder_relocate_and_data_only(tmp_path: Path, homes) -> None:
    _project(tmp_path)
    moved = tmp_path / "moved"
    shutil.move(tmp_path / "shop", moved)
    with pytest.raises(PackError, match="--data-only"):
        pack_projects(["shop"], tmp_path / "x.llmpack")
    report = pack_projects(["shop"], tmp_path / "d.llmpack", data_only=True)
    assert report["projects"][0]["files"] == 2
    assert relocate_project("shop", moved) == moved.resolve()
    assert load_registry()["shop"].root == moved.resolve()


def test_programs_in_an_unpacked_config_are_pointed_out(tmp_path: Path, homes) -> None:
    root = _project(tmp_path)
    with (root / ".llm-localize.toml").open("a", encoding="utf-8") as fh:
        fh.write('\n[qa]\nstart = ["do", "something"]\nbase_url = "http://127.0.0.1:1"\n')
    pack_projects(["shop"], tmp_path / "s.llmpack")
    homes("home-d")
    assert any("qa.start" in w for w in plan_unpack(tmp_path / "s.llmpack")[0].warnings)


def test_data_of_another_project_is_never_a_target(tmp_path: Path, homes) -> None:
    pack = _packed(tmp_path)
    forged = tmp_path / "forged.llmpack"
    with zipfile.ZipFile(pack) as src, zipfile.ZipFile(forged, "w") as out:
        for item in src.namelist():
            data = src.read(item)
            if item == "pack.json":
                manifest = json.loads(data)
                manifest["projects"][0]["name"] = "other"
                data = json.dumps(manifest).encode()
            out.writestr(item.replace("projects/shop/", "projects/other/"), data)
    with pytest.raises(PackError, match="belongs to"):
        unpack(forged, replace=True)


def test_failed_restore_leaves_the_old_files(tmp_path: Path, homes, monkeypatch) -> None:
    pack = _packed(tmp_path)
    pl = tmp_path / "shop" / "locales" / "pl.json"
    en = tmp_path / "shop" / "locales" / "en.json"
    pl.write_text('{"hello": "Hej"}', encoding="utf-8")
    en.unlink()
    before = _tree(tmp_path / "shop")
    real = shutil.move
    calls = []

    def flaky(src, dst):
        calls.append(dst)
        if len(calls) == 4:
            raise OSError("locked")
        return real(src, dst)

    monkeypatch.setattr("llm_localizator.projects.packfile.shutil.move", flaky)
    with pytest.raises(PackError, match="restored"):
        unpack(pack, replace=True)
    assert _tree(tmp_path / "shop") == before
