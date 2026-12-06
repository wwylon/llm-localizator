"""Plan-review-7 phase 2 (web): targeted writes, lock use, status codes."""

from __future__ import annotations

import json

from llm_localizator.web.plurals import joined_value

from .test_w08 import _request, auth_server  # noqa: F401  (fixture re-export)


def test_joined_value_null_prefix_keeps_source_prefix() -> None:
    source = "You have {n, plural, one {# item} other {# items}} left"
    out = joined_value(
        source, {"one": "a", "other": "b"},
        {"pluralPrefix": None, "pluralSuffix": None}, None,
    )
    assert out is not None and "None" not in out
    assert out.startswith("You have ") and out.endswith(" left")


def test_mark_intentional_writes_only_that_key(auth_server) -> None:
    port, cfg = auth_server
    root = cfg.root / "messages"
    (root / "en" / "app.json").write_text(
        json.dumps({"greet": "Hello", "bye": "Bye", "extra": "Extra"}), encoding="utf-8",
    )
    (root / "de" / "app.json").write_text(json.dumps({"greet": "Hallo"}), encoding="utf-8")
    status, payload, _ = _request(port, "/api/mark-intentional", method="POST", body={
        "locale": "de", "namespace": "app", "key": "bye",
    })
    assert status == 200, payload
    data = json.loads((root / "de" / "app.json").read_text(encoding="utf-8"))
    assert data == {"greet": "Hallo", "bye": "Bye"}


def test_branches_track_invalid_name_is_400(auth_server) -> None:
    port, _cfg = auth_server
    status, payload, _ = _request(
        port, "/api/branches/track", method="POST", body={"name": "../bad"},
    )
    assert status == 400, payload


def test_screenshot_upload_reports_context_failure(auth_server) -> None:
    import base64

    port, cfg = auth_server
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 16
    status, payload, _ = _request(port, "/api/screenshot-upload", method="POST", body={
        "namespace": "app", "key": "does-not-exist", "screen": "s1",
        "data": base64.b64encode(png).decode("ascii"),
    })
    # No context dir configured, or key unknown: either way a 400, never a fake ok.
    assert status == 400, payload


def test_screens_gallery_lists_each_screenshot_with_its_texts(auth_server) -> None:
    """ADR-170: ``/api/screens?view=tiles`` — one row per screenshot, the texts on it in reading order."""
    from llm_localizator.catalog.screens import ScreenStore, text_sha, unit_id

    port, cfg = auth_server
    store = ScreenStore(cfg.data_root())
    run = store.new_run({}, [("de", "/")])
    occ = [
        {"namespace": "app", "key": "greet", "tile": "0:aaaaaaaaaaaa.webp", "ctx": {"role": "heading"},
         "regions": [{"x": 0.1, "y": 0.5, "w": 0.2, "h": 0.05}], "findings": [{"kind": "overflow", "px": 7}],
         "src_sha": text_sha("Hello"), "tgt_sha": text_sha("Hallo")},
        {"namespace": "app", "key": "gone", "tile": "0:aaaaaaaaaaaa.webp", "ctx": {},
         "regions": [{"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.05}], "findings": [],
         "src_sha": text_sha("Gone"), "tgt_sha": None},
        {"namespace": "app", "key": "greet", "tile": "0:aaaaaaaaaaaa.webp", "ctx": {"role": "heading"},
         "regions": [{"x": 0.6, "y": 0.9, "w": 0.2, "h": 0.05}], "findings": [],
         "src_sha": text_sha("Hello"), "tgt_sha": text_sha("Hallo")},  # the same string again, lower down
    ]
    store.write_unit(run, {
        "id": unit_id("de", "/"), "locale": "de", "page": "/", "url": "http://x/",
        "tiles": [{"id": "0:aaaaaaaaaaaa.webp", "image": "aaaaaaaaaaaa.webp", "w": 1280, "h": 800, "step": 0, "y": 0}],
        "occurrences": occ, "seen_keys": ["app.greet", "app.gone"], "partial_keys": None,
    })
    store.finish(run, "done")
    store.merge(run)
    status, payload, _ = _request(port, "/api/screens?project=demo&view=tiles&locale=de")
    assert status == 200, payload
    [tile] = payload["tiles"]
    assert tile["page"] == "/" and tile["problems"] == 1
    assert [t["label"] for t in tile["texts"]] == ["app.gone", "app.greet"]  # top to bottom
    greet = tile["texts"][1]
    assert (greet["source"], greet["target"], greet["stale"]) == ("Hello", "Hallo", [])
    assert len(greet["regions"]) == 2  # one row, both places boxed
    assert tile["texts"][0]["stale"] == ["english_changed"]  # the key left the catalogue
    assert "src_sha" not in greet
    status, payload, _ = _request(port, "/api/screens?project=demo&view=tiles&locale=xx")
    assert payload["tiles"] == [] and payload["ok"] is False
    status, _payload, _ = _request(port, "/api/screens?project=demo&view=tiles&locale=de", token=None)
    assert status in (401, 403)


def test_screenshot_upload_links_the_image_to_the_key(auth_server, tmp_path) -> None:
    import base64

    from llm_localizator.catalog.screenshot_links import ScreenshotLinks

    port, cfg = auth_server
    cfg.context_dir = tmp_path / "ctx"
    cfg.context_dir.mkdir()
    uploads = []
    for filler in (b"1", b"2"):
        png = b"\x89PNG\r\n\x1a\n" + filler * 16
        status, payload, _ = _request(port, "/api/screenshot-upload", method="POST", body={
            "namespace": "app", "key": "greet", "screen": "home",
            "data": base64.b64encode(png).decode("ascii"),
        })
        assert status == 200, payload
        uploads.append(payload)
    # Two uploads, two files (the hash is in the name), both linked; the editor lists them.
    assert uploads[0]["image"] != uploads[1]["image"]
    assert uploads[0]["image"].startswith("screenshots/home-")
    links = ScreenshotLinks(cfg.state_root()).for_key("app", "greet")
    assert sorted(link["file"] for link in links) == sorted(u["image"] for u in uploads)
