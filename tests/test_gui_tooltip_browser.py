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
        yield httpd.link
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
    page.locator(".actions button.plan").focus()
    page.keyboard.press("Tab")
    expect(page.locator(f"{TIP} .words")).to_contain_text("Choose the plan that Run plan runs", timeout=300)
    focused = page.evaluate("document.activeElement.getAttribute('aria-describedby')")
    assert focused == "window-tip"
    page.keyboard.press("Shift+Tab")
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
                     "Parameters", "Interactive", "Plan", "Text", "History", "Agent"]
    for name in names:
        tab = rail.get_by_role("tab", name=name)
        tab.hover()
        expect(page.locator(f"{TIP} .words")).to_contain_text(name)
        box = page.locator(TIP).bounding_box()
        assert box["x"] >= rail.bounding_box()["x"] + rail.bounding_box()["width"] - 1, name
        _inside(page)
    page.close()


def _picked(page, strip: str) -> str:
    return page.locator(f"[role=tablist][aria-label='{strip}'] [role=tab][aria-selected=true]").evaluate_all(
        "tabs => tabs.map(t => t.getAttribute('aria-label') || t.textContent.trim()).join()")


def test_a_wide_strip_has_the_rails_icons_while_they_fit(browser, gui):
    """The words keep their floor, so the icons are what gives way."""
    page = _open(browser, gui, 1440)
    drawn = "[role=tablist][aria-label='{}'] .icon"
    for strip, n in (("Graphs", 4), ("Model", 6)):
        icons = page.locator(drawn.format(strip))
        assert [i.is_visible() for i in icons.all()] == [True] * n, strip
    wide = {t.inner_text(): t.locator("path").get_attribute("d")
            for t in page.locator("section > .tabs:has(.icon) [role=tab]").all()}
    # at the two floors' sum neither strip has the room, and no word is cut
    page.set_viewport_size({"width": 382 + 470, "height": 900})
    expect(page.locator(drawn.format("Graphs")).first).to_be_hidden()
    assert page.locator("section > .tabs").evaluate_all(
        "s => s.every(e => e.scrollWidth <= e.clientWidth)")
    page.set_viewport_size({"width": 800, "height": 900})
    page.wait_for_selector("nav.rail [role=tab]")
    rail = {t.get_attribute("aria-label"): t.locator("path").get_attribute("d")
            for t in page.locator("nav.rail [role=tab]").all()}
    assert rail == wide, "one picture a tab, wide or narrow"
    page.close()


def test_a_second_click_in_the_rail_hides_the_panel(browser, gui):
    page = _open(browser, gui, 800)
    graphs, model = page.locator("section.graphs"), page.locator("section.model")
    rail = page.locator("nav.rail")
    before = model.bounding_box()["height"]
    pattern = rail.get_by_role("tab", name="Pattern")
    pattern.click()
    expect(graphs).to_be_hidden()
    assert model.bounding_box()["height"] > before + 100, "the model takes the room"
    assert _picked(page, "Graphs") == ""
    pattern.click()
    expect(graphs).to_be_visible()
    assert _picked(page, "Graphs") == "Pattern"
    rail.get_by_role("tab", name="Parameters").click()
    expect(model).to_be_hidden()
    # one always shows: hiding the last brings the other back
    pattern.click()
    expect(graphs).to_be_hidden()
    expect(model).to_be_visible()
    # a short window shows one at a time, so the same click is a switch
    page.set_viewport_size({"width": 800, "height": 480})
    rail.get_by_role("tab", name="Parameters").click()
    expect(graphs).to_be_visible()
    expect(model).to_be_hidden()
    assert not page.errors
    page.close()


@pytest.mark.parametrize("width", [1440, 800])
def test_the_keys_reach_every_tab(browser, gui, width):
    page = _open(browser, gui, width)
    tab = "Control" if "Mac" in page.evaluate("navigator.platform") else "Alt"
    for n, name in enumerate(("Pattern", "Peaks", "Background", "Structure"), 1):
        page.keyboard.press(f"{tab}+{n}")
        assert _picked(page, "Graphs") == name
    for n, name in enumerate(("Interactive", "Plan", "Text", "History", "Parameters")):
        page.keyboard.press(f"{tab}+{6 + n if n < 4 else 5}")
        assert _picked(page, "Model") == name
    # from inside a field, whose typing the chord is not
    page.keyboard.press("/")
    page.keyboard.press(f"{tab}+7")
    assert _picked(page, "Model") == "Plan"
    # an arrow on a focused tab, one Tab stop a strip
    strip = page.get_by_role("tablist", name="Model", exact=True)
    assert strip.locator("[role=tab][tabindex='0']").count() == 1
    strip.locator("[role=tab][aria-selected=true]").focus()
    page.keyboard.press("ArrowDown" if width == 800 else "ArrowRight")
    assert _picked(page, "Model") == "Text"
    page.keyboard.press("Home")
    assert _picked(page, "Model") == "Parameters"
    # the tenth tab is the digit after 9
    page.keyboard.press(f"{tab}+Digit0")
    assert _picked(page, "Model") == "Agent"
    for n, name in ((2, "Report"), (1, "Console")):
        page.keyboard.press(f"{tab}+Shift+Digit{n}")
        assert _picked(page, "Console and report").startswith(name)
    page.keyboard.press(f"{tab}+Shift+Digit1")
    expect(page.locator("section.bottom")).to_have_count(0)
    assert not page.errors
    page.close()


def test_the_list_of_keys_shows_them_all(browser, gui):
    page = _open(browser, gui, 1280, 720)
    page.keyboard.press("?")
    table = page.get_by_role("dialog", name="Keyboard shortcuts").locator("table")
    assert table.locator("tr", has_text="Show the Pattern graph").locator("kbd").inner_text() in ("⌃1", "Alt+1")
    assert table.evaluate("t => t.scrollHeight <= t.clientHeight"), "no key is under a scroll"
    page.close()
