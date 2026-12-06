"""Localization mode on a running app: pairing, pending fixes and the live event stream (ADR-172)."""

from __future__ import annotations

import http.client
import json
import threading
import time
from http.server import ThreadingHTTPServer

import pytest

from llm_localizator.projects.config import load_config
from llm_localizator.web import build_state
from llm_localizator.web.live import HUB, LiveHub
from llm_localizator.web.server import _Handler

from .conftest import write_json

CONFIG = """
[project]
name = "demo"
source_locale = "en"

[catalog]
format = "json-nested"
path = "messages/{locale}/{namespace}.json"

[locales]
targets = ["pl"]

[provider]
kind = "null"

[state]
dir = "messages/.state"

[web]
overlay_edit = true
refresh_command = "npm run build"
"""

APP = "http://localhost:5173"


@pytest.fixture
def live_server(tmp_path):
    (tmp_path / ".llm-localize.toml").write_text(CONFIG, encoding="utf-8")
    write_json(tmp_path / "messages" / "en" / "app.json", {"greet": "Hello", "bye": "Bye"})
    write_json(tmp_path / "messages" / "pl" / "app.json", {"greet": "Cześć", "bye": ""})
    cfg = load_config(tmp_path / ".llm-localize.toml")
    handler = type("Handler", (_Handler,), {
        "states": {"demo": build_state(cfg)}, "default_project": "demo", "session_token": "secret-token",
    })
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1], cfg
    server.shutdown()


def _call(port, path, *, method="GET", body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    conn.request(method, path, body=data, headers={"Content-Type": "application/json", **(headers or {})})
    resp = conn.getresponse()
    raw = resp.read()
    conn.close()
    try:
        return resp.status, json.loads(raw.decode("utf-8")), resp
    except ValueError:
        return resp.status, raw.decode("utf-8"), resp


def _pair(port) -> str:
    own = f"http://127.0.0.1:{port}"
    status, payload, _ = _call(port, "/api/live/grant", method="POST",
                               body={"project": "demo", "origin": APP},
                               headers={"X-LLM-Token": "secret-token", "Origin": own})
    assert status == 200, payload
    return payload["grant"]


# ------------------------------------------------------------------ hub units


def test_hub_fans_out_per_project_and_tracks_pending() -> None:
    hub = LiveHub()
    a, b, other = hub.subscribe("demo"), hub.subscribe("demo"), hub.subscribe("else")
    assert hub.publish("demo", {"type": "focus", "key": "greet"}) == 2
    assert a.get_nowait()["key"] == "greet" and b.get_nowait()["project"] == "demo"
    assert other.empty()
    hub.unsubscribe("demo", a)
    assert hub.listeners("demo") == 1
    hub.record_save("demo", "pl", "app", "greet", "Witaj")
    assert b.get_nowait()["type"] == "saved"
    assert [p["value"] for p in hub.pending("demo", "pl")] == ["Witaj"]
    assert hub.clear_served("demo", "pl", {"app.greet": "Cześć"}) == []  # the app still serves the old text
    assert hub.clear_served("demo", "pl", {"app.greet": "Witaj"}) == ["app.greet"]
    assert hub.pending("demo") == []


def test_grant_is_bound_to_its_origin() -> None:
    hub = LiveHub()
    token = hub.grant(APP, "demo", actor="someone")
    assert hub.actor_for(token, APP) == "someone"
    assert hub.actor_for(token, "http://localhost:9999") is None
    assert hub.actor_for(token, None) is None and hub.actor_for("nope", APP) is None
    assert hub.revoke(token) and hub.actor_for(token, APP) is None


# ------------------------------------------------------------------ over HTTP


def test_script_and_pair_page_are_public(live_server) -> None:
    port, _ = live_server
    status, body, resp = _call(port, "/locmode.js")
    assert status == 200 and "LlmLocMode" in body and "javascript" in resp.getheader("Content-Type")
    status, body, _ = _call(port, "/overlay/pair")
    assert status == 200 and "llm-pair" in body


def test_ui_project_names_only_the_owner_of_the_web_ui_catalogue(live_server, tmp_path) -> None:
    port, cfg = live_server
    status, payload, _ = _call(port, "/api/live/ui-project", headers={"X-LLM-Token": "secret-token"})
    assert status == 200 and payload["project"] is None  # demo's catalogue is not the UI's own
    from llm_localizator.web.handlers_live import ui_catalog_owner

    st = build_state(cfg)
    assert ui_catalog_owner(st, tmp_path / "messages" / "en")
    assert not ui_catalog_owner(st)


def test_source_text_fix_keeps_placeholders_and_marks_translations_stale(live_server, tmp_path) -> None:
    port, cfg = live_server
    tok = {"X-LLM-Token": "secret-token"}
    _call(port, "/api/save", method="POST", headers=tok,
          body={"project": "demo", "locale": "pl", "namespace": "app", "key": "greet", "value": "Witaj"})
    _, before, _ = _call(port, "/api/live/status?project=demo&locale=pl", headers=tok)
    assert before["statuses"]["app.greet"] == "human"
    status, payload, _ = _call(port, "/api/live/save-source", method="POST", headers=tok,
                               body={"project": "demo", "namespace": "app", "key": "greet", "value": "Hi {name}"})
    assert status == 400 and "placeholders" in payload["error"]
    status, payload, _ = _call(port, "/api/live/save-source", method="POST", headers=tok,
                               body={"project": "demo", "namespace": "app", "key": "greet", "value": "  "})
    assert status == 400
    status, payload, _ = _call(port, "/api/live/save-source", method="POST", headers=tok,
                               body={"project": "demo", "namespace": "app", "key": "greet", "value": "Hello there"})
    assert status == 200 and payload["changed"] and payload["previous"] == "Hello"
    saved = json.loads((tmp_path / "messages" / "en" / "app.json").read_text(encoding="utf-8"))
    assert saved == {"greet": "Hello there", "bye": "Bye"}
    _, after, _ = _call(port, "/api/live/status?project=demo&locale=pl", headers=tok)
    assert after["statuses"]["app.greet"] == "stale"


def test_pairing_only_from_our_own_page_and_only_for_localhost(live_server) -> None:
    port, _ = live_server
    status, _, _ = _call(port, "/api/live/grant", method="POST", body={"project": "demo", "origin": APP},
                         headers={"X-LLM-Token": "secret-token", "Origin": APP})
    assert status == 403  # the app cannot pair itself
    status, payload, _ = _call(port, "/api/live/grant", method="POST",
                               body={"project": "demo", "origin": "https://evil.example"},
                               headers={"X-LLM-Token": "secret-token", "Origin": f"http://127.0.0.1:{port}"})
    assert status == 400, payload


def test_paired_page_saves_and_sees_pending_until_served(live_server) -> None:
    port, _ = live_server
    HUB._pending.clear()
    grant = _pair(port)
    app = {"X-LLM-Grant": grant, "Origin": APP}
    status, payload, resp = _call(port, "/api/save", method="POST", headers=app,
                                  body={"project": "demo", "locale": "pl", "namespace": "app", "key": "bye",
                                        "value": "Pa"})
    assert status == 200, payload
    assert resp.getheader("Access-Control-Allow-Origin") == APP
    # The same grant from another origin is no one.
    status, _, _ = _call(port, "/api/live/pending?project=demo&locale=pl",
                         headers={"X-LLM-Grant": grant, "Origin": "http://localhost:1111"})
    assert status == 401
    status, info, _ = _call(port, "/api/live/pending?project=demo&locale=pl", headers=app)
    assert status == 200 and info["refreshCommand"] == "npm run build"
    assert [(p["key"], p["value"]) for p in info["pending"]] == [("bye", "Pa")]
    status, cat, _ = _call(port, "/api/live/catalog?project=demo&locale=pl", headers=app)
    assert cat["values"] == {"app.greet": "Cześć", "app.bye": "Pa"} and cat["hash"]
    status, st, _ = _call(port, "/api/live/status?project=demo&locale=pl", headers=app)
    assert status == 200 and set(st["statuses"]) == {"app.greet", "app.bye"}
    status, cleared, _ = _call(port, "/api/live/served", method="POST", headers=app,
                               body={"project": "demo", "locale": "pl", "served": {"bye": "Pa"}})
    assert cleared["cleared"] == ["app.bye"]
    _, info, _ = _call(port, "/api/live/pending?project=demo&locale=pl", headers=app)
    assert info["pending"] == []


def test_event_stream_carries_focus_and_saved(live_server) -> None:
    port, _ = live_server
    got: list[dict] = []
    ready = threading.Event()

    def listen():
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", "/api/live/events?project=demo", headers={"X-LLM-Token": "secret-token"})
        resp = conn.getresponse()
        buf = b""
        while len(got) < 3:
            chunk = resp.fp.readline()
            if not chunk:
                break
            buf += chunk
            if chunk == b"\n" and buf.strip():
                line = [x for x in buf.decode("utf-8").splitlines() if x.startswith("data: ")]
                if line:
                    got.append(json.loads(line[0][6:]))
                    ready.set()
                buf = b""
        conn.close()

    threading.Thread(target=listen, daemon=True).start()
    assert ready.wait(5), "no hello event"
    deadline = time.time() + 5
    while HUB.listeners("demo") < 1 and time.time() < deadline:
        time.sleep(0.05)
    status, payload, _ = _call(port, "/api/live/focus", method="POST", headers={"X-LLM-Token": "secret-token"},
                               body={"project": "demo", "locale": "pl", "namespace": "app", "key": "greet"})
    assert status == 200 and payload["listeners"] >= 1
    _call(port, "/api/save", method="POST", headers={"X-LLM-Token": "secret-token"},
          body={"project": "demo", "locale": "pl", "namespace": "app", "key": "greet", "value": "Witaj"})
    deadline = time.time() + 5
    while len(got) < 3 and time.time() < deadline:
        time.sleep(0.05)
    assert [e["type"] for e in got[:3]] == ["hello", "focus", "saved"]
    assert got[1]["key"] == "greet" and got[2]["value"] == "Witaj"
