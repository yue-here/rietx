"""What names a phase stays on that phase, or the change is refused (WP-2429).

A path numbers its phase, so it is on another phase once the list changes.  An
edit matches phases as it matches atoms: by name, a renamed phase by all it
holds.  A tie or a restraint on a phase the edit may have renamed or replaced
refuses it, and one on a phase list changed in place refuses the next fit.
"""

from __future__ import annotations

import re
import warnings
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.schemas import PatternData, Structure
from rietx.schemas.structure import (
    AnisoU,
    BondRestraint,
    ExpressionRestraint,
    LinearRestraint,
    ValueRestraint,
    lebail_scaffold,
)

DATA = Path(__file__).parent / "data"
INSTRUMENT = rx.Instrument.constant_wavelength_neutron(1.5)
TWO_THETA = np.arange(20.0, 100.0, 0.1)
SCALES = rx.Stage("scale", ["phases.*.scale"], max_iter=2)
SIZE = "phases.1.lor_size"

#: what a caller can point at a phase with: on B, in a two-phase model A, B
DECLARED = ["tie", "tie source", "formula tie", "linear", "formula", "value", "value in A"]


def _phase(name: str, a: float, species: str) -> rx.Phase:
    def p(value):
        return rx.Parameter(value=value)

    def atom(label, species, x):
        return rx.Atom(label=label, species=species, x=p(x), y=p(x), z=p(x), occ=p(1.0),
                       biso=p(1.0))

    return rx.Phase(
        name=name, space_group="P m -3 m", scale=p(1.0),
        cell=rx.Cell(a=p(a), b=p(a), c=p(a), alpha=p(90.0), beta=p(90.0), gamma=p(90.0)),
        atoms=[atom(species + "1", species, 0.0), atom("O1", "O", 0.5)])


def _c() -> rx.Phase:
    return _phase("C", 4.4, "Pb")


def _model(kind: str = "", **kw) -> rx.Refinement:
    """Phases A and B with one reference of ``kind`` to B."""
    a, b = _phase("A", 4.0, "La"), _phase("B", 3.6, "Ni")
    rows = []
    if kind == "linear":
        rows = [LinearRestraint(terms=[(SIZE, 1.0), ("phases.0.lor_size", -1.0)], target=0.0,
                                sigma=0.1)]
    elif kind == "formula":
        rows = [ExpressionRestraint(expression="max(0, b - 2)", paths={"b": SIZE}, sigma=0.1)]
    elif kind.startswith("value"):
        (a if kind == "value in A" else b).restraints = [
            ValueRestraint(path=SIZE, target=0.5, sigma=0.1)]
    ref = rx.Refinement(Structure(phases=[a, b], restraints=rows), INSTRUMENT,
                        **{"history": False, **kw})
    if kind == "tie":
        ref.tie(SIZE, "phases.0.lor_size")
    elif kind == "tie source":
        ref.tie("phases.0.lor_size", SIZE)
    elif kind == "formula tie":
        ref.add_variable("v", 0.01)
        ref.tie(SIZE, expression="2 * v")
    return ref


def _names(ref: rx.Refinement) -> set[str]:
    """The phases the references name, by name."""
    s = ref.structure
    paths = [p for t, spec in ref._ties.items() for p in (t, *spec.sources)]
    paths += [p for r in s.restraints for p in r._named_paths()]
    paths += [r.path for phase in s.phases for r in phase.restraints]
    return {s.phases[int(p.split(".")[1])].name for p in paths if p.startswith("phases.")}


def _pattern(ref: rx.Refinement) -> PatternData:
    y = 100.0 + 1e3 * np.asarray(ref.predict(TWO_THETA))
    return PatternData(two_theta=TWO_THETA.tolist(), intensity=y.tolist(),
                       sigma=np.sqrt(y).tolist())


def _edit(ref: rx.Refinement, change) -> list[str]:
    """``change`` made on a copy's phase list and taken by ``edit``; what it warned."""
    candidate = ref.structure.model_copy(deep=True)
    change(candidate.phases)
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        ref.edit(structure=candidate)
    return [str(w.message) for w in said]


def _rename(phases):
    phases[1].name = "X"


def _rename_and_append(phases):
    phases[1].name = "X"
    phases.append(_c())


def _rename_and_insert_in_front(phases):
    phases[1].name = "X"
    phases.insert(0, _c())


def _insert_in_front(phases):
    phases.insert(0, _c())


def _trade_places(phases):
    phases.reverse()


def _replace(phases):
    phases[1] = _c()


def _replace_in_front(phases):
    del phases[1]
    phases.insert(0, _c())


def _rename_and_change(phases):
    phases[1].name = "X"
    phases[1].scale.value = 2.0


def _split_in_two(phases):
    phases[1:] = [phases[1].model_copy(deep=True, update={"name": n}) for n in ("X", "Y")]


@pytest.mark.parametrize("kind", DECLARED)
@pytest.mark.parametrize("change, name", [
    (_rename, "X"), (_rename_and_append, "X"), (_rename_and_insert_in_front, "X"),
    (_insert_in_front, "B"), (_trade_places, "B")])
def test_a_reference_follows_its_phase(kind, change, name):
    ref = _model(kind)
    _edit(ref, change)
    assert name in _names(ref) and _names(ref) <= {"A", name}


@pytest.mark.parametrize("kind", [k for k in DECLARED if k != "value"])
@pytest.mark.parametrize("change", [_replace, _replace_in_front, _rename_and_change,
                                    _split_in_two])
def test_an_edit_that_may_have_renamed_or_removed_the_phase_is_refused(kind, change):
    """Put C where B was and the tie on B was on C, with no word said."""
    ref = _model(kind)
    before = ref.structure.model_dump_json()
    with pytest.raises(ValueError, match="names 'B'.*one change per edit"):
        _edit(ref, change)
    assert ref.structure.model_dump_json() == before and "B" in _names(ref)


@pytest.mark.parametrize("change", [_replace, _replace_in_front, _rename_and_change])
def test_what_nothing_names_may_be_replaced(change):
    """A phase swapped for another structure, with nothing declared on it."""
    ref = _model()
    assert _edit(ref, change) == []


@pytest.mark.parametrize("change", [_replace, _replace_in_front])
def test_a_phase_replaced_takes_its_own_restraints_along(change):
    ref = _model("value")
    _edit(ref, change)
    assert _names(ref) == set()


@pytest.mark.parametrize("kind", DECLARED)
def test_two_edits_make_the_change_one_edit_refuses(kind):
    """What the refusal says to do, for a rename and a change in one."""
    ref = _model(kind)
    _edit(ref, _rename)

    def change(phases):
        phases[1].scale.value = 2.0

    _edit(ref, change)
    assert "X" in _names(ref)


@pytest.mark.parametrize("kind", [k for k in DECLARED if k != "value"])
def test_a_reference_to_a_removed_phase_is_dropped_and_named(kind):
    ref = _model(kind)

    def change(phases):
        del phases[1]

    said = _edit(ref, change)
    assert _names(ref) == set()
    assert len(said) == 1 and "this model no longer has" in said[0] and SIZE in said[0]


@pytest.mark.parametrize("kind", [k for k in DECLARED if k != "value"])
def test_a_bare_cell_in_a_phases_place_drops_what_named_it(kind):
    """Indexing's cell is not the model renamed, and taking it is not refused."""
    ref = _model(kind)

    def change(phases):
        phases[1] = lebail_scaffold("P m -3 m", (3.6, 3.6, 3.6, 90.0, 90.0, 90.0),
                                    name="indexed").phases[0]

    said = _edit(ref, change)
    assert _names(ref) == set() and any("were dropped" in s for s in said)


def test_the_free_set_follows_its_phase():
    ref = _model()
    ref._free_paths = [SIZE]
    _edit(ref, _rename_and_insert_in_front)
    assert ref._free_paths == ["phases.2.lor_size"]


# -- a phase list changed in place ---------------------------------------------

def _remove(phases):
    del phases[1]


@pytest.mark.parametrize("kind", DECLARED)
@pytest.mark.parametrize("verb", ["fit", "run_stage", "edit", "tie"])
@pytest.mark.parametrize("change", [_insert_in_front, _trade_places,
                                    _rename_and_insert_in_front])
def test_a_reference_the_list_moved_away_from_is_refused(kind, verb, change):
    """Each of these fitted with the constraint on another phase."""
    ref = _model(kind)
    data = _pattern(ref)
    change(ref.structure.phases)
    call = {"fit": lambda: ref.fit(data, plan=rx.RefinementPlan(stages=[SCALES])),
            "run_stage": lambda: ref.run_stage(data, SCALES),
            "edit": lambda: ref.edit(structure=ref.structure),
            "tie": lambda: ref.tie("phases.0.gauss_size", "phases.1.gauss_size")}[verb]
    with pytest.raises(ValueError, match="the phase list was changed in place"):
        call()


@pytest.mark.parametrize("kind", [k for k in DECLARED if k != "value"])
@pytest.mark.parametrize("change", [_remove, _replace])
def test_a_reference_to_a_phase_lost_in_place_is_refused(kind, change):
    """A tie on a last phase taken out was skipped with a warning, and the fit ran."""
    ref = _model(kind)
    data = _pattern(ref)
    change(ref.structure.phases)
    with pytest.raises(ValueError, match=f"names phase 'B' as {re.escape('phases.1')}"):
        ref.run_stage(data, SCALES)


@pytest.mark.parametrize("kind", DECLARED)
def test_a_phase_renamed_or_changed_in_place_keeps_its_reference(kind):
    ref = _model(kind)
    data = _pattern(ref)
    ref.structure.phases[1].name = "X"
    ref.structure.phases[1].scale.value = 1.1
    ref.structure.phases.append(_c())
    ref.run_stage(data, SCALES)
    assert "X" in _names(ref) and "C" not in _names(ref)


def test_an_untied_reference_no_longer_refuses():
    """The way out the message names."""
    ref = _model("tie")
    data = _pattern(ref)
    _trade_places(ref.structure.phases)
    with pytest.raises(ValueError, match=r"untie\('phases.1.lor_size'\)"):
        ref.run_stage(data, SCALES)
    ref.untie(SIZE)
    ref.run_stage(data, SCALES)
    ref.tie("phases.0.lor_size", "phases.1.lor_size")
    assert _names(ref) == {"A", "B"}


@pytest.mark.parametrize("verb", [
    lambda ref: ref.set_values({"phases.0.scale": 1.1}),
    lambda ref: ref.set_vary("phases.0.scale", True),
    lambda ref: ref.hold("phases.0.scale"),
    lambda ref: ref.add_variable("w", 1.0)])
@pytest.mark.parametrize("kind", ["tie", "linear"])
def test_no_step_records_a_reference_on_another_phase(verb, kind):
    """The step was recorded, and a checkout of it fitted with the tie on C."""
    ref = _model(kind, history=True)
    data = _pattern(ref)
    ref.run_stage(data, SCALES)
    last = ref._head_id
    _insert_in_front(ref.structure.phases)
    with pytest.raises(ValueError, match="the phase list was changed in place"):
        verb(ref)
    assert ref._head_id == last
    ref.checkout(last)
    ref.run_stage(data, SCALES)
    assert _names(ref) == {"A", "B"}


def test_the_refusal_names_every_tie_to_release():
    ref = _model("tie", history=True)
    ref.tie("phases.1.gauss_size", "phases.0.gauss_size")
    data = _pattern(ref)
    ref.run_stage(data, SCALES)
    _insert_in_front(ref.structure.phases)
    both = ["phases.1.lor_size", "phases.1.gauss_size"]
    for call in (lambda: ref.run_stage(data, SCALES), lambda: ref.untie(both[0])):
        with pytest.raises(ValueError, match=re.escape(f"untie({both!r})")):
            call()
    assert list(ref._ties) == both
    ref.untie(both)
    ref.run_stage(data, SCALES)


def test_a_restraint_on_the_same_path_can_be_written_for_the_new_phase():
    """The way out the message names, where the path reads as it did."""
    ref = _model("linear")
    data = _pattern(ref)
    _replace(ref.structure.phases)
    rows = list(ref.structure.restraints)
    with pytest.raises(ValueError, match="Take it out of the structure"):
        ref.run_stage(data, SCALES)
    ref.structure.restraints.clear()
    changed = ref.structure.model_copy(deep=True)
    changed.restraints = rows
    ref.edit(structure=changed)
    ref.run_stage(data, SCALES)
    assert _names(ref) == {"A", "C"}


def test_a_restraint_written_after_the_change_is_taken_as_written():
    ref = _model()
    data = _pattern(ref)
    _trade_places(ref.structure.phases)
    ref.structure.restraints.append(
        LinearRestraint(terms=[("phases.0.lor_size", 1.0)], target=0.0, sigma=0.1))
    ref.run_stage(data, SCALES)
    assert _names(ref) == {"B"}


def test_two_phases_of_one_name_are_told_apart_in_place():
    a, b = _phase("A", 4.0, "La"), _phase("A", 3.6, "Ni")
    ref = rx.Refinement(Structure(phases=[a, b]), INSTRUMENT, history=False)
    ref.tie(SIZE, "phases.0.lor_size")
    ref.structure = ref.structure.model_copy(deep=True)
    assert ref._phases_moved() == {}
    _trade_places(ref.structure.phases)
    assert set(ref._phases_moved().values()) in ({"phases.0", "phases.1"}, set())


# -- recorded intensities, history and a series --------------------------------

@pytest.mark.parametrize("mode", ["lebail", "pawley"])
@pytest.mark.parametrize("how", ["edit", "in place"])
def test_recorded_intensities_stay_with_their_phase(mode, how):
    """A's intensities started the phase put in front of it."""
    ref = _model(history=True)
    ref.fit(_pattern(ref), mode=mode, plan=rx.RefinementPlan(
        stages=[rx.Stage("bg", ["instrument.background.*"], max_iter=2)]))
    ref.checkout(ref._head_id)

    def by_name():
        return {ref.structure.phases[r.phase_index].name: sum(r.intensity)
                for r in ref._pending_reflections}

    before = by_name()
    assert set(before) == {"A", "B"}
    if how == "edit":
        _edit(ref, _insert_in_front)
    else:
        _insert_in_front(ref.structure.phases)
        ref._settle_phases()
    assert by_name() == before


def _branched(change):
    """A refinement at ``change``, and the step of a branch that moved B's size alone."""
    ref = _model(history=True)
    data = _pattern(ref)
    ref.run_stage(data, SCALES)
    shared = ref._head_id
    ref.run_stage(data, rx.Stage("size", [SIZE], max_iter=2))
    ref.set_values({SIZE: 0.25})
    other = ref._head_id
    ref.checkout(shared)
    _edit(ref, change)
    # a fit since leaves no phase holding what it held
    ref.run_stage(data, SCALES)
    return ref, data, other


def _sizes(ref) -> dict[str, float]:
    return {p.name: p.lor_size.value for p in ref.structure.phases}


@pytest.mark.parametrize("change, name", [(_rename_and_insert_in_front, "X"),
                                          (_trade_places, "B")])
def test_a_merge_reads_a_value_onto_its_own_phase(change, name):
    ref, _, other = _branched(change)
    ref.merge(other, prefer="ours")
    sizes = _sizes(ref)
    assert sizes.pop(name) == 0.25 and set(sizes.values()) == {0.0}


def test_a_merge_gives_a_new_phase_nothing():
    ref, _, other = _branched(_replace)
    with pytest.warns(UserWarning, match=r"left out values .* phases\.1\.lor_size"):
        ref.merge(other, prefer="ours")
    assert _sizes(ref) == {"A": 0.0, "C": 0.0}


def test_a_merge_names_a_phase_only_the_other_side_has():
    ref = _model(history=True)
    data = _pattern(ref)
    ref.run_stage(data, SCALES)
    shared = ref._head_id
    _edit(ref, lambda phases: phases.append(_c()))
    other = ref._head_id
    ref.checkout(shared)
    ref.set_values({SIZE: 0.25})
    with pytest.warns(UserWarning, match=r"no such parameter: phases\.2\.\* \('C'\)\. The"):
        ref.merge(other, prefer="ours")
    assert [p.name for p in ref.structure.phases] == ["A", "B"]


def _merged(ours, theirs, prefer="ours", start=None) -> tuple[rx.Refinement, list[str]]:
    """A merge of two branches from one fitted step, and what it warned."""
    ref = _model(history=True)
    if start is not None:
        start(ref.structure.phases[1])
    ref.run_stage(_pattern(ref), SCALES)
    shared = ref._head_id
    theirs(ref)
    other = ref._head_id
    ref.checkout(shared)
    ours(ref)
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always", UserWarning)
        ref.merge(other, prefer=prefer)
    return ref, [str(w.message) for w in said]


def _tie_size(ref):
    ref.tie(SIZE, "phases.0.lor_size", scale=0.5)       # both 0, so the tie moves no value


def _tie_size_by_formula(ref):
    ref.add_variable("v", 0.0)
    ref.tie(SIZE, expression="2 * v")


@pytest.mark.parametrize("prefer", ["ours", "theirs"])
@pytest.mark.parametrize("tied", [_tie_size, _tie_size_by_formula])
def test_a_merge_names_a_value_that_a_tie_of_the_preferred_side_sets(prefer, tied):
    """The value went onto the tied size, and the next verb wrote the tie's over it in silence."""
    sides = [tied, lambda ref: ref.set_values({SIZE: 0.25})]
    ref, (said,) = _merged(*sides[::1 if prefer == "ours" else -1], prefer=prefer)
    assert f"ties the parameter to others: {SIZE}. The paths are" in said
    assert ref.structure.phases[1].lor_size.value == 0.25      # the merged model is as before
    ref.set_values({"phases.0.scale": 1.1})
    assert ref.structure.phases[1].lor_size.value == 0.0


def _orthorhombic(phase):
    phase.space_group = "P m m m"


def _orthorhombic_tensor(phase):
    _orthorhombic(phase)
    phase.atoms[1].aniso = AnisoU.from_values((0.01, 0.01, 0.01, 0.0, 0.0, 0.0))


def _cubic(ref):
    _edit(ref, lambda phases: setattr(phases[1], "space_group", "P m -3 m"))


def _narrow(ref):
    _edit(ref, lambda phases: setattr(phases[1].lor_size, "max", 0.1))


#: start, what the preferred side changed, what the other set, the table's reason, and
#: a value the preferred side can hold
REFUSED = {
    "cell": (_orthorhombic, _cubic, {"phases.1.cell.b": 3.7},
             "ties phases.1.cell.b to a by symmetry", {"phases.1.cell.a": 3.7}),
    "tensor": (_orthorhombic_tensor, _cubic, {"phases.1.atoms.O1.adp.1": 0.02},
               "not compatible with the site symmetry", {"phases.1.atoms.O1.adp.0": 0.02}),
    "limit": (None, _narrow, {SIZE: 0.25}, "breaks its own bounds", {SIZE: 0.1}),
}


@pytest.mark.parametrize("prefer", ["ours", "theirs"])
@pytest.mark.parametrize("case", REFUSED)
def test_a_merge_its_table_refuses_moves_nothing(case, prefer, tmp_path):
    """The merge was recorded, and the next call raised.  It is refused as ``edit``
    refuses a model (WP-1035), and both ways on that it names work."""
    start, kept_side, moved, reason, can_hold = REFUSED[case]
    log = tmp_path / "fit.jsonl"
    ref = _model(history=log)
    if start is not None:
        start(ref.structure.phases[1])
    ref.run_stage(_pattern(ref), SCALES)
    shared = ref._head_id
    sides = [kept_side, lambda ref: ref.set_values(moved)][::1 if prefer == "ours" else -1]
    sides[1](ref)
    other = ref._head_id
    ref.checkout(shared)
    sides[0](ref)
    here = ref._head_id
    structure, before, text = ref.structure, ref.snapshot(), log.read_bytes()

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match=reason) as refused:
            ref.merge(other, prefer=prefer)
    said = str(refused.value)
    assert said.startswith(f"the merge of {other} into {here} is refused")
    assert ref.structure is structure and ref.snapshot() == before
    assert (ref._head_id, ref.history.head) == (here, here)
    assert log.read_bytes() == text
    ref.parameters()

    swap = "theirs" if prefer == "ours" else "ours"
    assert f"prefer={swap!r}" in said
    kept = here if prefer == "ours" else other
    if prefer == "theirs":
        assert f"checkout({kept!r})" in said
        ref.checkout(kept)
    ref.set_values(can_hold)
    ref.parameters()
    ref.checkout(here)
    with warnings.catch_warnings():     # a cubic tensor has one pattern of its own
        warnings.filterwarnings("ignore", "the merge left out values")
        ref.merge(other, prefer=swap)
    values = {r.path: r.value for r in ref.parameters()}
    assert {p: values[p] for p in moved} == pytest.approx(moved)


def test_a_merge_says_nothing_of_a_tie_that_gives_the_merged_value():
    def tied_and_moved(ref):
        _tie_size(ref)
        ref.set_values({"phases.0.lor_size": 0.3})

    ref, said = _merged(_tie_size, tied_and_moved)
    assert said == [] and ref.structure.phases[1].lor_size.value == pytest.approx(0.15)


def test_a_merge_says_nothing_of_a_coordinate_whose_displacement_is_tied():
    """A tied displacement is counted from the coordinate the model holds, so the merged place stands."""
    def orthorhombic(phase):
        phase.space_group, phase.atoms[1].x.value = "P m m m", 0.3

    def tied(ref):
        ref.add_variable("shift", 0.0)
        ref.tie("phases.1.atoms.O1.dof.0", "vars.shift")

    ref, said = _merged(tied, lambda ref: ref.set_values({"phases.1.atoms.O1.dof.0": 0.01}),
                        start=orthorhombic)
    ref.set_values({"phases.0.scale": 1.1})
    assert said == [] and ref.structure.phases[1].atoms[1].x.value == pytest.approx(0.31)


def test_a_merge_names_only_what_a_users_tie_sets():
    """A moment's component is computed from its modulus and angles, and cubic ``b`` from ``a``.
    Neither is a tie a caller declared, so a value given to one is not named."""
    ref = _model("tie")
    phase = ref.structure.phases[0]
    phase.magnetic_symmetry, phase.space_group, phase.atoms[0].species = "1.1", "P 1", "Mn"
    phase.atoms[0].moment = rx.Moment.from_values((0.0, 0.0, 2.0), "Mn2+")
    component = "phases.0.atoms.La1.moment.crystalaxis_x"
    assert component in {r.path for r in ref.parameters()}
    assert ref._set_by_ties({component: 1.0, "phases.1.cell.b": 3.7, SIZE: 0.25}) == [SIZE]


def test_a_step_picked_from_another_branch_frees_its_own_phase():
    ref, data, other = _branched(_rename_and_insert_in_front)
    ref.cherry_pick(ref.history[other].parents[0], data)
    assert ref.history[ref._head_id].action.turn_on == ["phases.2.lor_size"]
    ref, data, other = _branched(_replace)
    with pytest.warns(UserWarning, match="does not have, and they were dropped"):
        ref.cherry_pick(ref.history[other].parents[0], data)
    assert ref.history[ref._head_id].action.turn_on == []


def test_a_step_picked_does_not_free_an_atom_that_took_the_label():
    """O1 taken out in one edit and another O1 written in the next is another atom."""
    ref = _model(history=True)
    data = _pattern(ref)
    ref.run_stage(data, SCALES)
    shared = ref._head_id
    ref.run_stage(data, rx.Stage("biso", ["phases.1.atoms.O1.biso"], max_iter=2))
    other = ref._head_id
    ref.checkout(shared)
    _edit(ref, lambda phases: phases[1].atoms.pop())

    def write(phases):
        phases[1].atoms = [*phases[1].atoms, _phase("F", 4.0, "F").atoms[1].model_copy(
            update={"species": "F"})]

    _edit(ref, write)
    with pytest.warns(UserWarning, match="does not have, and they were dropped"):
        ref.cherry_pick(other, data)
    assert ref.history[ref._head_id].action.turn_on == []


@pytest.mark.parametrize("verb", ["merge", "cherry_pick"])
def test_an_atom_renamed_straight_after_a_fit_is_the_same_atom(verb):
    """A fit's step stores no esd and the edit's does, so O1 under a new label read as
    another atom, and its value and its stage were left out."""
    ref = _model(history=True)
    data = _pattern(ref)
    path = "phases.1.atoms.O1.biso"
    ref.run_stage(data, rx.Stage("biso", ["phases.*.scale", path], max_iter=2))
    fitted = ref._head_id
    assert ref.structure.phases[1].atoms[1].biso.stderr is not None

    def rename(phases):
        phases[1].atoms[1].label = "O9"

    _edit(ref, rename)
    ref.run_stage(data, SCALES)
    ours = ref._head_id
    ref.checkout(fitted)
    ref.run_stage(data, rx.Stage("O1", [path], max_iter=2))
    picked = ref._head_id
    ref.set_values({path: 0.7})
    other = ref._head_id
    ref.checkout(ours)
    if verb == "merge":
        ref.merge(other, prefer="ours")
        assert {a.label: a.biso.value for a in ref.structure.phases[1].atoms}["O9"] == 0.7
    else:
        ref.cherry_pick(picked, data)
        assert ref.history[ref._head_id].action.turn_on == ["phases.1.atoms.O9.biso"]


def _rename_and_take_out_a(phases):
    phases[1].name = "X"
    del phases[0]


@pytest.mark.parametrize("verb", ["merge", "cherry_pick"])
@pytest.mark.parametrize("change, held", [(_rename_and_insert_in_front, SIZE),
                                          (_rename_and_take_out_a, "phases.0.lor_size")])
def test_a_phase_whose_restraint_the_renaming_edit_rewrote_is_followed(verb, change, held):
    """The edit renumbers or drops B's own restraint, so the two steps differ in more
    than the name, and X read as another phase."""
    ref = _model(history=True)
    data = _pattern(ref)
    model = ref.structure.model_copy(deep=True)
    model.phases[1].restraints = [ValueRestraint(path=held, target=0.0, sigma=0.1)]
    ref.edit(structure=model)
    ref.run_stage(data, SCALES)
    shared = ref._head_id
    ref.run_stage(data, rx.Stage("size", [SIZE], max_iter=2))
    picked = ref._head_id
    ref.set_values({SIZE: 0.25})
    other = ref._head_id
    ref.checkout(shared)
    _edit(ref, change)
    ref.run_stage(data, SCALES)
    if verb == "merge":
        with warnings.catch_warnings():     # A's scale goes with A, where the edit took it out
            warnings.filterwarnings("ignore", "the merge left out values .* phases.0.scale")
            ref.merge(other, prefer="ours")
        assert _sizes(ref)["X"] == 0.25
    else:
        ref.cherry_pick(picked, data)
        at = [p.name for p in ref.structure.phases].index("X")
        assert ref.history[ref._head_id].action.turn_on == [f"phases.{at}.lor_size"]


def test_a_series_tells_two_atoms_of_one_label_apart():
    """``prepare`` gives O1 the label La1 and writes a new O1, so the labels read as before."""
    declared = _model().structure
    data = _pattern(rx.Refinement(declared, INSTRUMENT, history=False))
    began = []

    def prepare(index, data, structure, instrument):
        phase = structure.phases[0]
        began.append({a.label: a.biso.value for a in phase.atoms})
        if index:
            return
        la, o = phase.atoms
        o.biso.value = 0.3
        new = la.model_copy(deep=True, update={"label": "O1", "species": "Sr"})
        new.biso.value = 2.2
        o.label = "La1"
        phase.atoms = [o, new]

    rx.SequentialRefinement(declared, INSTRUMENT, history=False).fit(
        [data] * 2, plan=rx.RefinementPlan(stages=[SCALES]), prepare=prepare)
    assert began[1] == {"La1": 1.0, "O1": 0.3}


@pytest.mark.parametrize("prepare", [None, lambda index, data, structure, instrument: None])
def test_a_series_follows_a_phase_that_constrain_moved(prepare):
    """With any ``prepare``, A took the cell of the phase put in front of it."""
    declared = _model().structure
    data = _pattern(rx.Refinement(declared, INSTRUMENT, history=False))
    began = []

    def constrain(index, ref):
        began.append({p.name: p.cell.a.value for p in ref.structure.phases})
        _edit(ref, _insert_in_front)

    rx.SequentialRefinement(declared, INSTRUMENT, history=False).fit(
        [data] * 2, plan=rx.RefinementPlan(stages=[SCALES]), prepare=prepare,
        constrain=constrain)
    assert began == [{"A": 4.0, "B": 3.6}] * 2


def _put_f_for_o(structure):
    """The hook of #1264's kind: La1 renamed, O1 taken out, F1 written where it was."""
    phase = structure.phases[0]
    phase.atoms[0].label = "X9"
    phase.atoms[1:] = [phase.atoms[1].model_copy(deep=True, update={
        "label": "F1", "species": "F", "occ": rx.Parameter(value=0.9)})]


def _take_a_label(structure):
    phase = structure.phases[0]
    phase.atoms[1].label, phase.atoms[0].label = "La1", "X9"


def _change_the_phases(structure):
    structure.phases[1].name = "X"
    structure.phases.insert(0, _c())


@pytest.mark.parametrize("hook, lost", [(_put_f_for_o, {"O1"}), (_take_a_label, set()),
                                        (_change_the_phases, set())])
def test_a_series_hands_a_value_to_its_own_atom(hook, lost):
    """``prepare`` put F1 where O1 was, and O1 took F1's occupancy on the next pattern."""
    declared = _model().structure
    declared.phases[0].atoms[0].biso.value = 0.4
    data = _pattern(rx.Refinement(declared, INSTRUMENT, history=False))
    handed = []

    def prepare(index, data, structure, instrument):
        handed.append(structure.model_copy(deep=True))
        if not index:
            for j, phase in enumerate(structure.phases):
                for k, atom in enumerate(phase.atoms):
                    atom.biso.value = 0.5 + j + 0.1 * k
                    atom.biso.vary = False
        hook(structure)

    series = rx.SequentialRefinement(declared, INSTRUMENT, history=False)
    series.fit([data] * 2, plan=rx.RefinementPlan(stages=[SCALES]), prepare=prepare)
    for j, (was, now) in enumerate(zip(declared.phases, handed[1].phases, strict=True)):
        for k, (a, b) in enumerate(zip(was.atoms, now.atoms, strict=True)):
            assert b.occ.value == a.occ.value
            assert b.biso.value == (a.biso.value if a.label in lost and j == 0
                                    else 0.5 + j + 0.1 * k)
        assert now.cell.a.value == was.cell.a.value


def _series_from(ref, prepare):
    """The size of each phase after a two-pattern series started from ``ref``."""
    data = _pattern(ref)
    series = rx.SequentialRefinement(ref, history=False)
    series.fit([data] * 2, prepare=prepare, plan=rx.RefinementPlan(
        stages=[rx.Stage("size", ["phases.*.lor_size"], max_iter=3)]))
    return [{p.name: p.lor_size.value for p in s.phases} for s in series.fitted_structures.values()]


def test_a_series_started_from_a_fit_keeps_its_tie_on_its_phase():
    """The tie is on B, wherever ``prepare`` puts it."""
    ref = _model()
    ref.set_values({SIZE: 0.05, "phases.0.lor_size": 0.1})
    ref.tie(SIZE, "phases.0.lor_size", scale=0.5)

    def prepare(index, data, structure, instrument):
        structure.phases[1].name = f"X{index}"
        structure.phases.insert(0, _c())

    for k, sizes in enumerate(_series_from(ref, prepare)):
        assert sizes[f"X{k}"] == pytest.approx(0.5 * sizes["A"], rel=1e-12)


def test_a_series_started_from_a_fit_refuses_where_its_tie_has_no_phase():
    """C stood where the tied B was, and the tie went to it with no word."""
    ref = _model("tie")
    with pytest.raises(ValueError, match="after prepare: .*The tie phases.1.lor_size .*'B'"):
        _series_from(ref, lambda index, data, structure, instrument: _replace(structure.phases))
    with pytest.warns(UserWarning, match="were dropped: phases.1.lor_size"):
        _series_from(ref, lambda index, data, structure, instrument: _remove(structure.phases))
    _insert_in_front(ref.structure.phases)
    with pytest.raises(ValueError, match="the phase list was changed in place since"):
        rx.SequentialRefinement(ref)


def test_a_floored_modulus_is_not_read_off_another_phase():
    """``SeriesEntry.floored`` names a site by whose it is, and C's is not B's."""
    from rietx.sequential import MOMENT_FLOOR_MU_B, _started_at_floor

    path = "phases.1.atoms.O1.biso"        # any row will do
    source = _model()
    source.structure.phases[1].atoms[1].biso.value = MOMENT_FLOOR_MU_B
    now = _model()
    now.structure.phases[1] = _c()
    now.structure.phases[1].atoms[1].biso.value = MOMENT_FLOOR_MU_B
    models = (source.structure, INSTRUMENT)
    assert _started_at_floor(now, models, [path]) == []
    now.structure.phases[1].name = "B"
    assert _started_at_floor(now, models, [path]) == [path]


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_series_hands_on_the_intensities_of_a_phase_prepare_adds(mode, monkeypatch):
    """C is in no declared structure, and each pattern has it by its name."""
    declared = Structure(phases=[_phase("A", 4.0, "La")])
    both = Structure(phases=[_c(), _phase("A", 4.0, "La")])
    data = _pattern(rx.Refinement(both, INSTRUMENT, history=False))
    began = []
    fit = rx.Refinement.fit

    def spy(self, *args, **kw):
        began.append({self.structure.phases[r.phase_index].name
                      for r in self._pending_reflections})
        return fit(self, *args, **kw)

    monkeypatch.setattr(rx.Refinement, "fit", spy)
    rx.SequentialRefinement(declared, INSTRUMENT, history=False).fit(
        [data] * 2, mode=mode, plan=rx.RefinementPlan(
            stages=[rx.Stage("bg", ["instrument.background.*"], max_iter=2)]),
        prepare=lambda index, data, structure, instrument: structure.phases.insert(0, _c()))
    assert began == [set(), {"A", "C"}]


@pytest.mark.parametrize("change, fixed", [(_replace, False), (_rename_and_insert_in_front, True)])
def test_a_fixed_displacement_belongs_to_its_atom(change, fixed):
    """B's O1 is fixed.  Given a tensor it stays so under B's new name, and C's O1 in its place is not."""
    ref = _model()
    ref.set_vary(["phases.1.atoms.O1.biso"], False)

    def with_a_tensor(phases):
        change(phases)
        atom = next(p for p in phases if p.name == ("X" if fixed else "C")).atoms[1]
        atom.biso.vary = False
        atom.aniso = rx.AnisoU(**{u: rx.Parameter(value=0.01 if u[1] == u[2] else 0.0)
                                    for u in ("u11", "u22", "u33", "u12", "u13", "u23")})

    _edit(ref, with_a_tensor)
    (tensor,) = [a.aniso for p in ref.structure.phases for a in p.atoms if a.aniso is not None]
    assert tensor.u11.vary is (False if fixed else None)


# -- a name another one took ---------------------------------------------------

def test_a_reference_whose_name_another_phase_took_says_so():
    """The reference stays with the name (Yue, 2026-11-09)."""
    ref = _model("formula tie")

    def change(phases):
        phases[1].name = "X"
        phases[0].name = "B"

    said = [s for s in _edit(ref, change) if "stay with a name" in s]
    assert _names(ref) == {"B"} and ref.structure.phases[0].name == "B"
    assert len(said) == 1 and "what was 'B' is now 'X'" in said[0]


@pytest.mark.parametrize("kind", ["bond", "tie"])
def test_a_reference_whose_label_another_atom_took_says_so(kind):
    phase = _phase("A", 4.0, "La")
    if kind == "bond":
        phase.restraints = [BondRestraint(atom_i="La1", atom_j="O1", target=3.4, sigma=0.1)]
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)
    if kind == "tie":
        ref.tie("phases.0.atoms.O1.biso", "phases.0.lor_size")

    def change(phases):
        new = phases[0].atoms[1].model_copy(deep=True, update={"label": "O1"})
        phases[0].atoms[1].label = "O2"
        new.biso.value, new.species = 3.0, "F"
        phases[0].atoms.append(new)

    said = [s for s in _edit(ref, change) if "stay with a name" in s]
    assert len(said) == 1 and "what was 'O1' is now 'O2'" in said[0]
    # nothing named it, nothing is said
    ref = rx.Refinement(Structure(phases=[_phase("A", 4.0, "La")]), INSTRUMENT, history=False)
    assert _edit(ref, change) == []


# -- the ordinary edits, on a project ------------------------------------------

@pytest.fixture
def project(tmp_path):
    """A saved project of A and B with a tie and a restraint on B, fitted once."""
    model = _model("linear")
    data = _pattern(model)
    (tmp_path / "x.xy").write_bytes("\n".join(
        f"{x!r} {y!r}" for x, y in zip(data.two_theta, data.intensity, strict=True)).encode())
    project = rx.Project.create(tmp_path / "p.rex", pattern=tmp_path / "x.xy",
                                structure=model.structure, instrument=INSTRUMENT)
    project.refinement.tie("phases.0.gauss_size", "phases.1.gauss_size")
    project.refinement.run_stage(project.data, SCALES)
    project.save()
    return project


def test_a_project_reopened_keeps_its_references(project):
    again = rx.Project.open(project.path)
    ref = again.refinement
    ref.run_stage(again.data, SCALES)
    _edit(ref, _rename_and_insert_in_front)
    ref.run_stage(again.data, SCALES)
    assert _names(ref) == {"A", "X"}


def test_a_checkout_and_a_branch_see_the_phases_of_their_own_step(project):
    ref = project.refinement
    before = ref._head_id
    _edit(ref, _trade_places)
    ref.checkout(before)
    ref.run_stage(project.data, SCALES)
    side = ref.branch(before)
    side.run_stage(project.data, SCALES)
    assert _names(ref) == _names(side) == {"A", "B"}


def test_a_cif_added_as_another_phase_moves_nothing(project):
    ref = project.refinement
    read = rx.Structure.from_cif(DATA / "cod_1000236.cif").phases[0]
    ties = dict(ref._ties)
    assert _edit(ref, lambda phases: phases.append(read)) == []
    assert ref._ties == ties and len(ref.structure.phases) == 3


def test_the_window_renames_a_phase_and_adds_one(project, tmp_path):
    """The Parameters tab sends the whole structure back as JSON."""
    from rietx.gui.session import GuiSession

    session = GuiSession(project, state_dir=tmp_path / "state")
    try:
        ref = session.project.refinement
        body = session.structure()["structure"]
        body["phases"][1]["name"] = "X"
        session.structure_patch({"structure": body, "label": "renamed"})
        assert _names(ref) == {"A", "X"}
        body = session.structure()["structure"]
        body["phases"].append(_c().model_dump(mode="json"))
        session.structure_patch({"structure": body, "label": "added"})
        assert _names(ref) == {"A", "X"}
        body = session.structure()["structure"]
        del body["phases"][0]
        answer = session.structure_patch({"structure": body, "label": "removed"})
        assert _names(ref) == set() and any("were dropped" in w for w in answer["warnings"])
    finally:
        session.close()


def test_a_phases_own_restraint_on_an_atom_it_no_longer_has_is_refused():
    """B comes back as X with O1 renamed, so nothing says whether the restraint still holds."""
    ref = _model()
    path = "phases.1.atoms.O1.biso"
    held = ref.structure.model_copy(deep=True)
    held.phases[1].restraints = [ValueRestraint(path=path, target=0.5, sigma=0.1)]
    ref.edit(structure=held)

    def change(phases):
        phases[1].name = "X"
        phases[1].atoms[1].label = "O9"

    with pytest.raises(ValueError, match="O1"):
        _edit(ref, change)
    assert ref.structure == held
