"""The last stage stops on the undamped shift over its esd (WP-2317 R6).

The driver's half (the reading, the stop, a crawl that does not pass) is
``tests/test_lm_solver.py``'s; the seam that hands the test to the endpoints
alone is ``tests/test_solver_seam.py``'s.  This file holds the plan's half:
the field, its schedule, its refusals, the presets and protocols that keep
1e-9, and what a fit, a hand-run stage and a cherry-pick record.
"""
from __future__ import annotations

import dataclasses

import numpy as np
import pytest

import rietx as rx
import rietx.optimize.lm as lm
from rietx.optimize.statistics import MAX_SHIFT_CONVERGED
from rietx.schemas import PatternData
from rietx.schemas.common import Parameter as P
from rietx.schemas.instrument import BackgroundChebyshev, Dispersion, EmissionLine
from rietx.schemas.plan import PREDICTED_CHI2_REDUCTION_TOL, SHIFT_OVER_ESD_TOL, PlanSpec
from rietx.strategy.refit import _collapse
from rietx.strategy.staged import CLOSING_STAGE_NAME
from tests.test_refine_synthetic import perturbed_models, synthesize

SHORT = [
    rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"], max_iter=40),
    rx.Stage("cell", ["phases.*.cell.*", "phases.*.scale"], max_iter=40),
]


def _plan(**kw) -> rx.RefinementPlan:
    return rx.RefinementPlan(stages=[rx.Stage(**vars(s)) for s in SHORT], **kw)


@pytest.fixture(scope="module")
def pattern():
    return synthesize()


@pytest.fixture(scope="module")
def fitted(pattern):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    return ref, ref.fit(pattern, plan=_plan())


def test_the_stop_quotes_the_convergence_band_the_report_reads():
    # one number, McCusker et al. (1999) §7, on both sides of the fit
    assert SHIFT_OVER_ESD_TOL == MAX_SHIFT_CONVERGED == 0.1
    assert rx.RefinementPlan(stages=[]).shift_over_esd_tol == SHIFT_OVER_ESD_TOL
    assert PlanSpec().shift_over_esd_tol == SHIFT_OVER_ESD_TOL


def test_the_endpoints_alone_take_the_shift_test():
    # an intermediate stage seeds the next, so it stops on its ftol
    assert _plan().stage_shift_tols() == [None, 0.1]
    # the closing stage is an endpoint too
    closed = _plan(closing_window_tol=1e-3)
    assert [s.name for s in closed.run_stages()][-1] == CLOSING_STAGE_NAME
    assert closed.stage_shift_tols() == [None, 0.1, 0.1]
    # a stage's own ftol is the stop it asked for, and the closing stage copies it
    own = rx.RefinementPlan(stages=[SHORT[0], rx.Stage("cell", SHORT[1].turn_on, ftol=1e-12)],
                            closing_window_tol=1e-3)
    assert own.stage_shift_tols() == [None, None, None]
    assert rx.RefinementPlan(stages=[SHORT[0]]).stage_shift_tols() == [0.1]
    assert _plan(shift_over_esd_tol=None).stage_shift_tols() == [None, None]
    assert _plan(shift_over_esd_tol=0.05).stage_shift_tols() == [None, 0.05]
    # parallel to the other two schedules
    assert len(closed.stage_shift_tols()) == len(closed.stage_ftols()) \
        == len(closed.stage_window_tols())


@pytest.mark.parametrize("bad", [0.0, -0.1, float("nan"), float("inf"), True, "0.1"])
def test_a_shift_that_cannot_be_met_is_refused_where_it_is_read(bad, fitted, pattern):
    with pytest.raises(ValueError, match="shift_over_esd_tol"):
        PlanSpec(stages=[], shift_over_esd_tol=bad)
    with pytest.raises(ValueError, match="shift_over_esd_tol"):
        _plan(shift_over_esd_tol=bad).stage_shift_tols()
    ref, _ = fitted
    with pytest.raises(ValueError, match="shift_over_esd_tol"):
        ref.run_stage(pattern, rx.Stage("polish", ["phases.*.scale"]),
                      shift_over_esd_tol=bad)


def test_the_field_round_trips_and_survives_the_series_collapse():
    for tol in (0.05, None):
        plan = _plan(shift_over_esd_tol=tol)
        spec = PlanSpec.from_plan(plan)
        assert spec.shift_over_esd_tol == tol
        assert PlanSpec.model_validate_json(spec.model_dump_json()).to_plan() == plan
        # a warm series refit is the compressed plan, and stops as it does
        assert _collapse(plan).shift_over_esd_tol == tol


def test_the_calibration_preset_keeps_the_tight_stop():
    # WP-2222's first compounding place: a held instrument carries the
    # calibration's error into every later fit
    assert rx.RefinementPlan.instrument_calibrate().shift_over_esd_tol is None
    assert rx.RefinementPlan.mccusker_default().shift_over_esd_tol == SHIFT_OVER_ESD_TOL


def test_a_fit_records_the_stop_each_stage_ran(fitted):
    ref, result = fitted
    assert [s.shift_over_esd_tol for s in result.stages] == [None, 0.1]
    nodes = [n for n in ref.history.nodes.values() if n.action.kind == "stage"]
    assert [n.action.shift_over_esd_tol for n in nodes[-2:]] == [None, 0.1]
    # the default prints nothing, so a plain stage's script line is unchanged
    assert "shift_over_esd_tol" not in nodes[-1].action.api_call()
    # the trials a report runs on the caller's behalf stop as the fit did
    assert ref._plan_settings["shift_over_esd_tol"] == 0.1


def test_a_stage_records_the_number_its_shift_test_read(fitted):
    # the stop's own reading travels with its verdict (WP-2317, R6's record):
    # an intermediate stage ran no test, and the last stage's reading is
    # under its tolerance exactly where the test ended it
    _, result = fitted
    first, last = result.stages
    assert first.shift_over_esd is None
    assert last.shift_over_esd is not None
    assert (last.shift_over_esd < last.shift_over_esd_tol) == (
        last.termination == "shift_over_esd")


def test_run_stage_defaults_to_the_shift_test_and_records_what_it_ran(fitted, pattern):
    ref, _ = fitted
    stage = rx.Stage("polish", ["phases.*.scale"])
    out = ref.run_stage(pattern, stage)
    assert ref.history[out.node_id].action.shift_over_esd_tol == SHIFT_OVER_ESD_TOL

    out = ref.run_stage(pattern, stage, shift_over_esd_tol=None)
    action = ref.history[out.node_id].action
    assert action.shift_over_esd_tol is None
    assert action.api_call().endswith("shift_over_esd_tol=None)")
    assert ref._plan_settings["shift_over_esd_tol"] is None

    # a stage's own ftol switches the test off, and the line says nothing of it
    out = ref.run_stage(pattern, rx.Stage("polish", ["phases.*.scale"], ftol=1e-12))
    action = ref.history[out.node_id].action
    assert action.shift_over_esd_tol is None
    assert "shift_over_esd_tol" not in action.api_call()

    # a cherry-pick replays what the node ran, never the keyword's default
    tight = ref.run_stage(pattern, stage, shift_over_esd_tol=None)
    picked = ref.cherry_pick(tight.node_id, pattern)
    assert ref.history[picked.node_id].action.shift_over_esd_tol is None


def test_a_profile_interval_refits_to_the_solvers_own_stop(fitted, pattern, monkeypatch):
    # the settle test reads chi2 to a hundredth of the threshold, finer than a
    # stop at a tenth of each esd promises, so every refit runs at 1e-9
    ref, _ = fitted
    ref.run_stage(pattern, rx.Stage("cell", SHORT[1].turn_on))
    assert ref._plan_settings["shift_over_esd_tol"] == SHIFT_OVER_ESD_TOL
    seen = []
    original = lm.minimize

    def spy(*args, **kwargs):
        seen.append(kwargs.get("shift_tol"))
        return original(*args, **kwargs)

    monkeypatch.setattr(lm, "minimize", spy)
    interval = ref.profile_interval(pattern, "phases.0.cell.a", max_refits=6)
    assert seen and set(seen) == {None}
    assert interval is not None


def test_a_trf_fit_records_no_shift_test(pattern):
    # only the LM driver runs the test, so a trf stage records none rather
    # than a test that never ran (WP-1076's rule; generality review of R6)
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, solver="trf")
    result = ref.fit(pattern, plan=_plan())
    assert [s.shift_over_esd_tol for s in result.stages] == [None, None]
    assert "shift_over_esd" not in {s.termination for s in result.stages}
    out = ref.run_stage(pattern, rx.Stage("polish", ["phases.*.scale"]))
    assert ref.history[out.node_id].action.shift_over_esd_tol is None
    assert [s.shift_over_esd for s in result.stages] == [None, None]


def test_a_stage_stopped_at_its_start_still_reports_its_final_shift(fitted, pattern):
    # a stage started at its answer accepts no step, and the reported
    # convergence quantity is then the step the test read, not None
    ref, _ = fitted
    out = ref.run_stage(pattern, rx.Stage("again", list(SHORT[-1].turn_on)))
    assert out.stages[-1].termination == "shift_over_esd"
    shift = out.statistics.max_shift_over_esd
    assert shift is not None and shift < MAX_SHIFT_CONVERGED
    # both read the step the test read; the test's esd leaves out the
    # Berar-Lelann factor and caps chi2_red at 1, so it is never the wider
    reading = out.stages[-1].shift_over_esd
    assert reading is not None and reading < SHIFT_OVER_ESD_TOL
    assert reading >= shift * (1.0 - 1e-6)


# ------------------------------- the fall in chi2 that holds the stop back --
_TWO_PEAKS = np.arange(32.0, 46.0, 0.01)


def _nio(scale: float, b_ni: float, b_o: float, **kw) -> rx.Refinement:
    """#2721's model: NiO over two reflections, a scale and two B values."""
    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    ins.source.dispersion = Dispersion()
    ins.source.lines.append(EmissionLine(wavelength=1.39222, weight=P(value=0.2, min=0.0)))
    ins.profile.w.value, ins.profile.x.value, ins.profile.y.value = 0.02, 0.0, 0.0
    ins.background = BackgroundChebyshev(coefficients=[P(value=100.0)])

    def atom(el, at, b):
        return rx.Atom(label=el, species=el, x=P(value=at), y=P(value=at), z=P(value=at),
                       biso=P(value=b, min=-np.inf, max=np.inf))

    a, right = P(value=4.1771), P(value=90.0)
    phase = rx.Phase(name="NiO", space_group="F m -3 m", scale=P(value=scale, min=0.0),
                     cell=rx.Cell(a=a, b=a, c=a, alpha=right, beta=right, gamma=right),
                     atoms=[atom("Ni", 0.0, b_ni), atom("O", 0.5, b_o)])
    return rx.Refinement(rx.Structure(phases=[phase]), ins, **kw)


@pytest.fixture(scope="module")
def two_peaks():
    """The issue's pattern, 4 million counts at the top, and its true scale."""
    def pattern(y):
        return PatternData(two_theta=_TWO_PEAKS.tolist(),
                           intensity=np.asarray(y, float).tolist())

    blank = pattern(np.ones(len(_TWO_PEAKS)))
    k = 4e6 / (np.max(_nio(1.0, 0.4, 0.6, history=False).predict(blank)) - 100.0)
    y = np.random.default_rng(3).poisson(_nio(k, 0.4, 0.6, history=False).predict(blank))
    return pattern(y), k


_CORRELATED = rx.Stage("b", ["phases.*.scale", "phases.*.atoms.*.biso"])


@pytest.fixture(scope="module")
def correlated(two_peaks):
    """That pattern fitted from B = 0.7, and the same last stage as 1.15 stopped it."""
    data, k = two_peaks
    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"]), _CORRELATED])
    ref = _nio(k, 0.7, 0.7)
    result = ref.fit(data, plan=plan)
    start = ref.history.nodes[result.node_id].parents[0]
    ref.checkout(start)
    short = ref.run_stage(data, _CORRELATED, predicted_chi2_reduction_tol=None)
    return ref, result, short, start


def test_correlated_parameters_do_not_stop_a_fit_above_its_minimum(two_peaks, correlated):
    """#2721: no single shift reaches a tenth of its esd at chi2_red 1.21,
    and the step they make together still lowers chi2 by 12 %."""
    data, k = two_peaks
    _, result, short, _ = correlated
    assert short.status == result.status == "converged"
    assert short.stages[-1].termination == "shift_over_esd"
    assert short.statistics.chi2 == pytest.approx(1.2067, abs=2e-3)
    assert short.stages[-1].predicted_chi2_reduction == pytest.approx(0.12, abs=0.01)

    last = result.stages[-1]
    assert last.termination == "shift_over_esd"
    assert last.predicted_chi2_reduction <= PREDICTED_CHI2_REDUCTION_TOL
    tight = _nio(k, 0.7, 0.7, history=False).fit(
        data, plan=rx.RefinementPlan(stages=[dataclasses.replace(_CORRELATED, ftol=1e-12)]))
    assert result.statistics.chi2 == pytest.approx(tight.statistics.chi2, rel=1e-3)

    def esds(r):
        return np.array([p.stderr for p in r.parameters if p.vary])

    # the harm was the error bars, and never the values
    np.testing.assert_allclose(esds(result), esds(tight), rtol=0.01)
    assert np.all(esds(short) > 1.4 * esds(tight))
    values = [np.array([p.value for p in r.parameters if p.vary]) for r in (short, tight)]
    assert np.all(np.abs(values[0] - values[1]) < 0.1 * esds(tight))


def test_an_ordinary_fit_reads_a_small_fall_and_stops_as_it_did(fitted, pattern):
    """The check only reads where the shift test would stop anyway, so a fit
    with less than 1 % of chi2 to come is the one before it, to the bit."""
    ref, result = fitted
    assert [s.predicted_chi2_reduction is None for s in result.stages] == [True, False]
    assert 0.0 <= result.stages[-1].predicted_chi2_reduction < 1e-4
    start = ref.history.nodes[result.node_id].parents[0]
    runs = []
    for tol in (PREDICTED_CHI2_REDUCTION_TOL, None):
        ref.checkout(start)
        out = ref.run_stage(pattern, SHORT[1], predicted_chi2_reduction_tol=tol)
        runs.append(([(p.path, p.value, p.stderr) for p in out.parameters],
                     out.stages[-1].n_iterations, out.stages[-1].predicted_chi2_reduction))
    assert runs[0] == runs[1]


def test_a_recorded_stop_replays_as_it_ran(two_peaks, correlated):
    """A node written before #2721 stopped on its shifts alone, so its
    cherry-pick and its printed line say so, and a new node's do not."""
    data, _ = two_peaks
    ref, result, short, start = correlated
    new, old = (ref.history[r.node_id].action for r in (result, short))
    assert new.predicted_chi2_reduction_tol == PREDICTED_CHI2_REDUCTION_TOL
    assert "predicted_chi2_reduction_tol" not in new.api_call()
    assert old.predicted_chi2_reduction_tol is None
    assert old.api_call().endswith(", predicted_chi2_reduction_tol=None)")
    # a document without the key is a node from before it
    stored = old.model_dump(mode="json")
    del stored["predicted_chi2_reduction_tol"]
    assert rx.NodeAction.model_validate(stored) == old

    for node, chi2 in ((short.node_id, short.statistics.chi2),
                       (result.node_id, result.statistics.chi2)):
        ref.checkout(start)
        again = ref.cherry_pick(node, data)
        assert again.statistics.chi2 == chi2
        assert (ref.history[again.node_id].action.predicted_chi2_reduction_tol
                == ref.history[node].action.predicted_chi2_reduction_tol)
        # and a trial read against that answer stops as it did
        assert (ref._plan_settings["predicted_chi2_reduction_tol"]
                == ref.history[node].action.predicted_chi2_reduction_tol)


def test_a_refit_read_against_an_older_stop_stops_as_it_did(two_peaks):
    """A block test compares its refit's chi2 with the fit's, so a refit of
    an answer that stopped on its shifts alone stops on them too.  Revert:
    at the default limit the refit goes on to chi2_red 1.06."""
    from rietx.report.distortion import _fit_one_stage

    data, k = two_peaks
    ref = _nio(k, 0.7, 0.7)
    short = ref.run_stage(data, _CORRELATED, predicted_chi2_reduction_tol=None)
    assert short.stages[-1].predicted_chi2_reduction > PREDICTED_CHI2_REDUCTION_TOL
    trial = ref._trial(record=False)
    refit = _fit_one_stage(trial, data, _CORRELATED.turn_on, mode="rietveld",
                           limits=None, name="refit")
    assert refit.stages[-1].termination == "shift_over_esd"
    assert refit.statistics.chi2 == pytest.approx(short.statistics.chi2, rel=1e-6)
    assert trial._plan_settings["predicted_chi2_reduction_tol"] is None


def test_the_limit_is_recorded_only_where_a_shift_test_ran(fitted, pattern):
    ref, result = fitted
    nodes = [n for n in ref.history.nodes.values() if n.action.kind == "stage"]
    by_name = {n.action.name: n.action for n in nodes}
    assert by_name["scale_bkg"].predicted_chi2_reduction_tol is None
    assert "predicted_chi2_reduction_tol" not in by_name["scale_bkg"].api_call()
    # no shift test, nothing to hold back
    out = ref.run_stage(pattern, rx.Stage("polish", ["phases.*.scale"]),
                        shift_over_esd_tol=None)
    assert ref.history[out.node_id].action.predicted_chi2_reduction_tol is None
    assert out.stages[-1].predicted_chi2_reduction is None


@pytest.mark.parametrize("bad", [0.0, -0.01, 1.0, float("nan"), float("inf"), True, "0.01"])
def test_a_fall_that_is_no_fraction_is_refused(bad, fitted, pattern):
    ref, _ = fitted
    with pytest.raises(ValueError, match="predicted_chi2_reduction_tol"):
        ref.run_stage(pattern, rx.Stage("polish", ["phases.*.scale"]),
                      predicted_chi2_reduction_tol=bad)
