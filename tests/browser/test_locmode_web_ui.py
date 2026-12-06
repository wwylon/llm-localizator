"""Localization mode on the web UI itself (ADR-172): Ctrl+Shift+L, no pairing, fix a UI text in place.

The project owning the UI catalogue points at a temp copy (``ui_locales_dir``), and the browser is served that
copy for ``/locales/*.json``, so the test never writes to the package's own catalogue.
"""

from __future__ import annotations

import json
import shutil
import threading
from pathlib import Path

from llm_localizator.projects import load_config
from llm_localizator.web import build_state
from llm_localizator.web.server import _Handler

from .conftest import TOKEN, _Server

PKG_LOCALES = Path(__file__).resolve().parents[2] / "llm_localizator" / "web" / "locales"

CONFIG = """
[project]
name = "uiself"
source_locale = "en"

[catalog]
format = "json-flat"
path = "ui/{locale}.json"

[locales]
targets = ["pl"]

[provider]
kind = "null"

[state]
dir = "state"
"""


def test_ctrl_shift_l_fixes_a_web_ui_text_in_place(tmp_path, _browser, monkeypatch) -> None:
    monkeypatch.setenv("LLM_LOCALIZE_HOME", str(tmp_path / "home"))
    ui_dir = tmp_path / "ui"
    ui_dir.mkdir()
    for code in ("en", "pl"):
        shutil.copyfile(PKG_LOCALES / f"{code}.json", ui_dir / f"{code}.json")
    (tmp_path / ".llm-localize.toml").write_text(CONFIG, encoding="utf-8")
    cfg = load_config(tmp_path / ".llm-localize.toml")
    httpd = _Server(("127.0.0.1", 0), type("Handler", (_Handler,), {
        "states": {"uiself": build_state(cfg)}, "default_project": "uiself", "session_token": TOKEN,
        "ui_locales_dir": ui_dir,
    }))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def serve_copy(route):
        name = route.request.url.split("?")[0].rsplit("/", 1)[-1]
        f = ui_dir / name
        if f.exists():
            route.fulfill(status=200, content_type="application/json", body=f.read_bytes())
        else:
            route.continue_()

    context = _browser.new_context()
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/locales/*.json", serve_copy)
    try:
        page.goto(f"{base}/pl/app")
        page.wait_for_function("window.__LLM_TRANSLATOR__ && window.uiLocale")
        page.keyboard.press("Control+Shift+L")
        page.wait_for_selector(".llm-lm-bar")
        assert page.evaluate("window.LlmLocMode.paired") is True  # signed in already: no Connect step
        assert page.locator(".llm-lm-bar .llm-lm-primary").count() == 0
        # Texts built in JavaScript (no data-i18n) are found by their text and can be clicked too.
        page.wait_for_function("document.querySelectorAll('[data-llm-key]').length > 0")

        label = "label[for=project-select]"
        page.click(label)
        page.wait_for_selector(".llm-lm-editor textarea")
        page.fill(".llm-lm-editor textarea", "Projekt testowy")
        page.keyboard.press("Enter")
        page.wait_for_selector(".llm-lm-editor", state="detached")
        assert page.text_content(label) == "Projekt testowy"
        saved = json.loads((ui_dir / "pl.json").read_text(encoding="utf-8"))
        assert saved["shell_project"] == "Projekt testowy"
        page.wait_for_selector(f"{label}.llm-lm-waiting")

        # Other pages and reloads load the catalogue again: the mode resumes and the fix is live.
        page.reload()
        page.wait_for_selector(".llm-lm-bar")
        page.wait_for_selector(f"{label}.llm-lm-live")
        assert page.text_content(label) == "Projekt testowy"

        # English is the source: the text box is editable, takes focus, and Esc / Enter work there too.
        page.goto(f"{base}/en/app")
        page.wait_for_selector(".llm-lm-bar")
        page.click(label)
        page.wait_for_selector(".llm-lm-editor textarea")
        assert page.evaluate("document.activeElement === document.querySelector('.llm-lm-editor textarea')")
        page.keyboard.press("Escape")
        page.wait_for_selector(".llm-lm-editor", state="detached")
        page.click(label)
        page.fill(".llm-lm-editor textarea", "Project in use")
        page.keyboard.press("Enter")
        page.wait_for_selector(".llm-lm-editor", state="detached")
        assert page.text_content(label) == "Project in use"
        en = json.loads((ui_dir / "en.json").read_text(encoding="utf-8"))
        assert en["shell_project"] == "Project in use"
        assert not errors, errors
    finally:
        context.close()
        httpd.shutdown()
