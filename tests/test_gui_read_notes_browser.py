"""What a file's reader changed, seen by a person: real clicks in chromium.

The maintainer, 2026-12-23, of a rutile CIF that leaves out b: a line where the
file is chosen in New project, and a lasting row in Report with the status
bar's count. The same goes for the instrument file and a series' files, and a
file that needed no change shows nothing. The routes under it are
``test_gui_read_notes.py``.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing.
"""

from __future__ import annotations

import json
import re

import pytest

from rietx.gui import GuiSession
from tests.test_gui_layout_browser import _keep_choosers
from tests.test_gui_read_notes import RUTILE, WHOLE, ZIRCON, old_profile
from tests.test_gui_server import _start, pattern_file  # noqa: F401 - a fixture
from tests.test_project import _BARE

playwright = pytest.importorskip("playwright")
from playwright.sync_api import expect  # noqa: E402

from tests.test_gui_start_browser import browser  # noqa: E402, F401 - a fixture

FILLED = "b: missing cell parameter taken from the space group"
ANGLE = "β: lattice angle set to its symmetry value"
RANGE = "Lorentzian X: old parameter left without a range"
NONPOSITIVE = "Points with an error estimate of zero or below"


@pytest.fixture(scope="module")
def files(tmp_path_factory, pattern_file):  # noqa: F811
    root = tmp_path_factory.mktemp("read-notes")
    for name, text in (("rutile", RUTILE), ("whole", WHOLE), ("zircon", ZIRCON)):
        (root / f"{name}.cif").write_text(text, encoding="utf-8")
    lines = pattern_file.read_text(encoding="utf-8").splitlines()
    (root / "up.xye").write_text("\n".join(lines) + "\n", encoding="utf-8")
    x, y, _ = lines[200].split()
    zero = [*lines[:200], f"{x} {y} 0.0", *lines[201:]]
    (root / "zero.xye").write_text("\n".join(zero) + "\n", encoding="utf-8")
    # V gets its declared range back, which asks nothing of anyone; X lies
    # outside its own, which is the warning
    old_profile(root / "cal.json")
    doc = json.loads((root / "cal.json").read_text(encoding="utf-8"))
    doc["instrument"]["profile"]["x"].update({**_BARE, "value": -0.1})
    (root / "cal.json").write_text(json.dumps(doc), encoding="utf-8")
    return root


@pytest.fixture
def window(browser, tmp_path):  # noqa: F811
    session = GuiSession(state_dir=tmp_path / "state")
    httpd = _start(session)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    _keep_choosers(page)
    page.goto(httpd.link)
    page.locator(".start").wait_for()
    try:
        yield page
        assert errors == []
    finally:
        page.close()
        session.close()
        httpd.shutdown()
        httpd.server_close()


def _pick(page, press, path) -> None:
    with page.expect_file_chooser() as chooser:
        press()
    chooser.value.set_files(str(path))


def _dialog(page, files, pattern="up.xye", cif=None):
    page.get_by_role("button", name="New project").first.click()
    dialog = page.locator(".dialog")
    _pick(page, dialog.locator("label.slot").click, files / pattern)
    dialog.locator(".spark").wait_for()
    if cif:
        dialog.get_by_role("button", name="Add phase").click()
        _pick(page, dialog.get_by_role("menuitem", name="From a CIF…").click, files / cif)
        dialog.locator(".phl").wait_for()
    return dialog


def _create(page, dialog, tmp_path) -> None:
    # by place, since the tooltip layer holds the title of a field under the pointer
    fields = _part(dialog, "Project").locator("input.textfield")
    fields.nth(0).fill("p")
    fields.nth(1).fill(str(tmp_path))
    dialog.get_by_role("button", name="Create project").click()
    dialog.wait_for(state="detached")
    page.locator("section.graphs").wait_for()


def _part(dialog, name):
    return dialog.locator(f'section[aria-label="{name}"]')


def _count(page):
    return page.locator(".statusbar button.findings")


def _notes(page) -> list[str]:
    """The rows under Report's heading, opened by the count a person presses."""
    if _count(page).get_attribute("aria-pressed") != "true":
        _count(page).click()
    page.locator(".report .readdiag").first.wait_for()
    return page.locator(".report .readdiag").all_inner_texts()


def test_rutile_without_b_says_so_before_and_after_create(window, files, tmp_path):
    page = window
    dialog = _dialog(page, files, cif="rutile.cif")
    phases = _part(dialog, "Phases")
    expect(phases.locator(".nbody > p.warn")).to_have_text([FILLED])
    # the reader's sentence waits in the fold, and the term explains itself
    sentence = phases.get_by_text("rutile.cif states no _cell_length_b")
    expect(sentence).to_be_hidden()
    phases.get_by_text("How the file was read").click()
    expect(sentence).to_be_visible()
    phases.locator(".nbody > p.warn .help").first.click()
    expect(page.locator(".popover")).to_contain_text("its space group determines it, such as")
    page.keyboard.press("Escape")

    _create(page, dialog, tmp_path)
    expect(_count(page)).to_have_attribute("aria-label", "1 warning")
    [row] = _notes(page)
    assert "CIF_CELL_FILLED_FROM_SYMMETRY" in row

    # the project opened again, from the list, by a window that never saw the file
    page.reload()
    page.locator("section.graphs").wait_for()
    expect(_count(page)).to_have_attribute("aria-label", "1 warning")
    [row] = _notes(page)
    assert "CIF_CELL_FILLED_FROM_SYMMETRY" in row


def test_a_file_that_needed_no_change_shows_nothing(window, files, tmp_path):
    page = window
    # rutile without b, taken out again for the file that states it
    dialog = _dialog(page, files, cif="rutile.cif")
    phases = _part(dialog, "Phases")
    expect(phases.get_by_text(FILLED)).to_be_visible()
    phases.get_by_role("button", name="Remove this phase").click()
    phases.get_by_role("button", name="Add phase").click()
    _pick(page, phases.get_by_role("menuitem", name="From a CIF…").click, files / "whole.cif")
    phases.get_by_text("whole.cif").wait_for()
    expect(phases.locator(".nbody > p.warn")).to_have_count(0)
    expect(phases.get_by_text("How the file was read")).to_have_count(0)
    _create(page, dialog, tmp_path)
    expect(_count(page)).to_have_count(0)


def test_several_notes_and_the_patterns_and_the_instruments(window, files, tmp_path):
    page = window
    dialog = _dialog(page, files, pattern="zero.xye", cif="zircon.cif")
    # the pattern's own warning stands outside its closed fold
    expect(_part(dialog, "Pattern").locator("details")).not_to_have_attribute("open", "")
    expect(_part(dialog, "Pattern").locator(".nbody > p.warn")).to_have_text(NONPOSITIVE)
    expect(_part(dialog, "Pattern").locator(".nbody > p.warn")).to_be_visible()
    # one line for the warning; the two respelt atoms are in the fold
    phases = _part(dialog, "Phases")
    expect(phases.locator(".nbody > p.warn")).to_have_text(ANGLE)
    phases.get_by_text("How the file was read").click()
    expect(phases.locator("details p")).to_have_count(3)

    instrument = _part(dialog, "Instrument")
    instrument.get_by_role("button", name="Change…").click()
    _pick(page, instrument.get_by_text("Load an instrument profile…").click,
          files / "cal.json")
    expect(instrument.locator(".nbody > p.warn")).to_have_text(RANGE)
    expect(instrument.locator(".nbody > p.warn")).to_be_visible()

    _create(page, dialog, tmp_path)
    expect(_count(page)).to_have_attribute("aria-label", "3 warnings")
    rows = "\n".join(_notes(page))
    for code in ("PATTERN_SIGMA_NONPOSITIVE", "CIF_CELL_ANGLE_CORRECTED",
                 "DECLARED_RANGE_NOT_RESTORED", "DECLARED_RANGE_RESTORED",
                 "CIF_SPECIES_NORMALISED"):
        assert code in rows


def test_a_cif_added_and_replaced_in_an_open_project_undoes(window, files, tmp_path):
    page = window
    _create(page, _dialog(page, files), tmp_path)
    expect(_count(page)).to_have_count(0)
    _pick(page, page.get_by_role("button", name="Add one from a CIF…").click,
          files / "rutile.cif")
    expect(_count(page)).to_have_attribute("aria-label", "1 warning")
    # the count and the row, and no notice in Parameters
    expect(page.get_by_text(FILLED)).to_have_count(0)
    [row] = _notes(page)
    assert "CIF_CELL_FILLED_FROM_SYMMETRY" in row

    page.keyboard.press("ControlOrMeta+z")
    expect(_count(page)).to_have_count(0)
    page.keyboard.press("ControlOrMeta+Shift+z")
    # moving to a step draws its curve, whose findings join the count and take
    # the step's own rows into their list (WP-2406): said once either way
    expect(page.locator(".report").get_by_text("CIF_CELL_FILLED_FROM_SYMMETRY")).to_have_count(1)

    def replace(name):
        page.get_by_role("button", name="Rutile actions").click()
        _pick(page, page.get_by_role("menuitem", name="Replace from CIF…").click,
              files / name)

    replace("zircon.cif")
    expect(_count(page)).to_have_attribute("aria-label", "1 warning")
    assert "CIF_CELL_ANGLE_CORRECTED" in _notes(page)[0]
    page.keyboard.press("ControlOrMeta+z")
    page.get_by_role("button", name="Rutile actions").wait_for()
    replace("whole.cif")
    expect(_count(page)).to_have_count(0)


def test_an_instrument_file_loaded_into_an_open_project(window, files, tmp_path):
    page = window
    _create(page, _dialog(page, files, cif="whole.cif"), tmp_path)
    page.get_by_role("button", name="Instrument actions").click()
    page.get_by_role("menuitem").first.click()
    _pick(page, page.get_by_text("Load an instrument profile…").click, files / "cal.json")
    expect(page.get_by_text("Loaded cal.json")).to_be_visible()
    page.keyboard.press("Escape")
    expect(_count(page)).to_have_attribute("aria-label", "1 warning")
    [row] = [n for n in _notes(page) if "DECLARED_RANGE_NOT_RESTORED" in n]
    assert row


def test_a_series_list_says_what_its_files_needed(window, files, tmp_path):
    page = window
    _create(page, _dialog(page, files, cif="whole.cif"), tmp_path)
    page.locator("button.mbtn.wf").click()
    page.get_by_role("menuitemradio", name="Series", exact=True).click()
    add = page.get_by_role("button", name="Add files…")
    _pick(page, add.click, files / "up.xye")
    rows = page.locator("table.rows tbody tr")
    expect(rows).to_have_count(1)
    expect(page.locator(".wfsteps").get_by_text("How the files were read")).to_have_count(0)
    _pick(page, add.click, files / "zero.xye")
    expect(rows).to_have_count(2)
    expect(page.locator(".wfsteps").get_by_text(
        "zero.xye: points with an error estimate of zero or below")).to_be_visible()
    fold = page.locator(".wfsteps details.notes")
    fold.locator("summary").click()
    expect(fold.locator("p")).to_have_count(1)
    # the file by name, once, though the reader's sentence names it too
    expect(fold.locator("p")).to_have_text(
        re.compile(r"^PATTERN_SIGMA_NONPOSITIVE zero\.xye: 1 of "))
    # the file taken out takes its line with it
    page.get_by_role("button", name="Remove zero").click()
    expect(rows).to_have_count(1)
    expect(fold).to_have_count(0)
