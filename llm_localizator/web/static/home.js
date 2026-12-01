/* Home (ADR-165): two cards under the agent inbox, per the Home design artboard.
 *
 * Languages: one progress bar per target locale from /api/overview-stats.
 * How this project is localized: the guide steps (POST /api/ops/guide) as a checklist
 * with the current one marked, plus "Copy instructions for your agent".
 * The summary numbers and "Needs attention" follow below (dashboard.js). */
(function () {
  "use strict";

  function uiT(key, fallback) {
    return (window.uiT || function (k, f) { return f != null ? f : k; })(key, fallback);
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function project() {
    return (window.LLMApi && LLMApi.project) ? LLMApi.project() : "";
  }

  function href(path) {
    // Keep ?query and #hash out of the locale prefixing.
    var cut = path.search(/[?#]/);
    var base = cut < 0 ? path : path.slice(0, cut);
    var tail = cut < 0 ? "" : path.slice(cut);
    if (window.uiLocale && window.uiLocale.withLocale) {
      base = window.uiLocale.withLocale(base, window.uiLocale.current || "en");
    }
    return base + tail;
  }

  function localeName(code) {
    try {
      var lang = (window.uiLocale && window.uiLocale.current) || "en";
      var names = new Intl.DisplayNames([lang], { type: "language" });
      return names.of(code) || code;
    } catch (e) { return code; }
  }

  function languagesCard(stats) {
    var card = el("section", "home-card");
    card.appendChild(el("h2", "", uiT("home_languages", "Languages")));
    var rows = (stats && stats.locales) || [];
    if (!rows.length) {
      card.appendChild(el("p", "page-sub", uiT("home_no_locales", "No target languages yet. Add one in Settings.")));
      return card;
    }
    rows.forEach(function (row) {
      var pct = Math.max(0, Math.min(100, Number(row.coverage) || 0));
      var line = el("a", "home-lang");
      line.href = href("/app/editor") + "?locale=" + encodeURIComponent(row.locale);
      line.appendChild(el("span", "home-lang-name", localeName(row.locale)));
      var track = el("span", "home-lang-track");
      var fill = el("span", "home-lang-fill" + (pct >= 100 ? " is-done" : ""));
      fill.style.width = pct + "%";
      track.appendChild(fill);
      line.appendChild(track);
      var label = Math.round(pct) + "%";
      if (row.frozen) label += " · " + uiT("home_frozen", "frozen");
      else if (row.stale) label += " · " + uiT("home_stale", "{n} outdated").replace("{n}", String(row.stale));
      else if (row.missing) label += " · " + uiT("home_missing", "{n} missing").replace("{n}", String(row.missing));
      line.appendChild(el("span", "home-lang-label", label));
      card.appendChild(line);
    });
    return card;
  }

  function stepsCard(guide) {
    var card = el("section", "home-card");
    card.appendChild(el("h2", "", uiT("home_how", "How this project is localized")));
    var steps = (guide && guide.steps) || [];
    var list = el("ol", "home-steps");
    steps.forEach(function (step) {
      var done = step.status === "done";
      var now = step.id === guide.next;
      var li = el("li", "home-step is-" + (done ? "done" : "todo"));
      if (now) li.classList.add("is-now");
      var title = uiT("guide_" + step.id, step.title || step.id);
      // Only steps with a page of their own are links; the rest are plain text.
      if (step.web && !done) {
        var link = el("a", "", title);
        link.href = href(step.web);
        if (step.web.indexOf("/app#") === 0) {
          // Same page (the agent inbox): scroll instead of reloading.
          link.addEventListener("click", function (e) {
            var target = document.getElementById(step.web.split("#")[1]);
            if (target) { e.preventDefault(); target.scrollIntoView({ behavior: "smooth" }); }
          });
        }
        li.appendChild(link);
      } else {
        li.appendChild(el("span", "", title));
      }
      if (done) li.appendChild(el("span", "home-step-mark", " ✓"));
      if (now) {
        li.appendChild(el("span", "home-step-now", uiT("home_now", "now")));
        if (step.web) {
          var go = el("a", "btn btn-primary home-step-go", uiT("home_do_step", "Do this step →"));
          go.href = href(step.web);
          li.appendChild(go);
        }
      }
      list.appendChild(li);
    });
    if (steps.length) card.appendChild(list);
    var prompt = uiT("agent_prompt_local",
      "llm-localizator is already installed for this project. Run llm-localizator help agent and follow that guide, then run llm-localizator guide and tell me the next step.");
    var copy = el("button", "btn", uiT("help_panel_copy", "Copy instructions for your agent"));
    copy.type = "button";
    copy.addEventListener("click", function () {
      var done = function () { copy.textContent = uiT("help_panel_copied", "Copied"); };
      if (navigator.clipboard) navigator.clipboard.writeText(prompt).then(done, done);
    });
    card.appendChild(copy);
    return card;
  }

  function load() {
    var grid = document.getElementById("home-grid");
    if (!grid || !window.LLMApi) return;
    var proj = project();
    // Each card paints when its own data arrives: the guide can take seconds on a big project
    // and must not hold back the language bars.
    var langSlot = el("section", "home-card");
    langSlot.appendChild(el("h2", "", uiT("home_languages", "Languages")));
    langSlot.appendChild(el("p", "empty-state", uiT("usage_loading", "Loading…")));
    var stepSlot = el("section", "home-card");
    stepSlot.appendChild(el("h2", "", uiT("home_how", "How this project is localized")));
    stepSlot.appendChild(el("p", "empty-state", uiT("usage_loading", "Loading…")));
    grid.replaceChildren(langSlot, stepSlot);
    grid.hidden = false;
    LLMApi.apiGet("/api/overview-stats", { project: proj }).catch(function () { return null; })
      .then(function (stats) { langSlot.replaceWith(langSlot = languagesCard(stats)); });
    LLMApi.apiPost("/api/ops/guide", { project: proj, skip_provider: true, skip_validate: true })
      .then(function (res) { return res && res.data; }).catch(function () { return null; })
      .then(function (guide) { stepSlot.replaceWith(stepSlot = stepsCard(guide || {})); });
  }

  function start() {
    if (window.LLMApi && LLMApi.onProjectReady) LLMApi.onProjectReady(load);
    else load();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
