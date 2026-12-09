"""Argparse builders: quality, validate, ingest-visual."""

from __future__ import annotations

import argparse

from .common import _csv, add_project_args, _positive_int


def _add_quality(sub: argparse._SubParsersAction) -> None:
    """Subcommands: quality."""
    q = sub.add_parser(
        "quality",
        help="One-shot quality report for a project or for message files (no registration)",
        description=(
            "Run every catalogue check, and optionally the LLM scorer, and print a "
            "per-locale report. With --path-template it works on files you name and "
            "writes nothing to them."
        ),
    )
    add_project_args(q)
    q.add_argument("--path-template", default=None, metavar="TEMPLATE",
                   help="Message files relative to --root, with {locale} and optionally "
                        "{namespace}. Without it the project config is used.")
    q.add_argument("--root", default=None, metavar="DIR",
                   help="Directory the path template is relative to (default: current directory)")
    q.add_argument("--catalog-format", default=None, metavar="NAME",
                   help="Catalogue adapter for --path-template (default: json-nested)")
    q.add_argument("--source", default=None, metavar="CODE",
                   help="Source locale for --path-template")
    q.add_argument("--target", dest="targets", action="append", default=None, metavar="CODE",
                   help="Target locale for --path-template; repeatable")
    q.add_argument("--locale", action="append", dest="locales", metavar="CODE",
                   help="Restrict the report to this locale; repeatable")
    q.add_argument("--score", action="store_true",
                   help="Also score translations with the judge model (needs Ollama; cloud rules apply)")
    q.add_argument("--model", default=None, help="Judge model for --score")
    q.add_argument("--limit", type=_positive_int, default=50,
                   help="Findings to list in text output (default 50)")
    q.add_argument("--format", dest="fmt", choices=["text", "json"], default="text",
                   help="Output format")


def _add_validate(sub: argparse._SubParsersAction) -> None:
    """Subcommands: validate."""
    v = sub.add_parser(
        "validate",
        help="Check catalogues for ICU, plural, glossary, and staleness problems (no LLM)",
        description="Run every catalogue check. Needs no Ollama, no GPU, and no network.",
    )
    add_project_args(v)
    v.add_argument("--locale", action="append", dest="locales", metavar="CODE",
                   help="Restrict to this locale; repeatable. Default: all configured targets.")
    v.add_argument("--namespace", default=None, help="Restrict to a single namespace")
    v.add_argument("--format", dest="fmt", choices=["text", "github", "github-pr", "json", "sarif"], default="text",
                   help="Output format. 'github' emits workflow annotations; 'github-pr' prints one "
                        "Markdown summary to post as a pull request comment; 'sarif' prints SARIF 2.1.0 "
                        "for Code Scanning.")
    v.add_argument("--strict", action="store_true",
                   help="Treat warnings as errors (exit 1 instead of 2)")
    v.add_argument("--check-expansion", action="store_true",
                   help="Also run the V14 expansion-band check. Off by default: it "
                        "compares character counts against bands authored for rendered "
                        "width, which is very noisy for Arabic and CJK. "
                        "--semantic turns this on as well.")
    v.add_argument("--check-numbers", action="store_true",
                   help="Also run V38, the locale number and date-order check. "
                        "Off by default.")
    v.add_argument("--diff-only", action="store_true",
                   help="Skip keys that validated clean last run with identical "
                        "text, context, state and check flags. Keys with findings "
                        "are always re-checked.")
    v.add_argument("--semantic", action="store_true",
                   help="Also run semantic advisory checks (V17 whitespace parity, "
                        "V21 script family, V22 maxChars, V23 word-count band, "
                        "V24 fullKey coherence, V30/V31 catalogue coherence).")
    v.add_argument("--diff-scope", nargs="*", default=None, metavar="FILE",
                   help="Only check namespaces touching these files. With no arguments, "
                        "reads the list from stdin (one path per line).")
    v.add_argument(
        "--changed-only", action="store_true",
        help="Same as --diff-scope with the current git change list "
             "(working tree + staged; optional --since)",
    )
    v.add_argument(
        "--since", default=None, metavar="REF",
        help="With --changed-only, also include files changed since this git ref",
    )
    v.add_argument("--unused", action="store_true",
                   help="Also report V41: source keys that no scanned code references. "
                        "Needs [scan] adapter and src_dirs; runs the source scanner, so "
                        "it is off by default. Keys matching [scan] unused_allow are "
                        "skipped. A warning; --strict makes it fail.")
    v.add_argument("--quiet", action="store_true", help="Print only the summary line")
    v.add_argument(
        "--write-flags",
        action="store_true",
        help="Append V13 (and V06) findings to the project's flags file for improve",
    )
    v.add_argument(
        "--flag-checks",
        default="V13",
        metavar="LIST",
        help="Comma-separated check ids to flag with --write-flags (default: V13)",
    )
    v.add_argument(
        "--check-layout",
        action="store_true",
        help="Advisory V28 layout QA when a screenshot is attached via context "
             "screen/image (maxChars, expansion, script, PNG heuristics).",
    )


def _add_capture_screens(sub: argparse._SubParsersAction) -> None:
    """Subcommands: capture-screens."""
    cs = sub.add_parser(
        "capture-screens",
        help="Screenshot every string where it is used, with its box and layout checks (ADR-170)",
        description="Runs experiments/visual_qa/capture_keys.py (Playwright, ADR-27) over the [qa] pages. "
                    "Actions: status, start, stop, resume, merge (use a stopped run), prune, ingest "
                    "(layout findings into the review queue), note (a screen's title and description), "
                    "dequeue (drop a waiting request).",
    )
    add_project_args(cs)
    cs.add_argument("action", nargs="?", default="status",
                    choices=["status", "start", "stop", "resume", "merge", "prune", "ingest", "note", "dequeue"])
    cs.add_argument("--mode", choices=["all", "new", "stale"], default="all",
                    help="all pages; only strings without a screenshot; or only outdated ones")
    cs.add_argument("--pages", type=_csv, default=None, help="[qa] pages (path or slug)")
    cs.add_argument("--locales", type=_csv, default=None, help="Default: source + active targets")
    cs.add_argument("--keys", type=_csv, default=None, help="Only tiles showing these namespace.key")
    cs.add_argument("--k", type=int, default=2, help="Stored screenshots per string and locale")
    cs.add_argument("--quality", type=int, default=0, help="0 = lossless WebP, else lossy quality")
    cs.add_argument("--serve", action="store_true", help="Run [qa] start when the app is not up")
    cs.add_argument("--background", action="store_true", help="Start and return; follow with status")
    cs.add_argument("--dry-run", action="store_true", help="ingest: print tickets only")
    cs.add_argument("--queue", action="store_true",
                    help="start: when a capture is running, wait for it instead of refusing")
    cs.add_argument("--page", default="", help="note: the screen's [qa] page")
    cs.add_argument("--step", type=int, default=0, help="note: the click state (0 = page as loaded)")
    cs.add_argument("--title", default="", help="note: screen title (empty title and description delete it)")
    cs.add_argument("--description", default="", help="note: what the screen is for")
    cs.add_argument("--request", default="", help="dequeue: the waiting request id (see status)")
    cs.add_argument("--format", dest="fmt", choices=["text", "json"], default="text")


def _add_ingest_visual(sub: argparse._SubParsersAction) -> None:
    """Subcommands: ingest-visual."""
    iv = sub.add_parser(
        "ingest-visual",
        help="Load consumer visual findings JSONL into the review queue (no LLM)",
        description="See docs/visual-findings.md and ADR-27.",
    )
    add_project_args(iv)
    iv.add_argument(
        "--path",
        default=None,
        help="Findings JSONL path (default: derived from context_dir / [visual] findings_path)",
    )
    iv.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and print tickets without writing the review queue",
    )
