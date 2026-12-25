"""WP-1929: the profile interval, ``Refinement.profile_interval``.

A row the fit left on its bound keeps its value and its marginal esd, and is
flagged.  A Wald esd is no interval there, since an estimate on the boundary
has no symmetric sampling distribution (Self & Liang, 1987), so the number a
caller can quote is a profile interval: pin the parameter, refit the rest, and
read where the data's χ² has risen by a χ²₁ quantile.

**The fixture.**  LaB₆ under one wavelength, synthesised with instrument W at
0.0020 deg² and fitted with W fixed at 0.0024.  Every peak in the model is
then a little too broad in its Gaussian part, so the phase's own
``gauss_size``, which can only add Gaussian width, is pushed onto its floor of
0 by the data rather than by noise: the LM active set holds it there and
``FLOOR_HIT`` fires.  The cell is interior and nearly uncorrelated with the
widths, which makes ``cell.a`` the quadratic control.  A fit costs 0.07 s and a
profile under a second (macOS arm64, ``[dev]``).

The real-data case, BT-1's Lorentzian ``y`` on its floor, is
``tests/test_acceptance_wavelength.py``'s, which is slow.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import chi2

import rietx as rx
from rietx import Instrument, PatternData
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.interval import (
    PARAMETER_INTERVAL_CHI2_TOL,
    ParameterInterval,
)
from rietx.schemas.structure import Atom, Cell, Phase, Structure
from rietx.strategy.parameter_interval import interval_quantile
from rietx.strategy.staged import RefinementPlan, Stage

pytestmark = pytest.mark.xdist_group("parameter-interval")

OUT = Path(__file__).parent / "output"

TWO_THETA = np.arange(20.0, 100.0, 0.02)
W_TRUE, W_FITTED = 0.0020, 0.0024
FLOOR = "phases.0.gauss_size"
INTERIOR = "phases.0.cell.a"
FREE = ["phases.*.scale", "phases.*.cell.*", "instrument.background.*",
        "instrument.zero_shift", "phases.*.lor_strain", FLOOR]
PLAN = RefinementPlan(stages=[
    Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
    Stage("all", FREE),
])


def _p(value: float) -> Parameter:
    return Parameter(value=value)


def _models(w: float) -> tuple[Structure, Instrument]:
    lab6 = Phase(name="LaB6", space_group="P m -3 m", cell=Cell.cubic(4.1569),
                 atoms=[Atom(label="La", species="La", x=_p(0.0), y=_p(0.0), z=_p(0.0)),
                        Atom(label="B", species="B", x=_p(0.1993), y=_p(0.5), z=_p(0.5))])
    structure = Structure(phases=[lab6])
    structure.phases[0].scale.value = 1e-3
    structure.phases[0].lor_strain.value = 0.05
    instrument = Instrument.debye_scherrer(wavelength=1.5406)
    instrument.profile.u.value = 0.004
    instrument.profile.v.value = -0.002
    instrument.profile.w.value = w
    instrument.background = BackgroundChebyshev(
        coefficients=[_p(200.0), _p(-60.0), _p(20.0)])
    return structure, instrument


def _synthesize() -> PatternData:
    structure, instrument = _models(W_TRUE)
    blank = PatternData(two_theta=TWO_THETA.tolist(),
                        intensity=np.zeros_like(TWO_THETA).tolist())
    model = compile_model(structure, instrument, blank, mode="rietveld")
    table = ParameterTable(structure, instrument)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(7).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=np.asarray(model.tt).tolist(), intensity=y.tolist())


def _fitted():
    data = _synthesize()
    ref = rx.Refinement(*_models(W_FITTED))
    return ref, ref.fit(data, plan=PLAN, telemetry=False), data


@pytest.fixture(scope="module")
def fitted():
    ref, result, data = _fitted()
    # obs/calc/diff to ``tests/output/`` (``tests/CLAUDE.md``); every test
    # here profiles this one fit
    OUT.mkdir(exist_ok=True)
    result.plot(OUT / "parameter_interval_lab6.png")
    import matplotlib.pyplot as plt
    plt.close("all")
    return ref, result, data


@pytest.fixture(scope="module")
def intervals(fitted):
    """Both profiles, with the state they were run from."""
    ref, _, data = fitted
    before = {row.path: row.value for row in ref.parameters()}
    head = ref.history.head
    floor = ref.profile_interval(data, FLOOR)
    interior = ref.profile_interval(data, INTERIOR)
    return floor, interior, (before, head)


def _end(interval: ParameterInterval, value: float):
    """The probe an end was solved at: the end is always a measured point."""
    [point] = [p for p in interval.points if p.value == value]
    return point


def test_the_floor_row_is_on_its_floor(fitted):
    """The premise: the data, not noise, put ``gauss_size`` on 0."""
    _, result, _ = fitted
    row = result.parameter(FLOOR)
    assert (row.value, row.at_bound) == (0.0, True)
    assert row.stderr > 0.0
    assert "FLOOR_HIT" in [d.code for d in result.diagnostics]
    assert result.parameter(INTERIOR).at_bound is False


def test_a_row_on_its_floor_gets_a_one_sided_interval(fitted, intervals):
    """The bound is one end; the other is at Δχ² = χ²₁(0.90) × χ²_red × f²."""
    _, result, _ = fitted
    interval, _, _ = intervals
    assert interval.one_sided and interval.at_bound is True
    assert (interval.lower, interval.lower_stop) == (0.0, "bound")
    assert interval.upper_stop == "threshold" and interval.upper > 0.0
    # Self & Liang's ½χ²₀ + ½χ²₁: 2.71 at 95 %, not 3.84
    assert interval.quantile == pytest.approx(chi2.ppf(0.90, 1), rel=1e-12)
    stats = result.statistics
    assert interval.delta_chi2_cut == pytest.approx(
        interval.quantile * stats.chi2 * stats.esd_inflation ** 2, rel=1e-12)
    end = _end(interval, interval.upper)
    assert abs(end.delta_chi2 - interval.delta_chi2_cut) <= (
        PARAMETER_INTERVAL_CHI2_TOL * interval.delta_chi2_cut)
    # every probe went inward from the floor, and the refits add up
    assert all(p.value > 0.0 for p in interval.points)
    assert interval.n_refits == sum(p.runs for p in interval.points)
    assert interval.fit_is_minimum


def test_an_interior_row_gets_a_two_sided_interval_at_1_96_esd(intervals):
    """On a near-quadratic profile each end is √3.84 esd from the value.

    Measured 1.9651 and 1.9655 esd, 0.26 % from 1.9600; the band is ten times
    that.  The marginal esd and the profile agree because ``cell.a`` barely
    correlates with the width on its floor, which a profile holds there.
    """
    _, interval, _ = intervals
    assert not interval.one_sided and interval.at_bound is False
    assert (interval.lower_stop, interval.upper_stop) == ("threshold", "threshold")
    assert interval.quantile == pytest.approx(chi2.ppf(0.95, 1), rel=1e-12)
    half = np.sqrt(interval.quantile)
    assert (interval.value - interval.lower) / interval.stderr == pytest.approx(half, rel=0.03)
    assert (interval.upper - interval.value) / interval.stderr == pytest.approx(half, rel=0.03)
    for end in (interval.lower, interval.upper):
        assert abs(_end(interval, end).delta_chi2 - interval.delta_chi2_cut) <= (
            PARAMETER_INTERVAL_CHI2_TOL * interval.delta_chi2_cut)


def test_the_profile_moves_nothing(fitted, intervals):
    """No accepted value moves, ``result_`` stays, and HEAD is put back."""
    ref, result, _ = fitted
    _, _, (before, head) = intervals
    assert ref.result_ is result
    assert {row.path: row.value for row in ref.parameters()} == before
    assert ref.history.head == head


def test_without_history_the_profile_still_moves_nothing(fitted):
    _, _, data = fitted
    ref = rx.Refinement(*_models(W_FITTED), history=False)
    result = ref.fit(data, plan=PLAN, telemetry=False)
    before = {row.path: row.value for row in ref.parameters()}
    interval = ref.profile_interval(data, FLOOR)
    assert interval.upper_stop == "threshold"
    assert all(p.node_id is None for p in interval.points)
    assert ref.result_ is result
    assert {row.path: row.value for row in ref.parameters()} == before


def test_a_side_that_runs_out_of_refits_says_so(fitted):
    """One refit a side: 1 esd out is under the threshold, so neither side ends."""
    ref, _, data = fitted
    interval = ref.profile_interval(data, INTERIOR, max_refits=1)
    assert (interval.lower, interval.lower_stop) == (None, "refits")
    assert (interval.upper, interval.upper_stop) == (None, "refits")
    assert interval.n_refits == 2
    assert all(p.delta_chi2 < interval.delta_chi2_cut for p in interval.points)


def test_a_refit_that_raises_ends_its_side_and_not_the_call(fitted, monkeypatch):
    ref, _, data = fitted

    def broken(*args, **kwargs):
        raise FloatingPointError("a probe that cannot be measured")

    monkeypatch.setattr(rx.Refinement, "run_stage", broken)
    interval = ref.profile_interval(data, INTERIOR)
    assert (interval.lower_stop, interval.upper_stop) == ("error", "error")
    assert interval.lower is None and interval.upper is None
    assert [p.chi2 for p in interval.points] == [None, None]
    assert all("cannot be measured" in p.error for p in interval.points)


def test_a_fit_short_of_its_minimum_says_so(fitted):
    """A last stage cut to one iteration from a poor start: the first refit
    finds χ² below the fit's."""
    _, _, data = fitted
    ref = rx.Refinement(*_models(W_FITTED))
    ref.set_values({INTERIOR: 4.159, "phases.0.lor_strain": 0.09})
    # the declared last stage's cut; the closing stage is tests/test_closing_stage.py's
    short = RefinementPlan(stages=[PLAN.stages[0], Stage("all", FREE, max_iter=1)],
                           closing_window_tol=None)
    result = ref.fit(data, plan=short, telemetry=False)
    interval = ref.profile_interval(data, INTERIOR, max_refits=1)
    assert interval.chi2_fit == pytest.approx(
        result.statistics.chi2 * (result.statistics.n_points
                                  - result.statistics.n_free_parameters), rel=1e-12)
    assert interval.chi2_lowest < interval.chi2_fit - (
        PARAMETER_INTERVAL_CHI2_TOL * interval.delta_chi2_cut)
    assert not interval.fit_is_minimum
    assert min(p.delta_chi2 for p in interval.points) < 0.0


def test_the_profile_refuses_what_it_cannot_answer(fitted):
    ref, _, data = fitted
    with pytest.raises(RuntimeError, match="run a fit"):
        rx.Refinement(*_models(W_FITTED)).profile_interval(data, INTERIOR)
    with pytest.raises(ValueError, match="unknown parameter path"):
        ref.profile_interval(data, "phases.0.cell.aa")
    with pytest.raises(ValueError, match="tied: = "):
        ref.profile_interval(data, "phases.0.cell.b")
    with pytest.raises(ValueError, match="structurally fixed"):
        ref.profile_interval(data, "phases.0.cell.alpha")
    with pytest.raises(ValueError, match="was not free in the last fit"):
        ref.profile_interval(data, "instrument.profile.u")
    with pytest.raises(ValueError, match="strictly between 0 and 1"):
        ref.profile_interval(data, INTERIOR, level=1.0)
    with pytest.raises(ValueError, match="the bound alone"):
        ref.profile_interval(data, FLOOR, level=0.5)
    with pytest.raises(ValueError, match="max_refits"):
        ref.profile_interval(data, INTERIOR, max_refits=0)


def test_the_one_sided_quantile_is_the_mixtures():
    """P(½χ²₀ + ½χ²₁ > c) = ½·P(χ²₁ > c), so c sits at χ²₁'s 2·level − 1."""
    assert interval_quantile(0.95, one_sided=False) == pytest.approx(3.841459, abs=1e-6)
    assert interval_quantile(0.95, one_sided=True) == pytest.approx(2.705543, abs=1e-6)
    level = 0.9
    c = interval_quantile(level, one_sided=True)
    assert 0.5 * chi2.sf(c, 1) == pytest.approx(1.0 - level, rel=1e-12)


def test_the_interval_round_trips_through_json(intervals):
    for interval in intervals[:2]:
        assert ParameterInterval.model_validate_json(interval.model_dump_json()) == interval



@pytest.mark.parametrize("record", [True, False])
def test_a_refit_builds_its_statistics_alone_and_the_profile_is_unchanged(
        monkeypatch, record):
    """WP-2354 C1a: a profile refit stops after its statistics.

    A refit's χ², status and node are all a profile reads, so each one
    returns a ``_ProfileRefit`` and never builds a whole result.  Forced back
    to whole results through the trial, the same profile is equal field for
    field, and so is every node the refits recorded, state and metrics.
    """
    refine = importlib.import_module("rietx.refine")
    from rietx.strategy.parameter_interval import profile_interval

    built = []
    whole_result = refine._build_result
    trial = rx.Refinement._trial

    def counted(*args, **kwargs):
        built.append(1)
        return whole_result(*args, **kwargs)

    def profiled(statistics_only: bool):
        ref, _, data = _fitted()
        built.clear()
        with monkeypatch.context() as m:
            m.setattr(refine, "_build_result", counted)
            if not statistics_only:
                m.setattr(rx.Refinement, "_trial", lambda self, **kw: trial(
                    self, **{**kw, "statistics_only": False}))
            interval = profile_interval(ref, data, INTERIOR, record=record)
        nodes = [(ref.history[p.node_id].state.model_dump(mode="json"),
                  ref.history[p.node_id].metrics.model_dump(mode="json"))
                 for p in interval.points if record]
        dump = interval.model_dump(mode="json")
        for point in dump["points"]:
            assert (point.pop("node_id") is not None) is record
        return dump, len(built), nodes

    lean, lean_builds, lean_nodes = profiled(True)
    whole, whole_builds, whole_nodes = profiled(False)
    assert lean_builds == 0
    assert whole_builds == lean["n_refits"] > 0
    assert lean == whole
    assert lean_nodes == whole_nodes


# -- the search's settings bounded (WP-2017 group O) ---------------------------
#
# The domain claimed for ``PARAMETER_INTERVAL_XTOL``, ``_BRACKET_GROWTH``,
# ``_CHI2_TOL`` and ``_MAX_REFITS``: a profile that rises away from the fit on
# each side, whatever its shape and scale, whose refits each close at least a
# fifth of what is left to fall.  The bar is 0.1 of the step (the row's esd) for
# an end up to 1.96 steps out, and that share of the end's distance beyond it,
# where the profile's own half-width is the wider.
# The walk runs on closed-form profiles, so each end has an exact answer, then on
# this module's fit, where a refit is a refit.

BAR = 0.1
CUT = 3.84

#: Δχ² / cut against the distance in esds, zero at the fit
SHAPES = {
    "quadratic": lambda t: t * t / CUT,
    "a dead column's quartic": lambda t: t ** 4 / CUT,
    "stiffening": lambda t: (t * t + 0.1 * t ** 4) / CUT,
    "a counting likelihood": lambda t: 2.0 * (t - np.log1p(t)) / CUT,
    "a kink": lambda t: t / CUT,
}


class _ClosedForm:
    """The part of ``Refinement`` the walk calls, over a closed-form profile.

    ``left`` is what one refit leaves of the excess it started with, the shape
    a refit on last stage's peak windows has: a probe starts ``excess`` cuts
    above its settled χ²."""

    _plan_settings: dict = {}

    def __init__(self, profile, *, left=0.0, excess=0.0):
        self.profile, self.left, self.excess = profile, left, excess
        self.value, self.above = 0.0, 0.0

    def _trial(self, **_):
        return _ClosedForm(self.profile, left=self.left, excess=self.excess)

    def _pin(self, paths):
        pass

    def set_values(self, values):
        [self.value] = values.values()
        self.above = self.excess * CUT

    def run_stage(self, data, stage, **_):
        from types import SimpleNamespace

        self.above *= self.left
        delta = CUT * self.profile(abs(self.value)) + self.above
        return SimpleNamespace(
            statistics=SimpleNamespace(chi2=1000.0 + delta, n_points=2,
                                       n_free_parameters=1),
            stages=[], status="converged", node_id=None)


def _closed_form_end(shape, scale, sign, *, left=0.0, excess=0.0, budget=None,
                     chi2_fit=1000.0):
    from rietx.schemas.interval import PARAMETER_INTERVAL_MAX_REFITS
    from rietx.strategy.parameter_interval import _walk

    fake = _ClosedForm(lambda d: SHAPES[shape](d / scale), left=left, excess=excess)
    points = []
    end, stop = _walk(fake, None, "x", 0.0, sign, sign * np.inf, 1.0, CUT, chi2_fit,
                      PARAMETER_INTERVAL_MAX_REFITS if budget is None else budget,
                      points)
    return end, stop, sum(p.runs for p in points)


def _exact_end(shape, scale):
    from scipy.optimize import brentq

    return scale * brentq(lambda t: SHAPES[shape](t) - 1.0, 1e-9, 1e3, xtol=1e-14)


#: the scale of the profile in the walk's own step: an esd that is right, one a
#: thousand times too large (a dead column's) and one a hundred times too small
SCALES = (1e-3, 0.3, 1.0, 7.0, 100.0)


@pytest.mark.parametrize("growth", [1.5, 2.0, 3.0])
@pytest.mark.parametrize("shape", SHAPES)
def test_an_end_is_the_root_whatever_the_growth(shape, growth, monkeypatch):
    """The end solves to a thousandth of the step, and the factor the bracket
    grows by sets the cost alone."""
    from rietx.schemas.interval import PARAMETER_INTERVAL_XTOL
    from rietx.strategy import parameter_interval as pi

    monkeypatch.setattr(pi, "PARAMETER_INTERVAL_BRACKET_GROWTH", growth)
    for scale in SCALES:
        exact = _exact_end(shape, scale)
        for sign in (-1, 1):
            end, stop, refits = _closed_form_end(shape, scale, sign)
            assert stop == "threshold", (scale, refits)
            assert abs(end - sign * exact) <= (
                2 * PARAMETER_INTERVAL_XTOL * min(1.0, exact)
                if exact < 1.0 else 2 * PARAMETER_INTERVAL_XTOL), (scale, sign)


@pytest.mark.parametrize("left", [0.0, 0.5, 0.8])
@pytest.mark.parametrize("shape", SHAPES)
def test_a_probe_called_settled_puts_the_end_inside_the_bar(shape, left):
    """What a refit still has to fall when it is called settled moves the end by
    under the bar, down to a refit that closes a fifth of what is left."""
    for scale in SCALES:
        exact = _exact_end(shape, scale)
        end, stop, _ = _closed_form_end(shape, scale, 1, left=left, excess=1.0,
                                        budget=10_000)
        assert stop == "threshold"
        assert abs(end - exact) <= BAR * max(min(1.0, exact), exact / 1.96), scale


def test_a_fit_called_its_own_minimum_moves_an_end_inside_the_bar():
    """``fit_is_minimum`` allows a minimum ``CHI2_TOL`` of the cut lower, which
    is where the ends' own error from it is bounded."""
    drop = PARAMETER_INTERVAL_CHI2_TOL * CUT
    for shape in SHAPES:
        end, _, _ = _closed_form_end(shape, 1.0, 1)
        low, _, _ = _closed_form_end(shape, 1.0, 1, chi2_fit=1000.0 + drop)
        assert 0.0 < low - end <= BAR


@pytest.mark.parametrize("left, excess", [(0.0, 0.0), (0.8, 1.0)])
def test_the_refit_budget_gives_the_same_end_or_none(left, excess):
    """Every budget from one refit up: the end a larger one finds, to the bit,
    or no end and ``"refits"``.  A budget that ran out while a probe was still
    settling once left that probe's χ² to be read as the profile's."""
    for shape in SHAPES:
        end, stop, needed = _closed_form_end(shape, 1.0, 1, left=left,
                                             excess=excess, budget=10_000)
        assert stop == "threshold"
        for budget in range(1, needed + 3):
            got = _closed_form_end(shape, 1.0, 1, left=left, excess=excess,
                                   budget=budget)
            assert got[:2] == ((end, stop) if budget >= needed else (None, "refits"))
            assert got[2] <= budget


def test_a_flat_side_stops_on_the_budget():
    """A side the data never turn up on has no end, and the walk says so."""
    from rietx.schemas.interval import PARAMETER_INTERVAL_MAX_REFITS

    SHAPES["flat"] = lambda t: 0.5 * t / (1.0 + t)
    try:
        end, stop, refits = _closed_form_end("flat", 1.0, 1)
    finally:
        del SHAPES["flat"]
    assert (end, stop, refits) == (None, "refits", PARAMETER_INTERVAL_MAX_REFITS)


@pytest.mark.parametrize("name, value", [
    ("XTOL", 1e-2), ("XTOL", 1e-5), ("BRACKET_GROWTH", 1.5), ("BRACKET_GROWTH", 3.0),
    ("CHI2_TOL", 0.003), ("CHI2_TOL", 0.03), ("STOP_TOL", 1e-5)])
def test_no_setting_moves_an_end_of_a_real_profile(fitted, intervals, monkeypatch,
                                                   name, value):
    """Each setting to either side on this module's fit, both rows, both ends."""
    from rietx.strategy import parameter_interval as pi

    ref, _, data = fitted
    monkeypatch.setattr(pi, f"PARAMETER_INTERVAL_{name}", value)
    for shipped in intervals[:2]:
        got = pi.profile_interval(ref, data, shipped.path, record=False)
        for end in ("lower", "upper"):
            assert abs(getattr(got, end) - getattr(shipped, end)) <= (
                BAR * shipped.stderr), (shipped.path, end)


@pytest.mark.slow          # 27 s: one magnetic fit and four sides of refits
def test_the_profile_does_not_depend_on_its_far_probe(monkeypatch):
    """A bracket three times wider gives the same ends (WP-2017 group O), and so
    does a refit stopped a hundred times finer.

    On the two-site Pnma fixture at seed 0 both atoms' tilts are left out of the
    covariance.  Refits started from the last probe read the upper ends 0.52
    and 0.53 half-widths short once that probe stood three half-widths out:
    every value nearer in stayed in the basin the far probe had found.  Each
    refit inside the bracket starts from the fit, so the factor moves nothing."""
    from rietx.schemas.structure import Moment
    from rietx.strategy import parameter_interval as pi
    from tests import test_stationary_moment_angle as S

    T = S._solve()
    mag = S._magnetic()
    instrument = T.neutron()

    def site(a, b, vary):
        return T.two_site(m1=Moment.from_values(a, "Mn3+", vary=vary),
                          m2=Moment.from_values(b, "Mn3+", vary=vary), magnetic=mag)

    data = T.simulate(site(S._vec(3.5, 0.0), (0.7, 0.0, 0.0), False), instrument, seed=0)
    ref = rx.Refinement(rx.Structure(phases=[
        site(S._vec(3.3, 0.04, 0.03), S._vec(0.75, 0.03, 0.03), True)]), instrument)
    ref._auto_intervals = False
    result = ref.fit(data, plan=S._plan(), telemetry=False)
    path = "phases.0.atoms.0.moment.dof1"
    unit = pi._stationary_half_width(result, path)
    ends = {}
    for growth in (2.0, 3.0):
        monkeypatch.setattr(pi, "PARAMETER_INTERVAL_BRACKET_GROWTH", growth)
        got = pi.profile_interval(ref, data, path, record=False)
        assert (got.lower_stop, got.upper_stop) == ("threshold", "threshold")
        ends[growth] = np.array([got.lower, got.upper])
    assert np.all(np.abs(ends[3.0] - ends[2.0]) <= BAR * unit)
    # the angle's own column vanishes at the fit, where a stop on the predicted
    # fall would have least to go on
    monkeypatch.setattr(pi, "PARAMETER_INTERVAL_STOP_TOL", 1e-5)
    got = pi.profile_interval(ref, data, path, record=False)
    assert np.all(np.abs([got.lower, got.upper] - ends[3.0]) <= BAR * unit)
