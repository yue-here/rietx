"""The files a new project is made of, as the GUI's routes read them (WP-2432).

The maintainer's three notes of 2026-12-28: two CIFs of one data block name
became two phases of one name, a GSAS ``.prm`` was refused as an instrument
file, and a refusal was the reader's exception behind a prefix. The window's
half, driven with real clicks, is ``test_gui_load_screen_browser.py``.
"""

from __future__ import annotations

import gzip
from pathlib import Path

import pytest

import rietx as rx
from rietx.gui import GuiSession
from tests.test_gui_server import Client, _start, pattern_file  # noqa: F401 - a fixture

DATA = Path(__file__).parent / "data"
CUCR = DATA / "seqrefine_cucr2o4"
LAB = {"preset": "bragg_brentano", "radiation": "CuKa"}

#: a cell and one atom, the least a CIF needs to be read as a structure
SITE = """_symmetry_space_group_name_H-M 'F m -3 m'
_cell_length_a 4.2
_cell_length_b 4.2
_cell_length_c 4.2
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
Cu1 Cu 0 0 0
"""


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
    """``None`` is a file with no name of its own, whose phase keeps its data
    block's name."""
    path = tmp_path / "x.cif"
    path.write_text(f"data_2p10h\n{items}\n{SITE}", encoding="utf-8")
    assert rx.Structure.from_cif(path).phases[0].name == (name or "2p10h")
    # a name the caller gives is kept over the file's
    assert rx.Structure.from_cif(path, phase_name="mine").phases[0].name == "mine"


def test_python_names_a_phase_as_the_window_does():
    """The maintainer, 2026-12-29: "Phase names use A.", option A of WP-2432.
    Both files are ``data_2p10h``, and two phases of one name lose one phase's
    tick marks."""
    phases = [p for file in ("CuCr2O4.cif", "CuO.cif")
              for p in rx.Structure.from_cif(CUCR / file).phases]
    assert [p.name for p in phases] == ["CuCr2O4", "CuO"]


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


# ---------------------------------------------------------------- refusals
def _cut(name: str, share: float = 0.5) -> bytes:
    raw = (CUCR / name).read_bytes()
    return raw[:int(len(raw) * share)]


def _half(name: str) -> bytes:
    raw = (DATA / name).read_bytes()
    return raw[:len(raw) // 2]


PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4
CELL = "".join(f"_cell_{item} {value}\n" for item, value in (
    ("length_a", 5), ("length_b", 5), ("length_c", 5),
    ("angle_alpha", 90), ("angle_beta", 90), ("angle_gamma", 90)))
SITES = ("loop_\n_atom_site_label\n_atom_site_fract_x\n_atom_site_fract_y\n"
         "_atom_site_fract_z\nCu1 0 0 0\n")
PMMM = "_symmetry_space_group_name_H-M 'P m m m'\n"
PROFILE = "loop_\n_pd_meas_2theta_scan\n_pd_meas_counts_total\n10.0 5\n10.1 6\n"
SCAN = "Choose the data file from your diffractometer."
INSTRUMENT = "Choose a rietx .json, or a GSAS .prm or .instprm."

#: (kind, name, bytes, the sentence after the name). The words are the
#: maintainer's to approve as a batch (WP-2432).
REFUSED = [
    ("pattern", "OH_00.prm", OH.read_bytes(),
     "is an instrument file, not a pattern. Load it under Instrument."),
    ("pattern", "bnl.instprm", (DATA / "gsas2_bnl.instprm").read_bytes(),
     "is an instrument file, not a pattern. Load it under Instrument."),
    ("pattern", "CuO.cif", (CUCR / "CuO.cif").read_bytes(),
     "has no measured pattern. Add it under Phases."),
    ("pattern", "words.cif", b"data_x\n_audit_creation_method hand\n",
     f"has no measured pattern. {SCAN}"),
    ("pattern", "plot.png", PNG, f"is not a pattern file. {SCAN}"),
    ("pattern", "paper.pdf", b"%PDF-1.4\n%\xe2\xe3\n1 0 obj", f"is not a pattern file. {SCAN}"),
    ("pattern", "data.xlsx", b"PK\x03\x04" + bytes(range(256)) * 4,
     f"is not a pattern file. {SCAN}"),
    ("pattern", "scans.zip", b"PK\x03\x04" + bytes(range(256)) * 4,
     "could not be read. Unzip it and choose one data file."),
    ("pattern", "notes.csv", b"sample;value\nabc;1,2\n", f"is not a pattern file. {SCAN}"),
    ("pattern", "my.json", b'{"a":1}', f"is not a pattern file. {SCAN}"),
    ("pattern", "empty.xy", b"", "is empty. Export it again."),
    ("pattern", "blank.xy", b"\n\n", "is empty. Export it again."),
    ("pattern", "one.xy", b"10 100\n", "has one data point. Choose a file with the whole scan."),
    ("pattern", "quartz.dif", b"Q\n D-SPACING INTENSITY H K L\n 4.2 16.0 1 0 0\n"
     b" 3.3 100.0 1 0 1\n 2.4 9.0 1 1 0\n",
     "is a peak list, not a pattern. Choose the measured scan."),
    ("pattern", "ni.gr", b"#L r($\\AA$) G($\\AA^{-2}$)\n0.1 0.2\n0.2 0.3\n0.3 0.4\n",
     "is total-scattering data, not a pattern. Choose the measured scan."),
    ("pattern", "d8.raw", b"RAW4.00\x00" + bytes(range(256)) * 8,
     "could not be read. Copy it again, or see Details."),
    # a scan cut short in copying is still the file from the diffractometer
    ("pattern", "half.brml", _half("bruker_absorber.brml"),
     "could not be read. Copy it again, or see Details."),
    ("pattern", "half.rasx", _half("rigaku_powder.rasx"),
     "could not be read. Copy it again, or see Details."),
    # never "export it as text": an .xy states no axis and is read as 2θ
    ("pattern", "q.chi", b"scan\nq (1/A)\nIntensity\n 3\n 1.0 5\n 1.1 6\n 1.2 7\n",
     "is not a 2θ scan. Choose the powder scan."),
    ("pattern", "quoted.csv", b'"10.00","100"\n"10.02","120"\n"10.04","130"\n',
     "has quotes around its numbers. Export it without quotes."),
    ("pattern", "wide.xy", "10.00 100\n10.02 120\n10.04 130\n".encode("utf-16-le"),
     "is saved as UTF-16 text. Save it as UTF-8 and try again."),
    ("pattern", "pg3.xye", b"' The X-axis unit is: Time-of-flight\n"
     + b"".join(b"%d.0 %d 0.5\n" % (7000 + 3 * i, 1 + i) for i in range(50)),
     "is a time-of-flight pattern. Fit it from Python."),
    ("cif", "OH_00.xy", b"10.0 100\n10.1 120\n10.2 130\n",
     "is not a CIF. Choose a CIF with atom positions."),
    ("cif", "plot.png", PNG, "is not a CIF. Choose a CIF with atom positions."),
    ("cif", "OH_00.prm", OH.read_bytes(),
     "is an instrument file, not a CIF. Load it under Instrument."),
    ("cif", "noatoms.cif", f"data_x\n{CELL}{PMMM}".encode(),
     "has no atoms. Choose a CIF with atom positions."),
    ("cif", "scan.cif", f"data_x\n{CELL}{PMMM}{PROFILE}".encode(),
     "has a measured pattern and no atoms. Load it under Pattern."),
    ("cif", "nocell.cif", f"data_x\n{SITES}".encode(),
     "has no unit cell. Choose a complete CIF."),
    ("cif", "badcell.cif", f"data_x\n{CELL.replace('length_a 5', 'length_a 0')}{PMMM}{SITES}".encode(),
     "has an unusable unit cell. Details says what to correct."),
    ("cif", "two.cif", f"data_x\n{CELL}{PMMM}{SITES}data_y\n{CELL}{PMMM}{SITES}".encode(),
     "holds 2 structures. Save each one as its own CIF."),
    ("cif", "badsite.cif", f"data_x\n{CELL}{PMMM}{SITES.replace('Cu1 0', 'Cu1 ?')}".encode(),
     "could not be read as a structure. Details says what to correct."),
    # the name says cell, and the cell is sound
    ("cif", "super_cell_2.cif", f"data_x\n{CELL}{PMMM}{SITES.replace('Cu1 0', 'Cu1 ?')}".encode(),
     "could not be read as a structure. Details says what to correct."),
    ("cif", "half.cif.gz", gzip.compress((CUCR / "CuO.cif").read_bytes())[:200],
     "could not be read. Unzip it and choose the CIF."),
    ("cif", "empty.cif", b"", "is empty. Download it again."),
    ("cif", "blank.cif", b"\n", "is empty. Download it again."),
    ("cif", "trunc.cif", _cut("CuO.cif"), "could not be read as a CIF. Download it again."),
    ("instrument", "data.xy", b"10.0 100\n10.1 120\n", f"is not an instrument file. {INSTRUMENT}"),
    ("instrument", "my.json", b'{"a":1}', f"is not an instrument file. {INSTRUMENT}"),
    ("instrument", "CuO.cif", (CUCR / "CuO.cif").read_bytes(),
     f"is not an instrument file. {INSTRUMENT}"),
    ("instrument", "plot.png", PNG, f"is not an instrument file. {INSTRUMENT}"),
    ("instrument", "empty.prm", b"", "is empty. Download it again."),
    ("instrument", "bnl.instprm", (DATA / "gsas2_bnl.instprm").read_bytes(),
     "is a GSAS-II instrument file with a setting rietx does not read. "
     "Type the instrument's values instead."),
    ("instrument", "INST_XRY.PRM", (DATA / "INST_XRY.PRM").read_bytes(),
     "is a GSAS instrument file with a setting rietx does not read. "
     "Type the instrument's values instead."),
    ("instrument", "pg3.instprm", b"#GSAS-II instrument parameter file\nType:PNT\n"
     b"difC:22583.9\n2-theta:90.0\n",
     "describes a time-of-flight instrument. Choose one with a fixed wavelength."),
    ("instrument", "cal.json", b'{"instrument_profile": "1"}',
     "is a rietx instrument file that could not be read. Save it again from rietx."),
]


@pytest.mark.parametrize("kind, name, data, says", REFUSED,
                         ids=[f"{k}-{n}" for k, n, _, _ in REFUSED])
def test_a_file_that_does_not_load_says_what_it_is_and_what_to_do(
        served, kind, name, data, says):
    _, client = served
    status, payload = client.upload(kind, data, filename=name)
    assert status == 400, payload
    error = payload["error"]
    assert error["message"] == f"{name} {says}"
    # the reader's words are kept, and only a file of no bytes has none
    assert bool(error["details"]) == bool(data), error
    for detail in error["details"]:
        assert detail["said"] and "rietx-upload" not in detail["said"]


def test_the_readers_words_travel_whole(served):
    """The Python exception keeps its text, and Details is that text."""
    from rietx.crystallography.cif import structure_from_cif

    _, client = served
    raw = f"data_x\n{CELL}{PMMM}".encode()
    said = client.upload("cif", raw, filename="noatoms.cif")[1]["error"]["details"][0]["said"]
    assert said.startswith("ValueError: no atom sites found in noatoms.cif.")
    assert "lebail_scaffold(" in said
    path = Path(served[0].uploads.root) / "noatoms.cif"
    path.write_bytes(raw)
    with pytest.raises(ValueError) as exc:
        structure_from_cif(path)
    assert said == f"ValueError: {str(exc.value).replace(str(path), 'noatoms.cif')}"


def test_a_setting_that_reads_nothing_says_to_change_it(served):
    _, client = served
    raw = (DATA / "rigaku_multiscan.ras").read_bytes()
    token = client.upload("pattern", raw, filename="two.ras")[1]["upload"]
    status, payload = client.upload("pattern", token=token, scan="7")
    assert status == 400
    assert payload["error"]["message"] == (
        "two.ras cannot be read with this setting. Change it and try again.")
    assert payload["error"]["details"][0]["said"]
