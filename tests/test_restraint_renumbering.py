"""A restraint follows its atoms when an edit renumbers them (WP-2121).

A geometric restraint names its atoms by site label (WP-2140), so an edit that
reorders, inserts or removes atoms leaves it on the atoms it was written for,
and only a rename or a removal touches it.  A ``ValueRestraint.path`` still
numbers its atom, and ``Refinement.edit`` renumbers it.  On PbSO₄ (Pb1 S2 O3 O4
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
    LinearRestraint,
    PlanarityRestraint,
    TetherRestraint,
    TorsionRestraint,
    ValueRestraint,
    restraint_atoms,
)

DATA = Path(__file__).parent / "data"
INSTRUMENT = rx.Instrument.constant_wavelength_neutron(1.5)
LABELS = ["Pb1", "S2", "O3", "O4", "O5"]


@pytest.fixture(scope="module")
def pbso4() -> rx.Phase:
    return to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0]


def _restraint(kind: str, on: list[str]):
    """A restraint of ``kind`` on the atoms labelled ``on``; a value restraint's path
    numbers its atom, as PbSO₄ lists them."""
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
    assert message.startswith("1 restraint(s) named an atom this model no longer has "
                              "and were dropped: ")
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
def test_a_rename_beside_a_removal_refuses_the_edit(pbso4, kind):
    """O5 is gone, O9 is new and the list is one shorter: O9 may be O5 renamed, and
    dropping the restraint would lose one its caller still wants."""
    ref = _refinement(pbso4, _restraint(kind, KINDS[kind]))
    candidate = _removed(ref, "O3")
    candidate.phases[0].atoms[-1].label = "O9"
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
