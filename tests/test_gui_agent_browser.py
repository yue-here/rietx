"""An agent's side of the History tab, clicked as a person would (WP-2392, WP-2398,
WP-2417).

What each test would catch: a proposal that lands unseen; a fit that moved
under an edit just typed; a way back that lands elsewhere; a control that moves
when a proposal arrives; a curve nobody can tell from the last fit; a note that
says the agent looks at a range when the person looks at everything.

Skips without playwright, as every browser file does.
"""

from __future__ import annotations

import csv
import io
import re
import shutil
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from rietx.gui import GuiSession, attach, serve
from rietx.gui.attached import WAITING
from rietx.optimize.step_covariance import RECORD_AGREEMENT
from rietx.project import Project
from rietx.schemas.plan import StageSpec
from rietx.viz.theme import TOKENS

pytest.importorskip("playwright")

from playwright.sync_api import expect  # noqa: E402

from tests.test_gui_agent_modes import fitted, mixture_window  # noqa: E402, F401
from tests.test_gui_bottom_panel_browser import _lined_up  # noqa: E402
from tests.test_gui_layout_browser import _frames, browser  # noqa: E402, F401

pytestmark = pytest.mark.xdist_group("gui-agent")
ZERO = "instrument.zero_shift"


@pytest.fixture
def window(fitted, tmp_path, browser):  # noqa: F811
    shutil.copytree(fitted, tmp_path / "fap.rex")
    session = GuiSession(Project.open(tmp_path / "fap.rex"), state_dir=tmp_path / "state")
    server = serve(session, port=0, open_browser=False, block=False)
    context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    page = context.new_page()
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.goto(server.link)
    page.wait_for_selector(".hview", state="attached")
    page.evaluate("document.fonts.ready")
    _frames(page)
    yield session, tmp_path / "state", page
    assert page.errors == []
    context.close()
    server.shutdown()
    session.close()


def _tab(page):
    page.get_by_role("tab", name=re.compile("^History")).click()


def _fit_on_screen(session, page):
    """Give the window a last fit: a reopened project holds none."""
    with page.expect_response(lambda r: r.url.endswith("/api/result/curves")):
        session.run({"kind": "fit"})
        session._worker.join(120)
    expect(page.locator("section.graphs .gtitle")).to_contain_text("Rwp")


def _choose(page, mode: str) -> None:
    page.locator(".atop .mode").click()
    page.get_by_role("menuitemradio", name=re.compile(f"^{mode}")).click()
    expect(page.locator(".atop .mode")).to_have_text(mode)


def _row(page, title: str):
    return page.locator(".feed .row", has_text=title)


def _button(page, title: str, name: str):
    return _row(page, title).get_by_role("button", name=name, exact=True)


def _say_why(page, verb: str, reason: str = "") -> None:
    """The small form Decline… and Go back… open."""
    page.get_by_label("Reason, if any").fill(reason)
    page.get_by_role("form", name="Say why").get_by_role("button", name=verb, exact=True).click()


def _edit(project, value):
    project.refinement.set_values({ZERO: value})


def _frame(page) -> dict:
    """Boxes of the bars, the panes and the tabs, which a proposal must not move."""
    return page.evaluate("""() => Object.fromEntries(
      [...document.querySelectorAll('.topbar > *, .main, footer .console, .actions, [aria-label=Model] .tab')]
        .filter((e) => !e.textContent.startsWith('History'))  // last, so its count moves nothing
        .map((e, i) => [i + e.className, (({x, y, width, height}) =>
          [x, y, width, height].map(Math.round))(e.getBoundingClientRect())]))""")


def _violet(page) -> int:
    """How many pixels of the pattern are the overlaid fit's ink."""
    shot = page.locator("section.graphs .u-over").first.screenshot()
    rgb = np.asarray(Image.open(io.BytesIO(shot)).convert("RGB")).astype(int)
    ink = [int(TOKENS["light"]["--plot-compare"][i:i + 2], 16) for i in (1, 3, 5)]
    return int((np.abs(rgb - ink).max(axis=2) < 24).sum())


def test_a_proposal_is_said_compared_accepted_and_taken_back(window):
    session, state, page = window
    _fit_on_screen(session, page)
    mine = session.project.refinement._head_id
    before = _frame(page)
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.06)
    out = live.propose(copy, "to see it move", title="A zero shift")
    # said where the person is, whichever tab is up
    said = page.locator("footer .offered")
    expect(said).to_have_text("Agent proposes: A zero shift")
    expect(page.get_by_role("tab", name=re.compile("^History"))).to_have_text("History1")
    assert _frame(page) == before and session.project.refinement._head_id == mine

    said.click()
    expect(page.locator(".feed")).to_be_visible()
    expect(said).to_have_count(0)
    assert _violet(page) == 0
    compare = _button(page, "A zero shift", "Compare")
    compare.click()
    expect(compare).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".legend")).to_contain_text("Proposed fit")
    _frames(page)
    page.get_by_role("button", name="Largest difference").click()
    _frames(page)
    assert _violet(page) > 500
    assert page.locator(".say .with").inner_text().startswith("Goes with ")

    _button(page, "A zero shift", "Accept").click()
    expect(_button(page, "A zero shift", "Go back…")).to_be_visible()
    assert session.project.refinement._head_id == out.node
    expect(page.locator(".feed .row.cur")).to_contain_text("A zero shift")
    _button(page, "A zero shift", "Go back…").click()
    _say_why(page, "Go back", "the strong lines moved off")
    # they accepted it and left it, which is no decline (WP-2417)
    expect(_row(page, "A zero shift")).to_contain_text("you left it")
    expect(_button(page, "A zero shift", "Accept")).to_be_visible()
    assert session.project.refinement._head_id == mine
    assert [(r.kind, r.text) for r in live.wait_for_reply(0)] == [
        ("accepted", ""), ("went_back", "the strong lines moved off")]


def test_the_phase_fractions_keep_their_esds_through_every_move(
        tmp_path, browser, monkeypatch):  # noqa: F811
    """The table ``Export`` writes after Accept, ⌘Z, ⇧⌘Z and Go back is the fit's
    own, its esds with it, by real clicks (WP-1990, found in WP-2404)."""
    session, server = mixture_window(tmp_path)
    # the dialog writes beside the project, and the server only under the home
    # folder or its own (WP-1205): a temporary folder is in neither but on Windows
    monkeypatch.chdir(tmp_path)
    mine = session.project.refinement._head_id
    live = attach(state_dir=tmp_path / "state")
    copy = live.copy_project()
    copy.refinement.run_stage(
        copy.data, StageSpec(name="size", turn_on=["phases.1.lor_size"]))
    copy.refinement.write_qpa_table(tmp_path / "theirs.csv")
    offer = live.propose(copy, "it is broader", title="Free the size").node
    page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))

    def table(name: str) -> dict[str, float]:
        with (tmp_path / name).open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(line for line in fh if line[0] != "#"))
        assert len(rows) == 2 and all(r["weight_fraction_esd"] for r in rows), rows
        return {f"{r['phase']} {key}": float(r[key])
                for r in rows for key in ("weight_fraction", "weight_fraction_esd")}

    def written(node: str, name: str):
        """The file the menu writes, once ``node`` is current and drawn."""
        end = time.monotonic() + 30
        while session.project.refinement._head_id != node and time.monotonic() < end:
            page.wait_for_timeout(50)
        expect(page.locator(".pattern .gtitle b")).to_have_text("Last fit")
        page.locator("header .fm-name").click()
        page.get_by_role("menuitem", name="Export").hover()
        page.get_by_role("menuitem", name="Phase fractions (CSV)").click()
        dialog = page.get_by_role("dialog", name=re.compile("^Export"))
        dialog.get_by_role("textbox").first.fill(name)
        with page.expect_response(re.compile("/api/export/qpa")) as answer:
            dialog.get_by_role("button", name="Export", exact=True).click()
        assert answer.value.status == 200, answer.value.text()
        expect(dialog).to_have_count(0)
        assert session.project.refinement._head_id == node
        return pytest.approx(table(name), rel=RECORD_AGREEMENT)

    try:
        page.goto(server.link)
        page.wait_for_selector(".hview", state="attached")
        _tab(page)
        written(mine, "own.csv")
        own, theirs = table("own.csv"), table("theirs.csv")
        _button(page, "Free the size", "Accept").click()
        assert theirs == written(offer, "accepted.csv")
        page.keyboard.press("ControlOrMeta+z")
        assert own == written(mine, "undone.csv")
        page.keyboard.press("ControlOrMeta+Shift+z")
        assert theirs == written(offer, "redone.csv")
        _button(page, "Free the size", "Go back…").click()
        _say_why(page, "Go back")
        assert own == written(mine, "back.csv")
        assert not page.errors, page.errors
    finally:
        page.context.close()
        server.shutdown()
        session.close()


def test_decline_tells_the_agent_why_and_an_empty_reason_is_allowed(window):
    session, state, page = window
    mine = session.project.refinement._head_id
    live = attach(state_dir=state)
    _tab(page)
    for n, reason in enumerate(("", "the cell should not move")):
        copy = live.copy_project()
        _edit(copy, 0.002 + n / 1000)
        live.propose(copy, "a zero shift", title=f"Try {n}")
        _button(page, f"Try {n}", "Decline…").click()
        _say_why(page, "Decline", reason)
        expect(_row(page, f"Try {n}")).to_contain_text("declined")
        expect(_button(page, f"Try {n}", "Accept")).to_be_visible()
    assert session.project.refinement._head_id == mine
    assert [r.text for r in live.wait_for_reply(0)] == ["", "the cell should not move"]
    page.locator(".feed .pick", has_text="Try 1").click()
    expect(_row(page, "Try 1")).to_contain_text("You said: the cell should not move")


def test_two_proposals_wait_and_the_older_one_can_be_answered(window):
    session, state, page = window
    live = attach(state_dir=state)
    _tab(page)
    nodes = []
    for n in (1, 2):
        copy = live.copy_project()
        _edit(copy, n / 1000)
        nodes.append(live.propose(copy, "a zero shift", title=f"Try {n}").node)
    expect(page.get_by_role("tab", name=re.compile("^History"))).to_have_text("History2")
    _button(page, "Try 1", "Accept").click()
    expect(_button(page, "Try 1", "Go back…")).to_be_visible()  # though Try 2 waits
    assert session.project.refinement._head_id == nodes[0]
    expect(_button(page, "Try 2", "Accept")).to_be_visible()


def test_a_proposal_names_the_settings_and_holds_it_changes(window):
    session, state, page = window
    path = next(r.path for r in session.project.refinement.parameters() if r.path.endswith("cell.a"))
    session.project.refinement.hold(path)
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.set_excluded_regions([(15.0, 20.0)])
    copy.refinement.unhold(path)
    live.propose(copy, "the hump", title="Without the hump", project_settings=["excluded_regions"])
    _tab(page)
    row = _row(page, "Without the hump")
    expect(row).to_contain_text("Excludes 15.0–20.0° 2θ")
    expect(row).to_contain_text(f"Releases your hold on {path}")
    _button(page, "Without the hump", "Accept").click()
    expect(_button(page, "Without the hump", "Go back…")).to_be_visible()
    assert [tuple(r) for r in session.project.doc.excluded_regions] == [(15.0, 20.0)]


def test_a_proposal_by_pawley_agrees_with_the_phases_switch(window):
    session, state, page = window
    _fit_on_screen(session, page)
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.fit(plan=copy.doc.plan or "mccusker_default", mode="pawley")
    live.propose(copy, "to see what the atoms cost", title="Fit by Pawley", project_settings=["mode"])
    switch = page.locator(".band .mbtn.method")
    expect(switch).to_have_text("Rietveld")
    _tab(page)
    expect(_row(page, "Fit by Pawley")).to_contain_text("Fits by Pawley")
    for name, word in (("Accept", "Pawley"), ("Go back…", "Rietveld")):
        _button(page, "Fit by Pawley", name).click()
        if name != "Accept":
            _say_why(page, "Go back")
        page.get_by_role("tab", name="Parameters").click()
        expect(switch).to_have_text(word)
        _tab(page)
    assert session.project.doc.mode == "rietveld"


def test_auto_opens_the_reason_and_undo_steps_through(window):
    session, state, page = window
    mine = session.project.refinement._head_id
    live = attach(state_dir=state)
    _tab(page)
    _choose(page, "Auto")
    assert attach(state_dir=state).proposal_mode == "auto"
    page.get_by_role("tab", name="Parameters").click()
    copy, nodes = live.copy_project(), []
    for n, value in enumerate((0.002, 0.003, 0.004), start=1):
        _edit(copy, value)
        nodes.append(live.propose(copy, f"because {n}", title=f"Try {n}").node)
        expect(page.locator("footer .offered")).to_have_text(f"Agent's fit is current: Try {n}")
    # the panels read the agent's value
    zero = page.locator(f'.params button.ink[data-path="{ZERO}"]')
    expect(zero).to_contain_text("4×10")
    # ⌘Z takes back one; Go back is the person's own step
    page.locator("section.graphs").click(position={"x": 5, "y": 300})
    page.keyboard.press("ControlOrMeta+z")
    expect(zero).to_contain_text("3×10")
    assert session.project.refinement._head_id == nodes[1]
    page.wait_for_timeout(500)  # a step back still reading the fit drops the next key
    page.keyboard.press("ControlOrMeta+Shift+z")
    expect(page.locator("footer .offered")).to_contain_text("Try 3")
    page.locator("footer .offered").click()
    for n in (1, 2, 3):  # each landed by itself, so its reason shows
        expect(_row(page, f"Try {n}")).to_contain_text(f"because {n}")
    # seen, so it is not said again
    page.get_by_role("tab", name="Parameters").click()
    expect(page.locator("footer .offered")).to_have_count(0)
    _tab(page)
    _button(page, "Try 3", "Go back…").click()
    _say_why(page, "Go back")
    expect(page.locator(".feed .row.cur")).not_to_contain_text("Try")
    assert session.project.refinement._head_id == mine


def test_the_graph_follows_auto_while_an_older_proposal_waits(window):
    session, state, page = window
    live = attach(state_dir=state)
    first, second = live.copy_project(), live.copy_project()
    _edit(first, 0.002)
    live.propose(first, "left waiting", title="Left waiting")
    _tab(page)
    _choose(page, "Auto")
    _edit(second, 0.2)
    with page.expect_response(lambda r: r.url.endswith("/api/result/curves")):
        assert live.propose(second, "far off", title="Far off").status == "current"
    expect(_button(page, "Left waiting", "Accept")).to_be_visible()
    rwp = session.result()["result"]["statistics"]["rwp"]
    expect(page.locator("section.graphs")).to_contain_text(f"{rwp:.2%}".replace("%", " %"))


def test_auto_asks_while_a_typed_edit_is_not_applied(window):
    """The proposal comes the moment the edit is made, inside the half second
    the recovery copy otherwise waits."""
    session, state, page = window
    live = attach(state_dir=state)
    _tab(page)
    _choose(page, "Auto")
    page.get_by_role("tab", name="Parameters").click()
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
    expect(page.locator("footer .offered")).to_have_text("Agent proposes: A try")
    assert session.project.refinement._head_id == mine
    expect(cell).to_contain_text("0.012")
    _tab(page)
    expect(_row(page, "A try")).to_contain_text("You have unapplied edits.")


def test_a_note_is_sent_read_and_answered_with_a_title(window):
    session, state, page = window
    _tab(page)
    expect(page.locator(".atop")).to_have_count(0)
    expect(page.get_by_label("Note to the agent")).to_have_count(0)
    live = attach(state_dir=state)
    box = page.get_by_label("Note to the agent")
    box.click()
    page.keyboard.type("Is this one phase?")
    page.keyboard.press("Enter")
    note = page.locator(".feed [data-note]")
    expect(note).to_contain_text("sent")
    expect(box).to_have_value("")
    assert page.locator(".say .with").inner_text() == ""
    got = live.wait_for_reply(1)
    assert [(r.text, r.two_theta) for r in got] == [("Is this one phase?", None)]
    expect(note).to_contain_text("read")
    expect(page.locator(".atop .doing")).to_have_text("Agent has read your note")
    live.working("Looking for a second phase")
    expect(page.locator(".feed .now")).to_contain_text("Looking for a second phase")
    live.finish_without_proposal("One phase accounts for every line")
    expect(page.locator(".feed .now")).to_have_count(0)
    expect(_row(page, "One phase accounts")).to_contain_text("no proposal")
    wait = threading.Thread(target=live.wait_for_reply, args=(3,))
    wait.start()
    expect(page.locator(".atop .doing")).to_have_text("Agent is waiting for you")
    wait.join()
    # with no event to say so
    expect(page.locator(".atop .doing")).to_have_text("Agent checks notes when you message it", timeout=12000)
    # a zoom goes with the note, and the notes stay in the order written
    over = page.locator("section.graphs .u-over").first.bounding_box()
    y = over["y"] + over["height"] / 2
    page.mouse.move(over["x"] + over["width"] * 0.3, y)
    page.mouse.down()
    page.mouse.move(over["x"] + over["width"] * 0.5, y, steps=8)
    page.mouse.up()
    expect(page.locator(".say .with")).to_contain_text("Goes with ")
    box.fill("And here?")
    page.get_by_role("button", name="Send").click()
    lo, hi = live.wait_for_reply(1)[0].two_theta
    assert 30 < lo < hi < 100
    expect(page.locator(".feed [data-note] .words")).to_have_text(["Is this one phase?", "And here?"])


def test_the_line_over_a_claude_in_the_desktop_app(window, monkeypatch):
    """Its turn ends with its answer, and nothing wakes it.  So the line never says
    that it is waiting or working then, and each tool takes the note (WP-2404)."""
    from rietx._about import STATE_DIR_ENV
    from rietx.gui import addon

    session, state, page = window
    monkeypatch.setenv(STATE_DIR_ENV, str(state))
    tools, idle = addon.Tools(), "Agent checks notes when you message it"

    def call(name, **args):
        out = tools.call(name, args)
        assert not out["isError"], out["content"]
        return out["content"][-1].get("text", "")

    _fit_on_screen(session, page)
    _tab(page)
    call("app_look")
    doing, box = page.locator(".atop .doing"), page.get_by_label("Note to the agent")
    expect(doing).to_have_text(idle)
    marks = page.locator(".feed [data-note] .state")
    for k, name in enumerate(("app_picture", "app_read_text", "app_look")):
        box.click()
        page.keyboard.type(f"note {k}")
        page.keyboard.press("Enter")
        expect(marks).to_have_text(["read"] * k + ["sent"])
        expect(doing).to_have_text(idle)
        assert f"note {k}" in call(name)
        expect(marks).to_have_text(["read"] * (k + 1))
        expect(doing).to_have_text("Agent has read your note")
    # shorter than the seconds for which a script that waits counts as waiting
    call("app_try", title="As it stands")
    expect(doing).to_have_text(idle, timeout=2500)
    # what the status bar says it sees is what it is told
    seen = page.locator("footer").get_by_text("Agent sees:")
    expect(seen).to_contain_text("Pattern graph")
    assert "On their screen: the pattern graph." in tools.call("app_look", {})["content"][0]["text"]


def test_the_agents_fit_is_drawn_as_it_goes_and_stop_ends_it(window, monkeypatch):
    from rietx import RefinementCancelled

    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, state, page = window
    _fit_on_screen(session, page)
    _tab(page)
    live = attach(state_dir=state)
    copy = live.copy_project()
    live.working("From a worse start")
    ended = []

    def work():
        try:
            while True:  # one fit is over before a person could press Stop
                copy.refinement.set_values({ZERO: 0.03, "phases.0.cell.a": 9.39})
                copy.fit(plan=copy.doc.plan or "mccusker_default")
        except RefinementCancelled as exc:
            ended.append(exc)

    fit = threading.Thread(target=work)
    fit.start()
    expect(page.locator(".legend")).to_contain_text("Agent's fit", timeout=60000)
    expect(page.locator(".atop .doing")).to_have_text("Agent is fitting")
    expect(page.locator(".feed .now .line")).to_contain_text("Rwp")
    end = time.monotonic() + 60
    while fit.is_alive() and time.monotonic() < end:
        stop = page.locator(".feed .now").get_by_role("button", name="Stop", exact=True)
        if stop.count():
            stop.click()
        fit.join(1)
    assert ended
    expect(_row(page, "Fit stopped")).to_have_count(1)
    expect(page.locator(".legend")).not_to_contain_text("Agent's fit")


def test_the_words_for_each_reason_are_the_servers_keys():
    source = (Path(__file__).parents[1] / "gui/src/next/agent.ts").read_text(encoding="utf-8")
    block = source.split("HELD_WORDS: Record<string, string> = {")[1].split("};")[0]
    # approval is the mode itself, which the control at the tab's head names
    assert set(re.findall(r"^  (\w+):", block, re.M)) == set(WAITING) - {"approval"}


def test_a_narrow_window_keeps_the_answers_in_reach(window):
    session, state, page = window
    _tab(page)
    widths, wide = (1440, 1100, 800, 375), {}

    def at(width):
        page.set_viewport_size({"width": width, "height": 800})
        _frames(page)
        return page.evaluate("document.documentElement.scrollWidth")

    for width in widths:
        wide[width] = at(width)
    copy = attach(state_dir=state).copy_project()
    _edit(copy, 0.002)
    attach(state_dir=state).propose(copy, "a zero shift " * 20, title="A zero shift that is as long as a title can be, sixty of")
    for width in widths:
        assert at(width) <= wide[width]
        for name in ("Compare", "Accept", "Decline…"):
            box = _button(page, "A zero shift", name).bounding_box()
            assert box and box["x"] >= 0 and box["x"] + box["width"] <= width, (width, name, box)
        # said on the bar too, in the window that has no room for it
        page.get_by_role("tab", name="Parameters").click()
        box = page.locator("footer .offered").bounding_box()
        assert box and box["width"] > 40 and box["x"] + box["width"] <= width, (width, box)
        _tab(page)


@pytest.mark.parametrize("density", ["reading", "default", "compact"])
def test_the_tabs_words_keep_one_baseline_in_every_row(window, density):
    """`gui/STYLE.md` § Type: a row's words share one baseline, and an icon is
    centred on their capitals."""
    session, state, page = window
    session.settings_patch({"ui": {"density": density}})
    page.reload()
    page.wait_for_selector(".hview", state="attached")

    def check(row, *words):
        page.mouse.move(400, 400)
        _frames(page)
        texts = _lined_up(page, row, words)
        assert set(words) <= {name for name, _, _ in texts}, texts

    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    live.propose(copy, "fitted again", title="A try")
    page.wait_for_selector("footer .offered")
    check("footer.statusbar", "Agent proposes: A try")
    _tab(page)
    check(".atop", "Approval")
    check(".feed .answers", "Accept", "Decline…")
    session.agent_note({"text": "Why?"})
    expect(page.locator(".feed [data-note]")).to_be_visible()
    check(".feed [data-note]", "You", "Why?", "sent")
    live.working("Looking")
    live.finish_without_proposal("Nothing better")
    expect(_row(page, "Nothing better")).to_be_visible()
    check(".feed .row[data-row]", "Agent", "Nothing better", "no proposal")


#: The list's visible box and the waiting row's Accept button, both on screen.
LIST_AND_ACCEPT = """() => { const box = (e) => { const r = e.getBoundingClientRect();
    return {top: r.top, bottom: r.bottom, height: r.height}; };
  const list = document.querySelector('.history');
  const row = [...list.querySelectorAll('.row')].find((r) => r.querySelector('[data-answers]'));
  const accept = [...row.querySelectorAll('.answers button')].find((b) => b.textContent.trim() === 'Accept');
  return {list: box(list), row: box(row), accept: box(accept)}; }"""


def test_a_short_window_keeps_the_waiting_row_in_the_list(window):
    """At 800 x 800 with the Console open the list was 47 px high, and the
    waiting row and its Accept button were scrolled out of sight (WP-2409).

    The window is too short for both panes there, so the graphs show and the
    status bar says the proposal; one click on the model toggle shows the model,
    and the row's Accept button lies inside the list's visible box. At the
    narrowest stacked window the model's height floor holds one whole waiting
    row and the action bar, the floor crossed against the page it was measured on.
    """
    session, state, page = window
    page.set_viewport_size({"width": 800, "height": 800})
    page.locator("footer.statusbar > button.console").click()
    _frames(page)
    copy = attach(state_dir=state).copy_project()
    _edit(copy, 0.002)
    attach(state_dir=state).propose(copy, "a zero shift", title="A zero shift")
    expect(page.locator("footer .offered")).to_have_text("Agent proposes: A zero shift")
    model = page.locator("section.model")
    assert model.bounding_box() is None
    page.get_by_role("button", name="Show the model", exact=True).click()
    _tab(page)
    expect(_button(page, "A zero shift", "Accept")).to_be_visible()
    _frames(page)
    got = page.evaluate(LIST_AND_ACCEPT)
    assert got["list"]["top"] <= got["accept"]["top"] and got["accept"]["bottom"] <= got["list"]["bottom"], got

    # the narrowest stacked window, with the Console shut: both panes, and the
    # model at its floor keeps room for the whole row and its action bar
    page.locator("footer.statusbar > button.console").click()
    page.set_viewport_size({"width": 382, "height": 800})
    _frames(page)
    got = page.evaluate(LIST_AND_ACCEPT)
    assert got["list"]["height"] >= got["row"]["height"] - 0.5, got
    assert page.locator("section.graphs").bounding_box() is not None
    actions, box = page.locator("section.model .actions").bounding_box(), model.bounding_box()
    assert actions["y"] + actions["height"] <= box["y"] + box["height"] + 0.5, (actions, box)
    # a row the list opens with partly below its edge is said on the status bar
    expect(page.locator("footer .offered")).to_have_count(0 if page.evaluate(ANSWERS)["inside"] else 1)


#: How wide an element's words are drawn, and how wide its box is.
INK_AND_ROOM = """(e) => { const r = document.createRange(); r.selectNodeContents(e);
  return {ink: r.getBoundingClientRect().width, room: e.getBoundingClientRect().width}; }"""

#: Where the waiting row's answers sit against the list's visible box.
ANSWERS = """() => { const list = document.querySelector('.history');
  const acts = list.querySelector('[data-answers]');
  const [l, a] = [list, acts].map((e) => e.getBoundingClientRect());
  return {list: [l.top, l.bottom], acts: [a.top, a.bottom], inside: l.top <= a.top + 1 && a.bottom <= l.bottom + 1}; }"""


@pytest.mark.parametrize("height", [1135, 800])
def test_a_waiting_row_scrolled_out_of_view_is_said_on_the_status_bar(window, height):
    """`gui/STYLE.md` § Layout and panels: a waiting proposal whose row the
    list has scrolled out of view is said on the status bar, in the words
    said while the tab is off screen (WP-2409). One click brings the row into
    view, and the words go."""
    session, state, page = window
    page.set_viewport_size({"width": 800, "height": height})
    _tab(page)
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    live.propose(copy, "a zero shift", title="A zero shift")
    expect(_button(page, "A zero shift", "Accept")).to_be_attached()
    for n in range(16):
        session.agent_note({"text": f"Note {n}, which takes a row of the list"})
    expect(page.locator(".feed [data-note]")).to_have_count(16)
    _frames(page)
    said = page.locator("footer .offered")

    # the list at its end: the row is above the list's top edge
    page.evaluate("() => { const l = document.querySelector('.history'); l.scrollTop = l.scrollHeight; }")
    expect(said).to_have_text("Agent proposes: A zero shift")
    assert not page.evaluate(ANSWERS)["inside"]
    fit = said.locator("span").evaluate(INK_AND_ROOM)
    assert fit["ink"] <= fit["room"] + 0.5, fit
    assert said.get_attribute("title").endswith("Show the proposal")

    # one click brings it into view, its answers whole
    said.click()
    expect(said).to_have_count(0)
    assert page.evaluate(ANSWERS)["inside"]

    # half of its answers cut by the top edge is out of view too
    page.evaluate("""() => { const l = document.querySelector('.history');
      const a = l.querySelector('[data-answers]').getBoundingClientRect();
      l.scrollTop += a.top - l.getBoundingClientRect().top + a.height / 2; }""")
    expect(said).to_have_text("Agent proposes: A zero shift")
    # and scrolling it into view by hand takes the words away
    page.evaluate("() => { document.querySelector('.history').scrollTop = 0; }")
    expect(said).to_have_count(0)
    assert page.evaluate(ANSWERS)["inside"]


@pytest.mark.parametrize("view", ["Timeline", "Graph"])
def test_checks_and_notes_stand_in_the_order_they_happened(window, view):
    """Two notes stood above two checks made before them, and the line said
    "Agent has read your note" over one still marked "sent" (2026-12-28). A
    check adds no step, so no step separates the four. The Table has steps alone."""
    session, state, page = window
    live = attach(state_dir=state)
    _tab(page)
    page.get_by_role("group", name="History view").get_by_role("button", name=view, exact=True).click()
    box, doing = page.get_by_label("Note to the agent"), page.locator(".atop .doing")
    says = page.locator(".feed .says .words")

    def send(text: str) -> None:
        box.click()
        page.keyboard.type(text)
        page.keyboard.press("Enter")
        expect(says.filter(has_text=text)).to_have_count(1)

    want = []
    for k in range(2):
        live.finish_without_proposal(f"Check {k}")
        send(f"note {k}")
        want += [f"Check {k}", f"note {k}"]
        expect(says).to_have_text(want)
        if not k:
            assert [r.text for r in live.wait_for_reply(1)] == ["note 0"]
            expect(doing).to_have_text("Agent has read your note")
    # for a few seconds after a wait it may be about to wait again (`WAIT_GRACE`)
    expect(doing).to_have_text("Agent checks notes when you message it", timeout=12000)
    marks = page.locator(".feed [data-note] .state")
    expect(marks).to_have_text(["read", "sent"])
    page.reload()
    page.wait_for_selector(".hview", state="attached")
    _tab(page)
    expect(says).to_have_text(want)
    live.wait_for_reply(1)
    expect(marks).to_have_text(["read", "read"])
    expect(doing).to_have_text("Agent has read your note")


@pytest.mark.parametrize("density", ["reading", "default", "compact"])
@pytest.mark.parametrize("width", [1440, 382])
def test_the_agents_line_is_whole_beside_the_mode(window, width, density):
    """The longest state wraps where the panel is narrow, and is never cut."""
    session, state, page = window
    session.settings_patch({"ui": {"density": density}})
    page.reload()
    page.wait_for_selector(".hview", state="attached")
    page.set_viewport_size({"width": width, "height": 1000})
    attach(state_dir=state)
    _tab(page)
    doing = page.locator(".atop .doing")
    expect(doing).to_have_text("Agent checks notes when you message it")
    _frames(page)
    got = page.evaluate("""() => { const e = document.querySelector('.atop .doing');
      const r = document.createRange(); r.selectNodeContents(e);
      const ink = r.getBoundingClientRect(), bar = document.querySelector('.atop').getBoundingClientRect();
      const mode = document.querySelector('.atop .mode').getBoundingClientRect();
      const list = document.querySelector('.hwrap').getBoundingClientRect();
      return {gap: mode.left - ink.right, left: ink.left, top: ink.top - bar.top, below: bar.bottom - ink.bottom,
              mode: mode.right, list: list.top - bar.bottom}; }""")
    assert got["gap"] >= 0 and got["left"] >= 0 and got["mode"] <= width, got
    assert got["top"] >= 0 and got["below"] >= 0 and got["list"] >= -0.5, got


def test_the_head_adds_the_age_of_its_words_after_a_minute(window):
    """`gui/STYLE.md` § Layout and panels: the agent's line keeps its words
    and adds their age after a minute without news (WP-2409). The page counts
    the age from the time the server sends, and a fresh word takes it away."""
    session, state, page = window
    _tab(page)
    doing = page.locator(".atop .doing")
    live = attach(state_dir=state)
    live.working("Looking for a second phase")
    expect(doing).to_have_text("Agent is working")
    # six and a half minutes of silence; the page's clock may lag five seconds
    session._desk.since -= 6.5 * 60
    expect(doing).to_have_text("Agent is working, last heard 6 min ago")
    for width, height in ((1440, 900), (800, 1135), (800, 800)):
        page.set_viewport_size({"width": width, "height": height})
        _frames(page)
        fit = doing.evaluate(INK_AND_ROOM)
        assert 0 < fit["ink"] <= fit["room"] + 0.5, (width, height, fit)
    live.working("Freeing the cell")
    expect(doing).to_have_text("Agent is working")


def _view_is(state, **fields):
    """Wait for the page's report, which follows the screen as it settles. A
    field given as ``any`` waits for something in it."""
    end = time.monotonic() + 5
    while True:
        view = attach(state_dir=state).view
        if view is not None and all(
                bool(getattr(view, k)) if v is any else getattr(view, k) == v for k, v in fields.items()):
            return view
        assert time.monotonic() < end, (view, fields)
        time.sleep(0.05)


def _drag(page, a: float, b: float) -> None:
    over = page.locator("section.graphs .u-over").first.bounding_box()
    y = over["y"] + over["height"] / 2
    page.mouse.move(over["x"] + over["width"] * a, y)
    page.mouse.down()
    page.mouse.move(over["x"] + over["width"] * b, y, steps=8)
    page.mouse.up()


def test_an_agent_reads_the_zoom_and_the_row_the_person_has(window):
    """WP-2401: a range or a row the agent is not told of, or is still told of
    once it is off the screen."""
    session, state, page = window
    _fit_on_screen(session, page)
    head = session.project.refinement._head_id
    _view_is(state, graph="pattern", two_theta=None, selected=[],
             selected_peak=None, pattern_label=None)
    _drag(page, 0.3, 0.5)
    time.sleep(1)
    lo, hi = _view_is(state, graph="pattern", two_theta=any).two_theta
    assert 30 < lo < hi < 100

    atom = page.locator("tr[data-atom='phases.0.atoms.CA1']")
    atom.locator("td").nth(2).click()  # its Wyckoff letter, which is no control
    expect(atom).to_have_attribute("aria-selected", "true")
    _view_is(state, two_theta=(lo, hi), selected=["phases.0.atoms.CA1"])
    # the person goes to their agent's window to ask about it
    cdp = page.context.new_cdp_session(page)
    cdp.send("Emulation.setFocusEmulationEnabled", {"enabled": False})
    other = page.context.new_page()
    other.bring_to_front()
    page.wait_for_function("!document.hasFocus()")
    time.sleep(0.6)  # past the page's own wait, so a cleared row would be told
    _view_is(state, selected=["phases.0.atoms.CA1"])
    expect(atom).to_have_attribute("aria-selected", "true")
    other.close()
    page.bring_to_front()

    # on a tab the person has left, a selection is not the one they mean
    page.get_by_role("tab", name="Plan").click()
    _view_is(state, two_theta=(lo, hi), selected=[])
    page.get_by_role("tab", name="Background", exact=True).click()
    _view_is(state, graph="background", two_theta=None)
    page.get_by_role("tab", name="Pattern", exact=True).click()
    _view_is(state, graph="pattern", two_theta=None)

    page.get_by_role("tab", name="Parameters", exact=True).click()
    keys = "ControlOrMeta"
    values = page.locator("section.model [data-path='phases.0.cell.a'], "
                          "section.model [data-path='phases.0.cell.c']")
    for k in range(2):
        values.nth(k).click(modifiers=[keys])
    _view_is(state, selected=["phases.0.cell.a", "phases.0.cell.c"])
    assert session.project.refinement._head_id == head

    page.goto("about:blank")  # the page closed: nothing is on screen
    end = time.monotonic() + 5
    while attach(state_dir=state).view is not None:
        assert time.monotonic() < end
        time.sleep(0.05)


def test_an_agent_reads_the_atom_the_point_and_the_peak_picked_on_a_graph(window):
    """WP-2401: each graph's own selection, by the name an agent can look up."""
    session, state, page = window
    _fit_on_screen(session, page)
    paths = {row.path for row in session.project.refinement.parameters()}
    graphs = page.locator("section.graphs .tabs")

    graphs.get_by_role("tab", name="Structure", exact=True).click()
    page.wait_for_selector(".structgraph canvas")
    _frames(page, 5)
    box = page.locator(".structgraph canvas").bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    bar = page.locator(".structgraph .selbar")
    for dx, dy in ((x, y) for x in range(-150, 151, 15) for y in range(-105, 106, 15)):
        page.mouse.click(cx + dx, cy + dy)
        if bar.count():
            break
    assert bar.count(), "no atom under any click"
    atom, = _view_is(state, graph="structure", selected=any).selected
    assert atom.startswith("phases.0.atoms.") and f"{atom}.x" in paths
    label = atom.split(".")[-1]
    assert label in bar.inner_text()

    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Peaks and indexing", exact=True).click()
    page.locator(".foot").get_by_role("button", name="Pick peaks", exact=True).click()
    page.wait_for_selector("table.lines tbody tr", timeout=180_000)  # 10 s of work, 39 s on a busy Mac
    page.locator("table.lines tbody tr").nth(1).locator("td.num").first.click()
    expect(page.locator("table.lines tbody tr").nth(1)).to_have_class(re.compile(r"\bsel\b"))
    peaks = [p["two_theta"] for p in session.peaks()["peaks"]]
    end = time.monotonic() + 5
    while (view := attach(state_dir=state).view).selected_peak is None:
        assert time.monotonic() < end, view
        time.sleep(0.05)
    assert view.selected_peak in peaks and view.selected == []

    # with the graph hidden and the list a step behind, no peak is on screen
    page.get_by_role("button", name="Hide the graphs").click()
    _view_is(state, graph=None, selected_peak=view.selected_peak)
    page.locator("nav.steps button.step").nth(2).click()
    _view_is(state, graph=None, selected_peak=None)


def test_a_selection_an_undo_removes_is_not_told(window):
    """WP-2401: the panel keeps a value it picked by path, and an undo can take
    that path out of the model, which an agent would then look up in vain."""
    session, state, page = window
    _fit_on_screen(session, page)
    page.get_by_role("tab", name="Parameters", exact=True).click()
    new = "phases.0.atoms.O9"
    page.get_by_role("button", name="fluorapatite actions", exact=True).click()
    page.get_by_role("menuitem", name="Add atom").click()
    form = page.locator('form[aria-label="Add an atom"]')
    form.get_by_label("Label", exact=True).fill("O9")
    form.get_by_label("Species", exact=True).fill("O")
    form.get_by_role("button", name="Add", exact=True).click()
    row = page.locator(f"tr[data-atom='{new}']")
    expect(row).to_have_count(1)
    kept = "phases.0.cell.a"
    page.locator(f"section.model [data-path='{kept}']").first.click(modifiers=["ControlOrMeta"])
    page.locator(f"section.model [data-path='{new}.biso']").first.click(modifiers=["ControlOrMeta"])
    _view_is(state, selected=[kept, f"{new}.biso"])
    page.keyboard.press("ControlOrMeta+z")
    expect(row).to_have_count(0)
    _view_is(state, selected=[kept])


def test_a_selected_atom_an_agent_removes_meanwhile_is_not_told(window):
    """WP-2401: the person asks from their agent's window, so the page has no
    focus to lose and nothing clears the row when a proposal takes its atom."""
    session, state, page = window
    live = attach(state_dir=state)
    _tab(page)
    _choose(page, "Auto")
    page.get_by_role("tab", name="Parameters", exact=True).click()
    atoms = session.project.refinement.structure.phases[0].atoms
    last = f"phases.0.atoms.{atoms[-1].label}"
    row = page.locator(f"tr[data-atom='{last}']")
    row.locator("td").nth(2).click()
    _view_is(state, selected=[last])
    page.context.new_cdp_session(page).send(
        "Emulation.setFocusEmulationEnabled", {"enabled": False})
    other = page.context.new_page()
    other.bring_to_front()
    page.wait_for_function("!document.hasFocus()")

    copy = live.copy_project()
    fewer = copy.refinement.structure.model_copy(deep=True)
    fewer.phases[0].atoms.pop()
    copy.refinement.edit(structure=fewer)
    assert live.propose(copy, "it is not there", title="Remove an atom").status == "current"
    expect(row).to_have_count(0)
    page.bring_to_front()
    _view_is(state, selected=[])


def test_the_person_sees_what_the_agent_sees_and_withholds_it(window):
    """WP-2401: a line that names another thing than the agent reads, a × whose
    press clears the very row it is about, and a setting that is only the page's."""
    session, state, page = window
    _fit_on_screen(session, page)
    _drag(page, 0.3, 0.5)
    labels = [a.label for a in session.project.refinement.structure.phases[0].atoms]
    rows = [page.locator(f"tr[data-atom='phases.0.atoms.{label}']") for label in labels[:2]]
    rows[0].locator("td").nth(2).click()
    line = page.locator("footer .sees .words")
    time.sleep(0.6)  # past the page's own wait
    expect(line).to_have_count(0)  # no agent is attached

    lo, hi = _view_is(state, selected=["phases.0.atoms.CA1"]).two_theta
    zoom = f"{lo:.1f}–{hi:.1f}° 2θ"
    expect(line).to_have_text(f"Agent sees: {zoom}, atom {labels[0]}")
    keep = page.get_by_role("button", name="Withhold from the agent")
    keep.click()
    expect(line).to_have_text("Agent sees: Pattern graph, range and selection withheld")
    expect(keep).to_have_count(0)
    expect(rows[0]).to_have_attribute("aria-selected", "true")
    kept = attach(state_dir=state).view
    assert (kept.two_theta, kept.selected) == (None, None)
    assert kept.withheld == ["two_theta", "selected"]
    # a look at another tab and back is no new choice
    page.get_by_role("tab", name="Plan").click()
    _view_is(state, selected=[])
    page.get_by_role("tab", name="Parameters", exact=True).click()
    rows[0].locator("td").nth(2).click()
    _view_is(state, selected=None)
    rows[1].locator("td").nth(2).click()
    _view_is(state, two_theta=None, selected=["phases.0.atoms.CA2"])
    expect(line).to_have_text(f"Agent sees: atom {labels[1]}, range withheld")

    # a narrow bar shortens the words and keeps the × whole
    page.set_viewport_size({"width": 560, "height": 900})
    _frames(page)
    bar, x = page.locator("footer").bounding_box(), keep.bounding_box()
    assert x["width"] >= 24 and x["x"] + x["width"] <= bar["x"] + bar["width"]
    page.set_viewport_size({"width": 1440, "height": 900})

    line.click()
    box = page.get_by_role("checkbox", name="Sees your 2θ range and selection")
    expect(box).to_be_checked()
    box.click()
    expect(line).to_have_count(0)
    _view_is(state, turned_off=True, selected=None)
    page.get_by_role("button", name="Done").click()
    rows[0].locator("td").nth(2).click()
    time.sleep(0.6)
    assert attach(state_dir=state).view.turned_off
    page.reload()  # the choice is the person's, and outlives the page
    page.wait_for_selector("section.graphs .u-over")
    time.sleep(0.6)
    assert attach(state_dir=state).view.turned_off
    expect(line).to_have_count(0)
    page.get_by_role("button", name="Settings").click()
    expect(box).not_to_be_checked()
    box.click()
    page.get_by_role("button", name="Done").click()
    expect(line).to_have_text("Agent sees: Pattern graph")
    assert not _view_is(state, graph="pattern").turned_off
