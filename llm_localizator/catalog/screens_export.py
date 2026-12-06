"""Captured screenshots in a handoff zip: ``screens.json``, the images and an offline viewer (ADR-170).

``screens.json`` is the documented contract for translators' tools and for developers::

    {"schema_version": 1, "project": ..., "source_locale": "en",
     "strings": {"<namespace.key>": [
         {"locale": "pl", "page": "/app", "url": "...", "image": "screens/<sha>.webp",
          "regions": [{"x", "y", "w", "h"}],      # fractions of the image
          "role": "button", "heading": "...", "selector": "body > ...",
          "findings": [{"kind": "overflow", "px": 12}]}]}}

``context.html`` reads the same data and draws the boxes with CSS, so it needs no server and no
image library.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from .screens import ScreenStore

__all__ = ["captured_screens_bundle", "SCREENS_SCHEMA_VERSION"]

SCREENS_SCHEMA_VERSION = 1


def captured_screens_bundle(
    data_root: Path,
    *,
    project: str,
    source_locale: str,
    locales: list[str],
    keys: set[str] | None,
) -> tuple[dict, list[tuple[str, Path]]]:
    """``(screens.json data, [(arcname, image path)])`` for the exported keys and locales."""
    store = ScreenStore(data_root)
    wanted = {source_locale, *locales}
    strings: dict[str, list[dict]] = {}
    files: dict[str, Path] = {}
    for unit in store.current()["units"].values():
        if unit.get("locale") not in wanted:
            continue
        tiles = {t["id"]: t for t in unit.get("tiles", [])}
        for occ in unit.get("occurrences", []):
            ns, key = occ.get("namespace") or "", occ.get("key") or ""
            label = f"{ns}.{key}" if ns else key
            if keys is not None and label not in keys and key not in keys:
                continue
            tile = tiles.get(occ.get("tile"))
            path = store.image_path(tile["image"]) if tile else None
            arc = f"screens/{tile['image']}" if tile and path else None
            if arc and path:
                files[arc] = path
            ctx = occ.get("ctx") or {}
            strings.setdefault(label, []).append({
                "locale": unit["locale"], "page": unit["page"], "url": unit.get("url"),
                "image": arc, "regions": occ.get("regions", []) if arc else [],
                "role": ctx.get("role"), "heading": ctx.get("heading"), "selector": occ.get("selector"),
                "findings": occ.get("findings", []),
            })
    for rows in strings.values():
        rows.sort(key=lambda r: (r["image"] is None, r["locale"] != source_locale, r["locale"], r["page"]))
    data = {"schema_version": SCREENS_SCHEMA_VERSION, "project": project,
            "source_locale": source_locale, "strings": dict(sorted(strings.items()))}
    return data, sorted(files.items())


_VIEWER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Where each string is used: __PROJECT__</title>
<style>
  body { font: 15px/1.45 system-ui, sans-serif; margin: 0; display: grid; grid-template-columns: 22rem 1fr; height: 100vh; }
  aside { border-right: 1px solid #ccc; overflow: auto; padding: 8px; }
  main { overflow: auto; padding: 12px; }
  input { width: 100%; box-sizing: border-box; padding: 6px; margin-bottom: 8px; }
  button { display: block; width: 100%; text-align: left; border: 0; background: none; padding: 4px 6px; cursor: pointer; font: inherit; }
  button:hover, button.on { background: #e8eefc; }
  figure { margin: 0 0 18px; }
  .wrap { position: relative; display: inline-block; max-width: 100%; border: 1px solid #ccc; line-height: 0; }
  .wrap img { max-width: 100%; display: block; }
  .box { position: absolute; border: 2px solid #1a56db; box-shadow: 0 0 0 1px #fff; }
  .box.bad { border-color: #c53030; }
  figcaption { color: #444; margin-top: 4px; }
  .bad-text { color: #c53030; }
</style></head><body>
<aside><input id="q" placeholder="Search keys" aria-label="Search keys"><div id="list"></div></aside>
<main id="view"><p>Pick a key on the left.</p></main>
<script id="data" type="application/json">__DATA__</script>
<script>
  const data = JSON.parse(document.getElementById("data").textContent);
  const list = document.getElementById("list"), view = document.getElementById("view");
  function show(label, btn) {
    document.querySelectorAll("#list button.on").forEach((b) => b.classList.remove("on"));
    btn.classList.add("on");
    view.replaceChildren(Object.assign(document.createElement("h2"), { textContent: label }));
    for (const row of data.strings[label]) {
      const fig = document.createElement("figure");
      const bad = (row.findings || []).length > 0;
      if (row.image) {
        const wrap = document.createElement("div"); wrap.className = "wrap";
        const img = document.createElement("img"); img.src = row.image; img.alt = row.page;
        wrap.appendChild(img);
        for (const r of row.regions) {
          const b = document.createElement("div"); b.className = "box" + (bad ? " bad" : "");
          Object.assign(b.style, { left: r.x * 100 + "%", top: r.y * 100 + "%", width: r.w * 100 + "%", height: r.h * 100 + "%" });
          wrap.appendChild(b);
        }
        fig.appendChild(wrap);
      }
      const cap = document.createElement("figcaption");
      cap.textContent = [row.locale, row.page, row.role, row.heading].filter(Boolean).join(" · ")
        + (row.image ? "" : " (no image kept)");
      if (bad) {
        const s = document.createElement("div"); s.className = "bad-text";
        s.textContent = row.findings.map((f) => f.kind + (f.px ? " " + f.px + "px" : "")).join(", ");
        cap.appendChild(s);
      }
      fig.appendChild(cap);
      view.appendChild(fig);
    }
  }
  function render(filter) {
    list.replaceChildren();
    for (const label of Object.keys(data.strings)) {
      if (filter && label.toLowerCase().indexOf(filter) < 0) continue;
      const b = document.createElement("button"); b.textContent = label;
      b.addEventListener("click", () => show(label, b));
      list.appendChild(b);
    }
  }
  document.getElementById("q").addEventListener("input", (e) => render(e.target.value.toLowerCase()));
  render("");
</script></body></html>
"""


def viewer_html(data: dict) -> str:
    """The offline viewer with *data* inlined (``</`` escaped so it cannot close the script)."""
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return _VIEWER.replace("__PROJECT__", html.escape(str(data.get("project") or ""))).replace("__DATA__", payload)
