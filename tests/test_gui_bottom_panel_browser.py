"""The bottom panel and the status bar under it, in a real browser (WP-2387).

The maintainer, 2026-12-19, on a picture of the panel's tab row drawn over the
status bar: "jank on the console", and "the bottom bar also seems narrower than
it should (hard to click the console button)". jsdom has no layout, so these ask
chromium: where the two boxes are, and which of them a click at each pixel
reaches. Driven with real clicks and drags. Skips without playwright, as every
browser file does, so CI never runs it.
"""
from __future__ import annotations

import re

import pytest

pytest.importorskip("playwright")

from rietx.gui.textdoc import TICKED_WORD
from tests.test_gui_layout_browser import (  # noqa: E402, F401
    SNAP,
    _frames,
    _moved,
    _open_next,
    _serve,
    browser,
)
from tests.test_gui_server import _wait_idle  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-bottom-panel")

#: The frame's rows from the top down, each drawn one under the last. A short
#: stacked window scrolls its two side panels, so a row is cut to what the
#: scrolled area shows of it, which is what a person sees.
ROWS = """() => {
  const app = document.querySelector('.app'), a = app.getBoundingClientRect();
  return ['header.topbar', 'section.graphs > .tabs', 'section.model .actions',
          'section.bottom', 'section.bottom > .tabs', 'footer.statusbar'].map((sel) => {
    const e = document.querySelector(sel), r = e.getBoundingClientRect();
    const inside = app.contains(e);
    return [sel, inside ? Math.max(r.top, a.top) : r.top, inside ? Math.min(r.bottom, a.bottom) : r.bottom];
  });
}"""

#: The status bar's pixel rows at the Console button's middle, and how many of
#: them the button takes a click on.
REACH = """(sel) => {
  const bar = document.querySelector('footer.statusbar').getBoundingClientRect();
  const b = document.querySelector(sel), r = b.getBoundingClientRect();
  let hit = 0;
  for (let y = bar.top; y < bar.bottom; y++)
    if (document.elementFromPoint(r.left + r.width / 2, y) === b) hit++;
  return [Math.round(bar.height), hit];
}"""


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    httpd, client = _serve(tmp_path_factory, "bottom")
    # a long step name, which a narrow label has to cut
    status, run = client.post("/api/run", {"kind": "stage", "stage": {
        "name": "every parameter the structure allows", "max_iter": 5,
        "turn_on": ["phases.*.scale", "instrument.background.*"]}})
    assert status == 200, run
    _wait_idle(client)
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/", client
    finally:
        httpd.shutdown()


@pytest.fixture(autouse=True)
def _as_new(gui):
    """Each test starts from a project and a person that keep no choice."""
    _, client = gui
    client.post("/api/project", {"ui": {"console_height": None}})
    client.post("/api/settings", {"ui": {"density": None}})


def _overlaps(page) -> list[str]:
    """The frame's rows that reach into the one under them."""
    at = {sel: (top, bottom) for sel, top, bottom in page.evaluate(ROWS)}
    above_below = [
        ("header.topbar", "section.graphs > .tabs"),
        ("section.graphs > .tabs", "section.bottom"),
        ("section.model .actions", "section.bottom"),
        ("section.bottom", "footer.statusbar"),
        ("section.bottom > .tabs", "footer.statusbar"),
    ]
    return [f"{a} ends at {at[a][1]:.1f}, {b} starts at {at[b][0]:.1f}"
            for a, b in above_below if at[a][1] > at[b][0] + 0.5]


def _toggle(page) -> None:
    page.locator("footer.statusbar > button.console").click()
    _frames(page)


@pytest.mark.parametrize("density", ["reading", None, "compact"])
def test_the_panel_never_reaches_into_the_status_bar(browser, gui, density):  # noqa: F811
    """Whatever height the project keeps and however small the window.

    26 is what the first GUI kept for a shut Console. It was drawn as it stood,
    so the tab row lay 11 px over the status bar, where it also took the clicks.
    """
    url, client = gui
    client.post("/api/settings", {"ui": {"density": density}})
    failures = []
    for kept in (None, 26, 90, 700):
        client.post("/api/project", {"ui": {"console_height": kept}})
        page = _open_next(browser, url, 1440)
        _toggle(page)
        for width, height in ((1440, 900), (1440, 500), (960, 600), (700, 900),
                              (700, 500), (700, 360), (700, 280), (400, 640)):
            page.set_viewport_size({"width": width, "height": height})
            _frames(page)
            where = f"{kept} kept, {width} x {height}"
            failures += [f"{where}: {o}" for o in _overlaps(page)]
            bar, hit = page.evaluate(REACH, "footer.statusbar > button.console")
            if hit != bar:
                failures.append(f"{where}: {hit} of the bar's {bar} px reach the Console button")
        assert not page.errors, page.errors
        page.close()
    assert not failures, "\n".join(failures)


def test_a_drag_to_either_end_keeps_the_panel_between_its_neighbours(browser, gui):  # noqa: F811
    url, client = gui
    page = _open_next(browser, url, 1440)
    _toggle(page)
    for end in (899, 5):
        grip = page.locator("section.bottom > .grip").bounding_box()
        x, y = grip["x"] + 700, grip["y"] + grip["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x, end, steps=8)
        page.mouse.up()
        _frames(page)
        assert not _overlaps(page), end
        kept = client.get("/api/project")[1]["doc"]["ui"]["console_height"]
        assert kept >= 90, kept
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("density", ["reading", None, "compact"])
def test_the_status_bar_s_buttons_take_a_click_over_its_whole_height(
        browser, gui, density):  # noqa: F811
    """At least 24 px at every density, WCAG 2.2's minimum target (SC 2.5.8),
    and the Console's from the window's corner."""
    url, client = gui
    client.post("/api/settings", {"ui": {"density": density}})
    page = _open_next(browser, url, 1440)
    for sel in ("footer.statusbar > button.console", "footer.statusbar button.findings"):
        page.wait_for_selector(sel)
        bar, hit = page.evaluate(REACH, sel)
        assert hit == bar >= 24, (sel, bar, hit)
    bar = page.locator("footer.statusbar").bounding_box()
    for x, y in ((1, bar["y"] + bar["height"] - 1), (30, bar["y"] + 1)):
        page.mouse.click(x, y)
        _frames(page)
        assert page.locator("section.bottom").count() == 1, (x, y)
        page.mouse.click(x, y)
        _frames(page)
        assert page.locator("section.bottom").count() == 0, (x, y)
    page.close()


MAXIMISE = "Maximise the panel"
RESTORE = "Restore the panel"


@pytest.mark.parametrize("width", [1440, 700])
def test_maximise_fills_the_window_and_restores_it(browser, gui, width):  # noqa: F811
    """One button on the tab row, at one place whichever tab shows. The action
    bar stays at the foot, whole and pressable, and a restore puts every box
    back."""
    url, _ = gui
    page = _open_next(browser, url, width)
    _toggle(page)
    page.mouse.move(0, 0)
    marks = ["header.topbar > *", "section.graphs", "section.graphs .plot", "section.model",
             "section.model > .tabs", ".actions", ".actions .go > *", "section.bottom",
             "section.bottom > .tabs > .tab", "footer.statusbar > *"]
    before = page.evaluate(SNAP, marks)

    page.get_by_role("button", name=MAXIMISE, exact=True).click()
    _frames(page)
    top, panel, actions, bar = (page.locator(s).bounding_box() for s in (
        "header.topbar", "section.bottom", ".actions", "footer.statusbar"))
    assert abs(panel["y"] - (top["y"] + top["height"])) <= 1, (top, panel)
    assert abs(panel["y"] + panel["height"] - actions["y"]) <= 1, (panel, actions)
    assert abs(actions["y"] + actions["height"] - bar["y"]) <= 1.5, (actions, bar)
    assert not page.locator("section.graphs").is_visible()
    assert not page.locator("section.model > .tabs").is_visible()
    refine = page.locator(".actions button.refine")
    box = refine.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= width, box
    refine.click(trial=True)

    places = set()
    for tab in ("Console", "History", "Report"):
        page.locator("section.bottom").get_by_role("tab", name=re.compile(f"^{tab}")).click()
        _frames(page)
        at = page.get_by_role("button", name=RESTORE, exact=True).bounding_box()
        places.add((round(at["x"]), round(at["y"])))
    assert len(places) == 1, places
    page.locator("section.bottom").get_by_role("tab", name="Console", exact=True).click()

    page.get_by_role("button", name=RESTORE, exact=True).click()
    _frames(page, 6)
    assert not _moved(before, page.evaluate(SNAP, marks))

    # a double click on the tab row's empty part does the same, both ways
    for filled in (1, 0):
        strip = page.locator("section.bottom > .tabs").bounding_box()
        page.mouse.dblclick(strip["x"] + strip["width"] * 0.6, strip["y"] + strip["height"] / 2)
        _frames(page, 6)
        assert page.locator(".app.filled").count() == filled
    assert not _moved(before, page.evaluate(SNAP, marks))
    assert not page.errors, page.errors
    page.close()


def test_a_run_starts_and_stops_under_a_maximised_panel(browser, gui):  # noqa: F811
    """Refine is pressed with the Console filling the window; the panel stays
    maximised and the Stop button is drawn inside the bar."""
    url, client = gui
    page = _open_next(browser, url, 1440)
    _toggle(page)
    page.get_by_role("button", name=MAXIMISE, exact=True).click()
    head = client.get("/api/project")[1]["head"]
    page.locator(".actions").get_by_role("button", name=TICKED_WORD, exact=True).click()
    page.locator(".actions button.refine").click()
    page.wait_for_function(
        "document.querySelector('section.console')?.textContent.includes('p.run_stage')")
    while client.get("/api/project")[1]["head"] == head:
        page.wait_for_timeout(50)
    _wait_idle(client)
    _frames(page)
    assert page.locator(".app.filled").count() == 1
    stop, bar = (page.locator(s).bounding_box() for s in (".stopslot button", "footer.statusbar"))
    assert stop["y"] >= bar["y"] and stop["y"] + stop["height"] <= bar["y"] + bar["height"], (stop, bar)
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("density", ["reading", None, "compact"])
def test_the_maximise_button_stays_inside_a_narrow_window(browser, gui, density):  # noqa: F811
    """The History tab's strip is the widest; at 400 px it pushed the button out."""
    url, client = gui
    client.post("/api/settings", {"ui": {"density": density}})
    page = _open_next(browser, url, 400)
    _toggle(page)
    for tab in ("Console", "History", "Report"):
        page.locator("section.bottom").get_by_role("tab", name=re.compile(f"^{tab}")).click()
        if tab == "History":
            # a long session's count, as wide as the maintainer's 105
            page.evaluate("document.querySelector('.bottom .count').textContent = '105'")
        _frames(page)
        at = page.get_by_role("button", name=MAXIMISE, exact=True).bounding_box()
        assert at["x"] + at["width"] <= 400, (tab, at)
    assert not page.errors, page.errors
    page.close()


def test_delete_leaves_a_covered_graph_alone(browser, gui):  # noqa: F811
    """A maximised panel covers the graphs and keeps them mounted. A region
    selected before it must survive a Delete pressed over the Console."""
    url, client = gui
    regions = lambda: client.get("/api/project")[1]["doc"]["excluded_regions"]  # noqa: E731
    page = _open_next(browser, url, 1440)
    page.wait_for_selector(".plot .host .u-over")
    _frames(page)
    box = page.locator(".plot .host .u-over").first.bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + 40, button="right")
    page.get_by_role("menuitem", name="Exclude a region…").click()
    x0, x1 = box["x"] + box["width"] * 0.70, box["x"] + box["width"] * 0.76
    y = box["y"] + box["height"] * 0.5
    page.mouse.move(x0, y)
    page.mouse.down()
    page.mouse.move(x1, y, steps=12)
    page.mouse.up()
    for _ in range(60):
        _frames(page)
        if regions():
            page.mouse.click((x0 + x1) / 2, y)
            if page.locator(".selbar").count():
                break
    try:
        assert page.locator(".selbar").count() == 1
        kept = regions()
        assert len(kept) == 1, kept
        _toggle(page)
        page.get_by_role("button", name=MAXIMISE, exact=True).click()
        page.keyboard.press("Delete")
        page.wait_for_timeout(300)
        assert regions() == kept
        page.get_by_role("button", name=RESTORE, exact=True).click()
        page.keyboard.press("Delete")
        for _ in range(60):
            if not regions():
                break
            _frames(page)
        assert regions() == []
        assert not page.errors, page.errors
    finally:
        client.post("/api/project", {"excluded_regions": []})
        page.close()


def test_a_maximised_panel_never_comes_back_over_an_open_dialog(browser, gui):  # noqa: F811
    """The choice outlives hiding the panel, and the Instrument dialog is drawn
    inside the model the panel covers. The key showed the panel over the dialog,
    which vanished with its typed edits and still took Esc."""
    url, _ = gui
    page = _open_next(browser, url, 1440)
    _toggle(page)
    page.get_by_role("button", name=MAXIMISE, exact=True).click()
    _toggle(page)
    page.get_by_role("button", name="Instrument actions", exact=True).click()
    page.get_by_role("menuitem", name="Source and geometry…", exact=True).click()
    dialog = page.get_by_role("dialog", name="Instrument")
    dialog.wait_for()
    page.keyboard.press("ControlOrMeta+j")
    _frames(page)
    assert page.locator("section.bottom").count() == 1
    assert dialog.is_visible()
    assert not page.errors, page.errors
    page.close()


#: The compared node's legend label: its whole text, and whether the ink of its
#: first word lies inside the box the label is cut to.
LABEL = """() => {
  const t = [...document.querySelectorAll('.legend .key .gut .t')].at(-1);
  const r = document.createRange(), n = t.firstChild;
  r.setStart(n, 0); r.setEnd(n, n.data.indexOf(' '));
  return {text: t.textContent, whole: r.getBoundingClientRect().right <= t.getBoundingClientRect().right,
          tip: t.closest('button').title};
}"""


def test_a_compared_node_s_legend_label_opens_with_its_number(browser, gui):  # noqa: F811
    """The maintainer, 2026-12-19: "the label on the legend should give the node
    number as well". The number comes first, so a long step name is what the
    key's width cuts, and the hover says it whole. Comparing from a maximised
    panel brings back the plot it is drawn on."""
    url, client = gui
    nodes = client.get("/api/history")[1]["nodes"]
    page = _open_next(browser, url, 1440)
    _toggle(page)
    page.locator("section.bottom").get_by_role("tab", name=re.compile("^History")).click()
    for name in ("scale", "every parameter the structure allows"):
        node = next(n for n in nodes if n["name"] == name)
        page.get_by_role("button", name=MAXIMISE, exact=True).click()
        row = page.locator(f'.grow[data-node="{node["id"]}"]')
        row.get_by_role("button", name="Compare", exact=True).click()
        page.wait_for_function("id => [...document.querySelectorAll('.legend .key .gut .t')]"
                               ".at(-1)?.textContent.startsWith(id)", arg=node["id"])
        _frames(page)
        assert page.locator(".app.filled").count() == 0
        label = page.evaluate(LABEL)
        assert label["text"] == f"{node['id']} {name}", label
        assert label["whole"] and name in label["tip"], label
        assert row.locator(".id").inner_text() == node["id"]
    assert not page.errors, page.errors
    page.close()
