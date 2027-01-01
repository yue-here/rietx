"""A tie or a restraint stays on the background term or list entry it was given for (WP-2439).

``tests/test_entry_renumbering.py`` holds the edit that renumbers a list (WP-2382).
Here the background changes kind or its knots, the instrument's lists are changed in
place, and a series, a merge or a picked step reads a path in another step's lists.
"""

from __future__ import annotations

import warnings

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import (
    BackgroundFixedPlusChebyshev,
    BackgroundManual,
    BackgroundPSpline,
    Harmonic,
    HumpComponent,
    NeutronSource,
)
from rietx.schemas.pattern import PatternData
from rietx.schemas.structure import (
    ExpressionRestraint,
    LinearRestraint,
    PreferredOrientation,
    ValueRestraint,
)
from tests.test_schemas import make_lab6

C = "instrument.background.c{}"
H = "instrument.background.h{}"
X = "instrument.extra_components.{}.height"
TWO_THETA = np.arange(5.0, 45.0, 0.1)
KNOTS = (5.0, 15.0, 25.0, 35.0, 45.0)
KINDS = ["tie", "tie source", "linear", "formula", "value"]
PLAN = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])


def _chebyshev(n: int = 5) -> rx.BackgroundChebyshev:
    return rx.BackgroundChebyshev(coefficients=[
        Parameter(value=100.0 if k == 0 else float(k)) for k in range(n)])


def _spline(knots=KNOTS) -> BackgroundPSpline:
    return BackgroundPSpline(breakpoints=list(knots), coefficients=[
        Parameter(value=100.0 + k) for k in range(len(knots) + 2)])


def _points(points=(5.0, 15.0, 30.0, 45.0)) -> BackgroundManual:
    return BackgroundManual.from_points(list(points), [100.0 + t for t in points])


def _blank() -> BackgroundFixedPlusChebyshev:
    return BackgroundFixedPlusChebyshev(
        fixed_two_theta=[0.0, 60.0], fixed_intensity=[50.0, 50.0], chebyshev=_chebyshev())


def _hump(position: float, height: float) -> HumpComponent:
    return HumpComponent(position=Parameter(value=position), height=Parameter(value=height),
                         fwhm=Parameter(value=6.0))


def _model(background, kind: str = "", a: str = "", b: str = "", humps=(),
           **kw) -> rx.Refinement:
    """LaB6 with one reference on ``a``; ``b`` is the other path a tie or a linear row needs."""
    instrument = rx.Instrument.debye_scherrer(wavelength=0.7)
    instrument.source.dispersion = None
    instrument.background, instrument.extra_components = background, list(humps)
    structure = make_lab6()
    if kind == "linear":
        structure.restraints = [LinearRestraint(
            terms=[(a, 1.0), (b, -1.0)], target=0.0, sigma=0.1)]
    elif kind == "formula":
        structure.restraints = [ExpressionRestraint(
            expression="max(0, q - 2)", paths={"q": a}, sigma=0.1)]
    elif kind == "value":
        structure.phases[0].restraints = [ValueRestraint(path=a, target=0.5, sigma=0.1)]
    ref = rx.Refinement(structure, instrument, **{"history": False, **kw})
    if kind == "tie":
        ref.tie(a, b)
    elif kind == "tie source":
        ref.tie(b, a)
    return ref


def _named(ref: rx.Refinement) -> set[str]:
    s = ref.structure
    return ({p for t, spec in ref._ties.items() for p in (t, *spec.sources)}
            | {p for r in s.restraints for p in r._named_paths()}
            | {r.path for phase in s.phases for r in phase.restraints})


def _pattern(ref: rx.Refinement) -> PatternData:
    y = 100.0 + 1e3 * np.asarray(ref.predict(TWO_THETA))
    return PatternData(two_theta=TWO_THETA.tolist(), intensity=y.tolist(),
                       sigma=np.sqrt(y).tolist())


def _edit(ref: rx.Refinement, change) -> list[str]:
    instrument = ref.instrument.model_copy(deep=True)
    change(instrument)
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        ref.edit(instrument=instrument)
    return [str(w.message) for w in said]


def _put(make):
    def change(instrument):
        instrument.background = make()
    return change


def _hump_in_front(instrument):
    instrument.extra_components.insert(0, _hump(12.0, 3.0))


def _swap_humps(instrument):
    instrument.extra_components.reverse()


def _point_below(instrument):
    """A point at 10°, the others' own heights kept."""
    old = instrument.background
    instrument.background = BackgroundManual(
        two_theta=[old.two_theta[0], 10.0, *old.two_theta[1:]],
        heights=[old.heights[0], Parameter(value=77.0), *old.heights[1:]])


# --- edit: another kind, other knots ------------------------------------------

@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("old, new", [
    (_chebyshev, _spline), (_spline, _chebyshev), (_chebyshev, _blank),
    (_chebyshev, _points)], ids=["spline", "chebyshev", "blank", "points"])
def test_a_background_of_another_kind_drops_what_named_the_old_one(kind, old, new):
    """``c3`` stayed tied, and was a cubic of the spline that took the polynomial's place."""
    ref = _model(old(), kind, C.format(3), C.format(1))
    said = _edit(ref, _put(new))
    assert not _named(ref)
    assert [m for m in said if "were dropped" in m and C.format(3) in m]


def test_a_restraint_appended_for_the_new_background_is_kept():
    """One written over the old one could mean either background, so it is refused."""
    ref = _model(_chebyshev(), "value", C.format(3))
    new = ValueRestraint(path=C.format(2), target=9.0, sigma=0.1)
    structure = ref.structure.model_copy(deep=True)
    instrument = ref.instrument.model_copy(deep=True)
    instrument.background = _spline()
    structure.phases[0].restraints = [new]
    with pytest.raises(ValueError, match="could mean either structure"):
        ref.edit(structure=structure, instrument=instrument)
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].restraints.append(new)
    with pytest.warns(UserWarning, match="were dropped"):
        ref.edit(structure=structure, instrument=instrument)
    assert _named(ref) == {C.format(2)}


@pytest.mark.parametrize("kind", KINDS)
def test_a_knot_added_below_carries_what_names_the_cubics_above(kind):
    ref = _model(_spline(), kind, C.format(5), C.format(6))
    at = ref.instrument.background.breakpoints
    said = _edit(ref, _put(lambda: _spline((at[0], 10.0, *at[1:]))))
    assert C.format(6) in _named(ref) and C.format(5) not in _named(ref)
    assert [m for m in said if "followed what they name" in m]


@pytest.mark.parametrize("kind", KINDS)
def test_a_cubic_the_new_knots_do_not_have_takes_its_reference_along(kind):
    ref = _model(_spline(), kind, C.format(2), C.format(6))
    said = _edit(ref, _put(lambda: _spline((5.0, 10.0, *KNOTS[1:]))))
    assert not _named(ref)
    assert [m for m in said if "were dropped" in m and C.format(2) in m]


@pytest.mark.parametrize("old, new", [
    (_chebyshev, lambda: _chebyshev(7)),
    (_spline, lambda: _spline((5.0, 15.0, 26.0, 35.0, 45.0)))], ids=["order", "knot moved"])
def test_a_term_changed_where_it_stands_keeps_its_reference(old, new):
    ref = _model(old(), "tie", C.format(3), C.format(1))
    assert not _edit(ref, _put(new))
    assert _named(ref) == {C.format(3), C.format(1)}


def _with_air() -> BackgroundPSpline:
    return _spline().model_copy(update={"air_scatter": Parameter(value=1e-3, min=0.0)})


def _background_rows(ref, free: bool) -> set[str]:
    return {r.path.rpartition(".")[2] for r in ref.parameters()
            if r.path.startswith("instrument.background.") and r.free is free}


def _replaced_in_place(ref, new) -> None:
    ref.instrument.background = new()
    ref.set_values({"phases.0.scale": 1.1})     # a verb asks what changed


@pytest.mark.parametrize("replace", [lambda ref, new: _edit(ref, _put(new)), _replaced_in_place],
                         ids=["edit", "in place"])
@pytest.mark.parametrize("old, new", [
    (_chebyshev, _spline), (_spline, _chebyshev), (_points, _chebyshev), (_chebyshev, _points),
    (_chebyshev, _blank), (_chebyshev, _with_air), (_chebyshev, lambda: _chebyshev(7)),
    (_spline, lambda: _spline((5.0, 10.0, *KNOTS[1:])))],
    ids=["spline", "chebyshev", "from points", "points", "blank", "air", "order", "knot"])
def test_a_background_that_replaces_another_is_free_as_one_block(old, new, replace):
    """The free set went on by number: a seven-term spline kept ``c5`` and ``c6`` fixed
    where a five-term polynomial had been free."""
    ref = _model(old())
    ref._free_again([r.path for r in ref.parameters()
                     if r.path.startswith("instrument.background.")])
    assert not _background_rows(ref, free=False)
    replace(ref, new)
    # a measured blank keeps its scale until a stage frees it
    assert _background_rows(ref, free=True)
    assert _background_rows(ref, free=False) == ({"scale"} if new is _blank else set())


@pytest.mark.parametrize("new", [_spline, lambda: _chebyshev(7)], ids=["kind", "order"])
def test_a_background_that_replaces_a_fixed_one_is_fixed(new):
    ref = _model(_chebyshev())
    _edit(ref, _put(new))
    assert not _background_rows(ref, free=True)


def test_a_term_fixed_or_tied_stays_so_beside_the_block():
    """It does not make the rest of the background half free either."""
    def longer():
        background = _chebyshev(7)
        background.coefficients[4].vary = False
        return background
    ref = _model(_chebyshev(), "tie", C.format(3), C.format(1))
    ref.set_vary(C.format(4), False)
    ref._free_again([C.format(k) for k in (0, 1, 2)])
    _edit(ref, _put(longer))
    assert _background_rows(ref, free=False) == {"c3", "c4"}


@pytest.mark.parametrize("held", ["tie", "fixed"])
def test_a_knot_added_below_a_held_cubic_leaves_that_cubic_held_alone(held):
    """The held cubic was told by its old number, so the one that took it stayed fixed."""
    ref = _model(_spline(), *(("tie", C.format(5), C.format(6)) if held == "tie" else ()))
    if held == "fixed":
        ref.set_vary(C.format(5), False)
    ref._free_again([C.format(k) for k in (0, 1, 2, 3, 4, 6)])
    _edit(ref, _put(lambda: _spline((5.0, 10.0, *KNOTS[1:]))))
    assert _background_rows(ref, free=False) == {"c6"}


def test_a_free_air_term_does_not_free_the_terms_added_to_a_fixed_curve():
    def longer():
        return _spline((5.0, 10.0, *KNOTS[1:])).model_copy(
            update={"air_scatter": Parameter(value=1e-3, min=0.0)})
    ref = _model(_with_air())
    ref.set_vary("instrument.background.c*", False)
    ref._free_again(["instrument.background.air"])
    _edit(ref, _put(longer))
    assert _background_rows(ref, free=True) == {"air"}


def test_a_term_freed_alone_stays_alone_where_terms_are_added():
    ref = _model(_chebyshev())
    ref._free_again([C.format(0)])
    _edit(ref, _put(lambda: _chebyshev(7)))
    assert _background_rows(ref, free=True) == {"c0"}


def test_a_stage_after_the_swap_refines_every_term():
    ref = _model(_chebyshev())
    data = _pattern(ref)
    ref.run_stage(data, rx.Stage("background", ["phases.*.scale", "instrument.background.*"]))
    _edit(ref, _put(_spline))
    result = ref.run_stage(data, rx.Stage("zero", ["instrument.zero_shift"]))
    assert {C.format(k) for k in range(7)} <= {p.path for p in result.parameters}


def test_a_branch_frees_the_terms_added_in_place_as_its_parent_does():
    ref = _model(_chebyshev(), history=True)
    data = _pattern(ref)
    ref.run_stage(data, rx.Stage("background", ["phases.*.scale", "instrument.background.*"]))
    ref.instrument.background = _chebyshev(7)
    for tree in (ref.branch(), ref):
        tree.run_stage(data, rx.Stage("zero", ["instrument.zero_shift"]))
        assert not _background_rows(tree, free=False)


# --- changed in place ---------------------------------------------------------

IN_PLACE = [
    pytest.param(_chebyshev, _put(_spline), C.format(3), C.format(1), (), id="kind"),
    pytest.param(_points, _point_below, H.format(2), H.format(1), (), id="point"),
    pytest.param(_chebyshev, _hump_in_front, X.format(0), X.format(1),
                 (_hump(20.0, 5.0), _hump(35.0, 9.0)), id="component"),
    pytest.param(_chebyshev, _swap_humps, X.format(0), X.format(1),
                 (_hump(20.0, 5.0), _hump(35.0, 9.0)), id="order"),
]


@pytest.mark.parametrize("verb", [
    lambda ref, data: ref.fit(data, plan=PLAN),
    lambda ref, data: ref.run_stage(data, PLAN.stages[0]),
    lambda ref, data: ref.set_values({"phases.0.scale": 1.1}),
    lambda ref, data: ref.edit(structure=ref.structure.model_copy(deep=True)),
], ids=["fit", "run_stage", "set_values", "edit"])
@pytest.mark.parametrize("background, change, a, b, humps", IN_PLACE)
def test_a_reference_the_instrument_moved_away_from_is_refused(
        background, change, a, b, humps, verb):
    for kind in KINDS:
        ref = _model(background(), kind, a, b, humps)
        data = _pattern(ref)
        change(ref.instrument)
        with pytest.raises(ValueError, match="changed in place since"):
            verb(ref, data)


def _air(instrument, on: bool):
    instrument.background.air_scatter = Parameter(value=1e-3, min=0.0) if on else None


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("old, new, a", [
    (lambda: _chebyshev(7), _put(_chebyshev), C.format(6)),
    (_spline, lambda instrument: _air(instrument, False), "instrument.background.air")],
    ids=["order", "air"])
def test_a_term_taken_out_in_place_is_refused(kind, old, new, a):
    """The fit ran without the tie, and a warning said that symmetry outranks it."""
    background = old()
    if a.endswith("air"):
        background.air_scatter = Parameter(value=1e-3, min=0.0)
    ref = _model(background, kind, a, C.format(1))
    data = _pattern(ref)
    new(ref.instrument)
    with pytest.raises(ValueError, match="changed in place since"):
        ref.fit(data, plan=PLAN)


@pytest.mark.parametrize("background, change, a, b, humps", IN_PLACE)
def test_untied_or_with_nothing_declared_the_change_in_place_goes_through(
        background, change, a, b, humps):
    ref = _model(background(), "tie", a, b, humps)
    data = _pattern(ref)
    change(ref.instrument)
    ref.untie(a)
    ref.fit(data, plan=PLAN)
    ref = _model(background(), humps=humps)
    change(ref.instrument)
    ref.fit(data, plan=PLAN)


@pytest.mark.parametrize("history", [True, False])
def test_a_second_working_tree_refuses_as_the_first_does(history):
    """Its models are copies, so it is told which entry each number was."""
    ref = _model(_chebyshev(), "tie", X.format(0), X.format(1),
                 (_hump(20.0, 5.0), _hump(35.0, 9.0)), history=history)
    data = _pattern(ref)
    ref.fit(data, plan=PLAN)
    _hump_in_front(ref.instrument)
    with pytest.raises(ValueError, match="changed in place since"):
        ref._trial(record=history).fit(data, plan=PLAN)


def test_a_component_edited_or_copied_in_place_keeps_its_reference():
    humps = (_hump(20.0, 5.0), _hump(35.0, 9.0))
    ref = _model(_chebyshev(), "tie", X.format(0), X.format(1), humps)
    data = _pattern(ref)
    ref.instrument.extra_components[0].height.value = 6.0
    ref.fit(data, plan=PLAN)
    ref.instrument = ref.instrument.model_copy(deep=True)
    ref.instrument.extra_components.append(_hump(12.0, 3.0))
    ref.fit(data, plan=PLAN)
    assert _named(ref) == {X.format(0), X.format(1)}


# --- a series -----------------------------------------------------------------

def _series(ref, prepare, seen, n: int = 2, **kw) -> rx.SequentialRefinement:
    data = _pattern(ref)
    series = rx.SequentialRefinement(ref)
    series.fit([data] * n, plan=PLAN,
               prepare=lambda index, data, structure, instrument: prepare(index, instrument),
               constrain=lambda index, member: seen.append(
                   (_named(member), member.instrument.model_copy(deep=True))), **kw)
    return series


@pytest.mark.parametrize("kind", KINDS)
def test_a_series_keeps_its_tie_on_its_component(kind):
    """``prepare`` puts a hump in front.  The tie stayed on ``extra_components.0``, the new one.
    A restraint followed on the first pattern and not on the second, which had read the
    new hump's values onto the declared one."""
    ref = _model(_chebyshev(), kind, X.format(0), X.format(1),
                 (_hump(20.0, 5.0), _hump(35.0, 9.0)))
    seen: list = []
    _series(ref, lambda index, instrument: _hump_in_front(instrument), seen)
    for named, instrument in seen:
        assert X.format(1) in named and X.format(0) not in named
        assert [c.position.value for c in instrument.extra_components] == [12.0, 20.0, 35.0]


@pytest.mark.parametrize("kind", KINDS)
def test_a_series_keeps_its_tie_on_its_background_point(kind):
    ref = _model(_points(), kind, H.format(2), H.format(1))
    seen: list = []
    _series(ref, lambda index, instrument: _point_below(instrument), seen)
    for named, instrument in seen:
        assert H.format(3) in named and H.format(1) not in named
        assert instrument.background.two_theta[3] == 30.0


@pytest.mark.parametrize("kind", KINDS)
def test_a_series_drops_what_named_a_background_it_replaces(kind):
    ref = _model(_chebyshev(), kind, C.format(3), C.format(1))
    seen: list = []
    with pytest.warns(UserWarning, match="were dropped"):
        series = _series(ref, lambda index, instrument: _put(_spline)(instrument), seen)
    assert [named for named, _ in seen] == [set(), set()]
    for entry in series.result_.entries:
        (said,) = entry.ties_and_restraints_dropped
        assert C.format(3) in said


def test_a_series_says_which_pattern_lost_its_constraint():
    """The warning names no pattern, and the saved result held nothing."""
    def prepare(index, instrument):
        if index == 1:
            _put(_spline)(instrument)
    ref = _model(_chebyshev(), "tie", C.format(3), C.format(1))
    with pytest.warns(UserWarning, match="were dropped"):
        series = _series(ref, prepare, [], n=3)
    saved = type(series.result_).model_validate_json(series.result_.model_dump_json())
    assert [e.ties_and_restraints_dropped for e in saved.entries] == [[], [f"the tie {C.format(3)} = 1·{C.format(1)}"],
                                                  []]


def test_a_series_entry_lists_what_constrain_dropped_and_not_what_it_took_off():
    def constrain(index, member):
        if index == 0:
            member.untie(C.format(3))
        else:
            _edit(member, _put(_spline))
    ref = _model(_chebyshev(), "tie", C.format(3), C.format(1))
    series = rx.SequentialRefinement(ref)
    series.fit([_pattern(ref)] * 2, plan=PLAN, constrain=constrain)
    assert [len(e.ties_and_restraints_dropped) for e in series.result_.entries] == [0, 1]


def test_a_series_entry_names_a_dropped_tie_as_it_was_declared():
    """``prepare`` puts a phase in front, so the tie is on ``phases.1`` when its source goes."""
    def prepare(index, data, structure, instrument):
        extra = structure.phases[0].model_copy(deep=True, update={"name": "extra"})
        structure.phases.insert(0, extra)
        instrument.background = _spline()
    ref = _model(_chebyshev(), "tie", "phases.0.lor_size", C.format(1))
    series = rx.SequentialRefinement(ref)
    with pytest.warns(UserWarning, match="were dropped"):
        series.fit([_pattern(ref)], plan=PLAN, prepare=prepare)
    assert series.result_.entries[0].ties_and_restraints_dropped == [f"the tie phases.0.lor_size = 1·{C.format(1)}"]


def _extra_in_front(structure):
    structure.phases.insert(0, structure.phases[0].model_copy(
        deep=True, update={"name": "extra"}))


def test_a_series_entry_names_a_tie_as_declared_where_constrain_drops_it():
    ref = _model(_chebyshev(), "tie", "phases.0.lor_size", C.format(1))
    series = rx.SequentialRefinement(ref)
    series.fit([_pattern(ref)], plan=PLAN,
               prepare=lambda index, data, structure, instrument: _extra_in_front(structure),
               constrain=lambda index, member: _edit(member, _put(_spline)))
    assert series.result_.entries[0].ties_and_restraints_dropped == [f"the tie phases.0.lor_size = 1·{C.format(1)}"]


def test_a_series_entry_names_a_tie_as_declared_where_its_block_goes():
    """No list entry goes with the block, so the tie is dropped as the table is built."""
    def prepare(index, data, structure, instrument):
        structure.phases[0].preferred_orientation = None
        _extra_in_front(structure)
    r = "phases.0.preferred_orientation.r"
    ref = _model(_chebyshev())
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].preferred_orientation = PreferredOrientation(axis=(0, 0, 1))
    ref.edit(structure=structure)
    ref.tie(r, C.format(1))
    series = rx.SequentialRefinement(ref)
    with pytest.warns(UserWarning, match="no longer apply"):
        series.fit([_pattern(ref)], plan=PLAN, prepare=prepare)
    assert series.result_.entries[0].ties_and_restraints_dropped == [f"the tie {r} = 1·{C.format(1)}"]


def test_a_series_entry_lists_a_tie_on_a_coordinate_its_position_fixes():
    def prepare(index, data, structure, instrument):
        if index == 1:
            structure.phases[0].atoms[1].x.value = 0.5
    dof = "phases.0.atoms.B.dof.0"
    ref = _model(_chebyshev(), "tie", dof, "phases.0.lor_size")
    series = rx.SequentialRefinement(ref)
    series.fit([_pattern(ref)] * 2, plan=PLAN, prepare=prepare)
    assert [e.ties_and_restraints_dropped for e in series.result_.entries] == [
        [], [f"the tie {dof} = 1·phases.0.lor_size"]]


@pytest.mark.parametrize("kind", ["tie", "value"])
def test_a_series_refuses_where_prepare_may_have_removed_the_entry(kind):
    def prepare(index, instrument):
        instrument.extra_components = [_hump(12.0, 3.0), _hump(25.0, 4.0),
                                       instrument.extra_components[1]]
    ref = _model(_chebyshev(), kind, X.format(0), X.format(1),
                 (_hump(20.0, 5.0), _hump(35.0, 9.0)))
    with pytest.raises(ValueError, match="after prepare: it removes or changes a list entry"):
        _series(ref, prepare, [])


def test_a_series_hands_each_value_to_its_own_entry():
    """``prepare`` acts on the first pattern alone, so the second reads its list back."""
    def prepare(index, instrument):
        if index == 0:
            _hump_in_front(instrument)
            _point_below(instrument)
    ref = _model(_points(), humps=(_hump(20.0, 5.0), _hump(35.0, 9.0)))
    seen: list = []
    _series(ref, prepare, seen)
    _, second = seen[1]
    assert [c.height.value for c in second.extra_components] == [5.0, 9.0]
    assert [h.value for h in second.background.heights] == [105.0, 115.0, 130.0, 145.0]


def test_a_series_gives_a_background_none_of_another_kinds_values():
    ref = _model(_chebyshev())
    seen: list = []
    _series(ref, lambda index, instrument: index or _put(_spline)(instrument), seen)
    assert [c.value for c in seen[1][1].background.coefficients] == [100.0, 1.0, 2.0, 3.0, 4.0]


def test_a_series_follows_an_entry_that_constrain_moved():
    """The hook edits the first pattern's own instrument."""
    def constrain(index, member):
        seen.append([c.height.value for c in member.instrument.extra_components])
        if index == 0:
            instrument = member.instrument.model_copy(deep=True)
            _hump_in_front(instrument)
            member.edit(instrument=instrument)
    ref = _model(_chebyshev(), humps=(_hump(20.0, 5.0), _hump(35.0, 9.0)))
    data, seen = _pattern(ref), []
    rx.SequentialRefinement(ref.structure, ref.instrument).fit(
        [data] * 2, plan=PLAN, constrain=constrain)
    assert seen == [[5.0, 9.0]] * 2


def test_a_series_carries_a_component_the_hook_changed_where_it_stands():
    """``edit`` stores copies, so the component is neither the same object nor the same
    content after the hook fixed its position."""
    def constrain(index, member):
        seen.append(member.instrument.extra_components[0].height.value)
        instrument = member.instrument.model_copy(deep=True)
        instrument.extra_components[0].position.vary = False
        member.edit(instrument=instrument)
    ref = _model(_chebyshev(), humps=(_hump(20.0, 5.0), _hump(35.0, 9.0)))
    data, seen = _pattern(ref), []
    series = rx.SequentialRefinement(ref.structure, ref.instrument)
    series.fit([data] * 2, constrain=constrain, plan=rx.RefinementPlan(stages=[
        rx.Stage("height", ["phases.*.scale", X.format(0)])]))
    fitted = series.fitted_instruments[0].extra_components[0].height.value
    assert seen == [5.0, fitted] and fitted != 5.0


def test_a_series_gives_a_component_nothing_of_the_one_prepare_put_in_its_place():
    """One pattern has another hump, so the next one starts at the declared values."""
    def prepare(index, data, structure, instrument):
        if index == 1:
            instrument.extra_components[0] = _hump(12.0, 3.0)
    ref = _model(_chebyshev(), humps=(_hump(20.0, 5.0), _hump(35.0, 9.0)))
    data, seen = _pattern(ref), []
    rx.SequentialRefinement(ref.structure, ref.instrument).fit(
        [data] * 3, prepare=prepare,
        plan=rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])]),
        constrain=lambda index, member: seen.append(
            [c.position.value for c in member.instrument.extra_components]))
    assert seen == [[20.0, 35.0], [12.0, 35.0], [20.0, 35.0]]


W = "instrument.source.lines.{}.weight"


def _neutron() -> rx.Instrument:
    instrument = rx.Instrument.debye_scherrer(wavelength=0.7)
    instrument.background = _chebyshev()
    instrument.source = NeutronSource(
        wavelength=Parameter(value=0.7),
        harmonics=[Harmonic(order=2, weight=Parameter(value=0.02, min=0.0))])
    return instrument


def test_a_harmonic_keeps_its_tie_where_the_wavelength_moved():
    """Its line is built afresh at λ/2, so a moved λ made it another line."""
    ref = rx.Refinement(make_lab6(), _neutron(), history=False)
    data = _pattern(ref)
    ref.add_variable("w", 0.02)
    ref.tie(W.format(1), "vars.w")
    ref.instrument.source.wavelength.value = 0.7001
    ref.instrument.source.harmonics.append(
        Harmonic(order=3, weight=Parameter(value=0.001, min=0.0)))
    ref.fit(data, plan=PLAN)
    assert W.format(1) in ref._ties
    del ref.instrument.source.harmonics[0]
    with pytest.raises(ValueError, match="changed in place since"):
        ref.fit(data, plan=PLAN)


def test_a_series_carries_a_harmonic_where_prepare_states_the_wavelength():
    ref = rx.Refinement(make_lab6(), _neutron(), history=False)
    data, seen = _pattern(ref), []
    series = rx.SequentialRefinement(make_lab6(), _neutron())

    def prepare(index, data, structure, instrument):
        instrument.source.wavelength.value = 0.7 + 1e-4 * (index + 1)

    series.fit([data] * 2, prepare=prepare, plan=rx.RefinementPlan(stages=[
        rx.Stage("weight", ["phases.*.scale", W.format(1)])]),
        constrain=lambda index, member: seen.append(
            member.instrument.source.harmonics[0].weight.value))
    assert seen[0] == 0.02
    assert seen[1] == series.fitted_instruments[0].source.harmonics[0].weight.value != 0.02


# --- the history --------------------------------------------------------------

def _branched(ref, here, there) -> tuple[rx.Refinement, str]:
    """``here`` done on one branch and ``there`` on the other; on the first, with the
    second's last step."""
    root = ref.history.head if ref._head_id is None else ref._head_id
    there(ref)
    other = ref._head_id
    ref.checkout(root)
    here(ref)
    return ref, other


def _start(background, humps=()) -> rx.Refinement:
    ref = _model(background, humps=humps, history=True)
    ref.fit(_pattern(ref), plan=PLAN)
    return ref


@pytest.mark.parametrize("prefer", ["ours", "theirs"])
def test_a_merge_reads_a_value_onto_its_own_component(prefer):
    """One branch put a hump in front and the other raised the 20° hump to 8."""
    def raised(ref):
        ref.set_values({X.format(0): 8.0})

    def inserted(ref):
        _edit(ref, _hump_in_front)
    first, second = (inserted, raised) if prefer == "ours" else (raised, inserted)
    ref, other = _branched(_start(_chebyshev(), (_hump(20.0, 5.0), _hump(35.0, 9.0))),
                           first, second)
    ref.merge(other, prefer=prefer)
    assert [c.height.value for c in ref.instrument.extra_components] == [3.0, 8.0, 9.0]


def test_a_component_appended_in_place_and_fitted_keeps_the_others_numbers():
    """One step holds the longer list and the refitted heights, so no content matches."""
    data = _pattern(_model(_chebyshev(), humps=(_hump(20.0, 5.0), _hump(35.0, 9.0))))

    def appended(ref):
        ref.instrument.extra_components.append(_hump(12.0, 3.0))
        ref.run_stage(data, rx.Stage("heights", ["phases.*.scale", X.format("*")], max_iter=3))

    def moved(ref):
        ref.set_values({"instrument.extra_components.1.position": 34.0})
    ref, other = _branched(_start(_chebyshev(), (_hump(20.0, 5.0), _hump(35.0, 9.0))),
                           appended, moved)
    ref.merge(other, prefer="ours")
    assert [c.position.value for c in ref.instrument.extra_components] == [20.0, 34.0, 12.0]


def test_an_edit_that_trades_a_component_for_two_keeps_no_value_of_it():
    def traded(ref):
        _edit(ref, lambda instrument: instrument.extra_components.__setitem__(
            slice(1, 2), [_hump(25.0, 4.0), _hump(12.0, 3.0)]))
    ref, other = _branched(_start(_chebyshev(), (_hump(20.0, 5.0), _hump(35.0, 9.0))),
                           traded, lambda ref: ref.set_values({X.format(1): 8.0}))
    with pytest.warns(UserWarning, match=r"has no such parameter: instrument\.extra_components\.1"
                                         r"\.height\. The paths are"):
        ref.merge(other, prefer="ours")
    assert [c.height.value for c in ref.instrument.extra_components] == [5.0, 4.0, 3.0]


def test_a_merge_gives_a_new_background_none_of_the_old_ones_values():
    """Both backgrounds start at zero, so each coefficient read as moved on one side alone."""
    ref, other = _branched(
        _start(rx.BackgroundChebyshev.with_terms(5)),
        lambda ref: ref.set_values({C.format(0): 90.0}),
        lambda ref: _edit(ref, _put(lambda: BackgroundPSpline.for_range(5.0, 45.0))))
    with pytest.warns(UserWarning, match=r"no such parameter: instrument\.background\.c0\."):
        ref.merge(other, prefer="theirs")
    assert {c.value for c in ref.instrument.background.coefficients} == {0.0}


def test_a_merge_that_leaves_nothing_out_says_nothing():
    """A background only one side changed, and a component gone that nobody moved."""
    ref, other = _branched(
        _start(_chebyshev(), (_hump(20.0, 5.0), _hump(35.0, 9.0))),
        lambda ref: _edit(ref, lambda instrument: instrument.extra_components.pop()),
        lambda ref: ref.set_values({X.format(0): 8.0, C.format(2): 7.0}))
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        ref.merge(other, prefer="ours")
    assert [c.height.value for c in ref.instrument.extra_components] == [8.0]


def test_a_picked_step_frees_its_own_entry():
    data = _pattern(_model(_chebyshev(), humps=(_hump(20.0, 5.0), _hump(35.0, 9.0))))
    ref, other = _branched(
        _start(_chebyshev(), (_hump(20.0, 5.0), _hump(35.0, 9.0))),
        lambda ref: _edit(ref, _hump_in_front),
        lambda ref: ref.run_stage(data, rx.Stage("hump", [X.format(0)], max_iter=2)))
    ref.cherry_pick(other, data)
    assert ref.history[ref._head_id].action.turn_on == [X.format(1)]


def test_a_picked_step_leaves_out_a_term_of_another_background():
    data = _pattern(_model(_chebyshev()))
    ref, other = _branched(
        _start(_chebyshev()), lambda ref: _edit(ref, _put(_spline)),
        lambda ref: ref.run_stage(data, rx.Stage("curve", [C.format(3), "phases.*.scale"])))
    with pytest.warns(UserWarning, match="a list entry this model does not have"):
        ref.cherry_pick(other, data)
    assert ref.history[ref._head_id].action.turn_on == ["phases.*.scale"]


@pytest.mark.parametrize("glob", ["instrument.background.*", "instrument.background.c*"])
def test_a_picked_step_keeps_a_glob_over_a_background_of_another_kind(glob):
    """The glob names no term, so it frees the background there is."""
    data = _pattern(_model(_chebyshev()))
    ref, other = _branched(
        _start(_chebyshev()), lambda ref: _edit(ref, _put(_spline)),
        lambda ref: ref.run_stage(data, rx.Stage("background", [glob])))
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        ref.cherry_pick(other, data)
    assert ref.history[ref._head_id].action.turn_on == [glob]
    assert C.format(6) in ref._free_paths


def test_a_carried_reference_is_known_under_its_new_number():
    """The edit takes the tie along, and the next fit reads it as it stands."""
    ref = _model(_chebyshev(), "tie", X.format(0), X.format(1),
                 (_hump(20.0, 5.0), _hump(35.0, 9.0)))
    data = _pattern(ref)
    _edit(ref, _hump_in_front)
    ref.fit(data, plan=PLAN)
    assert _named(ref) == {X.format(1), X.format(2)}
    _swap_humps(ref.instrument)
    with pytest.raises(ValueError, match="changed in place since"):
        ref.fit(data, plan=PLAN)
