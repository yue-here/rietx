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


@pytest.mark.parametrize("edit, said", [
    (_repeat_a_label, "more than once"),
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
