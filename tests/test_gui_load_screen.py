"""The files a new project is made of, as the GUI's routes read them (WP-2432).

The maintainer's three notes of 2026-12-28: two CIFs of one data block name
became two phases of one name, a GSAS ``.prm`` was refused as an instrument
file, and a refusal was the reader's exception behind a prefix. The window's
half, driven with real clicks, is ``test_gui_load_screen_browser.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.gui.imports import file_phase_name
from tests.test_gui_server import Client, _start, pattern_file  # noqa: F401 - a fixture

DATA = Path(__file__).parent / "data"
CUCR = DATA / "seqrefine_cucr2o4"
LAB = {"preset": "bragg_brentano", "radiation": "CuKa"}


@pytest.fixture
def served(tmp_path):
    session = GuiSession(state_dir=tmp_path / "state")
    httpd = _start(session)
    try:
        yield session, Client(httpd.server_address[1], httpd.key.value)
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def _staged(client, kind: str, path: Path) -> dict:
    status, payload = client.upload(kind, path.read_bytes(), filename=path.name)
    assert status == 200, payload
    return payload


def _create(client, root: Path, pattern: Path, structure, instrument=LAB) -> dict:
    status, payload = client.post("/api/project/new", {
        "path": str(root), "pattern": str(pattern),
        "structure": structure, "instrument": instrument})
    assert status == 200, payload
    return payload


# ---------------------------------------------------------------- names
def test_two_cifs_of_one_block_name_are_two_phases(served, tmp_path, pattern_file):  # noqa: F811
    """Both files are ``data_2p10h``, and each states its own ``_pd_phase_name``."""
    session, client = served
    files = [_staged(client, "cif", CUCR / name) for name in ("CuCr2O4.cif", "CuO.cif")]
    assert [f["phases"][0]["name"] for f in files] == ["CuCr2O4", "CuO"]

    # New project, with no name sent
    _create(client, tmp_path / "two.rex", pattern_file, [{"upload": f["upload"]} for f in files])
    names = [p.name for p in session.project.refinement.structure.phases]
    assert names == ["CuCr2O4", "CuO"]

    # and the project's own Replace from CIF
    for file, name in zip(files, names):
        status, payload = client.patch("/api/structure", {"structure": {"upload": file["upload"]}})
        assert status == 200, payload
        assert [p["name"] for p in payload["structure"]["phases"]] == [name]


def test_a_typed_name_reaches_the_project(served, tmp_path, pattern_file):  # noqa: F811
    session, client = served
    cif = _staged(client, "cif", CUCR / "CuO.cif")["upload"]
    _create(client, tmp_path / "typed.rex", pattern_file,
            [{"upload": cif, "phase_name": " Tenorite "},
             {"upload": cif, "phase_name": " "}])
    assert [p.name for p in session.project.refinement.structure.phases] == ["Tenorite", "CuO"]


@pytest.mark.parametrize("items, name", [
    ("_pd_phase_name CuO\n_chemical_name_mineral Tenorite", "CuO"),
    ("_pd_phase_name ?\n_chemical_name_mineral Tenorite", "Tenorite"),
    ("_chemical_name_systematic\n;\n copper(II)\n oxide\n;", "copper(II) oxide"),
    # SHELXL's own empty template, and a dash some programs write for nothing
    ("_chemical_name_systematic\n;\n ?\n;\n_chemical_name_common -", None),
    ("_pd_phase.name 'Cu O'", "Cu O"),
    # several phases' names are no one phase's name
    ("loop_\n_pd_phase_name\nCuO\nCu2O", None),
    ("_chemical_formula_sum 'Cu O'", None),
])
def test_the_name_a_cif_gives_its_phase(tmp_path, items, name):
    path = tmp_path / "x.cif"
    path.write_text(f"data_2p10h\n{items}\n", encoding="utf-8")
    assert file_phase_name(path) == name


def test_python_still_names_a_phase_after_its_data_block():
    """What ``structure_from_cif`` does by default is the maintainer's to
    change: the window alone reads the file's own name."""
    from rietx.crystallography.cif import structure_from_cif

    assert structure_from_cif(CUCR / "CuO.cif").phases[0].name == "2p10h"


# ---------------------------------------------------------- instrument files
OH = CUCR / "OH_00.prm"


@pytest.mark.parametrize("path, sent_as, reader, wavelength", [
    (OH, "OH_00.prm", "read_gsas_prm", 0.413263),
    # told apart by content: the name a person saved it under decides nothing
    (OH, "beamline.txt", "read_gsas_prm", 0.413263),
    (DATA / "11bm_gsas.prm", "11bm_gsas.prm", "read_gsas_prm", 0.413909),
    (DATA / "gsas2_hb2a.instprm", "hb2a.json", "read_gsas2_instprm", 2.40627),
])
def test_an_instrument_file_is_read_by_what_it_holds(served, path, sent_as, reader, wavelength):
    _, client = served
    status, payload = client.upload("instrument", path.read_bytes(), filename=sent_as)
    assert status == 200, payload
    assert payload["reader"] == f"rx.{reader}"
    assert getattr(rx, reader)
    assert payload["summary"]["wavelengths"][0] == pytest.approx(wavelength, abs=1e-5)
    # what the reader left out travels as a pattern's notes do
    assert payload["diagnostics"], payload
    # and neither format states a geometry: the window says so and asks
    assert payload["summary"]["geometry"] == "unstated"


def test_a_gsas_file_makes_a_project_and_replaces_its_instrument(served, tmp_path, pattern_file):  # noqa: F811
    session, client = served
    cif = {"upload": _staged(client, "cif", CUCR / "CuO.cif")["upload"]}
    token = _staged(client, "instrument", OH)["upload"]

    def made(name: str, **spec):
        _create(client, tmp_path / f"{name}.rex", pattern_file, cif, {"upload": token, **spec})
        return session.project.refinement.instrument

    kept = made("unstated")
    assert kept.source.lines[0].wavelength.value == pytest.approx(0.413263)
    assert kept.geometry.kind == "unstated"

    # the geometry a person chose, over everything the file did state
    chosen = made("capillary", geometry="debye_scherrer")
    assert chosen.geometry.kind == "debye_scherrer"
    assert chosen.geometry.axial_sl.value == kept.geometry.axial_sl.value > 0.0
    assert chosen.geometry.axial_sl.vary is False
    plate = made("plate", geometry="bragg_brentano", goniometer_radius_mm=240.0)
    assert (plate.geometry.kind, plate.geometry.goniometer_radius_mm) == ("bragg_brentano", 240.0)

    # the Instrument panel's picker
    _create(client, tmp_path / "lab.rex", pattern_file, cif)
    assert session.project.refinement.instrument.source.lines[0].wavelength.value > 1.5
    status, payload = client.patch("/api/instrument", {"instrument": {"upload": token}})
    assert status == 200, payload
    line = session.project.refinement.instrument.source.lines[0]
    assert line.wavelength.value == pytest.approx(0.413263)
