"""WP-2418 (#2607): a refit run after a fit is measured as that fit was.

A profile interval, a fraction profile and a verified suggestion each read the
χ² of a refit against the χ² of the fit.  Until this the refit's stage had a
name and its paths and nothing else, so a fit whose last stage set
``window_slack_deg`` or ``restraint_weight_scale`` was compared with a refit on
other peak windows or another objective, and the difference was counted as the
parameter's.  On the pattern below at a slack of 0.1° the 95 % interval of the
cell edge read ±14.5 esd, and a zero shift whose true value is 0 was accepted
at ΔBIC +224.

**The fixture** is the issue's: LaB6 and Si simulated at 1.5406 Å, 4000
channels, Poisson noise, 1e5 counts in the strongest channel, true zero shift 0.
Each setting is on the plan's last stage, or on the model or range the fit used.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import WINDOW_AREA_TOL
from rietx.report import SuggestedAction, compare_rivals, predict_then_verify
from rietx.schemas.common import Parameter as P
from rietx.schemas.instrument import (
    BackgroundChebyshev,
    BackgroundFixedPlusChebyshev,
)
from rietx.schemas.structure import Atom, Cell, Phase, Structure, ValueRestraint
from rietx.strategy import cosited_support
from rietx.strategy.fraction_profile import data_chi2
from rietx.strategy.staged import (
    REFIT_CARRIES,
    RefinementPlan,
    Stage,
    refit_stage,
)

pytestmark = pytest.mark.xdist_group("refit-settings")

COUNTS = 20.0
TT = np.arange(20.0, 100.0, 0.02)
A = "phases.0.cell.a"
ZERO, SHIFT = "instrument.zero_shift", "instrument.geometry.capillary_offset_along_beam"
FREE = ["phases.*.scale", "phases.*.cell.*", "instrument.background.*",
        "phases.*.lor_strain", "instrument.profile.w"]


def _atom(el, x, y, z):
    return Atom(label=el, species=el, x=P(value=x), y=P(value=y), z=P(value=z))


def _models(*, restraint=False, blank=False):
    lab6 = Phase(name="LaB6", space_group="P m -3 m", cell=Cell.cubic(4.1569),
                 atoms=[_atom("La", 0.0, 0.0, 0.0), _atom("B", 0.1993, 0.5, 0.5)])
    si = Phase(name="Si", space_group="F d -3 m:2", cell=Cell.cubic(5.4310),
               atoms=[_atom("Si", 0.125, 0.125, 0.125)])
    lab6.scale.value, si.scale.value = 1e-3 * COUNTS, 2e-4 * COUNTS
    lab6.lor_strain.value, si.lor_strain.value = 0.05, 0.10
    if restraint:
        # 1000 ppm off the truth and stiff, so its weight decides the cell
        lab6.restraints = [ValueRestraint(path=A, target=4.1611, sigma=1e-6)]
    inst = rx.Instrument.debye_scherrer(wavelength=1.5406, goniometer_radius_mm=200.0)
    inst.profile.u.value, inst.profile.v.value, inst.profile.w.value = 0.004, -0.002, 0.004
    inst.background = BackgroundChebyshev(
        coefficients=[P(value=v) for v in (200.0, -60.0, 20.0)])
    if blank:
        # a measured blank with its own counting error, at a scale the fit
        # moves from 1 to 0.5: σ² + s²·σ_f² is frozen where the stage starts
        inst.background = BackgroundFixedPlusChebyshev(
            fixed_two_theta=[20.0, 100.0], fixed_intensity=[400.0, 200.0],
            fixed_sigma=[20.0, 15.0], scale=P(value=1.0),
            chebyshev=BackgroundChebyshev(coefficients=[P(value=0.0)]))
    return Structure(phases=[lab6, si]), inst


@pytest.fixture(scope="module")
def data() -> rx.PatternData:
    y = np.asarray(rx.Refinement(*_models(), history=False).predict(TT))
    y = np.random.default_rng(1).poisson(y).astype(float)
    return rx.PatternData(two_theta=TT.tolist(), intensity=y.tolist())


#: setting -> (the last stage's, the plan's, the models', ``fit``'s, the pattern's)
SETTINGS = {
    "default": {},
    "slack": {"stage": {"window_slack_deg": 0.1}},
    "wide-slack": {"stage": {"window_slack_deg": 0.5}},
    "restraint-weight": {"stage": {"restraint_weight_scale": 0.0},
                         "models": {"restraint": True}},
    "ftol": {"stage": {"ftol": 1e-12}},
    "closing-window": {"plan": {"closing_window_tol": 1e-3}},
    "blank-sigma": {"models": {"blank": True}},
    "range": {"fit": {"two_theta_limits": (25.0, 90.0)}},
    "excluded-region": {"data": {"excluded_regions": [(40.0, 45.0)]}},
}


def _fitted(data, setting: str):
    s = SETTINGS[setting]
    if s.get("data"):
        data = data.model_copy(update=s["data"])
    ref = rx.Refinement(*_models(**s.get("models", {})), history=False)
    # stopped on the solver's 1e-9, so a refit of the same model has nowhere to go
    plan = RefinementPlan(stages=[Stage("all", FREE, **s.get("stage", {}))],
                          **{"shift_over_esd_tol": None, "closing_window_tol": None,
                             **s.get("plan", {})})
    ref.fit(data, telemetry=False, plan=plan, **s.get("fit", {}))
    assert ref.result_.status == "converged"
    return ref, data


@pytest.fixture(scope="module", params=list(SETTINGS))
def fitted(request, data):
    return (request.param, *_fitted(data, request.param))


class _Captured(BaseException):
    """Out through every caller's ``except Exception``."""


CALLERS = {
    "profile_interval": lambda ref, data: ref.profile_interval(data, A),
    "profile_fraction": lambda ref, data: ref.profile_fraction(data, "Si"),
    "predict_then_verify": lambda ref, data: predict_then_verify(
        ref, data, SuggestedAction(kind="refine_zero_shift", confidence=1.0,
                                   rationale="", parameter_paths=[ZERO])),
    "compare_rivals": lambda ref, data: compare_rivals(ref, data, (ZERO, SHIFT)),
    "position_support": lambda ref, data: cosited_support._settle(
        ref._trial(record=False), data, "cosited", None, 1.0),
}
#: the callers that read χ² finer than a fit stops, so the stop is their own
TO_MINIMUM = {"profile_interval", "profile_fraction", "position_support"}


@pytest.mark.parametrize("caller", list(CALLERS))
def test_every_refit_measures_the_fits_chi2_at_the_fits_answer(
        fitted, caller, monkeypatch):
    """The stage and keywords each caller really runs, on a trial that frees
    nothing: χ² at the fit's answer is the fit's, to rounding."""
    setting, ref, data = fitted
    seen = {}

    def capture(self, data, stage, **kw):
        seen.update(stage=stage, kw=kw)
        raise _Captured

    with monkeypatch.context() as m:
        m.setattr(rx.Refinement, "run_stage", capture)
        with pytest.raises(_Captured):
            CALLERS[caller](ref, data)
    stage = seen["stage"]
    still = ref._trial(record=False)
    still._free_paths = []
    at = still.run_stage(data, dataclasses.replace(stage, turn_on=[]), **seen["kw"])
    fit = ref.result_.statistics
    assert at.statistics.n_points == fit.n_points
    assert data_chi2(at.statistics) == pytest.approx(data_chi2(fit), rel=1e-12)
    # c_w moves no data χ² at fixed parameters, and a stop moves none at all
    declared = SETTINGS[setting].get("stage", {})
    assert stage.restraint_weight_scale == declared.get("restraint_weight_scale", 1.0)
    assert stage.ftol == (None if caller in TO_MINIMUM else declared.get("ftol"))
    assert seen["kw"]["shift_over_esd_tol"] is None


def test_a_refit_with_the_fits_free_set_stays_at_the_answer(fitted):
    """Same free set, same settings: the refit has nothing to gain and does not
    move.  At c_w = 1 the restraint would pull the cell 1000 ppm.  The bar is
    a twentieth of the 95 % threshold, since a stage solves on windows compiled
    at its start and the refit's start is the answer (0.03 in χ² here)."""
    _, ref, data = fitted
    trial = ref._trial(record=False)
    r = trial._run_refit(data, "again", to_minimum=True)
    fit = ref.result_
    assert data_chi2(r.statistics) == pytest.approx(
        data_chi2(fit.statistics), abs=0.2 * fit.statistics.chi2)
    row, was = r.parameter(A), fit.parameter(A)
    assert abs(row.value - was.value) < 0.02 * was.stderr


def test_every_call_that_only_compiles_reads_the_fits_settings(fitted):
    """``evaluate`` returns the fit's χ², ``predict`` on its grid its curve, and
    ``suggest``'s probe the fit's σ and weight."""
    _, ref, data = fitted
    fit = ref.result_
    assert data_chi2(ref.evaluate(data).statistics) == pytest.approx(
        # nothing is free, so the reduced value has another denominator
        data_chi2(fit.statistics), rel=1e-12)
    np.testing.assert_array_equal(ref.predict(np.asarray(fit.two_theta)),
                                  np.asarray(fit.y_calc))
    table = ref._probe_table("rietveld")
    _, resid, n_data, _, model = ref._probe_state(
        table, data, "rietveld", ref._limits)
    assert float(resid[:n_data] @ resid[:n_data]) == pytest.approx(
        data_chi2(fit.statistics), rel=1e-12)
    assert model.restraint_weight_scale == ref._answer_stage.restraint_weight_scale


@pytest.mark.parametrize("setting", ["default", "slack", "restraint-weight",
                                     "blank-sigma", "closing-window"])
def test_an_interval_agrees_with_the_covariance_and_with_a_scan_of_chi2(
        data, setting):
    """Two references the refit machinery has no part in.

    The cell edge is interior and its profile quadratic, so the 95 % ends sit
    at ±1.96 esd of the covariance.  And a second user, who fixes the edge at
    an end and runs the same plan from the start, finds χ² up by the cut.
    """
    ref, data = _fitted(data, setting)
    row = ref.result_.parameter(A)
    iv = ref.profile_interval(data, A)
    assert iv.lower_stop == iv.upper_stop == "threshold"
    assert iv.fit_is_minimum
    for end, sign in ((iv.lower, -1), (iv.upper, 1)):
        assert (end - row.value) / row.stderr == pytest.approx(1.96 * sign, rel=0.04)
        s = SETTINGS[setting]
        structure, instrument = _models(**s.get("models", {}))
        if s.get("models", {}).get("blank"):
            # σ is frozen at the scale the stage starts from, the fit's start
            assert instrument.background.scale.value == 1.0
            assert ref.instrument.background.scale.value < 0.7
        structure.phases[0].cell = Cell.cubic(end)
        scan = rx.Refinement(structure, instrument, history=False)
        scan.set_vary(A, False)
        r = scan.fit(data, telemetry=False, plan=ref._last_plan)
        assert data_chi2(r.statistics) - iv.chi2_fit == pytest.approx(
            iv.delta_chi2_cut, rel=0.05)


def test_a_coordinate_has_the_interval_its_covariance_gives(data):
    """A site DOF is a step from the stored coordinate, rederived to zero at
    every table build.  Written as an absolute value, each probe added the
    fit's own step and the last probe's to the coordinate again: both sides
    stopped on ``"error"``, or ended where χ² had risen for that reason.
    """
    structure, instrument = _models()
    structure.phases[0].atoms[1].x.value = 0.1985         # the truth is 0.1993
    ref = rx.Refinement(structure, instrument, history=False)
    path = "phases.0.atoms.B.dof.0"
    ref.fit(data, telemetry=False, plan=RefinementPlan(
        stages=[Stage("all", [*FREE, path])], shift_over_esd_tol=None,
        closing_window_tol=1e-3))
    row = ref.result_.parameter(path)
    assert abs(row.value) > row.stderr            # so the fit's step is not 0
    iv = ref.profile_interval(data, path)
    assert iv.lower_stop == iv.upper_stop == "threshold"
    assert (iv.lower - row.value) / row.stderr == pytest.approx(-1.96, rel=0.04)
    assert (iv.upper - row.value) / row.stderr == pytest.approx(1.96, rel=0.04)


def test_a_true_zero_shift_is_not_accepted_on_a_narrow_slack(data):
    """The issue's row: accepted at ΔBIC +224 before."""
    ref, data = _fitted(data, "slack")
    out = CALLERS["predict_then_verify"](ref, data)
    assert out.accepted is not True
    assert out.comparison.delta_bic < 0.0


def test_a_leave_one_out_refit_runs_on_the_answers_windows(data):
    """Three patterns of one specimen: leaving one out names no compromise.

    Before, after a fit with a closing stage each refit ran on wider-cut
    windows, and leaving out any one moved a shared row by 4.7 to 5.5 joint
    esds; now 0.3 to 0.6.
    """
    y = np.asarray(rx.Refinement(*_models(), history=False).predict(TT))
    patterns = [rx.PatternData(
        two_theta=TT.tolist(),
        intensity=np.random.default_rng(seed).poisson(y).astype(float).tolist())
        for seed in (1, 2, 3)]
    joint = rx.JointRefinement(_models()[0], [_models()[1] for _ in patterns])
    res = joint.fit(patterns, telemetry=False, leave_one_out=True,
                    plan=RefinementPlan(stages=[Stage("all", FREE)],
                                        closing_window_tol=1e-3))
    rows = [d for d in res.diagnostics if d.code == "BANK_LEAVE_ONE_OUT"]
    assert len(rows) == 3
    assert all(d.value is not None and d.value < 2.0 for d in rows), \
        [d.message for d in rows]


def test_each_stage_field_is_carried_by_a_refit_or_its_own():
    """A new :class:`Stage` field is asked which it is, here."""
    own = {"name", "turn_on", "turn_off", "max_iter", "seed", "strain_seed",
           "tie_axial_ratios", "one_phase_first"}
    fields = {f.name for f in dataclasses.fields(Stage)}
    assert set(REFIT_CARRIES) | own == fields
    assert not set(REFIT_CARRIES) & own
    ran = Stage("last", ["a.*"], turn_off=["a.b"], max_iter=3, ftol=1e-4, seed=0.3,
                strain_seed=5.0, restraint_weight_scale=2.0, window_slack_deg=0.1,
                lebail_cycles=7, lebail_tol=1e-3, lorentz_window_tol=0.05,
                tie_axial_ratios="auto", one_phase_first=True)
    stage = refit_stage(ran, "refit", ["c"])
    assert {f: getattr(stage, f) for f in REFIT_CARRIES} == \
        {f: getattr(ran, f) for f in REFIT_CARRIES}
    fresh = Stage("refit", ["c"])
    assert {f: getattr(stage, f) for f in own} == {f: getattr(fresh, f) for f in own}
    assert refit_stage(ran, "refit", to_minimum=True).ftol is None
    assert refit_stage(None, "refit") == Stage("refit", [])


def test_the_same_counts_with_other_esds_are_weighed_by_those(fitted):
    """The fit's σ is kept only for the pattern the fit weighed.  Kept for any
    pattern of the same counts, doubled esds left χ² where it was."""
    setting, ref, data = fitted
    if setting == "blank-sigma":
        pytest.skip("the blank's own share of σ does not double")
    doubled = data.model_copy(update={"sigma": (2.0 * data.sig()).tolist()})
    chi2 = data_chi2(ref.evaluate(data).statistics)
    assert data_chi2(ref.evaluate(doubled).statistics) == pytest.approx(
        chi2 / 4.0, rel=1e-12)
    _, resid, n_data, _, _ = ref._probe_state(
        ref._probe_table("rietveld"), doubled, "rietveld", ref._limits)
    assert float(resid[:n_data] @ resid[:n_data]) == pytest.approx(
        chi2 / 4.0, rel=1e-12)


@pytest.mark.parametrize("first, then", [("default", "slack"),
                                         ("slack", "default")])
def test_an_answer_checked_out_is_refitted_under_its_own_settings(
        data, first, then):
    """``report()`` after a checkout gives the step its result back, and a
    refit read against it runs as that step did, never as the later fit.  Under
    the later fit's settings the ends were absent and ±14.5 esd."""
    plans = {s: RefinementPlan(
        stages=[Stage("all", FREE, **SETTINGS[s].get("stage", {}))],
        shift_over_esd_tol=None, closing_window_tol=None) for s in (first, then)}
    ref = rx.Refinement(*_models())
    node = ref.fit(data, plan=plans[first], telemetry=False).node_id
    ref.fit(data, plan=plans[then], telemetry=False)
    ref.checkout(node)
    ref.report()
    row = ref.result_.parameter(A)
    iv = ref.profile_interval(data, A)
    assert iv.lower_stop == iv.upper_stop == "threshold"
    assert (iv.lower - row.value) / row.stderr == pytest.approx(-1.96, rel=0.04)
    assert (iv.upper - row.value) / row.stderr == pytest.approx(1.96, rel=0.04)


def test_a_refit_after_a_return_in_a_project_measures_the_steps_own_channels(
        data, tmp_path):
    """The two halves together: a return puts back the step's excluded regions
    and range (WP-1990), and a refit after it runs under the step's slack
    (WP-2418).  The interval is then the one measured before the later fit."""
    xye = tmp_path / "p.xye"
    np.savetxt(xye, np.c_[data.two_theta, data.intensity, data.sig()], fmt="%.8g")
    structure, instrument = _models()
    p = rx.Project.create(tmp_path / "p.rex", pattern=xye, structure=structure,
                          instrument=instrument)
    x = p.data.two_theta
    p.set_excluded_regions([(60.0, 63.0)])
    ref = p.refinement
    fit = ref.fit(p.data, two_theta_limits=(x[0] + 2.0, x[-1]), telemetry=False,
                  plan=RefinementPlan(
                      stages=[Stage("all", FREE, **SETTINGS["slack"]["stage"])],
                      shift_over_esd_tol=None, closing_window_tol=None))
    before = ref.profile_interval(p.data, A)
    p.set_excluded_regions([])
    # a coarse stage on the way, so the step differs in its stop as well
    later = ref.fit(p.data, two_theta_limits=(x[0], x[-1]), telemetry=False,
                    plan=RefinementPlan(stages=[Stage("scale", FREE[:1]),
                                                Stage("all", FREE)],
                                        intermediate_ftol=1e-3))
    assert later.statistics.n_points > fit.statistics.n_points

    with pytest.warns(UserWarning, match="Excluded regions put back"):
        ref.checkout(fit.node_id)
    ref.report()
    assert p.data.excluded_regions == [(60.0, 63.0)]
    assert ref.evaluate(p.data).statistics.n_points == fit.statistics.n_points
    after = ref.profile_interval(p.data, A)
    assert after.chi2_fit == pytest.approx(before.chi2_fit, rel=1e-12)
    assert (after.lower, after.upper) == pytest.approx(
        (before.lower, before.upper), rel=1e-9)


def test_the_default_window_is_named_by_the_plan(data):
    """What a default fit's refit takes is the declared stages' fraction."""
    ref, _ = _fitted(data, "default")
    assert ref._plan_settings["window_area_tol"] == WINDOW_AREA_TOL
