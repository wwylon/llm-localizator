"""Screenshots per string found by invisible key ids, with layout checks (ADR-170).

A tiny static site on the shipped runtime, in en and pl, with: a heading, a wrapped label, a
placeholder, a list sorted by its translated text (so element paths differ between locales), a
canvas label, a fixed-width button, an ellipsis cell, an overflow-hidden card, a label that runs
into its icon, and a box already too small in English.
"""

from __future__ import annotations

import functools
import json
import shutil
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from llm_localizator.catalog.screens import ScreenStore
from llm_localizator.projects import load_config
from llm_localizator.web_runtime import RUNTIME_FILE

pytest.importorskip("playwright.sync_api")
pytest.importorskip("PIL")

EXPERIMENTS = Path(__file__).resolve().parents[2] / "experiments" / "visual_qa"
if not (EXPERIMENTS / "capture_keys.py").is_file():
    pytest.skip("needs experiments/visual_qa (dev checkout only)", allow_module_level=True)

INDEX = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
  body { font: 16px sans-serif; margin: 8px; }
  .wrap { width: 140px; }
  .fixed { width: 70px; white-space: nowrap; }
  .ell { width: 80px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .card { width: 90px; height: 22px; overflow: hidden; }
  .row { position: relative; height: 24px; }
  .icon { position: absolute; left: 70px; top: 0; width: 20px; height: 20px; background: #888; }
  .lbl { white-space: nowrap; }
  .cramped { width: 30px; white-space: nowrap; overflow: hidden; }
</style>
<script src="/js/i18n.config.js"></script><script src="/js/i18n.js"></script>
</head><body>
<h1 data-i18n="hero">Welcome</h1>
<p class="wrap" data-i18n="wrapped">A label that is long enough to wrap onto two lines</p>
<input id="q" data-i18n-placeholder="search" placeholder="Search">
<ul id="list"></ul>
<canvas id="cv" width="200" height="30"></canvas>
<div><button class="fixed" data-i18n="save">Save</button></div>
<div class="ell" data-i18n="cell">Name</div>
<div class="card"><span data-i18n="card">Card</span></div>
<div class="row"><span class="lbl" data-i18n="lbl">Edit</span><i class="icon"></i></div>
<div class="cramped" data-i18n="cramped">Already too long</div>
<button id="more" data-i18n="more">More</button>
<p id="extra" hidden data-i18n="extra">Revealed after click</p>
<script>
  function paint() {
    const t = (k) => (window.i18n && i18n.t ? i18n.t(k) : k);
    const list = document.getElementById('list');
    const items = ['apple', 'banana', 'cherry'].map((k) => t('fruit_' + k)).sort();
    list.replaceChildren(...items.map((x) => Object.assign(document.createElement('li'), { textContent: x })));
    const ctx = document.getElementById('cv').getContext('2d');
    ctx.font = '14px sans-serif';
    ctx.fillText(t('canvas'), 4, 20);
  }
  (window.i18n && i18n.whenReady ? i18n.whenReady() : Promise.resolve()).then(paint);
  document.getElementById('more').addEventListener('click', () => {
    document.getElementById('extra').hidden = false;
  });
</script>
</body></html>
"""

EN = {
    "hero": "Welcome", "wrapped": "A label that is long enough to wrap onto two lines",
    "search": "Search", "fruit_apple": "Apple", "fruit_banana": "Banana", "fruit_cherry": "Cherry",
    "canvas": "Drawn label", "save": "Save", "cell": "Name", "card": "Card", "lbl": "Edit",
    "cramped": "Already too long", "more": "More", "extra": "Revealed after click",
}
PL = {
    "hero": "Witamy", "wrapped": "Etykieta wystarczająco długa, by zawinąć się w dwie linie",
    "search": "Szukaj", "fruit_apple": "Jabłko", "fruit_banana": "Banan", "fruit_cherry": "Wiśnia",
    "canvas": "Rysowana etykieta", "save": "Zapisz wszystkie zmiany", "cell": "Imię i nazwisko",
    "card": "Karta z bardzo długim tytułem", "lbl": "Edytuj ustawienia", "cramped": "Już za długie",
    "more": "Więcej", "extra": "Pokazane po kliknięciu",
}


@pytest.fixture
def site(tmp_path: Path):
    root = tmp_path / "site"
    (root / "js").mkdir(parents=True)
    (root / "locales").mkdir()
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    shutil.copy(RUNTIME_FILE, root / "js" / "i18n.js")
    (root / "js" / "i18n.config.js").write_text(
        "window.I18N_CONFIG = { base: '/locales', locales: ['en', 'pl'], qaLocales: ['en-XX'] };\n",
        encoding="utf-8")
    (root / "locales" / "en.json").write_text(json.dumps(EN), encoding="utf-8")
    (root / "locales" / "pl.json").write_text(json.dumps(PL, ensure_ascii=False), encoding="utf-8")
    handler = functools.partial(_QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    toml = tmp_path / ".llm-localize.toml"
    toml.write_text(f"""[project]
name = "capture-fixture"
source_locale = "en"
data_home = "project"
[catalog]
format = "json-flat"
path = "site/locales/{{locale}}.json"
[locales]
targets = ["pl"]
[qa]
base_url = "http://127.0.0.1:{server.server_address[1]}"
pages = ["/"]
locale_mode = "query"
[qa.clicks]
"/" = ["#more"]
""", encoding="utf-8")
    yield load_config(toml), toml
    server.shutdown()
    server.server_close()


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def _capture(argv: list[str]) -> int:
    if str(EXPERIMENTS) not in sys.path:
        sys.path.insert(0, str(EXPERIMENTS))
    import capture_keys

    capture_keys._STOP["now"] = False
    try:
        return capture_keys.main(argv)
    except Exception as exc:  # noqa: BLE001
        if "Executable doesn't exist" in str(exc):
            pytest.skip(f"Chromium unavailable: {exc}")
        raise


def _findings(store: ScreenStore, locale: str, key: str) -> set[str]:
    return {f["kind"] for row in store.for_key("", key, [locale]) for f in row["findings"]}


def test_capture_locates_strings_and_checks_layout(site) -> None:
    cfg, toml = site
    assert _capture(["--config", str(toml), "--no-serve", "--k", "1"]) == 0
    store = ScreenStore(cfg.data_root())
    seen = store.located_keys()
    # Found by id: plain text, a placeholder, click-revealed text, and the list despite its order.
    for key in ("hero", "wrapped", "search", "extra", "fruit_apple", "fruit_banana", "fruit_cherry"):
        assert key in seen, key
    assert "canvas" not in seen  # pixels on a canvas carry no marker
    rows = store.for_key("", "wrapped", ["pl"])
    assert rows and rows[0]["image"] and len(rows[0]["regions"]) >= 2  # two lines, two boxes
    hero_pl = store.for_key("", "hero", ["pl"])[0]
    assert store.image_path(hero_pl["image"]) is not None
    assert hero_pl["context"]["role"] == "heading"
    # The box covers the Polish text: inside the tile and near the top-left.
    region = hero_pl["regions"][0]
    assert 0 <= region["x"] < 0.2 and 0 <= region["y"] < 0.2 and region["w"] > 0
    # Layout: Polish breaks these; English already broke "cramped", so it is not blamed on pl.
    assert "overflow" in _findings(store, "pl", "save")
    assert "truncated" in _findings(store, "pl", "cell")
    assert "clipped" in _findings(store, "pl", "card")
    assert "overlap" in _findings(store, "pl", "lbl")
    assert not _findings(store, "pl", "cramped") - {"wrap_growth", "box_growth"}
    assert not _findings(store, "en", "hero")
    run = store.runs()[0]
    assert run["status"] == "done" and all(u["status"] == "done" for u in run["units"])


def test_stop_resume_and_partial_pages(site) -> None:
    cfg, toml = site
    store = ScreenStore(cfg.data_root())
    # A STOP before the first unit: nothing captured, the run can be resumed.
    import capture_keys  # noqa: F401 - imported by _capture

    original = ScreenStore.stop_requested
    ScreenStore.stop_requested = lambda self, run: True
    try:
        assert _capture(["--config", str(toml), "--no-serve", "--locales", "en,pl"]) == 0
    finally:
        ScreenStore.stop_requested = original
    run = store.runs()[0]
    assert run["status"] == "stopped" and store.current()["units"] == {}
    assert _capture(["--config", str(toml), "--no-serve", "--resume"]) == 0
    run = store.load_run(run["id"])
    assert run["status"] == "done" and set(store.current()["units"]) == {"en|/", "pl|/"}
    # Mode "new" with nothing new does nothing; a run over pl only keeps the en unit.
    assert _capture(["--config", str(toml), "--no-serve", "--mode", "new"]) == 0
    before = store.current()["units"]["en|/"]["captured"]
    assert _capture(["--config", str(toml), "--no-serve", "--locales", "pl", "--no-pseudo"]) == 0
    assert store.current()["units"]["en|/"]["captured"] == before
