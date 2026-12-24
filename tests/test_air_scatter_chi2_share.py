"""``RefinementResult.air_scatter_chi2_share`` (issue #636): the share of χ² a 1/(2θ)
column would remove from a P-spline background that declares none.  It is the number
the removed ``AIR_SCATTER_UNDECLARED`` code carried (WP-2005); nothing compares it with a bar.

``auto_background`` declares the term on ``PatternDiagnostics.air_scatter_gain``,
an envelope test that a broad hump on a line-dense synchrotron pattern blinds,
and since WP-1454 a declined term is absent.  These patterns are the issue's:
rietx's own public NAC fixture simulated on a capillary grid (λ 0.4133 Å) over
a level, a broad hump and, in the positive arms, an A/(2θ) rise.  The control
is the same pattern without the rise, where declaring the term cuts nothing.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev, BackgroundPSpline

#: several tests share the module fixture ``rise``, so one worker builds it
pytestmark = pytest.mark.xdist_group("air-scatter-share")

CIF = Path(__file__).parent / "data" / "cod_1000236.cif"
WAVELENGTH = 0.4133
CODE = "AIR_SCATTER_UNDECLARED"  # removed: no fit may print it


def _instrument() -> rx.Instrument:
    ins = rx.Instrument.debye_scherrer(WAVELENGTH)
    ins.profile.u.value, ins.profile.v.value, ins.profile.w.value = 0.0, 0.0, 4e-4
    ins.profile.x.value = 4e-3
    return ins


def _structure() -> rx.Structure:
    s = rx.Structure.from_cif(str(CIF))
    s.phases[0].scale.value = 2.0e-3
    return s


def _pattern(air: float, *, lo: float = 0.5, hi: float = 50.0, step: float = 0.005,
             seed: int = 7) -> rx.PatternData:
    """Level + a broad hump at 9° (a 1°-knot spline sampling a Gaussian), plus
    ``air``/(2θ), Poisson-noised."""
    grid = np.arange(lo, hi, step)
    truth = BackgroundPSpline.for_range(0.5, 50.0, knot_step_deg=1.0)
    xs = np.linspace(truth.breakpoints[0], truth.breakpoints[-1], len(truth.coefficients))
    for c, x in zip(truth.coefficients, xs, strict=True):
        c.value = float(300.0 + 900.0 * np.exp(-0.5 * ((x - 9.0) / 3.5) ** 2))
        c.vary = False
    if air:
        truth.air_scatter = Parameter(value=air, min=0.0, transform="softplus")
    ins = _instrument()
    ins.background = truth
    y = rx.Refinement(_structure(), ins, history=False).predict(grid)
    counts = np.random.default_rng(seed).poisson(np.maximum(y, 0.0)).astype(float)
    return rx.PatternData(two_theta=grid.tolist(), intensity=counts.tolist(),
                          sigma=np.sqrt(np.maximum(counts, 1.0)).tolist())


def _fit(data: rx.PatternData, background=None):
    ins = _instrument()
    ins.background = background if background is not None else rx.auto_background(data).background
    ref = rx.Refinement(_structure(), ins, history=False)
    return ins.background, ref.fit(data, plan="mccusker_default")


def _share(result):
    return result.air_scatter_chi2_share


def _chi2(result):
    return float(np.sum(((np.asarray(result.y_obs) - result.y_calc)
                         / np.asarray(result.sigma)) ** 2))


@pytest.fixture(scope="module")
def rise():
    """The issue's positive arm: a strong rise the envelope trigger declines."""
    data = _pattern(600.0, step=0.01)
    background, result = _fit(data)
    return data, background, result


def test_no_fit_prints_the_removed_code(rise):
    assert not [d for d in rise[2].diagnostics if d.code == CODE]


def test_a_declined_rise_under_a_hump_leaves_its_share(rise):
    """The trigger declines the term (the defect #636 reports), and the fit's
    own residual still says what it would remove: about 0.17 here."""
    _, background, result = rise
    assert background.air_scatter is None, "the envelope trigger declined it"
    assert _share(result) > 0.1


def test_declaring_the_term_cuts_chi2_and_the_field_goes_none(rise):
    """The remedy works (χ² 25 % lower), and a declared term has no share."""
    data, _, before = rise
    background = rx.auto_background(data).background
    background.air_scatter = Parameter(value=1e-3, min=0.0, transform="softplus")
    _, after = _fit(data, background)
    assert _share(after) is None
    assert after.statistics.chi2 < 0.85 * before.statistics.chi2


def test_a_weaker_rise_that_the_low_angle_region_misses_still_reads():
    """The low-angle residual reads only below the first reflection and stays
    near 1; the whole residual still carries the rise (about 0.07)."""
    _, result = _fit(_pattern(180.0, step=0.01))
    low = result.low_angle_residual
    assert low is None or low.chi2_ratio < 3.0
    assert _share(result) > 0.005


@pytest.mark.parametrize("seed", [7, 8])
def test_a_control_without_a_rise_reads_what_a_refit_takes(seed):
    """The same hump and lines with no rise read 0.029, and declaring the term
    does take 2.9 % off χ²: `auto_background`'s spline is too stiff for the
    hump, and 1/(2θ) draws part of what it misses.  So the number is no
    verdict on a rise; the weakest planted one reads 0.07."""
    data = _pattern(0.0, step=0.01, seed=seed)
    background, result = _fit(data)
    assert background.air_scatter is None
    declared = rx.auto_background(data).background
    declared.air_scatter = Parameter(value=1e-3, min=0.0, transform="softplus")
    _, after = _fit(data, declared)
    assert _share(result) == pytest.approx(1.0 - _chi2(after) / _chi2(result), abs=2e-3)
    assert 0.0 < _share(result) < 0.05


def test_small_where_the_spline_already_draws_the_rise():
    data = _pattern(600.0, lo=3.2, step=0.01)
    _, result = _fit(data, BackgroundPSpline.for_range(3.2, 49.99, knot_step_deg=3.0))
    assert _share(result) < 0.005


def test_the_share_is_the_drop_a_refit_with_the_term_gives():
    """Read over the data's χ² with the spline's penalty in the numerator, a
    stiff spline under a strong rise put the share at 1.36.  It is a fraction,
    and with the Bragg model fixed it is the drop the refit gives."""
    grid = np.arange(5.0, 90.0, 0.05)
    counts = np.random.default_rng(1).poisson(100.0 + 20000.0 / grid).astype(float)
    data = rx.PatternData(two_theta=grid.tolist(), intensity=counts.tolist(),
                          sigma=np.sqrt(counts).tolist())
    plan = rx.RefinementPlan(stages=[rx.Stage("bkg", ["instrument.background.*"])])

    def fit(air):
        structure = _structure()
        structure.phases[0].scale.value = 1e-9
        ins = _instrument()
        ins.background = BackgroundPSpline.for_range(5.0, 89.95, knot_step_deg=25.0)
        ins.background.air_scatter = air
        return rx.Refinement(structure, ins, history=False).fit(data, plan=plan)

    without, declared = fit(None), fit(Parameter(value=1e-3, min=0.0))
    drop = 1.0 - _chi2(declared) / _chi2(without)
    assert 0.9 < drop < 1.0
    assert _share(without) == pytest.approx(drop, abs=5e-3)


def test_a_joint_fit_reads_each_patterns_own_share(rise):
    """One pattern with an undeclared rise and one without: the shares are the
    patterns', and a pooled one would hide which background is short."""
    data, background, single = rise
    control = _pattern(0.0, step=0.01, seed=8)
    ins = [_instrument(), _instrument()]
    ins[0].background = rx.auto_background(data).background
    ins[1].background = rx.auto_background(control).background
    result = rx.JointRefinement(_structure(), ins).fit(
        [data, control], plan=rx.RefinementPlan(stages=[
            rx.Stage("s", ["phases.*.scale", "instrument.background.*"])]))
    with_rise, without = (p.air_scatter_chi2_share for p in result.patterns)
    assert with_rise > 0.1 > 0.05 > without > 0.0
    assert result.for_pattern(0).air_scatter_chi2_share == with_rise
    assert result.air_scatter_chi2_share is None


def test_none_on_a_background_that_cannot_carry_the_term():
    """The likeliest misuse: reading the field on a Chebyshev fit as "no rise".
    It is None, never a number that reads as an answer."""
    _, result = _fit(_pattern(600.0, step=0.01), BackgroundChebyshev.with_terms(8))
    assert _share(result) is None


def test_one_sided_the_bounded_term_cannot_take_a_negative_direction():
    """Push the residual along +1/(2θ) and the share is positive; push it the
    other way by the same amount and it is 0.0, where a two-sided score would
    read the same on both."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    rfn = __import__("sys").modules["rietx.refine"]

    data = _pattern(0.0, step=0.01)
    ins = _instrument()
    ins.background = rx.auto_background(data).background
    ref = rx.Refinement(_structure(), ins, history=False)
    result = ref.fit(data, plan="mccusker_default")
    model = compile_model(ref.fitted_structure, ref.fitted_instrument, data,
                          mode="rietveld")
    table = ParameterTable(ref.fitted_structure, ref.fitted_instrument)
    values = table.decode(table.x0())
    y_calc = model.evaluate(values)
    stats = result.statistics
    push = 300.0 / np.maximum(model.tt, 1e-3)
    assert rfn._air_scatter_chi2_share(model, values, y_calc - push, stats) > 0.0
    assert rfn._air_scatter_chi2_share(model, values, y_calc + push, stats) == 0.0
