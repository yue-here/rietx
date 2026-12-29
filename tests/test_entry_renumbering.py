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

import warnings

import pytest

import rietx as rx
from rietx.crystallography.bodies import add_body
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundManual, HumpComponent
from rietx.schemas.peak_equation import PeakEquation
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
    assert any("2 restraint(s) named" in s and "rigid body" in s for s in said)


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


def test_a_restraint_rewritten_with_its_bodies_is_refused_in_their_words():
    """Its path could mean either numbering, as with atoms; the message told the
    caller to change atoms, and no atom had changed."""
    from rietx.schemas.structure import ValueRestraint

    ref = _three_bodies()
    ref.structure.phases[0].restraints = [
        ValueRestraint(path=f"{BODY.format(2)}.origin.x", target=0.7, sigma=0.01)]
    new = _with_bodies(ref, "C", "B", "A")
    new.phases[0].restraints = [
        ValueRestraint(path=f"{BODY.format(0)}.origin.x", target=0.7, sigma=0.01)]
    with pytest.raises(ValueError, match="atoms, phases or bodies alone.*prepare hook leaves"):
        ref.edit(structure=new)
