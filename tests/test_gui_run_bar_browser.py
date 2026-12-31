"""WP-2438, part C, in a real browser: a batch writes runs while a window watches.

Another process fits (``tests/test_gui_watching.py:Agent``) and records each fit
in the watched folder. The window lists them, follows the newest, shows the one
clicked, and follows again. Every press is a mouse click or a key.

Skips without playwright or a chromium, as its siblings do, CI included.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import expect  # noqa: E402

from rietx import runs  # noqa: E402
from tests.test_gui_project_bar_browser import _tip_beside  # noqa: E402
from tests.test_gui_server import _project  # noqa: E402
from tests.test_gui_watching import _bytes  # noqa: E402
from tests.test_gui_watching_browser import (  # noqa: E402, F401 - fixtures
    WAIT,
    _status,
    agent,
    browser,
    opened,
    pattern_file,
)

pytestmark = pytest.mark.xdist_group("gui-watching")


@pytest.fixture
def batch(agent, tmp_path, pattern_file):  # noqa: F811
    """A tray of fits, one after another, each under its own name."""
    root, where = tmp_path / "sample.rex", tmp_path / "tray"
    _project(root, pattern_file)
    where.mkdir()
    agent.do(f"p = rx.Project.open({str(root)!r}, read_only=True);"
             f" data = rx.read_pattern({str(pattern_file)!r})")

    def call(name, more=""):
        return ("r = rx.Refinement(p.refinement.structure, p.refinement.instrument)"
                f".fit(data, plan='mccusker_default', label={name!r}, telemetry={str(where)!r}{more})")

    def fit(name):
        agent.do(call(name))

    fit.start = lambda name: agent.start(call(name, ", events=held('stage_start')"))
    fit.folder, fit.agent = where, agent
    return fit


def _old(folder, n):
    """``n`` runs of an earlier day, as a recorder leaves them."""
    for i in range(n):
        run = folder / f"20261230-{i // 60:02}{i % 60:02}00-77"
        run.mkdir()
        (run / runs.EVENTS_FILE).write_text("", encoding="utf-8")
        (run / runs.META_FILE).write_text(json.dumps(
            {"record": "run", "label": f"earlier {i}", "created": 1.7e9 + 60 * i}), encoding="utf-8")
        (run / runs.STATUS_FILE).write_text(json.dumps(
            {"state": "done", "rwp": 0.1, "heartbeat": 1.7e9 + 60 * i + 30}), encoding="utf-8")


def _button(page):
    return page.locator("header.topbar button[aria-label$=' the runs']")


def _rows(page):
    return page.locator("aside.bar [role=treeitem]")


def _row(page, name):
    return _rows(page).filter(has=page.get_by_text(name, exact=True))


def _names(page):
    return _rows(page).locator(".name").all_inner_texts()


def _current(page):
    return page.locator("aside.bar [role=treeitem][aria-selected=true] .name")


def _keep_open(page):
    _button(page).click()
    expect(page.locator("aside.bar")).to_be_visible()
    page.mouse.move(900, 450)


def test_a_batch_is_followed_and_a_pick_holds_until_back_to_live(opened, batch):  # noqa: F811
    batch("candidate 1")
    batch("candidate 2")
    page = opened(batch.folder, width=1500)
    _keep_open(page)
    expect(page.locator("aside.bar.docked")).to_be_visible()
    expect(_rows(page)).to_have_count(2)
    assert _names(page) == ["candidate 2", "candidate 1"]
    expect(_row(page, "candidate 1").locator(".state")).to_have_text(re.compile(r"^\d+\.\d\d %$"))
    expect(page.locator(".topbar .what")).to_have_text("Following the newest run")
    expect(page.get_by_role("button", name="Back to live")).to_be_hidden()

    # a third begins: it is listed, marked and drawn with no press
    batch.start("candidate 3")
    steps = batch.agent.steps()
    next(steps), next(steps)
    expect(_current(page)).to_have_text("candidate 3", timeout=WAIT)
    expect(_row(page, "candidate 3").locator(".state")).to_have_text(re.compile(r"^fitting 2/\d$"), timeout=WAIT)
    expect(page.locator(".topbar .name")).to_have_text("candidate 3")

    # a pick shows its curve and holds, whatever the batch does
    _row(page, "candidate 1").click()
    expect(page.locator(".topbar .name")).to_have_text("candidate 1")
    expect(page.locator(".topbar .what")).to_have_text("Showing this run")
    expect(_status(page)).to_contain_text("Fit finished: Rwp")
    expect(page.locator(".stopslot button")).to_be_hidden()  # it is over
    expect(page.locator(".graphs .gtitle")).to_contain_text("candidate 1")
    list(steps)
    batch("candidate 4")
    expect(page.locator(".topbar .what")).to_have_text("Showing this run, 1 new run", timeout=WAIT)
    expect(_current(page)).to_have_text("candidate 1")
    page.mouse.move(900, 450)
    expect(_rows(page)).to_have_count(4, timeout=WAIT)

    page.get_by_role("button", name="Back to live").click()
    expect(page.locator(".topbar .name")).to_have_text("candidate 4")
    expect(_current(page)).to_have_text("candidate 4")
    expect(page.locator(".topbar .what")).to_have_text("Following the newest run")


def test_a_row_stays_under_the_pointer_while_runs_begin(opened, batch):  # noqa: F811
    _old(batch.folder, 3)
    page = opened(batch.folder, width=1500)
    _keep_open(page)
    _row(page, "earlier 1").hover()
    at = _row(page, "earlier 1").bounding_box()
    batch("candidate 1")
    expect(page.locator(".topbar .name")).to_have_text("candidate 1", timeout=WAIT)
    page.wait_for_timeout(2500)  # past a poll
    assert _row(page, "earlier 1").bounding_box() == at and len(_names(page)) == 3
    page.mouse.move(900, 450)
    expect(_rows(page)).to_have_count(4)
    expect(_current(page)).to_have_text("candidate 1")


def test_a_list_scrolled_away_stays_where_it_is(opened, batch):  # noqa: F811
    _old(batch.folder, 120)
    page = opened(batch.folder, width=1500)
    _keep_open(page)
    _row(page, "earlier 60").scroll_into_view_if_needed()
    page.mouse.move(900, 450)
    at = _row(page, "earlier 60").bounding_box()["y"]
    batch("candidate 1")
    expect(_rows(page)).to_have_count(121, timeout=WAIT)
    expect(page.locator(".topbar .name")).to_have_text("candidate 1", timeout=WAIT)
    assert abs(_row(page, "earlier 60").bounding_box()["y"] - at) < 2


def _least() -> int:
    """The width the list docks from: its own, and the graphs' floor."""
    bar = (Path(__file__).parents[1] / "gui/src/next/projectbar.ts").read_text(encoding="utf-8")
    floors = (Path(__file__).parents[1] / "gui/src/lib/resize.ts").read_text(encoding="utf-8")
    return (int(re.search(r"PROJECT_BAR_WIDTH = (\d+)", bar)[1])
            + int(re.search(r"FRAME_MIN = \{ graphs: (\d+)", floors)[1]))


@pytest.mark.parametrize("width", [_least(), 1280])
def test_with_no_model_beside_the_graph_the_list_docks(opened, batch, width):  # noqa: F811
    _old(batch.folder, 30)
    page = opened(batch.folder, width=width, height=600)
    _keep_open(page)
    bar, graphs = page.locator("aside.bar.docked").bounding_box(), page.locator(".graphs").bounding_box()
    assert bar["x"] + bar["width"] == graphs["x"] and graphs["x"] + graphs["width"] <= width
    assert graphs["width"] >= 382
    for name in ("earlier 29", "earlier 0"):
        _row(page, name).scroll_into_view_if_needed()
        _tip_beside(page, _row(page, name))
    page.set_viewport_size({"width": _least() - 1, "height": 600})
    expect(page.locator("aside.bar")).to_have_count(0)
    page.set_viewport_size({"width": width, "height": 600})
    expect(page.locator("aside.bar.docked")).to_be_visible()


def test_runs_nobody_named_go_by_their_start(opened, batch):  # noqa: F811
    batch("named")
    batch(None)
    batch(None)
    page = opened(batch.folder, width=1500)
    _keep_open(page)
    expect(_rows(page)).to_have_count(3)
    first, second, third = _names(page)
    assert third == "named" and first != second
    # two quick fits can start in one second
    assert all(re.fullmatch(r"\d\d:\d\d:\d\d(\.\d{3})?( [AP]M)?", name) for name in (first, second))
    expect(page.locator(".topbar .name")).to_have_text(first)
    _row(page, second).click()
    expect(page.locator(".topbar .name")).to_have_text(second)
    expect(page.locator(".graphs .gtitle")).to_contain_text(second)


@pytest.mark.parametrize("density", ["default", "reading"])
def test_a_long_start_time_cuts_no_state_and_leaves_the_project(opened, tmp_path, density):  # noqa: F811
    for i, part in enumerate((0.0, 0.25)):
        run = tmp_path / "tray" / "FAp_1000C.rex" / "live" / f"run-{i}"
        run.mkdir(parents=True)
        (run / runs.EVENTS_FILE).write_text("", encoding="utf-8")
        (run / runs.META_FILE).write_text(json.dumps(
            {"record": "run", "label": "FAp_1000C.rex", "created": 1.7e9 + part}), encoding="utf-8")
        (run / runs.STATUS_FILE).write_text(json.dumps(
            {"state": "done", "rwp": 0.1234, "heartbeat": 1.7e9 + 3}), encoding="utf-8")
    page = opened(tmp_path / "tray", width=1500, density=density)
    # the longest form of a time: a month's name first, and AM or PM
    page.add_init_script("{ const D = Intl.DateTimeFormat;"
                         " Intl.DateTimeFormat = function (_, o) { return new D('en-US', o); }; }")
    page.reload()
    _keep_open(page)
    expect(_rows(page)).to_have_count(2)
    for row in _rows(page).all():
        at, name, state = row.bounding_box(), row.locator(".name").bounding_box(), row.locator(".state").bounding_box()
        assert name["width"] > 15
        assert state["x"] + state["width"] <= at["x"] + at["width"] - 11
    assert re.search(r":20\.250 [AP]M", _rows(page).first.get_attribute("title"))


@pytest.mark.parametrize("below", [1, 100])
def test_a_floating_list_closes_on_a_pick_and_moves_nothing(opened, batch, below):  # noqa: F811
    _old(batch.folder, 3)
    page = opened(batch.folder, width=_least() - below)
    graphs = page.locator(".graphs").bounding_box()
    _button(page).hover()  # resting the pointer is enough
    expect(page.locator("aside.bar:not(.docked)")).to_be_visible()
    assert page.locator(".graphs").bounding_box() == graphs
    _row(page, "earlier 0").click()
    expect(page.locator("aside.bar")).to_have_count(0)
    expect(page.locator(".topbar .name")).to_have_text("earlier 0")
    expect(page.locator(".topbar .what")).to_have_text("Showing this run")


def test_the_keyboard_picks_a_run_and_the_palette_does_too(opened, batch):  # noqa: F811
    _old(batch.folder, 3)
    page = opened(batch.folder, width=1500)
    expect(page.locator(".topbar .name")).to_have_text("earlier 2")
    page.keyboard.press("Control+Shift+E")
    expect(_row(page, "earlier 2")).to_be_focused()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(page.locator(".topbar .name")).to_have_text("earlier 1")
    page.keyboard.press("Control+k")
    expect(page.get_by_placeholder("what would you like to do?")).to_be_focused()
    page.keyboard.type("Runs: Show earlier 0")
    page.keyboard.press("Enter")
    expect(page.locator(".topbar .name")).to_have_text("earlier 0")
    expect(_current(page)).to_have_text("earlier 0")


def test_a_picked_series_opens_on_its_own_graphs_and_a_fit_beside_it_is_not_its(
        opened, batch):  # noqa: F811
    ramp = ("s = rx.refine_sequential([data] * {n}, p.refinement.structure, p.refinement.instrument,"
            " plan='mccusker_default', x=range(300, 300 + 10 * {n}, 10), x_label='T (K)', label={label!r},"
            " telemetry={where!r}{more})")
    where = str(batch.folder)
    batch.agent.do(ramp.format(n=3, label="first ramp", where=where, more=""))
    page = opened(batch.folder, width=1500)
    _keep_open(page)
    expect(_row(page, "first ramp").locator(".state")).to_have_text("3 patterns")
    batch.agent.start(ramp.format(n=5, label="second ramp", where=where, more=", events=held('fit_start')"))
    steps = batch.agent.steps()
    next(steps), next(steps)
    rows = page.locator(".steppane table.places tbody tr")
    expect(rows).to_have_count(5, timeout=WAIT)
    _row(page, "first ramp").click()
    expect(rows).to_have_count(3)
    for i in range(3):
        expect(rows.nth(i).locator("td").nth(3)).to_have_text(re.compile(r"^\d+\.\d\d$"))
    # the ramp still going tells nothing on the one shown. It stands at its
    # third pattern's start, whose first stage has not begun
    next(steps)
    expect(_row(page, "second ramp").locator(".state")).to_have_text("fitting 2/5", timeout=WAIT)
    expect(rows).to_have_count(3)
    expect(page.locator(".steppane .status")).not_to_contain_text("of 5")
    # and one picked while it goes says where it is
    _row(page, "second ramp").click()
    expect(rows).to_have_count(5)
    expect(_status(page)).to_contain_text("(2/5)")
    list(steps)
    page.mouse.move(900, 450)
    expect(_row(page, "second ramp").locator(".state")).to_have_text("5 patterns", timeout=WAIT)


def test_stop_ends_the_run_on_screen_and_the_window_writes_nothing_else(opened, batch):  # noqa: F811
    batch("candidate 1")
    page = opened(batch.folder, width=1500)
    _keep_open(page)
    before = _bytes(batch.folder)
    _row(page, "candidate 1").click()
    page.get_by_role("button", name="Back to live").click()
    page.keyboard.press("Control+Shift+E")
    page.wait_for_timeout(2500)  # two polls
    assert _bytes(batch.folder) == before
    batch.start("candidate 2")
    steps = batch.agent.steps()
    next(steps)
    expect(page.locator(".topbar .name")).to_have_text("candidate 2", timeout=WAIT)
    page.locator(".stopslot button").click()
    with page.expect_response("**/api/cancel"):
        page.get_by_role("menuitem", name="Stop the other process").click()
    assert batch.agent.let_go() == "RefinementCancelled"
    _keep_open(page)
    expect(_row(page, "candidate 2").locator(".state")).to_have_text("stopped", timeout=WAIT)


def test_a_window_on_one_project_has_no_bar(opened, agent, tmp_path, pattern_file):  # noqa: F811
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    page = opened(root)
    expect(page.locator(".topbar .what")).to_have_text("Following the newest step")
    expect(page.locator("header.topbar button[aria-label*=' the ']").first).to_have_attribute(
        "aria-label", "Hide the graphs")
    page.keyboard.press("Control+Shift+E")
    expect(page.locator("aside.bar")).to_have_count(0)
