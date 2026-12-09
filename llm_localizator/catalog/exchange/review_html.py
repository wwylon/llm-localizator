"""``export --format review-html``: one self-contained page a reviewer edits offline (GEN-11 P26, ADR-177).

The page holds the rows as JSON, shows source, note and current translation, and lets the
reviewer edit the translations. "Download review file" saves a normal handoff JSON with only
the changed rows, which ``llm-localizator import`` (or the web Import) merges with the usual
validation. No server, no network, no script from outside the file.
"""

from __future__ import annotations

import json

from ...projects import ProjectConfig

__all__ = ["review_html_text"]

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>Translation review</title>
<style>
body{font:15px/1.45 system-ui,sans-serif;margin:0;color:#1c1d21;background:#f6f6f7}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:12px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
h1{font-size:17px;margin:0}
main{padding:16px 20px;max-width:1100px}
.row{background:#fff;border:1px solid #e2e2e5;border-radius:6px;padding:12px 14px;margin:0 0 10px}
.key{font:12px ui-monospace,monospace;color:#666}
.src{margin:4px 0 8px;white-space:pre-wrap}
.note{font-size:13px;color:#555;margin:0 0 8px}
label{display:block;font-size:12px;color:#666;margin-top:6px}
textarea{width:100%;box-sizing:border-box;font:inherit;min-height:2.4em;padding:6px;border:1px solid #ccc;border-radius:4px}
textarea.changed{border-color:#3a7d44;background:#f3faf4}
button{font:inherit;padding:6px 14px;border-radius:4px;border:1px solid #3a7d44;background:#3a7d44;color:#fff;cursor:pointer}
input[type=search]{font:inherit;padding:5px 8px;min-width:220px}
#count{color:#555}
</style></head><body>
<header><h1>Translation review</h1><input type="search" id="filter" placeholder="Filter keys or text">
<span id="count"></span><button id="save" type="button">Download review file</button></header>
<main id="rows"></main>
<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
  var data = JSON.parse(document.getElementById("data").textContent);
  var edits = {};
  var main = document.getElementById("rows");
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function id(row) { return row.namespace + "\\u0000" + row.key; }
  function paintCount() {
    var n = 0;
    Object.keys(edits).forEach(function (k) { n += Object.keys(edits[k]).length; });
    document.getElementById("count").textContent = n + " change(s)";
  }
  data.rows.forEach(function (row) {
    var box = el("section", "row");
    box.dataset.search = (row.namespace + " " + row.key + " " + row.source + " " +
      data.locales.map(function (l) { return row.targets[l] || ""; }).join(" ")).toLowerCase();
    box.appendChild(el("div", "key", (row.namespace ? row.namespace + "." : "") + row.key));
    box.appendChild(el("div", "src", row.source));
    if (row.note) box.appendChild(el("p", "note", row.note));
    data.locales.forEach(function (loc) {
      var start = row.targets[loc] || "";
      box.appendChild(el("label", null, loc));
      var area = el("textarea");
      area.value = start;
      area.setAttribute("aria-label", row.key + " " + loc);
      area.addEventListener("input", function () {
        var k = id(row);
        edits[k] = edits[k] || {};
        if (area.value === start) delete edits[k][loc]; else edits[k][loc] = area.value;
        area.classList.toggle("changed", area.value !== start);
        paintCount();
      });
      box.appendChild(area);
    });
    main.appendChild(box);
  });
  document.getElementById("filter").addEventListener("input", function (e) {
    var q = e.target.value.toLowerCase();
    Array.prototype.forEach.call(main.children, function (box) {
      box.hidden = q && box.dataset.search.indexOf(q) < 0;
    });
  });
  document.getElementById("save").addEventListener("click", function () {
    var rows = data.rows.filter(function (row) {
      return edits[id(row)] && Object.keys(edits[id(row)]).length;
    }).map(function (row) {
      return { namespace: row.namespace, key: row.key, source: row.source, targets: edits[id(row)] };
    });
    var out = { format: "llm-localizator-handoff", version: 1, source_locale: data.source_locale,
      locales: data.locales, rows: rows };
    var blob = new Blob([JSON.stringify(out, null, 2) + "\\n"], { type: "application/json" });
    var a = el("a");
    a.href = URL.createObjectURL(blob);
    a.download = "review-" + data.locales.join("-") + ".json";
    document.body.appendChild(a);
    a.click();
    a.remove();
  });
  paintCount();
})();
</script></body></html>
"""


def review_html_text(cfg: ProjectConfig, locales: list[str], rows: list[dict]) -> str:
    payload = {
        "source_locale": cfg.source_locale,
        "locales": list(locales),
        "rows": [
            {
                "namespace": row["namespace"],
                "key": row["key"],
                "source": row["source"],
                "note": row.get("note") or "",
                "targets": {loc: row["targets"].get(loc, "") for loc in locales},
            }
            for row in rows
        ],
    }
    # "<" as \\u003c: no "</script>" or "<!--" can end the data block early
    blob = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    blob = blob.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return _PAGE.replace("__DATA__", blob)
