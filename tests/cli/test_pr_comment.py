"""``validate --format github-pr``: the pull request comment (GAM-10 P18)."""

from __future__ import annotations

from llm_localizator.cli.pr_comment import MAX_LISTED, render_pr_comment


def _finding(check: str, severity: str, locale: str, key: str, message: str = "m") -> dict:
    return {"check": check, "severity": severity, "locale": locale, "namespace": "", "key": key, "message": message}


def test_clean_run_is_one_line() -> None:
    text = render_pr_comment({"checkedKeys": 40, "checkedLocales": ["pl", "de"], "errors": 0, "warnings": 0, "findings": []})
    assert "✅" in text and "Clean: 40 keys across 2 locale(s)." in text and "|" not in text


def test_errors_are_counted_per_locale_and_check_with_a_fix() -> None:
    findings = [_finding("V02", "error", "pl", "a", "missing placeholders ['n']"),
                _finding("V06", "warning", "pl", "b"), _finding("V02", "error", "de", "c")]
    text = render_pr_comment({"checkedKeys": 9, "checkedLocales": ["pl", "de"], "errors": 2, "warnings": 1,
                              "findings": findings})
    assert "❌" in text and "**2 error(s)**" in text
    assert "| de | 1 | 0 |" in text and "| pl | 1 | 1 |" in text
    assert "| V02 | 2 | Keep every placeholder" in text
    assert "`V02` `pl/a`: missing placeholders ['n']" in text


def test_long_lists_are_cut_and_pipes_escaped() -> None:
    findings = [_finding("V02", "error", "pl", f"k{i}", "a|b") for i in range(MAX_LISTED + 5)]
    text = render_pr_comment({"checkedKeys": 1, "checkedLocales": ["pl"], "errors": len(findings), "warnings": 0,
                              "findings": findings})
    assert "and 5 more" in text and "a\\|b" in text
