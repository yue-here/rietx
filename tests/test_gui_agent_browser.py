"""An agent's proposal in the person's window, clicked as a person would (WP-2392).

What each test would catch: a proposal that lands unseen; a fit that moved
under an edit just typed; a way back that lands elsewhere; a control that moves
when a proposal arrives; a watching window with something to accept.

Skips without playwright, as every browser file does, so CI never runs it.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from rietx.gui import GuiSession, attach, serve
from rietx.gui.attached import WAITING
from rietx.project import Project

pytest.importorskip("playwright")

from playwright.sync_api import expect  # noqa: E402

from tests.test_gui_agent_modes import fitted  # noqa: E402, F401
from tests.test_gui_bottom_panel_browser import _lined_up  # noqa: E402
from tests.test_gui_layout_browser import _frames, browser  # noqa: E402, F401

pytestmark = pytest.mark.xdist_group("gui-agent")
ZERO = "instrument.zero_shift"


@pytest.fixture
def window(fitted, tmp_path, browser):  # noqa: F811
    shutil.copytree(fitted, tmp_path / "fap.rex")
    session = GuiSession(Project.open(tmp_path / "fap.rex"), state_dir=tmp_path / "state")
    server = serve(session, port=0, open_browser=False, block=False)
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.goto(f"http://127.0.0.1:{server.server_address[1]}/")
    page.wait_for_selector(".topbar .mode")
    page.evaluate("document.fonts.ready")
    _frames(page)
    yield session, tmp_path / "state", page
    assert page.errors == []
    page.close()
    server.shutdown()
    session.close()


def _choose(page, mode: str) -> None:
    page.locator(".topbar .mode").click()
    page.get_by_role("menuitemradio", name=re.compile(f"^{mode}")).click()
    expect(page.locator(".topbar .mode")).to_have_text(f"Agent: {mode}")


def _button(page, name: str):
    return page.locator(".topbar .notice").get_by_role("button", name=name, exact=True)


def _edit(project, value):
    project.refinement.set_values({ZERO: value})


def _ends(page) -> dict:
    """Boxes of what stands at the bar's two ends, which a notice must not move."""
    return page.evaluate("""() => Object.fromEntries(
      [...document.querySelectorAll('.topbar > .ib, .topbar > .mbtn, .topbar .fm-name, .main')]
        .map((e, i) => [i + e.className, (({x, y, width, height}) =>
          [x, y, width, height].map(Math.round))(e.getBoundingClientRect())]))""")


def test_a_proposal_waits_is_compared_accepted_and_taken_back(window):
    session, state, page = window
    mine = session.project.refinement._head_id
    expect(page.locator(".topbar .mode")).to_have_text("Agent: Approval")
    before = _ends(page)
    copy = attach(state_dir=state).copy_project()
    copy.fit()
    out = attach(state_dir=state).propose(copy, "fitted again from here", title="A try")
    notice = page.locator(".topbar .notice")
    expect(notice).to_contain_text("Agent proposes")
    expect(notice).to_contain_text("fitted again from here")
    expect(notice).to_contain_text(f"→ {out.rwp:.2%}".replace("%", " %"))
    assert _ends(page) == before
    assert session.project.refinement._head_id == mine

    _button(page, "Compare").click()
    expect(_button(page, "Compare")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("section.graphs")).to_contain_text(out.node)

    _button(page, "Accept").click()
    expect(notice).to_contain_text("Agent's fit is current")
    assert session.project.refinement._head_id == out.node
    assert _ends(page) == before
    # its fit is on screen: the status bar and the graph have an Rwp to show
    expect(page.locator("section.graphs")).to_contain_text(f"{out.rwp:.2%}".replace("%", " %"))

    _button(page, "Go back").click()
    expect(notice).to_have_count(0)
    assert session.project.refinement._head_id == mine
    page.locator("footer button.console").click()
    page.get_by_role("tab", name=re.compile("^History")).click()
    expect(page.locator("section.bottom").get_by_text("declined", exact=True).first).to_be_visible()


def test_decline_leaves_the_fit_and_the_notice_goes(window):
    session, state, page = window
    mine = session.project.refinement._head_id
    copy = attach(state_dir=state).copy_project()
    _edit(copy, 0.002)
    attach(state_dir=state).propose(copy, "a zero shift", title="A try")
    _button(page, "Decline").click()
    expect(page.locator(".topbar .notice")).to_have_count(0)
    assert session.project.refinement._head_id == mine
    page.reload()
    page.wait_for_selector(".topbar .mode")
    _frames(page)
    expect(page.locator(".topbar .notice")).to_have_count(0)


def test_auto_shows_one_notice_for_several_and_undo_steps_through_them(window):
    session, state, page = window
    mine = session.project.refinement._head_id
    _choose(page, "Auto")
    live = attach(state_dir=state)
    assert live.proposal_mode == "auto"
    copy = live.copy_project()
    nodes = []
    for n, value in enumerate((0.002, 0.003, 0.004), start=1):
        _edit(copy, value)
        nodes.append(live.propose(copy, f"try {n}", title="A try").node)
        expect(page.locator(".topbar .notice")).to_contain_text(f"try {n}")
    assert page.locator(".topbar .notice").count() == 1
    expect(page.locator(".topbar .notice")).to_contain_text("(3 proposals)")
    # the panels read the agent's value
    zero = page.locator(f'.params button.ink[data-path="{ZERO}"]')
    expect(zero).to_contain_text("4×10")
    # ⌘Z takes back one; Go back is the person's own step
    page.locator("section.graphs").click(position={"x": 5, "y": 300})
    page.keyboard.press("ControlOrMeta+z")
    expect(zero).to_contain_text("3×10")
    assert session.project.refinement._head_id == nodes[1]
    expect(page.locator(".topbar .notice")).to_have_count(0)
    page.wait_for_timeout(500)  # a step back still reading the fit drops the next key
    page.keyboard.press("ControlOrMeta+Shift+z")
    expect(page.locator(".topbar .notice")).to_contain_text("(3 proposals)")
    _button(page, "Go back").click()
    expect(page.locator(".topbar .notice")).to_have_count(0)
    assert session.project.refinement._head_id == mine


def test_the_graph_follows_auto_while_an_older_proposal_waits(window):
    session, state, page = window
    live = attach(state_dir=state)
    first, second = live.copy_project(), live.copy_project()
    _edit(first, 0.002)
    live.propose(first, "left waiting", title="A try")
    expect(page.locator(".topbar .notice")).to_contain_text("left waiting")
    _choose(page, "Auto")
    _edit(second, 0.2)
    with page.expect_response(lambda r: r.url.endswith("/api/result/curves")):
        assert live.propose(second, "far off", title="A try").status == "current"
    expect(page.locator(".topbar .notice")).to_contain_text("left waiting")
    rwp = session.result()["result"]["statistics"]["rwp"]
    expect(page.locator("section.graphs")).to_contain_text(f"{rwp:.2%}".replace("%", " %"))


def test_auto_asks_while_a_typed_edit_is_not_applied(window):
    """The proposal comes the moment the edit is made, inside the half second
    the recovery copy otherwise waits."""
    session, state, page = window
    _choose(page, "Auto")
    live = attach(state_dir=state)
    mine, copy = live.head, live.copy_project()
    _edit(copy, 0.002)
    cell = page.locator(f'.params .row button.ink[data-path="{ZERO}"]')
    cell.scroll_into_view_if_needed()
    cell.click()
    page.locator("input.editor").wait_for()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("0.012")
    with page.expect_request(lambda r: r.method == "PUT" and "recovery" in r.url,
                             timeout=400):
        page.keyboard.press("Enter")
    _frames(page)
    out = live.propose(copy, "a zero shift", title="A try")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["unapplied"])
    expect(page.locator(".topbar .notice")).to_contain_text("You have unapplied edits.")
    assert session.project.refinement._head_id == mine
    expect(cell).to_contain_text("0.012")


def test_the_words_for_each_reason_are_the_servers_keys():
    source = (Path(__file__).parents[1] / "gui/src/next/agent.ts").read_text(encoding="utf-8")
    block = source.split("HELD_WORDS: Record<string, string> = {")[1].split("};")[0]
    # approval is the mode itself, which the control beside the notice names
    assert set(re.findall(r"^  (\w+):", block, re.M)) == set(WAITING) - {"approval"}


def test_a_narrow_window_keeps_the_answers_in_reach(window):
    session, state, page = window
    widths, wide = (1440, 1100, 800, 375), {}

    def at(width):
        page.set_viewport_size({"width": width, "height": 800})
        _frames(page)
        return page.evaluate("document.documentElement.scrollWidth")

    for width in widths:
        wide[width] = at(width)
    copy = attach(state_dir=state).copy_project()
    _edit(copy, 0.002)
    attach(state_dir=state).propose(copy, "a zero shift " * 20, title="A try")
    for width in widths:
        assert at(width) <= wide[width]
        for name in ("Accept", "Decline"):
            box = _button(page, name).bounding_box()
            assert box and box["x"] >= 0 and box["x"] + box["width"] <= width, (width, name, box)
    _button(page, "Decline").click()
    expect(page.locator(".topbar .notice")).to_have_count(0)


@pytest.mark.parametrize("density", ["reading", "default", "compact"])
def test_the_menu_and_the_notice_keep_the_bar_s_baseline(window, density):
    """`gui/STYLE.md` § Type: a row's words share one baseline, and an icon is
    centred on their capitals. Each state of the notice puts other words there."""
    session, state, page = window
    session.settings_patch({"ui": {"density": density}})
    page.reload()
    page.wait_for_selector(".topbar .mode")

    def check(*words):
        page.mouse.move(700, 400)
        _frames(page)
        texts = _lined_up(page, "header.topbar", words)
        assert set(words) <= {name for name, _, _ in texts}, texts

    check("Approval")
    copy = attach(state_dir=state).copy_project()
    copy.fit()
    attach(state_dir=state).propose(copy, "fitted again", title="A try")
    page.wait_for_selector(".topbar .notice")
    check("Agent proposes", "fitted again", "Compare", "Accept", "Decline", "Approval")
    _button(page, "Accept").click()
    expect(_button(page, "Go back")).to_be_enabled()
    check("Agent's fit is current", "Compare", "Go back", "Approval")
    _choose(page, "Auto")
    _button(page, "Go back").click()
    expect(page.locator(".topbar .notice")).to_have_count(0)
    page.locator(".params input[type=checkbox]").first.click()
    second = attach(state_dir=state).copy_project(into=state / "second")
    _edit(second, 0.02)
    page.wait_for_timeout(900)  # the recovery copy is how auto knows of the edit
    attach(state_dir=state).propose(second, "another", title="A try")
    page.wait_for_selector(".topbar .notice")
    check("You have unapplied edits.", "Accept", "Decline", "Auto")
