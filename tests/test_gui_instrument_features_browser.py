"""The Instrument band's ⋯ menu adds surface roughness and peaks (WP-2378).

Real clicks and keys on the fluorapatite example, a flat plate under Cu
radiation: each row on and off, one ⌘Z a step, the two forms and what they
refuse, a peak deleted from its own row while its neighbour keeps its numbers,
and the command list and the Filter box as two more ways in.
"""

from __future__ import annotations

import re

import pytest

from rietx.gui import GuiSession
from rietx.gui.watching import WatchSession
from tests.test_gui_server import Client, _start

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _bottom,
    _btn,
    _graph,
    _item,
    _model,
    browser,  # noqa: F401 - the shared fixture
)
from tests.test_gui_peaks_view_browser import _captions, _choose  # noqa: E402
from tests.test_gui_phase_features_browser import (  # noqa: E402
    _done,
    _head,
    _parameters,
    _undo,
    fap,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-phase-features")

ROUGH = '[data-row^="instrument.geometry.surface_roughness."]'


def _peak(i: int) -> str:
    return f'[data-group="instrument.extra_components.{i}"]'


def _row(i: int, field: str) -> str:
    return f'[data-row="instrument.extra_components.{i}.{field}"]'


def _menu(page):
    _btn(page.locator(".params"), "Instrument actions").click()
    _item(page, "Source and geometry").wait_for()


def _roughness(page):
    _menu(page)
    _item(page, "Surface roughness").click()
    _item(page, "None").wait_for()


def _ticked(page):
    return [e.inner_text().strip() for e in page.locator(
        "[role=menu] [role=menuitemradio][aria-checked=true]").all()]


def _add(page, row: str, *values: str):
    """Fill the form a row of the menu opens, and press Add."""
    _menu(page)
    _item(page, row).click()
    form = page.locator("form.ask")
    for box, value in zip(form.locator("input").all(), values, strict=True):
        box.fill(value)
    _btn(form, "Add").click()
    return form


def _free(page, selector: str) -> list[bool]:
    return [b.is_checked() for b in page.locator(selector).get_by_role("checkbox").all()]


def test_roughness_goes_on_changes_model_and_comes_off(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    start = _head(client)
    _roughness(page)
    assert _ticked(page) == ["None"]
    _item(page, "Suortti").click()
    page.locator(ROUGH).first.wait_for()
    assert page.locator(ROUGH).count() == 2 and _free(page, ROUGH) == [False, False]
    on = _head(client)

    _undo(page, client, start)
    page.locator(ROUGH).first.wait_for(state="detached")
    page.wait_for_timeout(1500)
    page.keyboard.press("ControlOrMeta+Shift+z")
    page.locator(ROUGH).first.wait_for()
    assert _head(client) == on

    _roughness(page)
    assert _ticked(page) == ["Suortti"]
    _item(page, "Pitschke").click()
    page.locator('[data-row="instrument.geometry.surface_roughness.tau"]').wait_for()
    assert page.locator(ROUGH).count() == 2
    page.wait_for_timeout(1500)
    _roughness(page)
    assert _ticked(page) == ["Pitschke"]
    _item(page, "None").click()
    page.locator(ROUGH).first.wait_for(state="detached")
    _done(page)


def test_roughness_is_greyed_off_a_flat_plate(browser, tmp_path):  # noqa: F811
    session = GuiSession(None, state_dir=tmp_path / "state")
    session.example_open({"name": "nac"})   # a capillary at a synchrotron
    httpd = _start(session)
    try:
        client = Client(httpd.server_address[1], httpd.key.value)
        page = _parameters(browser, httpd.link)
        head = _head(client)
        _menu(page)
        grey = _item(page, "Surface roughness")
        assert "Bragg-Brentano" in (grey.get_attribute("title") or "")
        # playwright waits for ever on a greyed row, so the mouse goes to it itself
        box = grey.bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.locator(".params p.bad", has_text="Bragg-Brentano").wait_for()
        assert _head(client) == head and page.locator(ROUGH).count() == 0
        _done(page)
    finally:
        httpd.shutdown()


def test_a_watching_window_changes_nothing_from_the_menu(browser, tmp_path):  # noqa: F811
    held = GuiSession(None, state_dir=tmp_path / "state")
    held.example_open({"name": "fap"})
    held.instrument_feature({"feature": "peak", "two_theta": 30.5})
    session = WatchSession(held.project.path, state_dir=tmp_path / "watch", poll=0.1)
    httpd = _start(session)
    try:
        page = _parameters(browser, httpd.link)
        head = held.project.history.head
        _menu(page)
        for name in ("Surface roughness", "Add a broad background peak", "Add an extra peak"):
            row = _item(page, name)
            assert row.is_disabled() or row.get_attribute("aria-disabled") == "true", name
        page.keyboard.press("Escape")
        page.locator(_peak(0)).click(button="right")
        row = _item(page, "Delete")
        assert row.is_disabled() or row.get_attribute("aria-disabled") == "true"
        assert held.project.history.head == head
        _done(page)
    finally:
        session.close()
        httpd.shutdown()


def test_a_peak_is_asked_for_refused_added_and_undone(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    start = _head(client)
    form = _add(page, "Add a broad background peak", "500", "300")
    form.locator("p.bad", has_text="must lie in the pattern").wait_for()
    form.locator("input").nth(0).fill("25")
    form.locator("input").nth(1).fill("-3")
    page.keyboard.press("Enter")
    form.locator("p.bad", has_text="above 0").wait_for()
    form.locator("input").nth(1).fill("")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    form.locator("p.bad", has_text="above 0").wait_for()
    assert _head(client) == start and page.locator(_peak(0)).count() == 0
    form.locator("input").nth(1).fill("300")
    page.keyboard.press("Enter")
    page.locator(_peak(0)).wait_for()
    form.wait_for(state="detached")
    assert "Broad background peak at 25°" in page.locator(_peak(0)).inner_text()
    rows = page.locator('[data-row^="instrument.extra_components.0."]')
    assert [r.split("\n")[0] for r in rows.all_inner_texts()] == ["2θ", "Height", "Width"]
    assert _free(page, '[data-row^="instrument.extra_components.0."]') == [False] * 3
    _undo(page, client, start)
    page.locator(_peak(0)).wait_for(state="detached")
    _done(page)


def test_one_of_three_is_deleted_from_its_own_row(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    _add(page, "Add an extra peak", "30.5")
    page.locator(_peak(0)).wait_for()
    _add(page, "Add an extra peak", "41.25")
    page.locator(_peak(1)).wait_for()
    _add(page, "Add a broad background peak", "25", "40")
    page.locator(_peak(2)).wait_for()
    # the last one's height is ticked and applied, and the first is deleted
    page.locator(_row(2, "height")).get_by_role("checkbox").click()
    _btn(page, "Apply").click()
    page.wait_for_timeout(1500)
    before = _head(client)
    kept = client.get("/api/instrument")[1]["instrument"]["extra_components"][1:]

    more = _btn(page.locator(_peak(0)), "Extra peak at 30.5° actions")
    page.locator(_peak(0)).hover()
    more.click()
    _item(page, "Delete").click()
    page.locator(_peak(2)).wait_for(state="detached")
    assert "Extra peak at 41.25°" in page.locator(_peak(0)).inner_text()
    assert "Broad background peak at" in page.locator(_peak(1)).inner_text()
    assert page.locator(_row(1, "height")).get_by_role("checkbox").is_checked()
    assert _free(page, '[data-row^="instrument.extra_components.0."]') == [False] * 4
    assert client.get("/api/instrument")[1]["instrument"]["extra_components"] == kept
    _undo(page, client, before)
    page.locator(_peak(2)).wait_for()
    page.wait_for_timeout(1500)

    # a right-click on the row is the other way in
    page.locator(_peak(1)).click(button="right")
    _item(page, "Delete").click()
    page.locator(_peak(2)).wait_for(state="detached")
    assert "Extra peak at 30.5°" in page.locator(_peak(0)).inner_text()
    _done(page)


def test_the_console_and_the_history_say_what_each_click_did(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    _add(page, "Add an extra peak", "30.5")
    page.locator(_peak(0)).wait_for()
    _bottom(page, "Console")
    page.get_by_text("instrument.extra_components.append(PeakComponent(").first.wait_for()
    _model(page, "History")
    page.get_by_text("extra peak at 30.5° added").first.wait_for()
    _done(page)


def test_the_command_list_and_the_filter_lead_to_them(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    find = page.locator(".backdrop .panel input")
    page.keyboard.press("ControlOrMeta+k")
    find.wait_for()
    find.fill("suortti")
    page.locator(".backdrop .panel li.on", has_text="Suortti").wait_for()
    page.keyboard.press("Enter")
    page.locator(ROUGH).first.wait_for()

    page.keyboard.press("ControlOrMeta+k")
    find.wait_for()
    find.fill("extra peak")
    page.locator(".backdrop .panel li.on", has_text="extra peak").wait_for()
    page.keyboard.press("Enter")
    form = page.locator("form.ask")
    form.wait_for()
    box = form.bounding_box()
    assert box["x"] >= 0 and box["y"] >= 0
    assert form.locator("input").first.evaluate("(e) => e === document.activeElement")
    page.keyboard.type("30.5")
    page.keyboard.press("Enter")
    page.locator(_peak(0)).wait_for()

    filt = page.locator("#param-filter")
    filt.fill("suortti")
    page.get_by_role("button", name="Show Suortti surface roughness", exact=True).click()
    page.locator(ROUGH).first.wait_for()
    filt.fill("background peak")
    page.get_by_role("button", name="Add a broad background peak…", exact=True).click()
    form.locator("input").first.fill("25")
    form.locator("input").nth(1).fill("40")
    page.keyboard.press("Enter")
    page.get_by_role("button", name="Show the broad background peak at 25°", exact=True).click()
    page.locator(_peak(1)).wait_for()
    assert page.locator(_peak(0)).count() == 0
    _done(page)


def test_the_peaks_graph_steps_past_what_the_menu_added(browser, fap):  # noqa: F811
    """WP-2436's graph with a hump and an extra peak on the instrument."""
    url, client = fap
    page = _parameters(browser, url)
    _add(page, "Add a broad background peak", "25", "40")
    page.locator(_peak(0)).wait_for()
    _add(page, "Add an extra peak", "37.3")
    page.locator(_peak(1)).wait_for()
    page.get_by_role("button", name="Run plan").first.click()
    _graph(page, "Peaks")
    page.locator(".peaksgraph figure").first.wait_for(timeout=120_000)
    page.wait_for_function("() => !document.querySelector('.peaksgraph .empty')")
    for label in ("Worst fitted peaks", "Strongest peaks", "Peaks across the pattern"):
        _choose(page, label)
        shown = _captions(page)
        assert len(shown) == 6 and all(re.search(r"\(\S+ \S+ \S+\)$", c) for c in shown), shown
    # the hump is background, and the extra peak is one stop at its own 2θ
    first = page.locator(".peaksgraph figure").first
    seen = [_captions(page)[0]]
    for _ in range(12):
        _btn(first, "Next peak").click()
        seen.append(_captions(page)[0])
    assert len(set(seen)) == len(seen)
    assert [c for c in seen if "(extra)" in c] == ["37.30° 1 ‹ › (extra)"], seen
    here = seen.index("37.30° 1 ‹ › (extra)")
    for back in reversed(seen[here:-1]):
        _btn(first, "Previous peak").click()
        assert _captions(page)[0] == back
    _done(page)


@pytest.mark.parametrize("width", [1000, 1400])
def test_the_menu_its_list_and_a_peaks_own_stay_on_screen(browser, fap, width):  # noqa: F811
    url, _ = fap
    page = _parameters(browser, url, width=width)
    _add(page, "Add an extra peak", "30.5")
    page.locator(_peak(0)).wait_for()

    def on_screen(n: int):
        menus = page.locator("[role=menu]")
        assert menus.count() == n
        for box in (m.bounding_box() for m in menus.all()):
            assert box["x"] >= 0 and box["x"] + box["width"] <= width
            assert box["y"] >= 0 and box["y"] + box["height"] <= 900
        # a click in the middle of each row reaches that row
        assert page.evaluate("""() => [...document.querySelectorAll('[role=menu] [role^=menuitem]')]
          .filter((e) => { const r = e.getBoundingClientRect();
            const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            return !e.contains(hit); }).map((e) => e.textContent.trim())""") == []

    _roughness(page)
    on_screen(2)
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    # the peak's ⋯ stands under its band's, and showing it moves nothing
    head = page.locator(_peak(0))
    was = head.bounding_box()
    head.hover()
    more = head.locator(".more")
    assert head.bounding_box() == was
    band = page.locator('[data-section="instrument"] [data-more]').bounding_box()
    mine = more.bounding_box()
    assert abs((band["x"] + band["width"] / 2) - (mine["x"] + mine["width"] / 2)) <= 1
    more.click()
    on_screen(1)
    _done(page)
