"""WP-2140 — every atom of a phase has its own label, and every restraint names an atom.

Construction refuses a repeated label and a restraint naming an atom the phase
lacks, for all seven kinds.  A stored history written before either rule opens
anyway, says so, and fits from its head as it always did.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.common import EDIT_CANDIDATE, STORED_DOCUMENT
from rietx.schemas.results import RestraintRow
from rietx.schemas.structure import (
    AngleRestraint,
    AntiBumpRestraint,
    BondRestraint,
    PlanarityRestraint,
    TetherRestraint,
    TorsionRestraint,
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


#: one restraint of each geometric kind on LaB6's two atoms, ``label`` its second
GEOMETRIC = {
    "bond": lambda label: BondRestraint(
        atom_i="La", atom_j=label, target=3.05, sigma=0.01),
    "tether": lambda label: TetherRestraint(
        atom_i="La", atom_j=label, max_distance=3.0, sigma=0.01),
    "anti-bump": lambda label: AntiBumpRestraint(
        atom_i="La", atom_j=label, min_distance=3.1, sigma=0.01),
    "angle": lambda label: AngleRestraint(
        atom_i="La", atom_j=label, atom_k="La", target_deg=80.0, sigma=1.0,
        symmetry_k="1_655"),
    "planarity": lambda label: PlanarityRestraint(
        atoms=["La", label, "La", "La"], sigma=0.01,
        symmetries=["1_555", "1_555", "1_655", "1_566"]),
    "torsion": lambda label: TorsionRestraint(
        atoms=["La", label, "La", "La"], target_deg=60.0, sigma=5.0,
        symmetries=["1_555", "1_555", "1_655", "1_566"]),
}


#: the same, each as release 1.15 held it: a translation and no operation to add
#: it to, and the names of the fields a code goes in
UNREAD = {
    "bond": lambda: dict(atom_i="La", atom_j="B", target=3.05, sigma=0.01,
                         translation=(1, 0, 0)),
    "tether": lambda: dict(atom_i="La", atom_j="B", max_distance=3.0, sigma=0.01,
                           translation=(1, 0, 0)),
    "anti-bump": lambda: dict(atom_i="La", atom_j="B", min_distance=3.1, sigma=0.01,
                              translation=(1, 0, 0)),
    "angle": lambda: dict(atom_i="La", atom_j="B", atom_k="La", target_deg=80.0,
                          sigma=1.0, op_index_i=0, translation_i=(0, 1, 0),
                          translation_k=(1, 0, 0)),
    "planarity": lambda: dict(atoms=["La", "B", "La", "La"], sigma=0.01,
                              op_indices=[None, 0, 0, None],
                              translations=[(0, 0, 0), (0, 0, 0), (1, 0, 0), (0, 1, 1)]),
    "torsion": lambda: dict(atoms=["La", "B", "La", "La"], target_deg=60.0, sigma=5.0,
                            op_indices=[None, 0, 0, None],
                            translations=[(0, 0, 0), (0, 0, 0), (1, 0, 0), (0, 1, 1)]),
}
KIND_OF = {"bond": BondRestraint, "tether": TetherRestraint, "anti-bump": AntiBumpRestraint,
           "angle": AngleRestraint, "planarity": PlanarityRestraint, "torsion": TorsionRestraint}


@pytest.mark.parametrize("kind", UNREAD)
def test_a_translation_with_no_operation_is_refused(kind):
    """It was dropped, and the restraint pulled on the nearest image (WP-2425).  The
    refusal names the field a code goes in (WP-2435)."""
    with pytest.raises(ValueError, match=rf"{kind} restraint: .*translation.* no longer "
                                         r"names? an image; give its CIF symmetry code as "
                                         r"symmetr(y_|ies)"):
        KIND_OF[kind](**UNREAD[kind]())
    # nothing else in the row is refused
    KIND_OF[kind](**{k: v for k, v in UNREAD[kind]().items()
                     if not k.startswith(("op_ind", "translation"))})


@pytest.mark.parametrize("kind", GEOMETRIC)
def test_an_image_no_validator_saw_is_refused_where_the_stage_compiles(kind):
    """``model_copy`` and a list changed in place run no validator."""
    good = GEOMETRIC[kind]("B")
    held = "?_1,0,0"            # how a stored translation with no operation is kept
    unread = good.model_copy(update=(
        {"symmetries": [None, "1_555", "1_655", held]} if "symmetries" in KIND_OF[kind].model_fields
        else {"symmetry_k" if kind == "angle" else "symmetry_j": held}))
    structure, ins = perturbed_models()
    structure.phases[0].restraints.append(unread)
    with pytest.raises(ValueError, match=f"restraint 0 .{kind} on La, B.*names no operation"):
        rx.Refinement(structure, ins, history=False).fit(
            synthesize(), plan=SHORT)


def test_a_named_translation_reaches_the_atom_it_names():
    """NaCl's Na-Cl bond is a/2 to the nearest image.  One cell along a from the
    stored chlorine is (3/2, 1/2, 1/2), which is a·√11/2 away."""
    from rietx.crystallography.structure_factor import compile_phase_sites
    from rietx.model.restraints import resolve_phase_restraints

    a = 5.6402
    P = rx.Parameter
    atoms = [rx.Atom(label=el, species=el, x=P(value=x), y=P(value=x), z=P(value=x))
             for el, x in (("Na", 0.0), ("Cl", 0.5))]
    phase = rx.Phase(
        name="NaCl", space_group="F m -3 m",
        cell=rx.Cell(**{k: P(value=a) for k in "abc"},
                     **{k: P(value=90.0) for k in ("alpha", "beta", "gamma")}),
        atoms=atoms, restraints=[
            BondRestraint(atom_i="Na", atom_j="Cl", target=2.8, sigma=0.01),
            BondRestraint(atom_i="Na", atom_j="Cl", target=9.3, sigma=0.01,
                          symmetry_j="1_655")])
    items = resolve_phase_restraints(phase, 0, compile_phase_sites(phase),
                                     (a, a, a, 90.0, 90.0, 90.0))
    reached = [float(a * np.linalg.norm(it.R @ np.full(3, 0.5) + it.t + it.n)) for it in items]
    assert reached == pytest.approx([a / 2, a * 11 ** 0.5 / 2])


def _numbered(row: dict, labels: list[str]) -> dict:
    """``row`` as a release before WP-2140 wrote it: each atom by its place."""
    old = {k: labels.index(v) if k in ("atom_i", "atom_j", "atom_k") else v
           for k, v in row.items()}
    if "atoms" in old:
        old["atoms"] = [labels.index(x) for x in old["atoms"]]
    return old


@pytest.mark.parametrize("kind", GEOMETRIC)
def test_every_geometric_kind_names_an_atom_at_construction(kind):
    good = _phase_dict(restraints=[GEOMETRIC[kind]("B").model_dump(mode="json")])
    assert rx.Phase.model_validate(good).restraints == [GEOMETRIC[kind]("B")]
    field = "atoms[1]" if kind in ("planarity", "torsion") else "atom_j"
    data = _phase_dict(restraints=[GEOMETRIC[kind]("B7").model_dump(mode="json")])
    with pytest.raises(ValueError, match=re.escape(
            f"restraint 0 ({kind}) names atom 'B7' as {field}, which the phase does "
            f"not have; did you mean 'B'?")):
        rx.Phase.model_validate(data)


def test_the_label_cap_shortens_the_refusal_and_nothing_else(monkeypatch):
    from rietx.schemas import structure

    data = _phase_dict(restraints=[GEOMETRIC["bond"]("Zz9").model_dump(mode="json")])
    said = {}
    for cap in (1, 8):
        monkeypatch.setattr(structure, "_LABELS_LISTED", cap)
        with pytest.raises(ValueError, match="names atom 'Zz9' as atom_j") as e:
            rx.Phase.model_validate(data)
        said[cap] = str(e.value)
    assert "its atoms are 'La' and 1 more" in said[1]
    assert "its atoms are 'La', 'B'" in said[8] and "more" not in said[8]


def test_a_restraint_on_a_place_is_refused_naming_the_label():
    """The likeliest misuse, an old script's index: refused where the restraint is
    built, before a phase is there to say which atom it counts."""
    for build in (lambda: BondRestraint(atom_i="La", atom_j=1, target=3.0, sigma=0.01),
                  lambda: PlanarityRestraint(atoms=["La", "B", 1, "La"], sigma=0.01)):
        with pytest.raises(ValueError, match=r"site label.*phase\.atoms\[1\]\.label"):
            build()
    # the same number as text: the phase says which atom sits there
    data = _phase_dict(restraints=[GEOMETRIC["bond"]("1").model_dump(mode="json")])
    with pytest.raises(ValueError, match=r"not by its place in the list; atoms\[1\] is 'B'"):
        rx.Phase.model_validate(data)


def test_a_restraint_on_a_label_two_atoms_hold_is_refused():
    phase = rx.Phase.model_validate(_phase_dict(
        restraints=[GEOMETRIC["bond"]("B").model_dump(mode="json")]))
    phase.atoms[0].label = "B"                     # in place, so nothing refuses here
    with pytest.raises(ValueError, match="restraint 0 .bond. names atom 'La'"):
        phase._check_restraint_atoms()
    phase.restraints[0].atom_i = "B"
    with pytest.raises(ValueError, match="'B' as atom_i, a label 2 atoms of the phase hold"):
        phase._check_restraint_atoms()


@pytest.mark.parametrize("kind", GEOMETRIC)
def test_a_document_numbering_its_atoms_reads_onto_labels(kind):
    """A structure dumped by an earlier release, handed back as a dict or as JSON."""
    new = GEOMETRIC[kind]("B")
    old = _phase_dict(restraints=[_numbered(new.model_dump(mode="json"), ["La", "B"])])
    before = json.dumps(old)
    assert rx.Phase.model_validate(old).restraints == [new]
    assert json.dumps(old) == before                               # not written to
    assert rx.Phase.model_validate_json(before).restraints == [new]
    # an edit candidate counts a list the caller has moved on from, so it is refused
    with pytest.raises(ValueError, match="by its site label"):
        rx.Phase.model_validate(old, context=EDIT_CANDIDATE)


def test_a_value_restraint_names_an_atom_at_construction():
    phase = rx.Phase.model_validate(_phase_dict())
    data = phase.model_dump(mode="json")
    data["restraints"] = [ValueRestraint(
        path="phases.0.atoms.X7.biso", target=0.5, sigma=0.1).model_dump(mode="json")]
    with pytest.raises(ValueError, match=r"phases\.0\.atoms\.X7\.biso"):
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
    phase["restraints"] = [{"atom_i": 0, "atom_j": len(phase["atoms"]),
                            "max_distance": 1.0, "sigma": 0.01}]


def _dot_in_a_label(phase: dict) -> None:
    phase["atoms"][1]["label"] = "O1.a"


def _brackets_in_a_label(phase: dict) -> None:
    phase["atoms"][1]["label"] = "O(1)"


@pytest.mark.parametrize("edit, code, said", [
    (_repeat_a_label, "ATOM_LABELS_RENAMED", "'La' → 'La_2'"),
    (_dot_in_a_label, "ATOM_LABELS_RENAMED", "'O1.a' → 'O1_a'"),
    (_brackets_in_a_label, "ATOM_LABELS_RENAMED", "'O(1)' → 'O_1_'"),
    (_tether_past_the_end, "HISTORY_ATOM_REFERENCES_KEPT", "names atom 'index 2' as atom_j"),
])
def test_a_stored_history_breaking_the_rule_opens_with_a_note(
        tmp_path, pattern_file, edit, code, said):
    """A label no path can carry gets one at read, in memory (Yue, 2026-12-11)."""
    path = _project_with_stored(tmp_path, pattern_file, edit)
    notes: list = []
    tree = rx.RefinementTree.load(path / "history.jsonl", diagnostics=notes)
    (note,) = [d for d in notes if d.code in ("ATOM_LABELS_RENAMED",
                                              "HISTORY_ATOM_REFERENCES_KEPT")]
    assert note.code == code
    assert note.level == "info" and said in note.message
    assert tree.head is not None


def test_a_label_off_the_allow_list_in_a_stored_history_takes_values_and_edits(
        tmp_path, pattern_file):
    """A project written before the allow-list held ``O(1)``.  It is read as
    ``O_1_``, since a path names the atom by its label (WP-2140), so a value and
    a structure edit both go through.  An edit was refused until the atom was renamed."""
    path = _project_with_stored(tmp_path, pattern_file, _brackets_in_a_label)
    ref = rx.Project.open(path).refinement
    ref.set_values({"phases.0.atoms.O_1_.biso": 0.7})
    assert ref.structure.phases[0].atoms[1].biso.value == pytest.approx(0.7)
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


def test_a_project_whose_restraint_names_no_atom_refuses_the_fit(tmp_path, pattern_file):
    """It raised a bare ``IndexError`` before; the refusal now quotes the old number."""
    project = rx.Project.open(_project_with_stored(tmp_path, pattern_file,
                                                   _tether_past_the_end))
    with pytest.raises(ValueError, match="names atom 'index 2' as atom_j"):
        project.fit(plan=SHORT)


def test_a_history_holding_an_unread_translation_opens_and_refuses_a_new_fit(
        tmp_path, pattern_file):
    """An earlier release fitted such a bond to the nearest image and saved it.

    So the log of a fit with no translation, one written in afterwards, is what
    it left.  The project opens, the note names the restraint, each step draws
    the curve its fit had, and a fit is refused until the image is named.
    """
    structure, ins = perturbed_models()
    structure.phases[0].restraints.append(
        BondRestraint(atom_i="La", atom_j="B", target=3.05, sigma=0.01))
    project = rx.Project.create(tmp_path / "s.rex", pattern=pattern_file,
                                structure=structure, instrument=ins)
    project.fit(plan=SHORT)
    data = project.data
    tree = project.refinement.history
    drawn = {i: rx.replay(tree, i, data) for i in tree.order}
    log = project.path / project.doc.history_file
    text = log.read_text(encoding="utf-8")
    assert text.count('"symmetry_j":null') >= len(tree.order)
    log.write_text(text.replace('"symmetry_j":null', '"op_index":null,"translation":[1,0,0]'),
                   encoding="utf-8")

    project = rx.Project.open(project.path)
    (note,) = [d for d in project.history_diagnostics
               if d.code in ("HISTORY_RESTRAINT_IMAGE_UNSTATED",
                             "HISTORY_ATOM_REFERENCES_KEPT")]
    assert (note.code, note.level) == ("HISTORY_RESTRAINT_IMAGE_UNSTATED", "warning")
    assert "(bond on La, B) has no single symmetry image" in note.message
    assert "shift of (1,0,0) cells names no operation" in note.message
    assert "ignored for the nearest image" in note.message
    assert note.where == ["phases.0.atoms.La", "phases.0.atoms.B"]
    tree = project.refinement.history
    for i, was in drawn.items():
        now = rx.replay(tree, i, data)
        assert now.statistics == was.statistics and now.restraints == was.restraints
    # the step's report is computed again, and reads the image its fit took
    assert project.refinement.report().restraints.rows[0].computed < 4.0
    project.refinement.split_site_tests(data)
    with pytest.raises(ValueError, match="names no operation, and was ignored for the nearest image"):
        project.fit(plan=SHORT)
    ref = project.refinement
    # no restraint enters a curve or a weight fraction, so those are still drawn
    clean = ref.structure.model_copy(deep=True)
    clean.phases[0].restraints = []
    plain = rx.Refinement(clean, ref.instrument, history=False)
    tt = np.linspace(25.0, 60.0, 200)
    np.testing.assert_array_equal(ref.background(tt), plain.background(tt))
    assert np.isfinite(ref.predict(tt)).all()
    assert ref.qpa(data).phases[0].weight_fraction == pytest.approx(1.0)
    assert ref.reflection_table(two_theta_limits=(25.0, 60.0))
    from rietx.gui import preview
    preview.evaluate(project, {"values": {}})
    with pytest.raises(ValueError, match="edit is refused.*names no operation"):
        ref.edit(structure=ref.structure.model_copy(deep=True))
    mended = ref.structure.model_copy(deep=True)
    mended.phases[0].restraints[0].symmetry_j = "1_655"
    ref.edit(structure=mended)

    def named():
        notes = []
        rx.RefinementTree.load(project.path / "history.jsonl", diagnostics=notes)
        return [d.code for d in notes if d.code == "HISTORY_RESTRAINT_IMAGE_UNSTATED"]

    # an edit keeps the coordinates the old fit left, and a new fit replaces them
    assert len(named()) == 1
    (row,) = project.fit(plan=SHORT).restraints.rows
    assert row.computed > 4.0
    assert named() == []


def _angle_shifted_twice(phase: dict) -> None:
    la, b = (a["label"] for a in phase["atoms"][:2])
    phase["restraints"] = [{"atom_i": b, "atom_j": la, "atom_k": b, "target_deg": 90.0, "sigma": 1.0,
                            "translation_i": [1, 0, 0], "translation_k": [0, 1, 0]}]


def test_an_angle_with_two_unread_translations_is_named_once(tmp_path, pattern_file):
    project = rx.Project.open(_project_with_stored(tmp_path, pattern_file, _angle_shifted_twice))
    (note,) = [d for d in project.history_diagnostics
               if d.code == "HISTORY_RESTRAINT_IMAGE_UNSTATED"]
    assert "symmetry_i: a stored shift of (1,0,0) cells" in note.message
    assert "symmetry_k: a stored shift of (0,1,0) cells" in note.message


@pytest.mark.parametrize("kind", GEOMETRIC)
def test_a_history_numbering_its_atoms_fits_the_same_rows_to_the_bit(
        tmp_path, pattern_file, kind):
    """The stored rows as an earlier release wrote them, against the same project
    written today: the same compiled rows, the same fit, bit for bit."""
    new = GEOMETRIC[kind]("B").model_dump(mode="json")
    fits = []
    for name, row in (("old", _numbered(new, ["La", "B"])), ("new", new)):
        def put(phase, row=row):
            phase["restraints"] = [row]
        (tmp_path / name).mkdir()
        path = _project_with_stored(tmp_path / name, pattern_file, put)
        project = rx.Project.open(path)
        assert not [d for d in project.history_diagnostics
                    if d.code in ("ATOM_LABELS_RENAMED", "HISTORY_ATOM_REFERENCES_KEPT")]
        assert project.refinement.structure.phases[0].restraints == [GEOMETRIC[kind]("B")]
        fits.append(project.fit(plan=SHORT))
    old, today = fits
    assert old.restraints.rows and old.restraints == today.restraints
    assert old.statistics == today.statistics
    assert [(p.path, p.value, p.stderr) for p in old.parameters] \
        == [(p.path, p.value, p.stderr) for p in today.parameters]


def test_a_history_restraining_one_of_two_like_named_atoms_renames_the_second(
        tmp_path, pattern_file):
    """The number says which atom was meant and the label does not, so the repeat gets
    its own.  Said once, and only in memory: the log keeps what it held."""
    def edit(phase):
        phase["atoms"][1]["label"] = phase["atoms"][0]["label"]
        phase["restraints"] = [{"atom_i": 0, "atom_j": 1,
                                "target": 3.05, "sigma": 0.01}]
    path = _project_with_stored(tmp_path, pattern_file, edit)
    held = (path / "history.jsonl").read_bytes()
    project = rx.Project.open(path)
    (note,) = [d for d in project.history_diagnostics if d.code == "ATOM_LABELS_RENAMED"]
    assert "La_2" in note.message
    assert not [d for d in project.history_diagnostics
                if d.code == "HISTORY_ATOM_REFERENCES_KEPT"]
    phase = project.refinement.structure.phases[0]
    assert [a.label for a in phase.atoms] == ["La", "La_2"]
    (bond,) = phase.restraints
    assert (bond.atom_i, bond.atom_j) == ("La", "La_2")
    assert (path / "history.jsonl").read_bytes() == held


def test_only_the_repeats_a_stored_restraint_numbers_are_renamed():
    """Two pairs share a label and a restraint numbers one of the first pair.  Outside a
    stored document nothing would report a rename, so the phase refuses the repeat."""
    data = _phase_dict()
    la, b = data["atoms"]
    data["atoms"] = [la, b, {**la, "label": "La"}, {**b, "label": "B"}]
    data["restraints"] = [{"atom_i": 2, "atom_j": 1, "target": 3.05, "sigma": 0.01}]
    phase = rx.Phase.model_validate(data, context=STORED_DOCUMENT)
    assert [a.label for a in phase.atoms] == ["La", "B", "La_2", "B_2"]
    data["restraints"] = [{"atom_i": 2, "atom_j": 0, "target": 3.05, "sigma": 0.01}]
    phase = rx.Phase.model_validate(data, context=STORED_DOCUMENT)
    assert [a.label for a in phase.atoms] == ["La", "B", "La_2", "B"]
    assert (phase.restraints[0].atom_i, phase.restraints[0].atom_j) == ("La_2", "La")
    with pytest.raises(ValueError, match="more than once"):
        rx.Phase.model_validate(data)


def test_a_saved_result_numbering_its_restraint_rows_still_opens():
    """A result holds no structure, so its rows keep the numbers it was saved with."""
    row = dict(kind="bond", phase_index=0, atoms=[0, 1], computed=3.0, target=3.1,
               sigma=0.01, deviation=-0.1, deviation_over_sigma=-10.0, weight=1.0,
               path=None)
    known = RestraintRow.model_fields
    row = {k: v for k, v in row.items() if k in known}
    assert RestraintRow.model_validate_json(json.dumps(row)).atoms == [0, 1]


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
    assert note.where == ["phases.0.atoms.O1_3.label"]


def test_a_cif_whose_aniso_loop_names_a_repeated_label_is_refused(tmp_path):
    path = tmp_path / "dup_aniso.cif"
    path.write_text(_CIF + _ANISO, encoding="utf-8")
    with pytest.raises(ValueError, match=r"dup_aniso\.cif.*\['O1'\].*_atom_site_aniso_label"):
        rx.Structure.from_cif(str(path), aniso=True)


def test_alike_aniso_rows_one_per_repeated_label_are_read(tmp_path):
    """A mixed site listed once per species under one label, its tensor repeated.

    Every pairing of alike rows with the sites is one structure, so nothing is
    left open (COD 1544565 is such a file).  A different row, or one too few,
    still names no site.
    """
    rows = _ANISO + "O1 0.01 0.01 0.01 0 0 0\n"
    path = tmp_path / "mixed.cif"
    path.write_text(_CIF + rows, encoding="utf-8")
    notes: list = []
    atoms = rx.Structure.from_cif(str(path), aniso=True, diagnostics=notes).phases[0].atoms
    assert [a.label for a in atoms] == ["Na1", "O1", "O1_3", "O1_2"]
    assert [a.aniso is not None for a in atoms] == [False, True, True, False]
    assert atoms[1].aniso.values() == atoms[2].aniso.values()
    assert len(_renamed(notes)) == 1

    path.write_text(_CIF + rows.replace("O1 0.01 0.01 0.01 0 0 0\n",
                                        "O1 0.02 0.01 0.01 0 0 0\n", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="does not say which site that row belongs to"):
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
    assert note.where == [f"phases.0.atoms.{first}_2.label"]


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
    assert note.where == ["phases.0.atoms.Fe3.label", "phases.0.atoms.O1_a.label"]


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
    assert note.where == [f"phases.0.atoms.{a.label}.label" for a in atoms]


def test_a_gsas2_project_label_that_cannot_be_a_segment_is_renamed():
    from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
    model = read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")
    notes: list = []
    atoms = to_structure(_relabelled_model(model, "S.2"),
                         diagnostics=notes).phases[0].atoms
    assert atoms[1].label == "S_2"
    (note,) = _renamed(notes)
    assert note.where == ["phases.0.atoms.S_2.label"]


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


# --------------------- a symmetry code across a special position (WP-2140, WP-2435)
def _bonded(symmetry_j):
    """LaB6 with a La–B bond to B's image ``symmetry_j``; B sits on 6f (x, ½, ½)."""
    structure, ins = perturbed_models()
    phase = structure.phases[0]
    phase.restraints = [BondRestraint(atom_i="La", atom_j="B", target=3.0, sigma=0.01,
                                      symmetry_j=symmetry_j)]
    return rx.Refinement(rx.Structure(phases=[phase]), ins)


def _moved_b(ref, y):
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[1].y.value = y
    return candidate


def _in_a_subgroup(ref, space_group="P 4/m m m"):
    """The same cell and atoms, the symbol alone changed: another operation list."""
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].space_group = space_group
    return candidate


@pytest.mark.parametrize("code", ["6_555", "1_555", ".", None])
def test_an_edit_moving_a_restrained_atom_off_its_special_position_keeps_the_image(code):
    """An ``op_index`` counted the atom's own operations, so this edit was refused."""
    ref = _bonded(code)
    ref.edit(structure=_moved_b(ref, 0.53))
    assert ref.structure.phases[0].restraints[0].symmetry_j == code


def _code_the_subgroup_reads_otherwise() -> str:
    from rietx.model.geometry import symmetry_operations

    was, now = map(symmetry_operations, ("P m -3 m", "P 4/m m m"))
    k = next(k for k, (a, b) in enumerate(zip(was, now, strict=False)) if a != b)
    return f"{k + 1}_555"


def test_an_edit_changing_the_group_refuses_a_code_that_names_another_operation():
    code = _code_the_subgroup_reads_otherwise()
    ref = _bonded(code)
    with pytest.raises(ValueError, match=(rf"bond restraint 0 names image '{code}' of atom "
                                          r"'B'.*changed the space group's operations")):
        ref.edit(structure=_in_a_subgroup(ref))
    # a restraint written for the new group in the same edit is read as written
    candidate = _in_a_subgroup(ref)
    candidate.phases[0].restraints[0].symmetry_j = "."
    ref.edit(structure=candidate)
    assert ref.structure.phases[0].restraints[0].symmetry_j == "."


@pytest.mark.parametrize("code", ["1_555", "1_655", ".", None])
def test_a_code_naming_the_same_operation_in_the_new_group_is_kept(code):
    # the identity comes first in both lists, so the code names B itself still
    ref = _bonded(code)
    ref.edit(structure=_in_a_subgroup(ref))
    assert ref.structure.phases[0].restraints[0].symmetry_j == code


def test_a_carried_restraint_after_a_dropped_one_is_still_checked():
    code = _code_the_subgroup_reads_otherwise()
    structure, ins = perturbed_models()
    phase = structure.phases[0]
    phase.atoms.append(phase.atoms[1].model_copy(update={"label": "B9"}, deep=True))
    phase.atoms[2].x.value, phase.atoms[2].y.value = 0.11, 0.23
    phase.restraints = [
        TetherRestraint(atom_i="La", atom_j="B9", max_distance=5.0, sigma=0.01),
        BondRestraint(atom_i="La", atom_j="B", target=3.0, sigma=0.01, symmetry_j=code)]
    ref = rx.Refinement(rx.Structure(phases=[phase]), ins)
    candidate = _in_a_subgroup(ref)
    del candidate.phases[0].atoms[2]
    # the tether is dropped, the bond moves up a place, and is still checked
    with pytest.raises(ValueError, match=f"image '{code}' of atom 'B'"):
        ref.edit(structure=candidate)
