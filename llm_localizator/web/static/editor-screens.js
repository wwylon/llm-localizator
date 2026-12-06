/* Editor: Captured screenshots and screenshot links. Loaded after editor-state.js, before editor.js. */
(function (root) {
  var ED = root.LLMEditorParts;
  function action() { return ED.action.apply(this, arguments); }
  function authHeaders() { return ED.authHeaders.apply(this, arguments); }
  function el() { return ED.el.apply(this, arguments); }
  function params() { return ED.params.apply(this, arguments); }
  function post() { return ED.post.apply(this, arguments); }
  function showError() { return ED.showError.apply(this, arguments); }
  var state = ED.state;
  function uiT() { return ED.uiT.apply(this, arguments); }

  ED.renderScreenshotLinks = renderScreenshotLinks;

  function loadShot(img, query) {
    (window.LLMApi && LLMApi.apiBlob
      ? LLMApi.apiBlob("/api/screenshot", Object.assign({ project: state.project }, query))
      : fetch("/api/screenshot?" + params(query), { headers: authHeaders() })
          .then(function (r) { return r.ok ? r.blob() : null; })
    ).then(function (blob) { if (blob) img.src = URL.createObjectURL(blob); })
      .catch(function () {});
  }

  function shotBox(region, cls) {
    var mark = el("div", "shot-region" + (cls ? " " + cls : ""));
    mark.style.left = region.x * 100 + "%";
    mark.style.top = region.y * 100 + "%";
    mark.style.width = region.w * 100 + "%";
    mark.style.height = region.h * 100 + "%";
    return mark;
  }

  var SHOT_STALE = {
    english_changed: ["shots_stale_en", "English changed since this screenshot"],
    text_changed: ["shots_stale_text", "The translation changed since this screenshot"],
  };

  // ADR-170: where this string is used, found by the screenshot capture (English + this locale).
  function renderCapturedScreens(box, row) {
    var query = params({ namespace: row.namespace || "", key: row.key, locale: state.locale });
    var get = window.LLMApi && LLMApi.apiGet
      ? LLMApi.apiGet("/api/screens", { project: state.project, namespace: row.namespace || "",
          key: row.key, locale: state.locale })
      : fetch("/api/screens?" + query, { headers: authHeaders() }).then(function (r) { return r.json(); });
    return get.then(function (res) {
      var screens = (res && res.screens) || [];
      if (!screens.length) return;
      var label = row.namespace ? row.namespace + "." + row.key : row.key;
      var head = el("div", "shot-lightbox-bar");
      head.appendChild(el("h4", "", uiT("shots_where", "Where this text is used")));
      var every = el("a", "shot-all", uiT("shots_all_of_text", "All screenshots of this text ↗"));
      every.href = "/app/screens?" + params({ project: state.project || "", locale: state.locale, key: label });
      head.appendChild(every);
      box.appendChild(head);
      // Current language first, then English; every screenshot goes to the lightbox, two per language here.
      var withImage = screens.filter(function (s) { return s.image; }).sort(function (a, b) {
        return (a.locale === state.locale ? 0 : 1) - (b.locale === state.locale ? 0 : 1);
      });
      var grid = el("div", "shot-grid");
      var shown = {};
      var also = [];
      screens.forEach(function (shot) {
        if (!shot.image && also.indexOf(shot.page) < 0) also.push(shot.page);
      });
      withImage.forEach(function (shot, index) {
        var slot = shot.locale;
        if ((shown[slot] || 0) >= 2) {
          if (also.indexOf(shot.title || shot.page) < 0) also.push(shot.title || shot.page);
          return;
        }
        shown[slot] = (shown[slot] || 0) + 1;
        var item = el("figure", "shot-link");
        var wrap = shotFigure(shot);
        wrap.title = uiT("shots_enlarge", "Click to enlarge");
        wrap.setAttribute("role", "button");
        wrap.tabIndex = 0;
        wrap.addEventListener("click", function () { openShotLightbox(withImage, index, label); });
        wrap.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); openShotLightbox(withImage, index, label); }
        });
        item.appendChild(wrap);
        item.appendChild(el("figcaption", "hint", shotCaption(shot)));
        var tools = el("div", "shot-tools");
        var open = el("a", "shot-all", uiT("shots_open_screens", "Open in Screenshots ↗"));
        open.href = screensHref(shot, label);
        tools.appendChild(open);
        tools.appendChild(action(uiT("screens_regenerate", "Regenerate"), function (ev) {
          var btn = ev && ev.currentTarget;
          if (btn) btn.disabled = true;
          var locales = [shot.locale];
          if (res.source && res.source !== shot.locale) locales.unshift(res.source);
          post("/api/ops/capture-screens", { action: "start", mode: "all", pages: [shot.page], locales: locales,
            queue: true }).then(function (out) {
            var note = el("p", out && out.ok === false ? "search-error" : "hint",
              (out && (out.summary || out.error)) || "");
            tools.appendChild(note);
          }).catch(showError);
        }));
        item.appendChild(tools);
        var badges = el("div", "shot-badges");
        (shot.stale || []).forEach(function (reason) {
          var text = SHOT_STALE[reason] || [reason, reason];
          badges.appendChild(el("span", "pill pill-stale", uiT(text[0], text[1])));
        });
        (shot.findings || []).forEach(function (f) {
          badges.appendChild(el("span", "pill pill-missing",
            uiT("shots_layout_" + f.kind, f.kind) + (f.px ? " " + f.px + "px" : "")));
        });
        if (badges.childNodes.length) item.appendChild(badges);
        grid.appendChild(item);
      });
      box.appendChild(grid);
      if (also.length) {
        box.appendChild(el("p", "hint", uiT("shots_also_on", "Also on:") + " " + also.join(", ")));
      }
    }).catch(function () {});
  }

  function shotFigure(shot) {
    var wrap = el("div", "shot-wrap");
    var img = document.createElement("img");
    img.alt = uiT("shots_alt", "Screenshot of {page}").replace("{page}", shot.title || shot.page);
    wrap.appendChild(img);
    var broken = (shot.findings || []).length > 0;
    (shot.regions || []).forEach(function (region) {
      wrap.appendChild(shotBox(region, broken ? "is-problem" : ""));
    });
    loadShot(img, { capture: shot.image });
    return wrap;
  }

  function shotCaption(shot) {
    var ctx = shot.context || {};
    return [shot.locale, shot.title || shot.page, ctx.role, ctx.heading].filter(Boolean).join(" · ");
  }

  function screensHref(shot, label) {
    return "/app/screens?" + params({ project: state.project || "", locale: shot.locale, key: label })
      + "#shot=" + encodeURIComponent(shot.image) + "&locale=" + encodeURIComponent(shot.locale);
  }

  // (c3) Every screenshot of this string, large, with only its own boxes; ←/→ step, Esc closes.
  function openShotLightbox(shots, index, label) {
    var modal = el("div", "modal shot-lightbox");
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.setAttribute("aria-label", uiT("shots_where", "Where this text is used"));
    var body = el("div", "modal-body");
    modal.appendChild(body);
    var pos = index;
    function close() {
      document.removeEventListener("keydown", onKey, true);
      modal.remove();
    }
    function show() {
      var shot = shots[pos];
      body.replaceChildren();
      var bar = el("div", "shot-lightbox-bar");
      var prev = action(uiT("screens_prev", "Previous"), function () { pos -= 1; show(); });
      prev.disabled = pos <= 0;
      var next = action(uiT("screens_next", "Next"), function () { pos += 1; show(); });
      next.disabled = pos >= shots.length - 1;
      bar.appendChild(prev);
      bar.appendChild(next);
      bar.appendChild(el("span", "hint", (pos + 1) + " / " + shots.length));
      bar.appendChild(el("span", "spacer"));
      var open = el("a", "shot-all", uiT("shots_open_screens", "Open in Screenshots ↗"));
      open.href = screensHref(shot, label);
      bar.appendChild(open);
      bar.appendChild(action(uiT("shots_close", "Close"), close));
      body.appendChild(bar);
      body.appendChild(el("p", "", shotCaption(shot)));
      if (shot.description) body.appendChild(el("p", "hint", shot.description));
      body.appendChild(shotFigure(shot));
    }
    function onKey(ev) {
      var handled = true;
      if (ev.key === "Escape") close();
      else if (ev.key === "ArrowLeft" && pos > 0) { pos -= 1; show(); }
      else if (ev.key === "ArrowRight" && pos < shots.length - 1) { pos += 1; show(); }
      else handled = false;
      // The editor's own shortcuts (Esc reverts a field) must not also fire while the lightbox is open.
      if (handled) { ev.preventDefault(); ev.stopPropagation(); }
    }
    modal.addEventListener("click", function (ev) { if (ev.target === modal) close(); });
    document.addEventListener("keydown", onKey, true);
    document.body.appendChild(modal);
    show();
  }

  // Draw a box on a manually linked screenshot (C-012): drag, then save; Esc cancels.
  function drawRegion(wrap, link, done) {
    wrap.classList.add("is-drawing");
    var start = null;
    var mark = null;
    function frac(evt) {
      var r = wrap.getBoundingClientRect();
      return {
        x: Math.min(1, Math.max(0, (evt.clientX - r.left) / r.width)),
        y: Math.min(1, Math.max(0, (evt.clientY - r.top) / r.height)),
      };
    }
    function region(a, b) {
      return {
        x: Math.min(a.x, b.x), y: Math.min(a.y, b.y),
        w: Math.max(0.005, Math.abs(a.x - b.x)), h: Math.max(0.005, Math.abs(a.y - b.y)),
      };
    }
    function stop() {
      wrap.classList.remove("is-drawing");
      wrap.removeEventListener("pointerdown", down);
      wrap.removeEventListener("pointermove", move);
      wrap.removeEventListener("pointerup", up);
      document.removeEventListener("keydown", key);
    }
    function down(evt) {
      evt.preventDefault();
      start = frac(evt);
      if (mark) mark.remove();
      mark = shotBox({ x: start.x, y: start.y, w: 0, h: 0 }, "is-new");
      wrap.appendChild(mark);
      wrap.setPointerCapture(evt.pointerId);
    }
    function move(evt) {
      if (!start || !mark) return;
      var r = region(start, frac(evt));
      mark.remove();
      mark = shotBox(r, "is-new");
      wrap.appendChild(mark);
    }
    function up(evt) {
      if (!start) return;
      var r = region(start, frac(evt));
      start = null;
      stop();
      post("/api/ops/screenshot-link", {
        action: "link", file: link.file, namespace: link.namespace, key: link.key,
        region: [r.x, r.y, r.w, r.h].map(function (v) { return Math.round(v * 10000) / 10000; }).join(","),
        note: link.note || "",
      }).then(function (res) {
        if (!res || res.ok === false) throw new Error((res && res.summary) || "link failed");
        var next = res.data && res.data.link;
        if (next && next.id !== link.id) {
          return post("/api/ops/screenshot-link", { action: "unlink", link: link.id });
        }
      }).then(done).catch(showError);
    }
    function key(evt) {
      if (evt.key === "Escape") { stop(); if (mark) mark.remove(); }
    }
    wrap.addEventListener("pointerdown", down);
    wrap.addEventListener("pointermove", move);
    wrap.addEventListener("pointerup", up);
    document.addEventListener("keydown", key);
  }

  // C-012: screenshots linked to this key, with the tagged region outlined.
  function renderScreenshotLinks(pane, row) {
    var box = el("div", "shot-links");
    box.id = "shot-links";
    pane.appendChild(box);
    renderCapturedScreens(box, row);
    var manual = el("div", "shot-manual");
    box.appendChild(manual);
    post("/api/ops/screenshot-link", { action: "list", namespace: row.namespace, key: row.key })
      .then(function (res) {
        var links = ((res && res.data) || {}).links || [];
        if (!links.length) return;
        manual.appendChild(el("h4", "", uiT("shots_title", "Linked screenshots")));
        links.forEach(function (link) {
          var item = el("figure", "shot-link");
          var wrap = el("div", "shot-wrap");
          var img = document.createElement("img");
          img.alt = link.note || link.file;
          img.draggable = false;
          wrap.appendChild(img);
          if (link.region) wrap.appendChild(shotBox(link.region));
          item.appendChild(wrap);
          item.appendChild(el("figcaption", "hint", link.note || link.file));
          var tools = el("div", "shot-tools");
          tools.appendChild(action(uiT("shots_mark", "Mark the text"), function () {
            item.appendChild(el("p", "hint shot-draw-hint",
              uiT("shots_mark_hint", "Drag a box over the text. Esc cancels.")));
            drawRegion(wrap, link, function () {
              box.remove();
              renderScreenshotLinks(pane, row);
            });
          }));
          tools.appendChild(action(uiT("shots_unlink", "Unlink"), function () {
            post("/api/ops/screenshot-link", { action: "unlink", link: link.id }).then(function () {
              item.remove();
            });
          }));
          item.appendChild(tools);
          manual.appendChild(item);
          loadShot(img, { file: link.file });
        });
      });
  }

})(window);
