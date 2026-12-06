"""Translation memory and glossary GET routes."""
from __future__ import annotations


def _clamp_float(raw: str, default: float, low: float, high: float) -> float:
    try:
        value = float(raw) if raw not in ("", None) else default
    except ValueError:
        return default
    return min(high, max(low, value)) if value == value else default


class TmRoutesMixin:
    def _get_tm_concordance(self, url, q, one):
        from ..ops.tm import op_concordance
        from ..ops.types import ConcordanceRequest

        st = self._state(one("project", self.default_project))
        if self._locale_guard([one("locale", "")]):
            return
        limit = 20
        try:
            limit = int(one("limit", "20") or "20")
        except ValueError:
            limit = 20
        limit = min(max(limit, 1), 100)
        result = op_concordance(st.cfg, ConcordanceRequest(
            locale=one("locale", ""),
            query=one("query", ""),
            source=one("source", "1") not in {"0", "false", "no"},
            target=one("target", "1") not in {"0", "false", "no"},
            limit=limit,
            namespace=one("namespace", "") or None,
            key=one("key", "") or None,
            mode="fuzzy" if one("mode", "") == "fuzzy" else "substring",
            min_similarity=_clamp_float(one("min_similarity", ""), 0.55, 0.1, 1.0),
        ))
        return self._send(result.to_dict(), 200 if result.ok else 400)

    def _get_tm_leverage(self, url, q, one):
        from .server_logic import cached_leverage

        st = self._state(one("project", self.default_project))
        return self._send(cached_leverage(st))

    def _get_tm_browse(self, url, q, one):
        from ..ops.tm import browse_payload

        st = self._state(one("project", self.default_project))
        if self._locale_guard([one("locale", "") or (st.cfg.targets[0] if st.cfg.targets else "")]):
            return
        limit = 250
        try:
            limit = int(one("limit", "250") or "250")
        except ValueError:
            limit = 250
        return self._send(browse_payload(
            st.cfg,
            one("locale", st.cfg.targets[0] if st.cfg.targets else ""),
            provider=one("provider", ""),
            text=one("q", ""),
            limit=min(limit, 250),
        ))

    def _get_tm_export(self, url, q, one):
        from ..catalog.tmx import export_tmx

        st = self._state(one("project", self.default_project))
        locale = one("locale", st.cfg.targets[0] if st.cfg.targets else "")
        if self._locale_guard([locale]):
            return
        xml = export_tmx(st.cfg.open_tm(), locale, st.cfg.source_locale)
        return self._send(
            xml.encode("utf-8"),
            content_type="application/xml; charset=utf-8",
            filename=f"{locale}.tmx",
        )

    def _get_glossary(self, url, q, one):
        from ..projects.glossary_edit import glossary_payload

        st = self._state(one("project", self.default_project))
        payload = glossary_payload(st.cfg)
        return self._send(payload, 200 if payload.get("ok") else 400)
