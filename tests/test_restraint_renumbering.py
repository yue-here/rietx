"""A restraint follows its atoms when an edit renumbers them (WP-2121).

A geometric restraint names its atoms by site label (WP-2140), so an edit that
reorders, inserts or removes atoms leaves it on the atoms it was written for,
and only a rename or a removal touches it.  So does a path that names one, in a
``ValueRestraint``, a structure's own restraint or a tie.  On PbSO₄ (Pb1 S2 O3 O4
O5, ``tests/data/gsas2_pbso4.gpx``) each kind is moved by a swap and by a
removal ahead of it, renamed, and dropped, with a warning, when its own atom goes.

The candidate is built the way a caller builds one: a deep copy of the
working structure changed in place.  Assigning a new ``atoms`` list re-runs
the phase validators (``validate_assignment``), so the silent routes were an
in-place swap or ``del``, which these tests use.
"""

from __future__ import annotations

import re
import warnings
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.gui import textdoc as td
from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
from rietx.model.forward import compile_model
from rietx.model.restraints import _item_paths
from rietx.schemas import PatternData, Structure
from rietx.schemas.common import STORED_DOCUMENT
from rietx.schemas.structure import (
    AngleRestraint,
    AntiBumpRestraint,
    BondRestraint,
    ExpressionRestraint,
    LinearRestraint,
    PlanarityRestraint,
    TetherRestraint,
    TorsionRestraint,
    ValueRestraint,
    lebail_scaffold,
    restraint_atoms,
)

DATA = Path(__file__).parent / "data"
INSTRUMENT = rx.Instrument.constant_wavelength_neutron(1.5)
LABELS = ["Pb1", "S2", "O3", "O4", "O5"]
ONE_STAGE = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"], max_iter=2)])


@pytest.fixture(scope="module")
def pbso4() -> rx.Phase:
    return to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0]


def _restraint(kind: str, on: list[str]):
    """A restraint of ``kind`` on the atoms labelled ``on``."""
    j = list(on)
    if kind == "bond":
        return BondRestraint(atom_i=j[0], atom_j=j[1], target=1.47, sigma=0.01)
    if kind == "tether":
        return TetherRestraint(atom_i=j[0], atom_j=j[1], max_distance=1.6, sigma=0.01)
    if kind == "anti-bump":
        return AntiBumpRestraint(atom_i=j[0], atom_j=j[1], min_distance=1.2, sigma=0.01)
    if kind == "angle":
        return AngleRestraint(atom_i=j[0], atom_j=j[1], atom_k=j[2], target_deg=109.5,
                              sigma=1.0)
    if kind == "planarity":
        return PlanarityRestraint(atoms=j, sigma=0.01)
    if kind == "torsion":
        return TorsionRestraint(atoms=j, target_deg=60.0, sigma=5.0)
    assert kind == "value"
    return ValueRestraint(path=f"phases.0.atoms.{j[0]}.biso", target=0.5, sigma=0.1)


#: each kind with the atoms it names; O3 is never one of them, so removing it
#: shifts every named atom after it, and O5 always is, so removing it drops it
KINDS = {
    "bond": ["S2", "O5"],
    "tether": ["S2", "O5"],
    "anti-bump": ["O4", "O5"],
    "angle": ["O4", "S2", "O5"],
    "planarity": ["Pb1", "S2", "O4", "O5"],
    "torsion": ["Pb1", "S2", "O4", "O5"],
    "value": ["O5"],
}


def _named(phase: rx.Phase, r) -> list[str]:
    """The labels of the atoms restraint ``r`` names in ``phase``."""
    if isinstance(r, ValueRestraint):
        return [r.path.split(".")[3]]
    return [label for _, label in restraint_atoms(r)]


def _refinement(pbso4, *restraints) -> rx.Refinement:
    phase = pbso4.model_copy(deep=True)
    phase.restraints = list(restraints)
    return rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)


def _pattern(ref: rx.Refinement) -> PatternData:
    tt = np.arange(10.0, 120.0, 0.1)
    y = 100.0 + 1e3 * np.asarray(ref.predict(tt))
    return PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                       sigma=np.sqrt(y).tolist())


def _swapped(ref: rx.Refinement, a: str, b: str) -> Structure:
    candidate = ref.structure.model_copy(deep=True)
    atoms = candidate.phases[0].atoms
    i, j = (LABELS.index(a), LABELS.index(b))
    atoms[i], atoms[j] = atoms[j], atoms[i]
    return candidate


def _removed(ref: rx.Refinement, label: str) -> Structure:
    candidate = ref.structure.model_copy(deep=True)
    del candidate.phases[0].atoms[[a.label for a in candidate.phases[0].atoms].index(label)]
    return candidate


def _edit_quietly(ref: rx.Refinement, structure: Structure) -> None:
    with warnings.catch_warnings():
        warnings.filterwarnings("error", message=".*no longer has.*")
        ref.edit(structure=structure)


@pytest.mark.parametrize("kind", KINDS)
def test_a_restraint_follows_its_atoms_through_a_swap(pbso4, kind):
    """O3 and O5 trade places.  Every kind names O5 and none names O3, so before
    WP-2121 each then named O3 where it had named O5 (a bond S2–O5 became S2–O3),
    and nothing said so."""
    ref = _refinement(pbso4, _restraint(kind, KINDS[kind]))
    _edit_quietly(ref, _swapped(ref, "O3", "O5"))
    phase = ref.structure.phases[0]
    assert [a.label for a in phase.atoms] == ["Pb1", "S2", "O5", "O4", "O3"]
    (r,) = phase.restraints
    assert _named(phase, r) == KINDS[kind]


@pytest.mark.parametrize("kind", KINDS)
def test_a_restraint_follows_its_atoms_when_one_ahead_of_them_goes(pbso4, kind):
    """Removing O3 moves O4 and O5 down one number.  Before WP-2121 a restraint on
    O5 (atom 4) was then out of range, and one on O4 named O5."""
    ref = _refinement(pbso4, _restraint(kind, KINDS[kind]))
    _edit_quietly(ref, _removed(ref, "O3"))
    phase = ref.structure.phases[0]
    (r,) = phase.restraints
    assert _named(phase, r) == KINDS[kind]
    compile_model(ref.structure, INSTRUMENT, _pattern(ref), mode="rietveld")


@pytest.mark.parametrize("kind", KINDS)
def test_a_restraint_on_a_removed_atom_is_dropped_and_named(pbso4, kind):
    """Every kind names O5.  Removing O5 was accepted and the next fit raised a
    bare ``IndexError``.  Now the restraint goes, the warning names it in the
    tie drop's words, and the model compiles."""
    keep = BondRestraint(atom_i="S2", atom_j="O4", target=1.47, sigma=0.01)
    ref = _refinement(pbso4, keep, _restraint(kind, KINDS[kind]))
    with pytest.warns(UserWarning, match="no longer has") as caught:
        ref.edit(structure=_removed(ref, "O5"))
    (message,) = [str(w.message) for w in caught if "no longer has" in str(w.message)]
    assert message.startswith("1 restraint(s) named an atom, a phase or a parameter this model "
                              "no longer has and were dropped: ")
    assert "O5" in message and kind.replace("-", "") in message.replace("-", "")
    phase = ref.structure.phases[0]
    assert phase.restraints == [keep]
    compile_model(ref.structure, INSTRUMENT, _pattern(ref), mode="rietveld")


def test_the_swapped_bond_restrains_the_distance_it_was_written_for(pbso4):
    """The issue's case end to end: the restraint row the next fit builds reads
    S2 and O5, not S2 and O3 as it did before."""
    ref = _refinement(pbso4, _restraint("bond", ["S2", "O5"]))
    _edit_quietly(ref, _swapped(ref, "O3", "O5"))
    model = compile_model(ref.structure, INSTRUMENT, _pattern(ref), mode="rietveld")
    (bond,) = model.restraints.items
    labels = [a.label for a in ref.structure.phases[0].atoms]
    assert (labels[bond.i], labels[bond.j]) == ("S2", "O5")


def test_value_restraints_edited_beside_an_atom_change_are_taken_as_written(pbso4):
    """The list reversed and one row added while O3 and O5 trade places.  A path
    names its atom by label, so each is read as written (WP-2140).  While a path
    counted atoms the reversed list was refused, since which atom list it was
    written against could not be told."""
    o3, o5 = _restraint("value", ["O3"]), _restraint("value", ["O5"])
    ref = _refinement(pbso4, o3, o5)
    candidate = _swapped(ref, "O3", "O5")
    candidate.phases[0].restraints = [o5, o3, _restraint("value", ["S2"])]
    _edit_quietly(ref, candidate)
    phase = ref.structure.phases[0]
    assert [_named(phase, r) for r in phase.restraints] == [["O5"], ["O3"], ["S2"]]


def test_a_restraint_edited_in_the_same_edit_that_moves_its_atoms_is_taken_as_written(pbso4):
    """A tightened σ beside a swap, and a restraint deleted beside an atom: a label
    reads the same in either order, so neither is ambiguous (WP-2140).  Both were
    refused while a restraint numbered its atoms."""
    ref = _refinement(pbso4, _restraint("bond", ["S2", "O3"]), _restraint("bond", ["S2", "O5"]))
    candidate = _swapped(ref, "O3", "O5")
    candidate.phases[0].restraints[1] = candidate.phases[0].restraints[1].model_copy(
        update={"sigma": 0.005})
    _edit_quietly(ref, candidate)
    rows = ref.structure.phases[0].restraints
    assert [(_named(None, r), r.sigma) for r in rows] == [
        (["S2", "O3"], 0.01), (["S2", "O5"], 0.005)]
    candidate = _removed(ref, "O3")
    del candidate.phases[0].restraints[0]
    _edit_quietly(ref, candidate)
    assert ref.structure.phases[0].restraints == [rows[1]]


GEOMETRIC = [k for k in KINDS if k != "value"]


@pytest.mark.parametrize("kind", GEOMETRIC)
def test_a_restraint_follows_an_atom_renamed_in_place(pbso4, kind):
    """The atom keeps its place and takes a new label, and the restraint takes it too.
    A warning says so, since an atom replaced by another at the same place reads the same."""
    ref = _refinement(pbso4, _restraint(kind, KINDS[kind]))
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[4].label = "O5a"
    with pytest.warns(UserWarning, match="followed what they name.*O5a"):
        ref.edit(structure=candidate)
    phase = ref.structure.phases[0]
    assert _named(phase, phase.restraints[0]) == [
        "O5a" if x == "O5" else x for x in KINDS[kind]]


@pytest.mark.parametrize("kind", GEOMETRIC)
def test_a_changed_atom_with_a_new_label_beside_a_removal_refuses_the_edit(pbso4, kind):
    """O5 is gone, O9 is new and holds another Biso: it may be O5 renamed, and
    dropping the restraint would lose one its caller still wants."""
    ref = _refinement(pbso4, _restraint(kind, KINDS[kind]))
    candidate = _removed(ref, "O3")
    candidate.phases[0].atoms[-1].label = "O9"
    candidate.phases[0].atoms[-1].biso.value += 0.1
    with pytest.raises(ValueError, match="'O5'.*'O9'.*Make one change per edit"):
        ref.edit(structure=candidate)
    assert ref.structure.phases[0].restraints == [_restraint(kind, KINDS[kind])]


@pytest.mark.parametrize("kind", GEOMETRIC)
def test_a_restraint_stays_on_its_atoms_when_the_structure_is_changed_in_place(pbso4, kind):
    """The hole renumbering could not reach: the working structure itself is handed
    back, so there is no old list to compare, and before WP-2140 the restraint named
    O3 where it had named O5.  The compiled rows count the atoms afresh."""
    ref = _refinement(pbso4, _restraint(kind, KINDS[kind]))
    atoms = ref.structure.phases[0].atoms
    atoms[2], atoms[4] = atoms[4], atoms[2]
    ref.edit(structure=ref.structure)
    phase = ref.structure.phases[0]
    assert [a.label for a in phase.atoms] == ["Pb1", "S2", "O5", "O4", "O3"]
    assert _named(phase, phase.restraints[0]) == KINDS[kind]
    model = compile_model(ref.structure, INSTRUMENT, _pattern(ref), mode="rietveld")
    (item,) = model.restraints.items
    named = {p.split(".")[3] for p in _item_paths(item) if ".atoms." in p}
    assert named == set(KINDS[kind])


def test_an_atom_removed_in_place_is_named_at_the_fit(pbso4):
    ref = _refinement(pbso4, _restraint("bond", ["S2", "O5"]))
    data = _pattern(ref)
    del ref.structure.phases[0].atoms[4]
    with pytest.raises(ValueError, match="restraint 0 .bond. names atom 'O5' as atom_j, "
                                         "which the phase does not have; its "
                                         "atoms are 'Pb1', 'S2', 'O3', 'O4'"):
        compile_model(ref.structure, INSTRUMENT, data, mode="rietveld")


def test_an_edit_that_moves_no_atom_leaves_the_restraints_alone(pbso4):
    """The common case: a value edit.  The list is the same object's equal, and the
    restraints the caller edited in place are kept as the caller left them."""
    ref = _refinement(pbso4, _restraint("bond", ["S2", "O5"]))
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].restraints[0] = _restraint("bond", ["S2", "O4"])
    _edit_quietly(ref, candidate)
    phase = ref.structure.phases[0]
    assert [_named(phase, r) for r in phase.restraints] == [["S2", "O4"]]


def test_a_new_restraint_on_an_atom_it_lacks_refuses_the_edit(pbso4):
    """A restraint the caller wrote for the new structure, naming an atom it lacks,
    is the caller's mistake to see now, not a dropped line or a later ``IndexError``."""
    ref = _refinement(pbso4)
    candidate = _removed(ref, "O5")
    candidate.phases[0].restraints.append(BondRestraint(atom_i="S2", atom_j="O5",
                                                        target=1.47, sigma=0.01))
    with pytest.raises(ValueError, match="refused rather than recorded.*'O5' as atom_j"):
        ref.edit(structure=candidate)
    assert len(ref.structure.phases[0].atoms) == 5                     # untouched


def test_a_value_restraint_off_any_atom_passes_unchanged(pbso4):
    ref = _refinement(pbso4, ValueRestraint(path="phases.0.scale", target=1.0, sigma=0.1))
    _edit_quietly(ref, _removed(ref, "O3"))
    assert ref.structure.phases[0].restraints[0].path == "phases.0.scale"


def test_a_value_restraint_follows_its_phase_when_a_phase_is_inserted_ahead(pbso4):
    """A value restraint's path is a whole-model path.  A second phase put ahead of
    PbSO₄ makes it phase 1, matched by name, and the path moves with it, while the
    bond restraint's atom labels stay as they were."""
    value = ValueRestraint(path="phases.0.atoms.O5.biso", target=0.5, sigma=0.1)
    ref = _refinement(pbso4, value, _restraint("bond", ["S2", "O5"]))
    other = pbso4.model_copy(update={"name": "PBSO4-B", "restraints": []}, deep=True)
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases.insert(0, other)
    _edit_quietly(ref, candidate)
    moved = ref.structure.phases[1]
    assert moved.name == pbso4.name
    assert moved.restraints[0].path == "phases.1.atoms.O5.biso"
    assert _named(moved, moved.restraints[1]) == ["S2", "O5"]
    assert ref.structure.phases[0].restraints == []


@pytest.mark.parametrize("kind", ["tether", "anti-bump"])
def test_a_one_sided_restraint_on_no_atom_refuses_the_edit(pbso4, kind):
    """``Phase`` checked bond, angle, planarity and torsion indices when built, and not
    these two.  The edit checks them, and since WP-2140 construction does too.  A
    stored document skips the check, so a saved history whose node holds one, which
    an edit accepted before, still opens."""
    ref = _refinement(pbso4)
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].restraints.append(
        _restraint(kind, ["S2", "O5"]).model_copy(update={"atom_j": "O7"}))
    with pytest.raises(ValueError, match="refused rather than recorded.*'O7' as atom_j"):
        ref.edit(structure=candidate)
    with pytest.raises(ValueError, match="'O7' as atom_j"):
        rx.Phase.model_validate(candidate.phases[0].model_dump())
    rx.Phase.model_validate(candidate.phases[0].model_dump(),
                            context=STORED_DOCUMENT)                  # still opens


def test_a_value_restraint_on_an_atom_the_model_lacks_refuses_the_edit(pbso4):
    ref = _refinement(pbso4)
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].restraints.append(
        ValueRestraint(path="phases.0.atoms.X9.biso", target=0.5, sigma=0.1))
    with pytest.raises(ValueError, match="refused rather than recorded.*phases.0.atoms.X9.biso"):
        ref.edit(structure=candidate)
    with pytest.raises(ValueError, match=r"phases\.0\.atoms\.X9\.biso"):
        Structure.model_validate(candidate.model_dump())
    Structure.model_validate(candidate.model_dump(),
                             context=STORED_DOCUMENT)                 # still opens


# ------------------------------------------------------------ the other atom-indexed records


def test_distortion_mode_rows_follow_their_atoms_through_a_swap():
    """``DistortionModes.base`` and each mode's ``vectors`` hold one row per atom in
    order (WP-1419).  Before WP-2121 a swap gave each atom the other's base and
    displacement, and the table refused the edit for a coordinate drift the edit
    never made.  The rows now follow their atoms, and the mode still moves O2."""
    from tests.test_distortion_block import _instrument, _phase
    phase = _phase()
    ref = rx.Refinement(Structure(phases=[phase]), _instrument(), history=False)
    before = {a.label: (a.x.value, a.y.value, a.z.value) for a in ref.structure.phases[0].atoms}
    candidate = ref.structure.model_copy(deep=True)
    atoms = candidate.phases[0].atoms
    atoms[0], atoms[3] = atoms[3], atoms[0]                           # Ta <-> O2
    _edit_quietly(ref, candidate)
    moved = ref.structure.phases[0]
    modes = moved.distortion_modes
    assert [a.label for a in moved.atoms] == ["O2", "Na", "O1", "Ta"]
    assert modes.base[0] == phase.distortion_modes.base[3]
    assert modes.modes[0].vectors[0] != (0.0, 0.0, 0.0)
    assert modes.modes[0].vectors[3] == (0.0, 0.0, 0.0)
    rx.Refinement(ref.structure, _instrument(), history=False).parameters()
    after = {a.label: (a.x.value, a.y.value, a.z.value) for a in moved.atoms}
    assert after == pytest.approx(before)


def test_removing_an_atom_a_mode_record_covers_refuses_the_edit():
    """A mode record states every atom; one fewer atom is a different child, and
    the record cannot be cut down to it without changing what each mode means."""
    from tests.test_distortion_block import _instrument, _phase
    ref = rx.Refinement(Structure(phases=[_phase()]), _instrument(), history=False)
    candidate = ref.structure.model_copy(deep=True)
    del candidate.phases[0].atoms[1]
    with pytest.raises(ValueError, match="refused rather than recorded.*base positions"):
        ref.edit(structure=candidate)


def test_a_rigid_body_follows_a_swap_by_label_and_refuses_losing_an_atom(pbso4):
    """A body names its atoms by label, so a swap leaves it right.  Removing one of
    its atoms in place was accepted before WP-2121; the phase's own body check
    now runs at the edit."""
    from rietx.crystallography.bodies import body_from_atoms
    phase = pbso4.model_copy(deep=True)
    for atom in phase.atoms[1:]:
        for c in (atom.x, atom.y, atom.z):
            c.vary = False                                            # the body's
    phase.rigid_bodies = [body_from_atoms(phase, ["S2", "O3", "O4", "O5"], "SO4", origin="S2")]
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)
    _edit_quietly(ref, _swapped(ref, "Pb1", "O4"))
    assert ref.structure.phases[0].rigid_bodies[0].atoms == ["S2", "O3", "O4", "O5"]
    with pytest.raises(ValueError, match="refused rather than recorded.*'O4'"):
        ref.edit(structure=_removed(ref, "O4"))


# ------------------------------------------------------------ the series' prepare hook


def test_a_series_prepare_that_removes_an_atom_moves_the_restraints_with_it(pbso4):
    """``prepare`` edits each pattern's copy of the declared structure, and a hook
    that drops O3 shifted every restraint after it, as ``edit`` did."""
    from rietx.sequential import SequentialRefinement
    from rietx.strategy.staged import RefinementPlan
    ref = _refinement(pbso4, _restraint("bond", ["S2", "O5"]))
    data = _pattern(ref)
    seen: list[list[str]] = []

    def prepare(index, data, structure, instrument):
        del structure.phases[0].atoms[2]                              # O3

    def constrain(index, built):
        phase = built.structure.phases[0]
        seen.append(_named(phase, phase.restraints[0]))

    chain = SequentialRefinement(ref.structure, INSTRUMENT)
    plan = RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"], max_iter=3)])
    chain.fit([data], plan=plan, prepare=prepare, constrain=constrain)
    assert seen and all(s == ["S2", "O5"] for s in seen)


# ------------------------------------------------------------ the text document's tie refusal


def test_the_tie_refusal_names_where_each_tie_comes_from(tmp_path):
    """The read-only reason said every tie came from the crystal system or the
    site symmetry, which sends the author of a user tie looking in the wrong place.
    A user tie now names the verbs that change it; a symmetry tie keeps its reason."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import synthesize
    from tests.test_textdoc import _edit, _project
    project = _project(tmp_path / "doc.rex", _write_xye(tmp_path / "p.xye", synthesize()))
    project.refinement.tie("phases.0.atoms.B.occ", "phases.0.atoms.La.occ", scale=-1.0,
                           offset=1.0)
    text = td.render(project)

    def refusal(path: str, line: str) -> str:
        _, errors = td.changes(td.parse(_edit(text, path, line)), project)
        (message,) = [e.message for e in errors if e.message.startswith("tie on")]
        return message

    user = refusal("atoms.B.occ", "  atoms.B.occ  0  min 0  = 1·phases.0.atoms.La.occ")
    assert "ref.untie" in user and "crystal system" not in user
    symmetry = refusal("cell.b", "  cell.b  4.1606  = 2·phases.0.cell.a")
    assert "crystal system" in symmetry and "ref.untie" not in symmetry


def _two_phases(pbso4, *rows) -> rx.Refinement:
    first, second = pbso4.model_copy(deep=True), pbso4.model_copy(deep=True)
    first.name, second.name = "first", "second"
    second.restraints = [ValueRestraint(path="phases.1.cell.a", target=8.48, sigma=0.01)]
    return rx.Refinement(Structure(phases=[first, second], restraints=list(rows)), INSTRUMENT)


def test_removing_a_phase_says_which_ties_and_restraints_changed_path(pbso4):
    """Every ``phases.1.`` path reads ``phases.0.`` once the phase ahead goes.  The
    constraints land on the right phase, and one warning says where each went (WP-2140)."""
    row = LinearRestraint(terms=[("phases.1.atoms.O4.biso", 1.0),
                                 ("phases.1.atoms.O5.biso", -1.0)], target=0.0, sigma=0.1)
    ref = _two_phases(pbso4, row)
    ref.tie("phases.1.atoms.O3.biso", "phases.1.atoms.O4.biso")
    ref.set_vary("phases.1.cell.b", False)
    candidate = ref.structure.model_copy(deep=True)
    del candidate.phases[0]
    with pytest.warns(UserWarning) as said:
        ref.edit(structure=candidate)
    assert len(said) == 1
    text = str(said[0].message)
    assert text.startswith("3 constraint(s) followed what they name")
    assert "the value restraint on phases.1.cell.a is now on phases.0.cell.a" in text
    assert ("on phases.1.atoms.O4.biso, phases.1.atoms.O5.biso is now on "
            "phases.0.atoms.O4.biso, phases.0.atoms.O5.biso") in text
    assert ("the tie phases.1.atoms.O3.biso = 1\N{MIDDLE DOT}phases.1.atoms.O4.biso is now "
            "phases.0.atoms.O3.biso = 1\N{MIDDLE DOT}phases.0.atoms.O4.biso") in text
    assert said[0].filename == __file__
    # a fix is the parameter's own setting: it moved, and is not listed
    assert ref.structure.phases[0].cell.b.vary is False and "cell.b" not in text


def test_two_phases_that_trade_places_each_name_their_own_tie(pbso4):
    """Each tie takes the path the other had, and the warning keeps the two apart."""
    ref = _two_phases(pbso4)
    ref.tie("phases.0.atoms.O3.biso", "phases.0.atoms.O4.biso")
    ref.tie("phases.1.atoms.O3.biso", "phases.1.atoms.O5.biso")
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases.reverse()
    with pytest.warns(UserWarning) as said:
        ref.edit(structure=candidate)
    text = str(said[0].message)
    for old, new, on in (("0", "1", "O4"), ("1", "0", "O5")):
        assert re.search(rf"the tie phases\.{old}\.atoms\.O3\.biso = 1.phases\.{old}\.atoms\.{on}\.biso "
                         rf"is now phases\.{new}\.atoms\.O3\.biso = 1.phases\.{new}\.atoms\.{on}\.biso",
                         text)


def test_an_edit_that_moves_no_constraint_s_path_says_nothing(pbso4):
    """The phase behind goes, or an atom no constraint names is renamed."""
    ref = _two_phases(pbso4)
    ref.tie("phases.0.atoms.O3.biso", "phases.0.atoms.O4.biso")
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[0].label = "Pb9"
    _edit_quietly(ref, candidate)


def test_a_tie_on_a_renamed_atom_is_named(pbso4):
    ref = _refinement(pbso4)
    ref.tie("phases.0.atoms.O3.biso", "phases.0.atoms.O5.biso")
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[4].label = "O5a"
    with pytest.warns(UserWarning, match=r"is now phases\.0\.atoms\.O3\.biso = 1.*O5a\.biso"):
        ref.edit(structure=candidate)


#: what can name O5, one per kind that is carried its own way
REFERENCES = ["bond", "value", "linear", "formula", "tie", "tie source", "formula tie"]
_O5 = "phases.0.atoms.O5.biso"


def _naming(pbso4, kind: str, label: str = "O5") -> rx.Refinement:
    """PbSO₄ with one reference of ``kind`` to the atom ``label``."""
    path, other = _O5.replace("O5", label), "phases.0.atoms.S2.biso"
    phase, rows = pbso4.model_copy(deep=True), []
    if kind == "bond":
        phase.restraints = [_restraint("bond", ["S2", label])]
    elif kind == "value":
        phase.restraints = [ValueRestraint(path=path, target=0.5, sigma=0.1)]
    elif kind == "linear":
        rows = [LinearRestraint(terms=[(path, 1.0), (other, 1.0)], target=1.0, sigma=0.1)]
    elif kind == "formula":
        rows = [ExpressionRestraint(expression="max(0, b - 2)", paths={"b": path}, sigma=0.1)]
    ref = rx.Refinement(Structure(phases=[phase], restraints=rows), INSTRUMENT, history=False)
    if kind == "tie":
        ref.tie(path, other)
    elif kind == "tie source":
        ref.tie(other, path)
    elif kind == "formula tie":
        ref.add_variable("b", 0.5)
        ref.tie(path, expression="2 * b")
    return ref


def _names(ref: rx.Refinement) -> list[str]:
    """The labels ``ref``'s one reference names, S2 apart."""
    phase, rows = ref.structure.phases[0], ref.structure.restraints
    paths = [p for t, s in ref._ties.items() for p in (t, *s.sources)]
    paths += [p for r in rows for p in r._named_paths()]
    labels = [p.split(".")[3] for p in paths if ".atoms." in p]
    labels += [x for r in phase.restraints for x in _named(phase, r)]
    return [x for x in labels if x != "S2"]


def _new(atoms, label="Pb9"):
    atom = atoms[0].model_copy(deep=True)
    atom.label, atom.y.value, atom.occ.value = label, 0.6, 0.01
    return atom


def _place(atoms, label: str) -> int:
    return [a.label for a in atoms].index(label)


def _rename_and_append(atoms):
    atoms[_place(atoms, "O5")].label = "X9"
    atoms.append(_new(atoms))


def _rename_and_insert_before(atoms):
    atoms[_place(atoms, "O5")].label = "X9"
    atoms.insert(0, _new(atoms))


def _rename_and_remove(atoms):
    atoms[_place(atoms, "O5")].label = "X9"
    del atoms[_place(atoms, "O3")]


def _rename_remove_and_append(atoms):
    """As long as before, with Pb9 at the place O5 had."""
    atoms[_place(atoms, "O5")].label = "X9"
    del atoms[_place(atoms, "O4")]
    atoms.append(_new(atoms))


def _rename_two_and_trade_places(atoms):
    i, j = _place(atoms, "O4"), _place(atoms, "O5")
    atoms[i].label, atoms[j].label = "X8", "X9"
    atoms[i], atoms[j] = atoms[j], atoms[i]


@pytest.mark.parametrize("change", [_rename_and_append, _rename_and_insert_before, _rename_and_remove,
                                    _rename_remove_and_append, _rename_two_and_trade_places])
@pytest.mark.parametrize("kind", REFERENCES)
def test_a_reference_follows_an_atom_renamed_beside_another_change(pbso4, kind, change):
    """X9 holds all that O5 held, so it is O5.  A tie and a restraint on a path were dropped
    and a bond refused the edit; where the list kept its length each moved to Pb9."""
    ref = _naming(pbso4, kind)
    candidate = ref.structure.model_copy(deep=True)
    change(candidate.phases[0].atoms)
    with pytest.warns(UserWarning, match="followed what they name.*X9"):
        ref.edit(structure=candidate)
    assert _names(ref) == ["X9"]


def _replaced_at_its_place(atoms):
    atoms[_place(atoms, "O5")] = _new(atoms)


def _replaced_in_front(atoms):
    del atoms[_place(atoms, "O5")]
    atoms.insert(0, _new(atoms))


def _renamed_and_moved(atoms):
    atom = atoms[_place(atoms, "O5")]
    atom.label, atom.x.value = "X9", atom.x.value + 0.001
    atoms.append(_new(atoms))


def _split_in_two(atoms):
    j = _place(atoms, "O5")
    atoms[j].label = "O5a"
    atoms.append(atoms[j].model_copy(deep=True, update={"label": "O5b"}))


@pytest.mark.parametrize("change", [_replaced_at_its_place, _replaced_in_front, _renamed_and_moved,
                                    _split_in_two])
@pytest.mark.parametrize("kind", REFERENCES)
def test_an_edit_that_may_have_renamed_or_removed_the_atom_is_refused(pbso4, kind, change):
    """Nothing says which new atom is O5, if any, so no kind is dropped and none is moved."""
    ref = _naming(pbso4, kind)
    before = ref.structure.model_copy(deep=True)
    candidate = ref.structure.model_copy(deep=True)
    change(candidate.phases[0].atoms)
    with pytest.raises(ValueError, match="takes 'O5' out.* names 'O5'.*Make one change per edit"):
        ref.edit(structure=candidate)
    assert _names(ref) == ["O5"] and ref.structure == before


@pytest.mark.parametrize("kind", REFERENCES)
def test_a_reference_stays_with_its_label_when_two_labels_are_swapped(pbso4, kind):
    """Both labels still name an atom, and the label is the atom's name (Yue, 2026-11-09)."""
    ref = _naming(pbso4, kind)
    candidate = ref.structure.model_copy(deep=True)
    atoms = candidate.phases[0].atoms
    atoms[2].label, atoms[4].label = "O5", "O3"
    atoms.append(_new(atoms))
    _edit_quietly(ref, candidate)
    assert _names(ref) == ["O5"]


@pytest.mark.parametrize("kind", REFERENCES)
def test_a_reference_stays_with_its_label_when_another_atom_takes_it(pbso4, kind):
    """O5 becomes X9 and O4 becomes O5 in one edit: the label O5 still names an atom."""
    ref = _naming(pbso4, kind)
    candidate = ref.structure.model_copy(deep=True)
    atoms = candidate.phases[0].atoms
    atoms[4].label, atoms[3].label = "X9", "O5"
    _edit_quietly(ref, candidate)
    assert _names(ref) == ["O5"]


@pytest.mark.parametrize("kind", REFERENCES)
def test_two_atoms_on_one_site_are_told_by_what_they_hold(pbso4, kind):
    """Pb and Ba share a site, and both take new labels in the other order beside a new atom."""
    phase = pbso4.model_copy(deep=True)
    phase.atoms[0].occ.value = 0.5
    phase.atoms.insert(1, phase.atoms[0].model_copy(deep=True, update={"label": "Ba1", "species": "Ba"}))
    ref = _naming(phase, kind, "Ba1")
    candidate = ref.structure.model_copy(deep=True)
    atoms = candidate.phases[0].atoms
    atoms[0].label, atoms[1].label = "M1", "M2"
    atoms[0], atoms[1] = atoms[1], atoms[0]
    atoms.insert(0, _new(atoms))
    with pytest.warns(UserWarning, match="followed what they name.*M2"):
        ref.edit(structure=candidate)
    assert _names(ref) == ["M2"]
    (named,) = (a for a in ref.structure.phases[0].atoms if a.label == "M2")
    assert named.species == "Ba"


@pytest.mark.parametrize("kind", REFERENCES)
@pytest.mark.parametrize("renamed", [True, False], ids=["renamed", "removed"])
def test_a_reference_to_an_atom_changed_in_place_is_refused(pbso4, kind, renamed):
    """The list was changed where it stands, so nothing says which it was.  A tie was
    dropped at the edit, and a fit ran without it."""
    ref = _naming(pbso4, kind)
    data = _pattern(ref)
    atoms = ref.structure.phases[0].atoms
    if renamed:
        atoms[4].label = "X9"
    else:
        del atoms[4]
    with pytest.raises(ValueError, match="O5"):
        ref.edit(structure=ref.structure)
    with pytest.raises(ValueError, match="O5"):
        ref.fit(data, plan=ONE_STAGE)
    with pytest.raises(ValueError, match="O5"):
        ref.run_stage(data, ONE_STAGE.stages[0])
    assert _names(ref) == ["O5"]
    if "tie" in kind:
        target, = ref._ties
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)      # the listing says it skips the tie
            ref.untie(target)
        ref.fit(data, plan=ONE_STAGE)


@pytest.mark.parametrize("kind", REFERENCES)
@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside an arrival"])
def test_a_renamed_atom_the_edit_also_merges_keeps_its_reference(pbso4, kind, beside):
    """A fit may leave O4 within the merge's reach of the mirror, and the next edit
    moves it there.  That move is the package's, so O4 is still only renamed."""
    ref = _naming(pbso4, kind, "O4")
    ref.structure.phases[0].atoms[3].y.value = 0.2501
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[3].label = "X9"
    if beside:
        candidate.phases[0].atoms.append(_new(candidate.phases[0].atoms))
    with pytest.warns(UserWarning, match="followed what they name.*X9"):
        ref.edit(structure=candidate)
    assert _names(ref) == ["X9"]
    assert ref.structure.phases[0].atoms[3].y.value == 0.25
    assert ref.structure.phases[0]._atoms_renamed is None


@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside an arrival"])
def test_a_renamed_atom_the_edit_also_merges_keeps_its_image(pbso4, beside):
    """The merge takes O4's orbit from 8 operations to 4.  The code counts in the
    group's list, so it names the same image after it (WP-2435)."""
    phase = pbso4.model_copy(deep=True)
    phase.restraints = [BondRestraint(atom_i="S2", atom_j="O4", target=1.47, sigma=0.01,
                                      symmetry_j="6_555")]
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)
    ref.structure.phases[0].atoms[3].y.value = 0.2501
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[3].label = "X9"
    if beside:
        candidate.phases[0].atoms.append(_new(candidate.phases[0].atoms))
    with pytest.warns(UserWarning, match="followed what they name.*X9"):
        ref.edit(structure=candidate)
    (row,) = ref.structure.phases[0].restraints
    assert (row.atom_j, row.symmetry_j) == ("X9", "6_555")
    assert ref.structure.phases[0].atoms[3].y.value == 0.25


def test_a_renamed_atom_has_its_image_checked_when_the_group_changes(pbso4):
    """The check reads the old structure by the old label.  By the new one it found no
    such restraint, and passed."""
    phase = pbso4.model_copy(deep=True)
    phase.restraints = [BondRestraint(atom_i="S2", atom_j="O4", target=1.47, sigma=0.01,
                                      symmetry_j="2_555")]
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].space_group = "P m m m"
    candidate.phases[0].atoms[3].label = "X9"
    with pytest.raises(ValueError, match="names image '2_555' of atom 'X9', and the edit changed"):
        ref.edit(structure=candidate)


@pytest.mark.parametrize("kind", ["linear", "formula", "tie", "tie source", "formula tie"])
@pytest.mark.parametrize("change", ["removed", "swapped"])
def test_an_atom_lost_in_place_is_not_looked_for_in_another_phase(pbso4, kind, change):
    """Phase B has an O5 too, and takes phase 0's number in the edit."""
    ref = _naming(pbso4, kind)
    other = pbso4.model_copy(deep=True, update={"name": "other"})
    ref.edit(structure=ref.structure.model_copy(
        deep=True, update={"phases": [ref.structure.phases[0], other]}))
    ref.structure.phases[0].atoms[4].label = "X9"
    candidate = ref.structure.model_copy(deep=True)
    if change == "swapped":
        candidate.phases.reverse()
        with pytest.raises(ValueError, match="O5"):
            ref.edit(structure=candidate)
        assert _names(ref) == ["O5"]
        return
    del candidate.phases[0]
    with pytest.warns(UserWarning, match="dropped"):
        ref.edit(structure=candidate)
    assert _names(ref) == []


def test_a_placeholder_renamed_by_its_maker_keeps_its_tie(pbso4):
    """The GUI states the names it was typed, a bare cell's placeholder among them."""
    cell = [getattr(pbso4.cell, x).value for x in ("a", "b", "c", "alpha", "beta", "gamma")]
    ref = rx.Refinement(lebail_scaffold(pbso4.space_group, cell), INSTRUMENT, history=False)
    ref.tie("phases.0.atoms.X.biso", "phases.0.atoms.X.occ")
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[0].label = "Pb1"
    candidate.phases[0]._atoms_renamed = {"X": "Pb1"}
    with pytest.warns(UserWarning, match="followed what they name.*Pb1"):
        ref.edit(structure=candidate)
    assert list(ref._ties) == ["phases.0.atoms.Pb1.biso"]


def test_a_cell_put_in_place_of_the_atoms_drops_what_named_them(pbso4):
    """``lebail_scaffold``'s placeholder is no atom, so it is not O5 renamed."""
    ref = _naming(pbso4, "tie")
    cell = [getattr(pbso4.cell, x).value for x in ("a", "b", "c", "alpha", "beta", "gamma")]
    bare = lebail_scaffold(pbso4.space_group, cell, name=pbso4.name)
    with pytest.warns(UserWarning, match="no longer has"):
        ref.edit(structure=bare)
    assert not ref._ties


def test_a_series_prepare_that_renames_an_atom_keeps_its_restraint(pbso4):
    """The hook is handed the last pattern's values, so the atom it renames is
    compared with those and not with the declared ones."""
    ref = _naming(pbso4, "bond")
    data = _pattern(ref)
    named = []

    def prepare(index, pattern, structure, instrument):
        structure.phases[0].atoms[4].label = "X9"
        structure.phases[0].atoms.append(_new(structure.phases[0].atoms))

    def constrain(index, ref):
        named.append(_names(ref))

    series = rx.SequentialRefinement(ref.structure, INSTRUMENT, history=False)
    with pytest.warns(UserWarning, match="after prepare.*X9"):
        series.fit([data, data], plan=rx.RefinementPlan(stages=[
            rx.Stage("s", ["phases.0.scale", "phases.0.atoms.*.biso"], max_iter=3)]),
            prepare=prepare, constrain=constrain)
    assert named and all(n == ["X9"] for n in named)
