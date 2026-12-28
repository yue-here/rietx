"""The History tab's three views, and an offer accepted after all (WP-2417).

What each test would catch: a long note that pushes a row's buttons out of the
window, as it did on 2026-12-23 (every row's Restore stood at x = 2092 in a
1440 px window); a declined offer with no way back; a note or a title whose
length moves a button; a graph too wide or too long to read once a person has
gone back many times; an open row that a change of view closes or loses.

Skips without playwright, as every browser file does, so CI never runs it.
"""

from __future__ import annotations

import re

import pytest

from rietx.gui import attach, serve

pytest.importorskip("playwright")

from playwright.sync_api import expect  # noqa: E402

from tests.test_gui_agent_browser import (  # noqa: E402, F401
    _button,
    _edit,
    _row,
    _say_why,
    _tab,
    window,
)
from tests.test_gui_agent_modes import fitted  # noqa: E402, F401
from tests.test_gui_layout_browser import _frames, browser  # noqa: E402, F401

pytestmark = pytest.mark.xdist_group("gui-agent")

#: Words as an agent writes them, and one token no line can break at a space.
LONG = ("The low-angle peaks sit to the left of the calculated ones, so I freed the zero shift "
        "and held the displacement. " * 4 + "phases.0.atoms.12." + "x" * 120)

#: Each row's Rwp and buttons, as [left, right], with the list's own right end.
ENDS = """() => {
  const box = document.querySelector('.history').getBoundingClientRect();
  const at = (e) => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right)]; };
  const own = (row, c) => [...row.children].find((e) => e.matches(c));
  return {right: Math.round(box.right), page: document.documentElement.scrollWidth,
    list: document.querySelector('.history').scrollWidth - document.querySelector('.history').clientWidth,
    rows: [...document.querySelectorAll('.history :is([data-node], [data-turn])')].map((row) => ({
      id: row.dataset.node ?? row.dataset.turn, rwp: at(own(row, '.num'))[1],
      acts: [...own(row, '.acts').querySelectorAll('button')].map((b) => [b.textContent.trim(), ...at(b)])}))};
}"""

VIEWS = ("Timeline", "Graph", "Table")


def _view(page, view: str) -> None:
    page.get_by_role("group", name="History view").get_by_role("button", name=view, exact=True).click()
    page.wait_for_selector(".history :is([data-node], [data-turn])")
    _frames(page)


def _history(page, view: str = "Timeline", steps: bool = False):
    """The tab in one view, with the row of the project's one run open."""
    _tab(page)
    _view(page, view)
    if steps and view != "Table":
        page.locator(".feed .pick", has_text="Refined in").first.click()
        _frames(page)


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("width", [1440, 860, 382])
def test_no_text_moves_a_rows_rwp_or_buttons(window, width, view):  # noqa: F811
    """At the opening width, at two columns' floor and at the narrowest window."""
    session, _, page = window
    page.set_viewport_size({"width": width, "height": 900})
    _history(page, view, steps=True)
    before = page.evaluate(ENDS)
    ids = session.project.history.order
    session.project.history.annotate(ids[2], label=LONG)
    session.project.history.annotate(ids[3], label="short")
    page.reload()
    page.wait_for_selector(".hview", state="attached")
    _history(page, view, steps=True)
    expect(page.locator(".history .note-text").first).to_be_visible()
    after = page.evaluate(ENDS)
    assert after["rows"] == before["rows"]
    # one place for every row, inside the panel, and nothing scrolls sideways
    assert len({r["rwp"] for r in after["rows"]}) == 1, after
    for name in ("Compare", "Restore"):
        places = {tuple(a[1:]) for r in after["rows"] for a in r["acts"] if a[0] == name}
        assert len(places) == 1 and max(p[1] for p in places) <= min(after["right"], width), (name, places)
    assert after["page"] <= width and after["list"] == 0
    # the closed row holds three lines of it, and the opened one the whole note
    note = page.locator(f'[data-node="{ids[2]}"] .note-text')
    closed = note.bounding_box()["height"]
    page.locator(f'[data-node="{ids[2]}"] .what').click(position={"x": 6, "y": 8})
    whole = page.locator('section[aria-label="Step details"] .whole').first
    expect(whole).to_have_text(LONG)
    assert whole.bounding_box()["height"] > closed
    assert page.evaluate(ENDS)["page"] <= width
    # a real click lands on the button of the row under the long note
    page.locator(f'[data-node="{ids[3]}"]').get_by_role("button", name="Compare", exact=True).click()
    expect(page.locator(".legend .key")).to_contain_text(ids[3])


def test_a_long_history_opens_at_the_current_step(window):  # noqa: F811
    session, _, page = window
    for k in range(30):
        _edit(session.project, 0.0001 * (k + 1))
    page.reload()
    page.wait_for_selector(".hview", state="attached")
    for view in VIEWS:
        _history(page, view)
        # thirty edits in a row are one row, whose end is the current step
        expect(page.locator(".history .cur")).to_be_in_viewport()


@pytest.mark.parametrize("left", [False, True])
def test_an_offer_turned_down_can_be_accepted_after_all(window, left):  # noqa: F811
    """Declined, or accepted and stepped back from; then the person's own work;
    then Accept, which the agent is told of."""
    session, state, page = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    out = live.propose(copy, "it moves the low-angle peaks", title="A zero shift")
    _tab(page)
    if left:
        _button(page, "A zero shift", "Accept").click()
        _button(page, "A zero shift", "Go back…").click()
        _say_why(page, "Go back")
        expect(_row(page, "A zero shift")).to_contain_text("you left it")
        expect(_row(page, "A zero shift")).not_to_contain_text("declined")
    else:
        _button(page, "A zero shift", "Decline…").click()
        _say_why(page, "Decline", "not now")
        expect(_row(page, "A zero shift")).to_contain_text("declined")
    row = _row(page, "A zero shift")
    expect(row).not_to_contain_text("Your later steps stay in History")
    expect(_button(page, "A zero shift", "Compare")).to_be_visible()
    # the person goes on, and the row says what accepting now would do
    _edit(session.project, 0.001)
    mine = session.project.history.head
    page.reload()
    page.wait_for_selector(".hview", state="attached")
    _tab(page)
    expect(row).to_contain_text("Your later steps stay in History")
    live.wait_for_reply(0)
    _button(page, "A zero shift", "Accept").click()
    expect(row).to_contain_text("current")
    expect(_button(page, "A zero shift", "Go back…")).to_be_visible()
    assert session.project.history.head == out.node
    assert mine in session.project.history.nodes
    assert [(r.kind, r.node) for r in live.wait_for_reply(0)] == [("accepted", out.node)]
    # and the other views mark the step the same way
    for view in ("Graph", "Table"):
        _view(page, view)
        expect(page.locator(f'[data-node="{out.node}"]')).to_contain_text("current")
        expect(page.locator(".history")).not_to_contain_text(re.compile("declined|you left it"))


@pytest.mark.parametrize("left", [False, True])
def test_an_offer_made_again_waits_in_the_views_with_its_new_words(window, left):  # noqa: F811
    """The agent offers a step the person declined or left, under its own id (WP-2404)."""
    session, state, page = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    out = live.propose(copy, "it moves the low-angle peaks", title="A zero shift")
    _tab(page)
    if left:
        _button(page, "A zero shift", "Accept").click()
        _button(page, "A zero shift", "Go back…").click()
        _say_why(page, "Go back", "only looking")
    else:
        _button(page, "A zero shift", "Decline…").click()
        _say_why(page, "Decline", "not now")
    expect(_row(page, "A zero shift")).to_contain_text("you left it" if left else "declined")
    again = attach(state_dir=state).propose(copy, "as you asked", title="The zero shift, again")
    assert again.node == out.node and again.status == "waiting"
    row = _row(page, "The zero shift, again")
    # a click opens the row on its reason, and a change of view keeps it open
    row.get_by_role("button", name="The zero shift, again").click()
    for view in ("Timeline", "Graph"):
        _view(page, view)
        expect(row).to_have_count(1)
        expect(row).to_contain_text("waiting")
        expect(page.locator(".feed")).to_contain_text("as you asked")
        for name in ("Accept", "Decline…"):
            expect(_button(page, "The zero shift, again", name)).to_be_visible()
        # nothing is left of the first offer or of its answer
        expect(page.locator(".history")).not_to_contain_text(
            re.compile("declined|you left it|A zero shift|low-angle|not now|only looking"))
    expect(page.locator(".feed .fold")).to_have_count(0)
    _view(page, "Table")
    expect(page.locator(f'[data-node="{out.node}"]')).to_contain_text("waiting")
    _view(page, "Graph")
    _button(page, "The zero shift, again", "Accept").click()
    expect(_button(page, "The zero shift, again", "Go back…")).to_be_visible()
    assert session.project.history.head == out.node


# -- the heavy history ------------------------------------------------------------

@pytest.fixture
def heavy(fitted, tmp_path, browser):  # noqa: F811
    """Sixty steps with twelve tries off the way to the current fit."""
    from tests.gui_heavy_history import window as grown

    session, steps = grown(fitted, tmp_path)
    server = serve(session, port=0, open_browser=False, block=False)
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.goto(server.link)
    page.wait_for_selector(".hview", state="attached")
    page.evaluate("document.fonts.ready")
    yield session, steps, page
    assert page.errors == []
    context.close()
    server.shutdown()
    session.close()


ROWS = ".feed > .row:not(.now), table.hist tbody tr[data-node]"

#: The dots' columns, and whether any row's words or buttons are cut.
DRAWN = """() => { const list = document.querySelector('.history');
  const rail = document.querySelector('.rails')?.getBoundingClientRect();
  const words = [...document.querySelectorAll('.feed .id')].filter((e) => e.textContent.trim().length > 1)
    .map((e) => e.getBoundingClientRect().left);
  return {lanes: new Set([...document.querySelectorAll('.rails circle')].map((c) => +c.getAttribute('cx'))
      .map((x) => Math.round(x))).size,
    sideways: list.scrollWidth - list.clientWidth,
    clear: rail ? Math.min(...words) - rail.right : 0,
    cut: [...document.querySelectorAll('.feed .act')].filter((b) => b.scrollWidth > b.clientWidth + 1
      || b.getBoundingClientRect().right > list.getBoundingClientRect().right).length}; }"""


@pytest.mark.parametrize("width", [1440, 382])
def test_a_history_with_a_lot_of_backtracking_stays_readable(heavy, width):
    """The maintainer, 2026-12-23: "with lots of backtracking, the graph mode
    becomes unwieldy". The counts are the ones the WP states."""
    session, _, page = heavy
    page.set_viewport_size({"width": width, "height": 900})
    _tab(page)
    counts = {}
    for view in VIEWS:
        _view(page, view)
        counts[view] = page.locator(ROWS).count()
    assert counts == {"Timeline": 34, "Graph": 26, "Table": 60}
    assert len(session.project.history.order) == 60
    _view(page, "Graph")
    folded = page.evaluate(DRAWN)
    # a fold's mark is two rings side by side, the second 3 px on
    assert folded["lanes"] <= 3 + 1 and folded["sideways"] == folded["cut"] == 0, folded
    assert folded["clear"] >= 0, folded
    folds = page.locator(".fold .pick")
    expect(folds).to_have_text([re.compile(r"^3 other tries from here, 10 steps, lowest Rwp 8\.71 %"),
                                re.compile(r"^3 other tries from here, 7 steps, lowest Rwp 8\.49 %"),
                                re.compile(r"^1 other try from here, 3 steps, lowest Rwp 8\.47 %")])
    page.get_by_role("button", name="Unfold all").click()
    _frames(page)
    expect(page.locator(".feed > [data-turn]")).to_have_count(29)
    opened = page.evaluate(DRAWN)
    assert opened["sideways"] == opened["cut"] == 0, opened
    page.get_by_role("button", name="Fold all", exact=True).click()
    expect(page.locator(ROWS)).to_have_count(26)


def test_an_offer_in_a_fold_is_accepted_and_nothing_on_screen_goes(heavy):
    session, steps, page = heavy
    _tab(page)
    _view(page, "Graph")
    title = "Free the crystallite size"
    expect(_row(page, title)).to_have_count(0)
    fold = page.locator(f'[data-fold="{steps["plan"][0]}"] .pick')
    fold.scroll_into_view_if_needed()
    at = fold.bounding_box()
    fold.click()
    expect(_row(page, title)).to_contain_text("declined")
    _frames(page)
    assert fold.bounding_box()["y"] == pytest.approx(at["y"], abs=1)
    before = set(page.locator(".feed > [data-turn]").evaluate_all("els => els.map((e) => e.dataset.turn)"))
    _button(page, title, "Accept").click()
    expect(_row(page, title)).to_contain_text("current")
    expect(_row(page, title)).to_be_in_viewport()
    assert session.project.history.head == steps["tails"][-1]
    # the way to the old current fit is a branch now, and stays on screen
    after = set(page.locator(".feed > [data-turn]").evaluate_all("els => els.map((e) => e.dataset.turn)"))
    assert before <= after
    # gone back from, it is a try again: it stays on screen until the person folds it
    _button(page, title, "Go back…").click()
    _say_why(page, "Go back")
    expect(_row(page, title)).to_contain_text("you left it")
    assert session.project.history.head == steps["last"][-1]
    fold.click()
    expect(_row(page, title)).to_have_count(0)
    expect(fold).to_contain_text("3 other tries from here, 10 steps")


def test_an_offer_made_again_comes_out_of_its_fold(heavy, tmp_path):
    session, steps, page = heavy
    _tab(page)
    _view(page, "Graph")
    title, tip = "Free the crystallite size", steps["tails"][-1]
    expect(_row(page, title)).to_have_count(0)
    live = attach(state_dir=tmp_path / "state")
    out = live.propose(live.copy_project(), "as you asked", title=title, node=tip)
    assert (out.node, out.status) == (tip, "waiting")
    expect(_row(page, title)).to_contain_text("waiting")
    # the way to it is drawn, and the tries beside it stay folded
    drawn = page.locator(".feed > [data-turn]").evaluate_all("els => els.map((e) => e.dataset.tip)")
    assert tip in drawn
    expect(page.locator(".fold .pick").first).to_contain_text("other tr")
    _button(page, title, "Accept").click()
    expect(_button(page, title, "Go back…")).to_be_visible()
    assert session.project.history.head == tip


def test_an_open_row_stays_open_and_in_sight_in_every_view(heavy):
    session, steps, page = heavy
    _tab(page)
    row = page.locator(f'[data-turn="{steps["size"][0]}"]')
    row.scroll_into_view_if_needed()
    row.locator(".pick").first.click()
    step = steps["size"][2]
    page.locator(f'.stp[data-node="{step}"] .pick').click()
    details = page.locator('section[aria-label="Step details"]')
    expect(details).to_contain_text(step)
    # it is in a fold of the Graph, which opens for it
    for view in ("Graph", "Table", "Timeline"):
        _view(page, view)
        expect(details).to_have_count(1)
        expect(details).to_contain_text(step)
        expect(page.locator(f'[data-node="{step}"]')).to_be_in_viewport()
    # the choice is the person's, and outlives the page
    _view(page, "Graph")
    page.reload()
    page.wait_for_selector(".hview", state="attached")
    _tab(page)
    expect(page.get_by_role("button", name="Graph", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".feed.graph .cur")).to_be_in_viewport()


@pytest.mark.parametrize("view", VIEWS)
def test_compare_restore_and_the_keys_work_the_same(heavy, view):
    session, steps, page = heavy
    head = session.project.history.head
    _tab(page)
    _view(page, view)
    node = steps["again"][-1]
    row = page.locator(f'[data-tip="{node}"], tr[data-node="{node}"]')
    compare = row.get_by_role("button", name="Compare", exact=True)
    compare.click()
    expect(compare).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".legend")).to_contain_text(node)
    compare.click()
    expect(page.locator(".legend")).not_to_contain_text(node)
    (row if view == "Table" else row.locator(".pick").first).focus()
    page.keyboard.press("Enter")
    opened = page.locator(".opened" if view == "Table" else f'.stp[data-node="{node}"]')
    expect(opened).to_be_visible()
    page.keyboard.press("Shift+F10")
    menu = page.get_by_role("menu", name=f"Node {node}")
    expect(menu.get_by_role("menuitem", name="Branch from here…")).to_be_visible()
    page.keyboard.press("Escape")
    page.keyboard.press("Enter")
    expect(opened).to_have_count(0)
    assert session.project.history.head == head
    # it goes back at once, and every later step stays
    n, restore = len(session.project.history.order), row.get_by_role("button", name="Restore", exact=True)
    restore.click()
    expect(row).to_contain_text("current")
    expect(restore).to_be_disabled()
    expect(page.locator(".hnote")).to_have_count(0)
    assert (session.project.refinement._head_id, len(session.project.history.order)) == (node, n)


def test_the_table_sorts_to_the_lowest_rwp(heavy):
    session, steps, page = heavy
    _tab(page)
    _view(page, "Table")
    page.get_by_role("columnheader", name="Rwp").get_by_role("button").click()
    rows = page.locator("table.hist tbody tr[data-node]")
    expect(rows.first).to_have_attribute("data-node", steps["aniso"][-1])
    expect(rows.last).to_contain_text("—")
    # a waiting offer can be answered here too, in its opened row
    rows.first.click(position={"x": 100, "y": 10})
    page.get_by_role("button", name="Accept", exact=True).click()
    expect(rows.first).to_contain_text("current")
    assert session.project.history.head == steps["aniso"][-1]
