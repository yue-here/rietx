"""A series started from a finished fit keeps what the fit was told (WP-2430).

``SequentialRefinement(ref)`` and ``refine_sequential(patterns, ref)``: the ties
and the named variables of ``ref`` hold on every pattern, on every rung of the
restart ladder, on the backward walk and on a ``verify_steps`` refit.  The
pattern is LaB6 with one Biso for both atoms, and the tie says boron's is twice
lanthanum's, so a series that loses the tie gives another answer.
"""
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.sequential import SequentialRefinement, _PatternRaised, refine_sequential
from rietx.viz.plots import plot_result
from tests.test_sequential import _start_models
from tests.test_sequential import thermal_patterns as thermal_patterns  # a fixture
from tests.test_site_multiplicity_kept import ALL, _instrument, _toy
from tests.test_site_multiplicity_kept import truth as truth  # a fixture

pytestmark = pytest.mark.xdist_group("series-from-refinement")

LA, B = "phases.0.atoms.La.biso", "phases.0.atoms.B.biso"
PLAN = rx.RefinementPlan([
    rx.Stage("scale", ["phases.*.scale", "instrument.background.*", "instrument.zero_shift",
                       "instrument.profile.w"]),
    rx.Stage("cell", ["phases.*.cell.*"]),
    rx.Stage("biso", ["phases.*.atoms.*.biso", "vars.*"])])


def _told(patterns) -> rx.Refinement:
    ref = rx.Refinement(*_start_models(), history=False)
    ref.add_variable("b_la", 0.5, min=0.0, max=5.0)
    ref.tie(LA, "vars.b_la")
    ref.tie(B, "vars.b_la", scale=2.0)
    ref.fit(patterns[0], plan=PLAN, telemetry=False)
    return ref


@pytest.fixture(scope="module")
def told(thermal_patterns):  # noqa: F811
    return _told(thermal_patterns)


def _ratio(structure) -> float:
    la, b = (a.biso.value for a in structure.phases[0].atoms)
    return b / la


class _Watched(SequentialRefinement):
    """Records the model every fit ended with, and sends pattern 1's warm rungs
    to the cold one."""

    def _fit_one(self, data, label, previous, *args, **kw):
        stamp = kw.get("stamp") or {}
        if (stamp.get("series_pass") == "forward" and stamp["series_index"] == 1
                and previous is not None):
            raise _PatternRaised(RuntimeError("forced to the cold rung"))
        ref, result = super()._fit_one(data, label, previous, *args, **kw)
        self.__dict__.setdefault("seen", []).append(
            (stamp.get("series_pass"), stamp.get("series_index"), _ratio(ref.structure)))
        return ref, result


@pytest.mark.parametrize("direction", ["forward", "both"])
def test_the_ties_hold_on_every_fit_of_the_series(told, thermal_patterns, direction):  # noqa: F811
    runner = _Watched(told)
    # events, so each fit is stamped with its place
    series = runner.fit(thermal_patterns[:3], plan=PLAN, direction=direction,
                        verify_steps=1, events=lambda e: None, telemetry=False)
    assert [e.rung for e in series.entries] == ["cold", "cold", "warm"]
    walks = {"forward", "verify"} | ({"backward"} if direction == "both" else set())
    assert {w for w, _, _ in runner.seen} == walks
    assert [r for _, _, r in runner.seen] == pytest.approx([2.0] * len(runner.seen), rel=1e-12)
    for chain in filter(None, (series, series.backward)):
        for entry in chain.entries:
            value = {p.path: p.value for p in entry.parameters}
            assert value[LA] == value["vars.b_la"]
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    for k, result in enumerate(runner.results_):
        name = f"series_from_refinement_{direction}_p{k}"
        plot_result(result, path=str(out / f"{name}.png"))
        plot_result(result, path=str(out / f"{name}_zoom.png"), two_theta_limits=(3.0, 10.0))


def test_the_tie_changes_the_answer(told, thermal_patterns):  # noqa: F811
    """The control: its two models alone lose the tie, and the numbers move."""
    kept = refine_sequential(thermal_patterns[:2], told, plan=PLAN, telemetry=False)
    lost = refine_sequential(thermal_patterns[:2], told.structure, told.instrument,
                             plan=PLAN, telemetry=False)
    for a, b in zip(kept.entries, lost.entries, strict=True):
        a, b = ({p.path: p for p in e.parameters} for e in (a, b))
        assert a[B].value == pytest.approx(2.0 * a[LA].value, rel=1e-12)
        assert b[B].value < 1.5 * b[LA].value
        assert a[B].value - b[B].value > 3.0 * b[B].stderr


def test_the_series_holds_its_own_copy(told, thermal_patterns):  # noqa: F811
    """What the caller does to the fit afterwards does not reach the series,
    and the series writes nothing back."""
    ref = _told(thermal_patterns)
    at = ref._variables["b_la"].value
    runner = SequentialRefinement(ref)
    ref.untie(B)
    runner.fit(thermal_patterns[:2], plan=PLAN, telemetry=False)
    assert [_ratio(s) for s in runner.fitted_structures.values()] == pytest.approx([2.0] * 2)
    assert set(ref._ties) == {LA} and ref._variables["b_la"].value == at


def test_the_callers_own_hook_adds_to_what_the_fit_was_told(told, thermal_patterns):  # noqa: F811
    def constrain(index, ref):
        ref.set_vary("instrument.zero_shift", False)

    runner = SequentialRefinement(told)
    runner.fit(thermal_patterns[:2], plan=PLAN, constrain=constrain, telemetry=False)
    assert [_ratio(s) for s in runner.fitted_structures.values()] == pytest.approx([2.0] * 2)
    at = told.instrument.zero_shift.value
    assert [i.zero_shift.value for i in runner.fitted_instruments.values()] == [at, at]


@pytest.mark.parametrize("again", [
    lambda ref: ref.add_variable("b_la", 0.4),
    lambda ref: ref.tie(B, LA),
], ids=["a-variable", "a-tie"])
def test_a_hook_that_declares_the_same_again_is_told_why(told, thermal_patterns, again):  # noqa: F811
    """The hook a caller wrote for the two-model call, left in place."""
    runner = SequentialRefinement(told)
    with pytest.raises(ValueError) as caught:
        runner.fit(thermal_patterns[:2], plan=PLAN, telemetry=False,
                   constrain=lambda index, ref: again(ref))
    assert "Leave them out of constrain" in "\n".join(caught.value.__notes__)
    assert runner.results_ == []


def test_without_a_plan_the_settings_of_the_fit_are_refined(thermal_patterns):  # noqa: F811
    ref = _told(thermal_patterns)
    ref.set_vary(["phases.0.scale", "phases.0.cell.a", "vars.b_la", "instrument.background.*"],
                 True)
    runner = SequentialRefinement(ref)
    series = runner.fit(thermal_patterns[:2], telemetry=False)
    assert [_ratio(s) for s in runner.fitted_structures.values()] == pytest.approx([2.0] * 2)
    assert "vars.b_la" in {p.path for p in series.entries[1].parameters}


def test_a_phase_added_ahead_does_not_take_the_tie(told, thermal_patterns):  # noqa: F811
    """``prepare`` puts another phase first, so LaB6 is phase 1 as fitted, and
    a tie read by number would constrain the newcomer."""
    extra = _start_models()[0].phases[0].model_copy(deep=True)
    extra.name = "another"
    extra.scale.value = 1e-7
    seen = []

    def prepare(index, data, structure, instrument):
        structure.phases.insert(0, extra.model_copy(deep=True))

    def constrain(index, ref):
        seen.append({p: [s for s, _ in t.terms] for p, t in ref._ties.items()})
        ref.set_vary("phases.0.*", False)

    plan = rx.RefinementPlan([rx.Stage("few", ["phases.*.scale", "vars.*"], max_iter=4)])
    refine_sequential(thermal_patterns[:1], told, plan=plan, prepare=prepare,
                      constrain=constrain, telemetry=False)
    assert seen[0] == {p.replace("phases.0", "phases.1"): ["vars.b_la"] for p in (LA, B)}


def test_a_reopened_project_keeps_a_collapsed_pairs_atoms(truth, tmp_path):  # noqa: F811
    """The split pair stands on its mirror after the fit, and which count the
    fit used is looked up with the project's own pattern (WP-2418)."""
    xy = tmp_path / "a.xy"
    np.savetxt(xy, np.c_[truth.two_theta, truth.intensity], fmt="%.6f")
    plan = rx.RefinementPlan([ALL])
    project = rx.Project.create(
        tmp_path / "p.rex", pattern=xy, instrument=_instrument(),
        structure=rx.Structure(phases=[_toy(0.27, occ=0.5, free=True)]))
    rwp = project.fit(plan=plan, telemetry=False).statistics.rwp
    reopened = rx.Project.open(tmp_path / "p.rex")
    series = refine_sequential([reopened.data] * 2, reopened.refinement, plan=plan,
                               telemetry=False)
    assert series.rwp == pytest.approx([rwp] * 2, abs=1e-3)      # 0.175 counted afresh


# ------------------------------------------------------------ the first call
def test_the_likeliest_wrong_first_calls_are_refused(told, thermal_patterns):  # noqa: F811
    with pytest.raises(TypeError, match=r"got RefinementResult.*ref, not the result"):
        SequentialRefinement(told.result_)
    with pytest.raises(TypeError, match="brings its own instrument"):
        SequentialRefinement(told, told.instrument)
    with pytest.raises(TypeError, match="brings its own instrument"):
        refine_sequential(thermal_patterns[:2], told, told.instrument)
    with pytest.raises(TypeError, match="needs an instrument"):
        SequentialRefinement(told.structure)
