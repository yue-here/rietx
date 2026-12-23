"""WP-2368: the Background graph's band on a Pawley fit, in a real browser.

The band is the last fit's own data-only esd. A pending hold takes it away, as
applying the hold would, and releasing the hold brings it back. Every press is
a real mouse click, and none may move a place in the graph (WP-2123).

Skips where playwright or a cached chromium is missing, CI included.
"""

from __future__ import annotations

import pytest

from rietx.gui import GuiSession
from tests.test_gui_background import PAWLEY_STAGES, _pawley_project, _stages
from tests.test_gui_server import _start

pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_gui_layout_browser import (  # noqa: E402
    NEXT_GRAPHS,
    PAINTED,
    SNAP,
    _frames,
    _moved,
    _open_window,
)
from tests.test_watch_browser import _chromium  # noqa: E402

BAND = '.gctl .vg:has([aria-label="Band"])'


def _press(page, selector: str) -> int:
    """Click, wait for the band's answer to be drawn, and count the paint."""
    with page.expect_response(lambda r: "/api/background" in r.url, timeout=60000):
        page.locator(selector).click()
    page.wait_for_timeout(400)
    _frames(page, 4)
    return max(page.evaluate(PAINTED))


def test_a_pawley_band_leaves_with_a_pending_hold_and_returns(tmp_path):
    project = _pawley_project(tmp_path)
    project.fit(plan=_stages(*PAWLEY_STAGES))
    httpd = _start(GuiSession(project, state_dir=tmp_path / "state"))
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(executable_path=_chromium() or None)
            except Exception as exc:  # no browser on this machine: not a failure
                pytest.skip(f"no chromium to drive: {exc}")
            page = _open_window(browser, httpd.link)
            whole = _press(page, 'section.graphs .tabs [role="tab"]:text-is("Background")')
            tip = page.locator(BAND).get_attribute("title")
            assert tip.startswith("How firmly the data alone fix the curve"), tip
            before = page.evaluate(SNAP, NEXT_GRAPHS)

            chip = 'button[aria-label="Hold term 1"]'
            bare = _press(page, chip)
            assert bare < whole
            tip = page.locator(BAND).get_attribute("title")
            assert tip.startswith("No band until the next Refine."), tip
            assert page.locator('[aria-label="Band"] button').first.is_disabled()
            assert not _moved(before, page.evaluate(SNAP, NEXT_GRAPHS))

            assert _press(page, chip) == whole
            assert page.locator('[aria-label="Band"] button').first.is_enabled()
            assert not page.errors, page.errors
            browser.close()
    finally:
        httpd.shutdown()
