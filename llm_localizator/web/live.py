"""Live link between a running app (localization mode) and ``llm-localizator web`` (ADR-172).

Three small in-memory things, kept per server process:

* **Events.** The page in localization mode posts ``focus`` (the string you clicked or hover), and every save
  posts ``saved``. Listeners (the web UI editor on a second monitor, the app's own page) read them as a stream.
* **Pending fixes.** A save writes the catalogue file at once, but the app may serve an older copy (an installed
  package, a ``dist/`` build, a cache). Saved values stay listed until the page reports that the app serves them,
  so localization mode can show them after a reload and mark them "waiting for the app".
* **Grants.** Pairing gives a page on another local port a random grant, bound to that page's origin and to the
  person who approved it in the web UI. It replaces pasting the server token (ADR-33 stays: loopback only, and
  writes still need ``[web] overlay_edit``).

Nothing here is written to disk: a restart drops events, pending marks and grants (pair again).
"""

from __future__ import annotations

import hashlib
import json
import queue
import secrets
import threading
import time
from dataclasses import dataclass, field

__all__ = ["HUB", "LiveHub", "catalog_hash"]

#: Pending fixes kept per project, oldest dropped first; and how long one may wait.
MAX_PENDING = 500
PENDING_TTL_S = 7 * 24 * 3600
#: Events buffered per listener before the slow listener is dropped.
LISTENER_BUFFER = 200
GRANT_TTL_S = 12 * 3600


def catalog_hash(values: dict) -> str:
    """Order-independent hash of a flat ``key -> text`` catalogue (what the app serves vs the repo)."""
    blob = json.dumps({str(k): v for k, v in sorted(values.items())}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


@dataclass
class _Grant:
    origin: str
    project: str
    actor: object
    created: float = field(default_factory=time.time)


class LiveHub:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._listeners: dict[str, list[queue.Queue]] = {}
        self._pending: dict[str, dict[tuple[str, str, str], dict]] = {}
        self._grants: dict[str, _Grant] = {}

    # ------------------------------------------------------------- events

    def subscribe(self, project: str) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=LISTENER_BUFFER)
        with self._lock:
            self._listeners.setdefault(project, []).append(q)
        return q

    def unsubscribe(self, project: str, q: queue.Queue) -> None:
        with self._lock:
            items = self._listeners.get(project, [])
            if q in items:
                items.remove(q)

    def listeners(self, project: str) -> int:
        with self._lock:
            return len(self._listeners.get(project, []))

    def publish(self, project: str, event: dict) -> int:
        """Send *event* to every listener of *project*; returns how many got it."""
        event = {**event, "project": project, "at": time.time()}
        with self._lock:
            targets = list(self._listeners.get(project, []))
        sent = 0
        for q in targets:
            try:
                q.put_nowait(event)
                sent += 1
            except queue.Full:
                self.unsubscribe(project, q)  # a listener that stopped reading
        return sent

    # ------------------------------------------------------- pending fixes

    def record_save(self, project: str, locale: str, namespace: str, key: str, value: str, by: str = "") -> dict:
        entry = {"locale": locale, "namespace": namespace, "key": key, "value": value, "by": by,
                 "saved": time.time()}
        with self._lock:
            bucket = self._pending.setdefault(project, {})
            bucket.pop((locale, namespace, key), None)
            bucket[(locale, namespace, key)] = entry
            while len(bucket) > MAX_PENDING:
                bucket.pop(next(iter(bucket)))
        self.publish(project, {"type": "saved", **entry})
        return entry

    def pending(self, project: str, locale: str | None = None) -> list[dict]:
        cutoff = time.time() - PENDING_TTL_S
        with self._lock:
            bucket = self._pending.get(project, {})
            for k in [k for k, v in bucket.items() if v["saved"] < cutoff]:
                bucket.pop(k)
            return [dict(v) for v in bucket.values() if locale is None or v["locale"] == locale]

    def clear_served(self, project: str, locale: str, served: dict[str, str]) -> list[str]:
        """Drop pending fixes the app now serves (same text). *served* maps ``namespace.key`` or ``key``."""
        cleared = []
        with self._lock:
            bucket = self._pending.get(project, {})
            for (loc, ns, key), entry in list(bucket.items()):
                if loc != locale:
                    continue
                label = f"{ns}.{key}" if ns else key
                value = served.get(label, served.get(key))
                if value is not None and value == entry["value"]:
                    bucket.pop((loc, ns, key))
                    cleared.append(label)
        return cleared

    # -------------------------------------------------------------- grants

    def grant(self, origin: str, project: str, actor: object) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._grants[token] = _Grant(origin=origin, project=project, actor=actor)
        return token

    def actor_for(self, token: str | None, origin: str | None):
        """The actor who approved *token*, when the request comes from the origin it was granted to."""
        if not token or not origin:
            return None
        with self._lock:
            g = self._grants.get(token)
            if g is None:
                return None
            if time.time() - g.created > GRANT_TTL_S:
                self._grants.pop(token, None)
                return None
        return g.actor if secrets.compare_digest(g.origin, origin) else None

    def revoke(self, token: str) -> bool:
        with self._lock:
            return self._grants.pop(token, None) is not None


HUB = LiveHub()
