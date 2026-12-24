"""The preview of a phase with a cell and no atoms, by a real drag on a slider.

The page draws the other phase's curve and both phases' ticks, and its title line
names the phase the curve leaves out. ``test_gui_cell_only.py`` holds the numbers.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing. That includes CI.
"""

from __future__ import annotations

import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.schemas.structure import lebail_scaffold
from tests.test_gui_server import _project, _start
from tests.test_project import _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

playwright = pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.test_watch_browser import _chromium  # noqa: E402


@pytest.fixture
def served(tmp_path):
    lab6 = perturbed_models()[0].phases[0]
    bare = lebail_scaffold("F m -3 m", (4.05, 4.05, 4.05, 90.0, 90.0, 90.0), name="suspected")
    root = tmp_path / "p.rex"
    _project(root, _write_xye(tmp_path / "synth.xye", synthesize()),
             structure=rx.Structure(phases=[lab6, bare.phases[0]]))
    session = GuiSession(state_dir=tmp_path / "state")
    session.project_open({"path": str(root)})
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


def test_a_drag_previews_the_curve_without_it_and_says_so(served, browser):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors, answers = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("response", lambda r: answers.append(r) if r.url.endswith("/api/preview") else None)
    page.goto(served)
    title = page.locator(".gtitle").first
    page.locator("section.model").get_by_role("tab", name="Interactive", exact=True).click()
    page.wait_for_selector("section.model .interactive .slider")
    assert "no atoms" not in title.inner_text()     # nothing is calculated yet

    track = page.locator("section.model .interactive .slider input[type=range]").first
    box = track.bounding_box()
    y = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + box["width"] * 0.5, y)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.7, y, steps=5)
    page.mouse.up()
    page.wait_for_function("() => document.querySelector('.gtitle')?.textContent.includes('no atoms')")
    assert "Phase 'suspected' has no atoms" in title.inner_text()
    assert "Its reflection ticks alone are drawn" in title.get_attribute("title")
    # the whole line is on screen at this window's width
    assert title.evaluate("(e) => e.scrollWidth <= e.clientWidth")
    # both phases keep a row of ticks, each named in the plot's margin
    margin = page.locator("section.graphs, .graphs").first.inner_text()
    assert "suspected" in margin
    assert answers and all(r.status == 200 for r in answers)

    # Revert takes the preview away, and the words with it
    page.get_by_role("button", name="Revert", exact=True).click()
    page.wait_for_function("() => !document.querySelector('.gtitle')?.textContent.includes('no atoms')")
    assert not errors, errors
    page.close()
