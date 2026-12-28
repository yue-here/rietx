"""``fit(pawley_intensity_penalty=w)``: a background found under a penalty, then held.

What the argument does to a crowded pattern is measured in
``docs/wp/2368-probe/penalty_api.py``.  These tests pin the machinery on a small
clean pattern: what is refused, that the answer is the plain fit at the held
background, what the result and the history record, and that the caller's own
settings come back.  The penalty's rows are ``test_pawley_intensity_penalty.py``'s.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import Refinement, replay
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.strategy import pawley_penalty
from tests.test_api_choices import no_compile  # noqa: F401 - a fixture
from tests.test_refine_synthetic import perturbed_models, synthesize

OUT = Path(__file__).parent / "output"
BKG = [f"instrument.background.c{k}" for k in range(3)]
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("background", ["instrument.background.*"]),
    rx.Stage("cell and widths", ["phases.0.cell.a", "instrument.zero_shift",
                                 "instrument.profile.w"])])
W = 0.3


@pytest.fixture(scope="module")
def pattern():
    return synthesize()


def _fit(pattern, w=None, *, history=False, plan=PLAN, setup=None, **kw):
    ref = Refinement(*perturbed_models(), history=history)
    if setup is not None:
        setup(ref)
    return ref, ref.fit(pattern, mode="pawley", plan=plan,
                        pawley_intensity_penalty=w, **{"telemetry": False, **kw})


@pytest.fixture(scope="module")
def fitted(pattern):
    return _fit(pattern, W, history=True)


def _rows(result):
    return [(p.path, p.value, p.stderr) for p in result.parameters]


@pytest.mark.usefixtures("no_compile")
@pytest.mark.parametrize("value", [-0.1, float("nan"), float("inf"), True, "0.3", [0.3]])
def test_a_value_that_is_no_weight_is_refused_before_any_work(pattern, value):
    with pytest.raises(ValueError, match="pawley_intensity_penalty is the weight"):
        _fit(pattern, value)


@pytest.mark.usefixtures("no_compile")
@pytest.mark.parametrize("mode", ["rietveld", "lebail"])
def test_a_mode_other_than_pawley_is_refused_before_any_work(
        pattern, mode):
    s, ins = perturbed_models()
    with pytest.raises(ValueError, match="pawley_intensity_penalty works in mode='pawley' alone"):
        rx.refine(pattern, s, ins, mode=mode, plan=PLAN, pawley_intensity_penalty=W)
    with pytest.raises(ValueError, match="works in mode='pawley' alone"):
        rx.refine_sequential([pattern] * 2, s, ins, mode=mode, plan=PLAN,
                             pawley_intensity_penalty=W)


@pytest.mark.usefixtures("no_compile")
def test_a_fit_with_no_background_to_find_is_refused_before_any_work(pattern):
    with pytest.raises(ValueError, match="refines no background parameter"):
        _fit(pattern, W, setup=lambda r: r.hold("instrument.background.*"))


def test_nothing_and_zero_are_the_fit_without_it(pattern):
    """Bit for bit, in every mode: 0 asks for nothing."""
    plain = Refinement(*perturbed_models(), history=False).fit(
        pattern, mode="pawley", plan=PLAN, telemetry=False)
    for w in (None, 0, 0.0):
        _, res = _fit(pattern, w)
        assert _rows(res) == _rows(plain)
        assert res.y_calc == plain.y_calc
        assert res.pawley_intensity_penalty is None
    s, ins = perturbed_models()
    assert rx.refine(pattern, s, ins, plan=PLAN, telemetry=False,
                     pawley_intensity_penalty=0).pawley_intensity_penalty is None


def test_the_answer_is_the_plain_fit_at_the_background_the_penalised_one_found(
        pattern, fitted):
    ref, res = fitted
    # the two fits that find it, by hand
    free = Refinement(*perturbed_models(), history=False)
    first = free.fit(pattern, mode="pawley", plan=PLAN, telemetry=False)
    chi2 = float(np.sum(((np.asarray(first.y_obs) - np.asarray(first.y_calc))
                         / np.asarray(first.sigma)) ** 2))
    assert res.pawley_intensity_penalty.chi2_free == chi2
    under = Refinement(*perturbed_models(), history=False)
    under._pawley_penalty = dict(intensity_penalty=W * chi2,
                                 intensity_sum=free._model.pawley_intensity_sum())
    second = under.fit(pattern, mode="pawley", plan=PLAN, telemetry=False)
    found = {p: second.parameter(p).value for p in BKG}
    assert all(found[p] != first.parameter(p).value for p in BKG)

    # and the third, whose rows carry no penalty
    assert {e.path: e.value for e in ref.parameters() if e.path in BKG} == found
    hand = Refinement(*perturbed_models(), history=False)
    hand.set_values(found)
    hand.hold("instrument.background.*")
    third = hand.fit(pattern, mode="pawley", plan=PLAN, telemetry=False)
    assert _rows(third) == _rows(res)
    assert third.y_calc == res.y_calc
    pytest.importorskip("matplotlib")
    OUT.mkdir(exist_ok=True)
    from rietx.viz.plots import plot_result
    plot_result(res, path=str(OUT / "pawley_penalty_lab6.png"))


def test_the_result_says_what_ran_and_survives_json(fitted):
    _, res = fitted
    rec = res.pawley_intensity_penalty
    assert (rec.weight, rec.held, rec.free_status, rec.penalised_status) == (
        W, BKG, "converged", "converged")
    # a held curve has no esd of its own
    assert res.y_background_esd is None
    assert not {p.path for p in res.parameters} & set(BKG)
    # the caller held nothing, so no message says a plan met a hold
    assert "HOLD_BLOCKED_PLAN" not in {d.code for d in res.diagnostics}
    back = type(res).model_validate_json(res.model_dump_json())
    assert back.pawley_intensity_penalty == rec


def test_the_history_is_made_of_ordinary_steps(pattern, fitted):
    ref, res = fitted
    nodes = list(ref.history.nodes.values())
    assert [n.action.kind for n in nodes] == ["root", "set_value", "set_vary", "stage", "stage",
                                       "set_vary"]
    assert nodes[1].notes["pawley_intensity_penalty"] == "0.3"
    # the last stage's step replays to the answer, and a checkout restores it
    last = nodes[4]
    replayed = replay(ref.history, last.id, pattern)
    np.testing.assert_allclose(replayed.y_calc, res.y_calc, rtol=1e-6)
    other = Refinement(*perturbed_models(), history=ref.history)
    other.checkout(last.id)
    assert ({e.path: e.value for e in other.parameters()}
            == {e.path: e.value for e in ref.parameters()})


@pytest.mark.parametrize("setting", [None, True])
def test_the_callers_background_setting_comes_back(pattern, setting):
    def setup(ref):
        ref.set_vary("instrument.background.*", setting)
        ref.set_vary(["phases.0.cell.a", "instrument.profile.w"], True)

    # plan=None runs the flags, so the setting is what frees the background
    plan = None if setting else PLAN
    ref, res = _fit(pattern, W, setup=setup, plan=plan)
    assert res.pawley_intensity_penalty.held == BKG
    table = ref._table_for(ref.structure)
    assert [table.setting(p) for p in BKG] == [setting] * 3
    # so a second call finds a background again, and is not refused
    again = ref.fit(pattern, mode="pawley", plan=plan, telemetry=False,
                    pawley_intensity_penalty=W)
    assert again.pawley_intensity_penalty.held == BKG


def test_all_at_once_and_a_spline_background(pattern):
    def spline(ref):
        ref.edit(instrument=ref.instrument.model_copy(update={
            "background": rx.auto_background(pattern, seed=True).background}))

    _, res = _fit(pattern, W, staged=False)
    assert res.pawley_intensity_penalty.held == BKG and len(res.stages) == 1
    _, res = _fit(pattern, W, setup=spline)
    assert res.status == "converged"
    assert len(res.pawley_intensity_penalty.held) > 3


def test_the_whole_curve_is_held_and_a_variable_that_moves_it(pattern):
    """A declared hump is drawn as background, so left free it would fall in the
    fit that has no penalty.  A declared peak is not."""
    def declare(ref):
        P = rx.Parameter
        ref.edit(instrument=ref.instrument.model_copy(update={"extra_components": [
            rx.HumpComponent(position=P(value=12.0), height=P(value=5.0, min=0.0),
                             fwhm=P(value=6.0, min=2.0)),
            rx.PeakComponent(center=P(value=15.0, min=14.5, max=15.5), area=P(value=1.0, min=0.0))]}))
        ref.tie_equal(BKG[1:], source=BKG[1])
        ref.set_vary(["instrument.background.*", "phases.0.cell.a",
                      "instrument.extra_components.*.height",
                      "instrument.extra_components.*.area"], True)

    ref, res = _fit(pattern, W, setup=declare, plan=None)
    assert res.pawley_intensity_penalty.held == [
        *BKG[:2], "instrument.extra_components.0.height"]
    assert "instrument.extra_components.1.area" in {p.path for p in res.parameters}


def test_a_background_row_a_later_stage_fixes_is_held_too(pattern):
    """Left out, the answer's own first stage would refine it with no penalty."""
    plan = rx.RefinementPlan(stages=[
        rx.Stage("background", ["instrument.background.*"]),
        rx.Stage("cell", ["phases.0.cell.a"], turn_off=[BKG[2]])])
    _, res = _fit(pattern, W, plan=plan)
    assert res.pawley_intensity_penalty.held == BKG
    assert not any(set(s.freed) & set(BKG) for s in res.stages)


def test_a_first_fit_with_no_intensity_at_all_sets_no_scale(pattern):
    """Noise alone over a short range can leave every intensity on zero."""
    tt = np.asarray(pattern.two_theta)
    noise = np.random.default_rng(3).poisson(200, len(tt)).astype(float)
    flat = pattern.model_copy(update={"intensity": list(noise), "sigma": None})
    _, res = _fit(flat, W, plan=rx.RefinementPlan(stages=PLAN.stages[:1]),
                  two_theta_limits=(tt[0], 14.0))
    assert res.status == "converged"
    assert res.pawley_intensity_penalty.intensity_sum_free == 0.0


@pytest.mark.parametrize("at", ["first", "penalised"])
def test_a_stop_while_the_background_is_sought_changes_nothing(pattern, monkeypatch, at):
    token = CancelToken()
    real = pawley_penalty._preparatory

    def stop(ref, data, plan, window, staged, cancel, which, penalty=None):
        if which == at:
            token.cancel()
        return real(ref, data, plan, window, staged, cancel, which, penalty)

    monkeypatch.setattr(pawley_penalty, "_preparatory", stop)
    ref = Refinement(*perturbed_models())
    before = ref.structure.model_dump(), ref.instrument.model_dump()
    with pytest.raises(RefinementCancelled) as info:
        ref.fit(pattern, mode="pawley", plan=PLAN, telemetry=False, cancel=token,
                pawley_intensity_penalty=W)
    assert info.value.node_id == ref._head_id
    assert (ref.structure.model_dump(), ref.instrument.model_dump()) == before


def test_a_diverged_search_raises_and_changes_nothing(pattern, monkeypatch):
    monkeypatch.setattr(pawley_penalty, "_chi2", lambda result: float("nan"))
    ref = Refinement(*perturbed_models())
    before = ref.structure.model_dump(), ref.instrument.model_dump()
    with pytest.raises(RuntimeError, match="its first fit\\s+diverged"):
        ref.fit(pattern, mode="pawley", plan=PLAN, telemetry=False,
                pawley_intensity_penalty=W)
    assert (ref.structure.model_dump(), ref.instrument.model_dump()) == before


def test_one_run_and_the_answers_events_alone(pattern, tmp_path, monkeypatch):
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    seen = []
    _fit(pattern, W, events=seen.append, telemetry=str(tmp_path))
    starts = [e["data"]["stage"] for e in seen if e["kind"] == "stage_start"]
    assert starts == ["background", "cell and widths"]
    assert len([p for p in tmp_path.rglob("meta.json")]) == 1
    assert len([p for p in tmp_path.rglob("summary.txt")]) == 1


@pytest.mark.parametrize("at", ["first", "penalised"])
def test_a_run_stopped_while_the_background_is_sought_is_recorded_as_cancelled(
        pattern, tmp_path, monkeypatch, at):
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    token = CancelToken()
    real = pawley_penalty._preparatory

    def stop(*args):
        if args[6] == at:
            token.cancel()
        return real(*args)

    monkeypatch.setattr(pawley_penalty, "_preparatory", stop)
    with pytest.raises(RefinementCancelled):
        _fit(pattern, W, cancel=token, telemetry=str(tmp_path))
    status, = tmp_path.rglob("status.json")
    assert json.loads(status.read_text(encoding="utf-8"))["state"] == "cancelled"


def test_a_project_and_a_series_take_it(pattern, tmp_path):
    xy = tmp_path / "lab6.xye"
    np.savetxt(xy, np.column_stack([pattern.two_theta, pattern.intensity, pattern.sig()]))
    s, ins = perturbed_models()
    project = rx.Project.create(tmp_path / "p.rex", pattern=xy, structure=s, instrument=ins)
    res = project.fit(mode="pawley", plan=PLAN, pawley_intensity_penalty=W, telemetry=False)
    assert res.pawley_intensity_penalty.weight == W
    values = {e.path: e.value for e in project.refinement.parameters()}
    again = rx.Project.open(tmp_path / "p.rex")
    assert {e.path: e.value for e in again.refinement.parameters()} == values

    runner = rx.SequentialRefinement(*perturbed_models())
    series = runner.fit([pattern] * 2, mode="pawley", plan=PLAN, telemetry=False,
                        pawley_intensity_penalty=W)
    assert len(series.entries) == 2
    assert [r.pawley_intensity_penalty.weight for r in runner.results_] == [W, W]


def test_a_refit_read_against_the_answer_holds_the_same_background(pattern):
    """The setting is back to refine by then, and the refit would free the curve."""
    def flags(ref):
        ref.set_vary(["instrument.background.*", "phases.0.cell.a"], True)

    ref, res = _fit(pattern, 3.0, setup=flags, plan=None)
    trial = ref._trial(record=False)
    refit = trial._run_refit(pattern, "refit")
    assert refit.statistics.n_free_parameters == res.statistics.n_free_parameters
    assert not {p.path for p in refit.parameters} & set(BKG)
    # a refit that asks for a held row still gets it
    freed = ref._trial(record=False)._run_refit(pattern, "free", [BKG[0]])
    assert {p.path for p in freed.parameters} & set(BKG) == {BKG[0]}
    # and the caller's next fit without the penalty holds nothing
    again = ref.fit(pattern, mode="pawley", telemetry=False)
    assert set(BKG) <= {p.path for p in again.parameters}
    assert ref._trial(record=False)._answer_held_by_penalty == ()


def test_a_series_bound_that_cuts_the_penalised_fit_escalates(pattern):
    """The answer's own stages converge there, so they alone would hide the cut."""
    tt = np.asarray(pattern.two_theta)
    rng = np.random.default_rng(0)
    hump = 20 * np.exp(-((tt - tt.mean()) / 8) ** 2)
    patterns = [pattern.model_copy(update={"sigma": None, "intensity": list(
        rng.poisson(np.maximum(np.asarray(pattern.intensity) + (k == 5) * hump, 1))
        .astype(float))}) for k in range(6)]
    series = rx.SequentialRefinement(*perturbed_models(), history=False).fit(
        patterns, mode="pawley", plan=PLAN, telemetry=False,
        pawley_intensity_penalty=3.0, first_rung_factor=0.3)
    assert series.entries[-1].rungs_tried[:2] == ["warm", "warm_staged"]
