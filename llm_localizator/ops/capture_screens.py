"""``capture-screens``: start, follow, stop and resume the per-string screenshot capture (ADR-170).

The capture itself is ``experiments/visual_qa/capture_keys.py`` (Playwright, ADR-27). This op starts
it as a separate process, the way ``hardcoded-hunt`` starts the QA crawl, and reads what it wrote
under the engine data home (``catalog/screens.py``).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from ..catalog import catalog_for
from ..catalog.screens import ScreenStore, run_progress, stale_reasons
from ..catalog.visual_findings import SCHEMA_VERSION, crawl_kind_to_reason
from ..projects import ProjectConfig
from .hardcoded_hunt import resolve_experiments_dir
from .queue import _pid_alive
from .types import CaptureScreensRequest, IngestVisualRequest, OpResult

__all__ = ["capture_script", "op_capture_screens", "screen_counts"]

ACTIONS = ("status", "start", "stop", "resume", "merge", "prune", "ingest", "note", "dequeue")
MODES = ("all", "new", "stale")


def _result(ok: bool, summary: str, *, lines=None, data=None, code: int | None = None) -> OpResult:
    return OpResult(ok=ok, exit_code=0 if ok else (code or 1), command="capture-screens",
                    summary=summary, lines=lines or [summary], data=data or {})


def capture_script(cfg: ProjectConfig) -> Path | None:
    hv = resolve_experiments_dir(cfg)
    script = hv.parent / "visual_qa" / "capture_keys.py" if hv else None
    return script if script and script.is_file() else None


def _running(store: ScreenStore) -> dict | None:
    for run in store.runs()[:5]:
        if run.get("status") == "running" and _pid_alive(int(run.get("pid") or 0)):
            return run
    return None


def _source_and_targets(cfg: ProjectConfig):
    catalog = catalog_for(cfg)
    source: dict[tuple[str, str], str] = {}
    for ns in cfg.namespaces_for(catalog):
        for key, value in catalog.load(cfg.source_locale, ns).items():
            if isinstance(value, str):
                source[(ns, key)] = value
    cache: dict[str, dict] = {}

    def target(locale: str) -> dict:
        if locale == cfg.source_locale:
            return source
        if locale not in cache:
            values: dict[tuple[str, str], str] = {}
            for ns in {ns for ns, _ in source}:
                for key, value in catalog.load(locale, ns).items():
                    if isinstance(value, str):
                        values[(ns, key)] = value
            cache[locale] = values
        return cache[locale]

    return source, target


def _label(ns: str, key: str) -> str:
    return f"{ns}.{key}" if ns else key


def screen_counts(cfg: ProjectConfig, store: ScreenStore | None = None) -> dict:
    """What the Screenshots page and Home show: new, outdated and layout-broken strings."""
    store = store or ScreenStore(cfg.data_root())
    current = store.current()
    source, target = _source_and_targets(cfg)
    located = store.located_keys(current)
    new = sorted(_label(*nk) for nk in source if _label(*nk) not in located)
    stale: Counter = Counter()
    layout: dict[str, dict[str, list[str]]] = {}
    images = 0
    for unit in current["units"].values():
        values = target(unit["locale"])
        images += len(unit.get("tiles", []))
        for occ in unit.get("occurrences", []):
            nk = (occ.get("namespace") or "", occ.get("key") or "")
            if nk not in source:
                stale["removed"] += 1
                continue
            for reason in stale_reasons(occ, source_text=source[nk], target_text=values.get(nk)):
                stale[reason] += 1
            for finding in occ.get("findings", []):
                layout.setdefault(unit["locale"], {}).setdefault(finding["kind"], []).append(_label(*nk))
    return {
        "strings": len(source), "located": len(located & {_label(*nk) for nk in source}),
        "new": len(new), "newExamples": new[:20], "stale": sum(stale.values()), "staleBy": dict(stale),
        "images": images, "pages": sorted({u["page"] for u in current["units"].values()}),
        "layout": {loc: {kind: sorted(set(keys)) for kind, keys in kinds.items()}
                   for loc, kinds in layout.items()},
        "updated": current.get("updated"),
    }


def _spawn(cfg: ProjectConfig, script: Path, args: list[str], store: ScreenStore, *, wait: bool) -> OpResult:
    target = (["--config", str(cfg.config_path)] if getattr(cfg, "config_path", None)
              else ["--project", cfg.name])
    cmd = [sys.executable, str(script), *target, *args]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    if wait:
        proc = subprocess.run(cmd, cwd=str(script.parent), env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", check=False)
        out = ((proc.stdout or "") + (proc.stderr or "")).strip()
        lines = out.splitlines()[-40:] or [f"exit {proc.returncode}"]
        if proc.returncode != 0 and "playwright" in out.lower():
            lines.append("install Playwright and Chromium for experiments (ADR-27): extra e2e")
        return _result(proc.returncode == 0, lines[-1], lines=lines,
                       data={"exit": proc.returncode, "counts": screen_counts(cfg, store)},
                       code=proc.returncode)
    store.root.mkdir(parents=True, exist_ok=True)
    log = open(store.root / "capture.log", "w", encoding="utf-8")  # noqa: SIM115 - handed to the child
    kwargs: dict = {"cwd": str(script.parent), "env": env, "stdout": log, "stderr": subprocess.STDOUT,
                    "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000008  # DETACHED_PROCESS
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(cmd, **kwargs)  # noqa: S603 - the engine's own script
    log.close()
    summary = f"capture started (pid {proc.pid}); follow it with capture-screens status"
    return _result(True, summary, data={"pid": proc.pid, "log": str(store.root / "capture.log")})


def _findings_file(cfg: ProjectConfig, store: ScreenStore) -> tuple[Path, int]:
    """The current set's layout findings as ADR-27 JSONL, for ``ingest-visual``."""
    rows = []
    for unit in store.current()["units"].values():
        tiles = {t["id"]: t for t in unit.get("tiles", [])}
        for occ in unit.get("occurrences", []):
            tile = tiles.get(occ.get("tile"))
            for finding in occ.get("findings", []):
                reason = crawl_kind_to_reason(finding["kind"])
                if not reason:
                    continue
                px = f" by {finding['px']}px" if finding.get("px") else ""
                rows.append({
                    "schema_version": SCHEMA_VERSION, "locale": unit["locale"], "screen": unit["page"],
                    "reason": reason, "message": f"{finding['kind']}{px} on {unit['page']}",
                    "namespace": occ.get("namespace") or None, "key": occ.get("key"),
                    "selector": occ.get("selector"), "source": "capture",
                    "screenshot": f"screens:{tile['image']}" if tile else None,
                    "region": (occ.get("regions") or [None])[0],
                    "ts": unit.get("captured"),
                })
    path = store.root / "findings.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path, len(rows)


def op_capture_screens(cfg: ProjectConfig, req: CaptureScreensRequest) -> OpResult:
    action = (req.action or "status").strip()
    if action not in ACTIONS:
        return _result(False, f"unknown action {action!r} ({'|'.join(ACTIONS)})", code=2)
    store = ScreenStore(cfg.data_root())
    running = _running(store)
    last = (store.runs() or [None])[0]

    if action == "status":
        counts = screen_counts(cfg, store)
        lines = [
            f"{counts['located']} of {counts['strings']} strings have a screenshot; "
            f"{counts['new']} new, {counts['stale']} outdated, {counts['images']} images",
        ]
        progress = run_progress(last)
        if last:
            done = sum(1 for u in last["units"] if u["status"] == "done")
            lines.append(f"last run {last['id']}: {last['status']}, {done}/{len(last['units'])} pages done"
                         + (" (running)" if running else ""))
            if running and progress:
                lines.append("  " + progress_line(progress))
        waiting = store.waiting()
        for req_ in waiting:
            lines.append(f"waiting {req_['id']}: {req_['mode']} pages={','.join(req_['pages']) or 'all'} "
                         f"locales={','.join(req_['locales']) or 'default'}")
        for locale, kinds in sorted(counts["layout"].items()):
            keys = sorted({k for ks in kinds.values() for k in ks})
            lines.append(f"{locale}: layout problems in {len(keys)} string(s): "
                         + ", ".join(f"{kind} {len(v)}" for kind, v in sorted(kinds.items())))
            if locale == cfg.source_locale:
                lines.append("  already in the source language: a design (CSS) issue, not a translation one")
                continue
            if kinds.get("fallback"):
                lines.append(f"  untranslated on screen: llm-localizator translate {cfg.name} --locales {locale}")
            fit = sorted({k for kind, ks in kinds.items() if kind != "fallback" for k in ks})
            if fit:
                lines.append(f"  shorten: llm-localizator improve {cfg.name} --locales {locale} "
                             + " ".join(f"--keys {k}" for k in fit[:10]))
        qa = getattr(cfg, "qa", None)
        return _result(True, lines[0], lines=lines, data={
            "counts": counts, "running": bool(running), "run": last,
            "progress": progress if running else None, "waiting": waiting,
            "resumable": bool(store.last_unfinished()) and not running,
            "qaPages": list(qa.pages) if qa else [], "source": cfg.source_locale,
            "locales": [cfg.source_locale, *cfg.targets], "active": cfg.active_targets(),
            "script": capture_script(cfg) is not None,
        })

    if action == "stop":
        if not running:
            return _result(False, "no capture is running")
        store.request_stop(running["id"])
        return _result(True, f"stop requested for run {running['id']}; it ends after the current page")

    if action == "note":
        if not req.page:
            return _result(False, "note needs --page (and --step for a state after clicks)", code=2)
        note = store.set_note(req.page, req.step, req.title, req.description, by=req.by)
        sid = f"{req.page}#{int(req.step or 0)}"
        return _result(True, f"{sid}: {'note saved' if note else 'note removed'}",
                       data={"screen": sid, "note": note})

    if action == "dequeue":
        if not store.dequeue(req.request):
            return _result(False, f"no waiting request {req.request!r}")
        return _result(True, f"removed waiting request {req.request}", data={"waiting": store.waiting()})

    if action == "merge":
        run = store.last_unfinished()
        if not run:
            return _result(False, "no stopped run to merge")
        store.merge(run)
        return _result(True, f"merged {run.get('merged', 0)} finished page(s) of run {run['id']}")

    if action == "prune":
        removed = store.prune()
        return _result(True, f"removed {removed['runs']} old run(s) and {removed['images']} image(s)",
                       data=removed)

    if action == "ingest":
        from .ingest_visual import op_ingest_visual

        path, n = _findings_file(cfg, store)
        if not n:
            return _result(True, "no layout findings to send to the review queue")
        result = op_ingest_visual(cfg, IngestVisualRequest(path=str(path), dry_run=req.dry_run))
        result.command = "capture-screens"
        return result

    # start / resume
    if running and action == "start" and req.queue:
        mode = (req.mode or "all").strip()
        if mode not in MODES:
            return _result(False, f"unknown mode {mode!r} ({'|'.join(MODES)})", code=2)
        entry, position, merged = store.enqueue(mode, list(req.pages or []), list(req.locales or []), by=req.by)
        if not _running(store) and store.dequeue(entry["id"]):
            # The capture ended while this was queued, so nobody would pick it up: start it now instead.
            return op_capture_screens(cfg, CaptureScreensRequest(
                action="start", mode=mode, pages=entry["pages"] or None, locales=entry["locales"] or None,
                k=req.k, quality=req.quality, serve=req.serve, wait=req.wait, by=req.by))
        summary = (f"already waiting (position {position})" if merged
                   else f"queued (position {position}); it starts when run {running['id']} finishes")
        return _result(True, summary, data={"queued": entry, "position": position, "merged": merged,
                                            "waiting": store.waiting()})
    if running:
        return _result(False, f"run {running['id']} is still running; stop it first, or add --queue", code=2)
    if getattr(cfg, "qa", None) is None:
        return _result(False, f"{cfg.name}: no [qa] section in .llm-localize.toml (ADR-119)", code=2)
    script = capture_script(cfg)
    if script is None:
        return _result(False, "experiments/visual_qa/capture_keys.py not found (dev checkout needed, ADR-27)",
                       code=2)
    if action == "resume":
        run = store.last_unfinished()
        if not run:
            return _result(False, "nothing to resume")
        return _spawn(cfg, script, ["--resume", run["id"]], store, wait=req.wait)
    mode = (req.mode or "all").strip()
    if mode not in MODES:
        return _result(False, f"unknown mode {mode!r} ({'|'.join(MODES)})", code=2)
    args = ["--mode", mode, "--k", str(int(req.k or 2)), "--quality", str(int(req.quality or 0))]
    if req.pages:
        args += ["--pages", ",".join(req.pages)]
    if req.locales:
        args += ["--locales", ",".join(req.locales)]
    if req.keys:
        args += ["--keys", ",".join(req.keys)]
    if not req.serve:
        args.append("--no-serve")
    return _spawn(cfg, script, args, store, wait=req.wait)


def progress_line(progress: dict) -> str:
    """``pl /app/settings: capturing state 2 of 5 · 40% · about 3 min left``."""
    phase = {"keys": "finding strings", "capture": "capturing state", "layout": "checking layout",
             "start": "opening"}.get(progress.get("phase") or "", progress.get("phase") or "")
    where = " ".join(str(x) for x in (progress.get("locale"), progress.get("page")) if x)
    if progress.get("phase") == "capture" and progress.get("steps"):
        phase += f" {int(progress.get('step') or 0) + 1} of {progress['steps']}"
    bits = [f"{where}: {phase}" if where else phase, f"{int(progress['fraction'] * 100)}%"]
    if progress.get("eta") is not None:
        eta = int(progress["eta"])
        bits.append(f"about {max(1, round(eta / 60))} min left" if eta >= 90 else f"about {eta} s left")
    return " · ".join(b for b in bits if b)
