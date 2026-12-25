"""WP-2378 — a phase added, replaced and deleted by a person: real clicks in chromium.

The routes under it are ``test_gui_phases.py``.  Driven through playwright,
which is not a dependency, so the module skips where the package or a cached
chromium is missing. That includes CI.
"""

from __future__ import annotations

import shutil

import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.schemas.structure import BondRestraint
from tests.test_gui_phases import CIFS, fitted, names  # noqa: F401 - a fixture
from tests.test_gui_server import _start

playwright = pytest.importorskip("playwright")
from playwright.sync_api import expect  # noqa: E402

from tests.test_gui_start_browser import browser  # noqa: E402, F401 - a fixture


@pytest.fixture
def window(browser, fitted, tmp_path):  # noqa: F811
    for name, text in {**CIFS, "two": CIFS["corundum"] + CIFS["zincite"]}.items():
        (tmp_path / f"{name}.cif").write_text(text, encoding="utf-8")
    shutil.copytree(fitted, tmp_path / "mix.rex")
    session = GuiSession(rx.Project.open(tmp_path / "mix.rex"), state_dir=tmp_path / "state")
    httpd = _start(session)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(20_000)
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(httpd.link)
    page.get_by_role("button", name="fluorite actions").wait_for()
    try:
        yield page, session, tmp_path
        assert errors == []
    finally:
        page.close()
        session.close()
        httpd.shutdown()
        httpd.server_close()


def _menu(page, phase, row):
    page.get_by_role("button", name=f"{phase} actions", exact=True).click()
    return page.get_by_role("menuitem", name=row, exact=True)


def _cif(page, phase, row, path):
    item = _menu(page, phase, row)
    with page.expect_file_chooser() as chooser:
        item.click()
    chooser.value.set_files(str(path))


def _bands(page, *wanted):
    expect(page.locator(".params nav button.link, .params header button.link")).to_have_text(
        [*wanted, "Instrument", "User variables"])


def test_a_phase_is_added_deleted_and_brought_back(window):
    page, session, files = window
    _cif(page, "corundum", "Add phase from CIF…", files / "zincite.cif")
    _bands(page, "corundum", "fluorite", "zincite")
    # its band is brought into view, and nothing on it is ticked
    expect(page.get_by_role("button", name="zincite actions")).to_be_in_viewport()
    assert not [r for r in session.project.refinement.parameters()
                if r.path.startswith("phases.2.") and r.free]
    page.keyboard.press("ControlOrMeta+z")
    _bands(page, "corundum", "fluorite")
    page.keyboard.press("ControlOrMeta+Shift+z")
    _bands(page, "corundum", "fluorite", "zincite")

    _menu(page, "corundum", "Delete phase").click()
    _bands(page, "fluorite", "zincite")
    page.keyboard.press("ControlOrMeta+z")
    _bands(page, "corundum", "fluorite", "zincite")
    assert names(session) == ["corundum", "fluorite", "zincite"]


def test_replace_leaves_the_other_phases(window):
    page, session, files = window
    _cif(page, "corundum", "Replace from CIF…", files / "zincite.cif")
    _bands(page, "zincite", "fluorite")
    page.keyboard.press("ControlOrMeta+z")
    _bands(page, "corundum", "fluorite")


def test_what_went_with_a_phase_and_a_refusal_are_said(window):
    page, session, files = window
    ref = session.project.refinement
    edited = ref.structure.model_copy(deep=True)
    edited.phases[0].restraints = [
        BondRestraint(atom_i="Al1", atom_j="O1", target=1.9, sigma=0.1)]
    ref.edit(structure=edited)
    page.reload()
    _cif(page, "corundum", "Add phase from CIF…", files / "two.cif")
    expect(page.locator(".params p.bad")).to_contain_text("zincite")
    _bands(page, "corundum", "fluorite")
    _menu(page, "corundum", "Delete phase").click()
    expect(page.locator(".statusbar")).to_contain_text("1 restraint on corundum went with it.")
    expect(page.locator(".params p.bad")).to_have_count(0)


def test_the_structure_graph_follows_a_deleted_phase(window):
    page, session, files = window
    page.get_by_role("tab", name="Structure", exact=True).click()
    page.get_by_label("Phase", exact=True).select_option("fluorite")
    expect(page.locator(".structure, section.graphs")).not_to_contain_text("there is no phase")
    _menu(page, "fluorite", "Delete phase").click()
    _bands(page, "corundum")
    expect(page.locator("section.graphs")).to_contain_text("Al")
    expect(page.locator("section.graphs")).not_to_contain_text("no phase")


def test_the_last_phase_goes_and_the_panel_offers_one(window):
    page, session, files = window
    for name in ("fluorite", "corundum"):
        _menu(page, name, "Delete phase").click()
        expect(page.get_by_role("button", name=f"{name} actions", exact=True)).to_have_count(0)
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Add one from a CIF…").click()
    chooser.value.set_files(str(files / "fluorite.cif"))
    _bands(page, "fluorite")
