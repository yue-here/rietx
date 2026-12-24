"""WP-2368: the Background graph's band on a Pawley fit, in a real browser.

The band is the last fit's own data-only esd. A pending hold takes it away, as
applying the hold would, and releasing the hold brings it back. Before a fit
has measured one in this session the title line says "No band yet". Every press
is a real mouse click, and none may move a place in the graph (WP-2123). Where
the graphs are too narrow for the title line's controls, they take a second row
and none is cut.

Skips where playwright or a cached chromium is missing, CI included.
"""

from __future__ import annotations

import pytest

from rietx.gui import GuiSession
from rietx.project import Project
from tests.test_gui_background import PAWLEY_STAGES, _pawley_project, _stages
from tests.test_gui_server import Client, _start

pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_gui_layout_browser import (  # noqa: E402
    CUT,
    NEXT_GRAPHS,
    PAINTED,
    SNAP,
    _frames,
    _moved,
    _open_window,
)
from tests.test_watch_browser import _chromium  # noqa: E402

BAND = '.gctl .vg:has([aria-label="Band"])'
#: the px left on the title line to the right of its words
ROOM = """() => {
  const line = document.querySelector('.bggraph .gtitle'), ink = document.createRange();
  ink.selectNodeContents(line.querySelector('span'));
  return line.getBoundingClientRect().right - ink.getBoundingClientRect().right; }"""

#: a graph's title line once the graph has drawn
TITLE_LINES = {"Structure": ".structgraph .gtitle b", "Peaks": ".peaksgraph .gctl button >> nth=0",
               "Background": ".bggraph .gctl button >> nth=0"}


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


def test_a_reopened_pawley_curve_says_no_band_yet_until_refined(tmp_path):
    _pawley_project(tmp_path).fit(plan=_stages(*PAWLEY_STAGES))
    project = Project.open(tmp_path / "pawley.rex")
    httpd = _start(GuiSession(project, state_dir=tmp_path / "state"))
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(executable_path=_chromium() or None)
            except Exception as exc:  # no browser on this machine: not a failure
                pytest.skip(f"no chromium to drive: {exc}")
            page = _open_window(browser, httpd.link)
            _press(page, 'section.graphs .tabs [role="tab"]:text-is("Background")')
            title = page.locator(".bggraph .gtitle")
            assert title.inner_text().strip() == "No band yet"
            # the text above reads the same when cut, so the ink is measured too
            assert page.evaluate(ROOM) >= 0
            before = page.evaluate(SNAP, NEXT_GRAPHS)

            # a pending hold says Preview alone, and nothing moves for the words
            chip = 'button[aria-label="Hold term 1"]'
            _press(page, chip)
            assert title.inner_text().strip() == "Preview"
            assert not _moved(before, page.evaluate(SNAP, NEXT_GRAPHS))
            _press(page, chip)
            assert title.inner_text().strip() == "No band yet"

            project.fit(plan=_stages(*PAWLEY_STAGES))
            page.reload()
            page.wait_for_selector(".legend .gut")
            _press(page, 'section.graphs .tabs [role="tab"]:text-is("Background")')
            assert page.locator('[aria-label="Band"] button').first.is_enabled()
            assert title.inner_text().strip() == ""
            assert not page.errors, page.errors
            browser.close()
    finally:
        httpd.shutdown()


@pytest.mark.parametrize("density", ["default", "reading", "compact"])
def test_no_control_on_a_title_line_is_cut_at_any_window_width(tmp_path, density):
    """The model panel opens at a fixed width, so a narrower window takes the
    room from the graphs: at 1280 px and below the Band buttons were cut.
    Background, Peaks and Structure share the line, so each is measured."""
    _pawley_project(tmp_path).fit(plan=_stages(*PAWLEY_STAGES))
    project = Project.open(tmp_path / "pawley.rex")
    httpd = _start(GuiSession(project, state_dir=tmp_path / "state"))
    client = Client(httpd.server_address[1], httpd.key.value)
    status, out = client.post("/api/settings", {"ui": {"density": density}})
    assert status == 200, out
    band = '[aria-label="Band"] button'
    cut = {}

    def tab(page, name):
        page.get_by_role("tab", name=name, exact=True).locator("visible=true").click()
        page.mouse.move(5, 5)
        page.locator(TITLE_LINES[name]).wait_for(state="attached")
        _frames(page, 4)

    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(executable_path=_chromium() or None)
            except Exception as exc:  # no browser on this machine: not a failure
                pytest.skip(f"no chromium to drive: {exc}")
            page = _open_window(browser, httpd.link)
            assert page.evaluate("document.documentElement.dataset.density") == density
            for refined in (False, True):
                if refined:
                    project.fit(plan=_stages(*PAWLEY_STAGES))
                    page.set_viewport_size({"width": 1440, "height": 900})
                    page.reload()
                    page.wait_for_selector(".legend .gut")
                for width in (1440, 1366, 1280, 1024, 760):
                    page.set_viewport_size({"width": width, "height": 900})
                    for name in ("Structure", "Peaks", "Background"):
                        tab(page, name)
                        cut[refined, width, name] = page.evaluate(CUT)
                    if not refined:
                        page.locator(".bggraph .gtitle", has_text="No band yet").wait_for(state="attached")
                        cut[refined, width, "Background"] = page.evaluate(CUT)
                        # the state's coming and going moves no control
                        before = page.evaluate(SNAP, NEXT_GRAPHS)
                        chip = 'button[aria-label="Hold term 1"]'
                        _press(page, chip)
                        assert not _moved(before, page.evaluate(SNAP, NEXT_GRAPHS)), width
                        _press(page, chip)
                        continue
                    page.locator(f"{band}:not([disabled])").first.wait_for()
                    for k in (1, 2, 0):
                        page.locator(band).nth(k).click(timeout=5000)
                        assert page.locator(band).nth(k).get_attribute("aria-pressed") == "true", (width, k)
            assert not page.errors, page.errors
            browser.close()
    finally:
        httpd.shutdown()
    assert not {k: v for k, v in cut.items() if v}
