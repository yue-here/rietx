"""``lm.FTOL``'s tighter side, read on synthetic cases (WP-2017 group A).

The maintainer kept ``FTOL`` (1e-9) undated on 2026-11-17 until a synthetic case reaches
1e-10, since an arm that changes nothing measures nothing: on the group A families the
1e-10 arm acted on two, and fp64 closed the others first (``exhausted_fp64``, the
predicted decrease under ``lm._PREDICTED_FLOOR``).  The stop is three accepted steps
running that each lower S by less than ``ftol`` of S, so it decides only where the
solver converges linearly: each step lowers S by a steady fraction of the last.  Where
Gauss-Newton converges quadratically the decreases fall from 1e-6 to under the floor in
a step or two, and every tolerance ends on the same point.

Linear convergence is what a misfit model gives.  Where the residual at the answer is
not noise, the second-order term ``Σ rᵢ ∇²rᵢ`` that Gauss-Newton leaves out of JᵀJ
sets a contraction ρ per step, and each step's decrease is about ρ² of the one before.
The 1e-10 arm ends on ``ftol_runs`` rather than on the floor when three decreases fit
between 1e-10 and 1e-12 of S, which every phase of the sequence allows once ρ² ≥ 0.215.

Three cases, each with its arms:

- **A misfit LaB₆ fit, through the staged runner.**  Data simulated with a sample
  displacement of 0.2 mm and a Lorentzian width X = 0.2°, fitted with a Gaussian
  profile and a zero shift, neither of which can model them (Rwp 0.25).  The last stage
  decreases by about 0.23 of the step before.  1e-10 ends on ``ftol_runs`` one to three
  iterations after 1e-9, and the answers agree to under 5e-4 plain esd.  This is the
  case the ruling asked for.
- **A slow contraction, ρ = 0.97 over 10⁶ rows**: ``r = g + a·x + b·x²/2`` with g
  noise orthogonal to a, so the minimum is x = 0 exactly, and b set so that
  ``−Σ g b = ρ Σ a²``.  1e-9 stops 0.67 plain esd from the minimum and 1e-10 0.21,
  so the measure can see a premature stop when one exists.
- **The same residual at ρ = 0.9 over 3·10⁵ rows**: 1e-8 stops 0.27 plain esd
  from the minimum and 1e-9 0.083, so the shipped value reaches where the looser one
  does not.

How far the shipped stop sits from the tighter one grows as √N at fixed ρ (0.011 plain
esd at ρ = 0.9 over 10⁴ rows, 0.11 over 10⁶).  Measured on 20 held-out noise draws
each in ``docs/wp/2017-batch/group_a_ftol_synthetic.md``, which also records that the
shift test the shipped plans' last stage runs (``SHIFT_OVER_ESD_TOL``, WP-2317) ends the
LaB₆ fit before ``FTOL`` is read.  Measured on 2026-11-30 (macOS arm64, worktree
``[dev]`` venv).

Each test fails when ``lm.FTOL`` moves one decade: the first two at 1e-10, where the
shipped arm is the tighter arm, and the third at 1e-8.
"""

from __future__ import annotations

import numpy as np

from rietx import Cell, Instrument, PatternData, Refinement
from rietx.model.forward import compile_model
from rietx.optimize import lm
from rietx.params.vector import ParameterTable
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_schemas import make_lab6

#: the tighter and the looser arm, one decade either side of the shipped 1e-9
TIGHT, LOOSE = 1e-10, 1e-8
#: plain esd: the group A bar (the sixth round's Q2, ruled 2026-10-21)
BAR = 0.1
#: the first held-out noise draw (draws 0-9 tuned the cases; 100-119 measured them)
SEED = 100


def misfit_lab6_pattern(seed: int = SEED, *, displacement: float = 0.2,
                        lorentzian_x: float = 0.2) -> PatternData:
    """LaB₆ on a Bragg-Brentano Cu Kα1 instrument, 15-140° in 0.01° steps, with
    ``displacement`` (mm) and a Lorentzian width ``lorentzian_x`` (°), over a flat 40
    counts, Poisson noise from ``seed``."""
    structure = make_lab6()
    structure.phases[0].scale.value = 5e-3
    instrument = Instrument.bragg_brentano(radiation="CuKa1")
    instrument.geometry.sample_displacement.value = displacement
    instrument.profile.w.value = 4e-3
    instrument.profile.x.value = lorentzian_x
    tt = np.arange(15.0, 140.0, 0.01)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(structure, instrument, blank, mode="rietveld")
    table = ParameterTable(structure, instrument)
    y = model.evaluate(table.decode(table.x0())) + 40.0
    counts = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=model.tt.tolist(), intensity=counts.tolist())


def fit_misfit_lab6(pattern: PatternData, ftol: float | None = None, *,
                    shift_over_esd_tol: float | None = None, nudge: float = 0.0):
    """Fit ``pattern`` with a Gaussian profile and a zero shift: scale and background,
    then cell, zero and W in the last stage, which stops on ``ftol`` (``None``: the
    solver default, ``lm.FTOL``).  ``shift_over_esd_tol=None`` leaves ``FTOL`` the
    stage's only stop, as ``instrument_calibrate`` declares it; ``nudge`` moves the start
    scale and cell by that fraction (the noise arm)."""
    structure = make_lab6()
    structure.phases[0].scale.value = 4e-3 * (1.0 + nudge)
    structure.phases[0].cell = Cell.cubic(4.1566 * (1.0 + nudge), vary=True)
    instrument = Instrument.bragg_brentano(radiation="CuKa1")
    instrument.profile.w.value = 5e-3
    instrument.profile.x.value = 0.0
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("last", ["phases.*.cell.*", "instrument.zero_shift", "instrument.profile.w"],
              ftol=ftol),
    ])
    plan.shift_over_esd_tol = shift_over_esd_tol
    return Refinement(structure, instrument, history=False).fit(pattern, plan=plan)


def lab6_distance(result, against) -> float:
    """The largest move of a refined parameter between two fits, in ``against``'s
    plain esd (``stderr_uncorrected``)."""
    out = 0.0
    for row in against.parameters:
        if row.vary and row.stderr_uncorrected:
            here = result.parameter(row.path).value
            out = max(out, abs(here - row.value) / row.stderr_uncorrected)
    return out


def contraction(rho: float, n: int, seed: int = SEED, k0: float = 3.0):
    """``r(x) = g + a·x + b·x²/2``, whose minimum is x = 0, where Gauss-Newton
    contracts the distance by ``rho`` a step.  g is unit noise made orthogonal to a,
    and b lies along g with ``−Σ g b = rho·Σ a²``, so the full Hessian is
    ``(1 − rho)`` of JᵀJ.  Returns the residual, its Jacobian, a start ``k0`` plain
    esd from the minimum, and the esd."""
    rng = np.random.default_rng(seed)
    a = 1.0 + 0.5 * np.sin(np.linspace(0.0, 20.0, n))
    g = rng.normal(size=n)
    g -= a * (a @ g) / (a @ a)
    b = -rho * (a @ a) * g / (g @ g)
    esd = float(np.sqrt((g @ g) / (n - 1) / (a @ a)))

    def residual(x):
        return g + a * x[0] + 0.5 * b * x[0] ** 2

    def jacobian(x):
        return (a + b * x[0])[:, None]

    return residual, jacobian, np.array([k0 * esd]), esd


def solve(problem, ftol: float | None = None):
    """``lm.minimize`` on ``problem``; ``ftol=None`` leaves the keyword to its
    default, the shipped ``FTOL``."""
    residual, jacobian, x0, _ = problem
    kw = {} if ftol is None else {"ftol": ftol}
    return lm.minimize(residual, jacobian, x0, lo=np.full(1, -np.inf),
                       hi=np.full(1, np.inf), **kw)


def test_the_tighter_ftol_acts_at_a_misfit_lab6_answer():
    """The case the 2026-11-17 ruling asked for: on a fit that reaches its answer,
    1e-10 runs on past the shipped stop, ends on ``ftol_runs`` rather than on fp64,
    and moves no refined number by the bar."""
    pattern = misfit_lab6_pattern()
    shipped = fit_misfit_lab6(pattern)
    tight = fit_misfit_lab6(pattern, TIGHT)
    assert shipped.stages[-1].termination == "ftol_runs"
    assert tight.stages[-1].termination == "ftol_runs", "fp64 closed the tighter arm first"
    assert tight.stages[-1].n_iterations > shipped.stages[-1].n_iterations, \
        "the tighter arm changed nothing, so it measured nothing"
    moved = lab6_distance(shipped, tight)
    assert 0.0 < moved < BAR, moved


def test_a_slow_contraction_stops_short_at_the_shipped_ftol():
    """The positive arm: where the contraction is slow and the rows many, the shipped
    stop is more than the bar from the tighter one, and the tighter one is nearer the
    minimum."""
    problem = contraction(0.97, 10**6)
    esd = problem[3]
    shipped = solve(problem)
    tight = solve(problem, TIGHT)
    assert shipped.termination == "ftol_runs"
    assert tight.termination == "ftol_runs"
    assert abs(shipped.x[0] - tight.x[0]) / esd > BAR
    assert abs(tight.x[0]) < abs(shipped.x[0])


def test_the_shipped_ftol_reaches_where_the_looser_one_stops_short():
    """1e-8 stops more than the bar from the minimum, and the shipped 1e-9 within it."""
    problem = contraction(0.9, 3 * 10**5)
    esd = problem[3]
    loose = solve(problem, LOOSE)
    shipped = solve(problem)
    assert loose.termination == shipped.termination == "ftol_runs"
    assert abs(loose.x[0]) / esd > BAR
    assert abs(shipped.x[0]) / esd < BAR
