"""WP-2140 — every atom of a phase has its own label, and every restraint names an atom.

Construction refuses a repeated label and a restraint naming an atom the phase
lacks, for all seven kinds.  A stored history written before either rule opens
anyway, says so, and fits from its head as it always did.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import rietx as rx
from rietx.schemas.structure import (
    AntiBumpRestraint,
    BondRestraint,
    TetherRestraint,
    ValueRestraint,
    label_segment_fault,
    repeated_labels,
)
from tests.test_project import SHORT, _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("unique-labels")


def _phase_dict(**over) -> dict:
    structure, _ = perturbed_models()
    data = structure.phases[0].model_dump(mode="json")
    data.update(over)
    return data


def _relabelled(label: str) -> dict:
    data = _phase_dict()
    data["atoms"][1]["label"] = label
    return data


# ------------------------------------------------------------- construction
def test_repeated_labels_lists_each_repeat_once():
    assert repeated_labels(["O1", "Na1", "O1", "O2", "O1", "Na1"]) == ["Na1", "O1"]
    assert repeated_labels(["O1", "O2"]) == []


def test_a_phase_with_a_repeated_label_is_refused_naming_it():
    first = _phase_dict()["atoms"][0]["label"]
    with pytest.raises(ValueError, match=rf"atom label\(s\) \['{first}'\] more than once"):
        rx.Phase.model_validate(_relabelled(first))


def test_a_relabel_in_place_is_refused_at_the_edit():
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    candidate = ref.structure.model_copy(deep=True)
    # an atom's own assignment validates the atom alone, so nothing refuses here
    candidate.phases[0].atoms[1].label = candidate.phases[0].atoms[0].label
    with pytest.raises(ValueError, match="more than once"):
        ref.edit(structure=candidate)


@pytest.mark.parametrize("restraint", [
    TetherRestraint(atom_i=0, atom_j=7, max_distance=1.0, sigma=0.01),
    AntiBumpRestraint(atom_i=7, atom_j=0, min_distance=2.0, sigma=0.01),
    BondRestraint(atom_i=0, atom_j=7, target=1.0, sigma=0.01),
])
def test_every_pair_restraint_kind_names_an_atom_at_construction(restraint):
    data = _phase_dict(restraints=[restraint.model_dump(mode="json")])
    with pytest.raises(ValueError, match="references atom_j=7|references atom_i=7"):
        rx.Phase.model_validate(data)


def test_a_value_restraint_names_an_atom_at_construction():
    phase = rx.Phase.model_validate(_phase_dict())
    data = phase.model_dump(mode="json")
    data["restraints"] = [ValueRestraint(
        path="phases.0.atoms.7.biso", target=0.5, sigma=0.1).model_dump(mode="json")]
    with pytest.raises(ValueError, match=r"phases\.0\.atoms\.7\.biso"):
        rx.Structure.model_validate({"phases": [data]})


# ----------------------------------------------------------- stored history
@pytest.fixture(scope="module")
def pattern_file(tmp_path_factory):
    return _write_xye(tmp_path_factory.mktemp("data") / "synth.xye", synthesize())


def _project_with_stored(tmp_path: Path, pattern_file: Path, edit) -> Path:
    """A project whose log is rewritten so every node's structure carries ``edit``."""
    structure, ins = perturbed_models()
    project = rx.Project.create(tmp_path / "s.rex", pattern=pattern_file,
                                structure=structure, instrument=ins)
    log = project.path / project.doc.history_file
    lines = []
    for line in log.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec["record"] == "node":
            edit(rec["node"]["state"]["structure"]["phases"][0])
        lines.append(json.dumps(rec))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return project.path


def _repeat_a_label(phase: dict) -> None:
    phase["atoms"][1]["label"] = phase["atoms"][0]["label"]


def _tether_past_the_end(phase: dict) -> None:
    phase["restraints"] = [TetherRestraint(
        atom_i=0, atom_j=len(phase["atoms"]), max_distance=1.0, sigma=0.01,
    ).model_dump(mode="json")]


def _dot_in_a_label(phase: dict) -> None:
    phase["atoms"][1]["label"] = "O1.a"


def _brackets_in_a_label(phase: dict) -> None:
    phase["atoms"][1]["label"] = "O(1)"


@pytest.mark.parametrize("edit, said", [
    (_repeat_a_label, "more than once"),
    (_dot_in_a_label, "segment of a parameter path"),
    (_brackets_in_a_label, "segment of a parameter path"),
    (_tether_past_the_end, "references atom_j="),
])
def test_a_stored_history_breaking_the_rule_opens_with_a_warning(
        tmp_path, pattern_file, edit, said):
    path = _project_with_stored(tmp_path, pattern_file, edit)
    notes: list = []
    tree = rx.RefinementTree.load(path / "history.jsonl", diagnostics=notes)
    (note,) = [d for d in notes if d.code == "HISTORY_ATOM_REFERENCES_KEPT"]
    assert note.level == "info" and said in note.message
    assert tree.head is not None


def test_a_label_off_the_allow_list_in_a_stored_history_takes_values_not_edits(
        tmp_path, pattern_file):
    """A project written before the allow-list keeps ``O(1)``: a value and a
    vary flag still change, and a structure edit refuses, naming the label,
    until it is renamed (only a new write is refused; Yue, 2026-11-03)."""
    path = _project_with_stored(tmp_path, pattern_file, _brackets_in_a_label)
    ref = rx.Project.open(path).refinement
    ref.set_values({"phases.0.atoms.1.biso": 0.7})
    assert ref.structure.phases[0].atoms[1].biso.value == pytest.approx(0.7)
    with pytest.raises(ValueError, match=r"'O\(1\)' holds '\(' '\)'"):
        ref.edit(structure=ref.structure.model_copy(deep=True))
    renamed = ref.structure.model_copy(deep=True)
    renamed.phases[0].atoms[1].label = "O1"
    ref.edit(structure=renamed)
    assert ref.structure.phases[0].atoms[1].label == "O1"


def test_a_project_holding_a_repeated_label_fits_from_its_head(tmp_path, pattern_file):
    path = _project_with_stored(tmp_path, pattern_file, _repeat_a_label)
    project = rx.Project.open(path)
    result = project.fit(plan=SHORT)
    assert result.status == "converged"


# ------------------------------------------------------------------ readers
DATA = Path(__file__).parent / "data"

_CIF = """data_dup
_cell_length_a 5.0
_cell_length_b 5.0
_cell_length_c 5.0
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_symmetry_space_group_name_H-M 'P 1'
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_U_iso_or_equiv
Na1 Na 0.0 0.0 0.0 0.01
O1 O 0.5 0.0 0.0 0.01
O1 O 0.0 0.5 0.0 0.02
O1_2 O 0.0 0.0 0.5 0.01
"""

_ANISO = """loop_
_atom_site_aniso_label
_atom_site_aniso_U_11
_atom_site_aniso_U_22
_atom_site_aniso_U_33
_atom_site_aniso_U_12
_atom_site_aniso_U_13
_atom_site_aniso_U_23
O1 0.01 0.01 0.01 0 0 0
"""


def _renamed(notes) -> list:
    return [d for d in notes if d.code == "ATOM_LABELS_RENAMED"]


def test_a_cif_repeating_a_label_reads_with_the_repeat_renamed(tmp_path):
    path = tmp_path / "dup.cif"
    path.write_text(_CIF, encoding="utf-8")
    notes: list = []
    atoms = rx.Structure.from_cif(str(path), diagnostics=notes).phases[0].atoms
    # the third site keeps its own row's numbers under its new label
    assert [a.label for a in atoms] == ["Na1", "O1", "O1_3", "O1_2"]
    assert atoms[2].y.value == pytest.approx(0.5)
    (note,) = _renamed(notes)
    assert note.level == "info" and "'O1' → 'O1_3'" in note.message
    assert note.where == ["phases.0.atoms.2.label"]


def test_a_cif_whose_aniso_loop_names_a_repeated_label_is_refused(tmp_path):
    path = tmp_path / "dup_aniso.cif"
    path.write_text(_CIF + _ANISO, encoding="utf-8")
    with pytest.raises(ValueError, match=r"dup_aniso\.cif.*\['O1'\].*_atom_site_aniso_label"):
        rx.Structure.from_cif(str(path), aniso=True)


def _relabelled_model(model, label_of_1: str):
    from dataclasses import replace
    phase = model.phases[0]
    atoms = list(phase.atoms)
    atoms[1] = replace(atoms[1], label=label_of_1)
    return replace(model, phases=(replace(phase, atoms=tuple(atoms)),) + model.phases[1:])


@pytest.mark.parametrize("reader, fixture", [
    ("gsas2", "gsas2_pbso4.gpx"),
    ("gsas", "FAP.EXP"),
])
def test_a_gsas_project_repeating_a_label_builds_with_the_repeat_renamed(reader, fixture):
    import importlib
    module = importlib.import_module(f"rietx.io.projects.{reader}")
    read = module.read_gsas2_gpx if reader == "gsas2" else module.read_gsas_exp
    model = read(DATA / fixture)
    first = model.phases[0].atoms[0].label
    notes: list = []
    atoms = module.to_structure(_relabelled_model(model, first),
                                diagnostics=notes).phases[0].atoms
    assert [a.label for a in atoms[:2]] == [first, f"{first}_2"]
    (note,) = _renamed(notes)
    assert note.where == ["phases.0.atoms.1.label"]


def test_a_pcr_repeating_a_label_builds_with_the_repeat_renamed(tmp_path):
    from rietx.io.projects.fullprof import read_fullprof_pcr, to_structure
    from tests.test_projects_fullprof import _pcr, _phase
    model = read_fullprof_pcr(_pcr(tmp_path, "dup.pcr", _phase()))
    atoms = model.phases[0].atoms
    atoms[1].label = atoms[0].label
    notes: list = []
    built = to_structure(model, diagnostics=notes).phases[0].atoms
    assert [a.label for a in built[:2]] == [atoms[0].label, f"{atoms[0].label}_2"]
    assert len(_renamed(notes)) == 1


def test_a_topas_mixed_site_builds_one_label_per_atom(tmp_path):
    from rietx.io.projects.topas import read_topas_inp, to_structure
    from tests.test_projects_topas import _inp
    inp = _inp(tmp_path, "mixed.inp",
               'str\nphase_name "M"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0.1 y 0.2 z 0.3 occ Al+3 0.9 occ Cr+3 0.1 beq b 0.5\n')
    notes: list = []
    atoms = to_structure(read_topas_inp(inp), diagnostics=notes).phases[0].atoms
    assert [(a.label, a.species) for a in atoms] == [("A1", "Al3+"), ("A1_2", "Cr3+")]
    (note,) = _renamed(notes)
    assert "mixed.inp" in note.message


def test_a_recipe_stating_a_site_twice_is_refused(tmp_path):
    from rietx.io.recipe import RecipeError, _load
    path = tmp_path / "r.json"
    path.write_text('{"atoms": {"O1": {"x": 0}, "O1": {"x": 0.5}}}', encoding="utf-8")
    with pytest.raises(RecipeError, match="'O1' is stated twice"):
        _load(path)


def test_a_cif_whose_moment_loop_names_a_repeated_label_is_refused(tmp_path):
    path = tmp_path / "dup_moment.cif"
    path.write_text(_CIF + "loop_\n_atom_site_moment.label\n_atom_site_moment.crystalaxis_x\n"
                    "O1 1.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"\['O1'\].*_atom_site_moment\.label"):
        rx.Structure.from_cif(str(path))


# ---------------------------------------- a label is a path segment (WP-2140)
@pytest.mark.parametrize("label, fault", [
    ("O1.a", "'.'"), ("O*", "'*'"), ("O?", "'?'"), ("O[1]", "'[' ']'"),
    ("3", "digits only"), ("", "empty"),
    # the allow-list (Yue, 2026-12-11): ASCII letters, digits and _ only
    ("O(1)", "'(' ')'"), ("C1'", "\"'\""), ("O 1", "' '"), ("O1,a", "','"),
    ("O#1", "'#'"), ("Fe3+", "'+'"), ("O1-a", "'-'"), ("Ö1", "'Ö'"),
    ("O\u20821", "'\u2082'"), ("\u0663", "'\u0663'"),
])
def test_a_label_that_cannot_be_a_path_segment_is_refused_naming_why(label, fault):
    assert fault in label_segment_fault(label)
    with pytest.raises(ValueError, match="segment of a parameter path"):
        rx.Phase.model_validate(_relabelled(label))


@pytest.mark.parametrize("label", ["O1", "O1a", "O1_2", "1O", "_1", "Fe3_"])
def test_a_label_that_can_be_a_path_segment_is_kept(label):
    assert label_segment_fault(label) is None
    assert rx.Phase.model_validate(_relabelled(label)).atoms[1].label == label


def test_a_relabel_in_place_to_a_path_breaking_label_is_refused_at_the_edit():
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[1].label = "O1.a"
    with pytest.raises(ValueError, match="segment of a parameter path"):
        ref.edit(structure=candidate)


@pytest.mark.parametrize("labels, species, renames", [
    (["O1", "O1", "O1"], None, [(1, "O1", "O1_2"), (2, "O1", "O1_3")]),
    (["O1", "O1", "O1_2"], None, [(1, "O1", "O1_3")]),
    # a spelled label never takes a name another atom holds
    (["O1.a", "O1_a"], None, [(0, "O1.a", "O1_a_2")]),
    (["3", "3"], ["Fe3+", "Fe2+"], [(0, "3", "Fe3"), (1, "3", "Fe3_2")]),
    (["", "O[1]", "a*?"], ["O2-", "O", None], [(0, "", "O1"), (1, "O[1]", "O_1_"),
                                               (2, "a*?", "a__")]),
    (["Na1", "O1"], None, []),
    # each character off the allow-list becomes _, one for one
    (["O(1)", "C1'", "O 1", "Ö1"], None, [(0, "O(1)", "O_1_"), (1, "C1'", "C1_"),
                                         (2, "O 1", "O_1"), (3, "Ö1", "_1")]),
])
def test_renamed_labels_spells_each_label_a_phase_refuses(labels, species, renames):
    from rietx.crystallography.twins import renamed_labels
    assert renamed_labels(labels, species) == renames


_CIF_SEGMENTS = """data_seg
_cell_length_a 5.0
_cell_length_b 5.0
_cell_length_c 5.0
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_symmetry_space_group_name_H-M 'P 1'
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_U_iso_or_equiv
3 Fe 0.0 0.0 0.0 0.01
O1.a O 0.5 0.0 0.0 0.01
O2 O 0.0 0.5 0.0 0.02
loop_
_atom_site_aniso_label
_atom_site_aniso_U_11
_atom_site_aniso_U_22
_atom_site_aniso_U_33
_atom_site_aniso_U_12
_atom_site_aniso_U_13
_atom_site_aniso_U_23
O1.a 0.03 0.01 0.01 0 0 0
"""


def test_a_cif_label_that_cannot_be_a_segment_is_renamed_in_every_loop(tmp_path):
    path = tmp_path / "seg.cif"
    path.write_text(_CIF_SEGMENTS, encoding="utf-8")
    notes: list = []
    atoms = rx.Structure.from_cif(str(path), aniso=True,
                                  diagnostics=notes).phases[0].atoms
    assert [a.label for a in atoms] == ["Fe3", "O1_a", "O2"]
    # the aniso row still lands on its own site under the new label
    assert atoms[1].aniso is not None and atoms[2].aniso is None
    (note,) = _renamed(notes)
    assert "'3' → 'Fe3'" in note.message and "'O1.a' → 'O1_a'" in note.message
    assert note.where == ["phases.0.atoms.0.label", "phases.0.atoms.1.label"]


_CIF_OFF_THE_LIST = """data_off
_cell_length_a 5.0
_cell_length_b 5.0
_cell_length_c 5.0
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_symmetry_space_group_name_H-M 'P 1'
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_U_iso_or_equiv
O(1) O 0.0 0.0 0.0 0.01
C1' C 0.5 0.0 0.0 0.01
'O 2' O 0.0 0.5 0.0 0.02
'\u00d61' O 0.0 0.0 0.5 0.02
loop_
_atom_site_aniso_label
_atom_site_aniso_U_11
_atom_site_aniso_U_22
_atom_site_aniso_U_33
_atom_site_aniso_U_12
_atom_site_aniso_U_13
_atom_site_aniso_U_23
C1' 0.03 0.01 0.01 0 0 0
"""


def test_a_cif_label_off_the_allow_list_is_renamed_in_every_loop(tmp_path):
    """Brackets, a prime, a space and a non-ASCII letter are each renamed at
    read, as Yue's 2026-12-11 ruling names them, and the aniso row follows."""
    path = tmp_path / "off.cif"
    path.write_text(_CIF_OFF_THE_LIST, encoding="utf-8")
    notes: list = []
    atoms = rx.Structure.from_cif(str(path), aniso=True,
                                  diagnostics=notes).phases[0].atoms
    assert [a.label for a in atoms] == ["O_1_", "C1_", "O_2", "_1"]
    assert atoms[1].aniso is not None and atoms[0].aniso is None
    (note,) = _renamed(notes)
    assert repr("C1'") + " → 'C1_'" in note.message and "'\u00d61' → '_1'" in note.message
    assert note.where == [f"phases.0.atoms.{k}.label" for k in range(4)]


def test_a_gsas2_project_label_that_cannot_be_a_segment_is_renamed():
    from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
    model = read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")
    notes: list = []
    atoms = to_structure(_relabelled_model(model, "S.2"),
                         diagnostics=notes).phases[0].atoms
    assert atoms[1].label == "S_2"
    (note,) = _renamed(notes)
    assert note.where == ["phases.0.atoms.1.label"]


def test_a_recipe_site_key_that_cannot_be_a_segment_is_refused():
    """A site key is the ``atom_name`` the output tables join on, so it is
    refused rather than renamed."""
    import copy

    from rietx.io.recipe import RecipeError, read_recipe
    doc = json.loads((DATA / "powderline" / "example_LaB6" / "input.json")
                     .read_text(encoding="utf-8"))
    doc = copy.deepcopy(doc)
    phase = doc["payload"]["phases"]["LaB6"]
    for block in (phase["structure"]["atoms"], phase["parameterization"]["atoms"]):
        block["B.1"] = block.pop("B")
    with pytest.raises(RecipeError, match=r"site key 'B\.1' holds '\.'"):
        read_recipe(doc)


# ------------------------------- an op_index across a special position (WP-2140)
def _bonded(op_index):
    """LaB6 with a La–B bond to B's image ``op_index``; B sits on 6f (x, ½, ½)."""
    structure, ins = perturbed_models()
    phase = structure.phases[0]
    phase.restraints = [BondRestraint(atom_i=0, atom_j=1, target=3.0, sigma=0.01,
                                      op_index=op_index)]
    return rx.Refinement(rx.Structure(phases=[phase]), ins)


def _moved_b(ref, y):
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[1].y.value = y
    return candidate


def test_an_edit_moving_a_restrained_atom_off_its_special_position_is_refused():
    ref = _bonded(op_index=5)
    with pytest.raises(ValueError, match=(r"bond restraint 0 names image op_index=5 of "
                                          r"atom 'B'.*from \d+ to \d+ operation")):
        ref.edit(structure=_moved_b(ref, 0.53))


def test_an_edit_keeping_the_orbit_or_rewriting_the_op_index_is_kept():
    ref = _bonded(op_index=5)
    # along x, B stays on 6f: the split, and what op_index 3 names, are unchanged
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[1].x.value = 0.21
    ref.edit(structure=candidate)
    # a restraint written for the new orbit in the same edit is read as written
    candidate = _moved_b(ref, 0.53)
    candidate.phases[0].restraints[0].op_index = None
    ref.edit(structure=candidate)
    assert ref.structure.phases[0].restraints[0].op_index is None
    # no op_index, nothing to re-point
    ref = _bonded(op_index=None)
    ref.edit(structure=_moved_b(ref, 0.53))


def test_an_op_index_naming_the_same_operation_after_the_move_is_kept():
    # index 0 is the identity in every orbit split, so it names B itself still
    ref = _bonded(op_index=0)
    ref.edit(structure=_moved_b(ref, 0.53))


def test_a_carried_restraint_after_a_dropped_one_is_still_checked():
    structure, ins = perturbed_models()
    phase = structure.phases[0]
    phase.atoms.append(phase.atoms[1].model_copy(update={"label": "B9"}, deep=True))
    phase.atoms[2].x.value, phase.atoms[2].y.value = 0.11, 0.23
    phase.restraints = [
        TetherRestraint(atom_i=0, atom_j=2, max_distance=5.0, sigma=0.01),
        BondRestraint(atom_i=0, atom_j=1, target=3.0, sigma=0.01, op_index=5)]
    ref = rx.Refinement(rx.Structure(phases=[phase]), ins)
    candidate = _moved_b(ref, 0.53)
    del candidate.phases[0].atoms[2]
    # the tether is dropped, the bond moves up a place, and is still checked
    with pytest.raises(ValueError, match="op_index=5 of atom 'B'"):
        ref.edit(structure=candidate)
