/* llm-localizator localization mode (ADR-172). Served by `llm-localizator web` at /locmode.js and loaded by the
 * shipped runtime (i18n.js >= 1.1) on localhost when you press Ctrl+Shift+L or click the floating button.
 *
 * In the mode: hover outlines texts that have a catalogue key; click edits one in place (Enter saves, Esc
 * cancels, Tab saves and moves on) or, with "On the other screen", opens it in the web UI editor that follows the
 * app. Fixes the app does not serve yet are shown anyway and marked "waiting"; they turn "live" once it serves
 * them. Saving needs pairing once per tab ("Connect") and `[web] overlay_edit = true`.
 */
(function () {
  "use strict";
  if (window.LlmLocMode) return;
  var B = window.__LLM_TRANSLATOR__;
  if (!B) return;

  var API = String(B.api || "").replace(/\/+$/, "");
  var API_ORIGIN = (function () { try { return new URL(API).origin; } catch (e) { return ""; } })();
  var GRANT_KEY = "llm_locmode_grant:" + API;
  var TARGET_KEY = "llm_locmode_target";
  var STATUS_KEY = "llm_locmode_status";
  var FLAG = "llm_locmode";
  var UI_LOCALES = ["en", "pl", "de", "fr", "ar"];
  var KEY_ATTRS = ["data-i18n", "data-i18n-title", "data-i18n-placeholder", "data-i18n-aria-label",
    "data-i18n-alt", "data-llm-key"];
  var SELECTOR = KEY_ATTRS.map(function (a) { return "[" + a + "]"; }).join(",");

  var strings = {};
  var on = false;
  var toolbar = null;
  var banner = null;
  var editor = null;
  var hoverEl = null;
  var hoverTimer = null;
  var stream = null;
  var observer = null;
  var markTimer = null;
  var pending = {};   // key -> {value, state: "waiting" | "live"}
  var statuses = {};
  var repoDiff = 0;
  var refreshCommand = "";
  var paired = false;

  // ------------------------------------------------------------ basics

  function project() { return B.project ? B.project() : ""; }
  function locale() { return B.locale ? B.locale() : "en"; }
  function ns() { return B.flatNs || ""; }
  function ls(k, v) {
    try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; }
    return null;
  }
  function grant() { try { return sessionStorage.getItem(GRANT_KEY) || ""; } catch (e) { return ""; } }
  function setGrant(g) { try { sessionStorage.setItem(GRANT_KEY, g); } catch (e) { /* private mode */ } }
  function t(key, fallback, vars) {
    var text = strings[key] || fallback;
    Object.keys(vars || {}).forEach(function (k) { text = text.split("{" + k + "}").join(String(vars[k])); });
    return text;
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function target() { return ls(TARGET_KEY) === "screen" ? "screen" : "here"; }
  function ours(node) { return !!(node && node.closest && node.closest(".llm-lm-ui")); }
  function keyOf(node) {
    for (var i = 0; i < KEY_ATTRS.length; i++) {
      var v = node.getAttribute(KEY_ATTRS[i]);
      if (v) return { key: v, attr: KEY_ATTRS[i] };
    }
    return null;
  }
  function keyed(node) {
    if (!node || !node.closest || ours(node)) return null;
    var found = node.closest(SELECTOR);
    if (!found) return null;
    var k = keyOf(found);
    return k ? { el: found, key: k.key, attr: k.attr } : null;
  }
  function editorUrl(key) {
    return API + "/app/editor?project=" + encodeURIComponent(project()) + "&locale=" + encodeURIComponent(locale()) +
      "&key=" + encodeURIComponent(key);
  }

  // The web UI's own bridge is already signed in (B.trusted, B.headers); an app on another port pairs first.
  function authHeaders() {
    var h = {};
    if (grant()) h["X-LLM-Grant"] = grant();
    if (B.headers) { var extra = B.headers() || {}; Object.keys(extra).forEach(function (k) { h[k] = extra[k]; }); }
    return h;
  }

  function call(path, opts) {
    opts = opts || {};
    var headers = authHeaders();
    headers["Content-Type"] = "application/json";
    return fetch(API + path, {
      method: opts.method || "GET",
      headers: headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (r.status === 401 || r.status === 403) {
          if (/overlay_edit/.test(String(data.error || ""))) throw new Error(data.error);
          paired = false;
          renderToolbar();
          var err = new Error(t("lm_needs_connect", "Connect this page to llm-localizator first."));
          err.needsPair = true;
          throw err;
        }
        if (!r.ok || data.ok === false) {
          var found = (data.errors || []).map(function (x) { return x.message || x; }).join("; ");
          throw new Error(data.error || found || r.statusText);
        }
        return data;
      });
    });
  }

  // ------------------------------------------------------------ styles

  function injectStyle() {
    if (document.getElementById("llm-lm-style")) return;
    var css = [
      ".llm-lm-on [data-i18n], .llm-lm-on [data-i18n-title], .llm-lm-on [data-i18n-placeholder],",
      ".llm-lm-on [data-i18n-aria-label], .llm-lm-on [data-i18n-alt] { cursor: text !important; }",
      ".llm-lm-hover { outline: 2px solid #3d6b99 !important; outline-offset: 1px; }",
      ".llm-lm-waiting { box-shadow: inset 0 -3px 0 #d08a00 !important; }",
      ".llm-lm-live { box-shadow: inset 0 -3px 0 #2e8a46 !important; }",
      ".llm-lm-st-missing { outline: 2px dashed #b3261e !important; }",
      ".llm-lm-st-stale { outline: 2px dashed #d08a00 !important; }",
      ".llm-lm-st-machine, .llm-lm-st-agent { outline: 1px dotted #5980a6 !important; }",
      ".llm-lm-ui { font: 13px/1.4 system-ui, sans-serif; color: #1d1f20; z-index: 2147483647; }",
      ".llm-lm-ui button { font: inherit; border: 1px solid #9aa7b4; background: #fff; padding: 3px 9px;",
      "  cursor: pointer; border-radius: 3px; color: #1d1f20; }",
      ".llm-lm-ui button.is-on, .llm-lm-ui button.llm-lm-primary { background: #3d6b99; color: #fff;",
      "  border-color: #3d6b99; }",
      ".llm-lm-bar { position: fixed; left: 50%; transform: translateX(-50%); bottom: 12px; display: flex;",
      "  gap: 6px; align-items: center; flex-wrap: wrap; background: #fff; border: 1px solid #3d6b99;",
      "  padding: 6px 8px; box-shadow: 0 2px 10px rgba(0,0,0,.2); max-width: 96vw; border-radius: 4px; }",
      ".llm-lm-bar strong { margin-right: 4px; }",
      ".llm-lm-seg { display: inline-flex; } .llm-lm-seg button { border-radius: 0; }",
      ".llm-lm-banner { position: fixed; left: 50%; transform: translateX(-50%); bottom: 62px; max-width: 46rem;",
      "  background: #fff8e6; border: 1px solid #d08a00; padding: 8px 12px; box-shadow: 0 2px 8px rgba(0,0,0,.15); }",
      ".llm-lm-banner code { background: #f1e6c8; padding: 0 4px; }",
      ".llm-lm-editor { position: fixed; width: min(26rem, 94vw); background: #fff; border: 1px solid #3d6b99;",
      "  box-shadow: 0 4px 16px rgba(0,0,0,.25); padding: 10px; display: grid; gap: 6px; border-radius: 4px; }",
      ".llm-lm-editor textarea { width: 100%; box-sizing: border-box; min-height: 4.2em; font: inherit;",
      "  padding: 4px; }",
      ".llm-lm-key { font-family: ui-monospace, monospace; color: #3d6b99; word-break: break-all; }",
      ".llm-lm-src { color: #555; } .llm-lm-err { color: #b3261e; } .llm-lm-ok { color: #2e8a46; }",
      ".llm-lm-row { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }",
      ".llm-lm-row a { color: #3d6b99; } .llm-lm-hint { color: #666; font-size: 12px; }",
      ".llm-lm-list { position: fixed; left: 50%; transform: translateX(-50%); bottom: 62px; background: #fff;",
      "  border: 1px solid #3d6b99; max-height: 40vh; overflow: auto; padding: 8px 12px; min-width: 18rem; }",
      ".llm-lm-list li { margin: 2px 0; }",
      ".llm-locmode-button[data-state=on] { background: #3d6b99 !important; color: #fff !important; }",
      ".llm-locmode-button[data-state=offline] { border-color: #b3261e !important; color: #b3261e !important; }",
    ].join("\n");
    var style = el("style");
    style.id = "llm-lm-style";
    style.textContent = css;
    document.head.appendChild(style);
  }

  // ------------------------------------------------------------ toolbar

  function renderToolbar() {
    if (!on) return;
    if (!toolbar) {
      toolbar = el("div", "llm-lm-ui llm-lm-bar");
      toolbar.setAttribute("role", "toolbar");
      document.body.appendChild(toolbar);
    }
    toolbar.replaceChildren();
    toolbar.appendChild(el("strong", "", t("lm_title", "Localization mode")));
    toolbar.appendChild(el("span", "llm-lm-hint", locale()));
    var seg = el("span", "llm-lm-seg");
    [["here", t("lm_edit_here", "Edit here")], ["screen", t("lm_edit_screen", "On the other screen")]].forEach(
      function (pair) {
        var b = el("button", target() === pair[0] ? "is-on" : "", pair[1]);
        b.type = "button";
        b.title = pair[0] === "screen"
          ? t("lm_edit_screen_hint", "Clicks open the text in the llm-localizator editor with Follow the app on")
          : t("lm_edit_here_hint", "Clicks open a small editor next to the text");
        b.addEventListener("click", function () { ls(TARGET_KEY, pair[0]); closeEditor(); renderToolbar(); });
        seg.appendChild(b);
      });
    toolbar.appendChild(seg);
    var st = el("button", ls(STATUS_KEY) === "1" ? "is-on" : "", t("lm_show_status", "Show status"));
    st.type = "button";
    st.title = t("lm_show_status_hint", "Outline missing, outdated and machine-translated texts");
    st.addEventListener("click", function () {
      ls(STATUS_KEY, ls(STATUS_KEY) === "1" ? "0" : "1");
      loadStatus().then(markAll);
      renderToolbar();
    });
    toolbar.appendChild(st);
    var waiting = countWaiting();
    if (waiting) {
      var w = el("button", "", t("lm_waiting", "{n} waiting", { n: waiting }));
      w.type = "button";
      w.title = t("lm_waiting_hint", "Saved fixes the app does not serve yet");
      w.addEventListener("click", toggleList);
      toolbar.appendChild(w);
    }
    if (!paired) {
      var c = el("button", "llm-lm-primary", t("lm_connect", "Connect"));
      c.type = "button";
      c.title = t("lm_connect_hint", "Pair this page with llm-localizator once, so fixes can be saved");
      c.addEventListener("click", pair);
      toolbar.appendChild(c);
    }
    var web = el("a", "", t("lm_open_web", "Open web UI ↗"));
    web.href = API + "/app/editor?project=" + encodeURIComponent(project()) + "&locale=" + encodeURIComponent(locale());
    web.target = "llm-localizator";
    web.rel = "noopener";
    toolbar.appendChild(web);
    if (B.button) {
      var hide = el("button", "", t("lm_hide_button", "Hide button"));
      hide.type = "button";
      hide.title = t("lm_hide_button_hint", "Ctrl+Shift+L still turns the mode on");
      hide.addEventListener("click", function () { if (B.hideButton) B.hideButton(); B.button = null; renderToolbar(); });
      toolbar.appendChild(hide);
    }
    var x = el("button", "", t("lm_exit", "Exit"));
    x.type = "button";
    x.addEventListener("click", stop);
    toolbar.appendChild(x);
    updateButton();
  }

  function updateButton() {
    var b = B.button;
    if (!b) return;
    b.setAttribute("data-state", on ? "on" : "");
    var n = countWaiting();
    b.textContent = n ? "Aa · " + n : "Aa";
    b.title = on ? t("lm_button_on", "Localization mode is on — click to turn it off")
      : t("lm_button_off", "Localization mode (Ctrl+Shift+L)");
  }

  function renderBanner() {
    if (banner) { banner.remove(); banner = null; }
    if (!on || !repoDiff) return;
    banner = el("div", "llm-lm-ui llm-lm-banner");
    banner.setAttribute("role", "status");
    var msg = B.liveCatalog
      ? t("lm_banner_live", "This page shows the translations from the repository. The app itself serves an " +
        "older copy ({n} texts differ), so other people see your fixes after it is rebuilt or reloaded.",
      { n: repoDiff })
      : t("lm_banner", "Your fixes are saved and shown here, but this app serves an older copy of its " +
        "translations ({n} texts differ from the repository): an installed package, a build or a cache. Others " +
        "see the fixes after you rebuild or restart the app.", { n: repoDiff });
    banner.appendChild(el("div", "", msg));
    if (refreshCommand) {
      var row = el("div", "");
      row.appendChild(el("span", "", t("lm_banner_command", "To refresh it:") + " "));
      row.appendChild(el("code", "", refreshCommand));
      banner.appendChild(row);
    }
    var close = el("button", "", t("lm_dismiss", "OK"));
    close.type = "button";
    close.addEventListener("click", function () { banner.remove(); banner = null; });
    banner.appendChild(close);
    document.body.appendChild(banner);
  }

  var listEl = null;
  function toggleList() {
    if (listEl) { listEl.remove(); listEl = null; return; }
    listEl = el("div", "llm-lm-ui llm-lm-list");
    listEl.appendChild(el("strong", "", t("lm_waiting_title", "Saved, waiting for the app to serve them")));
    var ul = el("ul");
    Object.keys(pending).filter(function (k) { return pending[k].state === "waiting"; }).forEach(function (k) {
      var li = el("li");
      var a = el("a", "", k);
      a.href = editorUrl(k);
      a.target = "llm-localizator";
      li.appendChild(a);
      li.appendChild(el("span", "llm-lm-hint", " — " + pending[k].value));
      ul.appendChild(li);
    });
    listEl.appendChild(ul);
    document.body.appendChild(listEl);
  }

  function countWaiting() {
    return Object.keys(pending).filter(function (k) { return pending[k].state === "waiting"; }).length;
  }

  // ------------------------------------------------------------ marks

  function markAll() {
    if (!on) return;
    if (B.tag) B.tag();
    var showStatus = ls(STATUS_KEY) === "1";
    var nodes = document.querySelectorAll(SELECTOR);
    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i];
      if (ours(node)) continue;
      var k = keyOf(node);
      if (!k) continue;
      var p = pending[k.key];
      node.classList.toggle("llm-lm-waiting", !!(p && p.state === "waiting"));
      node.classList.toggle("llm-lm-live", !!(p && p.state === "live"));
      var s = showStatus ? statuses[k.key] : "";
      ["missing", "stale", "machine", "agent"].forEach(function (name) {
        node.classList.toggle("llm-lm-st-" + name, s === name);
      });
      if (p) node.title = p.state === "waiting"
        ? t("lm_mark_waiting", "Fix saved; waiting for the app to serve it")
        : t("lm_mark_live", "Fix is live in the app");
    }
  }
  function clearMarks() {
    var names = ["llm-lm-waiting", "llm-lm-live", "llm-lm-hover", "llm-lm-st-missing", "llm-lm-st-stale",
      "llm-lm-st-machine", "llm-lm-st-agent"];
    names.forEach(function (n) {
      var list = document.querySelectorAll("." + n);
      for (var i = 0; i < list.length; i++) list[i].classList.remove(n);
    });
  }
  function scheduleMarks() {
    clearTimeout(markTimer);
    markTimer = setTimeout(markAll, 250);
  }

  // ------------------------------------------------------------ server state

  function loadPending() {
    if (!paired) return Promise.resolve();
    var q = "?project=" + encodeURIComponent(project()) + "&locale=" + encodeURIComponent(locale());
    return Promise.all([call("/api/live/pending" + q), call("/api/live/catalog" + q)]).then(function (res) {
      var info = res[0];
      var repo = res[1].values || {};
      refreshCommand = info.refreshCommand || "";
      var servedNow = {};
      (info.pending || []).forEach(function (p) {
        if ((p.namespace || "") !== ns()) return;
        var appValue = B.served(p.key);
        if (appValue === p.value) {
          pending[p.key] = { value: p.value, state: "live" };
          servedNow[p.key] = appValue;
        } else {
          pending[p.key] = { value: p.value, state: "waiting" };
          B.applyTranslation({ key: p.key, value: p.value });
        }
      });
      if (Object.keys(servedNow).length) {
        call("/api/live/served", { method: "POST", body: { project: project(), locale: locale(),
          served: servedNow } }).catch(function () { /* next time */ });
      }
      var diff = 0;
      Object.keys(repo).forEach(function (label) {
        var key = ns() && label.indexOf(ns() + ".") === 0 ? label.slice(ns().length + 1) : label;
        var appValue = B.served(key);
        if (appValue != null && appValue !== repo[label]) diff++;
      });
      repoDiff = diff;
      if (B.liveCatalog) B.applyCatalog(repo);
      renderBanner();
      renderToolbar();
      markAll();
    }).catch(function (e) { if (!e.needsPair) console.warn("llm-localizator:", e.message); });
  }

  function loadStatus() {
    if (!paired || ls(STATUS_KEY) !== "1") return Promise.resolve();
    var q = "?project=" + encodeURIComponent(project()) + "&locale=" + encodeURIComponent(locale());
    return call("/api/live/status" + q).then(function (r) {
      statuses = {};
      Object.keys(r.statuses || {}).forEach(function (label) {
        var key = ns() && label.indexOf(ns() + ".") === 0 ? label.slice(ns().length + 1) : label;
        statuses[key] = r.statuses[label];
      });
    }).catch(function () { /* shown as unpaired */ });
  }

  function openStream() {
    if (stream || !paired) return;
    var ctl = new AbortController();
    stream = ctl;
    fetch(API + "/api/live/events?project=" + encodeURIComponent(project()), {
      headers: authHeaders(), signal: ctl.signal,
    }).then(function (r) {
      if (!r.ok || !r.body) throw new Error("events " + r.status);
      var reader = r.body.getReader();
      var dec = new TextDecoder();
      var buf = "";
      function pump() {
        return reader.read().then(function (res) {
          if (res.done) return;
          buf += dec.decode(res.value, { stream: true });
          var parts = buf.split("\n\n");
          buf = parts.pop();
          parts.forEach(function (chunk) {
            var line = chunk.split("\n").filter(function (l) { return l.indexOf("data: ") === 0; })[0];
            if (!line) return;
            try { onEvent(JSON.parse(line.slice(6))); } catch (e) { /* bad event */ }
          });
          return pump();
        });
      }
      return pump();
    }).catch(function () { /* closed or offline */ }).then(function () {
      if (stream === ctl) {
        stream = null;
        if (on) setTimeout(openStream, 3000);
      }
    });
  }

  function onEvent(ev) {
    if (ev.type === "saved" && ev.locale === locale() && (ev.namespace || "") === ns()) {
      var appValue = B.served(ev.key);
      pending[ev.key] = { value: ev.value, state: appValue === ev.value ? "live" : "waiting" };
      B.applyTranslation({ key: ev.key, value: ev.value });
      renderToolbar();
      scheduleMarks();
    } else if (ev.type === "focus" && ev.source === "web" && ev.key) {
      var node = document.querySelector('[data-i18n="' + cssEscape(ev.key) + '"], [data-llm-key="' +
        cssEscape(ev.key) + '"]');
      if (node) {
        node.scrollIntoView({ block: "center", behavior: "smooth" });
        node.classList.add("llm-lm-hover");
        setTimeout(function () { node.classList.remove("llm-lm-hover"); }, 1500);
      }
    }
  }
  function cssEscape(s) { return window.CSS && CSS.escape ? CSS.escape(s) : String(s).replace(/["\\]/g, "\\$&"); }

  function pair() {
    var url = API + "/overlay/pair?origin=" + encodeURIComponent(location.origin) +
      "&project=" + encodeURIComponent(project());
    window.open(url, "llm-localizator-pair", "width=520,height=380");
  }
  function onMessage(e) {
    if (e.origin !== API_ORIGIN || !e.data || e.data.type !== "llm-pair" || !e.data.grant) return;
    setGrant(e.data.grant);
    paired = true;
    renderToolbar();
    afterPaired();
  }
  function afterPaired() {
    openStream();
    loadStatus().then(loadPending);
  }

  // ------------------------------------------------------------ editor

  function closeEditor() {
    if (editor) { editor.remove(); editor = null; }
  }

  function openEditor(hit) {
    closeEditor();
    var key = hit.key;
    var box = el("div", "llm-lm-ui llm-lm-editor");
    box.setAttribute("role", "dialog");
    box.appendChild(el("div", "llm-lm-key", key));
    var src = B.sourceText(key);
    box.appendChild(el("div", "llm-lm-src", (B.source || "en") + ": " + (src == null ? "?" : src)));
    var isSource = locale() === B.source;
    var area = el("textarea");
    area.value = B.current(key) != null ? B.current(key) : "";
    area.setAttribute("aria-label", t("lm_translation", "Translation") + " (" + locale() + ")");
    box.appendChild(area);
    var info = el("div", "llm-lm-hint");
    var p = pending[key];
    var status = statuses[key];
    info.textContent = isSource
      ? t("lm_source_edit", "Source text. After a change, its translations are marked outdated for review. " +
        "Keep the {placeholders} as they are.")
      : [p ? (p.state === "waiting" ? t("lm_mark_waiting", "Fix saved; waiting for the app to serve it")
        : t("lm_mark_live", "Fix is live in the app")) : "", status ? t("lm_status", "Status: {s}", { s: status }) : ""]
        .filter(Boolean).join(" · ");
    box.appendChild(info);
    var msg = el("div", "llm-lm-err");
    msg.setAttribute("role", "status");
    box.appendChild(msg);
    var row = el("div", "llm-lm-row");
    var save = el("button", "llm-lm-primary", t("lm_save", "Save"));
    save.type = "button";
    var cancel = el("button", "", t("lm_cancel", "Cancel"));
    cancel.type = "button";
    var more = el("a", "", t("lm_advanced", "Advanced editing ↗"));
    more.href = editorUrl(key);
    more.target = "llm-localizator";
    more.rel = "noopener";
    row.appendChild(save);
    row.appendChild(cancel);
    row.appendChild(more);
    box.appendChild(row);
    box.appendChild(el("div", "llm-lm-hint", t("lm_keys_hint", "Enter saves · Shift+Enter new line · Esc cancels · " +
      "Tab saves and goes to the next text")));
    document.body.appendChild(box);
    editor = box;
    place(box, hit.el);
    area.focus();
    area.select();

    var original = area.value;
    var validateTimer = null;
    function validate() {
      if (!paired || isSource) return;
      call("/api/validate-key", { method: "POST", body: { project: project(), locale: locale(), namespace: ns(),
        key: key, value: area.value } }).then(function () {
        msg.className = "llm-lm-ok";
        msg.textContent = "";
      }).catch(function (e) {
        msg.className = "llm-lm-err";
        msg.textContent = e.message;
      });
    }
    area.addEventListener("input", function () {
      clearTimeout(validateTimer);
      validateTimer = setTimeout(validate, 400);
    });
    function doSave() {
      if (area.value === original) return Promise.resolve(true);
      if (!paired) {
        msg.className = "llm-lm-err";
        msg.textContent = t("lm_needs_connect", "Connect this page to llm-localizator first.");
        pair();
        return Promise.resolve(false);
      }
      save.disabled = true;
      return call(isSource ? "/api/live/save-source" : "/api/save", { method: "POST", body: {
        project: project(), locale: locale(), namespace: ns(),
        key: key, value: area.value } }).then(function () {
        B.applyTranslation({ key: key, value: area.value });
        var appValue = B.served(key);
        pending[key] = { value: area.value, state: appValue === area.value ? "live" : "waiting" };
        renderToolbar();
        markAll();
        return true;
      }).catch(function (e) {
        save.disabled = false;
        msg.className = "llm-lm-err";
        msg.textContent = e.message;
        return false;
      });
    }
    save.addEventListener("click", function () { doSave().then(function (ok) { if (ok) closeEditor(); }); });
    cancel.addEventListener("click", closeEditor);
    area.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); closeEditor(); }
      else if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        doSave().then(function (ok) { if (ok) closeEditor(); });
      } else if (e.key === "Tab") {
        e.preventDefault();
        doSave().then(function (ok) { if (ok) openNext(hit.el, e.shiftKey ? -1 : 1); });
      }
    });
  }

  function place(box, anchor) {
    var r = anchor.getBoundingClientRect();
    var w = box.offsetWidth;
    var h = box.offsetHeight;
    var top = r.bottom + 6;
    if (top + h > window.innerHeight - 8) top = Math.max(8, r.top - h - 6);
    var left = Math.min(Math.max(8, r.left), window.innerWidth - w - 8);
    box.style.top = top + "px";
    box.style.left = left + "px";
  }

  function openNext(from, step) {
    var list = Array.prototype.filter.call(document.querySelectorAll(SELECTOR), function (n) {
      return !ours(n) && n.offsetParent !== null;
    });
    var i = list.indexOf(from);
    var next = list[(i + step + list.length) % list.length];
    if (!next || next === from) { closeEditor(); return; }
    next.scrollIntoView({ block: "nearest" });
    var hit = keyed(next);
    if (hit) openEditor(hit);
  }

  // ------------------------------------------------------------ input

  function focusRemote(hit, kind) {
    if (!paired) { pair(); return; }
    call("/api/live/focus", { method: "POST", body: { project: project(), locale: locale(), namespace: ns(),
      key: hit.key, kind: kind, source: "app", page: location.pathname } }).then(function (r) {
      if (kind === "click" && !r.listeners) {
        showToast(t("lm_no_listener", "No llm-localizator editor follows this app. Open the web UI and turn on " +
          "Follow the app."));
      }
    }).catch(function (e) { showToast(e.message); });
  }

  var toastEl = null;
  function showToast(text) {
    if (toastEl) toastEl.remove();
    toastEl = el("div", "llm-lm-ui llm-lm-banner", text);
    document.body.appendChild(toastEl);
    var mine = toastEl;
    setTimeout(function () { if (toastEl === mine) { toastEl.remove(); toastEl = null; } }, 4000);
  }

  function onOver(e) {
    var hit = keyed(e.target);
    var node = hit ? hit.el : null;
    if (node === hoverEl) return;
    if (hoverEl) hoverEl.classList.remove("llm-lm-hover");
    hoverEl = node;
    if (node) node.classList.add("llm-lm-hover");
    clearTimeout(hoverTimer);
    if (hit && target() === "screen" && paired) {
      hoverTimer = setTimeout(function () { focusRemote(hit, "hover"); }, 350);
    }
  }
  function onClick(e) {
    if (ours(e.target)) return;
    var hit = keyed(e.target);
    if (!hit) return;
    e.preventDefault();
    e.stopPropagation();
    if (target() === "screen") focusRemote(hit, "click");
    else openEditor(hit);
  }
  function swallow(e) {
    if (ours(e.target)) return;
    if (keyed(e.target)) { e.preventDefault(); e.stopPropagation(); }
  }
  function onKey(e) {
    if (e.key === "Escape" && editor) closeEditor();
  }

  // ------------------------------------------------------------ on / off

  function start() {
    if (on) return;
    on = true;
    try { localStorage.setItem(FLAG, "1"); } catch (e) { /* blocked */ }
    paired = !!grant() || !!B.trusted;
    injectStyle();
    document.documentElement.classList.add("llm-lm-on");
    document.addEventListener("mouseover", onOver, true);
    document.addEventListener("click", onClick, true);
    document.addEventListener("mousedown", swallow, true);
    document.addEventListener("submit", swallow, true);
    document.addEventListener("keydown", onKey, true);
    window.addEventListener("message", onMessage);
    observer = new MutationObserver(function (records) {
      for (var i = 0; i < records.length; i++) if (!ours(records[i].target)) { scheduleMarks(); return; }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    var lang = String(locale()).split(/[-_]/)[0];
    var uiLang = UI_LOCALES.indexOf(lang) >= 0 ? lang : "en";
    fetch(API + "/locales/" + uiLang + ".json").then(function (r) { return r.ok ? r.json() : {}; })
      .catch(function () { return {}; })
      .then(function (data) { strings = data || {}; renderToolbar(); });
    renderToolbar();
    if (paired) afterPaired();
  }

  function stop() {
    if (!on) return;
    on = false;
    try { localStorage.setItem(FLAG, "0"); } catch (e) { /* blocked */ }
    document.documentElement.classList.remove("llm-lm-on");
    document.removeEventListener("mouseover", onOver, true);
    document.removeEventListener("click", onClick, true);
    document.removeEventListener("mousedown", swallow, true);
    document.removeEventListener("submit", swallow, true);
    document.removeEventListener("keydown", onKey, true);
    window.removeEventListener("message", onMessage);
    if (observer) { observer.disconnect(); observer = null; }
    if (stream) { stream.abort(); stream = null; }
    closeEditor();
    [toolbar, banner, listEl, toastEl].forEach(function (n) { if (n) n.remove(); });
    toolbar = banner = listEl = toastEl = null;
    clearMarks();
    hoverEl = null;
    updateButton();
  }

  window.LlmLocMode = {
    start: start,
    stop: stop,
    toggle: function () { if (on) stop(); else start(); },
    get active() { return on; },
    get paired() { return paired; },
    pending: function () { return JSON.parse(JSON.stringify(pending)); },
  };
})();
