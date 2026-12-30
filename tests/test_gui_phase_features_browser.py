"""A phase's ⋯ menu switches its corrections on and off (WP-2378).

Yue, after testing the GUI: "Can't find some features like anisotropic strain".
Real clicks and keys on the fluorapatite example: each row on and off, one ⌘Z a
step, the March-Dollase axis on its row, the strain's tied coefficients folded,
and the command list and the Filter box as two more ways in.
"""

from __future__ import annotations

import time

import pytest

from rietx.gui import GuiSession
from tests.test_gui_server import Client, _start

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _btn,
    _frames,
    _item,
    _open,
    browser,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-phase-features")

STRAIN = '[data-group="phases.0.microstrain"]'
MARCH = '[data-row="phases.0.preferred_orientation.r"]'
EXTINCTION = '[data-row="phases.0.extinction"]'


@pytest.fixture
def fap(tmp_path):
    """The fluorapatite example, opened afresh: it has none of the three."""
    session = GuiSession(None, state_dir=tmp_path / "state")
    session.example_open({"name": "fap"})
    httpd = _start(session)
    try:
        yield httpd.link, Client(httpd.server_address[1], httpd.key.value)
    finally:
        httpd.shutdown()


def _parameters(browser, url, **kwargs):  # noqa: F811
    page = _open(browser, url, **kwargs)
    page.locator("section.model .tabs [role=tab]", has_text="Parameters").first.click()
    page.wait_for_selector("tr[data-atom]")
    return page


def _menu(page):
    _btn(page.locator(".params"), "fluorapatite actions").click()
    _item(page, "Rename").wait_for()


def _undo(page, client, want: str):
    # the run frame tells the page its new head within a second
    page.wait_for_timeout(1500)
    page.mouse.click(5, 450)
    page.keyboard.press("ControlOrMeta+z")
    end = time.monotonic() + 15
    while client.get("/api/project")[1]["head"] != want and time.monotonic() < end:
        time.sleep(0.1)
    assert client.get("/api/project")[1]["head"] == want


def _head(client) -> str:
    return client.get("/api/project")[1]["head"]


def _done(page):
    _frames(page)
    assert not page.errors, page.errors
    page.close()


def test_the_strain_goes_on_folds_and_comes_off(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    start = _head(client)
    assert page.locator(STRAIN).count() == 0
    _menu(page)
    row = _item(page, "Anisotropic strain")
    assert row.get_attribute("aria-checked") == "false"
    row.click()
    page.locator(STRAIN).wait_for()

    # hexagonal 6/m: three directions refine, and twelve coefficients fold
    rows = page.locator('[data-row^="phases.0.microstrain."]')
    assert [r.split("\n")[0] for r in rows.all_inner_texts()] == ["S₄₀₀", "S₂₀₂", "S₀₀₄"]
    boxes = rows.get_by_role("checkbox")
    assert all("10⁻¹²" in r for r in rows.all_inner_texts())
    assert boxes.count() == 3 and not any(b.is_checked() for b in boxes.all())
    fold = page.locator("button.fold", has_text="S₄₀₀")
    assert "2S₄₀₀" in fold.inner_text() and "= 0" in fold.inner_text()
    fold.click()
    assert rows.count() == 15
    # the strain it replaced is locked
    lor = page.locator('[data-row="phases.0.lor_strain"]')
    assert lor.get_by_role("checkbox").count() == 0

    on = _head(client)
    _undo(page, client, start)
    page.locator(STRAIN).wait_for(state="detached")
    page.wait_for_timeout(1500)
    page.keyboard.press("ControlOrMeta+Shift+z")
    page.locator(STRAIN).wait_for()
    assert _head(client) == on

    _menu(page)
    row = _item(page, "Anisotropic strain")
    assert row.get_attribute("aria-checked") == "true"
    row.click()
    page.locator(STRAIN).wait_for(state="detached")
    assert lor.get_by_role("checkbox").count() == 1
    _done(page)


def test_the_orientation_list_asks_and_a_phase_holds_one(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)

    def open_list():
        _menu(page)
        _item(page, "Preferred orientation").click()
        _item(page, "None").wait_for()

    def ticked():
        return [e.inner_text().strip() for e in page.locator(
            "[role=menu] [role=menuitemradio][aria-checked=true]").all()]

    open_list()
    assert ticked() == ["None"]
    _item(page, "March–Dollase").click()
    form = page.locator("form.ask")
    boxes = form.locator("input")
    assert [b.input_value() for b in boxes.all()] == ["0", "0", "1"]
    # a direction of no length is refused in the form, and nothing is added
    boxes.nth(2).fill("0")
    _btn(form, "Add").click()
    form.locator("p.bad", has_text="no direction").wait_for()
    boxes.nth(0).fill("1")
    boxes.nth(2).fill("-1")
    _btn(form, "Add").click()
    page.locator(MARCH).wait_for()
    assert "axis (1 0 −1)" in page.locator(MARCH).inner_text()
    before = _head(client)

    open_list()
    assert ticked() == ["March–Dollase…"]
    _item(page, "Spherical harmonics").click()
    form.locator("input").fill("6")
    page.keyboard.press("Enter")
    page.locator('[data-row^="phases.0.texture."]').first.wait_for()
    assert page.locator(MARCH).count() == 0
    # one step replaced one kind with the other
    _undo(page, client, before)
    page.locator(MARCH).wait_for()
    page.wait_for_timeout(1500)

    open_list()
    _item(page, "None").click()
    page.locator(MARCH).wait_for(state="detached")
    _done(page)


def test_extinction_goes_on_and_off_and_pawley_greys_it(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    _menu(page)
    _item(page, "Extinction").click()
    page.locator(EXTINCTION).wait_for()
    assert not page.locator(EXTINCTION).get_by_role("checkbox").is_checked()
    _menu(page)
    assert _item(page, "Extinction").get_attribute("aria-checked") == "true"
    _item(page, "Extinction").click()
    page.locator(EXTINCTION).wait_for(state="detached")

    assert client.post("/api/structure/method", {"phase": 0, "method": "pawley"})[0] == 200
    page.reload()
    page.wait_for_selector("tr[data-atom]")
    head = _head(client)
    _menu(page)
    grey = _item(page, "Extinction")
    assert "Pawley" in (grey.get_attribute("title") or "")
    # playwright waits for ever on a greyed row, so the mouse goes to it itself
    box = grey.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.locator(".params p.bad", has_text="Pawley").wait_for()
    assert _head(client) == head and page.locator(EXTINCTION).count() == 0
    _done(page)


def test_the_command_list_and_the_filter_lead_to_them(browser, fap):  # noqa: F811
    url, client = fap
    page = _parameters(browser, url)
    page.keyboard.press("ControlOrMeta+k")
    page.locator(".backdrop .panel input").wait_for()
    page.locator(".backdrop .panel input").fill("march-dollase")
    page.locator(".backdrop .panel li.on", has_text="March–Dollase").wait_for()
    page.keyboard.press("Enter")
    form = page.locator("form.ask")
    form.wait_for()
    box = form.bounding_box()
    assert box["x"] >= 0 and box["y"] >= 0
    assert form.locator("input").first.evaluate("(e) => e === document.activeElement")
    page.keyboard.press("Enter")
    page.locator(MARCH).wait_for()

    # the Filter box matches paths, and this correction has none until it is on
    filt = page.locator("#param-filter")
    # "texture" names two of them, and the two offers stand apart as links do
    filt.fill("texture")
    offers = page.locator(".params .pad .hint")
    offers.nth(1).wait_for()
    one, two = (offers.nth(k).bounding_box() for k in (0, 1))
    assert two["y"] > one["y"] or two["x"] - (one["x"] + one["width"]) >= 13
    filt.fill("anisotropic")
    hint = page.get_by_role("button", name="Add anisotropic strain", exact=True)
    hint.click()
    show = page.get_by_role("button", name="Show anisotropic strain", exact=True)
    show.click()
    page.locator(STRAIN).wait_for()
    assert filt.input_value() == "phases.0.microstrain.*"
    _done(page)


@pytest.mark.parametrize("width", [1000, 1400])
def test_the_menu_and_its_list_stay_on_screen(browser, fap, width):  # noqa: F811
    url, _ = fap
    page = _parameters(browser, url, width=width)
    _menu(page)
    _item(page, "Preferred orientation").click()
    _item(page, "None").wait_for()
    _frames(page)
    menus = page.locator("[role=menu]")
    assert menus.count() == 2
    for box in (m.bounding_box() for m in menus.all()):
        assert box["x"] >= 0 and box["x"] + box["width"] <= width
        assert box["y"] >= 0 and box["y"] + box["height"] <= 900
    # a click in the middle of each row reaches that row
    assert page.evaluate("""() => [...document.querySelectorAll('[role=menu] [role^=menuitem]')]
      .filter((e) => { const r = e.getBoundingClientRect();
        const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return !e.contains(hit); }).map((e) => e.textContent.trim())""") == []
    _done(page)
