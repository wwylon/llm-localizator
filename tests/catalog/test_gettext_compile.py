"""``.po`` -> ``.mo`` / WordPress ``.l10n.php`` / script JSON (ADR-179)."""

from __future__ import annotations

import gettext
import hashlib
import json
import shutil
from pathlib import Path

from llm_localizator.catalog.gettext_compile import compile_po_file

PO = r'''msgid ""
msgstr ""
"Content-Type: text/plain; charset=UTF-8\n"
"Language: pl\n"
"Plural-Forms: nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);\n"

#: src/editor.js:10
msgid "Save"
msgstr "Zapisz"

msgctxt "verb"
msgid "Post"
msgstr "Opublikuj"

#: inc/list.php:4 build/list.js:2
msgid "%d comment"
msgid_plural "%d comments"
msgstr[0] "%d komentarz"
msgstr[1] "%d komentarze"
msgstr[2] "%d komentarzy"

#, fuzzy
msgid "Draft"
msgstr "Szkic?"

msgid "Untranslated"
msgstr ""

msgid "Price is $5 \"now\""
msgstr "Cena to $5 \"teraz\""
'''


def _po(tmp_path: Path) -> Path:
    po = tmp_path / "languages" / "my-theme-pl.po"
    po.parent.mkdir()
    po.write_text(PO, encoding="utf-8")
    return po


def test_mo_is_read_by_python_gettext(tmp_path):
    po = _po(tmp_path)
    res = compile_po_file(po)
    assert res.entries == 4 and res.skipped == 2
    with open(po.with_suffix(".mo"), "rb") as fh:
        t = gettext.GNUTranslations(fh)
    assert t.gettext("Save") == "Zapisz"
    assert t.pgettext("verb", "Post") == "Opublikuj"
    assert t.ngettext("%d comment", "%d comments", 1) == "%d komentarz"
    assert t.ngettext("%d comment", "%d comments", 3) == "%d komentarze"
    assert t.ngettext("%d comment", "%d comments", 5) == "%d komentarzy"
    assert t.gettext("Draft") == "Draft"  # fuzzy is left out
    assert t.gettext("Untranslated") == "Untranslated"
    assert t.gettext('Price is $5 "now"') == 'Cena to $5 "teraz"'


def test_mo_matches_msgfmt_when_available(tmp_path):
    msgfmt = shutil.which("msgfmt")
    if not msgfmt:
        return
    import subprocess

    po = _po(tmp_path)
    compile_po_file(po)
    ref = tmp_path / "ref.mo"
    subprocess.run([msgfmt, "-o", str(ref), str(po)], check=True)
    with open(ref, "rb") as a, open(po.with_suffix(".mo"), "rb") as b:
        ours, theirs = gettext.GNUTranslations(b), gettext.GNUTranslations(a)
    assert ours._catalog == theirs._catalog


def test_wordpress_php_and_script_json(tmp_path):
    po = _po(tmp_path)
    res = compile_po_file(po, wordpress=True, domain="my-theme", locale="pl")
    php = po.with_suffix(".l10n.php").read_text(encoding="utf-8")
    assert php.startswith("<?php\nreturn [")
    assert '"domain" => "my-theme",' in php
    assert '"Save" => "Zapisz",' in php
    assert '"verb\\x04Post" => "Opublikuj",' in php
    assert '"%d comment\\x00%d comments" => "%d komentarz\\x00%d komentarze\\x00%d komentarzy",' in php
    assert '"Price is \\$5 \\"now\\"" => "Cena to \\$5 \\"teraz\\"",' in php
    assert "Draft" not in php

    for script, keys in (("src/editor.js", {"", "Save"}), ("build/list.js", {"", "%d comment"})):
        out = po.with_name(f"my-theme-pl-{hashlib.md5(script.encode()).hexdigest()}.json")
        assert out in res.written
        doc = json.loads(out.read_text(encoding="utf-8"))
        messages = doc["locale_data"]["messages"]
        assert set(messages) == keys
        assert messages[""]["lang"] == "pl"
    assert len([p for p in res.written if p.suffix == ".json"]) == 2


def test_compile_command_on_the_wordpress_sample(tmp_path, capsys):
    from llm_localizator.cli.main import main
    from llm_localizator.ops.init import op_init
    from llm_localizator.ops.types import InitRequest

    app = tmp_path / "wp"
    shutil.copytree(Path(__file__).resolve().parents[2] / "examples" / "frameworks" / "wordpress", app)
    (app / "languages" / "sample-theme-pl.po").write_text(
        'msgid ""\nmsgstr ""\n"Language: pl\\n"\n\nmsgid "Read more"\nmsgstr "Czytaj dalej"\n', encoding="utf-8")
    assert op_init(InitRequest(directory=str(app), framework="wordpress", no_register=True)).ok
    code = main(["compile", "--config", str(app / ".llm-localize.toml")])
    assert code == 0
    assert (app / "languages" / "sample-theme-pl.mo").is_file()
    assert (app / "languages" / "sample-theme-pl.l10n.php").is_file()
    assert not (app / "languages" / "sample-theme-en.mo").exists()
    assert "1 message(s)" in capsys.readouterr().out


def test_compile_web_op_on_the_wordpress_sample(tmp_path):
    from llm_localizator.ops import dispatch_op
    from llm_localizator.ops.init import op_init
    from llm_localizator.ops.types import InitRequest
    from llm_localizator.projects import load_config

    app = tmp_path / "wp"
    shutil.copytree(Path(__file__).resolve().parents[2] / "examples" / "frameworks" / "wordpress", app)
    (app / "languages" / "sample-theme-pl.po").write_text(
        'msgid ""\nmsgstr ""\n"Language: pl\n"\n\nmsgid "Read more"\nmsgstr "Czytaj dalej"\n', encoding="utf-8")
    assert op_init(InitRequest(directory=str(app), framework="wordpress", no_register=True)).ok
    cfg = load_config(app / ".llm-localize.toml")
    res = dispatch_op(cfg, "compile", {}, actor_role="Admin")
    assert res["ok"] and res["command"] == "compile"
    assert res["data"]["wordpress"] is True
    assert (app / "languages" / "sample-theme-pl.l10n.php").is_file()
    assert res["data"]["files"][0]["entries"] == 1
