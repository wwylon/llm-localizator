"""Regression tests for the GEN-11 web fixes (P16-P21, plan/external/external/11/intake.md)."""

from __future__ import annotations

import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from llm_localizator.web import messages, save
from llm_localizator.web.index import MAX_REGEXP_CHARS
from llm_localizator.web.server import _MarketingHandler, overview_lite
from llm_localizator.web.server_logic import invalidate_caches

from .test_web import app  # noqa: F401  (fixture)
from .test_web_shell import shell_port  # noqa: F401  (fixture)


def _keys(result: dict) -> list[str]:
    return [row["key"] for row in result["rows"]]


def test_regexp_search_refuses_overlong_pattern(app) -> None:  # noqa: F811  P18
    assert _keys(messages(app, ["pl"], "app", query="^b", mode="regexp")) == ["bye"]
    assert _keys(messages(app, ["pl"], "app", query="b" * (MAX_REGEXP_CHARS + 1), mode="regexp")) == []


def test_post_with_missing_field_is_a_400(shell_port: int) -> None:  # noqa: F811  P17
    req = urllib.request.Request(
        f"http://127.0.0.1:{shell_port}/api/save", data=b"{}", method="POST",
        headers={"Content-Type": "application/json", "X-LLM-Token": "secret-token"},
    )
    try:
        urllib.request.urlopen(req)
    except urllib.error.HTTPError as exc:
        assert exc.code == 400, exc.read()
    else:
        raise AssertionError("expected 400")


def test_marketing_server_sends_security_headers() -> None:  # P19
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MarketingHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}/") as resp:
            assert resp.headers["X-Frame-Options"] == "DENY"
            assert resp.headers["X-Content-Type-Options"] == "nosniff"
    finally:
        server.shutdown()
        server.server_close()


def test_overview_built_across_an_invalidation_is_not_cached(app, monkeypatch) -> None:  # noqa: F811  P20
    from llm_localizator.web import dashboard

    real = dashboard._source_total

    def racing(st):
        out = real(st)
        invalidate_caches(st)  # a save lands while the overview is being built
        return out

    monkeypatch.setattr(dashboard, "_source_total", racing)
    overview_lite(app)
    assert app._overview_cache is None


def test_save_with_full_value_refreshes_both_rows(app) -> None:  # noqa: F811  P21
    def status(key: str) -> str:
        rows = messages(app, ["pl"], "app")["rows"]
        row = next(r for r in rows if r["key"] == key)
        return (row.get("statuses") or {}).get("pl") or str((row.get("values") or {}).get("pl"))

    before = status("gone")
    result = save(app, "pl", "app", "bye", "Do widzenia", full_value="Jeszcze nie", full_key="gone")
    assert result["ok"], result
    assert status("gone") != before
