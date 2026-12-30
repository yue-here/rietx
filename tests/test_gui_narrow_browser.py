"""What a narrow window cuts: the graphs' title lines, the small forms, the plan (WP-2378).

At 1100 px wide the graphs have 382 px beside the atom table. The Structure
graph's title then read "Struct…" beside "No atoms", and its controls ran past
the graph's right edge, as those of Peaks, Background and Map did. Add atom…
cut its z box at the same width. At 382 px, the narrowest window, Settings ran
off both sides and a plan's stage names were two letters long.

Each check reads ink or a box against the room that clips it. ``scrollWidth``
equals ``clientWidth`` wherever overflow shows, so it says nothing here. A pane
that scrolls sideways clips too: a control a person must scroll a graph to find
is a control out of reach.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing, as its siblings do.
"""

from __future__ import annotations

import re

import pytest

from rietx.gui import GuiSession
from rietx.schemas.structure import lebail_scaffold
from tests.test_gui_server import Client, _project, _start

playwright = pytest.importorskip("playwright")

from tests.test_gui_layout_browser import (  # noqa: E402
    FIVE_STAGES,
    FORMS,
    _frames,
    _open_next,
    browser,  # noqa: F401
    gui,  # noqa: F401
)

pytestmark = pytest.mark.xdist_group("gui-narrow")

#: What sticks out of `root`, control by control and word by word, and by how
#: many pixels. A word an ellipsis shortens is told apart, as `cut`.
OUTSIDE = """(root) => { const R = root.getBoundingClientRect(), out = [], cut = [];
  const past = (r) => Math.max(r.right - Math.min(R.right, innerWidth), Math.max(R.left, 0) - r.left,
                               r.bottom - innerHeight);
  for (const e of root.querySelectorAll('button, input, select')) {
    if (!e.checkVisibility({visibilityProperty: true})) continue;
    const by = past(e.getBoundingClientRect());
    if (by > 0.5) out.push([(e.getAttribute('aria-label') || e.textContent || e.value).trim(), Math.round(by)]); }
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const e = n.parentElement;
    if (!n.textContent.trim() || !e.checkVisibility({visibilityProperty: true})) continue;
    const g = document.createRange(); g.selectNodeContents(n);
    const r = g.getBoundingClientRect();
    let s = e, held = false;
    while (s && s !== root.parentElement) {
      if (getComputedStyle(s).overflowX === 'hidden') {
        const b = s.getBoundingClientRect(); held = true;
        if (r.right > b.right + 0.5) cut.push([n.textContent.trim(), Math.round(b.right - r.left)]); }
      s = s.parentElement; }
    if (!held && past(r) > 0.5) out.push([n.textContent.trim(), Math.round(past(r))]); }
  return {out, cut}; }"""


@pytest.fixture(scope="module")
def cell_only(tmp_path_factory):
    """A phase with a cell and no atoms, under a five-stage plan of its own."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path_factory.mktemp("narrow-data") / "synth.xye", synthesize())
    corundum = lebail_scaffold("R -3 c", (4.7592, 4.7592, 12.9918, 90.0, 90.0, 120.0), name="corundum")
    project = _project(tmp_path_factory.mktemp("narrow") / "p.rex", data, structure=corundum)
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("narrow-state"))
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    status, doc = client.put("/api/plan", {"plan": {"stages": FIVE_STAGES}})
    assert status == 200, doc
    try:
        yield httpd.link
    finally:
        httpd.shutdown()
        session.close()


def _open(browser, url: str, width: int):  # noqa: F811
    page = _open_next(browser, url, width)
    page.wait_for_selector("section.model .actions")
    _frames(page)
    return page


def _tab(page, name: str) -> None:
    """Show a tab. The rail's current icon would hide its panel, so it is left alone."""
    tab = page.get_by_role("tab", name=re.compile(f"^{name}"))
    if tab.get_attribute("aria-selected") != "true":
        tab.click()
    _frames(page)


def _workflow(page, name: str) -> None:
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name=name, exact=True).click()


def _middle(locator) -> float:
    box = locator.bounding_box()
    return box["y"] + box["height"] / 2


def _head(page) -> dict:
    return page.locator("section.graphs .ghead:visible").evaluate(OUTSIDE)


@pytest.mark.parametrize("width", [1100, 852, 382])
def test_every_graphs_title_line_keeps_its_controls_on_the_graph(browser, cell_only, width):  # noqa: F811
    """The title gives way first, then a choice folds into a menu button, and a
    control with no room even then takes a second row (`gui/STYLE.md` § Layout
    and panels), so none leaves the graph."""
    page = _open(browser, cell_only, width)
    wrong = {}
    for name in ("Pattern", "Peaks", "Background", "Structure"):
        _tab(page, name)
        if name == "Structure":
            page.wait_for_selector(".structgraph .gctl button:enabled")
        if got := _head(page)["out"]:
            wrong[name] = got
    _workflow(page, "Series")
    for name in ("Trends", "Map"):
        _tab(page, name)
        if got := _head(page)["out"]:
            wrong[name] = got
    assert not wrong, wrong
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("width", [1100, 382])
def test_the_structure_title_is_read_beside_no_atoms(browser, cell_only, width):  # noqa: F811
    page = _open(browser, cell_only, width)
    _tab(page, "Structure")
    title = page.locator(".structgraph .gtitle")
    page.wait_for_function("() => document.querySelector('.structgraph .gtitle')?.textContent.includes('No atoms')")
    _frames(page)
    cut = dict(title.evaluate(OUTSIDE)["cut"])
    assert "No atoms" not in cut
    # whole at 1100 px. At the narrowest it may lose its last word, never "Structure"
    em = title.evaluate("e => parseFloat(getComputedStyle(e).fontSize)")
    if width == 1100:
        assert not cut
    assert all(left >= 9 * em - 1 for left in cut.values()), cut
    # the title and ⋯ take one row and the controls one more. The choice folds
    # only where its buttons have no room on that row
    look, more = page.locator(".structgraph .gctl > .vg"), page.get_by_role("button", name="View", exact=True)
    drawn = page.locator(".structgraph .choice .segmented, .structgraph .choice .mbtn:not(.widest)").locator("visible=true")
    assert abs(_middle(title) - _middle(more)) < 3 and abs(_middle(look) - _middle(drawn)) < 3
    assert _middle(look) > _middle(title) + 20
    assert page.evaluate(FORMS) == {"Draw atoms as": "buttons" if width == 1100 else "menu"}
    page.close()


def test_a_preview_word_moves_no_plot_where_the_choices_have_folded(browser, gui):  # noqa: F811
    """Principle 4: ticking a hold moves nothing, and "Preview" is a word that
    comes with it, on a graph with no other title."""
    page = _open(browser, gui[0], 1100)
    _tab(page, "Background")
    plot, term = page.locator(".bggraph .plot"), page.locator(".bggraph .chips .term:enabled").first
    term.wait_for()
    _frames(page)
    before = plot.bounding_box()
    # the line has no room for the two choices' buttons, and keeps one row
    rows = [page.locator(".bggraph .ghead").get_by_role("button", name=f"{n}: ").bounding_box()["y"]
            for n in ("Type", "Band")]
    assert rows[0] == rows[1], rows
    term.click()
    page.locator(".bggraph .gtitle .pv").wait_for()
    _frames(page)
    assert plot.bounding_box() == before
    assert _head(page) == {"out": [], "cut": []}
    page.close()


@pytest.mark.parametrize("width", [1100, 382])
def test_add_atom_shows_every_box_inside_its_form(browser, cell_only, width):  # noqa: F811
    page = _open(browser, cell_only, width)
    page.get_by_role("button", name="corundum actions", exact=True).click()
    page.get_by_role("menuitem", name="Add atom").click()
    form = page.locator('form[aria-label="Add an atom"]')
    form.wait_for()
    _frames(page)
    assert form.locator("input").count() == 5
    assert form.evaluate(OUTSIDE) == {"out": [], "cut": []}
    box = form.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= width and box["y"] + box["height"] <= 900
    # a person's click reaches the last box
    form.get_by_label("z", exact=True).click()
    page.keyboard.type("0.25")
    page.close()


def test_the_settings_dialog_fits_the_narrowest_window(browser, cell_only):  # noqa: F811
    page = _open(browser, cell_only, 382)
    page.get_by_role("button", name="Settings").click()
    dialog = page.get_by_role("dialog", name="Settings")
    _frames(page)
    assert dialog.evaluate(OUTSIDE) == {"out": [], "cut": []}
    box = dialog.bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 382
    page.close()


def test_the_narrowest_window_never_scrolls_sideways_at_reading(browser, cell_only):  # noqa: F811
    """Its floor was the graph strip's, 398 px at Reading, though a window that
    narrow has the graph tabs in the rail."""
    page = _open(browser, cell_only, 382)
    page.get_by_role("button", name="Settings").click()
    dialog = page.get_by_role("dialog", name="Settings")
    dialog.get_by_role("radio", name="Reading", exact=True).click()
    page.wait_for_function("() => document.documentElement.dataset.density === 'reading'")
    try:
        _frames(page)
        assert dialog.evaluate(OUTSIDE) == {"out": [], "cut": []}
        page.keyboard.press("Escape")
        sideways = """() => [document.documentElement.scrollWidth - innerWidth,
          ...[...document.querySelectorAll('.topbar button, .actions button, .ghead button, .statusbar button')]
            .filter(e => e.checkVisibility({visibilityProperty: true}))
            .filter(e => e.getBoundingClientRect().right > innerWidth + 0.5)
            .map(e => e.getAttribute('aria-label') || e.textContent.trim())]"""
        wrong = {}
        for name in ("Pattern", "Peaks", "Background", "Structure", "Interactive", "Plan", "Text", "History", "Parameters"):
            _tab(page, name)
            if (got := page.evaluate(sideways)) != [0]:
                wrong[name] = got
        assert not wrong, wrong
        assert not page.errors, page.errors
    finally:
        page.get_by_role("button", name="Settings").click()
        dialog.get_by_role("radio", name="Default", exact=True).click()
        page.wait_for_function("() => document.documentElement.dataset.density === 'default'")
        page.close()


#: Each stage name's ink against the room in its box.
NAMES = """els => els.map(e => { const c = getComputedStyle(e), s = document.createElement('span');
  s.textContent = e.value; s.style.cssText = 'position:absolute;visibility:hidden;white-space:pre';
  for (const k of ['fontFamily', 'fontSize', 'fontWeight', 'letterSpacing']) s.style[k] = c[k];
  document.body.append(s); const ink = s.getBoundingClientRect().width; s.remove();
  return [e.value, ink, e.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight)]; })"""


def test_a_plans_stage_names_are_read_in_the_narrowest_window(browser, cell_only):  # noqa: F811
    page = _open(browser, cell_only, 382)
    _tab(page, "Plan")
    page.wait_for_selector("section[aria-label=plan] .stg button.facts")
    _frames(page)
    names = page.locator("section[aria-label=plan] input.sn").evaluate_all(NAMES)
    assert len(names) == len(FIVE_STAGES)
    assert all(ink <= room for _, ink, room in names), names
    panel = page.locator("section[aria-label=plan]")
    assert panel.evaluate(OUTSIDE.replace("r.bottom - innerHeight", "0"))["out"] == []

    # the list + Add opens: a long path breaks, so no row is wider than the list
    page.locator("[data-add='0']").click()
    page.wait_for_selector(".pick .opts .op")
    over = page.locator(".pick .opts").evaluate("""e => { const room = e.getBoundingClientRect().left + e.clientWidth;
      return [...e.querySelectorAll('.op > *')].filter(x => x.getBoundingClientRect().right > room + 0.5)
        .map(x => x.textContent); }""")
    assert not over
    page.close()
