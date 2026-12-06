"""Captured screenshots per string: runs, units, the current set and stale checks (ADR-170).

Everything lives in the engine data home, never in the consumer repo::

    <data_root>/screens/
        img/<sha12>.webp            content-addressed tiles, shared by runs
        runs/<run_id>/run.json      options, unit list with status, pid, app revision
        runs/<run_id>/units/<unit>.json
        runs/<run_id>/STOP          asks a running capture to stop after the current unit
        current.json                the merged set the editor, export and prompts read
        notes.json                  a title and description per screen (``page#step``), set by people
        waiting.json                capture requests made while a capture was running (ADR-171)

A *unit* is one page in one locale (load, clicks, tiles, string locations, layout checks). A unit
file is written once, when the unit is complete, so a stopped run never holds half a page. Merging
a run replaces the current units with the same id (``locale|page``) and keeps the others, so a run
over a few pages only updates those pages.

The browser side (Playwright) is ``experiments/visual_qa/capture_keys.py`` (ADR-27); this module
has no browser code and is shared by that script, the ops and the web server.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

from ..core.hash import src_hash
from .io import atomic_write_json, read_json_dict

__all__ = [
    "SCREENS_DIR", "ScreenStore", "app_revision", "run_progress", "screen_id", "select_tiles",
    "stale_reasons", "text_sha", "ui_context_by_key", "ui_context_line", "unit_id",
]

SCREENS_DIR = "screens"
_RUN_ID = re.compile(r"^\d{8}T\d{6}Z(-\d+)?$")
_IMAGE = re.compile(r"^[0-9a-f]{12}\.(webp|png)$")
UNIT_STATUSES = ("pending", "done", "failed")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def unit_id(locale: str, page: str) -> str:
    return f"{locale}|{page}"


def screen_id(page: str, step: int | str = 0) -> str:
    """One screen: a page, or the state of that page after its ``step``-th set of clicks."""
    return f"{page}#{int(step or 0)}"


def _parse_time(value: str | None) -> datetime | None:
    try:
        return datetime.strptime(value or "", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def run_progress(run: dict | None) -> dict | None:
    """How far a capture run is: the done fraction, the unit in progress and a time estimate.

    A unit counts as done, failed or skipped once it is finished; the unit in progress adds the share of its states
    already captured. The estimate is the average time of the units finished in this run times the units left, so
    it appears only after the first unit.
    """
    if not run or not run.get("units"):
        return None
    units = run["units"]
    total = len(units)
    finished = [u for u in units if u.get("status") in ("done", "failed")]
    live = run.get("progress") or {}
    part = 0.0
    if run.get("status") == "running" and live.get("steps"):
        part = min(max(int(live.get("step") or 0), 0), int(live["steps"])) / int(live["steps"])
    fraction = min(1.0, (len(finished) + part) / total)
    times = [
        (end - start).total_seconds()
        for u in finished
        if (start := _parse_time(u.get("started"))) and (end := _parse_time(u.get("ended")))
    ]
    eta = None
    if times and run.get("status") == "running":
        left = total - len(finished) - part
        eta = int(round(sum(times) / len(times) * max(left, 0.0)))
    return {
        "done": len(finished), "total": total, "fraction": round(fraction, 4), "eta": eta,
        "unit": live.get("unit"), "locale": live.get("locale"), "page": live.get("page"),
        "phase": live.get("phase"), "step": live.get("step"), "steps": live.get("steps"),
    }


def text_sha(text: str | None) -> str:
    """Hash of a catalogue value as captured; empty text hashes to ``""``."""
    return src_hash(text) if text else ""


def select_tiles(
    tile_keys: list[set[str]],
    coverage: Counter,
    *,
    k: int = 2,
    focus: set[str] | None = None,
) -> list[int]:
    """Indexes of the tiles worth storing, in order; *coverage* is updated in place.

    A tile is kept when it shows a key that is on fewer than *k* stored tiles so far. With *focus*
    (modes ``new`` and ``stale``) only keys in *focus* count, so the other tiles are not stored.
    """
    kept: list[int] = []
    for index, keys in enumerate(tile_keys):
        wanted = keys if focus is None else keys & focus
        if any(coverage[key] < k for key in wanted):
            kept.append(index)
            coverage.update(keys)
    return kept


def app_revision(root: Path) -> str:
    """The consumer checkout's commit, so a capture can say the layout may be outdated."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short=12", "HEAD"],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


class ScreenStore:
    def __init__(self, data_root: Path) -> None:
        self.root = Path(data_root) / SCREENS_DIR
        self.img_dir = self.root / "img"
        self.runs_dir = self.root / "runs"
        self.current_path = self.root / "current.json"
        self.notes_path = self.root / "notes.json"
        self.waiting_path = self.root / "waiting.json"

    # --------------------------------------------------------------- notes

    def notes(self) -> dict[str, dict]:
        """``page#step`` → ``{title, description, by, updated}``."""
        data = read_json_dict(self.notes_path) or {}
        return {k: v for k, v in data.items() if isinstance(v, dict)}

    def set_note(self, page: str, step: int, title: str, description: str, by: str = "") -> dict | None:
        """Set a screen's title and description; both empty deletes the note. Returns the stored note."""
        title, description = (title or "").strip()[:200], (description or "").strip()[:2000]
        notes = self.notes()
        sid = screen_id(page, step)
        if not title and not description:
            notes.pop(sid, None)
            entry = None
        else:
            entry = {"title": title, "description": description, "by": by, "updated": _now()}
            notes[sid] = entry
        self.root.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.notes_path, notes)
        return entry

    # ------------------------------------------------------------- waiting

    def waiting(self) -> list[dict]:
        data = read_json_dict(self.waiting_path) or {}
        return [r for r in data.get("requests", []) if isinstance(r, dict)]

    def _save_waiting(self, requests: list[dict]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.waiting_path, {"requests": requests})

    def enqueue(self, mode: str, pages: list[str], locales: list[str], by: str = "") -> tuple[dict, int, bool]:
        """Add a capture request for after the running capture: ``(request, position, merged_with_existing)``.

        A request for the same mode, pages and languages as one already waiting is not added twice.
        """
        requests = self.waiting()
        pages, locales = sorted(set(pages or [])), sorted(set(locales or []))
        for index, req in enumerate(requests, start=1):
            if req.get("mode") == mode and req.get("pages") == pages and req.get("locales") == locales:
                return req, index, True
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        req = {"id": stamp, "mode": mode, "pages": pages, "locales": locales, "by": by, "requested": _now()}
        requests.append(req)
        self._save_waiting(requests)
        return req, len(requests), False

    def dequeue(self, request_id: str) -> bool:
        requests = self.waiting()
        kept = [r for r in requests if r.get("id") != request_id]
        if len(kept) == len(requests):
            return False
        self._save_waiting(kept)
        return True

    def pop_waiting(self) -> dict | None:
        """The oldest waiting request, removed from the list."""
        requests = self.waiting()
        if not requests:
            return None
        self._save_waiting(requests[1:])
        return requests[0]

    # ---------------------------------------------------------------- runs

    def run_dir(self, run_id: str) -> Path:
        if not _RUN_ID.fullmatch(run_id or ""):
            raise ValueError(f"bad run id {run_id!r}")
        return self.runs_dir / run_id

    def new_run(self, options: dict, units: Iterable[tuple[str, str]], *, app_rev: str = "") -> dict:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_id, n = stamp, 1
        while (self.runs_dir / run_id).exists():
            n += 1
            run_id = f"{stamp}-{n}"
        run = {
            "id": run_id, "started": _now(), "finished": None, "status": "running",
            "options": options, "app_rev": app_rev, "pid": None,
            "units": [{"id": unit_id(loc, page), "locale": loc, "page": page, "status": "pending"}
                      for loc, page in units],
        }
        self.save_run(run)
        return run

    def save_run(self, run: dict) -> None:
        path = self.run_dir(run["id"]) / "run.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, run)

    def load_run(self, run_id: str) -> dict | None:
        return read_json_dict(self.run_dir(run_id) / "run.json")

    def runs(self) -> list[dict]:
        """Newest first."""
        if not self.runs_dir.is_dir():
            return []
        out = []
        for path in sorted(self.runs_dir.iterdir(), reverse=True):
            run = read_json_dict(path / "run.json") if _RUN_ID.fullmatch(path.name) else None
            if run:
                out.append(run)
        return out

    def last_unfinished(self) -> dict | None:
        return next((r for r in self.runs() if r.get("status") in ("running", "stopped", "failed")
                     and any(u["status"] != "done" for u in r.get("units", []))), None)

    def pending_units(self, run: dict) -> list[dict]:
        return [u for u in run.get("units", []) if u.get("status") != "done"]

    def write_unit(self, run: dict, payload: dict) -> None:
        """Store a finished unit, then mark it done: the unit file always comes first."""
        uid = payload["id"]
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", uid)
        path = self.run_dir(run["id"]) / "units" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, payload)
        for unit in run["units"]:
            if unit["id"] == uid:
                unit["status"] = "done"
                unit.pop("error", None)
        self.save_run(run)

    def skip_unit(self, run: dict, uid: str) -> None:
        """Done without a unit file: nothing on this page needed updating, so merge leaves it alone."""
        for unit in run["units"]:
            if unit["id"] == uid:
                unit["status"] = "done"
                unit["skipped"] = True
        self.save_run(run)

    def fail_unit(self, run: dict, uid: str, error: str) -> None:
        for unit in run["units"]:
            if unit["id"] == uid:
                unit["status"] = "failed"
                unit["error"] = error[:300]
        self.save_run(run)

    def unit_payloads(self, run: dict) -> list[dict]:
        units = self.run_dir(run["id"]) / "units"
        done = {u["id"] for u in run.get("units", []) if u.get("status") == "done"}
        out = []
        for path in sorted(units.glob("*.json")) if units.is_dir() else []:
            data = read_json_dict(path)
            if data and data.get("id") in done:
                out.append(data)
        return out

    def stop_requested(self, run: dict) -> bool:
        return (self.run_dir(run["id"]) / "STOP").exists()

    def request_stop(self, run_id: str) -> None:
        path = self.run_dir(run_id) / "STOP"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_now(), encoding="utf-8")

    def clear_stop(self, run_id: str) -> None:
        (self.run_dir(run_id) / "STOP").unlink(missing_ok=True)

    def finish(self, run: dict, status: str) -> None:
        run["status"] = status
        run["finished"] = _now()
        self.save_run(run)

    # ------------------------------------------------------------- current

    def current(self) -> dict:
        data = read_json_dict(self.current_path) or {}
        data.setdefault("units", {})
        data.setdefault("runs", [])
        return data

    def merge(self, run: dict) -> dict:
        """Put the run's finished units into the current set, replacing the same pages."""
        current = self.current()
        merged = 0
        for payload in self.unit_payloads(run):
            payload = dict(payload, run=run["id"], app_rev=run.get("app_rev", ""))
            old = current["units"].get(payload["id"])
            partial = payload.get("partial_keys")
            if old and partial is not None:
                payload = _merge_partial(old, payload, set(partial))
            current["units"][payload["id"]] = payload
            merged += 1
        if merged:
            current["runs"] = [run["id"], *[r for r in current["runs"] if r != run["id"]]][:20]
            current["updated"] = _now()
            self.root.mkdir(parents=True, exist_ok=True)
            atomic_write_json(self.current_path, current)
        run["merged"] = merged
        self.save_run(run)
        return current

    def coverage(self, current: dict | None = None) -> Counter:
        """How many stored tiles show each ``namespace.key`` per locale (``locale|ns.key``)."""
        counts: Counter = Counter()
        for unit in (current or self.current())["units"].values():
            for occ in unit.get("occurrences", []):
                if occ.get("tile") is not None:
                    counts[f"{unit['locale']}|{_label(occ)}"] += 1
        return counts

    def located_keys(self, current: dict | None = None) -> set[str]:
        """Every ``namespace.key`` found on any captured page, stored tile or not."""
        out: set[str] = set()
        for unit in (current or self.current())["units"].values():
            out.update(unit.get("seen_keys", []))
        return out

    def for_key(self, namespace: str, key: str, locales: Iterable[str] | None = None) -> list[dict]:
        """Occurrences of one key, each with its tile, regions and where else it appears."""
        label = f"{namespace}.{key}" if namespace else key
        wanted = set(locales) if locales else None
        notes = self.notes()
        rows: list[dict] = []
        for unit in self.current()["units"].values():
            if wanted is not None and unit.get("locale") not in wanted:
                continue
            tiles = {t["id"]: t for t in unit.get("tiles", [])}
            for occ in unit.get("occurrences", []):
                if _label(occ) != label:
                    continue
                tile = tiles.get(occ.get("tile"))
                note = notes.get(screen_id(unit["page"], occ.get("step", 0))) or {}
                rows.append({
                    "screen": screen_id(unit["page"], occ.get("step", 0)),
                    "title": note.get("title", ""), "description": note.get("description", ""),
                    "locale": unit["locale"], "page": unit["page"], "url": unit.get("url"),
                    "step": occ.get("step", 0), "image": tile["image"] if tile else None,
                    "width": tile.get("w") if tile else None, "height": tile.get("h") if tile else None,
                    "regions": occ.get("regions", []), "context": occ.get("ctx", {}),
                    "findings": occ.get("findings", []), "src_sha": occ.get("src_sha", ""),
                    "tgt_sha": occ.get("tgt_sha", ""), "run": unit.get("run"),
                    "app_rev": unit.get("app_rev", ""), "captured": unit.get("captured"),
                })
        rows.sort(key=lambda r: (r["image"] is None, r["locale"], r["page"], r["step"]))
        return rows

    def tiles(self, locale: str) -> list[dict]:
        """Every kept tile of *locale* with the strings it shows, top to bottom (the gallery view)."""
        out: list[dict] = []
        notes = self.notes()
        for unit in self.current()["units"].values():
            if unit.get("locale") != locale:
                continue
            by_tile: dict[str, list[dict]] = {}
            for occ in unit.get("occurrences", []):
                if not occ.get("tile"):
                    continue
                rows = by_tile.setdefault(occ["tile"], [])
                same = next((o for o in rows if _label(o) == _label(occ)), None)
                if same is None:  # one row per string; a string shown twice gets both boxes
                    rows.append(dict(occ, regions=list(occ.get("regions", [])),
                                     findings=list(occ.get("findings", []))))
                else:
                    same["regions"] += occ.get("regions", [])
                    same["findings"] += [f for f in occ.get("findings", []) if f not in same["findings"]]
            for tile in unit.get("tiles", []):
                occs = by_tile.get(tile["id"], [])
                texts = [{
                    "namespace": occ.get("namespace") or "", "key": occ.get("key") or "",
                    "label": _label(occ), "regions": occ.get("regions", []),
                    "role": (occ.get("ctx") or {}).get("role", ""), "findings": occ.get("findings", []),
                    "src_sha": occ.get("src_sha", ""), "tgt_sha": occ.get("tgt_sha"),
                } for occ in occs]
                texts.sort(key=lambda t: min(((r.get("y", 0), r.get("x", 0)) for r in t["regions"]),
                                             default=(2.0, 2.0)))
                note = notes.get(screen_id(unit["page"], tile.get("step", 0))) or {}
                out.append({
                    "screen": screen_id(unit["page"], tile.get("step", 0)),
                    "title": note.get("title", ""), "description": note.get("description", ""),
                    "image": tile["image"], "locale": locale, "page": unit["page"],
                    "url": unit.get("url"), "step": tile.get("step", 0), "y": tile.get("y", 0),
                    "width": tile.get("w"), "height": tile.get("h"), "captured": unit.get("captured"),
                    "texts": texts,
                    "problems": sum(1 for t in texts if t["findings"]),
                })
        out.sort(key=lambda t: (t["page"], t["step"], t["y"]))
        return out

    def image_path(self, name: str) -> Path | None:
        if not _IMAGE.fullmatch(name or ""):
            return None
        path = self.img_dir / name
        return path if path.is_file() else None

    def prune(self, keep_runs: int = 2) -> dict:
        """Drop old runs (never one in the current set) and images nothing refers to."""
        current = self.current()
        live = set(current.get("runs", [])[:1])
        removed_runs = 0
        for run in self.runs()[keep_runs:]:
            if run["id"] in live or run.get("status") == "running":
                continue
            shutil.rmtree(self.run_dir(run["id"]), ignore_errors=True)
            removed_runs += 1
        used = {t["image"] for u in current["units"].values() for t in u.get("tiles", [])}
        for run in self.runs():
            for payload in self.unit_payloads(run):
                used.update(t["image"] for t in payload.get("tiles", []))
        removed_images = 0
        for path in self.img_dir.glob("*") if self.img_dir.is_dir() else []:
            if path.name not in used:
                path.unlink(missing_ok=True)
                removed_images += 1
        return {"runs": removed_runs, "images": removed_images}


def _merge_partial(old: dict, new: dict, keys: set[str]) -> dict:
    """A ``new``/``stale`` unit replaces only its focus keys; other strings keep their old tiles."""
    kept = [o for o in old.get("occurrences", []) if _label(o) not in keys]
    fresh = [o for o in new.get("occurrences", []) if _label(o) in keys]
    used = {o.get("tile") for o in kept + fresh}
    tiles = {t["id"]: t for t in old.get("tiles", []) if t["id"] in used}
    tiles.update({t["id"]: t for t in new.get("tiles", []) if t["id"] in used})
    return dict(
        new, occurrences=kept + fresh, tiles=list(tiles.values()),
        seen_keys=sorted(set(old.get("seen_keys", [])) | set(new.get("seen_keys", []))),
        partial_keys=None,
    )


def _label(occ: dict) -> str:
    ns, key = occ.get("namespace") or "", occ.get("key") or ""
    return f"{ns}.{key}" if ns else key


def _first_sentence(text: str, limit: int = 120) -> str:
    text = " ".join((text or "").split())
    match = re.match(r"(.+?[.!?])(\s|$)", text)
    text = match.group(1) if match else text
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def ui_context_line(ctx: dict, page: str = "", pages: int = 1, note: dict | None = None) -> str:
    """One short prompt phrase from a captured occurrence's context (ADR-170).

    ``button in dialog "Delete project" under "Danger zone"; about 120px wide`` — a few tokens that
    tell the model what kind of UI text this is and how much room it has. A screen title a person set
    (ADR-171) is added as ``on screen "Checkout › Payment — where users pick a card"``.
    """
    note = note or {}
    title = _first_sentence(str(note.get("title") or ""), 80)
    about = _first_sentence(str(note.get("description") or ""))
    screen = " — ".join(bit for bit in (title, about) if bit)
    role = str(ctx.get("role") or "text")
    bits = [role]
    area = str(ctx.get("area") or "")
    if area and area not in ("main", "section", "body"):
        bits.append(f"in {area}" if area.isalpha() and area.islower() else f'in "{area}"')
    heading = str(ctx.get("heading") or "")
    if heading:
        bits.append(f'under "{heading}"')
    text = " ".join(bits)
    extra = []
    width = ctx.get("widthPx")
    if isinstance(width, (int, float)) and 0 < width < 400:
        extra.append(f"about {int(width)}px wide")
    if ctx.get("ellipsis"):
        extra.append("cut with ... when too long")
    if ctx.get("upper"):
        extra.append("shown in capitals")
    if screen:
        extra.append(f'on screen "{screen}"')
    if page and pages == 1:
        extra.append(f"page {page}")
    elif pages > 1:
        extra.append(f"on {pages} pages")
    return "; ".join([text, *extra])


def ui_context_by_key(data_root: Path, source_locale: str) -> dict[str, str]:
    """``namespace.key`` → :func:`ui_context_line` from the source-locale capture (first place seen)."""
    store = ScreenStore(data_root)
    current = store.current()
    notes = store.notes()
    first: dict[str, tuple[dict, str, dict | None]] = {}
    pages: dict[str, set[str]] = {}
    for unit in current.get("units", {}).values():
        if unit.get("locale") != source_locale:
            continue
        page = str(unit.get("page") or "")
        for occ in unit.get("occurrences", []):
            label = _label(occ)
            first.setdefault(label, (occ.get("ctx") or {}, page, notes.get(screen_id(page, occ.get("step", 0)))))
            pages.setdefault(label, set()).add(page)
    return {
        label: ui_context_line(ctx, page, len(pages[label]), note)
        for label, (ctx, page, note) in first.items()
    }


def stale_reasons(occ: dict, *, source_text: str | None, target_text: str | None) -> list[str]:
    """Why a stored occurrence may no longer match the catalogue."""
    out = []
    if occ.get("src_sha") and occ["src_sha"] != text_sha(source_text):
        out.append("english_changed")
    if occ.get("tgt_sha") is not None and occ.get("tgt_sha") != text_sha(target_text):
        out.append("text_changed")
    return out
