"""The Peaks graph says how its windows were chosen (WP-2436).

Yue, 2026-12-29: the graph "shows 6 peaks chosen by the software and does not
say how". Real clicks on a mixture whose corundum is 1.15 % by weight, so the
strongest peak in each sixth of the pattern leaves a phase out.
"""

from __future__ import annotations

import os
import re

import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.viz import compare
from tests.test_gui_server import _start

playwright = pytest.importorskip("playwright")

from tests.test_gui_inventory_browser import (  # noqa: E402
    _btn,
    _frames,
    _graph,
    _item,
    _open,
    browser,  # noqa: F401 - the shared fixture
)

pytestmark = pytest.mark.xdist_group("gui-peaks-view")

PHASES = {"corundum", "zincite", "fluorite"}


@pytest.fixture(scope="module")
def mixture(tmp_path_factory):
    """Corundum, zincite and fluorite, fitted, and the same project before its fit."""
    root = tmp_path_factory.mktemp("mixture")
    setup = compare.STANDARD_BY_KEY["corundum"].build(compare.default_data_dir())
    pattern = compare.default_data_dir() / "qarr" / "cpd-1a.prn"
    data = rx.read_pattern(pattern)
    structure = rx.Structure(phases=[compare.corundum_phase(), compare.zincite_phase(), compare.fluorite_phase()])
    compare._seed_scales(structure, setup.instrument, data)
    links, servers = {}, []
    for name in ("unfitted", "fitted"):
        project = rx.Project.create(root / f"{name}.rex", pattern=pattern, structure=structure,
                                    instrument=setup.instrument)
        if name == "fitted":
            project.fit(plan=compare.qpa_plan())
        session = GuiSession(project, state_dir=root / f"state-{name}")
        servers.append(_start(session))
        links[name] = servers[-1].link
    yield links
    for httpd in servers:
        httpd.shutdown()


def _captions(page) -> list[str]:
    _frames(page)
    return [" ".join(t.split()) for t in page.locator(".peaksgraph figcaption").all_inner_texts()]


def _choose(page, label: str) -> None:
    page.locator(".peaksgraph .how button.mbtn").click()
    _item(page, label).click()
    page.locator(f'.peaksgraph .how button.mbtn[aria-label="Show: {label}"]').wait_for()


def test_each_choice_shows_its_peaks_and_says_how(browser, mixture):  # noqa: F811
    page = _open(browser, mixture["fitted"], width=1400)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    said = page.locator(".peaksgraph .how .said")
    across = _captions(page)
    assert len(across) == 6
    assert {p for p in PHASES if any(p in c for c in across)} == PHASES, across
    # fluorite's two tallest peaks are the pattern's, and its two lowest gave way
    assert [re.search(r"(\d+)\.\d+°", c)[1] for c in across if "fluorite" in c][:2] == ["28", "47"], across
    assert said.inner_text() == \
        "The strongest peak in each sixth of the pattern. 2 peaks gave way to show every phase."
    if os.environ.get("RIETX_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["RIETX_SHOTS"], "peaks-across.png"))

    page.locator(".peaksgraph .how button.mbtn").click()
    rows = page.locator("[role=menu] [role=menuitemradio]")
    assert [t.strip() for t in rows.all_inner_texts()] == \
        ["Peaks across the pattern", "Worst fitted peaks", "Strongest peaks"]
    assert [r.get_attribute("aria-checked") for r in rows.all()] == ["true", "false", "false"]
    page.keyboard.press("Escape")

    _choose(page, "Worst fitted peaks")
    assert said.inner_text() == "The peaks that add most to χ²."
    worst = _captions(page)
    assert worst != across

    _choose(page, "Strongest peaks")
    assert said.inner_text() == "The tallest peaks in the fit."
    strongest = _captions(page)
    assert strongest not in (across, worst)
    assert "fluorite" in strongest[0]

    # an arrow still moves one window, and the choice made again brings it back
    _btn(page.locator(".peaksgraph figure").first, "Next peak").click()
    stepped = _captions(page)
    assert stepped[0] != strongest[0] and stepped[1:] == strongest[1:]
    _choose(page, "Strongest peaks")
    assert _captions(page) == strongest

    # the grid shows whole windows, or scrolls to them
    page.locator(".peaksgraph figure").last.scroll_into_view_if_needed()
    assert not page.errors, page.errors
    page.close()


@pytest.mark.parametrize("width", [1200, 1400])
def test_a_choice_moves_no_window(browser, mixture, width):  # noqa: F811
    """gui/STYLE.md principle 4: the line that says how wraps at these widths."""
    page = _open(browser, mixture["fitted"], width=width)
    _graph(page, "Peaks")
    page.wait_for_selector(".peaksgraph figure")
    places = []
    for label in ("Peaks across the pattern", "Worst fitted peaks", "Strongest peaks"):
        _choose(page, label)
        _frames(page)
        places.append([page.locator(f".peaksgraph {q}").bounding_box() for q in (".how .said", ".overview", ".wins")])
    assert places[0] == places[1] == places[2]
    assert not page.errors, page.errors
    page.close()


def test_worst_fitted_waits_for_a_fit(browser, mixture):  # noqa: F811
    page = _open(browser, mixture["unfitted"], width=1400)
    _graph(page, "Peaks")
    page.locator(".peaksgraph .empty", has_text="No fitted peaks").wait_for()
    page.locator(".peaksgraph .how button.mbtn").click()
    row = _item(page, "Worst fitted peaks")
    assert row.get_attribute("aria-disabled") == "true"
    assert row.get_attribute("title") == "Run a fit first, since this ranks by χ²"
    # playwright refuses a greyed row, and a person's mouse does not
    box = row.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.locator(".peaksgraph .how [role=status]", has_text=re.compile("Run a fit first")).wait_for()
    assert "Peaks across the pattern" in page.locator(".peaksgraph .how button.mbtn").inner_text()
    assert not page.errors, page.errors
    page.close()
