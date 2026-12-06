"""In-app navigation keeps the picked project and the hash; Home scrolls."""

from __future__ import annotations


def test_navigation_keeps_project_and_hash(ui) -> None:
    page = ui.page
    page.goto(f"{ui.base}/app")
    page.wait_for_selector("#project-select option[value='dst']", state="attached")
    page.select_option("#project-select", "dst")
    page.evaluate("window.llmNavigate('/app/settings#locales')")
    page.wait_for_selector(".settings-tab.is-active[data-tab='locales']")
    assert page.input_value("#project-select") == "dst"
    assert page.url.endswith("#locales")


def test_home_scrolls_when_content_is_taller_than_window(ui) -> None:
    page = ui.page
    page.set_viewport_size({"width": 1100, "height": 360})
    page.goto(f"{ui.base}/app")
    page.wait_for_selector(".home-sync button")
    moved = page.evaluate(
        "() => { const s = document.querySelector('.page-scroll'); s.scrollTop = 9999; return s.scrollTop; }")
    assert moved > 0


def test_sync_previews_records_and_repaints(ui) -> None:
    page = ui.page
    page.goto(f"{ui.base}/app")
    page.click(".home-sync button")
    page.click(".home-sync-result .btn-primary")
    page.wait_for_selector(".home-sync button")
    page.wait_for_function("() => !document.querySelector('.home-sync-result .btn-primary')")
    page.click(".home-sync button")
    page.wait_for_selector(".home-sync-result :text('Nothing new to record.')")
    assert page.locator(".home-sync").count() == 1
    assert not ui.errors
