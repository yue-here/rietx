"""WP-2386: the start screen under a long recent list, by real clicks.

The maintainer, 2026-12-19: "On the loading screen, the examples are at the very
bottom." With more than five recent projects the list pushed the examples out
of the window. These check what a person sees: the examples without scrolling,
the rest of the list on request, and two projects of one name told apart.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing. That includes CI.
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
        return f"http://127.0.0.1:{httpd.server_address[1]}/", session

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
