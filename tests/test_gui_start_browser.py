"""WP-2386: the start screen under a long recent list, by real clicks.

The maintainer, 2026-12-19: "On the loading screen, the examples are at the very
bottom." With more than five recent projects the list pushed the examples out
of the window. These check what a person sees: the examples without scrolling,
the rest of the list on request, and two projects of one name told apart.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing.
"""

from __future__ import annotations

import json

import pytest

from rietx.gui import GuiSession
from tests.test_gui_server import _project, _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

DEEP = ("Beamtime December 2026/mail-in/apatites from the second synthesis batch/"
        "calcined at 900 C for 12 hours in air")
SIZES = [(1280, 800), (1440, 900)]


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # a missing binary, the CI case
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


@pytest.fixture(scope="module")
def real(tmp_path_factory):
    """One project on disk, which the sixth row of each list points at."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    root = tmp_path_factory.mktemp("start")
    data = _write_xye(root / "synth.xye", synthesize())
    return _project(root / "real.rex", data).path


@pytest.fixture
def served(tmp_path, real):
    """A server over a recent list of ``n`` rows; only the sixth is on disk."""
    servers = []

    def serve(n):
        names = [f"sample_{i:02d}" for i in range(n)]
        folders = [tmp_path / "work"] * n
        for i, folder in ((1, f"{DEEP}/batch A"), (2, f"{DEEP}/batch B")):
            if n > i:
                names[i], folders[i] = "apatite", tmp_path / folder
        rows = [{"path": str(f / f"{name}.rex"), "opened_utc": "2026-12-18T09:00:00+00:00",
                 "phases": [["Fluorapatite", "P 63/m"]]} for f, name in zip(folders, names)]
        if n > 5:
            rows[5]["path"] = str(real)
        state = tmp_path / f"state{n}"
        state.mkdir()
        (state / "recent.json").write_text(json.dumps(rows), encoding="utf-8")
        session = GuiSession(state_dir=state)
        httpd = _start(session)
        servers.append((session, httpd))
        return httpd.link, session

    yield serve
    for session, httpd in servers:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def _page(browser, url, size=SIZES[0]):
    page = browser.new_page(viewport={"width": size[0], "height": size[1]})
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.goto(url)
    page.locator('.start li[data-key^="x:"]').first.wait_for()
    return page


def _recent(page):
    return page.locator('.start li[data-key^="r:"]')


@pytest.mark.parametrize("n", [0, 1, 5, 6, 40])
def test_the_examples_show_without_scrolling(browser, served, n):
    url, _ = served(n)
    for size in SIZES:
        page = _page(browser, url, size)
        assert _recent(page).count() == min(n, 5)
        assert page.get_by_role("button", name=f"Show all {n}", exact=True).count() == (n > 5)
        last = page.locator('.start li[data-key^="x:"]').last.bounding_box()
        view = page.locator(".start").bounding_box()
        assert last["y"] + last["height"] <= view["y"] + view["height"], (n, size)
        assert page.evaluate("document.body.scrollWidth") == size[0]
        if n == 0:   # a first run meets the examples at the top
            assert page.locator(".start h2").all_inner_texts() == ["Examples"]
        assert page.errors == []
        page.close()


def test_show_all_lists_the_rest_and_folds_them_away(browser, served):
    url, session = served(40)
    page = _page(browser, url)
    page.get_by_role("button", name="Show all 40", exact=True).click()
    assert _recent(page).count() == 40
    # the keyboard lands on the first row that was hidden
    assert page.evaluate("document.activeElement.closest('li').dataset.key").endswith("real.rex")
    page.get_by_role("button", name="Show fewer", exact=True).click()
    assert _recent(page).count() == 5

    # a hidden row opens as any other does
    page.get_by_role("button", name="Show all 40", exact=True).focus()
    page.keyboard.press("Enter")
    page.wait_for_function("document.activeElement.closest('li')?.dataset.key?.endsWith('real.rex')")
    page.keyboard.press("Enter")
    page.locator("section.graphs").wait_for()
    assert session.project is not None
    assert page.errors == []
    page.close()


def test_a_refused_open_says_so_beside_a_row_far_down(browser, served, tmp_path):
    """The message heads the list, which is scrolled away under a long one."""
    url, session = served(20)
    state = tmp_path / "state20" / "recent.json"
    rows = json.loads(state.read_text(encoding="utf-8"))
    broken = tmp_path / "broken.rex"
    broken.mkdir()
    (broken / "project.json").write_text("{}", encoding="utf-8")
    rows[18]["path"] = str(broken)
    state.write_text(json.dumps(rows), encoding="utf-8")
    page = _page(browser, url)
    page.get_by_role("button", name="Show all 20", exact=True).click()
    _recent(page).nth(18).locator(".row").click()
    error = page.locator(".start .bad")
    error.wait_for()
    assert page.evaluate("document.querySelector('.start').scrollTop") > 0
    box, view = error.bounding_box(), page.locator(".start").bounding_box()
    assert view["y"] <= box["y"] and box["y"] + box["height"] <= view["y"] + view["height"]
    assert session.project is None
    page.close()


def test_two_projects_of_one_name_are_told_apart(browser, served):
    """A long path keeps its end, which is where the two differ."""
    url, _ = served(5)
    page = _page(browser, url)
    for i, end in ((1, "batch A"), (2, "batch B")):
        folder = _recent(page).nth(i).locator(".folder")
        assert folder.inner_text().endswith(end)
        box, text = folder.evaluate("""el => {
            const b = el.getBoundingClientRect();
            const t = el.querySelector('bdi').getBoundingClientRect();
            return [[b.left, b.right], [t.left, t.right]]}""")
        assert text[0] < box[0] and text[1] <= box[1] + 0.5, "cut at the end, not the start"

    page.locator("header .fm-name").click()
    page.get_by_role("menuitem", name="Open recent").click()
    for label in ("apatite (batch A)", "apatite (batch B)"):
        assert page.get_by_role("menuitem", name=label, exact=True).count() == 1
    page.close()


def test_removing_rows_brings_the_next_one_up(browser, served):
    url, _ = served(6)
    page = _page(browser, url)
    first = _recent(page).first
    assert "Not found" in first.inner_text()
    first.click(button="right")
    page.get_by_role("menuitem", name="Locate…").wait_for()
    page.get_by_role("menuitem", name="Remove from list").click()
    page.get_by_role("button", name="Show all 6", exact=True).wait_for(state="detached")
    assert _recent(page).count() == 5
    assert "real" in _recent(page).last.inner_text()
    page.close()


def test_a_full_list_fits_the_file_menu(browser, served):
    """The kept number is also what Open recent lists, with Clear the list under it."""
    from rietx.gui.session import _MAX_RECENT

    url, session = served(_MAX_RECENT)
    page = _page(browser, url, (1280, 720))
    page.locator("header .fm-name").click()
    page.get_by_role("menuitem", name="Open recent").click()
    last = page.get_by_role("menuitem", name="Clear the list").bounding_box()
    assert last["y"] + last["height"] <= 720
    page.close()

    # a shorter window scrolls the list, so its last row can still be reached
    page = _page(browser, url, (1280, 600))
    page.locator("header .fm-name").click()
    page.get_by_role("menuitem", name="Open recent").click()
    box = page.locator(".fm-sub").bounding_box()
    assert box["y"] + box["height"] <= 600
    with page.expect_response("**/api/recent/clear"):
        page.get_by_role("menuitem", name="Clear the list").click()
    assert session.recent() == []
    page.close()


@pytest.fixture(scope="module")
def two_fits(tmp_path_factory):
    """``fit.rex``, whose head is a run, and ``edited.rex``, whose head is an edit
    made after one."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    root = tmp_path_factory.mktemp("opened")
    data = _write_xye(root / "synth.xye", synthesize())
    paths = {}
    for name in ("fit", "edited"):
        project = _project(root / f"{name}.rex", data)
        project.fit(plan="mccusker_default")
        paths[name] = project.path
    ref = project.refinement
    ref.set_values({"phases.0.cell.a": ref.structure.phases[0].cell.a.value * 1.002})
    return paths


@pytest.fixture
def last_two(tmp_path, two_fits):
    """A window on the start screen with both projects on its recent list."""
    session = GuiSession(state_dir=tmp_path / "state")
    for path in (two_fits["edited"], two_fits["fit"]):
        session.project_open({"path": str(path)})
    session.project_close()
    httpd = _start(session)
    yield httpd.link, session
    session.close()
    httpd.shutdown()
    httpd.server_close()


def _title_is(page, words: str) -> None:
    page.wait_for_function(
        "w => document.querySelector('.pattern .gtitle')?.textContent.replace(/\\s+/g, ' ').trim()"
        ".startsWith(w)", arg=words, timeout=15_000)


def test_a_project_opens_on_its_last_fit(browser, last_two, two_fits):
    """From the start screen, across a close and from Open recent (WP-2437): the
    curve, the difference and the Rwp, and the same picture each time."""
    from tests.test_gui_inventory_browser import CHANGED_PIXELS, _changed, _frames, _picture

    url, session = last_two
    page = _page(browser, url, SIZES[1])

    def picture() -> bytes:
        page.mouse.move(5, 5)
        page.wait_for_timeout(300)
        _frames(page)
        return _picture(page, ".pattern .host")

    _recent(page).filter(has_text="fit").first.get_by_role("button").first.click()
    page.locator("section.graphs").wait_for()
    rwp = session.project.history[session.project.refinement._head_id].metrics.statistics.rwp
    _title_is(page, f"Last fit Rwp {100 * rwp:.2f} %")
    assert "Recomputing" not in page.locator("footer.statusbar .run").inner_text()
    first = picture()

    # the Report is the fit's, one click away
    page.locator("footer.statusbar .findings").click()
    page.get_by_text(f"{100 * rwp:.3f} %").first.wait_for()
    page.locator("footer.statusbar .findings").click()

    page.locator("header .fm-name").click()
    page.get_by_role("menuitem", name="Open recent").click()
    page.get_by_role("menuitem", name="edited").click()
    _title_is(page, "Current values")
    assert _changed(first, picture()) > CHANGED_PIXELS

    page.locator("header .fm-name").click()
    page.get_by_role("menuitem", name="Close project").click()
    _recent(page).filter(has_text="fit").first.get_by_role("button").first.click()
    _title_is(page, f"Last fit Rwp {100 * rwp:.2f} %")
    assert _changed(first, picture()) <= CHANGED_PIXELS
    page.reload()
    _title_is(page, f"Last fit Rwp {100 * rwp:.2f} %")
    assert _changed(first, picture()) <= CHANGED_PIXELS
    assert page.errors == []
    page.close()


@pytest.fixture
def go_on(monkeypatch):
    """Every curve waits for this event, and a project opens without its own."""
    import threading

    import rietx as rx

    drawn, event = rx.Refinement._drawn_answer, threading.Event()

    def slow(self, data, **how):
        assert event.wait(60)
        return drawn(self, data, **how)

    monkeypatch.setattr(rx.Refinement, "_drawn_answer", slow)
    monkeypatch.setattr("rietx.gui.session.OPEN_WAIT", 0.05)
    yield event
    event.set()


def test_a_slow_curve_follows_with_the_status_bar_saying_so(browser, last_two, go_on):
    """Past the wait the project opens on its data and can be worked in."""
    page = _page(browser, last_two[0], SIZES[1])
    try:
        _recent(page).filter(has_text="fit").first.get_by_role("button").first.click()
        status = page.locator("footer.statusbar .run")
        page.wait_for_function(
            "document.querySelector('footer.statusbar .run').textContent === 'Recomputing the curve'")
        page.locator("section.model").get_by_role("tab", name="Plan").click()
        assert "Last fit" not in page.locator(".pattern .gtitle").inner_text()
    finally:
        go_on.set()
    _title_is(page, "Last fit Rwp")
    assert "Recomputing" not in status.inner_text()
    assert page.errors == []
    page.close()


def test_a_box_ticked_before_the_slow_curve_keeps_it(browser, last_two, two_fits, tmp_path,
                                                     monkeypatch, request):
    """The tick makes a step of its own, and the curve and its esds still come."""
    import shutil

    url, session = last_two
    own = shutil.copytree(two_fits["fit"], tmp_path / "ticked.rex",
                          ignore=shutil.ignore_patterns("writer*"))
    session.project_open({"path": str(own)})
    session.project_close()
    go_on = request.getfixturevalue("go_on")
    page = _page(browser, url, SIZES[1])
    try:
        _recent(page).filter(has_text="ticked").first.get_by_role("button").first.click()
        page.wait_for_function(
            "document.querySelector('footer.statusbar .run').textContent === 'Recomputing the curve'")
        opened = session.project.refinement._head_id
        # a size width: this plan's fit left it alone
        box = page.locator('.row[data-row="phases.0.gauss_size"] input[type=checkbox]')
        box.scroll_into_view_if_needed()
        box.click()
        with page.expect_response("**/api/params"):
            page.get_by_role("button", name="Apply", exact=True).click()
        page.wait_for_timeout(300)
        assert session.project.refinement._head_id != opened
    finally:
        go_on.set()
    _title_is(page, "Last fit Rwp")
    # the value reads "4.1569(2)" once its esd is there
    page.wait_for_function(
        r"""() => /\(\d+\)/.test(document.querySelector('.row[data-row="phases.0.cell.a"]').textContent)""",
        timeout=15_000)
    assert page.errors == []
    page.close()
