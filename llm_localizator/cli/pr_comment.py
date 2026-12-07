"""``validate --format github-pr``: one Markdown comment a CI job can post on a pull request."""

from __future__ import annotations

from collections import Counter

from ..core.repair_hints import repair_hint

MAX_LISTED = 20


def _cell(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_pr_comment(data: dict) -> str:
    """Markdown for ``op_validate`` ``data``: status line, counts per locale and check, the first findings."""
    findings = list(data.get("findings") or [])
    errors, warnings = int(data.get("errors") or 0), int(data.get("warnings") or 0)
    keys, locales = data.get("checkedKeys", 0), len(data.get("checkedLocales") or [])
    if errors:
        head = f"**{errors} error(s)** and {warnings} warning(s) in {keys} keys across {locales} locale(s)."
        icon = "❌"
    elif warnings:
        head = f"{warnings} warning(s), no errors, in {keys} keys across {locales} locale(s)."
        icon = "⚠️"
    else:
        head = f"Clean: {keys} keys across {locales} locale(s)."
        icon = "✅"
    lines = [f"### {icon} llm-localizator validate", "", head, ""]
    if not findings:
        return "\n".join(lines) + "\n"

    per_locale: Counter[tuple[str, str]] = Counter((f.get("locale", ""), f.get("severity", "")) for f in findings)
    locales_seen = sorted({loc for loc, _ in per_locale})
    lines += ["| Locale | Errors | Warnings |", "|---|---:|---:|"]
    for loc in locales_seen:
        lines.append(f"| {_cell(loc)} | {per_locale[(loc, 'error')]} | {per_locale[(loc, 'warning')]} |")

    per_check = Counter(f.get("check", "") for f in findings)
    lines += ["", "| Check | Count | Fix |", "|---|---:|---|"]
    for check, count in sorted(per_check.items(), key=lambda kv: (-kv[1], kv[0])):
        hint = repair_hint(check)
        lines.append(f"| {_cell(check)} | {count} | {_cell(hint['hint']) if hint else ''} |")

    ordered = sorted(findings, key=lambda f: (f.get("severity") != "error", f.get("locale", ""), f.get("key", "")))
    shown = ordered[:MAX_LISTED]
    lines += ["", "<details><summary>First findings</summary>", ""]
    for f in shown:
        ns = f"{f['namespace']}." if f.get("namespace") else ""
        lines.append(f"- `{f.get('check', '')}` `{f.get('locale', '')}/{ns}{f.get('key', '')}`: {_cell(f.get('message', ''))}")
    if len(ordered) > len(shown):
        lines.append(f"- … and {len(ordered) - len(shown)} more (run `llm-localizator validate` locally)")
    lines += ["", "</details>", ""]
    return "\n".join(lines)
