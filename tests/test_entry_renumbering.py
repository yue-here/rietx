"""A fix or a tie follows its list entry when an edit renumbers it (WP-2382).

A fix is the entry's own refine setting (``Parameter.vary = False``, WP-2341),
so it moves with the entry in the model the edit supplies and leaves with it.
A tie and a free path are registers, so ``Refinement.edit`` reads them into the
new numbering.

A manual background's height is named by its point's place in 2θ order
(``instrument.background.h3``), so a point added below a held one moved the
hold onto its neighbour, and a tie between two heights onto two other points,
with nothing said (WP-2382's 2026-12-18 code review).  Atoms and phases carry
their constraints through a renumbering by label and name (#1264); these
lists carry no label, so a point is told by its 2θ and an extra component, a
peak equation or an emission line by its content, and a rigid body by its name
(``crystallography.twins.entry_moves``).  The candidate is built the way a
caller builds one: a deep copy of the working model, changed.
"""

from __future__ import annotations

import re
import warnings

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.bodies import add_body, body_from_atoms, place_body_atoms
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import (
    BackgroundManual,
    EmissionLine,
    HumpComponent,
    RoughnessSuortti,
)
from rietx.schemas.peak_equation import PeakEquation
from rietx.schemas.structure import (
    AnisoU,
    BodyTorsion,
    LinearRestraint,
    PreferredOrientation,
    SphericalHarmonicTexture,
    ValueRestraint,
)
from tests.test_schemas import make_lab6

H = "instrument.background.h{}"
BODY = "phases.0.rigid_bodies.{}"
DROPPED = "this model no longer has and were dropped"


def _refinement(points=(5.0, 15.0, 30.0, 45.0)):
    ins = rx.Instrument.debye_scherrer(wavelength=0.7)
    ins.source.dispersion = None
    ins.background = BackgroundManual.from_points(
        list(points), [10.0 * (k + 1) for k in range(len(points))])
    return rx.Refinement(make_lab6(), ins, history=False)


def _with_points(ref, points):
    ins = ref.instrument.model_copy(deep=True)
    old = dict(zip(ins.background.two_theta, ins.background.heights, strict=True))
    ins.background = BackgroundManual(
        two_theta=list(points),
        heights=[old.get(t, Parameter(value=1.0)) for t in points])
    return ins


def _fixed(ref, prefix: str = "") -> set[str]:
    """The rows the caller fixed, read off the models (WP-2341)."""
    return {r.path for r in ref.parameters()
            if r.vary is False and r.path.startswith(prefix)}


def _edit(ref, **models) -> list[str]:
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        ref.edit(**models)
    return [str(w.message) for w in said if DROPPED in str(w.message)]


def test_a_point_added_below_carries_the_hold_the_tie_and_the_free_path():
    """The finding: the hold on the 30° point stayed on ``h2``, the 15° point.

    A point from ``from_points`` starts set to refine (ruled 2026-12-17), so
    every point is first left to the plan, and each setting below is one
    point's: 5° set to refine, 30° fixed, 15° free in the plan's state."""
    ref = _refinement()
    ref.set_vary(H.format("*"), None)
    ref.hold(H.format(2))                              # 30°
    ref.tie(H.format(3), H.format(1))                  # 45° follows 15°
    ref.set_vary([H.format(0)], True)                  # 5°
    assert ref._free_again([H.format(1)]) == [H.format(1)]   # 15°, as a stage left it
    assert not _edit(ref, instrument=_with_points(ref, (5.0, 10.0, 15.0, 30.0, 45.0)))
    assert _fixed(ref) == {H.format(3)}
    assert {t: [p for p, _ in s.terms] for t, s in ref._ties.items()} == {
        H.format(4): [H.format(2)]}
    rows = {r.path: r for r in ref.parameters()}
    assert {p for p, r in rows.items() if r.vary is True} == {H.format(0)}
    assert H.format(2) in ref._free_paths and H.format(1) not in ref._free_paths
    assert rows[H.format(0)].free and rows[H.format(2)].free
    assert not rows[H.format(1)].free                  # the new 10° point
    held = {p for p, r in rows.items() if p.startswith("instrument.background.")
            and r.held_because.startswith("fixed by its refine setting")}
    assert held == {H.format(3)}


def test_a_point_deleted_below_carries_the_fix_and_one_on_it_goes_with_it():
    """A fix on a deleted point leaves with the point, so nothing is dropped
    by name; a tie on it is, and the warning names it."""
    ref = _refinement()
    ref.hold([H.format(1), H.format(3)])               # 15° and 45°
    ref.tie(H.format(0), H.format(1))                  # 5° follows 15°
    dropped = _edit(ref, instrument=_with_points(ref, (5.0, 30.0, 45.0)))
    assert _fixed(ref) == {H.format(2)}                # 45° is h2 now
    assert len(dropped) == 1 and f"the tie {H.format(0)}" in dropped[0]
    assert "manual background point" in dropped[0]


def test_a_point_moved_in_place_keeps_its_hold():
    """The same count with one point moved: the GUI's drag, between its neighbours.
    The caller moves the point's own height, so its fix goes with it."""
    ref = _refinement()
    ref.hold(H.format(2))
    ins = _with_points(ref, (5.0, 15.0, 33.0, 45.0))
    ins.background.heights[2] = ref.instrument.background.heights[2].model_copy(deep=True)
    assert not _edit(ref, instrument=ins)
    assert _fixed(ref) == {H.format(2)}


def test_a_point_deleted_and_another_added_in_one_edit_is_told_by_its_2theta():
    """The same count is not a move when the 2θ say otherwise: 15° went, 40° came."""
    ref = _refinement()
    ref.hold([H.format(2), H.format(3)])               # 30° and 45°
    assert not _edit(ref, instrument=_with_points(ref, (5.0, 30.0, 40.0, 45.0)))
    assert _fixed(ref) == {H.format(1), H.format(3)}


def test_a_removed_extra_component_carries_the_hold_on_the_one_after_it():
    """A sibling list: the extra components carry no label the table reads."""
    ref = _refinement()
    ins = ref.instrument.model_copy(deep=True)
    ins.extra_components = [
        HumpComponent(position=Parameter(value=p), height=Parameter(value=10.0, min=0.0),
                      fwhm=Parameter(value=5.0, min=1.0))
        for p in (12.0, 22.0, 32.0)]
    ref.edit(instrument=ins)
    ref.hold("instrument.extra_components.2.height")
    ins = ref.instrument.model_copy(deep=True)
    del ins.extra_components[0]
    assert not _edit(ref, instrument=ins)
    assert _fixed(ref) == {"instrument.extra_components.1.height"}


@pytest.mark.parametrize("where", ["instrument", "phase"])
def test_a_removed_peak_equation_carries_the_hold_on_the_one_after_it(where):
    """A sibling list on either side: an instrument's or a phase's peak equations.

    One equation per target, so the instrument takes two (``shift`` and
    ``tail_extent``) and a phase three.
    """
    ref = _refinement()
    targets = (("shift", "tail_extent") if where == "instrument"
               else ("shift", "lor_fwhm", "gauss_fwhm"))
    equations = [PeakEquation(target=target, expression=f"a{k}",
                              coefficients={f"a{k}": Parameter(value=0.0)})
                 for k, target in enumerate(targets)]
    last = len(equations) - 1
    if where == "instrument":
        ins = ref.instrument.model_copy(deep=True)
        ins.peak_equations = equations
        ref.edit(instrument=ins)
        base = "instrument.peak_equations"
    else:
        s = ref.structure.model_copy(deep=True)
        s.phases[0].peak_equations = equations
        ref.edit(structure=s)
        base = "phases.0.peak_equations"
    ref.hold(f"{base}.{last}.a{last}")
    if where == "instrument":
        ins = ref.instrument.model_copy(deep=True)
        del ins.peak_equations[0]
        assert not _edit(ref, instrument=ins)
    else:
        s = ref.structure.model_copy(deep=True)
        del s.phases[0].peak_equations[0]
        assert not _edit(ref, structure=s)
    assert _fixed(ref, base) == {f"{base}.{last - 1}.a{last}"}


def test_a_tied_point_an_edit_may_have_moved_or_removed_refuses_the_edit():
    """15° went and 40° came in one edit: a tie on 15° may now mean 40°, and
    carrying it would guess, so the edit is refused and nothing changes."""
    ref = _refinement()
    ref.tie(H.format(1), H.format(0))                  # 15° follows 5°
    before = ref.instrument.model_copy(deep=True)
    with pytest.raises(ValueError, match="one change per edit"):
        ref.edit(instrument=_with_points(ref, (5.0, 30.0, 40.0, 45.0)))
    assert set(ref._ties) == {H.format(1)}
    assert ref.instrument == before
    # one change per edit is carried: delete 15°, then add 40°
    _edit(ref, instrument=_with_points(ref, (5.0, 30.0, 45.0)))
    assert not ref._ties                               # 15° went, its tie with it


def test_a_fixed_point_needs_no_refusal_since_its_fix_rides_on_it():
    """The same edit over a fix is accepted (WP-2341): the fix is the 15°
    point's own setting, so it leaves with the point, and 40° arrives with the
    setting the caller built it with."""
    ref = _refinement()
    ref.hold(H.format(1))                              # 15°
    assert not _edit(ref, instrument=_with_points(ref, (5.0, 30.0, 40.0, 45.0)))
    assert not _fixed(ref)


def test_a_tied_component_changed_beside_a_removal_refuses_the_edit():
    """A component is told by its content, so one changed in the edit that
    removes another cannot be told from a new one, and a tie on it refuses."""
    ref = _refinement()
    ins = ref.instrument.model_copy(deep=True)
    ins.extra_components = [
        HumpComponent(position=Parameter(value=p), height=Parameter(value=10.0, min=0.0),
                      fwhm=Parameter(value=5.0, min=1.0))
        for p in (12.0, 22.0, 32.0)]
    ref.edit(instrument=ins)
    ref.tie("instrument.extra_components.2.height", "instrument.extra_components.1.height")
    ins = ref.instrument.model_copy(deep=True)
    del ins.extra_components[0]
    ins.extra_components[1].fwhm.max = 20.0
    with pytest.raises(ValueError, match="instrument.extra_components.2.height"):
        ref.edit(instrument=ins)
    assert set(ref._ties) == {"instrument.extra_components.2.height"}


def test_a_peak_equation_is_told_by_its_target_whatever_its_values():
    """One equation per target, so an equation whose coefficient changed in the
    edit that removed another is still told."""
    ref = _refinement()
    s = ref.structure.model_copy(deep=True)
    s.phases[0].peak_equations = [
        PeakEquation(target=t, expression=f"a{k}", coefficients={f"a{k}": Parameter(value=0.0)})
        for k, t in enumerate(("shift", "lor_fwhm", "gauss_fwhm"))]
    ref.edit(structure=s)
    ref.hold("phases.0.peak_equations.2.a2")
    s = ref.structure.model_copy(deep=True)
    del s.phases[0].peak_equations[0]
    s.phases[0].peak_equations[1].coefficients["a2"].value = 0.01
    assert not _edit(ref, structure=s)
    assert _fixed(ref, "phases.0.peak_equations") == {"phases.0.peak_equations.1.a2"}


def test_an_emission_line_keeps_its_place_through_a_source_swap():
    """A line's place is its role, line 0 the primary, so a swap to one line
    keeps the hold on the primary's wavelength (WP-2382's code review)."""
    ref = _refinement()
    ref.hold("instrument.source.lines.0.wavelength")
    ins = ref.instrument.model_copy(deep=True)
    ins.source.lines[0].wavelength.value = 0.5
    assert not _edit(ref, instrument=ins)
    assert _fixed(ref, "instrument.source.lines") == {"instrument.source.lines.0.wavelength"}


def test_a_line_inserted_ahead_of_a_held_secondary_carries_its_hold():
    """Only line 0 has a role; a secondary is told by its content, so Kβ put
    ahead of a held Kα2 leaves the hold on Kα2's weight."""
    ref = _refinement()
    ins = ref.instrument.model_copy(deep=True)
    if len(ins.source.lines) < 2:
        primary = ins.source.lines[0]
        ins.source.lines = [primary, primary.model_copy(deep=True, update={
            "wavelength": Parameter(value=0.71), "weight": Parameter(value=0.5)})]
        ref.edit(instrument=ins)
    ref.hold("instrument.source.lines.1.weight")
    ins = ref.instrument.model_copy(deep=True)
    kb = ins.source.lines[1].model_copy(deep=True, update={
        "wavelength": Parameter(value=0.63), "weight": Parameter(value=0.1)})
    ins.source.lines.insert(1, kb)
    assert not _edit(ref, instrument=ins)
    assert "instrument.source.lines.2.weight" in _fixed(ref, "instrument.source.lines")
    assert "instrument.source.lines.1.weight" not in _fixed(ref)


# ----------------------------------------------------------------------
# restraints, free rows and rows that go with no list to follow (WP-2378)
#
# Each restraint is told by its target, since its path is what moves.
# ----------------------------------------------------------------------
C = "instrument.extra_components.{}.{}"


def _humps(*places):
    return [HumpComponent(position=Parameter(value=p), height=Parameter(value=10.0, min=0.0),
                          fwhm=Parameter(value=5.0, min=1.0)) for p in places]


def _with_humps(*places) -> rx.Refinement:
    ref = _refinement()
    ins = ref.instrument.model_copy(deep=True)
    ins.extra_components = _humps(*places)
    ref.edit(instrument=ins)
    return ref


def _restrain(ref, *paths, terms=()) -> None:
    s = ref.structure.model_copy(deep=True)
    s.phases[0].restraints = [ValueRestraint(path=p, target=float(k), sigma=1.0)
                              for k, p in enumerate(paths)]
    s.restraints = [LinearRestraint(terms=list(terms), sigma=1.0)] if terms else []
    ref.edit(structure=s)


def _restrained(ref) -> dict[float, str]:
    return {r.target: r.path for r in ref.structure.phases[0].restraints}


def _changed(ref, change) -> list[str]:
    """``change`` applied to copies of both models, those it changed edited in."""
    models = {"instrument": ref.instrument.model_copy(deep=True),
              "structure": ref.structure.model_copy(deep=True)}
    change(models["instrument"], models["structure"])
    return _edit(ref, **{k: m for k, m in models.items() if m != getattr(ref, k)})


def test_restraints_follow_a_component_and_leave_with_it():
    """Before, every restraint kept its number, so the one on the 22° hump pulled the
    32° hump after the 12° one was deleted, and nothing said so."""
    ref = _with_humps(12.0, 22.0, 32.0)
    _restrain(ref, *(C.format(i, "height") for i in range(3)),
              terms=[(C.format(1, "fwhm"), 2.0), (C.format(2, "fwhm"), 3.0)])
    dropped = _changed(ref, lambda ins, s: ins.extra_components.pop(0))
    assert _restrained(ref) == {1.0: C.format(0, "height"), 2.0: C.format(1, "height")}
    assert ref.structure.restraints[0].terms == [(C.format(0, "fwhm"), 2.0),
                                                 (C.format(1, "fwhm"), 3.0)]
    assert len(dropped) == 1 and C.format(0, "height") in dropped[0]
    # the last one too, whose number no other component takes
    dropped = _changed(ref, lambda ins, s: ins.extra_components.pop(1))
    assert _restrained(ref) == {1.0: C.format(0, "height")} and not ref.structure.restraints
    assert len(dropped) == 1 and "2 restraint(s)" in dropped[0]


@pytest.mark.parametrize("route", ["edit", "a series' prepare"])
def test_the_restrained_fit_after_a_delete_pulls_the_component_it_was_written_for(route):
    """The fit, end to end: 22° is held at the height its restraint names, a value the
    data do not give it, and 32° goes to its own.  Before, 22° went to 44 and 32° was
    held at 25.  A series' ``prepare`` hook edits the models it is handed, and its
    restraints are carried the same way."""
    ref = _with_humps(12.0, 22.0, 32.0)
    _restrain(ref, C.format(1, "height"))
    ref.structure.phases[0].restraints[0].target = 25.0
    ref.structure.phases[0].restraints[0].sigma = 1e-4
    if route == "edit":
        _changed(ref, lambda ins, s: ins.extra_components.pop(0))
    tt = np.arange(8.0, 45.0, 0.05)
    y = np.asarray(ref.predict(tt)) + 100.0
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(), sigma=np.sqrt(y).tolist())
    plan = rx.RefinementPlan(stages=[rx.Stage(
        "heights", [C.format("*", "height"), H.format("*")])])
    if route == "edit":
        ref.fit(data, plan=plan)
        first, second = (c.height.value for c in ref.instrument.extra_components)
    else:
        with pytest.warns(UserWarning, match="after prepare.*extra_components.0.height"):
            chain = rx.SequentialRefinement(ref.structure, ref.instrument)
            series = chain.fit([data], plan=plan, prepare=lambda i, d, s, ins:
                               ins.extra_components.pop(0))
        first, second = (series.trajectory(C.format(k, "height")).value[0] for k in (0, 1))
    assert first == pytest.approx(25.0, abs=0.01) and abs(second - 25.0) > 5.0


def test_a_restraint_the_caller_renumbered_is_read_as_written():
    """A careful caller corrects the paths in the same edit, which worked before."""
    ref = _with_humps(12.0, 22.0, 32.0)
    _restrain(ref, *(C.format(i, "height") for i in range(3)))

    def change(ins, s):
        ins.extra_components.pop(0)
        s.phases[0].restraints = [ValueRestraint(path=C.format(i, "height"), target=i + 1.0,
                                                 sigma=1.0) for i in range(2)]
        s.phases[0].restraints.append(
            ValueRestraint(path=C.format(0, "fwhm"), target=9.0, sigma=1.0))
    assert not _changed(ref, change)
    assert _restrained(ref) == {1.0: C.format(0, "height"), 2.0: C.format(1, "height"),
                                9.0: C.format(0, "fwhm")}


def test_a_restraint_changed_beside_the_delete_that_moves_it_refuses_the_edit():
    ref = _with_humps(12.0, 22.0)
    _restrain(ref, C.format(1, "height"))
    before = ref.instrument.model_copy(deep=True)

    def change(ins, s):
        ins.extra_components.pop(0)
        s.phases[0].restraints[0].target = 7.0
    with pytest.raises(ValueError, match="could mean either"):
        _changed(ref, change)
    assert ref.instrument == before and _restrained(ref) == {0.0: C.format(1, "height")}


@pytest.mark.parametrize("how", ["tie", "restraint"])
def test_one_of_two_alike_deleted_is_refused_until_they_are_told_apart(how):
    """Two humps holding the same numbers.  The edit dropped the tie on each, though
    one of them is still there.  A label tells them apart, and then the tie or
    restraint on the one that stays follows it."""
    ref = _with_humps(20.0, 20.0)
    path = C.format(1, "fwhm")
    if how == "tie":
        ref.tie(path, {"phases.0.scale": 5.0 / ref.structure.phases[0].scale.value})
    else:
        _restrain(ref, path)
    before = ref.instrument.model_copy(deep=True)
    with pytest.raises(ValueError, match="hold the same values.*label"):
        _changed(ref, lambda ins, s: ins.extra_components.pop(0))
    assert ref.instrument == before
    assert set(ref._ties) == ({path} if how == "tie" else set())

    def name(ins, s):
        ins.extra_components[0].label = "stray"
    assert not _changed(ref, name)
    assert not _changed(ref, lambda ins, s: ins.extra_components.pop(0))
    now = C.format(0, "fwhm")
    assert (set(ref._ties) == {now}) if how == "tie" else (_restrained(ref) == {0.0: now})


def test_an_instrument_without_esds_holds_the_same_components():
    """A history step stores no esd, so an instrument read from one has none.  Its
    components are the working ones, and a tie on the second follows it (WP-2429)."""
    ref = _with_humps(12.0, 22.0)
    ref.tie(C.format(1, "fwhm"), {"phases.0.scale": 5.0 / ref.structure.phases[0].scale.value})
    for hump in ref.instrument.extra_components:
        hump.height.stderr = 0.5

    def cut(ins, s):
        for hump in ins.extra_components:
            hump.height.stderr = None
        ins.extra_components.pop(0)
    assert not _changed(ref, cut)
    assert set(ref._ties) == {C.format(0, "fwhm")}


def test_a_double_added_leaves_the_tie_on_the_first():
    """A copy appended was read as one entry gone and two come, and refused."""
    ref = _with_humps(20.0)
    ref.tie(C.format(0, "fwhm"), {"phases.0.scale": 5.0 / ref.structure.phases[0].scale.value})
    assert not _changed(ref, lambda ins, s: ins.extra_components.extend(_humps(20.0)))
    assert set(ref._ties) == {C.format(0, "fwhm")}


def _line(wavelength, weight):
    return EmissionLine(wavelength=Parameter(value=wavelength),
                        weight=Parameter(value=weight, min=0.0))


def test_a_restraint_follows_an_emission_line_a_height_and_a_peak_equation():
    ref = _refinement()

    def add(ins, s):
        ins.source.lines += [_line(0.71, 0.5), _line(0.63, 0.1)]
        s.phases[0].peak_equations = [
            PeakEquation(target=t, expression=f"a{k}",
                         coefficients={f"a{k}": Parameter(value=0.0)})
            for k, t in enumerate(("shift", "lor_fwhm"))]
    _changed(ref, add)
    _restrain(ref, "instrument.source.lines.2.weight", H.format(3),
              "phases.0.peak_equations.1.a1")

    def cut(ins, s):
        del ins.source.lines[1], s.phases[0].peak_equations[0]
        ins.background = BackgroundManual(two_theta=[5.0, 30.0, 45.0], heights=[
            ins.background.heights[k] for k in (0, 2, 3)])
    assert not _changed(ref, cut)
    assert _restrained(ref) == {0.0: "instrument.source.lines.1.weight", 1.0: H.format(2),
                                2.0: "phases.0.peak_equations.0.a1"}


def test_what_names_a_rigid_body_follows_it():
    """A body's path counts bodies, and its name says which it is."""
    phase = make_lab6().phases[0]
    phase = phase.model_copy(update={"space_group": "P 1", "atoms": [
        rx.Atom(label=f"{x}{k}", species="C", x=Parameter(value=0.1 + 0.4 * n),
                y=Parameter(value=0.1 + 0.1 * k), z=Parameter(value=0.2 + 0.07 * k * k))
        for n, x in enumerate("AB") for k in range(3)]}, deep=True)
    phase.rigid_bodies = [body_from_atoms(phase, [f"{x}{k}" for k in range(3)], x) for x in "AB"]
    phase.rigid_bodies[1].torsions = [
        BodyTorsion(name=n, axis=("B0", "B1"), moves=["B2"]) for n in ("t", "u")]
    ref = rx.Refinement(rx.Structure(phases=[phase]), rx.Instrument.debye_scherrer(
        wavelength=0.7), history=False)
    B = "phases.0.rigid_bodies.{}."
    _restrain(ref, B.format(1) + "origin.x", B.format(0) + "origin.x")
    ref._free_paths = [B.format(1) + "rotation.0", B.format(0) + "rotation.1",
                       B.format(1) + "torsions.1.twist"]

    def cut(ins, s):
        del s.phases[0].rigid_bodies[0]
        del s.phases[0].rigid_bodies[0].torsions[0]
    assert len(_changed(ref, cut)) == 1
    assert _restrained(ref) == {0.0: B.format(0) + "origin.x"}
    assert ref._free_paths == [B.format(0) + "rotation.0", B.format(0) + "torsions.0.twist"]


def test_a_distortion_mode_is_told_by_what_names_it():
    from rietx.crystallography.twins import entry_moves, renumber_entry
    from tests.test_distortion_block import _instrument, _phase

    phase = _phase(0.0)
    [mode] = phase.distortion_modes.modes
    old = rx.Structure(phases=[phase]).model_copy(deep=True)
    old.phases[0].distortion_modes.modes = [
        mode.model_copy(update={"index": k}, deep=True) for k in range(3)]
    new = old.model_copy(deep=True)
    del new.phases[0].distortion_modes.modes[0]
    ins = _instrument()
    at = "phases.0.distortion_modes.modes.{}.amplitude"
    moves = entry_moves(old, new, ins, ins)
    assert [renumber_entry(at.format(k), moves) for k in range(3)] == [
        None, at.format(0), at.format(1)]


def _switch(field, value):
    """A phase's correction, put on where it is off and taken off where it is on."""
    def change(ins, s):
        phase = s.phases[0]
        setattr(phase, field, value() if getattr(phase, field) is None else None)
    return change


def _aniso(ins, s):
    atom = s.phases[0].atoms[1]
    atom.aniso = AnisoU.isotropic(0.01, s.phases[0].cell) if atom.aniso is None else None


def _roughness(ins, s):
    ins.geometry.surface_roughness = (
        RoughnessSuortti() if ins.geometry.surface_roughness is None else None)


def _last_hump(ins, s):
    if ins.extra_components:
        ins.extra_components.pop()
    else:
        ins.extra_components = _humps(20.0)


def _second_phase(ins, s):
    if len(s.phases) == 2:
        s.phases.pop()
    else:
        s.phases.append(s.phases[0].model_copy(update={"name": "two"}, deep=True))


@pytest.mark.parametrize("change, row", [
    (_switch("extinction", lambda: Parameter(value=0.0)), "phases.0.extinction"),
    (_switch("preferred_orientation", lambda: PreferredOrientation(axis=(0, 0, 1))),
     "phases.0.preferred_orientation.r"),
    (_aniso, "phases.0.atoms.B.adp.0"),
    (_roughness, "instrument.geometry.surface_roughness.a"),
    (_last_hump, C.format(0, "height")), (_second_phase, "phases.1.scale")],
    ids=["extinction", "orientation", "tensor", "roughness", "component", "phase"])
def test_a_row_switched_off_and_on_comes_back_left_to_the_plan(change, row):
    """What a run left free is that parameter's, and goes with it.  It stayed in the
    free set, so the next stage refined a row nobody had asked for.  A restraint on
    it goes too: one left stopped the next fit."""
    ref = rx.Refinement(make_lab6(), rx.Instrument.model_validate(
        rx.Instrument.debye_scherrer(wavelength=0.7).model_dump()
        | {"geometry": {"kind": "bragg_brentano", "goniometer_radius_mm": 217.5}}),
        history=False)
    _changed(ref, change)
    _restrain(ref, row, "phases.0.scale")
    assert ref._free_again([row, "phases.0.scale"]) == sorted([row, "phases.0.scale"])
    dropped = _changed(ref, change)
    assert len(dropped) == 1 and row in dropped[0]
    assert list(_restrained(ref).values()) == ["phases.0.scale"]
    _changed(ref, change)
    assert row in {r.path for r in ref.parameters()}
    with warnings.catch_warnings():
        warnings.simplefilter("error")          # nor a warning over a row that went
        assert ref._working_table().free_paths == ["phases.0.scale"]


@pytest.mark.parametrize("make, same, other, kept", [
    (lambda axis: {"preferred_orientation": PreferredOrientation(axis=axis)},
     (0, 0, 1), (1, 1, 0), []),
    (lambda order: {"texture": SphericalHarmonicTexture(order=order)},
     6, 8, ["phases.0.texture.c4_1", "phases.0.texture.c6_1"]),
    (lambda order: {"texture": SphericalHarmonicTexture(order=order)},
     6, 4, ["phases.0.texture.c4_1"])], ids=["axis", "higher order", "lower order"])
def test_a_texture_keeps_the_free_rows_that_name_what_they_did(make, same, other, kept):
    """r about another axis is another parameter under the same name.  c4_1 is degree
    4 at any order."""
    ref = _refinement()

    def put(value):
        return lambda ins, s: [setattr(s.phases[0], k, v) for k, v in make(value).items()]
    _changed(ref, put(same))
    rows = ref._free_again([r.path for r in ref.parameters()
                            if ".texture." in r.path or r.path.endswith("orientation.r")])
    assert rows
    _changed(ref, put(same))
    assert ref._free_paths == rows
    _changed(ref, put(other))
    assert ref._free_paths == kept


def test_a_restraint_on_a_background_term_cut_off_is_dropped():
    """A term's number is its order, so cutting the list short moves none."""
    ref = _refinement()

    def cheb(n):
        def change(ins, s):
            ins.background = rx.BackgroundChebyshev.with_terms(n)
        return change
    _changed(ref, cheb(5))
    _restrain(ref, "instrument.background.c1", "instrument.background.c4")
    dropped = _changed(ref, cheb(3))
    assert len(dropped) == 1 and "instrument.background.c4" in dropped[0]
    assert _restrained(ref) == {0.0: "instrument.background.c1"}


def _three_bodies():
    """A ``Refinement`` on bodies A, B and C of one phase, C's turn tied to B's."""
    phase = make_lab6().phases[0].model_copy(update={"space_group": "P 1"})
    phase = rx.Phase.model_validate(phase.model_dump())
    corner = [[0.0, 0.0, 0.0], [1.4, 0.0, 0.0], [0.0, 1.4, 0.0]]
    for name, z in (("A", 0.1), ("B", 0.4), ("C", 0.7)):
        phase = add_body(phase, name, [f"{name}{k}" for k in range(3)], ["C", "N", "O"],
                         corner, (0.3, 0.3, z), orientation=(1.0, 0.0, 0.0, 0.0))
    ref = rx.Refinement(rx.Structure(phases=[phase]),
                        rx.Instrument.debye_scherrer(wavelength=0.7), history=False)
    for k in range(3):
        ref.tie(f"{BODY.format(2)}.rotation.{k}", f"{BODY.format(1)}.rotation.{k}")
    return ref


def _with_bodies(ref, *names):
    """``ref``'s structure holding the bodies ``names`` in that order."""
    dump = ref.structure.model_dump()
    phase = dump["phases"][0]
    bodies = {b["name"]: b for b in phase["rigid_bodies"]}
    gone = {lab for n, b in bodies.items() if n not in names for lab in b["atoms"]}
    phase["rigid_bodies"] = [bodies[n] for n in names]
    phase["atoms"] = [a for a in phase["atoms"] if a["label"] not in gone]
    return rx.Structure.model_validate(dump)


@pytest.mark.parametrize("names, target, source", [
    ("BC", 1, 0), ("CBA", 0, 1), ("ABC", 2, 1)])
def test_a_tie_between_two_rigid_bodies_follows_their_names(names, target, source):
    """A body is named by its place in a dot-path.  With A removed the tie of C
    to B was dropped, naming no such parameter; with the list reversed it tied
    A to B and nothing said so."""
    ref = _three_bodies()
    assert _edit(ref, structure=_with_bodies(ref, *names)) == []
    assert {p: [q for q, _ in t.terms] for p, t in ref._ties.items()} == {
        f"{BODY.format(target)}.rotation.{k}": [f"{BODY.format(source)}.rotation.{k}"]
        for k in range(3)}


def test_a_tie_on_a_removed_rigid_body_goes_with_it_and_is_named():
    ref = _three_bodies()
    said = _edit(ref, structure=_with_bodies(ref, "A", "C"))
    assert len(said) == 1 and BODY.format(1) in said[0] and not ref._ties


def test_a_tie_between_two_torsions_follows_their_names():
    """A torsion is named by its place in its body, as the body is in its phase.
    An edit that reverses both lists leaves the tie on the two it was made on,
    and one that takes a torsion away takes its tie with it, saying so."""
    from rietx.schemas.structure import BodyTorsion

    ref = _three_bodies()
    dump = ref.structure.model_dump()
    for body in dump["phases"][0]["rigid_bodies"]:
        a = body["atoms"]
        body["torsions"] = [BodyTorsion(name=n, axis=(a[0], a[1]), moves=[a[2]]).model_dump()
                            for n in "tu"]
    ref = rx.Refinement(rx.Structure.model_validate(dump),
                        rx.Instrument.debye_scherrer(wavelength=0.7), history=False)
    ref.tie(f"{BODY.format(2)}.torsions.0.twist", f"{BODY.format(1)}.torsions.1.twist")

    def edited(keep):
        out = _with_bodies(ref, "C", "B", "A").model_dump()
        for body in out["phases"][0]["rigid_bodies"]:
            body["torsions"] = [t for t in body["torsions"][::-1] if t["name"] in keep]
        return rx.Structure.model_validate(out)

    assert _edit(ref, structure=edited("tu")) == []
    # C's t and B's u, in the new places
    assert {p: [q for q, _ in t.terms] for p, t in ref._ties.items()} == {
        f"{BODY.format(0)}.torsions.1.twist": [f"{BODY.format(1)}.torsions.0.twist"]}
    out = ref.structure.model_dump()
    out["phases"][0]["rigid_bodies"][1]["torsions"].pop(0)
    said = _edit(ref, structure=rx.Structure.model_validate(out))
    assert len(said) == 1 and "torsions" in said[0] and not ref._ties


def test_a_restraint_on_a_body_follows_its_name():
    """A tie on a body followed the edit and a value restraint on it did not,
    so the restraint held another body's origin with nothing said.  One on a
    body the edit takes away is dropped by name."""
    from rietx.schemas.structure import LinearRestraint, ValueRestraint

    ref = _three_bodies()
    ref.structure.phases[0].restraints = [
        ValueRestraint(path=f"{BODY.format(2)}.origin.x", target=0.7, sigma=0.01)]
    ref.structure.restraints = [LinearRestraint(
        terms=[(f"{BODY.format(2)}.origin.x", 1.0), (f"{BODY.format(1)}.origin.x", -1.0)],
        target=0.1, sigma=0.01)]
    with pytest.warns(UserWarning, match=r"rigid_bodies\.2\.origin\.x is now on phases"):
        ref.edit(structure=_with_bodies(ref, "C", "B", "A"))
    assert ref.structure.phases[0].restraints[0].path == f"{BODY.format(0)}.origin.x"
    assert [p for p, _ in ref.structure.restraints[0].terms] == [
        f"{BODY.format(0)}.origin.x", f"{BODY.format(1)}.origin.x"]
    said = _edit(ref, structure=_with_bodies(ref, "B", "A"))
    assert not ref.structure.phases[0].restraints and not ref.structure.restraints
    assert any("2 restraint(s) named" in s and BODY.format(0) in s for s in said)


def test_a_restraint_leaves_with_the_last_body():
    """The last body's place names nothing once it is gone, so the restraint
    kept its path and the next fit refused it, offering another body's."""
    from rietx.schemas.structure import ValueRestraint

    ref = _three_bodies()
    ref.structure.phases[0].restraints = [
        ValueRestraint(path=f"{BODY.format(2)}.origin.x", target=0.7, sigma=0.01)]
    said = _edit(ref, structure=_with_bodies(ref, "A", "B"))
    assert not ref.structure.phases[0].restraints
    assert any("1 restraint(s) named" in s for s in said)


@pytest.mark.parametrize("on, place", [("A", 2), ("C", 0)])
def test_a_restraint_follows_its_body_in_a_renamed_phase(on, place):
    """The edit also renames the phase and adds another, so no phase of the old
    name or contents is left to compare with.  The restraint stood on a place,
    and another body had it, with nothing said."""
    ref = _three_bodies()
    ref.untie([*ref._ties])
    was = BODY.format("ABC".index(on)) + ".origin.x"
    ref.structure.phases[0].restraints = [ValueRestraint(path=was, target=0.3, sigma=0.01)]
    structure = _with_bodies(ref, "C", "B", "A")
    extra = structure.phases[0].model_copy(update={"name": "extra", "restraints": []}, deep=True)
    structure.phases[0].name = "renamed"
    structure.phases.append(extra)
    now = f"{BODY.format(place)}.origin.x"
    with pytest.warns(UserWarning, match=re.escape(f"{was} is now on {now}")):
        ref.edit(structure=structure)
    assert [r.path for r in ref.structure.phases[0].restraints] == [now]


def test_a_restraint_leaves_with_its_body_in_a_renamed_phase():
    """The same edit takes the body out: the restraint held the next body."""
    ref = _three_bodies()
    ref.untie([*ref._ties])
    ref.structure.phases[0].restraints = [
        ValueRestraint(path=f"{BODY.format(0)}.origin.x", target=0.3, sigma=0.01)]
    structure = _with_bodies(ref, "B", "C")
    extra = structure.phases[0].model_copy(update={"name": "extra", "restraints": []}, deep=True)
    structure.phases[0].name = "renamed"
    structure.phases.append(extra)
    said = _edit(ref, structure=structure)
    assert not ref.structure.phases[0].restraints
    assert any("1 restraint(s) named" in s for s in said)


def _renamed_body(ref, old, new):
    structure = ref.structure.model_copy(deep=True)
    next(b for b in structure.phases[0].rigid_bodies if b.name == old).name = new
    return structure


def test_a_body_renamed_where_it_stands_keeps_what_names_it():
    """Renamed and nothing else: it alone holds what it held, as for an atom or a phase."""
    ref = _three_bodies()
    structure = _renamed_body(ref, "B", "X")
    structure.phases[0].rigid_bodies.reverse()
    assert _edit(ref, structure=structure) == []
    assert {p: [q for q, _ in t.terms] for p, t in ref._ties.items()} == {
        f"{BODY.format(0)}.rotation.{k}": [f"{BODY.format(1)}.rotation.{k}"]
        for k in range(3)}


@pytest.mark.parametrize("on", ["tie", "restraint"])
def test_another_body_in_a_bodys_place_refuses_the_edit(on):
    """Another body under another name took the tie of the one it replaced, and
    nothing said so.  Without a constraint on B the same edit goes through."""
    ref = _three_bodies()
    if on == "restraint":
        ref.untie([*ref._ties])
        ref.structure.phases[0].restraints = [
            ValueRestraint(path=f"{BODY.format(1)}.origin.x", target=0.3, sigma=0.01)]
    other = _renamed_body(ref, "B", "D")
    other.phases[0].rigid_bodies[1].origin.z.value = 0.45
    other.phases[0] = place_body_atoms(other.phases[0])
    with pytest.raises(ValueError, match="takes 'B' out of phase .* and brings in 'D'"):
        ref.edit(structure=other)
    assert [b.name for b in ref.structure.phases[0].rigid_bodies] == ["A", "B", "C"]
    free = _three_bodies()
    free.untie([*free._ties])
    assert _edit(free, structure=other if on == "tie" else _without_restraints(other)) == []


def _without_restraints(structure):
    structure.phases[0].restraints = []
    return structure


def test_a_constraint_stays_with_a_bodys_name_and_says_so():
    """Two bodies that swap names: what named B names the other one now."""
    ref = _three_bodies()
    structure = ref.structure.model_copy(deep=True)
    a, b, _ = structure.phases[0].rigid_bodies
    a.name, b.name = b.name, a.name
    with pytest.warns(UserWarning, match="rigid body 'B', and what was 'B' is now 'A'"):
        ref.edit(structure=structure)
