"""WP-2391: the watching window in a real browser, over another process's fit.

The page opens with ``rietx gui --watch``'s own session and server. A second
process refines the project, one line of Python at a time, as an agent's script
does (``tests/test_gui_watching.py``). Every press here is a mouse click.

Skips without playwright or a chromium, as its siblings do, CI included.
"""

from __future__ import annotations

import re
import threading

import pytest

from rietx.gui import build_server
from rietx.gui.watching import WatchSession
from tests.test_gui_server import _project
from tests.test_gui_watching import Agent, _bytes
from tests.test_project import _write_xye
from tests.test_refine_synthetic import synthesize

playwright = pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

from tests.test_gui_bottom_panel_browser import _lined_up  # noqa: E402
from tests.test_watch_browser import _chromium  # noqa: E402

pytestmark = pytest.mark.xdist_group("gui-watching")

#: A fit on a loaded machine; a guard, never a timer.
WAIT = 60_000


@pytest.fixture(scope="module")
def pattern_file(tmp_path_factory):
    return _write_xye(tmp_path_factory.mktemp("watch-data") / "synth.xye", synthesize())


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture
def agent():
    a = Agent()
    yield a
    a.end()


@pytest.fixture
def opened(tmp_path, browser):
    """Opens a page on a watched path, and fails the test on any refused request."""
    closing, refused = [], []

    def open_(path, width=1440, height=900, scale=1, **settings):
        session = WatchSession(path, state_dir=tmp_path / "state", poll=0.1)
        if settings:
            session.settings_patch({"ui": settings})
        httpd = build_server(session, port=0)
        threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02},
                         daemon=True).start()
        page = browser.new_page(viewport={"width": width, "height": height},
                                device_scale_factor=scale)
        page.on("response", lambda r: refused.append((r.status, r.request.method, r.url))
                if r.status == 403 or r.status >= 500 else None)
        page.on("pageerror", lambda e: refused.append(("script", str(e))))
        page.goto(httpd.link)
        closing.append((page, session, httpd))
        return page

    yield open_
    for page, session, httpd in closing:
        page.close()
        session.close()
        httpd.shutdown()
        httpd.server_close()
    assert not refused


def _tab(page, name: str):
    return page.get_by_role("tab", name=re.compile(rf"^{name}\d*$"))


def _steps(page):
    """History's Table, which has a row for each step."""
    _tab(page, "History").click()
    page.get_by_role("group", name="History view").get_by_role("button", name="Table", exact=True).click()


def _status(page):
    return page.locator(".statusbar .run")


def test_the_window_follows_a_fit_from_before_it_exists(opened, agent, tmp_path, pattern_file):
    root = tmp_path / "sample.rex"
    page = opened(root)
    expect(page.locator(".waiting")).to_contain_text("Waiting for a project at")
    expect(page.locator(".topbar .mode")).to_have_text("Watching")
    expect(page.locator(".start")).to_have_count(0)
    ground = "e => getComputedStyle(document.querySelector(e)).backgroundColor"
    assert page.evaluate(ground, "header.topbar") != page.evaluate(ground, "footer.statusbar")

    _project(root, pattern_file)
    expect(_tab(page, "Parameters")).to_be_visible(timeout=WAIT)
    expect(_status(page)).to_have_text("No fit yet")

    agent.do(f"p = rx.Project.open({str(root)!r})")
    page.get_by_role("button", name="Show the console").click()
    _steps(page)
    rows = page.locator(".history [data-node]")
    agent.do("p.refinement.set_vary(['instrument.zero_shift'], False)")
    expect(rows).to_have_count(2, timeout=WAIT)

    # the fit stands at its second stage, so the window is seen mid-fit
    agent.start("p.fit(plan=p.doc.plan or 'mccusker_default', events=held('stage_start'))")
    steps = agent.steps()
    next(steps), next(steps)
    stop = page.get_by_role("button", name="Stop", exact=True)
    expect(stop).to_be_visible(timeout=WAIT)
    expect(page.locator(".graphs .gtitle")).to_contain_text("Rwp", timeout=WAIT)
    expect(rows).to_have_count(3, timeout=WAIT)  # the start, the edit and one stage
    assert agent.let_go() == "ok"
    expect(_status(page)).to_have_text(
        re.compile(r"^Last fit finished: Rwp \d+\.\d\d %, [\d.]+ s$"), timeout=WAIT)
    expect(rows.nth(3)).to_be_attached(timeout=WAIT)  # the steps can land after the words
    expect(stop).to_be_hidden()

    # the Console has the edit's call and the fit's stages
    _tab(page, "Console").click()
    console = page.locator(".bottom")
    expect(console).to_contain_text("read_only=True")
    expect(console).to_contain_text("set_vary")
    said = console.inner_text()
    assert said.index("set_vary") < said.index("the other process started a fit")
    expect(console.locator("button", has_text="engine events")).to_be_visible()
    before = _bytes(root)

    # the report of a fit this process never ran
    _tab(page, "Report").click()
    expect(page.get_by_role("heading", name="Suggestions")).to_be_visible(timeout=WAIT)
    assert _bytes(root) == before


def test_no_control_changes_the_model(opened, agent, tmp_path, pattern_file):
    """Each tab as drawn: what edits is absent or off, and presses do nothing."""
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r}); p.fit(plan=p.doc.plan or 'mccusker_default')")
    page = opened(root)
    expect(page.locator(".graphs .gtitle")).to_contain_text("Rwp", timeout=WAIT)
    before = _bytes(root)
    for name in ("Refine ticked", "Apply", "Revert"):
        expect(page.get_by_role("button", name=name, exact=True)).to_have_count(0)
    expect(_tab(page, "Interactive")).to_have_count(0)
    expect(page.get_by_role("button", name="Refinement")).to_have_count(0)

    model = page.locator("section.model")
    expect(model.locator("input.vary").first).to_be_visible()
    assert model.locator("input.vary:enabled").count() == 0
    _tab(page, "Plan").click()
    expect(model.locator("input.sn").first).to_be_visible()
    assert model.locator("input.sn:enabled").count() == 0
    _tab(page, "Text").click()
    text = model.locator(".cm-content")
    expect(text).to_be_visible(timeout=WAIT)
    was = text.inner_text()
    text.click()
    page.keyboard.type("x")
    assert text.inner_text() == was

    _tab(page, "Background").click()
    chebyshev = page.get_by_role("button", name="Chebyshev", exact=True)
    expect(chebyshev).to_be_visible(timeout=WAIT)
    expect(chebyshev).to_be_disabled()

    # the keys an editing window acts on
    page.locator("footer.statusbar").click(position={"x": 700, "y": 12})
    for key in ("r", ".", "f", "x", "ControlOrMeta+Enter", "ControlOrMeta+z"):
        page.keyboard.press(key)
    page.keyboard.press("ControlOrMeta+k")
    palette = page.locator(".backdrop .panel")
    expect(palette).to_be_visible()
    for word in ("New project", "Workflow:", "Undo", "Run indexing", "Apply the edits"):
        assert word not in palette.inner_text()
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    assert _bytes(root) == before


def test_an_older_step_stays_on_screen_until_back_to_live(
        opened, agent, tmp_path, pattern_file):
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r}); p.fit(plan=p.doc.plan or 'mccusker_default')")
    page = opened(root)
    title = page.locator(".graphs .gtitle")
    expect(title).to_contain_text("Rwp", timeout=WAIT)
    last = title.inner_text()
    what, live = page.locator(".topbar .what"), page.get_by_role("button", name="Back to live")
    expect(what).to_have_text("Following the newest step")
    expect(live).to_be_hidden()
    topbar = page.locator(".topbar > *")
    boxes = [topbar.nth(i).bounding_box() for i in (0, 1)]

    page.get_by_role("button", name="Show the console").click()
    _steps(page)
    row = page.locator(".history [data-node]").nth(2)
    node = row.get_attribute("data-node")
    row.get_by_role("button", name="Show", exact=True).click()
    expect(what).to_have_text(f"Showing {node}", timeout=WAIT)
    expect(title).to_contain_text(f"Step {node}")
    older = title.inner_text()
    # nothing drawn from that step is called the last fit or the current one
    graphs, key = page.locator(".graphs"), page.locator(".graphs .legend")
    expect(key).to_contain_text(f"Step {node}")
    expect(page.locator(".statusbar")).to_contain_text("Newest fit finished")
    plot = page.locator(".graphs .u-over").first
    plot.hover()
    expect(page.locator(".statusbar")).to_contain_text(f"Step {node}")
    page.mouse.move(2, 2)
    for name, says in (("Background", f"Step {node}"), ("Structure", f"Structure at step {node}"),
                       ("Pattern", f"Step {node}")):
        _tab(page, name).click()
        expect(title).to_contain_text(says, timeout=WAIT)
        if name == "Background":  # its controls come with its answer
            expect(graphs.get_by_role("group", name="Held terms")).to_be_visible(timeout=WAIT)
        assert not re.search("last fit|current", graphs.inner_text(), re.I), name
    expect(title).to_have_text(older)
    assert [topbar.nth(i).bounding_box() for i in (0, 1)] == boxes

    # the other process goes on: the list grows, the picture stays
    agent.do("p.refinement.set_vary(['instrument.zero_shift'], False)")
    expect(what).to_have_text(f"Showing {node}, 1 new step", timeout=WAIT)
    assert title.inner_text() == older
    expect(page.locator(".history [data-node]").last).to_contain_text("current")

    page.reload()  # what was picked, and what came since, are the server's
    expect(what).to_have_text(f"Showing {node}, 1 new step", timeout=WAIT)
    expect(title).to_have_text(older, timeout=WAIT)

    live.click()
    expect(what).to_have_text("Following the newest step", timeout=WAIT)
    expect(title).to_have_text(last)


def test_an_edited_model_is_not_called_the_last_fit(opened, agent, tmp_path, pattern_file):
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r}); p.fit(plan=p.doc.plan or 'mccusker_default')")
    page = opened(root)
    title, key = page.locator(".graphs .gtitle"), page.locator(".graphs .legend")
    expect(title).to_contain_text("Last fit", timeout=WAIT)
    agent.do("p.refinement.set_values({'phases.0.scale': 1e-5})")
    expect(title).to_contain_text("Current values", timeout=WAIT)
    expect(key).to_contain_text("Current values")
    expect(key).not_to_contain_text("Last fit")


def test_a_maximised_panel_stays_while_steps_land(
        opened, agent, tmp_path, pattern_file):
    """The panel maximised follows on and keeps its modes. The step asked for in
    History, a tab of the model's panel, shows in the graphs beside it."""
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r}); p.fit(plan=p.doc.plan or 'mccusker_default')")
    page = opened(root)
    title = page.locator(".graphs .gtitle")
    expect(title).to_contain_text("Rwp", timeout=WAIT)
    page.get_by_role("button", name="Show the console").click()
    page.get_by_role("button", name="Maximise the panel").click()
    expect(title).to_be_hidden()
    expect(page.locator(".topbar .mode")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("^(Refine|Run plan)"))).to_have_count(0)
    rows = page.locator(".history [data-node]")
    agent.do("p.refinement.set_vary(['instrument.zero_shift'], False)")
    expect(page.locator(".bottom")).to_contain_text("set_vary", timeout=WAIT)
    expect(title).to_be_hidden()  # a step that lands takes no room back
    page.get_by_role("button", name="Restore the panel").click()
    _steps(page)
    rows.nth(2).get_by_role("button", name="Show", exact=True).click()
    expect(title).to_be_visible(timeout=WAIT)
    expect(page.locator(".topbar .what")).to_contain_text("Showing n0002")


def test_new_settings_reach_the_panels_without_a_new_step(
        opened, agent, tmp_path, pattern_file):
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r}); p.fit(plan=p.doc.plan or 'mccusker_default')")
    page = opened(root)
    _tab(page, "Plan").click()
    plan = page.locator("section.model")
    expect(plan.locator("input.sn").first).to_be_visible(timeout=WAIT)
    agent.do("p.doc.plan.stages[0].name = 'renamed_by_the_agent'; p.save()")
    expect(plan.locator("input.sn").first).to_have_value("renamed_by_the_agent", timeout=WAIT)


def test_stop_asks_before_it_ends_the_other_fit(opened, agent, tmp_path, pattern_file):
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r})")
    page = opened(root)
    agent.start("p.fit(plan=p.doc.plan or 'mccusker_default', events=held('stage_start'))")
    assert agent.answer() == "held stage_start"
    stop = page.get_by_role("button", name="Stop", exact=True)
    expect(stop).to_be_visible(timeout=WAIT)
    stop.click()
    with page.expect_response("**/api/cancel"):
        page.get_by_role("menuitem", name="Stop the other process's fit").click()
    assert agent.let_go() == "RefinementCancelled"
    expect(_status(page)).to_have_text("Last fit stopped", timeout=WAIT)


def test_a_dead_process_is_said(opened, agent, tmp_path, pattern_file):
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r})")
    page = opened(root)
    agent.start("p.fit(plan=p.doc.plan or 'mccusker_default', events=lambda e: e['kind'] == 'stage_end' and os._exit(1))")
    agent.proc.wait()
    expect(_status(page)).to_have_text("Last fit ended without finishing", timeout=WAIT)


def test_the_top_bar_holds_its_words_in_a_narrow_window(opened, agent, tmp_path, pattern_file):
    """Ink against room, at the narrowest window the frame keeps side by side."""
    root = tmp_path / "a-project-with-a-rather-long-name-of-its-own.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r}); p.fit(plan=p.doc.plan or 'mccusker_default')")
    page = opened(root, width=720)
    expect(page.locator(".topbar .what")).to_be_visible(timeout=WAIT)
    out = page.evaluate("""() => {
      const bar = document.querySelector('.topbar').getBoundingClientRect();
      return [...document.querySelectorAll('.topbar > *')].filter((e) => {
        const r = e.getBoundingClientRect();
        return r.width && (r.right > bar.right + 1 || r.left < bar.left - 1);
      }).map((e) => e.className);
    }""")
    assert out == []


@pytest.mark.parametrize("density", ["reading", "compact"])
def test_both_bars_keep_one_baseline(opened, agent, tmp_path, pattern_file, density):
    """`gui/STYLE.md` § Type: words in a row share one baseline, and an icon beside
    them is centred on their capitals. In both states the top bar has, and while a
    fit runs, when the status bar has Stop."""
    root = tmp_path / "sample.rex"
    _project(root, pattern_file)
    agent.do(f"p = rx.Project.open({str(root)!r}); p.fit(plan=p.doc.plan or 'mccusker_default')")
    page = opened(root, scale=2, density=density)
    expect(_status(page)).to_contain_text("Last fit finished", timeout=WAIT)
    # the count is drawn with the report, after the sentence beside it
    expect(page.locator("footer.statusbar button.findings")).to_be_visible(timeout=WAIT)
    for bar in ("header.topbar", "footer.statusbar"):
        assert len(_lined_up(page, bar, f"following, {bar}")) >= 2
    page.get_by_role("button", name="Show the console").click()
    _steps(page)
    page.locator(".history [data-node]").nth(2).get_by_role("button", name="Show", exact=True).click()
    expect(page.get_by_role("button", name="Back to live")).to_be_visible(timeout=WAIT)
    assert len(_lined_up(page, "header.topbar", "an older step")) >= 4
    # the stage is held as it starts, so the words stand still to be measured
    agent.start("p.fit(plan=p.doc.plan or 'mccusker_default', events=held('stage_start'))")
    assert agent.answer() == "held stage_start"
    expect(page.get_by_role("button", name="Stop", exact=True)).to_be_enabled(timeout=WAIT)
    page.wait_for_timeout(500)
    _lined_up(page, "footer.statusbar", "running")
    page.get_by_role("button", name="Stop", exact=True).click()
    ask = page.get_by_role("menuitem", name="Stop the other process")
    # nothing in this menu takes a tick, so its words start where its padding ends
    inset = ask.evaluate("""(row) => {
      const words = document.createRange();
      words.selectNodeContents(row.querySelector('.label'));
      const r = row.getBoundingClientRect(), w = words.getBoundingClientRect();
      return [w.left - r.left, r.right - w.right];
    }""")
    assert inset[0] <= 10.5 and inset[1] >= inset[0] - 0.5, inset
    with page.expect_response("**/api/cancel"):
        ask.click()
    assert agent.let_go() == "RefinementCancelled"


def test_a_series_is_watched_on_the_series_graphs(opened, agent, tmp_path, pattern_file):
    """Pattern, Trends and Map while it runs, after it stops, and nothing that steers it."""
    root, where = tmp_path / "sample.rex", tmp_path / "runs"
    _project(root, pattern_file)
    where.mkdir()
    agent.do(f"p = rx.Project.open({str(root)!r}, read_only=True);"
             f" data = rx.read_pattern({str(pattern_file)!r})")
    page = opened(where)
    expect(page.locator(".waiting")).to_contain_text("Waiting for a run in")
    agent.start("s = rx.refine_sequential([data] * 8, p.refinement.structure,"
                " p.refinement.instrument, plan='mccusker_default', x=range(300, 380, 10), x_label='T (K)',"
                f" label='heating ramp', telemetry={str(where)!r},"
                " events=held('fit_start'))")
    steps = agent.steps()
    next(steps), next(steps), next(steps)  # two patterns have landed
    rows = page.locator(".steppane table.places tbody tr")
    expect(rows).to_have_count(8, timeout=WAIT)
    expect(page.locator(".topbar .name")).to_have_text("heating ramp")
    # each landed pattern has its Rwp, and the graph its fit once it is clicked
    expect(rows.nth(1).locator("td").nth(3)).to_have_text(re.compile(r"^\d+\.\d\d$"), timeout=WAIT)
    rows.nth(0).click()
    expect(page.locator(".gtitle")).to_contain_text("1 of 8, Rwp")
    _tab(page, "Trends").click()
    expect(page.locator(".graphs .stack")).to_be_visible()
    _tab(page, "Map").click()
    expect(page.locator(".graphs .gtitle")).to_contain_text("synth")
    page.locator(".steps .step", has_text="Patterns").click()
    expect(page.locator(".steppane")).to_contain_text("The order and the values of T (K) came from")
    expect(page.locator(".steppane td", has_text="synth.xye")).to_have_count(8)
    expect(page.locator(".steps .step")).to_have_count(3)  # no first fit to set up
    for name in ("Add files…", "Run series", "First fit", "Open a working copy"):
        expect(page.get_by_role("button", name=name)).to_have_count(0)
    # Stop asks first, and what landed stays
    page.locator(".stopslot button").click()
    with page.expect_response("**/api/cancel"):
        page.get_by_role("menuitem", name="Stop the other process").click()
    assert agent.let_go() == "ok"  # a stopped series returns what it has
    expect(_status(page)).to_contain_text("Last series stopped", timeout=WAIT)
    page.locator(".steps .step", has_text=re.compile("Run")).click()
    expect(page.locator(".steppane .status")).to_contain_text("Stopped after 2 of 8 fits")
    _tab(page, "Trends").click()
    expect(page.locator(".graphs .stack")).to_be_visible()


def test_a_fit_with_no_project_shows_its_name_its_state_and_its_last_curve(
        opened, agent, tmp_path, pattern_file):
    root, where = tmp_path / "sample.rex", tmp_path / "runs"
    _project(root, pattern_file)
    where.mkdir()
    agent.do(f"p = rx.Project.open({str(root)!r}, read_only=True);"
             f" data = rx.read_pattern({str(pattern_file)!r})")
    page = opened(where)
    agent.do("r = rx.Refinement(p.refinement.structure, p.refinement.instrument)"
             f".fit(data, plan='mccusker_default', label='candidate 3', telemetry={str(where)!r})")
    expect(page.locator(".topbar .name")).to_have_text("candidate 3", timeout=WAIT)
    expect(page.locator(".gtitle")).to_contain_text("Rwp", timeout=WAIT)
    expect(_status(page)).to_contain_text("Last fit finished")
    expect(page.locator(".graphs canvas").first).to_be_visible()
    expect(page.locator(".model")).to_be_hidden()
    expect(page.locator(".graphs .tab")).to_have_text(["Pattern"])


def test_a_series_whose_process_died_shows_how_far_it_came(opened, agent, tmp_path, pattern_file):
    root, where = tmp_path / "sample.rex", tmp_path / "runs"
    _project(root, pattern_file)
    where.mkdir()
    agent.do(f"p = rx.Project.open({str(root)!r}, read_only=True);"
             f" data = rx.read_pattern({str(pattern_file)!r})")
    page = opened(where)
    agent.start("rx.refine_sequential([data] * 4, p.refinement.structure, p.refinement.instrument,"
                f" plan='mccusker_default', telemetry={str(where)!r},"
                " events=lambda e: e['kind'] == 'fit_start'"
                " and e['data'].get('series_index') == 2 and os._exit(1))")
    agent.proc.wait()
    expect(page.locator(".steppane .status")).to_have_text(
        "Ended without finishing, after 2 of 4 fits", timeout=WAIT)
    expect(page.get_by_role("progressbar", name="Series progress")).to_have_attribute(
        "aria-valuenow", "50")
    expect(_status(page)).to_have_text("Last series ended without finishing")
