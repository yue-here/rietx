"""WP-2438: the project bar in a real browser, by real clicks and moves.

What each test would catch: a row that moves under the pointer when a project
is opened; a floating bar that resizes the page under it; a hover that opens
for a pointer passing by, or closes on the way to a row; an edit lost by a
switch; a run whose window lets another project in; and an agent's fit that a
switch loses.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing.
"""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs

import pytest

from rietx import RefinementCancelled
from rietx.gui import GuiSession, attach
from rietx.gui.attached import PROPOSED_NOTE, write_record
from rietx.project import Project
from tests.test_gui_server import _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

from tests.test_gui_layout_browser import SNAP  # noqa: E402
from tests.test_watch_browser import _chromium  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-project-bar-browser")

LANDMARKS = ["header.topbar", "header.topbar > *", ".main", "section.graphs", "section.graphs canvas",
             "section.model", "section.model .tabs > *", "footer.statusbar"]
ROWS = ["broken", "FAp_900C", "FAp_1000C", "FAp_1100C", "FAp_1200C", "far", "moved"]
BAR = "aside.bar"
SOURCE = Path(__file__).parents[1] / "gui" / "src"


def _docks_at() -> int:
    """The docking width, off the constants the page adds up."""
    resize = (SOURCE / "lib" / "resize.ts").read_text(encoding="utf-8")
    bar = (SOURCE / "next" / "projectbar.ts").read_text(encoding="utf-8")
    graphs = re.search(r"FRAME_MIN[^{]*\{ graphs: (\d+)", resize)
    return sum(int(m.group(1)) for m in (
        re.search(r"PROJECT_BAR_WIDTH = (\d+)", bar), graphs,
        re.search(r"MODEL_DEFAULT = (\d+)", resize)))


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture(scope="module")
def tray(tmp_path_factory):
    """A folder of fluorapatite projects, one of each state, and one elsewhere."""
    root = tmp_path_factory.mktemp("bar")
    seed = GuiSession(state_dir=root / "seed")
    seed.example_open({"name": "fap"})
    source = seed.project.path
    work = root / "work"
    shutil.copytree(source, work / "FAp_900C.rex")
    seed.run({"kind": "fit"})
    seed._worker.join(300)
    seed.close()
    for name in ("FAp_1000C", "FAp_1100C", "FAp_1200C", "broken"):
        shutil.copytree(source, work / f"{name}.rex")
    shutil.copytree(source, root / "other" / "far.rex")
    Project.open(work / "FAp_1100C.rex").refinement.set_values({"instrument.zero_shift": 0.02})
    offered = Project.open(work / "FAp_1200C.rex")
    base = offered.history.head
    offered.refinement.set_values({"instrument.zero_shift": 0.01})
    offered.history.annotate(offered.history.head, notes={PROPOSED_NOTE: "try this"})
    offered.refinement.checkout(base)
    (work / "broken.rex" / "history.jsonl").write_bytes(b"not json\n{}\n")
    return root


@pytest.fixture
def served(tray, tmp_path):
    """A window on a copy of the folder, with two recent projects elsewhere."""
    for name in ("work", "other"):
        shutil.copytree(tray / name, tmp_path / name)
    state = tmp_path / "state"
    state.mkdir()
    (state / "recent.json").write_text(json.dumps([
        {"path": str((tmp_path / "other" / f"{name}.rex").resolve()), "phases": [["LaB6", "P m -3 m"]],
         "opened_utc": "2026-12-18T09:00:00+00:00"} for name in ("moved", "far")]), encoding="utf-8")
    session = GuiSession(state_dir=state)
    session.project_open({"path": str(tmp_path / "work" / "FAp_1000C.rex")})
    httpd = _start(session)
    yield httpd.link, session, tmp_path
    session.close()
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def window(browser, served):
    """Opens the page at a size; every page is checked for errors as it goes."""
    pages = []

    def show(width=1440, height=900):
        page = browser.new_page(viewport={"width": width, "height": height})
        page.errors = []
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.goto(served[0])
        page.locator("section.graphs canvas").first.wait_for()
        page.locator("section.model table").first.wait_for()
        page.wait_for_timeout(300)
        pages.append(page)
        return page

    yield show
    for page in pages:
        assert page.errors == []
        page.close()


def _button(page):
    return page.locator("header.topbar button").first


def _rows(page):
    return page.get_by_role("treeitem")


def _row(page, name: str):
    return page.get_by_role("treeitem").filter(has_text=name)


def _names(page) -> list[str]:
    return page.locator("[role=treeitem] .name").all_inner_texts()


def _boxes(page) -> dict:
    page.wait_for_timeout(250)      # a chart is sized in the observer's frame
    return page.evaluate(SNAP, LANDMARKS)


def _opened(page, name: str) -> None:
    expect(page.locator("header .fm-name")).to_have_text(re.compile(name))
    expect(page.locator("[role=treeitem][aria-selected=true] .name")).to_have_text(name)


def test_the_rows_say_where_each_project_stands_and_stay_where_they_are(window, served):
    page = window()
    _button(page).click()
    expect(_rows(page)).to_have_count(7)
    assert _names(page) == ROWS
    states = page.locator("[role=treeitem] .state").all_inner_texts()
    fitted = states[2]
    assert re.fullmatch(r"\d+\.\d\d.%", fitted)
    assert states == ["", "not fitted", fitted, fitted, "1 offer waits", fitted, "Not found"]
    assert page.locator("aside.bar h3").all_inner_texts() == ["Elsewhere"]
    # no control that does nothing: a row with nothing under it has no arrow
    assert page.locator("aside.bar .twist").count() == 6

    where = [_rows(page).nth(i).bounding_box() for i in range(7)]
    for name in ("FAp_1200C", "far", "FAp_900C"):
        _row(page, name).click()
        _opened(page, name)
        assert served[1].project.path.stem == name
        assert _names(page) == ROWS
        assert [_rows(page).nth(i).bounding_box() for i in range(7)] == where

    # a project that will not open says why beside the list, and nothing moves
    _row(page, "broken").click()
    expect(page.locator("aside.bar [role=alert]")).to_contain_text("history")
    assert served[1].project.path.stem == "FAp_900C"
    assert [_rows(page).nth(i).bounding_box() for i in range(7)] == where


def _arrow(page, name: str):
    return page.get_by_role("button", name=f"What is under {name}", exact=True)


def _under(page) -> list[tuple[str, str]]:
    """The rows under the projects: each one's name and what it says at its right."""
    rows = page.locator("[role=treeitem]:not([aria-level='1'])")
    return list(zip(rows.locator(".name").all_inner_texts(), rows.locator(".state").all_inner_texts()))


@pytest.mark.parametrize("size", [(1440, 900), (1280, 800)])
def test_the_files_unfold_and_a_click_shows_one(window, served, monkeypatch, size):
    import rietx.gui.session as gui_session

    ran: list = []
    monkeypatch.setattr(gui_session.subprocess, "Popen", lambda cmd, **kw: ran.append(cmd))
    _, session, root = served
    mine = root / "work" / "FAp_1100C.rex"
    (mine / "exports" / "FAp_1100C.cif").write_text("x", encoding="utf-8")
    page = window(*size)
    _button(page).click()
    expect(_rows(page)).to_have_count(7)
    before = _boxes(page)
    _arrow(page, "FAp_1100C").click()
    expect(_rows(page)).to_have_count(8)
    page.get_by_role("treeitem", name="Files", exact=True).click()
    expect(_rows(page)).to_have_count(10)
    assert _under(page) == [("Files", ""), ("FAP.XRA", "pattern"), ("FAp_1100C.cif", "export")]
    # unfolding opens no project, and asks nothing of the page beside it
    assert session.project.path.stem == "FAp_1000C" and _boxes(page) == before
    _row(page, "FAp_1100C.cif").click()
    page.wait_for_timeout(500)
    assert len(ran) == 1 and ran[0][-1] in (str(mine / "exports" / "FAp_1100C.cif"), str(mine / "exports"))
    # what is unfolded stays so over the bar closing, and an export made since is in it
    (mine / "exports" / "later.csv").write_text("x", encoding="utf-8")
    _button(page).click()
    expect(page.locator(BAR)).to_have_count(0)
    _button(page).click()
    expect(_rows(page)).to_have_count(11)
    _arrow(page, "FAp_1100C").click()
    expect(_rows(page)).to_have_count(7)


def test_the_keys_go_in_and_out_of_a_project(window):
    page = window()
    page.keyboard.press("ControlOrMeta+Shift+KeyE")
    expect(_row(page, "FAp_1000C")).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(_row(page, "FAp_1000C")).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("ArrowRight")
    files = page.get_by_role("treeitem", name="Files", exact=True)
    expect(files).to_be_focused()
    page.keyboard.press("Enter")
    expect(files).to_have_attribute("aria-expanded", "true")
    expect(_row(page, "FAP.XRA")).to_be_visible()
    page.keyboard.press("ArrowRight")
    expect(_row(page, "FAP.XRA")).to_be_focused()
    page.keyboard.press("ArrowLeft")
    expect(files).to_be_focused()
    page.keyboard.press("ArrowLeft")
    expect(_row(page, "FAP.XRA")).to_have_count(0)
    page.keyboard.press("ArrowLeft")
    expect(_row(page, "FAp_1000C")).to_be_focused()
    page.keyboard.press("ArrowLeft")
    expect(_rows(page)).to_have_count(7)
    # a click on an arrow leaves the keys with the row, so `r` begins no fit
    _arrow(page, "FAp_1100C").click()
    expect(_row(page, "FAp_1100C")).to_be_focused()


@pytest.fixture
def agent(served, monkeypatch):
    """An agent at the window, fitting again and again in a copy of FAp_1000C."""
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    link, _, root = served
    url, _, key = link.partition("?")
    write_record(root / "state", url=url, key=next(iter(parse_qs(key).values()))[0])
    live = attach(state_dir=root / "state")
    copy = live.copy_project()
    live.working("Free the strain")
    stop, ended, started = threading.Event(), [], []

    def work():
        try:
            while not stop.is_set():
                started.append(time.monotonic())
                copy.refinement.set_values({"instrument.zero_shift": 0.03, "phases.0.cell.a": 9.39})
                copy.fit(plan="mccusker_default")
        except RefinementCancelled as exc:
            ended.append(exc)

    fit = threading.Thread(target=work, daemon=True)
    fit.start()
    yield live, copy, started, ended
    stop.set()
    fit.join(60)


def test_an_agents_fit_is_under_its_project_after_a_switch_away_and_back(window, served, agent):
    live, copy, started, ended = agent
    _, session, _ = served
    page = window()
    _button(page).click()
    own = _row(page, "FAp_1000C").locator(".state")
    expect(own).to_have_text(re.compile(r"^agent \d/\d$"), timeout=30000)
    _row(page, "FAp_1000C").hover()
    expect(page.locator("#window-tip")).to_contain_text("An agent is fitting a copy of it", timeout=30000)
    _arrow(page, "FAp_1000C").click()
    expect(own).to_have_text(re.compile(r"^\d+\.\d\d.%$"))
    row = _row(page, "Free the strain")
    _tip_beside(page, row)
    # between two fits it says the last one's Rwp
    expect(row.locator(".state")).to_have_text(re.compile(r"^\d/\d$"), timeout=30000)
    for name in ("FAp_1200C", "FAp_1000C"):
        _row(page, name).click()
        _opened(page, name)
        n = len(started)
        expect(row).to_have_count(1)
        expect(row.locator(".state")).to_have_text(re.compile(r"^\d/\d$"), timeout=30000)
        deadline = time.monotonic() + 60    # it goes on, wherever the person is
        while len(started) <= n and time.monotonic() < deadline:
            page.wait_for_timeout(100)
        assert len(started) > n and ended == []
    # the project the fit is in is still the agent's own copy
    assert session.project.path.stem == "FAp_1000C" and copy.path != session.project.path

    # from another project, its row goes to the agent's work
    _row(page, "FAp_900C").click()
    _opened(page, "FAp_900C")
    row.click()
    _opened(page, "FAp_1000C")
    expect(page.get_by_role("tab", name=re.compile("^History"))).to_have_attribute("aria-selected", "true")
    expect(page.locator(".atop .doing")).to_have_text("Agent is fitting", timeout=30000)
    end = time.monotonic() + 60
    while not ended and time.monotonic() < end:
        button = page.locator(".feed .now").get_by_role("button", name="Stop", exact=True)
        if button.count():
            button.click()
        page.wait_for_timeout(500)
    assert ended
    expect(row.locator(".state")).to_have_text(re.compile(r"\d\.\d\d.%"))


def test_a_floating_bar_closes_on_a_copy_and_stays_for_its_arrows(window, agent):
    page = window(1280, 800)
    before = _boxes(page)
    _button(page).click()
    _arrow(page, "FAp_1000C").click()
    row = _row(page, "Free the strain")
    expect(row).to_have_count(1)
    assert _boxes(page) == before
    row.click()
    expect(page.locator(BAR)).to_have_count(0)
    expect(page.get_by_role("tab", name=re.compile("^History"))).to_have_attribute("aria-selected", "true")


def test_the_tooltip_has_what_the_row_leaves_out(window):
    page = window()
    _button(page).click()
    _row(page, "FAp_1100C").hover()
    tip = page.locator("#window-tip")
    expect(tip).to_contain_text("the model was changed after it")
    expect(tip).to_contain_text("(P 63/m)")
    page.mouse.move(900, 500)
    _row(page, "far").hover()
    expect(tip).to_contain_text("Opened")


def test_an_unapplied_edit_is_offered_back_on_return(window):
    page = window()
    _button(page).click()
    page.locator('.params [data-path="phases.0.cell.a"]').first.click()
    page.wait_for_selector("input.editor")
    page.keyboard.press("Control+A")
    page.keyboard.type("9.4")
    page.keyboard.press("Enter")
    waiting = page.locator(".actions .pending")
    expect(waiting).to_have_text("1 pending")
    _row(page, "FAp_1200C").click()
    _opened(page, "FAp_1200C")
    _row(page, "FAp_1000C").click()
    page.locator(".rc-dialog").get_by_role("button", name="Restore", exact=True).click()
    expect(waiting).to_have_text("1 pending")


def _cut(page) -> float:
    """How far the atom table's last control runs past its box's right edge, in px.

    The control, never the table: the last cell ends in 20 px of padding, and at
    exactly this width the example's own table leaves 7 px of that outside.
    """
    return page.evaluate("""() => {
      const box = document.querySelector('section.model .atomsw').getBoundingClientRect();
      const drawn = [...document.querySelectorAll('section.model .atomtab :is(button, input)')];
      return Math.max(...drawn.map((e) => e.getBoundingClientRect().right)) - box.right;
    }""")


def test_it_docks_where_the_three_fit_and_floats_a_pixel_below(window):
    least = _docks_at()
    page = window(least)
    _button(page).click()
    expect(_rows(page)).to_have_count(7)
    bar, graphs = page.locator(BAR), page.locator("section.graphs")
    assert bar.bounding_box()["x"] + bar.bounding_box()["width"] == graphs.bounding_box()["x"]
    assert graphs.bounding_box()["width"] >= 382 and _cut(page) <= 0
    _button(page).click()
    expect(bar).to_have_count(0)

    page = window(least - 1)
    before = _boxes(page)
    _button(page).click()
    expect(_rows(page)).to_have_count(7)
    assert _boxes(page) == before
    page.keyboard.press("Escape")
    expect(page.locator(BAR)).to_have_count(0)
    _button(page).click()
    _row(page, "FAp_1200C").click()
    expect(page.locator(BAR)).to_have_count(0)
    expect(page.locator("header .fm-name")).to_have_text(re.compile("FAp_1200C"))


@pytest.mark.parametrize("size", [(1920, 1000), (1440, 900), (1280, 800), (800, 900)])
def test_a_resting_pointer_floats_it_and_moves_nothing(window, served, size):
    page = window(*size)
    bar, at = page.locator(BAR), _button(page).bounding_box()
    x, y = at["x"] + at["width"] / 2, at["y"] + at["height"] / 2
    before = _boxes(page)

    # crossing it opens nothing
    page.mouse.move(x + 300, y)
    page.mouse.move(x, y, steps=4)
    page.wait_for_timeout(150)
    page.mouse.move(x + 300, y, steps=4)
    page.wait_for_timeout(700)
    expect(bar).to_have_count(0)

    page.mouse.move(x, y)
    expect(_rows(page)).to_have_count(7)
    assert _boxes(page) == before
    # in the button's tooltip's place
    assert page.locator("#window-tip").count() == 0
    # the way to a row, slow enough to be a hand
    row = _row(page, "FAp_1200C").bounding_box()
    page.mouse.move(row["x"] + 40, row["y"] + 10, steps=25)
    page.wait_for_timeout(500)
    expect(bar).to_have_count(1)
    # a menu of the bar's own holds it while the pointer is on the menu
    page.mouse.click(row["x"] + 40, row["y"] + 10, button="right")
    page.get_by_role("menuitem", name="Open", exact=True).hover()
    page.wait_for_timeout(500)
    expect(bar).to_have_count(1)
    page.keyboard.press("Escape")
    expect(page.get_by_role("menu")).to_have_count(0)
    expect(bar).to_have_count(1)

    # leaving it closes it, and so does Esc
    page.mouse.move(size[0] - 40, size[1] / 2, steps=5)
    expect(bar).to_have_count(0)
    page.mouse.move(x, y)
    expect(bar).to_have_count(1)
    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)
    assert _boxes(page) == before
    # nothing of it is kept
    assert "project_bar" not in served[1].settings()["ui"]

    # a pick opens and closes it
    page.mouse.move(size[0] - 40, size[1] / 2)
    page.mouse.move(x, y)
    _row(page, "FAp_1200C").click()
    expect(page.locator("header .fm-name")).to_have_text(re.compile("FAp_1200C"))
    expect(bar).to_have_count(0)


@pytest.mark.parametrize(("size", "docked"), [((1440, 900), True), ((1280, 800), False), ((800, 900), False)])
def test_a_click_keeps_a_hovered_bar(window, served, size, docked):
    page = window(*size)
    before = _boxes(page)
    _button(page).hover()
    expect(_rows(page)).to_have_count(7)
    _button(page).click()
    page.mouse.move(size[0] - 40, size[1] / 2, steps=5)
    page.wait_for_timeout(700)
    bar = page.locator(BAR)
    expect(bar).to_have_count(1)
    assert ("docked" in bar.get_attribute("class")) is docked
    assert (_boxes(page) == before) is not docked
    kept = served[1].settings()["ui"].get("project_bar")
    assert kept is (True if docked else None)   # a floating one is for the moment

    # docked, it is there again when the page is
    page.reload()
    page.locator("section.model table").first.wait_for()
    if docked:
        expect(_rows(page)).to_have_count(7)
    else:
        page.wait_for_timeout(500)
        expect(bar).to_have_count(0)
        _button(page).click()
        expect(bar).to_have_count(1)
    _button(page).click()
    expect(bar).to_have_count(0)
    # the pointer still rests on the button it closed the bar with
    page.wait_for_timeout(800)
    expect(bar).to_have_count(0)
    assert served[1].settings()["ui"].get("project_bar") is (False if docked else None)


def test_a_bar_left_open_hides_where_it_cannot_dock_and_comes_back(window, served):
    kept = lambda: served[1].settings()["ui"]["project_bar"]  # noqa: E731
    least = _docks_at()
    page = window(least)
    bar, button = page.locator(BAR), _button(page)
    button.click()
    expect(_rows(page)).to_have_count(7)
    _row(page, "FAp_900C").focus()
    for width in (least - 1, 800):              # 800 px is one column
        page.set_viewport_size({"width": width, "height": 900})
        expect(bar).to_have_count(0)
        if width == least - 1:
            expect(button).to_be_focused()      # not lost with the row it was on
        expect(button).to_have_attribute("aria-label", "Show the projects")
        page.mouse.move(width - 40, 450)
        before = _boxes(page)
        # each way of calling it up floats it, and each way of closing it leaves the choice
        for call in (button.click, lambda: page.keyboard.press("ControlOrMeta+Shift+KeyE")):
            for close in (button.click, lambda: page.keyboard.press("Escape"),
                          _row(page, "FAp_1000C").click):
                call()
                expect(page.locator(f"{BAR}:not(.docked)")).to_have_count(1)
                page.mouse.move(width - 40, 450)
                page.wait_for_timeout(500)
                expect(bar).to_have_count(1)
                assert _boxes(page) == before
                close()
                expect(bar).to_have_count(0)
                page.mouse.move(width - 40, 450)
        button.hover()
        expect(_rows(page)).to_have_count(7)
        page.mouse.move(width - 40, 450, steps=5)
        expect(bar).to_have_count(0)
        assert kept() is True
        page.set_viewport_size({"width": least, "height": 900})
        expect(page.locator(f"{BAR}.docked")).to_have_count(1)

    # the same at start, and one called up there gives way to the docked one
    page = window(1280, 800)
    page.wait_for_timeout(500)
    expect(page.locator(BAR)).to_have_count(0)
    _button(page).click()
    expect(page.locator(BAR)).to_have_count(1)
    page.set_viewport_size({"width": 1500, "height": 800})
    expect(page.locator(f"{BAR}.docked")).to_have_count(1)
    assert kept() is True


def test_a_bar_that_goes_with_the_width_keeps_its_dialog_and_the_keyboard(window, served):
    least = _docks_at()
    page = window(least)
    bar, button = page.locator(BAR), _button(page)
    dialog = page.locator(f"{BAR} [role=dialog]")
    size = lambda w: page.set_viewport_size({"width": w, "height": 900})  # noqa: E731
    button.click()
    _row(page, "moved").click()
    page.get_by_role("menuitem", name="Locate…").click()
    dialog.wait_for()
    size(least - 1)
    expect(page.locator(f"{BAR}:not(.docked)")).to_have_count(1)
    expect(dialog).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)
    size(least)
    expect(page.locator(f"{BAR}.docked")).to_have_count(1)
    button.click()                              # the choice is closed now
    expect(bar).to_have_count(0)

    # called up where it cannot dock, it goes as the window widens
    size(least - 1)
    button.click()
    _row(page, "FAp_900C").focus()
    size(least)
    expect(bar).to_have_count(0)
    expect(button).to_be_focused()

    # and it does not outlive the project
    size(least - 1)
    button.click()
    expect(bar).to_have_count(1)
    page.locator("header .fm-name").click()
    page.get_by_role("menuitem", name="Close").click()
    expect(bar).to_have_count(0)
    page.locator("button.row", has_text="FAp_1000C").first.click()
    page.locator("section.model table").first.wait_for()
    page.wait_for_timeout(300)
    expect(bar).to_have_count(0)


def _tip_beside(page, row) -> None:
    """The row's tooltip is right of the bar, level with the row, and in the window."""
    page.mouse.move(page.viewport_size["width"] - 40, 300)
    expect(page.locator("#window-tip")).to_have_count(0)
    row.hover()
    tip = page.locator("#window-tip.placed")
    expect(tip).to_be_visible()
    tip, bar, at = tip.bounding_box(), page.locator(BAR).bounding_box(), row.bounding_box()
    assert tip["x"] >= bar["x"] + bar["width"]
    assert tip["x"] + tip["width"] <= page.viewport_size["width"]
    assert tip["y"] >= 0 and tip["y"] + tip["height"] <= page.viewport_size["height"]
    assert tip["y"] <= at["y"] + at["height"] and tip["y"] + tip["height"] >= at["y"]


@pytest.mark.parametrize("size", [(1440, 900), (1280, 330), (560, 800)])
def test_a_tooltip_stands_beside_the_bar_and_over_no_row(window, served, size):
    _, _, root = served
    export = root / "work" / "FAp_1000C.rex" / "exports" / "a_long_name_that_no_row_has_room_for.csv"
    export.write_text("x", encoding="utf-8")
    page = window(*size)
    _button(page).click()
    _arrow(page, "FAp_1000C").click()
    page.get_by_role("treeitem", name="Files", exact=True).click()
    expect(_rows(page)).to_have_count(10)
    for i in range(10):
        _rows(page).nth(i).scroll_into_view_if_needed()
        _tip_beside(page, _rows(page).nth(i))
    _tip_beside(page, _arrow(page, "far"))
    page.locator("aside.bar h2").hover()
    expect(page.locator("#window-tip.placed")).to_be_visible()
    assert page.locator("#window-tip").bounding_box()["x"] >= 236


def test_the_keyboard_opens_it_walks_it_and_comes_back(window):
    page = window(1280, 800)
    page.locator("header .fm-name").focus()
    page.keyboard.press("Control+Shift+E")
    focused = lambda: page.evaluate("document.activeElement.querySelector?.('.name')?.textContent")  # noqa: E731
    page.wait_for_function("document.activeElement.getAttribute('role') === 'treeitem'")
    assert focused() == "FAp_1000C"
    page.keyboard.press("ArrowDown")
    assert focused() == "FAp_1100C"
    page.keyboard.press("End")
    assert focused() == "moved"
    page.keyboard.press("f")
    assert focused() == "FAp_900C"
    page.keyboard.press("Shift+F10")
    page.get_by_role("menuitem", name="Open", exact=True).wait_for()
    page.keyboard.press("Escape")
    expect(page.locator(BAR)).to_have_count(1)
    page.keyboard.press("Escape")
    expect(page.locator(BAR)).to_have_count(0)
    expect(_button(page)).to_be_focused()
    # focus alone opens nothing, and shows the button's words
    page.wait_for_timeout(700)
    expect(page.locator(BAR)).to_have_count(0)
    page.keyboard.press("Tab")
    page.keyboard.press("Shift+Tab")
    expect(page.locator("#window-tip")).to_contain_text("Show the projects")
    page.keyboard.press("Enter")
    page.wait_for_function("document.activeElement.getAttribute('role') === 'treeitem'")


def test_a_run_greys_the_other_rows_and_says_why(window, served):
    _, session, _ = served
    page = window()
    _button(page).click()
    expect(_rows(page)).to_have_count(7)

    def run(state, **more):
        with session._cond:
            session._state = state
            session._run = {**session._run, "kind": "fit", "status": None, **more}
            session._cond.notify_all()

    run("running", stage="cell", stage_index=2, n_stages=6)
    try:
        expect(page.locator("[role=treeitem][aria-disabled=true]")).to_have_count(6)
        expect(_row(page, "FAp_1000C").locator(".state")).to_have_text("fitting 2/6")
        _row(page, "FAp_1200C").hover()
        expect(page.locator("#window-tip")).to_contain_text("A run is in flight")
        # by the pointer itself: playwright's click waits for an enabled row
        page.mouse.down()
        page.mouse.up()
        _row(page, "FAp_1200C").focus()
        expect(_row(page, "FAp_1200C")).to_be_focused()
        page.keyboard.press("Enter")
        page.wait_for_timeout(300)
        assert session.project.path.stem == "FAp_1000C"
        run("running", stage="biso", stage_index=3)
        expect(_row(page, "FAp_1000C").locator(".state")).to_have_text("fitting 3/6")
    finally:
        run("idle", status="converged")
    expect(page.locator("[role=treeitem][aria-disabled=true]")).to_have_count(0)
    _row(page, "FAp_1200C").click()
    _opened(page, "FAp_1200C")


def test_a_project_in_use_asks_and_the_list_stays(window, served, monkeypatch):
    from rietx import _writer

    link, session, root = served
    real = _writer.other_writer
    theirs = _writer.Writer(_writer.WINDOW, 1, "here", "me", 1.7e9, "running", "http://127.0.0.1:1/")
    monkeypatch.setattr(_writer, "other_writer",
                        lambda p: theirs if Path(p).stem == "far" else real(p))
    held = session._hold

    def hold(path, **kw):
        if Path(path).stem == "far":
            raise session._in_use(Path(path), theirs)
        return held(path, **kw)

    monkeypatch.setattr(session, "_hold", hold)
    page = window()
    _button(page).click()
    expect(_row(page, "far").locator(".state")).to_have_text("In use")
    _row(page, "far").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    monkeypatch.undo()
    dialog.get_by_role("button", name=re.compile("copy", re.I)).click()
    expect(page.locator("header .fm-name")).to_have_text(re.compile("far"))
    # the copy was asked for from the list, so the list is still that folder's
    assert session.projects()["folder"] == str((root / "work").resolve())


def test_a_window_with_no_project_has_no_bar(window):
    page = window()
    _button(page).click()
    expect(page.locator(BAR)).to_have_count(1)
    page.locator("header .fm-name").click()
    page.get_by_role("menuitem", name="Close project").click()
    page.locator(".start").wait_for()
    expect(page.locator(BAR)).to_have_count(0)
    expect(_button(page)).to_be_disabled()
