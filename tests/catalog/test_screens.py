"""Screens store: coverage, runs, resume, merge and stale rules (ADR-170). No browser."""

from __future__ import annotations

import json
from collections import Counter

from llm_localizator.catalog.screens import (
    ScreenStore, select_tiles, stale_reasons, text_sha, unit_id,
)
from llm_localizator.ops.capture_screens import op_capture_screens, screen_counts
from llm_localizator.ops.types import CaptureScreensRequest

from tests.conftest import setup_project


def _unit(locale: str, page: str, keys: dict[str, str], *, image: str = "aaaaaaaaaaaa.webp",
          findings=None, partial=None) -> dict:
    return {
        "id": unit_id(locale, page), "locale": locale, "page": page, "url": "http://x" + page,
        "captured": "2026-12-04T00:00:00Z",
        "tiles": [{"id": f"0:{image}", "image": image, "w": 1280, "h": 800, "step": 0, "y": 0}],
        "occurrences": [
            {"namespace": "app", "key": key, "step": 0, "tile": f"0:{image}",
             "regions": [{"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.05}], "ctx": {"role": "button"},
             "findings": list(findings or []), "src_sha": text_sha(src), "tgt_sha": text_sha(src)}
            for key, src in keys.items()
        ],
        "seen_keys": [f"app.{k}" for k in keys], "partial_keys": partial,
    }


def test_select_tiles_keeps_k_per_string_and_honours_focus() -> None:
    tiles = [{"a", "b"}, {"a"}, {"a", "c"}, {"b"}]
    assert select_tiles(tiles, Counter(), k=1) == [0, 2]
    assert select_tiles(tiles, Counter(), k=2) == [0, 1, 2, 3]  # 2 adds "c", 3 the second "b"
    assert select_tiles([{"a"}, {"a"}, {"a"}], Counter(), k=2) == [0, 1]
    assert select_tiles(tiles, Counter(), k=1, focus={"c"}) == [2]
    assert select_tiles(tiles, Counter({"a": 5, "b": 5, "c": 5}), k=2) == []


def test_run_resume_and_partial_merge(tmp_path) -> None:
    store = ScreenStore(tmp_path)
    run = store.new_run({"mode": "all"}, [("en", "/"), ("pl", "/"), ("en", "/b")])
    store.write_unit(run, _unit("en", "/", {"save": "Save", "edit": "Edit"}))
    store.request_stop(run["id"])
    assert store.stop_requested(run)
    store.finish(run, "stopped")
    # A stopped run is resumable and holds only its finished unit; nothing is current yet.
    assert store.last_unfinished()["id"] == run["id"]
    assert [u["id"] for u in store.pending_units(run)] == ["pl|/", "en|/b"]
    assert store.current()["units"] == {}
    store.skip_unit(run, "en|/b")
    store.write_unit(run, _unit("pl", "/", {"save": "Zapisz"}))
    store.finish(run, "done")
    current = store.merge(run)
    assert set(current["units"]) == {"en|/", "pl|/"}  # the skipped page is left alone
    # A focused run ("new"/"stale") replaces only its keys; "edit" keeps its old tile.
    run2 = store.new_run({"mode": "stale"}, [("en", "/")])
    store.write_unit(run2, _unit("en", "/", {"save": "Store", "edit": "Edit"}, image="bbbbbbbbbbbb.webp",
                                 partial=["app.save"]))
    current = store.merge(run2)
    occ = {o["key"]: o for o in current["units"]["en|/"]["occurrences"]}
    assert occ["save"]["tile"] == "0:bbbbbbbbbbbb.webp" and occ["edit"]["tile"] == "0:aaaaaaaaaaaa.webp"
    assert {t["image"] for t in current["units"]["en|/"]["tiles"]} == {"aaaaaaaaaaaa.webp", "bbbbbbbbbbbb.webp"}
    rows = store.for_key("app", "edit")
    assert rows[0]["regions"] and rows[0]["context"]["role"] == "button"


def test_stale_reasons() -> None:
    occ = {"src_sha": text_sha("Save"), "tgt_sha": text_sha("Zapisz")}
    assert stale_reasons(occ, source_text="Save", target_text="Zapisz") == []
    assert stale_reasons(occ, source_text="Save all", target_text="Zapisz") == ["english_changed"]
    assert stale_reasons(occ, source_text="Save", target_text="Zapisz wszystko") == ["text_changed"]


def test_ui_context_line_and_prompt_annotation(tmp_path) -> None:
    from llm_localizator.catalog.screens import ui_context_by_key, ui_context_line
    from llm_localizator.pipeline.prompts import BatchItem, _item_annotations

    line = ui_context_line({"role": "button", "area": "Delete project", "heading": "Danger zone",
                            "widthPx": 120, "ellipsis": True}, "/settings")
    assert line == 'button in "Delete project" under "Danger zone"; about 120px wide; ' \
                   "cut with ... when too long; page /settings"
    store = ScreenStore(tmp_path)
    run = store.new_run({}, [("en", "/"), ("en", "/b"), ("pl", "/")])
    store.write_unit(run, _unit("en", "/", {"save": "Save"}))
    store.write_unit(run, _unit("en", "/b", {"save": "Save", "edit": "Edit"}))
    store.write_unit(run, _unit("pl", "/", {"only_pl": "x"}))
    store.finish(run, "done")
    store.merge(run)
    lines = ui_context_by_key(tmp_path, "en")
    assert lines == {"app.save": "button; on 2 pages", "app.edit": "button; page /b"}
    assert "[on screen: button; on 2 pages]" in _item_annotations(
        BatchItem(source="Save", message_key="app.save", ui_screen=lines["app.save"]))
    assert "on screen" not in _item_annotations(BatchItem(source="Save", message_key="app.save"))


def test_cli_reads_the_action_when_only_config_is_given(tmp_path, make_config, monkeypatch, capsys) -> None:
    from llm_localizator.cli import cmd_capture_screens
    from llm_localizator.cli.main import build_parser

    setup_project(tmp_path, {"save": "Save"})
    cfg = make_config(tmp_path)
    seen = {}
    monkeypatch.setattr(cmd_capture_screens, "resolve", lambda project, config: seen.update(project=project) or cfg)
    monkeypatch.setattr(cmd_capture_screens, "op_capture_screens",
                        lambda _cfg, req: seen.update(action=req.action) or op_capture_screens(_cfg, req))
    args = build_parser().parse_args(["capture-screens", "--config", str(tmp_path / "x.toml"), "prune"])
    assert cmd_capture_screens.run(args) == 0
    assert seen == {"project": None, "action": "prune"}


def test_prune_keeps_current_and_used_images(tmp_path) -> None:
    store = ScreenStore(tmp_path)
    store.img_dir.mkdir(parents=True)
    for name in ("aaaaaaaaaaaa.webp", "cccccccccccc.webp"):
        (store.img_dir / name).write_bytes(b"x")
    run = store.new_run({}, [("en", "/")])
    store.write_unit(run, _unit("en", "/", {"save": "Save"}))
    store.finish(run, "done")
    store.merge(run)
    assert store.prune() == {"runs": 0, "images": 1}
    assert store.image_path("aaaaaaaaaaaa.webp") and not store.image_path("cccccccccccc.webp")
    assert store.image_path("../secret.webp") is None


def test_zip_export_carries_screens_json_images_and_viewer(tmp_path, make_config) -> None:
    import io
    import zipfile

    from llm_localizator.catalog import catalog_for
    from llm_localizator.catalog.export_formats import render_export

    setup_project(tmp_path, {"save": "Save", "edit": "Edit"}, existing={"save": "Zapisz"})
    cfg = make_config(tmp_path)
    store = ScreenStore(cfg.data_root())
    store.img_dir.mkdir(parents=True)
    (store.img_dir / "aaaaaaaaaaaa.webp").write_bytes(b"RIFF....WEBP")
    run = store.new_run({}, [("pl", "/")])
    store.write_unit(run, _unit("pl", "/", {"save": "Save"}, findings=[{"kind": "overflow", "px": 9}]))
    store.finish(run, "done")
    store.merge(run)
    body, _ctype, _name, report = render_export(cfg, catalog_for(cfg), locales=["pl"], fmt="zip")
    zf = zipfile.ZipFile(io.BytesIO(body))
    names = set(zf.namelist())
    assert {"screens.json", "context.html", "screens/aaaaaaaaaaaa.webp"} <= names
    data = json.loads(zf.read("screens.json"))
    [row] = data["strings"]["app.save"]
    assert row["image"] == "screens/aaaaaaaaaaaa.webp" and row["findings"][0]["kind"] == "overflow"
    assert "app.save" in zf.read("context.html").decode("utf-8")
    assert report["captured_screens"] == {"strings": 1, "images": 1}


def test_op_status_counts_new_stale_and_layout(tmp_path, make_config) -> None:
    setup_project(tmp_path, {"save": "Save", "edit": "Edit", "gone": "Gone"},
                  existing={"save": "Zapisz", "edit": "Edytuj"})
    cfg = make_config(tmp_path)
    store = ScreenStore(cfg.data_root())
    run = store.new_run({}, [("pl", "/")])
    unit = _unit("pl", "/", {"save": "Save", "edit": "Edit"}, findings=[{"kind": "overflow", "px": 12}])
    unit["occurrences"][0]["tgt_sha"] = text_sha("Zapisz")
    unit["occurrences"][1]["tgt_sha"] = text_sha("Edycja")  # the translation changed since capture
    store.write_unit(run, unit)
    store.finish(run, "done")
    store.merge(run)
    counts = screen_counts(cfg, store)
    assert counts["new"] == 1 and counts["newExamples"] == ["app.gone"]
    assert counts["staleBy"] == {"text_changed": 1}
    assert counts["layout"]["pl"]["overflow"] == ["app.edit", "app.save"]
    status = op_capture_screens(cfg, CaptureScreensRequest(action="status"))
    assert status.ok and any("improve" in line and "--keys app.edit" in line for line in status.lines)
    # Layout findings go to the review queue as ADR-27 findings with their box.
    dry = op_capture_screens(cfg, CaptureScreensRequest(action="ingest", dry_run=True))
    assert dry.ok and dry.data["enqueued"] == 2
    rows = [json.loads(x) for x in (store.root / "findings.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows[0]["reason"] == "layout_overflow" and rows[0]["region"]["w"] == 0.2
    assert not op_capture_screens(cfg, CaptureScreensRequest(action="stop")).ok  # nothing running
    assert not op_capture_screens(cfg, CaptureScreensRequest(action="start")).ok  # no [qa]
