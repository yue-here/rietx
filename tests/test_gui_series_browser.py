"""WP-2243: the series workflow, driven in chromium with real clicks.

The Patterns step loads three files of a cell ramp through the file chooser
Add files… opens, takes a typed coordinate for each, sorts them by it and sets
the walk; the Run step then runs the chain and fills its table as the fits
land. Every click is a mouse click on the element a person would press, and no
edit in the step moves the frame's landmarks (`gui/STYLE.md` principle 4).

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing.
"""

from __future__ import annotations

import pytest

from rietx.gui import GuiSession
from tests.test_gui_server import _project, _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_gui_layout_browser import (  # noqa: E402
    CUT,
    FORMS,
    LINE,
    NEXT_LANDMARKS,
    SNAP,
    _frames,
    _moved,
    _open_next,
)
from tests.test_watch_browser import _chromium  # noqa: E402

#: the project, the browser and the run the first test leaves are module
#: fixtures every later test reads, so the file runs on one worker
pytestmark = pytest.mark.xdist_group("series-browser")


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    """Three patterns of a cell ramp, 0.05 % a step, as files."""
    from tests.test_project import _write_xye
    from tests.test_sequential import A0, RAMP, _simulate

    root = tmp_path_factory.mktemp("series-browser")
    return [_write_xye(root / f"ramp{i}.xye", _simulate(A0 * (1 + RAMP * i), seed=300 + i))
            for i in range(3)]


@pytest.fixture(scope="module")
def gui(tmp_path_factory, files):
    """A project on the ramp's first pattern, served as ``rietx gui`` serves it."""
    project = _project(tmp_path_factory.mktemp("series-proj") / "ramp.rex", files[0])
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("series-state"))
    httpd = _start(session)
    try:
        yield httpd.link, session
    finally:
        session.close()
        httpd.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


def _rows(page) -> list[list[str]]:
    return page.locator("table.rows tbody tr").evaluate_all(
        "trs => trs.map(tr => [...tr.cells].map(td =>"
        " (td.querySelector('input')?.value ?? td.textContent).trim()))")


def _opens_on_series(page) -> None:
    """A project that holds a series opens on Series, once the page has read it.

    `_open_next` returns before that, while the page still says Refinement."""
    page.wait_for_selector("nav.steps button.step")
    assert page.locator("button.mbtn.wf").inner_text().strip() == "Series"


def _workflow(page, name: str) -> None:
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name=name, exact=True).click()


def _put_lands(page):
    """Wait, on leaving the block, for the series PUT an edit inside it sends.

    The page shows a sort, a pasted column or a group's tick before the server
    answers, and sends the list after (`Series.svelte`'s `put`). So a test that
    reads the session's own state after such an edit waits for that PUT, never
    for the screen. Since the PUT saves the series into the project (WP-2376)
    its answer lands some milliseconds after the screen changes, and a read
    between the two saw the list before the edit."""
    return page.expect_response(lambda r: r.url.endswith("/api/series")
                                and r.request.method == "PUT")


def _gap_tails(session) -> list[str]:
    """What the Run step's Gap column prints for each pattern: the
    record's largest sized walk gap there (`seriesresults.ts:gapAt`), as
    `lib/series.ts:esdText` writes it, or nothing."""
    result = session.series_result()["result"]
    top: dict[int, float] = {}
    for g in result["direction_gaps"] or []:
        if g["gap_esd"] is not None and (g["index"] not in top
                                         or abs(g["gap_esd"]) > abs(top[g["index"]])):
            top[g["index"]] = g["gap_esd"]
    def esd(v: float) -> str:
        a = abs(v)
        return "0" if a == 0 else "<0.1" if a < 0.1 else f"{a:.1f}"
    return [esd(top[e['index']]) if e["index"] in top else ""
            for e in result["entries"]]


def test_a_series_is_loaded_sorted_walked_and_run(browser, gui, files):
    url, session = gui
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_selector(".wfsteps .empty")
    assert page.locator("nav.steps button.step").all_inner_texts() == [
        "1\nPatterns", "2\nFirst fit", "3\nRun", "4\nResults"]

    # many files at once, through the chooser a person's click opens
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Add files…").click()
    chooser.value.set_files([str(f) for f in reversed(files)])
    page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 3")
    assert [r[1] for r in _rows(page)] == ["ramp2.xye", "ramp1.xye", "ramp0.xye"]
    assert page.locator(".wfsteps h3").first.inner_text().startswith("Patterns3 files, ")

    # typing a coordinate and choosing the walk move nothing in the frame
    before = page.evaluate(SNAP, NEXT_LANDMARKS)
    for i, t in enumerate(("500", "400", "300")):
        box = page.locator("input.coord").nth(i)
        box.click()
        box.fill(t)
        box.press("Tab")
        page.wait_for_function(
            "([i, t]) => document.querySelectorAll('input.coord')[i]?.value === t", arg=[i, t])
    page.get_by_role("button", name="Both, and compare").click()
    page.wait_for_function("document.querySelector('.foot .muted')?.textContent.includes('two walks')")
    _frames(page)
    assert not _moved(before, page.evaluate(SNAP, NEXT_LANDMARKS))

    sort = page.get_by_role("button", name="Sort by index")
    with _put_lands(page):
        sort.click()
        page.wait_for_function(
            "document.querySelector('table.rows tbody tr td.fname')?.textContent === 'ramp0.xye'")
    assert [r[2] for r in _rows(page)] == ["300", "400", "500"]
    assert sort.is_disabled()
    assert [m["label"] for m in session.series()["patterns"]] == ["ramp0", "ramp1", "ramp2"]
    assert session.series()["settings"]["direction"] == "both"

    # what each pattern refines, by group, every group ticked (task 10); a
    # click on a row's name unticks it and back, and the run holds Zero shift
    free = page.locator("table.free tbody tr")
    assert [t.strip().split("\t")[0] for t in free.all_inner_texts()][2:] == [
        "Background", "Zero shift", "Profile"], free.all_inner_texts()
    boxes = page.locator("table.free input[type=checkbox]")
    assert all(boxes.nth(i).is_checked() for i in range(5))
    for held in (["instrument.zero_shift"], [], ["instrument.zero_shift"]):
        with _put_lands(page):
            free.nth(3).locator("td").nth(1).click()
            page.wait_for_function(
                "held => document.querySelectorAll('table.free input')[3].checked === !held",
                arg=bool(held))
        assert session.series()["settings"]["held"] == held

    # Run series moves the strip to Run, and the table fills from the events
    page.get_by_role("button", name="Run series").click()
    page.wait_for_selector("nav.steps button.step[aria-current=step] >> text=Run")
    page.wait_for_selector(".wfsteps .foot >> text=See results", timeout=180_000)
    status = page.locator(".wfsteps .status").inner_text()
    assert status.startswith("Finished, "), status
    rows = _rows(page)
    assert [r[1] for r in rows] == ["ramp0", "ramp1", "ramp2"]
    assert all(r[3] for r in rows), rows                      # every Rwp landed
    assert rows[0][5] == "starting model" and rows[1][5].startswith("previous"), rows
    # the second walk's Rwp beside the first's, followed live, so every one
    # landed as a number; the record's largest walk gap at the pattern follows
    # it once the record is read (task 3c)
    tails = _gap_tails(session)
    page.wait_for_function(
        "tails => [...document.querySelectorAll('table.rows tbody tr')].every((tr, i) =>"
        " tr.cells[6].textContent.trim() === tails[i])", arg=tails)
    rows = _rows(page)
    second = [r[4] for r in rows]
    # each gap names its value, with no phase number where there is one phase
    assert all(bool(r[7]) == bool(r[6]) and "LaB6" not in r[7] for r in rows), rows
    assert all(v not in ("", "✓", "…") and float(v) > 0 for v in second), rows
    assert page.locator(".gauge").get_attribute("aria-valuenow") == "100"
    # the unticked group was held on every pattern of both walks
    assert all(set(e.held_values) == {"instrument.zero_shift"}
               for e in session._series_run["result"].entries)
    # an agent is told which pattern is drawn, since result() is not its (WP-2401)
    page.wait_for_timeout(600)  # the page's own wait
    assert "ramp0" in page.locator("section.graphs .gtitle").inner_text()
    assert session._agent_sees()["pattern_label"] == "ramp0"
    assert not page.errors, page.errors
    page.close()

    # two phases with long names, put on the record: the table says the phase's
    # number, its key says the name, and no name widens a step's pane
    result = session._series_run["result"]
    result.phase_names = ["spinel " * 30, "Tenorite_" * 30]
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.locator("nav.steps button.step", has_text="Run").click()
    page.wait_for_selector(".phasekey li")
    assert [k[:7] for k in page.locator(".phasekey li").all_inner_texts()] == ["phase 1", "phase 2"]
    named = [r[7] for r in _rows(page) if r[7]]
    assert named and all(n.startswith(("phase 1 ", "instrument ")) for n in named), named
    for step in ("Run", "Results"):
        page.locator("nav.steps button.step", has_text=step).click()
        page.wait_for_selector("nav.steps button.step[aria-current=step] >> text=" + step)
        wide, room = page.evaluate(
            "() => { const b = document.querySelector('.wfsteps .body');"
            " return [b.scrollWidth, b.clientWidth]; }")
        assert wide <= room, (step, wide, room)
    assert not page.errors, page.errors
    page.close()
    result.phase_names = ["LaB6"]

    # a page opened after the run reads the same table off the record
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.locator("nav.steps button.step", has_text="Run").click()
    page.wait_for_selector(".wfsteps .status >> text=Finished")
    assert [r[3] for r in _rows(page)] == [r[3] for r in rows]
    assert [r[4:] for r in _rows(page)] == [r[4:] for r in rows]
    assert page.locator(".gauge").get_attribute("aria-valuenow") == "100"
    assert not page.errors, page.errors
    page.close()


def _title(page) -> str:
    return " ".join(page.locator(".pattern .gtitle").inner_text().split())


def test_one_selected_pattern_moves_on_the_graph_and_the_tables(browser, gui):
    """Task 5: the Pattern graph draws the selected member's fit, ‹ › in its
    title, ↑ ↓ and a row click all move it, and Series keeps its state across
    a workflow switch. Runs after the test above, on the run it left."""
    url, session = gui
    assert session.series_result()["result"]["entries"], "the run test above runs first"
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_function(
        "document.querySelector('.pattern .gtitle')?.textContent.includes('ramp0')")
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('Rwp')")
    assert _title(page).startswith("‹ › ramp0") and "at 300, 1 of 3, Rwp " in _title(page), _title(page)
    prev = page.get_by_role("button", name="Previous pattern", exact=True)
    nxt = page.get_by_role("button", name="Next pattern", exact=True)
    assert prev.is_disabled() and not nxt.is_disabled()
    # the member's fit is drawn: its calculated curve has a legend switch
    page.wait_for_selector(".pattern .view canvas")

    nxt.click()
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp1')")
    assert "at 400, 2 of 3" in _title(page)
    # ↓ with the focus on a step button, as after a click on it
    page.locator("nav.steps button.step", has_text="Results").click()
    page.locator("nav.steps button.step", has_text="Results").press("ArrowDown")
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp2')")
    assert nxt.is_disabled()
    rows = page.locator(".wfsteps table.rows").first.locator("tbody tr")
    assert "sel" in (rows.nth(2).get_attribute("class") or "")

    # a row click moves it too
    rows.nth(0).click()
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp0')")

    # another workflow draws the project's fit; back on Series nothing is lost
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Refinement", exact=True).click()
    page.wait_for_function("!document.querySelector('.pattern .gtitle')?.textContent.includes('ramp0')")
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp0')")
    page.locator("nav.steps button.step", has_text="Run").click()
    page.wait_for_selector(".wfsteps .status >> text=Finished")
    assert "sel" in (page.locator(".wfsteps table.rows tbody tr").nth(0).get_attribute("class") or "")
    assert not page.errors, page.errors
    page.close()



#: How many pixels of the Pattern graph's canvases each legend line's ink takes.
INKED = """() => [...document.querySelectorAll('.pattern .legend .key button')].map((b) => {
  const probe = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  probe.fillStyle = getComputedStyle(b.querySelector('path, line, circle, rect')).stroke;
  probe.fillRect(0, 0, 1, 1);
  const [r, g, bl] = probe.getImageData(0, 0, 1, 1).data;
  let n = 0;
  for (const c of document.querySelectorAll('.pattern .view canvas')) {
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    for (let i = 0; i < d.length; i += 4)
      if (d[i + 3] > 200 && Math.abs(d[i] - r) + Math.abs(d[i + 1] - g) + Math.abs(d[i + 2] - bl) < 12) n++;
  }
  return [b.textContent.trim(), n];
})"""


def test_several_selected_patterns_are_drawn_together(browser, gui):
    """A click on a file draws that one; ⌘-click and Shift-click draw several
    together, their observed counts alone, each line in its legend's ink (the
    maintainer, 2026-12-16). On the run the tests above left."""
    url, session = gui
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.locator("nav.steps button.step", has_text="Patterns").click()
    rows = page.locator("table.rows tbody tr")
    names = rows.locator("td.fname")
    title = "t => document.querySelector('.pattern .gtitle')?.textContent.includes(t)"
    mod = "Meta" if page.evaluate("navigator.platform.startsWith('Mac')") else "Control"

    names.nth(1).click()
    page.wait_for_function(title, arg="ramp1")
    names.nth(2).click(modifiers=[mod])
    page.wait_for_function(title, arg="2 patterns")
    assert _title(page).endswith("observed, ramp1, ramp2"), _title(page)
    assert ["sel" in (rows.nth(i).get_attribute("class") or "") for i in range(3)] == [False, True, True]
    page.wait_for_function("document.querySelectorAll('.pattern .legend .key button').length === 2")
    _frames(page)
    # the fixture's patterns nearly coincide, so each line is looked at alone:
    # a legend switch hides its line and no other
    switch = page.locator(".pattern .legend .key button")
    for hide, shown in ((1, 0), (0, 1)):
        switch.nth(hide).click()
        _frames(page)
        inked = page.evaluate(INKED)
        assert [n for n, _ in inked] == ["ramp1", "ramp2"], inked
        assert inked[shown][1] > 200 and inked[hide][1] == 0, inked
        switch.nth(hide).click()

    # a zoom outlives a change of selection, between one pattern and several
    show_all = page.locator(".pattern").get_by_role("button", name="Show all", exact=True)
    box = page.locator(".pattern .view canvas").first.bounding_box()
    page.mouse.move(box["x"] + 0.4 * box["width"], box["y"] + 150)
    page.mouse.down()
    page.mouse.move(box["x"] + 0.6 * box["width"], box["y"] + 150, steps=8)
    page.mouse.up()
    page.wait_for_function("[...document.querySelectorAll('.pattern button')]"
                           ".some(b => b.textContent.trim() === 'Show all' && !b.disabled)")
    for click, words in ((lambda: names.nth(0).click(), "1 of 3"),
                         (lambda: names.nth(1).click(modifiers=[mod]), "2 patterns"),
                         (lambda: names.nth(2).click(modifiers=[mod]), "3 patterns")):
        click()
        page.wait_for_function(title, arg=words)
        page.wait_for_timeout(300)
        assert show_all.is_enabled(), words
    show_all.click()

    # Shift from the row clicked first, on the Run step's table, selects no text
    page.locator("nav.steps button.step", has_text="Run").click()
    names.nth(0).click()
    names.nth(2).click(modifiers=["Shift"])
    page.wait_for_function(title, arg="3 patterns")
    assert page.evaluate("getSelection().toString()") == ""

    # a plain click, and an arrow key, go back to one pattern and its fit
    names.nth(1).click()
    page.wait_for_function(title, arg="Rwp")
    assert "at 400, 2 of 3" in _title(page), _title(page)
    assert [r for r in range(3) if "sel" in (rows.nth(r).get_attribute("class") or "")] == [1]
    assert not page.errors, page.errors
    page.close()


def _captions(page) -> list[str]:
    return [" ".join(t.split()) for t in page.locator(".trends figcaption").all_inner_texts()]


def test_trends_plots_the_ticked_values_and_a_point_selects_its_pattern(browser, gui):
    """Task 6: the Trends tab, shown only under Series, draws Rwp and the first
    phase's cell by default; a tick in Results adds a panel and × removes it;
    Against on the strip's axis switches Trends' axis; a summary row's Plot shows Trends; a point
    click selects its pattern on every view. Runs on the first test's run."""
    url, session = gui
    assert session.series_result()["result"]["entries"], "the run test above runs first"
    page = _open_next(browser, url, 1440)
    trends = page.get_by_role("tab", name="Trends", exact=True)
    _opens_on_series(page)
    assert trends.count() == 1
    _workflow(page, "Refinement")
    assert trends.count() == 0                      # Refinement lists no Trends
    _workflow(page, "Series")
    page.locator("nav.steps button.step", has_text="Results").click()
    page.wait_for_selector(".wfsteps .summary")

    # a summary row's Plot shows Trends
    page.locator(".wfsteps .summary").get_by_role("button", name="Plot", exact=True).first.click()
    page.wait_for_selector(".trends figure canvas")
    assert trends.get_attribute("aria-selected") == "true"
    captions = _captions(page)
    assert captions[0] == "Rwp (%)", captions
    assert any("cell.a" in c for c in captions), captions
    n = len(captions)

    # a tick in the Results list adds a panel, × removes it
    page.get_by_role("checkbox", name="Plot GoF", exact=True).click()
    page.wait_for_function(f"document.querySelectorAll('.trends figure').length === {n + 1}")
    assert "GoF" in _captions(page)
    page.locator(".trends figure", has_text="GoF").get_by_role(
        "button", name="Remove this panel", exact=True).click()
    page.wait_for_function(f"document.querySelectorAll('.trends figure').length === {n}")
    assert not page.get_by_role("checkbox", name="Plot GoF", exact=True).is_checked()

    # the Plot menu lists the values by group and stays open while ticking
    page.locator(".trends .gctl").get_by_role("button", name="Plot", exact=True).click()
    page.get_by_role("menu", name="Plot").get_by_role("menuitem", name="Fit").click()
    page.get_by_role("menuitemcheckbox", name="GoF", exact=True).click()
    page.wait_for_function(f"document.querySelectorAll('.trends figure').length === {n + 1}")
    assert page.get_by_role("menuitemcheckbox", name="GoF", exact=True).is_visible()
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")

    # Against, on the strip's axis: the pattern number, then the coordinate again
    _against(page, "Pattern")
    page.wait_for_function("document.querySelector('.trends .xlabel')?.textContent === 'Pattern'")
    _against(page, "index")
    page.wait_for_function("document.querySelector('.trends .xlabel')?.textContent === 'index'")

    # a point click selects its pattern: the last one, at the plot's right
    box = page.locator(".trends .stack").bounding_box()
    width = box["width"]
    lo, hi, pad = 300.0, 500.0, 8.0                     # the coordinates, 4 % padding
    x = 64 + (hi - (lo - pad)) / (hi - lo + 2 * pad) * (width - 74)
    first = page.locator(".trends figure canvas").first.bounding_box()
    page.mouse.click(box["x"] + x, first["y"] + first["height"] / 2)
    page.wait_for_function("document.querySelector('.trends .gtitle')?.textContent.includes('ramp2')")
    page.get_by_role("tab", name="Pattern", exact=True).click()
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp2')")
    assert "at 500, 3 of 3" in _title(page), _title(page)
    assert not page.errors, page.errors
    page.close()


def _against(page, words: str) -> None:
    """Choose what the series graphs are drawn against, from the strip axis's menu."""
    page.locator(".strip .axis button.menu").click()
    page.get_by_role("menu", name="Against").get_by_role("menuitemradio", name=words, exact=True).click()
    # the menu opens over the graph, so the pointer leaves it before anything is read
    page.mouse.move(1, 1)


def _at(page, k: int, n: int) -> tuple[float, float]:
    """The middle of pattern ``k`` of ``n`` on the strip's lead lane, in page px
    (the lane leaves 30 px at its right, `SeriesStrip.svelte`'s RIGHT)."""
    box = page.locator(".strip .track canvas").bounding_box()
    return box["x"] + (k + 0.5) / n * (box["width"] - 30), box["y"] + box["height"] / 2


def test_trends_and_map_save_and_copy_their_picture(browser, gui):
    """Task 16: a right-click on either graph offers Save image… and Copy
    image, as the Pattern and Structure graphs do. The picture is opaque and
    twice the page's pixels. Runs on the run the first test left."""
    import io
    import struct

    import numpy as np
    from PIL import Image

    url, session = gui
    assert session.series()["has_result"], "the first test runs the series"
    page = _open_next(browser, url, 1440)
    # the copy is caught here, so no test writes the person's clipboard
    page.evaluate("() => { window.copied = []; navigator.clipboard.write = async (items) => {"
                  " const b = await items[0].getType('image/png'); window.copied.push(b.size); }; }")
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    for tab, target in (("Trends", ".trends .stack canvas"), ("Map", ".mapgraph canvas")):
        page.get_by_role("tab", name=tab, exact=True).click()
        canvas = page.locator(target).first
        canvas.wait_for()
        if tab == "Map":  # its canvas is there before the server's rows are
            page.locator(".mapgraph .gtitle b").wait_for()
        _frames(page)
        canvas.click(button="right")
        items = page.get_by_role("menuitem")
        assert [t.strip() for t in items.all_inner_texts()] == ["Save image…", "Copy image"]
        with page.expect_download() as got:
            items.first.click()
        assert got.value.suggested_filename == f"series-{tab.lower()}.png"
        data = open(got.value.path(), "rb").read()
        wide, _ = struct.unpack(">II", data[16:24])
        assert wide >= 2 * canvas.bounding_box()["width"], wide
        # no text runs off the right edge, as the Map's `150k (log)` did
        edge = np.asarray(Image.open(io.BytesIO(data)).convert("L")).astype(int)[:, -3:]
        assert np.ptp(edge) < 40, tab
        canvas.click(button="right")
        page.get_by_role("menuitem", name="Copy image").click()
        page.wait_for_function("n => window.copied.length === n", arg=1 + (tab == "Map"))
    page.close()


def test_the_strip_moves_the_selection_and_opens_every_number(browser, gui):
    """Task 8 (variant B, ruled 2026-12-04): the strip sits under Pattern, Trends
    and Map; a drag along it moves the selected pattern and the Pattern graph
    follows; ← → and Home move it from the keyboard; the hovered pattern is read
    in the status bar; the lead lane's menu switches it to Rwp; ⌃ opens a drawer
    over the graph, which keeps its height. Runs on the first test's run."""
    url, session = gui
    assert session.series_result()["result"]["entries"], "the run test above runs first"
    page = _open_next(browser, url, 1440)
    _opens_on_series(page)
    strip = page.locator(".strip .track canvas")
    strip.first.wait_for()
    _workflow(page, "Refinement")
    assert page.locator(".strip").count() == 0          # Refinement has no strip
    _workflow(page, "Series")
    page.locator("nav.steps button.step", has_text="Results").click()
    strip.first.wait_for()
    slider = page.get_by_role("slider", name="Pattern in the series")
    assert slider.get_attribute("aria-valuemax") == "3"

    # a drag from the first pattern to the last moves the Pattern graph with it
    page.mouse.move(*_at(page, 0, 3))
    page.mouse.down()
    for k in (1, 2):
        page.mouse.move(*_at(page, k, 3), steps=4)
    page.mouse.up()
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp2')")
    assert slider.get_attribute("aria-valuenow") == "3"
    assert slider.get_attribute("aria-valuetext").startswith("ramp2, 3 of 3")
    # the pointer's pattern is read in the status bar
    page.mouse.move(*_at(page, 1, 3))
    page.wait_for_function("document.querySelector('footer.statusbar')?.textContent.includes('ramp1 (2 of 3)')")

    # the keys, with the focus on the strip
    slider.focus()
    page.keyboard.press("Home")
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp0')")
    page.keyboard.press("ArrowRight")
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp1')")

    # the lead lane's menu switches it to Rwp
    page.locator(".strip .lead button.menu").click()
    page.get_by_role("menuitemradio", name="Rwp", exact=True).click()
    page.wait_for_function("document.querySelector('.strip .lead .lab')?.textContent.trim().startsWith('Rwp')")

    # the drawer opens over the graph, every other number a lane, and the
    # graph keeps its height
    pane = page.locator("section.graphs > .pane").bounding_box()
    page.get_by_role("button", name="Show every number", exact=True).click()
    page.wait_for_selector(".strip .drawer canvas")
    lanes = [" ".join(t.split()) for t in page.locator(".strip .drawer .lab").all_inner_texts()]
    assert lanes[0] == "index" and lanes[-4:] == ["Iterations", "Starting model", "Warnings", "Flagged"], lanes
    assert page.locator("section.graphs > .pane").bounding_box() == pane
    drawer = page.locator(".strip .drawer").bounding_box()
    assert drawer["y"] < pane["y"] + pane["height"]      # over the graph, not under it
    page.get_by_role("button", name="Hide every number", exact=True).click()
    page.wait_for_selector(".strip .drawer", state="detached")

    # the same strip, with its lead lane, under Trends and Map
    for tab in ("Trends", "Map"):
        page.get_by_role("tab", name=tab, exact=True).click()
        page.wait_for_selector(".strip .track canvas")
        assert page.locator(".strip .lead .lab").inner_text().strip().startswith("Rwp")
    assert not page.errors, page.errors
    page.close()


@pytest.fixture(scope="module")
def map_gui(tmp_path_factory, files):
    """A second project on the ramp, so the Map starts from a list nobody ran."""
    project = _project(tmp_path_factory.mktemp("map-proj") / "ramp.rex", files[0])
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("map-state"))
    httpd = _start(session)
    try:
        yield httpd.link, session
    finally:
        session.close()
        httpd.shutdown()


#: Where the Map lays out its rows, in the component's own constants
#: (`SeriesMap.svelte`'s frame, from the prototype): the left margin, the
#: top, and with Cuts on the profile beside the map and the one under it.
MAP_FRAME = """(cv) => {
  const W = cv.clientWidth, H = cv.clientHeight, Vw = Math.min(170, Math.round(W * 0.2));
  const R = W - Vw - 14 - 8, Hp = Math.max(90, Math.min(150, Math.round(H * 0.2)));
  const Hm = H - 8 - 24 - Hp - 10;
  return { L: 64, R, T: 8, Hm, pT: 8 + Hm + 10, Hp };
}"""

#: The colour drawn at a point of the canvas, in CSS px.
PIXEL = """([cv, x, y]) => {
  const d = devicePixelRatio || 1;
  return [...cv.getContext("2d").getImageData(Math.round(x * d), Math.round(y * d), 1, 1).data];
}"""


def test_the_map_draws_every_pattern_before_and_after_a_run(browser, map_gui, files):
    """WP-2243 task 7: the Map graph draws the staged counts before any run, a click
    sets a cut and selects that pattern, a drag zooms and double-click shows all,
    and after the run Difference colours every fitted row. No control in the
    view's title line moves the frame (principle 4)."""
    url, session = map_gui
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_selector(".wfsteps .empty")
    graphs = page.locator("section.graphs > .tabs [role=tab]")
    assert graphs.all_inner_texts() == ["Pattern", "Trends", "Map"]
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Add files…").click()
    chooser.value.set_files([str(f) for f in files])
    page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 3")

    page.get_by_role("tab", name="Map", exact=True).click()
    page.wait_for_function("document.querySelector('.mapgraph .gtitle b')?.textContent === 'ramp0'")
    _frames(page)
    canvas = page.locator(".mapgraph canvas")
    cv = canvas.element_handle()
    frame = page.evaluate(MAP_FRAME, cv)
    rh = frame["Hm"] / 3
    ground = page.evaluate(PIXEL, [cv, frame["L"] / 2, frame["pT"] - 5])
    # a row of counts is drawn in cividis, and differs from the plot's ground
    row = page.evaluate(PIXEL, [cv, (frame["L"] + frame["R"]) / 2, frame["T"] + rh * 1.5])
    assert row[3] == 255 and row[:3] != ground[:3], (row, ground)

    box = canvas.bounding_box()
    before = page.evaluate(SNAP, NEXT_LANDMARKS)
    # a click on the third row sets a cut there and selects that pattern
    x = box["x"] + frame["L"] + 0.4 * (frame["R"] - frame["L"])
    page.mouse.click(x, box["y"] + frame["T"] + rh * 2.5)
    page.wait_for_function("document.querySelector('.mapgraph .gtitle b')?.textContent === 'ramp2'")
    assert page.locator(".mapgraph .width input").is_visible()
    page.wait_for_timeout(600)  # the page's own wait
    shown = session._agent_sees()
    assert (shown["graph"], shown["pattern_label"]) == ("map", "ramp2")  # WP-2401
    # one selection for every view (round 12, call 2): the Map's click marks
    # the Patterns table's row and moves the Pattern graph, and a row click
    # there moves the Map
    staged = page.locator(".wfsteps table.rows").first.locator("tbody tr")
    assert "sel" in (staged.nth(2).get_attribute("class") or "")
    page.get_by_role("tab", name="Pattern", exact=True).click()
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp2')")
    staged.nth(1).locator("td.fname").click()
    page.wait_for_function("document.querySelector('.pattern .gtitle')?.textContent.includes('ramp1')")
    page.get_by_role("tab", name="Map", exact=True).click()
    page.wait_for_function("document.querySelector('.mapgraph .gtitle b')?.textContent === 'ramp1'")
    page.mouse.click(x, box["y"] + frame["T"] + rh * 2.5)
    page.wait_for_function("document.querySelector('.mapgraph .gtitle b')?.textContent === 'ramp2'")
    width = page.locator(".mapgraph .width input")
    width.click()
    width.fill("0.2")
    width.press("Tab")
    page.wait_for_function("document.querySelector('.mapgraph .width input').value === '0.2'")
    # the readout is the status bar's strip, never a box at the pointer
    page.mouse.move(x + 20, box["y"] + frame["T"] + rh * 0.5)
    page.wait_for_function(
        "document.querySelector('footer.statusbar .right')?.textContent.includes('ramp0')")

    show_all = page.get_by_role("button", name="Show all", exact=True)
    assert show_all.is_disabled()
    y = box["y"] + frame["T"] + rh * 0.5
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y, steps=6)
    page.mouse.move(x + 120, y, steps=6)
    page.mouse.up()
    page.wait_for_function("!document.querySelector('.mapgraph .ghost').disabled")
    page.mouse.dblclick(x, y)
    page.wait_for_function("document.querySelector('.mapgraph .ghost').disabled")

    for name in ("Waterfall", "Difference", "Map", "Observed"):
        page.get_by_role("button", name=name, exact=True).click()
        _frames(page)
    page.get_by_role("button", name="Flip vertically", exact=True).click()
    page.get_by_role("button", name="Flip vertically", exact=True).click()
    page.get_by_text("Cuts", exact=True).click()
    page.get_by_text("Cuts", exact=True).click()
    _frames(page)
    assert not _moved(before, page.evaluate(SNAP, NEXT_LANDMARKS))

    # before a run no row has a difference, so every row is the unfitted ground;
    # after it, the map asks again and colours each fitted row
    unfit = page.evaluate("getComputedStyle(document.body).getPropertyValue('--hover').trim()")
    middle = [(frame["L"] + frame["R"]) / 2, frame["T"] + rh * 1.5]
    drawn = ("([f, x, y, unfit]) => { const cv = document.querySelector('.mapgraph canvas');"
             " const d = devicePixelRatio || 1; const p = cv.getContext('2d')"
             ".getImageData(Math.round(x * d), Math.round(y * d), 1, 1).data;"
             " const hex = '#' + [...p].slice(0, 3).map(v => v.toString(16).padStart(2, '0')).join('');"
             " return (hex === unfit.toLowerCase()) === f; }")
    page.get_by_role("button", name="Difference", exact=True).click()
    page.wait_for_function(drawn, arg=[True, *middle, unfit])

    page.get_by_role("button", name="Run series").click()
    page.wait_for_selector(".wfsteps .foot >> text=See results", timeout=180_000)
    page.wait_for_function(drawn, arg=[False, *middle, unfit])

    # a narrower window takes the room from the graphs, and the Map's five
    # controls stay whole (WP-2368)
    cut, form, high = {}, {}, {}
    for width in (1440, 1280, 1100, 1024, 760):
        page.set_viewport_size({"width": width, "height": 900})
        _frames(page, 4)
        cut[width] = page.evaluate(CUT)
        form[width], high[width] = set(page.evaluate(FORMS).values()), page.evaluate(LINE)
    assert not {k: v for k, v in cut.items() if v}
    # both choices fold where that keeps one row, and neither where two rows
    # are needed anyway. The graphs keep 668 px down to a window of 1184 (WP-2411)
    assert form[1280] == {"buttons"} and high[1280] == high[1440], (form, high)
    assert form[1100] == {"menu"} and high[1100] == high[1440], (form, high)
    assert form[1024] == {"buttons"} and high[1024] > high[1440], (form, high)
    assert not page.errors, page.errors
    page.close()


def test_a_file_of_several_scans_lists_them_and_adds_the_ticked(browser, tmp_path, files):
    """Q12 (ruled 2026-12-16): Add files… lists the scans, all ticked, and the
    series holds nothing until Add is pressed. Cancel leaves the file out and
    keeps the others chosen with it."""
    from tests.writers_xrd import write_raw3

    reel = write_raw3(tmp_path / "reel.raw", [
        dict(start=10.0, step=0.02, intensity=[100.0 + i] * 60, temperature=t)
        for i, t in enumerate((318.0, 323.0, 333.0, 343.0))])
    session = GuiSession(_project(tmp_path / "reel.rex", files[0]),
                         state_dir=tmp_path / "state")
    httpd = _start(session)
    try:
        page = _open_next(browser, httpd.link, 1440)
        page.locator("button.mbtn.wf").click()
        page.get_by_role("menuitemradio", name="Series", exact=True).click()
        page.wait_for_selector(".wfsteps .empty")

        def choose(*paths):
            with page.expect_file_chooser() as chooser:
                page.get_by_role("button", name="Add files…").click()
            chooser.value.set_files([str(p) for p in paths])
            page.wait_for_selector("[role=dialog]")

        dialog = page.get_by_role("dialog")
        choose(files[0], reel)
        ticks = dialog.locator("tbody input")
        assert [ticks.nth(i).is_checked() for i in range(ticks.count())] == [True] * 4
        assert session.series()["patterns"] == []
        page.keyboard.press("Escape")
        page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 1")
        assert _rows(page)[0][1] == "ramp0.xye"

        # the whole row is the target, and the head box clears and fills all
        choose(reel)
        dialog.get_by_label("Every scan").click()
        assert dialog.get_by_role("button", name="Add 0 scans").is_disabled()
        dialog.get_by_label("Every scan").click()
        dialog.locator("tbody tr").nth(1).locator("td").nth(2).click()
        dialog.get_by_role("button", name="Add 3 scans").click()
        page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 4")
        assert dialog.count() == 0
        # the temperatures are the server's, so they land with its answer
        page.wait_for_function("document.querySelectorAll('input.coord')[3]?.value === '343'")
        assert [r[1:3] for r in _rows(page)[1:]] == [
            ["reel.raw, scan 1", "318"], ["reel.raw, scan 3", "333"],
            ["reel.raw, scan 4", "343"]]
        assert [m["label"] for m in session.series()["patterns"]][1:] == [
            "reel scan 1", "reel scan 3", "reel scan 4"]
        page.close()
    finally:
        session.close()
        httpd.shutdown()


def test_a_first_fit_starts_the_series_and_the_map_shares_its_zoom(browser, map_gui):
    """Tasks 9 and 7a. First fit refines the walk's first pattern alone, leaves
    the project where it was, and the series then starts from it ("first fit"
    under Started from). A drag across the Map zooms the Pattern graph to the
    same 2θ, and Show all on the Pattern graph shows it all on the Map. Runs on
    the list the Map test above staged."""
    url, session = map_gui
    assert len(session.series()["patterns"]) == 3, "the Map test above stages the list"
    head = session.project.refinement._head_id
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 3")

    page.get_by_role("button", name="First fit", exact=True).click()
    page.wait_for_selector("nav.steps button.step[aria-current=step] >> text=First fit")
    kv = page.locator(".wfsteps dl.kv").first
    assert kv.locator("dt").all_inner_texts() == ["Starts from", "Model", "Plan", "2θ"]
    # the project's own pattern was never fitted (WP-2430)
    assert kv.locator("dd").first.inner_text() == "the current model, not fitted yet"
    assert page.get_by_role("button", name="Open in Refinement", exact=True).is_enabled()
    page.get_by_role("button", name="Fit ramp0", exact=True).click()
    page.wait_for_selector(".wfsteps h3 >> text=Result", timeout=180_000)
    result = page.locator(".wfsteps dl.kv").nth(1).locator("dd").all_inner_texts()
    assert result[0].endswith(" %") and int(result[2]) > 0, result
    # the project's own history did not move, and the graph draws the fit
    assert session.project.refinement._head_id == head
    page.wait_for_function(
        "document.querySelector('.pattern .gtitle')?.textContent.includes('Rwp')")
    assert _title(page).startswith("‹ › ramp0"), _title(page)

    page.get_by_role("button", name="Run series", exact=True).click()
    # the last run's table shows until this one starts, so wait on its record
    page.wait_for_selector(".wfsteps .status >> text=Finished", timeout=180_000)
    page.wait_for_function("document.querySelector('table.rows tbody td:nth-child(5)')?.textContent.trim() !== ''")
    rows = _rows(page)
    assert rows[0][4] == "first fit" and rows[1][4].startswith("previous"), rows

    # with an agent attached, whose panel and status line say the range: a graph
    # just rebuilt has none, and once said so by an error (WP-2401)
    session.agent_wait_for_reply({"look": "1"})

    # one 2θ zoom: a drag across the Map zooms the Pattern graph
    page.get_by_role("tab", name="Map", exact=True).click()
    page.wait_for_selector(".mapgraph .gtitle b")  # the server's rows are drawn
    _frames(page)
    canvas = page.locator(".mapgraph canvas")
    frame = page.evaluate(MAP_FRAME, canvas.element_handle())
    box = canvas.bounding_box()
    x = box["x"] + frame["L"] + 0.3 * (frame["R"] - frame["L"])
    y = box["y"] + frame["T"] + frame["Hm"] / 6
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y, steps=6)
    page.mouse.move(x + 120, y, steps=6)
    page.mouse.up()
    map_all = page.locator(".mapgraph").get_by_role("button", name="Show all", exact=True)
    page.wait_for_function("!document.querySelector('.mapgraph .ghost').disabled")
    page.get_by_role("tab", name="Pattern", exact=True).click()
    page.wait_for_selector(".pattern .view canvas")
    pattern_all = page.locator(".pattern").get_by_role("button", name="Show all", exact=True)
    pattern_all.wait_for()
    page.wait_for_function(
        "[...document.querySelectorAll('.pattern button')].some(b => b.textContent.trim() === 'Show all' && !b.disabled)")
    # Show all here shows it all on the Map too
    pattern_all.click()
    page.wait_for_function(
        "[...document.querySelectorAll('.pattern button')].some(b => b.textContent.trim() === 'Show all' && b.disabled)")
    page.get_by_role("tab", name="Map", exact=True).click()
    page.wait_for_selector(".mapgraph canvas")
    assert map_all.is_disabled()
    assert not page.errors, page.errors
    page.close()


@pytest.fixture(scope="module")
def axis_gui(tmp_path_factory, files):
    """A third project on the ramp, for a coordinate pasted under a typed axis."""
    project = _project(tmp_path_factory.mktemp("axis-proj") / "ramp.rex", files[0])
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("axis-state"))
    httpd = _start(session)
    try:
        yield httpd.link, session
    finally:
        session.close()
        httpd.shutdown()


def test_a_pasted_column_of_any_quantity_and_one_against_for_every_graph(browser, axis_gui, files):
    """WP-2243 Q11: the coordinate is any quantity under the name typed in the
    Axis box. A column pasted into the first coordinate cell with the keyboard
    fills every row in one go. After the run, Against on the strip's axis sets what the
    Map's row axis reads too, since the frame holds one choice for both."""
    url, session = axis_gui
    page = _open_next(browser, url, 1440)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=url.rstrip("/"))
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_selector(".wfsteps .empty")
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Add files…").click()
    chooser.value.set_files([str(f) for f in files])
    page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 3")

    axis = page.get_by_role("textbox", name="What the series coordinate is called")
    axis.click()
    axis.fill("Cell voltage (V)")
    axis.press("Tab")
    page.wait_for_function(
        "document.querySelector('table.rows thead th:nth-child(3)')?.textContent === 'Cell voltage (V)'")
    page.evaluate("navigator.clipboard.writeText('3.9\\n3.4\\n3.1\\n')")
    page.locator("input.coord").first.click()
    with _put_lands(page):
        page.keyboard.press("ControlOrMeta+V")
        page.wait_for_function(
            "[...document.querySelectorAll('input.coord')].map(b => b.value).join() === '3.9,3.4,3.1'")
    assert [m["x"] for m in session.series()["patterns"]] == [3.9, 3.4, 3.1]
    # the name keeps both its words
    assert page.get_by_role("button", name="Sort by Cell voltage", exact=True).is_enabled()

    page.get_by_role("button", name="Run series").click()
    page.wait_for_selector(".wfsteps .foot >> text=See results", timeout=180_000)
    page.get_by_role("tab", name="Map", exact=True).click()
    page.wait_for_selector(".mapgraph canvas")
    _frames(page)
    # the switch is the strip's, so the Map is switched from under itself; its
    # canvas names the row axis, since the margin's pixels differ between two
    # draws of one state
    for words, title in (("Pattern", "Pattern"), ("Cell voltage", "Cell voltage (V)")):
        _against(page, words)
        page.get_by_role("button", name=f"Against: {words}", exact=True).wait_for()
        page.wait_for_function(
            "t => document.querySelector('.mapgraph canvas')?.getAttribute('aria-label')"
            ".endsWith(', against ' + t)", arg=title)
        _frames(page)
    assert not page.errors, page.errors
    page.close()


@pytest.fixture(scope="module")
def carry_gui(tmp_path_factory, files):
    """A fourth project on the ramp, for a carry glob typed with a typo."""
    project = _project(tmp_path_factory.mktemp("carry-proj") / "ramp.rex", files[0])
    session = GuiSession(project, state_dir=tmp_path_factory.mktemp("carry-state"))
    httpd = _start(session)
    try:
        yield httpd.link, session
    finally:
        session.close()
        httpd.shutdown()


def test_a_carry_glob_that_matches_nothing_is_said_in_the_console(browser, carry_gui):
    """WP-2303: a carry glob typed under More settings that matches no
    parameter comes back in the Console, in the run's own sentence, since a
    GUI user never sees the server's stderr. The setting is kept as typed."""
    url, session = carry_gui
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_selector(".wfsteps .empty")
    page.locator("footer button.console").click()
    page.locator("details.more summary").click()
    carry = page.get_by_role("textbox", name="Parameters carried from one pattern to the next")
    carry.click()
    carry.fill("phases.0.cel.* instrument.*")
    carry.press("Tab")
    page.wait_for_function(
        "document.querySelector('section.console')?.textContent"
        ".includes(\"warning: carry moved nothing for 'phases.0.cel.*'\")")
    assert session.series()["settings"]["carry"] == ["phases.0.cel.*", "instrument.*"]
    assert not page.errors, page.errors
    page.close()


def test_a_run_waits_for_the_last_edit_and_a_long_list_follows(browser, tmp_path):
    """Run series, pressed while an edit is on its way to the server, runs the
    edited list, never the one before it (300 files took seconds to be
    accepted, and the run was refused with none staged).  The row being fitted
    stays in sight down a list longer than the pane.  In Patterns and Results
    the list scrolls in its own box, so what follows it stays in sight, and
    the key of more patterns than fit down the plot is one colour bar (the
    maintainer, 2026-12-16)."""
    from tests.test_project import _write_xye
    from tests.test_sequential import A0, _simulate

    n = 34
    paths = [_write_xye(tmp_path / f"m{i:02d}.xye", _simulate(A0 * (1 + 2e-5 * i), seed=i))
             for i in range(n)]
    session = GuiSession(_project(tmp_path / "long.rex", paths[0]), state_dir=tmp_path / "state")
    httpd = _start(session)
    page = _open_next(browser, httpd.link, 1440)
    try:
        page.locator("button.mbtn.wf").click()
        page.get_by_role("menuitemradio", name="Series", exact=True).click()
        page.route("**/api/series", lambda route: (
            page.wait_for_timeout(1500) if route.request.method == "PUT" else None,
            route.continue_())[-1])
        with page.expect_file_chooser() as chooser:
            page.get_by_role("button", name="Add files…").click()
        chooser.value.set_files([str(p) for p in paths])
        page.wait_for_function(
            f"document.querySelectorAll('table.rows tbody tr').length === {n}", timeout=60_000)
        # straight after the files land, while their PUT is held back
        page.get_by_role("button", name="Run series").click()
        page.wait_for_selector(".wfsteps .foot >> text=See results", timeout=180_000)
        assert page.locator(".wfsteps .status").inner_text() == f"Finished, {n} of {n} converged"
        seen = page.evaluate(
            "() => { const b = document.querySelector('.wfsteps .body').getBoundingClientRect();"
            " const r = document.querySelector('.rows tr.sel').getBoundingClientRect();"
            " return [r.top >= b.top, r.bottom <= b.bottom,"
            " document.querySelector('.rows tr.sel').rowIndex]; }")
        assert seen[2] > 25 and seen[:2] == [True, True], seen

        boxed = ("() => { const l = document.querySelector('.wfsteps .list');"
                 " const b = document.querySelector('.wfsteps .body').getBoundingClientRect();"
                 " const row = l.querySelector('tr.sel').getBoundingClientRect();"
                 " const box = l.getBoundingClientRect();"
                 " const next = l.parentElement.querySelector('.list ~ h3').getBoundingClientRect();"
                 " return [l.scrollHeight > 2 * l.clientHeight, l.classList.contains('long'),"
                 " row.top >= box.top && row.bottom <= box.bottom + 1, next.bottom < b.bottom]; }")
        for step in ("Results", "Patterns"):
            page.locator("nav.steps button.step", has_text=step).click()
            page.wait_for_selector("nav.steps button.step[aria-current=step] >> text=" + step)
            _frames(page)
            assert page.evaluate(boxed) == [True] * 4, step

        # as many as fit are named, each its line's switch; more are one bar
        names = page.locator("table.places td.fname")
        names.nth(0).click()
        names.nth(4).click(modifiers=["Shift"])
        page.wait_for_function("document.querySelectorAll('.pattern .key button').length === 5")
        names.nth(n - 1).click(modifiers=["Shift"])
        page.wait_for_selector(".pattern .key.bar")
        assert page.locator(".pattern .key button").count() == 0
        assert page.locator(".pattern .ends span").all_inner_texts() == ["m00", f"m{n - 1}"]
        assert not page.errors, page.errors
    finally:
        page.close()
        session.close()
        httpd.shutdown()


def test_the_graph_keeps_the_last_fit_through_a_run(browser, tmp_path):
    """WP-2430 (the maintainer, 2026-12-28: "The fit pattern should persist on
    screen during series fitting"). From the first landing to the end the graph
    draws a calculated curve under its own pattern's name, while the table marks
    the pattern being fitted. Before the run the page says what it starts from,
    and a tied scale has nothing to tick."""
    from tests.test_gui_series_constraints import DATA, told_session

    session = told_session(tmp_path)
    httpd = _start(session)
    page = _open_next(browser, httpd.link, 1440)
    try:
        page.locator("button.mbtn.wf").click()
        page.get_by_role("menuitemradio", name="Series", exact=True).click()
        with _put_lands(page):
            with page.expect_file_chooser() as chooser:
                page.get_by_role("button", name="Add files…").click()
            chooser.value.set_files([str(DATA / "OH_09.fxye")])
        page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 3")
        rwp = session.series()["starts_from"]["rwp"]
        assert page.locator(".wfsteps .starts").inner_text().split("\n") == [
            "Starts from", f"your last fit of OH_00, Rwp {100 * rwp:.2f} %",
            "with 3 ties, 2 user variables and the fixed values"]
        tied = page.locator("table.free tr", has_text="CuO scale")
        assert tied.inner_text().split("\t")[-1] == "= 0.1 × CuCr2O4 scale"
        assert tied.locator("input").count() == 0

        # what each frame shows: the graph's title, whether it has a fit's
        # curve, and the row the Run table marks
        page.evaluate("""() => { window.seen = []; const look = () => {
          const key = [...document.querySelectorAll('.pattern .key button')].map(b => b.textContent.trim());
          const row = document.querySelector('.wfsteps table.places tr.sel td.fname');
          const now = [document.querySelector('.pattern .gtitle').innerText.replace(/\\s+/g, ' '),
                       key.includes('Last fit'), row?.textContent ?? ''].join('|');
          if (now !== window.seen.at(-1)) window.seen.push(now);
          requestAnimationFrame(look); }; look(); }""")
        page.get_by_role("button", name="Run series").click()
        page.wait_for_selector(".wfsteps .foot >> text=See results", timeout=180_000)
        seen = [s.split("|") for s in page.evaluate("window.seen")]
        first = next(k for k, s in enumerate(seen) if s[1] == "true")
        assert all(fit == "true" and "Rwp" in title for title, fit, _ in seen[first:]), seen
        # both landings before the last are drawn while a later row is marked
        for name, marked in (("OH_00", "OH_04"), ("OH_04", "OH_09")):
            assert any(name in title and row == marked for title, _, row in seen), seen
        assert not page.errors, page.errors
    finally:
        page.close()
        session.close()
        httpd.shutdown()


@pytest.fixture(scope="module")
def saved_gui(tmp_path_factory, files):
    """A series run in one session, then its project served by another (WP-2376).

    Each Map answer replays one saved fit, so the refill takes as many answers
    as there are patterns."""
    import rietx as rx
    import rietx.gui.series as series_mod
    from tests.test_gui_series_store import _run, _stage
    from tests.test_gui_server import Client

    root = tmp_path_factory.mktemp("saved-proj") / "ramp.rex"
    state = tmp_path_factory.mktemp("saved-state")
    first = GuiSession(_project(root, files[0]), state_dir=state)
    httpd = _start(first)
    try:
        _stage(Client(httpd.server_address[1], httpd.key.value), files)
        _run(Client(httpd.server_address[1], httpd.key.value))
    finally:
        first.close()
        httpd.shutdown()
    was = series_mod.MAP_REPLAY_SECONDS
    series_mod.MAP_REPLAY_SECONDS = 0.0
    session = GuiSession(rx.Project.open(root), state_dir=state)
    httpd = _start(session)
    try:
        yield httpd.link, session
    finally:
        series_mod.MAP_REPLAY_SECONDS = was
        session.close()
        httpd.shutdown()


def test_a_reopened_project_brings_back_its_series_and_redraws_its_fits(browser, saved_gui):
    """WP-2376: the Patterns step lists the saved series, the Run step its
    answer, and the Map, asked with Difference on, fills every fitted row from
    fits replayed from the saved logs, one an answer."""
    url, session = saved_gui
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_function("document.querySelectorAll('table.rows tbody tr').length === 3")
    assert [r[1] for r in _rows(page)] == ["ramp0.xye", "ramp1.xye", "ramp2.xye"]
    assert page.locator(".foot .muted").first.inner_text() == "3 patterns, one walk"

    page.get_by_role("tab", name="Map", exact=True).click()
    page.wait_for_function("document.querySelector('.mapgraph .gtitle b')?.textContent === 'T300'")
    page.get_by_role("button", name="Difference", exact=True).click()
    canvas = page.locator(".mapgraph canvas").element_handle()
    frame = page.evaluate(MAP_FRAME, canvas)
    rh = frame["Hm"] / 3
    unfit = page.evaluate("getComputedStyle(document.body).getPropertyValue('--hover').trim()")
    drawn = ("([x, y, unfit]) => { const cv = document.querySelector('.mapgraph canvas');"
             " const d = devicePixelRatio || 1; const p = cv.getContext('2d')"
             ".getImageData(Math.round(x * d), Math.round(y * d), 1, 1).data;"
             " const hex = '#' + [...p].slice(0, 3).map(v => v.toString(16).padStart(2, '0')).join('');"
             " return hex !== unfit.toLowerCase(); }")
    for k in range(3):
        page.wait_for_function(drawn, arg=[(frame["L"] + frame["R"]) / 2,
                                           frame["T"] + rh * (k + 0.5), unfit])
    # the count is the status bar's (Yue 2026-12-17), and clears once all are in
    page.wait_for_function(
        "!document.querySelector('.statusbar .run')?.textContent.includes('Recomputing')")
    assert "Recomputing" not in page.locator(".mapgraph .gtitle").inner_text()
    assert len(session._series_run["replayed"]) == 3
    assert not page.errors, page.errors
    page.close()


@pytest.fixture(scope="module")
def failed_gui(tmp_path_factory, files):
    """The ramp walked both ways with a fourth file that holds no count.

    Every attempt on that file raises, so the answer has a failure for it."""
    from tests.test_gui_series_store import _run, _stage
    from tests.test_gui_server import Client

    root = tmp_path_factory.mktemp("failed-proj")
    rows = [line.split() for line in files[0].read_text(encoding="utf-8").splitlines()
            if line.strip() and line.split()[0][0].isdigit()]
    empty = root / "empty.xy"
    empty.write_text("".join(f"{r[0]} 0\n" for r in rows), encoding="utf-8")
    session = GuiSession(_project(root / "ramp.rex", files[0]),
                         state_dir=tmp_path_factory.mktemp("failed-state"))
    httpd = _start(session)
    try:
        client = Client(httpd.server_address[1], httpd.key.value)
        _stage(client, [*files, empty], direction="both")
        _run(client)
        yield httpd.link, session
    finally:
        session.close()
        httpd.shutdown()


def test_a_failed_pattern_says_so_and_why(browser, failed_gui):
    """A pattern on which every attempt raised read "not fitted" in the table and
    in the graph's title, as one the run never reached does, and no text on the
    page gave its reason."""
    url, session = failed_gui
    failure, = session._series_run["result"].failures
    assert failure.index == 3
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.locator("nav.steps button.step", has_text="Results").click()
    row = page.locator(".wfsteps table.places tbody tr").nth(3)
    assert row.locator("td").nth(4).inner_text() == "failed"
    assert page.locator(".summary dd").first.inner_text() == "3 of 3 fitted, 1 failed"
    row.click()
    page.wait_for_function(
        "document.querySelector('.pattern .gtitle')?.textContent.includes('4 of 4, failed')")
    why = page.locator(".wfsteps .dg", has_text="SERIES_PATTERN_FAILED").first
    why.scroll_into_view_if_needed()
    assert "every count" in why.inner_text() or "zero" in why.inner_text(), why.inner_text()
    # the Map names it in the status bar, where a fitted row gives its Rwp
    page.get_by_role("tab", name="Map", exact=True).click()
    page.wait_for_function("document.querySelector('.mapgraph .gtitle b')?.textContent.startsWith('T')")
    canvas = page.locator(".mapgraph canvas")
    frame, box = page.evaluate(MAP_FRAME, canvas.element_handle()), canvas.bounding_box()
    page.mouse.move(box["x"] + 200, box["y"] + frame["T"] + frame["Hm"] * 3.5 / 4)
    page.wait_for_function(
        "document.querySelector('footer.statusbar .right')?.textContent.includes('failed')")
    assert not page.errors, page.errors
    page.close()


#: The pixels of a canvas's plot area in the ink its points are drawn in. A ring
#: is 1.4 px of line, so where it lands between pixels none is wholly covered:
#: the colour is compared at any cover above a third, never the cover itself.
PANEL_INK = """(cv) => {
  const probe = document.createElement('canvas').getContext('2d');
  probe.fillStyle = getComputedStyle(cv).getPropertyValue('--plot-obs').trim();
  probe.fillRect(0, 0, 1, 1);
  const ink = probe.getImageData(0, 0, 1, 1).data, left = 64 * (devicePixelRatio || 1);
  const d = cv.getContext('2d').getImageData(left, 0, cv.width - left, cv.height).data;
  let n = 0;
  for (let i = 0; i < d.length; i += 4)
    if (d[i + 3] > 85 && [0, 1, 2].every((k) => Math.abs(d[i + k] - ink[k]) <= 4)) n++;
  return n;
}"""


def test_trends_rings_the_second_walk_on_every_panel(browser, failed_gui):
    """The Rwp, weight fraction and R_Bragg panels drew the first walk alone of a
    series run both ways. With First walk off, a panel's rings are its only ink."""
    url, _ = failed_gui
    page = _open_next(browser, url, 1440)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.locator("nav.steps button.step", has_text="Results").click()
    page.get_by_role("tab", name="Trends", exact=True).click()
    for name in ("qpa LaB6", "r_bragg LaB6"):
        page.get_by_label(f"Plot {name}", exact=True).click()
    figures = page.locator("figure:has(canvas)")
    titles = [t.split("\n")[0] for t in figures.locator("figcaption").all_inner_texts()]
    shown = {want: k for want in ("Rwp", "qpa", "r_bragg") for k, t in enumerate(titles) if want in t}
    assert len(shown) == 3, titles
    page.get_by_role("button", name="First walk", exact=True).click()
    _frames(page)
    for want, k in shown.items():
        assert figures.nth(k).locator("canvas").evaluate(PANEL_INK) > 0, want
    page.get_by_role("button", name="Second walk", exact=True).click()
    _frames(page)
    assert figures.nth(shown["Rwp"]).locator("canvas").evaluate(PANEL_INK) == 0
    # no size in esds where the values have none; one phase alone is 100 %, with
    # no esd either
    captions = figures.locator("figcaption").all_inner_texts()
    assert not any("esd" in captions[k] for k in shown.values()), captions
    assert not page.errors, page.errors
    page.close()


@pytest.fixture(scope="module")
def refused_gui(tmp_path_factory, files):
    """A series run in one session, its ``series.json`` then made unreadable,
    and the project served by another (WP-2376): the saved list is refused,
    and its answer beside it reads."""
    import rietx as rx
    from rietx.gui import series_store as store
    from tests.test_gui_series_store import _run, _stage
    from tests.test_gui_server import Client

    root = tmp_path_factory.mktemp("refused-proj") / "ramp.rex"
    state = tmp_path_factory.mktemp("refused-state")
    first = GuiSession(_project(root, files[0]), state_dir=state)
    httpd = _start(first)
    try:
        _stage(Client(httpd.server_address[1], httpd.key.value), files)
        _run(Client(httpd.server_address[1], httpd.key.value))
    finally:
        first.close()
        httpd.shutdown()
    (root / store.SERIES_DIR / store.SERIES_FILE).write_text("{", encoding="utf-8")
    session = GuiSession(rx.Project.open(root), state_dir=state)
    httpd = _start(session)
    try:
        yield httpd.link, session
    finally:
        session.close()
        httpd.shutdown()


def test_a_refused_saved_series_draws_what_no_series_draws(browser, refused_gui):
    """WP-2376, a screenshot review's find: with the saved list refused, the
    Patterns step says so and lists nothing, and the Pattern graph keeps the
    project's own pattern, as with no series, never the last run's fit of a
    pattern the list does not show."""
    url, _ = refused_gui
    page = _open_next(browser, url, 1440)
    page.wait_for_function("document.querySelector('.pattern .gtitle b')?.textContent")
    alone = _title(page)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    page.wait_for_function(
        "document.querySelector('.warn.saved')?.textContent.includes('could not be read')")
    # above the empty list it would have filled (Yue 2026-12-17, question 5)
    note = page.locator(".warn.saved").bounding_box()
    empty = page.locator("p.empty").bounding_box()
    assert note["y"] + note["height"] <= empty["y"], (note, empty)
    assert page.locator(".warn.saved").inner_text() == (
        "The saved series could not be read. Its file series.json is damaged. "
        "The rest of the project is open. The series files stay on disk unchanged.")
    # the answer, were it brought back, is read after the list: give it time
    page.wait_for_timeout(1500)
    assert page.locator("table.rows tbody tr").count() == 0
    assert page.get_by_role("button", name="Previous pattern").count() == 0
    assert _title(page) == alone
    assert not page.errors, page.errors
    page.close()
