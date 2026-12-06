// "Back up / restore" in the sidebar (ADR-174, Admin): download .llmpack files, restore one from a path on
// this computer (preview, then confirm), and point a project whose folder is gone at its new place.
(function () {
  function uiT(key, fallback) {
    return (window.uiT || function (k, f) { return f != null ? f : k; })(key, fallback);
  }
  var btn = document.getElementById("project-pack");
  if (!btn) return;

  function sync() {
    var me = window.__LLM_ME;
    btn.hidden = !(me && me.authenticated && me.role === "Admin");
  }
  window.addEventListener("llm-me", sync);
  if (window.__LLM_READY) sync();

  function node(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function field(box, label, placeholder) {
    var wrap = node("label", "proj-add-field");
    wrap.appendChild(node("span", "", label));
    var input = node("input");
    input.type = "text";
    if (placeholder) input.placeholder = placeholder;
    wrap.appendChild(input);
    box.appendChild(wrap);
    return input;
  }

  function button(label, primary) {
    var b = node("button", primary ? "btn btn-primary" : "btn", label);
    b.type = "button";
    return b;
  }

  function save(data) {
    var binary = atob(data.file_base64);
    var bytes = new Uint8Array(binary.length);
    for (var i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
    var link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([bytes], { type: data.content_type }));
    link.download = data.filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }

  function open() {
    var old = document.getElementById("project-pack-dialog");
    if (old) old.remove();
    var overlay = node("div", "palette-overlay");
    overlay.id = "project-pack-dialog";
    var box = node("div", "palette proj-add proj-pack");
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-label", uiT("proj_pack_title", "Back up and restore projects"));
    var out = node("div", "proj-add-out");
    out.setAttribute("role", "status");
    var select = document.getElementById("project-select");
    var current = select ? select.value : "";
    var missing = !!(select && select.selectedOptions[0] && select.selectedOptions[0].dataset.missing);

    function say(text, cls) { out.appendChild(node("p", cls || "proj-add-note", text)); }
    function call(path, body, done) {
      out.replaceChildren();
      LLMApi.apiPost(path, body).then(function (data) {
        if (!data || !data.ok) return say((data && data.error) || "error", "proj-add-error");
        done(data);
      }).catch(function (err) { say(String((err && err.message) || err), "proj-add-error"); });
    }

    box.appendChild(node("h2", "proj-add-title", uiT("proj_pack_title", "Back up and restore projects")));
    if (missing) {
      box.appendChild(node("p", "proj-add-error", uiT("proj_pack_missing",
        "The folder of the selected project is gone. Enter where it moved, or restore it from a backup. Its translation history is still here.")));
      var moved = field(box, uiT("proj_pack_new_folder", "New folder"), "D:\\code\\my-app");
      var locate = button(uiT("proj_pack_locate", "Locate folder"), true);
      locate.addEventListener("click", function () {
        call("/api/projects/relocate", { name: current, folder: moved.value }, function () { window.location.reload(); });
      });
      box.appendChild(locate);
    }

    box.appendChild(node("p", "proj-add-hint", uiT("proj_pack_hint",
      "A backup holds the settings, translation files, history and screenshots. It never holds passwords, access keys or your app's source code.")));
    var downloads = node("div", "proj-add-actions");
    [[uiT("proj_pack_one", "Download this project"), { name: current }],
     [uiT("proj_pack_all", "Download all projects"), { all: true }]].forEach(function (item) {
      var b = button(item[0]);
      b.addEventListener("click", function () {
        call("/api/projects/pack", item[1], function (data) {
          save(data);
          (data.skipped || []).forEach(function (line) { say(uiT("proj_pack_left_out", "Left out:") + " " + line); });
        });
      });
      downloads.appendChild(b);
    });
    box.appendChild(downloads);

    box.appendChild(node("h3", "proj-pack-sub", uiT("proj_pack_restore_title", "Restore from a backup")));
    var file = field(box, uiT("proj_pack_file", "Backup file on this computer"), "D:\\backups\\shop.llmpack");
    var dest = field(box, uiT("proj_pack_dest", "Project folder (optional)"));
    var asName = field(box, uiT("proj_pack_as", "Restore as a copy named (optional)"));
    var replaceWrap = node("label", "proj-pack-check");
    var replace = node("input");
    replace.type = "checkbox";
    replaceWrap.appendChild(replace);
    replaceWrap.appendChild(node("span", "", uiT("proj_pack_replace",
      "Replace what is already here (a backup of it is saved first)")));
    box.appendChild(replaceWrap);
    box.appendChild(out);

    var actions = node("div", "proj-add-actions");
    var close = button(uiT("op_close", "Close"));
    var check = button(uiT("proj_pack_check", "Check backup"));
    var go = button(uiT("proj_pack_restore", "Restore"), true);
    go.disabled = true;
    actions.appendChild(close);
    actions.appendChild(check);
    actions.appendChild(go);
    box.appendChild(actions);

    function body(confirm) {
      return { file: file.value, dest: dest.value, as_name: asName.value, replace: replace.checked, confirm: confirm };
    }
    [file, dest, asName, replace].forEach(function (input) {
      input.addEventListener("input", function () { go.disabled = true; });
    });
    check.addEventListener("click", function () {
      go.disabled = true;
      call("/api/projects/restore", body(false), function (data) {
        data.projects.forEach(function (p) {
          say(p.name + " → " + p.dest);
          p.clashes.forEach(function (c) { say(uiT("proj_pack_clash", "Already here:") + " " + c, "proj-add-error"); });
          p.warnings.forEach(function (w) { say(uiT("proj_pack_warning", "Check:") + " " + w); });
        });
        if (data.blocked) say(uiT("proj_pack_blocked", "Nothing will be overwritten. Give the copy a new name, or tick Replace."));
        go.disabled = data.blocked;
      });
    });
    go.addEventListener("click", function () {
      go.disabled = true;
      call("/api/projects/restore", body(true), function (data) {
        try { localStorage.setItem("llm_project", data.projects[0].name); } catch (err) { /* ignore */ }
        window.location.reload();
      });
    });

    function shut() { overlay.remove(); }
    close.addEventListener("click", shut);
    overlay.addEventListener("mousedown", function (e) { if (e.target === overlay) shut(); });
    overlay.addEventListener("keydown", function (e) { if (e.key === "Escape") shut(); });
    overlay.appendChild(box);
    document.body.appendChild(overlay);
    file.focus();
  }

  btn.addEventListener("click", open);
}());
