"""Localization mode end to end (ADR-172): an app on one port, `llm-localizator web` on another.

The app serves a *copy* of the catalogue, as an installed package or a build does, so a saved fix waits until
the copy is refreshed. Covers: Ctrl+Shift+L, pairing, edit in place, the waiting mark across a reload, the mark
turning live after the "rebuild", and the editor following a click in the app.
"""

from __future__ import annotations

import json
import shutil
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler
from pathlib import Path

from llm_localizator.projects import load_config
from llm_localizator.web import build_state
from llm_localizator.web.server import _Handler
from llm_localizator.web_runtime import RUNTIME_FILE

from ..conftest import write_json
from .conftest import TOKEN, _Server

CONFIG = """
[project]
name = "demo"

[catalog]
path = "messages/{locale}/{namespace}.json"

[locales]
targets = ["pl"]

[state]
dir = "messages/.state"

[web]
overlay_edit = true
refresh_command = "make locales"
"""

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<script>window.I18N_CONFIG = {{ base: '/locales', source: 'en', locales: ['en', 'pl'],
  overlay: {{ enabled: true, api: '{api}', project: 'demo', flatNs: 'app' }} }};</script>
<script src="/i18n.js"></script></head>
<body><h1 data-i18n="greet">Hello</h1><p data-i18n="bye">Bye</p></body></html>"""


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # noqa: D401
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def _serve(handler) -> _Server:
    httpd = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def _rebuild(repo: Path, app: Path) -> None:
    for loc in ("en", "pl"):
        shutil.copyfile(repo / "messages" / loc / "app.json", app / "locales" / f"{loc}.json")


def test_fix_in_place_waits_for_the_app_then_goes_live(tmp_path, _browser, monkeypatch) -> None:
    monkeypatch.setenv("LLM_LOCALIZE_HOME", str(tmp_path / "home"))
    repo = tmp_path / "repo"
    (repo / "messages").mkdir(parents=True)
    (repo / ".llm-localize.toml").write_text(CONFIG, encoding="utf-8")
    write_json(repo / "messages" / "en" / "app.json", {"greet": "Hello", "bye": "Bye"})
    write_json(repo / "messages" / "pl" / "app.json", {"greet": "Cześć", "bye": "Pa"})
    cfg = load_config(repo / ".llm-localize.toml")
    web = _serve(type("Handler", (_Handler,), {
        "states": {"demo": build_state(cfg)}, "default_project": "demo", "session_token": TOKEN,
    }))
    api = f"http://127.0.0.1:{web.server_address[1]}"
    app_dir = tmp_path / "app"
    (app_dir / "locales").mkdir(parents=True)
    shutil.copyfile(RUNTIME_FILE, app_dir / "i18n.js")
    (app_dir / "index.html").write_text(PAGE.format(api=api), encoding="utf-8")
    _rebuild(repo, app_dir)
    app = _serve(partial(_Quiet, directory=str(app_dir)))
    app_url = f"http://localhost:{app.server_address[1]}/index.html?lang=pl"

    context = _browser.new_context()
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(app_url)
        page.wait_for_selector(".llm-locmode-button")
        assert page.inner_text("h1") == "Cześć"
        page.keyboard.press("Control+Shift+L")
        page.wait_for_selector(".llm-lm-bar")

        with page.expect_popup() as pop:
            page.click(".llm-lm-bar .llm-lm-primary")
        popup = pop.value
        popup.wait_for_load_state()
        popup.click("#allow")
        page.wait_for_function("window.LlmLocMode && window.LlmLocMode.paired")

        page.click("h1")
        page.wait_for_selector(".llm-lm-editor textarea")
        page.fill(".llm-lm-editor textarea", "Witaj")
        page.keyboard.press("Enter")
        page.wait_for_selector(".llm-lm-editor", state="detached")
        assert page.inner_text("h1") == "Witaj"
        saved = json.loads((repo / "messages" / "pl" / "app.json").read_text(encoding="utf-8"))
        assert saved["greet"] == "Witaj"
        page.wait_for_selector("h1.llm-lm-waiting")

        # Reload: the app still serves the old copy, the mode shows the fix and says it waits.
        page.reload()
        page.wait_for_selector("h1.llm-lm-waiting")
        assert page.inner_text("h1") == "Witaj"
        assert "1" in page.inner_text(".llm-locmode-button")
        page.wait_for_selector(".llm-lm-banner")
        assert "make locales" in page.inner_text(".llm-lm-banner")

        # "Rebuild": the app now serves the new text, the mark turns live and the list empties.
        _rebuild(repo, app_dir)
        page.reload()
        page.wait_for_selector("h1.llm-lm-live")
        assert page.inner_text(".llm-locmode-button") == "Aa"

        # Second screen: the editor follows a click in the app.
        editor = context.new_page()
        editor.add_init_script("localStorage.setItem('llm_follow_app', '1')")
        editor.goto(f"{api}/en/app/editor?project=demo&locale=pl")
        editor.wait_for_selector("#follow-app-state")
        editor.wait_for_function("document.getElementById('follow-app-state').textContent.length > 0")
        page.click(".llm-lm-seg button:nth-child(2)")
        page.click("p[data-i18n=bye]")
        editor.wait_for_function(
            "Array.from(document.querySelectorAll('input')).some(i => i.value === 'bye')", timeout=10000)
        assert not errors, errors
    finally:
        context.close()
        app.shutdown()
        web.shutdown()
