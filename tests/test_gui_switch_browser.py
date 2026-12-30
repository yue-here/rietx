"""WP-2242: another project opened in the same window shows its own data, by real clicks.

Node ids repeat across projects (``n0000``, ``n0001``, …), so two fresh projects
share a head. A panel that reloaded on the head alone kept the last project's
rows after an open. Here projects A and B stand at the same head and differ
in their cell, and the page opens A, then B from its File menu, and reads B's
cell in the Parameters panel and B's name in the Text buffer. Every click is a mouse click and every key a keyboard press
(gui-checks-use-real-clicks).

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing.
"""

from __future__ import annotations

import pytest

from rietx.gui import GuiSession
from tests.test_gui_server import Client, _project, _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402

#: `Frame.svelte`'s own, the panel's width where no atom table needs more
MODEL_DEFAULT = 785

CELL = '[data-path="phases.0.cell.a"]'


@pytest.fixture
def served(tmp_path):
    """Projects ``a`` (a = 4.1 Å) and ``b`` (a = 4.3 Å), both at their root
    node, with ``a`` open and ``b`` on the recent list."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import perturbed_models, synthesize

    data = _write_xye(tmp_path / "synth.xye", synthesize())
    paths = {}
    for name, a in (("b", 4.3), ("a", 4.1)):
        structure, _ = perturbed_models()
        cell = structure.phases[0].cell
        cell.a.value = cell.b.value = cell.c.value = a
        paths[name] = _project(tmp_path / f"{name}.rex", data, structure=structure).path
    session = GuiSession(state_dir=tmp_path / "state")
    session.project_open({"path": str(paths["b"])})
    session.project_open({"path": str(paths["a"])})
    assert session.project.refinement._head_id == "n0000"
    httpd = _start(session)
    try:
        yield httpd.link
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            handle = p.chromium.launch(executable_path=_chromium() or None)
        except Exception as exc:  # noqa: BLE001 - any launch failure is a skip
            pytest.skip(f"no chromium to drive: {exc}")
        yield handle
        handle.close()


def _page(browser, url: str, ready: str):
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.errors = []
    page.on("pageerror", lambda exc: page.errors.append(str(exc)))
    page.goto(url)
    page.wait_for_selector(ready)
    page.evaluate("document.fonts.ready")
    return page


def _cell(page, scope: str) -> str:
    """The number as one string: the panel draws it in several spans."""
    return "".join(page.locator(f"{scope} {CELL}").first.text_content().split())


def _text_buffer(page, tab, name: str) -> str:
    """The Text buffer once it names project ``name``: a wait on any project
    line would pass on a buffer still loading, or on the last project's."""
    tab.click()
    page.wait_for_selector(".cm-content")
    page.wait_for_function(
        "(want) => (document.querySelector('.cm-content')?.textContent ?? '').includes(want)",
        arg=f'project "{name}"')
    return page.locator(".cm-content").first.inner_text()


def test_the_page_shows_the_next_project_after_an_open(served, browser):
    page = _page(browser, served, "section.model")
    page.wait_for_selector(f"section.model {CELL}")
    assert "4.1" in _cell(page, "section.model")
    text_tab = page.locator('section.model [role="tab"]', has_text="Text")
    assert 'project "a"' in _text_buffer(page, text_tab, "a")
    page.locator('section.model [role="tab"]', has_text="Parameters").click()

    # File › Open recent › b, from the project's name in the top bar
    page.locator("header .proj button").first.click()
    page.get_by_role("menuitem", name="Open recent").click()
    page.get_by_role("menuitem", name="b", exact=True).click()
    page.wait_for_function(
        "() => (document.querySelector('section.model " + CELL.replace('"', '\\"')
        + "')?.textContent ?? '').includes('4.3')")
    assert "4.3" in _cell(page, "section.model")
    assert 'project "b"' in _text_buffer(page, text_tab, "b")
    assert not page.errors, page.errors
    page.close()


@pytest.fixture
def with_series(tmp_path):
    """Projects ``fit``, ``other`` and ``ramp``, the last holding a saved series of
    two patterns.  A session with no project lists the three as recent."""
    from rietx.examples import build_example
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize

    data = _write_xye(tmp_path / "synth.xye", synthesize())
    # seven sites, whose table needs more than the panel's default at the largest text
    structure = build_example("fap", tmp_path / "source").refinement.structure
    session = GuiSession(state_dir=tmp_path / "state")
    httpd = _start(session)
    client = Client(httpd.server_address[1], httpd.key.value)
    try:
        status, out = client.post("/api/settings", {"ui": {"density": "reading"}})
        assert status == 200, out
        for name in ("fit", "other", "ramp"):
            # a scope of its own closes the project before the window opens it
            path = str(_project(tmp_path / f"{name}.rex", data,
                                structure=structure).path)
            status, doc = client.post("/api/project/open", {"path": path})
            assert status == 200, doc
        rows = []
        for x in (25.0, 350.0):
            status, staged = client.upload("pattern", data.read_bytes(), filename=f"t{x:.0f}.xye")
            assert status == 200, staged
            rows.append({"upload": staged["upload"], "x": x, "label": f"t{x:.0f}"})
        status, setup = client.put("/api/series", {"patterns": rows})
        assert status == 200, setup
        status, out = client.post("/api/project/close", {})
        assert status == 200, out
        yield httpd.link
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def _workflow(page, name: str) -> None:
    """The workflow button reads ``name`` and the model side shows that workflow."""
    page.locator("button.mbtn.wf", has_text=name).wait_for()
    steps, model = page.locator("nav.steps"), page.locator(f"section.model {CELL}").first
    if name == "Series":
        page.locator(".wfsteps table.rows tbody tr").nth(1).wait_for()
        assert steps.is_visible() and not model.is_visible()
        assert page.locator("nav.steps button.step").first.inner_text().endswith("Patterns")
    else:
        model.wait_for(state="visible")
        assert not steps.is_visible()


def _open_recent(page, name: str) -> None:
    page.locator("header .proj button").first.click()
    page.get_by_role("menuitem", name="Open recent").click()
    page.get_by_role("menuitem", name=name, exact=True).click()
    page.locator("header .proj", has_text=name).wait_for()


def _choose(page, name: str) -> None:
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name=name, exact=True).click()


def test_a_project_holding_a_series_opens_on_series(with_series, browser):
    """The maintainer, 2026-12-29: "The save series should open on series."  From the
    start screen, from the File menu and on a reload.  A project without one opens in
    Refinement, a workflow the person chose comes back with the next project, and Refinement's atom table
    is as wide after a series as in a project opened on it."""
    page = _page(browser, with_series, ".start, main")
    page.locator("button.row", has_text="fit").first.click()
    _workflow(page, "Refinement")
    width = page.locator("section.model").bounding_box()["width"]
    assert width > MODEL_DEFAULT, width

    _open_recent(page, "ramp")
    _workflow(page, "Series")
    assert page.locator("section.model").bounding_box()["width"] != width
    _choose(page, "Refinement")
    _workflow(page, "Refinement")
    assert page.locator("section.model").bounding_box()["width"] == width

    # the project's own view again on a reload, and gone with the project
    page.reload()
    _workflow(page, "Series")
    _open_recent(page, "fit")
    _workflow(page, "Refinement")
    assert page.locator("section.model").bounding_box()["width"] == width

    # a workflow the person chose is not the project's to undo
    _choose(page, "Peaks and indexing")
    _open_recent(page, "other")
    page.locator("button.mbtn.wf", has_text="Peaks and indexing").wait_for()
    _open_recent(page, "ramp")
    _workflow(page, "Series")
    _open_recent(page, "fit")
    page.locator("button.mbtn.wf", has_text="Peaks and indexing").wait_for()
    assert not page.errors, page.errors
    page.close()
