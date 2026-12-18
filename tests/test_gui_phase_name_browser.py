"""WP-2378: every place on the rebuilt page names a phase by the model's own name.

The maintainer's second review page (2026-12-17) caught the Interactive tab heading
fluorapatite's sliders "Phase 1" after a History checkout, while Parameters said
"fluorapatite". The Interactive tab read the names off the last fit's reflection
ticks, and a checkout leaves no fit to draw, so no ticks. Parameters reads the
structure. Both now read the structure. This file checks out a node with a real
right-click in History and reads the Interactive tab's heading.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing, as its siblings do. That includes CI.
"""

from __future__ import annotations

import re

import pytest

from tests.test_gui_layout_browser import _keep_no_edits, _serve
from tests.test_gui_server import _wait_idle

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


def _model_tab(page, name: str) -> None:
    page.locator("section.model .tabs [role=tab]").filter(
        has_text=re.compile(rf"^{re.escape(name)}")).first.click()


def test_a_checkout_leaves_the_interactive_tab_naming_the_phase(browser, tmp_path_factory):
    httpd, client = _serve(tmp_path_factory, "phase-name")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/next"
    status, structure = client.get("/api/structure")
    assert status == 200, structure
    name = structure["structure"]["phases"][0]["name"]
    assert name and not re.fullmatch(r"Phase \d+", name), name
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("dialog", lambda dialog: dialog.dismiss())
    _keep_no_edits(page)
    try:
        page.goto(url)
        page.wait_for_selector("section.model .tabs button")
        page.evaluate("document.fonts.ready")
        heads = page.locator("section.model .interactive h3.grp")

        _model_tab(page, "Interactive")
        page.wait_for_function(
            "n => [...document.querySelectorAll('section.model .interactive h3.grp')]"
            ".some((h) => h.textContent.trim() === n)", arg=name, timeout=10000)

        # the scale stage's node is current; make the project's first node current
        before = client.get("/api/history")[1]["head"]
        page.get_by_role("button", name="Show the console", exact=True).click()
        page.locator("section.bottom .tabs [role=tab]").filter(
            has_text=re.compile(r"^History")).first.click()
        page.get_by_role("group", name="History view").get_by_role(
            "button", name="Table", exact=True).click()
        rows = page.locator("table.hist tbody tr[data-node]")
        rows.first.wait_for()
        target = page.locator(f'table.hist tbody tr[data-node]:not([data-node="{before}"])').last
        target.scroll_into_view_if_needed()
        target.click(button="right")
        page.locator("[role=menu] [role^=menuitem]").filter(
            has_text=re.compile(r"^\s*Make current")).first.click()
        for _ in range(100):
            if client.get("/api/history")[1]["head"] != before:
                break
            page.wait_for_timeout(100)
        _wait_idle(client)
        assert client.get("/api/history")[1]["head"] != before

        # the checkout leaves no fit: the Pattern graph draws the data alone,
        # from the curves the Interactive tab's names were read off
        page.locator("section.graphs").get_by_text("Observed pattern", exact=True).wait_for()
        page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        _model_tab(page, "Parameters")
        _model_tab(page, "Interactive")
        heads.nth(1).wait_for()
        titles = [t.strip() for t in heads.all_text_contents()]
        assert name in titles, titles
        assert not any(re.fullmatch(r"Phase \d+", t) for t in titles), titles
        assert not errors, errors
    finally:
        page.close()
        httpd.shutdown()
