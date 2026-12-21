"""WP-2410: the window's one tooltip, driven with a real pointer and keyboard.

Every tooltip is a control's ``title``, and ``gui/src/next/Tooltip.svelte``
draws it. jsdom has no hover and no layout, so what a person meets is asked of
a browser: the wait, the shortcut, where the tip lands, that the browser's own
tooltip never doubles it, and that the ``title`` comes back. Firefox is asked
too where it is cached, since it alone decides which events a disabled control
sends.
"""

from __future__ import annotations

import re

import pytest

from tests.test_gui_layout_browser import _keep_no_edits, _serve

playwright = pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

TIP = ".windowtip.placed"


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    httpd, _client = _serve(tmp_path_factory, "tooltip")
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/"
    finally:
        httpd.shutdown()


@pytest.fixture(scope="module", params=["chromium", "firefox"])
def browser(request):
    with sync_playwright() as p:
        try:
            handle = (p.chromium.launch(executable_path=_chromium() or None)
                      if request.param == "chromium" else p.firefox.launch())
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no {request.param} to drive: {exc}")
        yield handle
        handle.close()


def _open(browser, url: str, width: int, height: int = 900):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    _keep_no_edits(page)
    page.goto(url)
    page.wait_for_selector("[role=tab]")
    page.wait_for_selector("button.findings")
    return page


def _inside(page) -> None:
    box = page.locator(TIP).bounding_box()
    size = page.viewport_size
    assert box["x"] >= 0 and box["y"] >= 0, box
    assert box["x"] + box["width"] <= size["width"], box
    assert box["y"] + box["height"] <= size["height"], box


def test_a_short_hover_shows_the_words_and_the_shortcut(browser, gui):
    page = _open(browser, gui, 1280)
    console = page.locator("footer button.console")
    title = console.get_attribute("title")
    console.hover()
    assert page.locator(TIP).count() == 0, "it waits for a short hover"
    expect(page.locator(TIP)).to_have_count(1)
    expect(page.locator(f"{TIP} .words")).to_have_text("Show the console and history")
    expect(page.locator(f"{TIP} kbd")).to_have_text(re.compile(r"^(⌘|Ctrl\+)J$"))
    _inside(page)
    # above its button, since the status bar is the window's last line
    assert page.locator(TIP).bounding_box()["y"] < console.bounding_box()["y"]
    # the browser has nothing of its own to draw over it
    assert console.get_attribute("title") == ""
    # the next control of a sweep shows at once
    page.locator("footer button.findings").hover()
    expect(page.locator(f"{TIP} .words")).to_contain_text("Show the report", timeout=300)
    assert console.get_attribute("title") == title
    page.mouse.move(640, 400)
    expect(page.locator(TIP)).to_have_count(0)
    assert not page.errors
    page.close()


def test_the_words_follow_a_click_and_a_key_puts_them_away(browser, gui):
    page = _open(browser, gui, 1280)
    console = page.locator("footer button.console")
    console.click()
    expect(page.locator(TIP)).to_have_count(0)
    # the click turned the button to Hide while the tip held its title
    page.mouse.move(640, 300)
    assert console.get_attribute("title").startswith("Hide the console")
    console.hover()
    expect(page.locator(f"{TIP} .words")).to_have_text("Hide the console and history")
    page.keyboard.press("Escape")
    expect(page.locator(TIP)).to_have_count(0)
    console.click()
    page.close()


def test_the_keyboard_shows_it_at_once(browser, gui):
    page = _open(browser, gui, 1280)
    page.locator(".segmented button.staged").focus()
    page.keyboard.press("Shift+Tab")
    expect(page.locator(f"{TIP} .words")).to_contain_text("Refine every ticked parameter together", timeout=300)
    focused = page.evaluate("document.activeElement.getAttribute('aria-describedby')")
    assert focused == "window-tip"
    page.keyboard.press("Tab")
    expect(page.locator(f"{TIP} .words")).to_contain_text("Run the project's plan")
    assert page.locator(TIP).count() == 1
    page.close()


def test_a_field_keeps_its_name_and_a_label_shows_its_fields_tip(browser, gui):
    """A blanked title must not rename the control: `aria-label` is lent only
    where the title was the one name it had."""
    page = _open(browser, gui, 1280)
    page.get_by_role("button", name="Settings").click()
    dark = page.get_by_role("radio", name="Dark")
    dark.hover()
    expect(page.locator(f"{TIP} .words")).to_have_text("Use the dark theme")
    expect(page.get_by_role("radio", name="Dark")).to_have_count(1)
    # over the dialog, not under its backdrop
    assert page.evaluate("""() => {
      const t = document.querySelector('.windowtip'), r = t.getBoundingClientRect();
      t.style.pointerEvents = 'auto';
      return t.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)); }""")
    page.close()


def test_the_rail_names_every_tab_beside_it(browser, gui):
    page = _open(browser, gui, 800)
    rail = page.locator("nav.rail")
    names = [t.get_attribute("aria-label") for t in rail.get_by_role("tab").all()]
    assert names == ["Pattern", "Peaks", "Background", "Structure",
                     "Parameters", "Interactive", "Plan", "Text", "Agent"]
    for name in names:
        tab = rail.get_by_role("tab", name=name)
        tab.hover()
        expect(page.locator(f"{TIP} .words")).to_contain_text(name)
        box = page.locator(TIP).bounding_box()
        assert box["x"] >= rail.bounding_box()["x"] + rail.bounding_box()["width"] - 1, name
        _inside(page)
    page.close()
