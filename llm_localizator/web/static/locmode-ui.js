/* Localization mode on the llm-localizator web UI itself (ADR-172).
 *
 * The same mode as in a consumer app (Ctrl+Shift+L, /locmode.js), with this page as the "app": the bridge
 * reads the UI catalogue from ui-locale.js, saves into the project that owns llm_localizator/web/locales
 * (GET /api/live/ui-project), and needs no pairing because the page is already signed in.
 *
 * Most UI texts are built in JavaScript with uiT(), not marked with data-i18n. While the mode is on, tag()
 * marks elements whose whole text equals one catalogue value with data-llm-key, so they can be clicked too.
 * Texts with {placeholders} filled in, or parts of a longer sentence, are not found this way: open them from
 * the editor instead.
 */
(function () {
  "use strict";
  if (window.__LLM_TRANSLATOR__ || !window.uiLocale) return;
  var host = location.hostname;
  if (host !== "localhost" && host !== "127.0.0.1" && host !== "[::1]") return;

  var FLAG = "llm_locmode";
  var USED = "llm_locmode_used";
  var POS = "llm_locmode_pos";
  var HIDDEN = "llm_locmode_button_hidden";
  var SKIP = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, INPUT: 1, SELECT: 1, OPTION: 1, CODE: 1, PRE: 1, KBD: 1 };
  var loc = window.uiLocale;
  var served = null;
  var projectName = null;
  var loading = false;
  var button = null;

  function ls(k, v) {
    try {
      if (v === undefined) return localStorage.getItem(k);
      if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v);
    } catch (e) { /* blocked */ }
    return null;
  }
  function t(key, fallback) { return window.uiT ? window.uiT(key, fallback) : fallback; }
  function headers() { return window.__LLM_TOKEN ? { "X-LLM-Token": window.__LLM_TOKEN } : {}; }
  function snapshot() { if (!served) served = Object.assign({}, loc.dict()); }
  function hasKeyAttr(node) {
    return node.hasAttribute("data-i18n") || node.hasAttribute("data-i18n-title") ||
      node.hasAttribute("data-i18n-placeholder") || node.hasAttribute("data-i18n-aria-label");
  }

  function tag() {
    var dict = loc.dict();
    var byText = {};
    Object.keys(dict).forEach(function (key) {
      var v = dict[key];
      if (typeof v !== "string") return;
      v = v.trim();
      if (v.length < 2 || byText[v]) return;
      byText[v] = key;
    });
    var all = document.body.getElementsByTagName("*");
    for (var i = 0; i < all.length; i++) {
      var node = all[i];
      if (SKIP[node.tagName] || node.childElementCount || hasKeyAttr(node)) continue;
      if (node.closest(".llm-lm-ui")) continue;
      var key = byText[(node.textContent || "").trim()];
      if (key) node.setAttribute("data-llm-key", key);
      else if (node.hasAttribute("data-llm-key") && dict[node.getAttribute("data-llm-key")] == null) {
        node.removeAttribute("data-llm-key");
      }
    }
  }

  function applyOne(key, value) {
    loc.override(key, value);
    document.querySelectorAll("[data-llm-key]").forEach(function (node) {
      if (node.getAttribute("data-llm-key") === key && !node.childElementCount) node.textContent = value;
    });
  }

  window.__LLM_TRANSLATOR__ = {
    locale: function () { return loc.current; },
    catalogLocale: function () { return loc.current; },
    project: function () { return projectName || ""; },
    api: location.origin,
    flatNs: "",
    source: "en",
    liveCatalog: false,
    trusted: true,
    headers: headers,
    served: function (key) { snapshot(); return Object.prototype.hasOwnProperty.call(served, key) ? served[key] : null; },
    current: function (key) { return loc.dict()[key]; },
    sourceText: function (key) { return loc.dict("en")[key]; },
    applyTranslation: function (e) { if (e && e.key) applyOne(e.key, e.value); },
    applyCatalog: function (values) { Object.keys(values || {}).forEach(function (k) { applyOne(k, values[k]); }); },
    whenReady: function () { return loc.whenReady(); },
    tag: tag,
    button: null,
    hideButton: function () { ls(HIDDEN, "1"); if (button) button.remove(); button = null; },
    showButton: function () { ls(HIDDEN, null); },
  };

  function toast(text) {
    var n = document.createElement("div");
    n.className = "llm-lm-ui llm-lm-banner";
    n.setAttribute("role", "status");
    n.textContent = text;
    n.style.cssText = "position:fixed;left:50%;transform:translateX(-50%);top:12px;z-index:2147483647;" +
      "max-width:min(40rem,94vw);background:#fff8e6;border:1px solid #c98a00;color:#3a2a00;padding:8px 12px;" +
      "border-radius:6px;font:14px system-ui,sans-serif;box-shadow:0 2px 8px rgba(0,0,0,.2)";
    document.body.appendChild(n);
    setTimeout(function () { n.remove(); }, 7000);
  }

  function findProject() {
    if (projectName) return Promise.resolve(projectName);
    return fetch("/api/live/ui-project", { headers: headers(), credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : {}; })
      .catch(function () { return {}; })
      .then(function (data) { projectName = data.project || null; return projectName; });
  }

  function start() {
    if (window.LlmLocMode) { window.LlmLocMode.start(); return; }
    if (loading) return;
    loading = true;
    findProject().then(function (name) {
      if (!name) {
        loading = false;
        ls(FLAG, "0");
        toast(t("lm_ui_no_project", "This web UI's own texts are not one of the projects here. Start " +
          "llm-localizator web from the llm-localizator checkout (its .llm-localize.toml) to fix them in place."));
        return;
      }
      snapshot();
      var s = document.createElement("script");
      s.src = "/locmode.js";
      s.onload = function () { if (window.LlmLocMode) window.LlmLocMode.start(); };
      s.onerror = function () { loading = false; };
      document.head.appendChild(s);
    });
  }

  function toggle() {
    ls(USED, "1");
    if (window.LlmLocMode) { window.LlmLocMode.toggle(); return; }
    ls(FLAG, "1");
    if (!button && ls(HIDDEN) !== "1") addButton();
    start();
  }

  function addButton() {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "llm-locmode-button";
    b.textContent = "Aa";
    b.title = t("lm_button_off", "Localization mode (Ctrl+Shift+L)");
    b.setAttribute("aria-label", b.title);
    b.style.cssText = "position:fixed;z-index:2147483646;right:16px;bottom:16px;min-width:40px;height:40px;" +
      "border-radius:20px;border:1px solid #3d6b99;background:#fff;color:#3d6b99;font:600 14px system-ui,sans-serif;" +
      "box-shadow:0 2px 8px rgba(0,0,0,.2);cursor:pointer;padding:0 10px;touch-action:none";
    try {
      var pos = JSON.parse(ls(POS) || "null");
      if (pos && typeof pos.right === "number") { b.style.right = pos.right + "px"; b.style.bottom = pos.bottom + "px"; }
    } catch (e) { /* bad json */ }
    var drag = null;
    b.addEventListener("pointerdown", function (e) {
      drag = { x: e.clientX, y: e.clientY, right: parseInt(b.style.right, 10), bottom: parseInt(b.style.bottom, 10),
        moved: false };
      try { b.setPointerCapture(e.pointerId); } catch (err) { /* old browsers */ }
    });
    b.addEventListener("pointermove", function (e) {
      if (!drag) return;
      var dx = e.clientX - drag.x;
      var dy = e.clientY - drag.y;
      if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 5) return;
      drag.moved = true;
      b.style.right = Math.max(0, drag.right - dx) + "px";
      b.style.bottom = Math.max(0, drag.bottom - dy) + "px";
    });
    b.addEventListener("pointerup", function () {
      if (drag && drag.moved) {
        ls(POS, JSON.stringify({ right: parseInt(b.style.right, 10), bottom: parseInt(b.style.bottom, 10) }));
        b.setAttribute("data-dragged", "1");
      }
      drag = null;
    });
    b.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (b.getAttribute("data-dragged") === "1") { b.removeAttribute("data-dragged"); return; }
      toggle();
    });
    document.body.appendChild(b);
    button = b;
    window.__LLM_TRANSLATOR__.button = b;
  }

  document.addEventListener("keydown", function (e) {
    if (!e.key || e.key.toLowerCase() !== "l" || !(e.ctrlKey || e.metaKey) || !e.shiftKey || e.altKey) return;
    e.preventDefault();
    toggle();
  }, true);

  function boot() {
    // The button appears once the mode has been used here, so it never surprises anyone (Ctrl+Shift+L first).
    if (ls(USED) === "1" && ls(HIDDEN) !== "1") addButton();
    if (ls(FLAG) === "1") loc.whenReady().then(start);
  }
  if (document.body) boot(); else document.addEventListener("DOMContentLoaded", boot);
})();
