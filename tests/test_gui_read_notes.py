"""What reading a CIF, an instrument file or a series' files changed reaches the page.

The CIF reader fills a missing cell length, sets an angle to its symmetry value
and rewrites a species symbol, and says each (WP-1933). The window dropped all
of it. The maintainer, 2026-12-23: say it where the file is chosen, and keep it
in Report with the status bar's count. The preview carries the first, the step
that read the file the second, so it outlives a reopen and an undo takes it
away. The clicks are ``test_gui_read_notes_browser.py``.
"""

from __future__ import annotations

import json

import pytest

import rietx as rx
from rietx.history.tree import (
    INSTRUMENT_FILE_NOTE,
    STRUCTURE_FILE_NOTE,
    RefinementTree,
    model_read_from,
)
from rietx.schemas.common import Diagnostic
from rietx.schemas.structure import lebail_scaffold
from tests.test_cif_unread_species import cif as labelled
from tests.test_gui_server import blank, pattern_file, state_dir  # noqa: F401 - fixtures
from tests.test_project import _BARE

_SITES = """loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
_atom_site_B_iso_or_equiv
"""


def _cif(name: str, group: str, cell: dict, sites: str) -> str:
    items = "".join(f"_cell_{k} {v}\n" for k, v in cell.items())
    return (f"data_{name}\n_chemical_name_mineral '{name}'\n"
            f"_symmetry_space_group_name_H-M '{group}'\n{items}{_SITES}{sites}")


_ANGLES = {"angle_alpha": 90, "angle_beta": 90, "angle_gamma": 90}
_RUTILE_SITES = "Ti1 Ti4+ 0 0 0 1 0.4\nO1 O2- 0.3053 0.3053 0 1 0.6\n"
#: a = 4.594 and c = 2.959 stated, b left out
RUTILE = _cif("Rutile", "P 42/m n m",
              {"length_a": 4.594, "length_c": 2.959, **_ANGLES}, _RUTILE_SITES)
#: the same file with nothing left out
WHOLE = _cif("Rutile", "P 42/m n m",
             {"length_a": 4.594, "length_b": 4.594, "length_c": 2.959, **_ANGLES},
             _RUTILE_SITES)
#: three notes at once: β, and two species symbols
ZIRCON = _cif("Zircon", "I 41/a m d :2",
               {"length_a": 6.607, "length_b": 6.607, "length_c": 5.982,
                **_ANGLES, "angle_beta": 90.03},
               "Zr1 Zr+4 0 0.75 0.125 1 0.4\nO1 O-2 0 0.066 0.195 1 0.6\n"
               "Si1 Si4+ 0 0.25 0.375 1 0.4\n")
FILLED = "CIF_CELL_FILLED_FROM_SYMMETRY"
ANGLE = "CIF_CELL_ANGLE_CORRECTED"
SPECIES = "CIF_SPECIES_NORMALISED"


def old_profile(path) -> None:
    """An instrument file from before the declared ranges: its V has none."""
    rx.save_instrument_profile(rx.Instrument.bragg_brentano(radiation="CuKa"), path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc.pop("schema_version")
    doc["instrument"]["profile"]["v"].update(_BARE)
    path.write_text(json.dumps(doc), encoding="utf-8")


def _staged(client, kind: str, text: str, filename: str) -> dict:
    status, preview = client.upload(kind, text.encode(), filename=filename)
    assert status == 200, preview
    return preview


def _new(client, tmp_path, pattern_file, structure, instrument=None) -> dict:  # noqa: F811
    status, doc = client.post("/api/project/new", {
        "path": str(tmp_path / "p.rex"), "pattern": str(pattern_file),
        "structure": structure,
        "instrument": instrument or {"preset": "bragg_brentano", "radiation": "CuKa"}})
    assert status == 200, doc
    return doc


def _said(doc) -> list[tuple[str, list[str]]]:
    return [(d["code"], d["where"]) for d in doc["file_diagnostics"]]


def test_the_preview_says_what_the_reader_changed(blank):  # noqa: F811
    session, client = blank
    [note] = _staged(client, "cif", RUTILE, "rutile.cif")["diagnostics"]
    assert (note["code"], note["level"], note["where"]) == (
        FILLED, "warning", ["phases.0.cell.b"])
    # the file by the name the person knows, never the staging path
    assert note["message"].startswith("rutile.cif ")
    assert _staged(client, "cif", WHOLE, "whole.cif")["diagnostics"] == []
    several = _staged(client, "cif", ZIRCON, "zircon.cif")["diagnostics"]
    assert [d["code"] for d in several] == [ANGLE, SPECIES, SPECIES]


def test_two_symbols_that_contradict_are_refused_where_the_file_is_chosen(
        blank, tmp_path, pattern_file):  # noqa: F811
    """The reader's own sentence reaches the page, on both routes that read a CIF
    (issue #2548)."""
    session, client = blank
    text = WHOLE.replace("_symmetry_space", "_space_group_name_H-M_alt 'P n n m'\n_symmetry_space")
    want = ("_space_group_name_H-M_alt 'P n n m' and _symmetry_space_group_name_H-M "
            "'P 42/m n m' name different space groups or settings")
    status, preview = client.upload("cif", text.encode(), filename="two.cif")
    assert 400 <= status < 500 and want in json.dumps(preview), preview
    path = tmp_path / "two.cif"
    path.write_text(text, encoding="utf-8")
    status, doc = client.post("/api/project/new", {
        "path": str(tmp_path / "p.rex"), "pattern": str(pattern_file),
        "structure": {"cif": str(path)},
        "instrument": {"preset": "bragg_brentano", "radiation": "CuKa"}})
    assert 400 <= status < 500 and want in json.dumps(doc), doc


def test_a_new_projects_cif_keeps_its_notes_through_a_reopen(
        blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    upload = _staged(client, "cif", RUTILE, "rutile.cif")["upload"]
    doc = _new(client, tmp_path, pattern_file, {"upload": upload})
    assert _said(doc) == [(FILLED, ["phases.0.cell.b"])]
    # stamped as every other row Report folds (WP-2037)
    assert {"full", "warning_under"} <= doc["file_diagnostics"][0].keys()
    assert doc["data_diagnostics"] == [] == doc["history_diagnostics"]
    status, again = client.post("/api/project/open", {"path": str(tmp_path / "p.rex")})
    assert status == 200 and again["file_diagnostics"] == doc["file_diagnostics"]


def test_a_file_that_needed_no_change_says_nothing(blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    upload = _staged(client, "cif", WHOLE, "whole.cif")["upload"]
    assert _said(_new(client, tmp_path, pattern_file, {"upload": upload})) == []


def test_two_files_each_name_their_own_phase(blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    forms = [{"upload": _staged(client, "cif", text, f"{n}.cif")["upload"]}
             for n, text in (("whole", WHOLE), ("zircon", ZIRCON))]
    doc = _new(client, tmp_path, pattern_file, forms)
    assert _said(doc) == [(ANGLE, ["phases.1.cell.beta"]),
                          (SPECIES, ["phases.1.atoms.Zr1.species"]),
                          (SPECIES, ["phases.1.atoms.O1.species"])]
    # the first phase taken out: the rows follow the phase they are about
    structure = client.get("/api/structure")[1]["structure"]
    structure["phases"] = structure["phases"][1:]
    assert client.patch("/api/structure", {"structure": structure})[0] == 200
    now = client.get("/api/project")[1]
    assert _said(now)[0] == (ANGLE, ["phases.0.cell.beta"]) and len(_said(now)) == 3


def test_an_element_the_reader_doubts_is_said_and_an_unread_one_refuses(
        blank, tmp_path, pattern_file):  # noqa: F811
    """A label that names a wrong element, and one that names none (issue #752)."""
    session, client = blank

    def stage(*labels):
        text = labelled(labels, formula="H2 Cu O")
        return _staged(client, "cif", text, f"{labels[0]}.cif")

    water, ho = stage("Ow1", "Cu1"), stage("Ho1", "Cu1")
    assert [(d["code"], d["where"]) for d in water["diagnostics"] if d["level"] == "warning"] \
        == [("CIF_SPECIES_UNREAD", ["phases.0.atoms.Ow1.species"])]
    # the page draws no pattern from it, so the project is not made
    status, doc = client.post("/api/project/new", {
        "path": str(tmp_path / "w.rex"), "pattern": str(pattern_file),
        "structure": {"upload": water["upload"]},
        "instrument": {"preset": "bragg_brentano", "radiation": "CuKa"}})
    assert status == 400 and "Ow1" in json.dumps(doc), doc
    whole = _staged(client, "cif", WHOLE, "whole.cif")
    doc = _new(client, tmp_path, pattern_file,
               [{"upload": whole["upload"]}, {"upload": ho["upload"]}])
    [said] = [d for d in doc["file_diagnostics"] if d["level"] == "warning"]
    assert (said["code"], said["where"]) == (
        "CIF_SPECIES_NOT_IN_FORMULA", ["phases.1.atoms.Ho1.species"])
    # the second file's phase, in the assignment as in the path
    assert "structure.phases[1].atoms[0].species" in said["suggestion"]


def test_a_cif_read_into_an_open_project_undoes_with_its_notes(
        blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    bare = _new(client, tmp_path, pattern_file, None)
    assert _said(bare) == []

    def read(text, name):
        upload = _staged(client, "cif", text, name)["upload"]
        status, got = client.patch("/api/structure", {"structure": {"upload": upload},
                                                      "label": f"structure from {name}"})
        assert status == 200, got
        return _said(client.get("/api/project")[1])

    assert read(RUTILE, "rutile.cif") == [(FILLED, ["phases.0.cell.b"])]
    first = client.get("/api/project")[1]["head"]
    # a second file replaces the first one's list, a clean one with nothing
    assert [c for c, _ in read(ZIRCON, "zircon.cif")] == [ANGLE, SPECIES, SPECIES]
    assert read(WHOLE, "whole.cif") == []

    def checkout(node):
        assert client.post("/api/history/checkout", {"node_id": node})[0] == 200
        return _said(client.get("/api/project")[1])

    assert checkout(first) == [(FILLED, ["phases.0.cell.b"])]
    assert checkout(bare["head"]) == []


def test_an_instrument_files_notes_go_the_same_way(blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    old_profile(tmp_path / "cal.json")
    text = (tmp_path / "cal.json").read_text(encoding="utf-8")
    preview = _staged(client, "instrument", text, "cal.json")
    [note] = preview["diagnostics"]
    assert (note["code"], note["where"]) == (
        "DECLARED_RANGE_RESTORED", ["instrument.profile.v"])
    assert "the profile cal.json" in note["message"]

    mine = ("DECLARED_RANGE_RESTORED", ["instrument.profile.v"])
    cif = _staged(client, "cif", RUTILE, "rutile.cif")["upload"]
    doc = _new(client, tmp_path, pattern_file, {"upload": cif},
               {"upload": preview["upload"]})
    assert sorted(_said(doc)) == [(FILLED, ["phases.0.cell.b"]), mine]
    # a clean CIF takes the CIF's row and leaves the instrument's
    whole = _staged(client, "cif", WHOLE, "whole.cif")["upload"]
    assert client.patch("/api/structure", {"structure": {"upload": whole}})[0] == 200
    assert _said(client.get("/api/project")[1]) == [mine]
    # and a profile this release wrote takes the instrument's
    rx.save_instrument_profile(rx.Instrument.bragg_brentano(radiation="CuKa"), tmp_path / "new.json")
    fresh = _staged(client, "instrument",
                    (tmp_path / "new.json").read_text(encoding="utf-8"), "new.json")
    assert fresh["diagnostics"] == []
    assert client.patch("/api/instrument",
                        {"instrument": {"upload": fresh["upload"]}})[0] == 200
    assert _said(client.get("/api/project")[1]) == []
    # as does a preset, which replaces the whole instrument from no file
    assert client.patch("/api/instrument",
                        {"instrument": {"upload": preview["upload"]}})[0] == 200
    assert _said(client.get("/api/project")[1]) == [mine]
    assert client.patch("/api/instrument", {"instrument": {
        "preset": "bragg_brentano", "radiation": "CuKa"}})[0] == 200
    assert _said(client.get("/api/project")[1]) == []


def test_a_row_follows_its_atom(blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    upload = _staged(client, "cif", ZIRCON, "zircon.cif")["upload"]
    _new(client, tmp_path, pattern_file, {"upload": upload})
    structure = client.get("/api/structure")[1]["structure"]
    # Zr1 taken out: its row goes, and O1's follows O1 to index 0
    del structure["phases"][0]["atoms"][0]
    assert client.patch("/api/structure", {"structure": structure})[0] == 200
    assert _said(client.get("/api/project")[1]) == [
        (ANGLE, ["phases.0.cell.beta"]), (SPECIES, ["phases.0.atoms.O1.species"])]


def test_a_phase_never_takes_its_namesakes_notes(blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    forms = [{"upload": _staged(client, "cif", text, f"{n}.cif")["upload"]}
             for n, text in (("rutile", RUTILE), ("whole", WHOLE))]
    doc = _new(client, tmp_path, pattern_file, forms)
    assert _said(doc) == [(FILLED, ["phases.0.cell.b"])]
    structure = client.get("/api/structure")[1]["structure"]
    assert [p["name"] for p in structure["phases"]] == ["Rutile", "Rutile"]
    # the phase that lacked b taken out: the other stated its own
    del structure["phases"][0]
    assert client.patch("/api/structure", {"structure": structure})[0] == 200
    assert _said(client.get("/api/project")[1]) == []


def test_an_adopted_cell_takes_the_files_notes_with_the_phase(
        blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    upload = _staged(client, "cif", ZIRCON, "zircon.cif")["upload"]
    doc = _new(client, tmp_path, pattern_file, {"upload": upload})
    ref = session.project.refinement
    # the structure Adopt gives: another name, and one atom that is no site
    ref.edit(structure=lebail_scaffold("P 4/m m m", [4, 4, 3, 90, 90, 90],
                                       name="indexed"))
    assert _said(client.get("/api/project")[1]) == []
    # the Rietveld switch puts the file's structure back, and its notes with it
    ref.edit(structure=ref.history[doc["head"]].state.structure)
    assert _said(client.get("/api/project")[1]) == _said(doc) != []


def test_a_series_member_says_what_its_file_needed(blank, tmp_path, pattern_file):  # noqa: F811
    session, client = blank
    _new(client, tmp_path, pattern_file, {"upload": _staged(
        client, "cif", WHOLE, "whole.cif")["upload"]})
    lines = pattern_file.read_text(encoding="utf-8").splitlines()
    down = "\n".join(reversed(lines)) + "\n"
    tokens = [_staged(client, "pattern", text, name)["upload"] for name, text in (
        ("up.xye", "\n".join(lines) + "\n"), ("down.xye", down))]
    status, doc = client.put("/api/series", {"patterns": [{"upload": t} for t in tokens]})
    assert status == 200, doc
    assert [[d["code"] for d in p["diagnostics"]] for p in doc["patterns"]] == [
        [], ["PATTERN_SCAN_REVERSED"]]
    # a member that was not re-read keeps its list
    status, doc = client.put("/api/series", {"patterns": [
        {"upload": tokens[1], "x": 5.0}, {"upload": tokens[0]}]})
    assert [len(p["diagnostics"]) for p in doc["patterns"]] == [1, 0]


def _note(where: str) -> Diagnostic:
    return Diagnostic(level="warning", code="X", message="x", where=[where])


@pytest.mark.parametrize("names, want", [
    (["a", "b"], "phases.1.cell.b"),       # as read
    (["b"], "phases.0.cell.b"),            # the phase before it removed
    (["a", "titania"], "phases.1.cell.b"),  # renamed where it stood
    (["a"], None),                         # removed
])
def test_a_row_follows_its_phase(names, want):
    from tests.test_refine_synthetic import perturbed_models, synthesize

    phase = perturbed_models()[0].phases[0]

    def of(names):
        return rx.Structure(phases=[phase.model_copy(update={"name": n}, deep=True)
                                    for n in names])

    ref = rx.Refinement(of(["a", "b"]), rx.Instrument.bragg_brentano(radiation="CuKa"),
                        history=RefinementTree.for_data(synthesize()))
    with model_read_from({
            STRUCTURE_FILE_NOTE: ("two.cif", [_note("phases.1.cell.b")]),
            INSTRUMENT_FILE_NOTE: ("i.json", [_note("instrument.profile.v")])}):
        ref.edit(structure=of(["a", "b"]))
    if names != ["a", "b"]:
        ref.edit(structure=of(names))
    got = [d.where for d in ref.history._file_diagnostics()]
    assert got == ([[want]] if want else []) + [["instrument.profile.v"]]
