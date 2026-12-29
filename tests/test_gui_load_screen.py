"""The files a new project is made of, as the GUI's routes read them (WP-2432).

The maintainer's three notes of 2026-12-28: two CIFs of one data block name
became two phases of one name, a GSAS ``.prm`` was refused as an instrument
file, and a refusal was the reader's exception behind a prefix. The window's
half, driven with real clicks, is ``test_gui_load_screen_browser.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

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
