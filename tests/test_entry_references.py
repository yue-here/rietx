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
    HumpComponent,
)
from rietx.schemas.pattern import PatternData
from rietx.schemas.structure import ExpressionRestraint, LinearRestraint, ValueRestraint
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


@pytest.mark.parametrize("old, new", [
    (_chebyshev, _spline), (_spline, lambda: _spline((5.0, 10.0, *KNOTS[1:])))],
    ids=["kind", "knot"])
def test_the_free_set_of_a_background_goes_on_by_number(old, new):
    """Nobody declared it.  A run that had the background free goes on with the new one's."""
    ref = _model(old())
    free = ref._free_again([C.format(k) for k in range(5)])
    _edit(ref, _put(new))
    assert ref._free_paths == free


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
        _series(ref, lambda index, instrument: _put(_spline)(instrument), seen)
    assert [named for named, _ in seen] == [set(), set()]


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


def test_a_merge_gives_a_new_background_none_of_the_old_ones_values():
    """Both backgrounds start at zero, so each coefficient read as moved on one side alone."""
    ref, other = _branched(
        _start(rx.BackgroundChebyshev.with_terms(5)),
        lambda ref: ref.set_values({C.format(0): 90.0}),
        lambda ref: _edit(ref, _put(lambda: BackgroundPSpline.for_range(5.0, 45.0))))
    ref.merge(other, prefer="theirs")
    assert {c.value for c in ref.instrument.background.coefficients} == {0.0}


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
