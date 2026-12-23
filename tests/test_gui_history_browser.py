"""History in the right-hand panel, and an offer accepted after all (WP-2417).

What each test would catch: a long note that pushes a row's buttons out of the
window, as it did on 2026-12-23 (every row's Restore stood at x = 2092 in a
1440 px window); a declined offer with no way back; a note or a title whose
length moves a button.

Skips without playwright, as every browser file does, so CI never runs it.
"""

from __future__ import annotations

import re

import pytest

from rietx.gui import attach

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
  return {right: Math.round(box.right), page: document.documentElement.scrollWidth,
    rows: [...document.querySelectorAll('.history [data-node]')].map((row) => ({
      id: row.dataset.node, rwp: at([...row.querySelectorAll('.num')][0])[1],
      acts: [...row.querySelectorAll('.acts button')].map((b) => [b.textContent.trim(), ...at(b)])}))};
}"""


def _history(page, view: str = "Graph"):
    page.get_by_role("tab", name="History", exact=True).click()
    page.get_by_role("group", name="History view").get_by_role("button", name=view, exact=True).click()
    page.wait_for_selector(".history [data-node]")
    _frames(page)


@pytest.mark.parametrize("view", ["Graph", "Table"])
@pytest.mark.parametrize("width", [1440, 860, 382])
def test_no_text_moves_a_rows_rwp_or_buttons(window, width, view):  # noqa: F811
    """At the opening width, at two columns' floor and at the narrowest window."""
    session, _, page = window
    page.set_viewport_size({"width": width, "height": 900})
    _history(page, view)
    before = page.evaluate(ENDS)
    ids = [r["id"] for r in before["rows"]]
    session.project.history.annotate(ids[2], label=LONG)
    session.project.history.annotate(ids[3], label="short")
    page.reload()
    page.wait_for_selector(".agent .mode", state="attached")
    _history(page, view)
    expect(page.locator(".history .note-text").first).to_be_visible()
    after = page.evaluate(ENDS)
    assert after["rows"] == before["rows"]
    # one place for every row, inside the panel, and nothing scrolls sideways
    assert len({r["rwp"] for r in after["rows"]}) == 1, after
    for name in ("Compare", "Restore"):
        places = {tuple(a[1:]) for r in after["rows"] for a in r["acts"] if a[0] == name}
        assert len(places) == 1 and max(p[1] for p in places) <= min(after["right"], width), (name, places)
    assert after["page"] <= width
    # the closed row holds three lines of it, and the opened one the whole note
    note = page.locator(f'[data-node="{ids[2]}"] .note-text')
    closed = note.bounding_box()["height"]
    page.locator(f'[data-node="{ids[2]}"] .what').click(position={"x": 3, "y": 6})
    whole = page.locator('section[aria-label="Node details"] .whole').first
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
    page.wait_for_selector(".agent .mode", state="attached")
    _history(page)
    head = session.project.history.head
    expect(page.locator(f'[data-node="{head}"]')).to_be_in_viewport()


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
    page.wait_for_selector(".agent .mode", state="attached")
    _tab(page)
    expect(row).to_contain_text("Your later steps stay in History")
    live.wait_for_reply(0)
    _button(page, "A zero shift", "Accept").click()
    expect(row).to_contain_text("current")
    expect(_button(page, "A zero shift", "Go back…")).to_be_visible()
    assert session.project.history.head == out.node
    assert mine in session.project.history.nodes
    assert [(r.kind, r.node) for r in live.wait_for_reply(0)] == [("accepted", out.node)]
    # and History marks the step the same way
    _history(page)
    expect(page.locator(f'[data-node="{out.node}"]')).to_contain_text("current")
    expect(page.locator(".history")).not_to_contain_text(re.compile("declined|you left it"))
