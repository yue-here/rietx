"""New project and the Instrument dialog as a person loads files into them:
real clicks and real file picks in chromium (WP-2432).

The maintainer, 2026-12-28: two CIFs came in under one name, 11-BM's ``.prm``
would not load, and a loading error did not say what to do. The routes under
these are ``test_gui_load_screen.py``.

Driven through playwright, which is not a dependency, so the module skips where
the package or a cached chromium is missing.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright")
from playwright.sync_api import expect  # noqa: E402

from tests.test_gui_read_notes_browser import (  # noqa: E402, F401 - fixtures
    _create,
    _part,
    _pick,
    files,
    window,
)
from tests.test_gui_server import pattern_file  # noqa: E402, F401 - a fixture
from tests.test_gui_start_browser import browser  # noqa: E402, F401 - a fixture

DATA = Path(__file__).parent / "data"
CUCR = DATA / "seqrefine_cucr2o4"


def _open(page, pattern):
    page.get_by_role("button", name="New project").first.click()
    dialog = page.locator(".dialog")
    _pick(page, dialog.locator("label.slot").click, pattern)
    return dialog


def _add(page, dialog, cif) -> None:
    dialog.get_by_role("button", name="Add phase").click()
    _pick(page, dialog.get_by_role("menuitem", name="From a CIF…").click, cif)


def _names(dialog):
    return dialog.get_by_role("textbox", name="Phase name")


def _instrument(page, dialog, path) -> None:
    part = _part(dialog, "Instrument")
    if not part.get_by_text("Load an instrument profile…").is_visible():
        part.get_by_role("button", name="Change…").click()
    _pick(page, part.get_by_text("Load an instrument profile…").click, path)


def test_two_cifs_have_two_names_and_a_typed_one_reaches_the_project(
        window, tmp_path):  # noqa: F811
    page = window
    dialog = _open(page, CUCR / "OH_00.fxye")
    for cif in ("CuCr2O4.cif", "CuO.cif", "CuO.cif"):
        _add(page, dialog, CUCR / cif)
        expect(dialog.get_by_text("Reading…")).to_have_count(0)
    names = _names(dialog)
    expect(names).to_have_count(3)
    given = [names.nth(i).input_value() for i in range(3)]
    assert len(set(given)) == 3 and given[2] == f"{given[1]} 2"

    # a repeat is said beside its box, and Create waits for it
    create = dialog.get_by_role("button", name="Create project")
    names.nth(2).fill(given[1])
    said = _part(dialog, "Phases").get_by_text(f"Another phase is named {given[1]}.")
    expect(said).to_be_visible()
    expect(create).to_be_disabled()
    names.nth(2).fill("Tenorite")
    expect(said).to_have_count(0)
    _create(page, dialog, tmp_path)
    for name in (given[0], given[1], "Tenorite"):
        expect(page.get_by_role("button", name=f"{name} actions", exact=True)).to_be_visible()


def test_a_gsas_file_is_the_instrument_in_new_project(window, tmp_path):  # noqa: F811
    page = window
    dialog = _open(page, CUCR / "OH_00.fxye")
    _add(page, dialog, CUCR / "CuO.cif")
    _instrument(page, dialog, CUCR / "OH_00.prm")
    part = _part(dialog, "Instrument")
    expect(part.get_by_text("Geometry not stated, λ 0.41326 Å")).to_be_visible()
    expect(part.get_by_text("OH_00.prm states no geometry. Choose it here.")).to_be_visible()
    create = dialog.get_by_role("button", name="Create project")
    part.get_by_role("combobox").first.select_option("bragg_brentano")
    expect(create).to_be_disabled()
    expect(dialog.get_by_text("Bragg-Brentano needs a radius.")).to_be_visible()
    part.get_by_role("combobox").first.select_option("debye_scherrer")
    expect(part.get_by_text("Debye-Scherrer, λ 0.41326 Å")).to_be_visible()
    _create(page, dialog, tmp_path)
    page.get_by_role("button", name="Instrument actions").click()
    page.get_by_role("menuitem").first.click()
    expect(page.get_by_text("states no geometry")).to_have_count(0)


def test_a_gsas_file_replaces_the_instrument_of_an_open_project(
        window, files, tmp_path):  # noqa: F811
    page = window
    dialog = _open(page, files / "up.xye")
    _add(page, dialog, files / "whole.cif")
    _create(page, dialog, tmp_path)
    page.get_by_role("button", name="Instrument actions").click()
    page.get_by_role("menuitem").first.click()
    load = page.get_by_text("Load an instrument profile…")

    # a file that is not one: the sentence, and the reader's words under it
    _pick(page, load.click, files / "up.xye")
    alert = page.get_by_role("alert").filter(has_text="is not an instrument file")
    expect(alert).to_contain_text(
        "up.xye is not an instrument file. Choose a rietx .json, or a GSAS .prm or .instprm.")
    words = alert.get_by_text("JSONDecodeError")
    expect(words).to_be_hidden()
    alert.get_by_text("Details").click()
    expect(words).to_be_visible()

    _pick(page, load.click, CUCR / "OH_00.prm")
    expect(page.get_by_text("Loaded OH_00.prm")).to_be_visible()
    expect(alert).to_have_count(0)
    expect(page.get_by_text("The file states no geometry. Choose it here.")).to_be_visible()
    assert any(value.startswith("0.413263") for value in page.locator("input").evaluate_all(
        "all => all.map((x) => x.value)"))


@pytest.mark.parametrize("row, name, says", [
    ("Pattern", "OH_00.prm", "is an instrument file, not a pattern. Load it under Instrument."),
    ("Phases", "OH_00.prm", "is an instrument file, not a CIF. Load it under Instrument."),
    ("Instrument", "CuO.cif", "is not an instrument file."),
])
def test_a_refused_file_is_said_in_the_row_it_was_chosen_in(
        window, files, row, name, says):  # noqa: F811
    page = window
    dialog = _open(page, files / "up.xye")
    dialog.locator(".spark").wait_for()
    part = _part(dialog, row)
    if row == "Phases":
        _add(page, dialog, CUCR / name)
    elif row == "Instrument":
        _instrument(page, dialog, CUCR / name)
    else:
        _pick(page, part.get_by_text("Replace…").click, CUCR / name)
    alert = part.get_by_role("alert")
    expect(alert).to_contain_text(f"{name} {says}")
    fold = alert.locator("details p")
    expect(fold).to_be_hidden()
    alert.get_by_text("Details").click()
    expect(fold).to_be_visible()
    expect(fold).to_have_text(re.compile(r"\w+Error|Read as"))
    # the row is told once, and the file chosen before stays
    expect(dialog.get_by_role("alert")).to_have_count(1)


def test_an_empty_file_says_it_is_empty(window, tmp_path):  # noqa: F811
    page = window
    (tmp_path / "empty.xy").write_bytes(b"")
    dialog = _open(page, tmp_path / "empty.xy")
    alert = dialog.get_by_role("alert")
    expect(alert).to_have_text("empty.xy is empty. Export it again.")
    # no reader spoke, so there is nothing to unfold
    expect(alert.locator("details")).to_have_count(0)
    # and choosing a good one clears it
    _pick(page, dialog.locator("label.slot").click, CUCR / "OH_00.fxye")
    dialog.locator(".spark").wait_for()
    expect(alert).to_have_count(0)
