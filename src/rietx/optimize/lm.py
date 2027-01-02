"""Bounded Levenberg-Marquardt driver, the default since WP-1938.

Gauss-Newton normal equations with the adaptive Marquardt constant of Coelho,
A. A. (2018). *J. Appl. Cryst.* **51**, 428-435 ("Optimum Levenberg-Marquardt
constant determination for nonlinear least-squares"), each damped step solved
exactly inside the parameter box by bounded-variable least squares (Stark, P.
B. & Parker, R. L. (1995). *Comput. Statist.* **10**, 129-141; WP-1937).  The
paper pairs the schedule with the bound-constrained conjugate gradient
("BCCG") of Coelho (2005, :mod:`.bccg`), which this driver used for every step until
WP-1937 and above :data:`BVLS_MAX_COLUMNS` until WP-1953.  Above that cut,
where only a Pawley block reaches, the step is now projected conjugate
gradients (:func:`.bccg.projected_cg`), because BCCG's was measured wrong in
sign there.  A Pawley stage whose windows are narrow hands the driver its
normal matrix sparse there (``normal_equations``, WP-2011), and the CG is then
preconditioned by the free block's sparse factor: on 11-BM NAC's
2224-reflection monoclinic candidate an incomplete LU took the fit from 376 s
to 34-38 s at the same Rwp to four decimals, and the complete factor that
replaced it (WP-2315) also converges the step on a nearly singular block.
Independent implementation from the papers; TOPAS is closed source and none of
it was consulted.

It is the default driver since WP-1938, which made every parameter refine in
its own units.  There a width or scale whose minimum sits on its floor is a
box bound, and the exact bounded step lands it there, where TRF's strictly
feasible iterates crawl towards it (:data:`.least_squares.DEFAULT_SOLVER`
carries the grid that decided it).  scipy's TRF stays selectable as
``solver="trf"``, and every acceptance number before WP-1938 was measured
with it.

Why a driver of our own beside scipy's: **constraint vocabulary**.
``scipy.optimize.least_squares`` speaks only boxes on individual parameters.
This driver adds

* boxes enforced *inside* the linear solve rather than after it, and
* **linear inequalities on functionals of θ** — rows ``T·θ + c ≥ 0`` — which
  is the shape of the Stephens anisotropic-strain positivity cone and of the
  floor Γ_G² ≥ ε on the Gaussian width at every reflection (WP-1938 D7), and
  which no box can express (see :class:`LinearInequality`).

The inequalities are held inside the step too (WP-1938 D8).  A step that
satisfies every row is the box-only step, untouched.  A step that crosses a
row is replaced by the exact minimiser of the same damped model over the box
and the rows together (:func:`_solve_constrained_step`, Lawson & Hanson
1974, ch. 23).  On a Pawley block that solve first eliminates the columns no
row reaches, the intensities among them (WP-2315).  Until D8 the box-only step was projected and truncated
against the rows instead, and where the optimum sits on a row's face that
stalled.  Brucite + Stephens stopped ``exhausted_fp64`` with its S_HKL spread
7e-5 relative over five starts.  Under D7's Γ_G² rows, two LaB₆ fits and
BT-1's X-ray fit stopped short of the rows' face.

One block is the exception, and it keeps its iterates off the face: the
Stephens cone (WP-2317, :attr:`LinearInequality.interior`).  A reflection's
width there goes as √σ², whose slope is infinite on the face, so a column
taken at an iterate the exact step put there sees no way back.  A step goes
at most :data:`INTERIOR_FRACTION` of the way to the face, unless the step for
the box alone goes past the face by at least the row's slack
(:meth:`LinearInequality.floor`).  This is the
fraction-to-the-boundary rule of the strictly feasible methods, set where the
tangent of √ still describes the step.  Every other row and every box bound
is still reached exactly.

**Speed comes from the evaluation count, not the solve.**  The
normal-equation solve is a minority of this package's runtime —
``derivative_bases`` costs ~2× the forward evaluation, and Coelho's own
N = 1325 case drops the *solve* from 484 s to 2.86 s while the whole
refinement only drops 2441 s → 1785 s — so a faster solve alone would buy
≈1.25×.  Measured with ``examples/bench_solver.py`` (macOS arm64, ``[dev]``,
rietx-kernels 1.2.0, three runs, WP-1938): 1.19-1.30× on SRM 660c and 11-BM
NAC, where both drivers converge (78 against 83 and 35 against 51 residual
evaluations).  On corundum and the cpd-2 QPA protocol TRF stops on
``max_iter`` after 906 and 3865 evaluations and LM converges in 116 and 224,
11.6-14.5× and 34.1-35.3× faster.

Conventions, which must match :mod:`.least_squares` exactly or λ is meaningless:

* the residual is ``r = √w·(y_obs − y_calc)`` and ``J = ∂r/∂θ``, so the paper's
  objective ``S = rᵀr`` is our χ² and ``LSQOutcome.cost_*`` is scipy's ½·rᵀr;
* ``A = JᵀJ``, ``b = −Jᵀr`` — exactly Coelho's equation (6), whose ``b`` is
  ``−½∇S``;
* λ is added after the diagonal pre-conditioner, which is what makes it
  dimensionless and lets the published constants transfer.  The
  pre-conditioner is each column's largest norm this stage (:func:`minimize`),
  so ``A_ii = 1`` for a column at its largest and under 1 for one that has
  shrunk since (WP-1953).

**The sign of ΔS_t.**  The paper's equation (9) defines ``r_u = ΔS_t/ΔS`` with
``ΔS_t = Δpᵀb``.  Taken literally with its own ``b`` that is positive for a
descent step while ΔS < 0, so every good step would report ``r_u < 0`` — which
contradicts its Table 1 (``r_u ≈ 1.003`` on a near-quadratic step), its §1.2
claim that ``S_t(p+Δp) = S(p+Δp)`` for quadratic S, and its Fig. 10
distribution ("almost all of the iterations have r_u < 1").  The
self-consistent reading is

    ΔS_t = −Δθᵀb

for which an exactly linear model gives ``r_u ≡ 1``: with ``r(θ+Δ) = r + JΔ``,
``S(θ+Δ) = S − 2Δᵀb + ΔᵀAΔ``, and at the exact Gauss-Newton step ``Δ = A⁻¹b``
this is ``S − Δᵀb``, so ``ΔS = −Δᵀb = ΔS_t``.  That identity is the calibration
test (``tests/test_lm_solver.py::test_ru_is_one_on_a_linear_model``) and the
only way to know the schedule is being fed the quantity its constants were
tuned for.

**Where the two drivers can part company on the answer** (WP-1113): on a
protocol whose width stages walk a degenerate valley into a stage that opens
a *new* basin — the QPA cpd-2 protocol, where per-phase size/strain × U,V,W,
X,Y are near-degenerate and the texture stage's March-Dollase basin is only
downhill from some points of that valley — the two drivers stop at different,
locally equivalent valley points.  In the softplus coordinates before
WP-1938, the LM's was one from which the texture basin is unreachable (Rwp
0.245 against TRF's 0.133, brucite 76 against 38 wt %), and a TRF polish from
its exact state stayed at Rwp 0.244: a *genuine local minimum*, not a driver
defect.  In physical coordinates LM reaches the basin (Rwp 0.13260) and TRF
stops on ``max_iter`` at 0.13297.  Basin selection on a shared degeneracy is
path luck, not driver quality, so re-validate a texture-bearing staged answer
from a second start (the case lives in ``examples/bench_solver.py``).

**The cost is always a fresh fp64 residual evaluation**, never an extrapolation
from the same reduced-precision quantities that built the columns.  That is
what lets a backend compute Jacobian columns in fp32 and still land on the
fp64 answer (WP-0403/0408: an all-fp32-column Apple-GPU refinement lands
3.5e-8 Å from numpy fp64 *because the driver re-measures each step against an
fp64 cost*).  ``require_fp64`` guards the normal-equation assembly, where
cond(JᵀJ) = cond(J)² makes reduced precision unrecoverable.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from functools import cached_property
from typing import Callable

import numpy as np
from scipy import sparse
from scipy.linalg import LinAlgError, cho_factor
from scipy.optimize import nnls

from ..backend.linalg64 import require_fp64, to_host_fp64
from . import bccg, interior, lapack, statistics
from .blocked import BlockJacobian

#: λ schedule constants, Coelho (2018) equation (9).  λ starts at 0 (pure
#: Gauss-Newton) and is dimensionless because the system is pre-conditioned.
_LAMBDA_FAIL_FLOOR = 0.1     # failed step → λ ← 10·max(λ, 0.1)
_LAMBDA_FAIL_FACTOR = 10.0
_M_LO, _M_HI = 0.4, 10.0     # m_u = Limit(r_u, 0.4, 10)
_Q_WINDOW = 10               # Q_u sums the last ten overshoot signs …
_Q_TRIGGER = 5               # … and λ/10 fires only above this

#: inner (Levenberg-Marquardt) iterations per outer iteration before giving up.
#: A failure sets λ ← 10·max(λ, 0.1), so from λ = 0 the 18th trial would run
#: at λ = 1e16, far into steepest-descent territory, though at λ ≥ 100 the
#: curvature gate can reset λ to its start-of-iteration value, so 18 trials
#: need not reach it.  A cap that fires reads as convergence (``no_descent``).  On nine acceptance configurations an iteration that took
#: a step tried at most 6 trials, and a stage's last iteration up to 9 (WP-2002,
#: tests/test_budget_and_tolerance_invariance.py).
_INNER_MAX = 18
#: The default ``ftol``: the relative decrease in S under which an iteration
#: counts towards convergence, here and in both of
#: :mod:`~rietx.optimize.least_squares`' drivers.  It is the final stage's
#: tolerance, the plan's earlier stages taking ``INTERMEDIATE_FTOL`` (WP-1123).
#: One decade under SciPy's own 1e-8; no stated source.
FTOL = 1e-9
#: consecutive outer iterations below ``ftol`` that count as converged.  One
#: small step is a small step; three running is convergence (Coelho's rule).
_CONVERGED_RUNS = 3
#: **The slow-descent rule** (WP-1334, issue #222).  A stage stops, with
#: termination ``slow_descent``, once the next :data:`_SLOW_DESCENT_HORIZON`
#: evaluations would lower S by less than ``SLOW_DESCENT_ESD²`` times
#: χ²_red = S/(N − P), at the rate the last :data:`_SLOW_DESCENT_WINDOW`
#: lowered it.  At a quadratic minimum that is the decrease bought by moving
#: the parameters jointly by ``SLOW_DESCENT_ESD`` of their esds, since the
#: esds are χ²_red·(JᵀJ)⁻¹ (Press et al. 2007, *Numerical Recipes* 3rd ed.,
#: §15.6, Δχ² = 1 per standard deviation, scaled here by χ²_red).  McCusker et
#: al. (1999), *J. Appl. Cryst.* 32, 36-50, §7, states convergence in the same
#: unit, the shift over its esd.  So the stop gives up less than one esd of
#: travel at that rate, and a stage still descending faster runs on.  Where
#: the decrease per evaluation does not grow, the linear projection overstates
#: what the next evaluations would buy, so the bound holds.  A stage that
#: speeds up late is the case it misses.  The stop says nothing about how far
#: the minimum is: a crawl along a flat or constrained direction can sit well
#: above it (``tests/test_lm_solver.py``'s face crawl).
#:
#: N counts every row the driver sees, penalty and restraint rows included,
#: so this χ²_red differs from the data-only one the reported esds use by
#: those rows' share.  Its status is ``converged`` (Yue's ruling of
#: 2026-11-03): further iterations would not move the answer by an esd, which
#: is how McCusker §7 and GSAS-II call a refinement converged.  The stop is
#: named by ``STAGE_SLOW_DESCENT``, an info diagnostic, beside ``termination``,
#: so a reader can still tell it from the solver's own tests.  ``None`` switches the rule off and
#: restores the driver before WP-1334 bit for bit.  The TRF driver has no such
#: rule, since scipy owns its loop.
SLOW_DESCENT_ESD: float | None = 1.0
#: The slow-descent rule's window in residual evaluations, never steps, and
#: the earliest point the rule is read: a quarter of a default stage's 400.
#: ``tests/test_budget_and_tolerance_invariance.py`` asserts every converging
#: acceptance stage stays inside it (the largest measured use is 49 of 400),
#: so no stage that converges on the shipped schedule reaches the first
#: reading, and those fits are unchanged bit for bit.  It is a count, not a
#: fraction of the budget, so a stage given a smaller budget (a series'
#: bounded first rung, WP-1127) is read at the same points as the unbounded
#: one and cut, if at all, where that one would be.
_SLOW_DESCENT_WINDOW = 100
#: How far ahead the rule projects, in evaluations: the rest of a default
#: stage's budget after its first window, 400 − 100.  A count for the same
#: reason as the window, so the rule does not depend on ``max_iter``.
_SLOW_DESCENT_HORIZON = 300
#: relative floor on the *predicted* decrease −Δθᵀb.  Below this the step
#: cannot be measured against S in fp64 (S is a sum of ~10⁴ squares, so its
#: own resolution is ~1e-16·S), and a "failed" step is then a measurement
#: artefact rather than information about the objective.  Without this floor a
#: stall costs the full inner budget — measured on the SRM 660c protocol, λ
#: ramping to 3.6e27 while every trial step underflowed the cost difference.
_PREDICTED_FLOOR = 1e-12
#: λ at which a rejected trial sends the driver to measure the curvature of the
#: coordinate it moved furthest (:func:`minimize`, WP-1953).  Three rejections
#: in a row from λ ≤ 0.1 reach it.  Measured on the fast suite, 3762 of 3831
#: LM solves never raise λ past 10, and the crawls this catches pass 1e8.
_CURVATURE_GATE = 100.0
#: the second difference's step in :func:`_measured_curvature`, relative to the
#: coordinate's size: ε^¼, where its truncation and rounding errors balance
_CURVATURE_STEP = float(np.finfo(np.float64).eps) ** 0.25

#: a row whose slack is under 0 by less than this fraction of its block's
#: largest |slack|, floored at 1 in the row's units, is on its face, not
#: violated (:meth:`LinearInequality.violated`): the guards' own tolerance
#: (``strategy.staged.STEPHENS_CONE_TOL``, ``RESOLUTION_CONE_TOL``), read the
#: same way, against the largest value or 1.
_ON_FACE = 1e-9
#: relative amount by which the box-only step may cross a linear-inequality row
#: and still be taken, measured against the row's own scale
#: ``|T|·|θ| + |c|``.  A crossing that small is the rounding of the row's
#: evaluation, as when a row coincides with a box face the step lands on
#: (W's floor and the Γ_G² row at U = V = 0).  Anything larger takes the exact
#: constrained step.  A step onto a limit far smaller than where it starts
#: rounds in the start's digits, not the limit's, so it can read as larger:
#: the constrained solve then repeats the box's step and the count goes up by
#: one, which says nothing of the answer (:attr:`LMOutcome.blocks_on_face`).
#: Seven decades under the guards' own tolerance
#: (``strategy.staged.STEPHENS_CONE_TOL``, ``RESOLUTION_CONE_TOL``, 1e-9).
#: ``params.vector.landed`` reads it too: a tied value a solve leaves this
#: little past its bound is stored on the bound.
_ROW_ROUNDING = 1e-12
#: the fraction of the way to its face a step may take an
#: :attr:`LinearInequality.interior` row, from a point inside it: the
#: fraction-to-the-boundary rule of the strictly feasible methods (Coleman,
#: T. F. & Li, Y. (1996). *SIAM J. Optim.* **6**, 418-445; Nocedal, J. &
#: Wright, S. J. (2006). *Numerical Optimization*, 2nd ed., §16.6 and §19.2).
#: Those take τ close to 1 (0.995, as scipy's TRF does), because their
#: residual is smooth up to the face.  A √ row is not: from slack x, the
#: tangent of √ predicts √x·(1 − τ/2) and the function gives √x·√(1 − τ), so
#: at 0.995 the model is 7× off and the next step is rejected.  At one half
#: it is 6 % off.  Measured on the user's two 41° Pawley fits (WP-2317): 0.995
#: crawled to the evaluation cap on one, 0.9 and 0.75 stopped ``slow_descent``
#: after 129-130 evaluations, 0.5 stopped on the shift test after 31.
INTERIOR_FRACTION = 0.5
#: curvature, as a fraction of the largest eigenvalue, given to the directions
#: the eigenvalue cut discards when the step must also hold inequality rows.
#: The model is flat there, so any curvature is a tie-break, and the box-only
#: step's is minimum norm.  The least-distance problem divides by the square
#: root of each curvature, so a curvature at the cut itself loses most of its
#: digits.  On the 1000 random problems below, a curvature at the cut left
#: three rank-deficient steps on the unpolished least-distance point and one
#: with no step at all, and √ε left none.
_NULL_CURVATURE = float(np.sqrt(np.finfo(np.float64).eps))
#: the polished constrained step (:func:`_equality_step`) is kept when it holds
#: every row to this fraction of the row's scale and its gradient is a
#: non-negative combination of the active rows to ``_POLISH_STATIONARY`` of
#: the gradient's scale.  Otherwise the least-distance point stands.  Measured
#: on 1000 random problems (2-11 parameters, column scales 1e-3 to 1e3, up to
#: 29 rows, a fifth rank-deficient, λ of 0, 1e-3 and 1), 898 of which crossed
#: a row: the polish passed on all 898.  On the full-rank ones its worst row
#: sat at -7e-13 of its scale and its worst stationarity residual at 4e-10,
#: and the unpolished least-distance point's worst row sat at -1.4e-7.
_POLISH_FEASIBLE = 1e-10
_POLISH_STATIONARY = 1e-8
#: eigenvalues of the equilibrated normal matrix below this × (number of
#: residual rows) × λmax are discarded from the step: the scale of the
#: rounding error in one entry of JᵀJ (see :func:`_solve_step`).
_EIGEN_CUT_PER_ROW = float(np.finfo(np.float64).eps)
#: the largest χ²_red the shift test widens its esd by (:func:`_max_shift_over_esd`,
#: WP-2317): 1, the value correct weights give χ²_red, past which it may be misfit
_SHIFT_CHI2_CAP = 1.0
#: Largest system the step solves exactly by BVLS; above it the step is
#: projected CG's (:func:`_solve_step`, WP-1953).  Measured on Pawley-shaped
#: systems (one banded column per reflection plus 13 dense ones, macOS arm64,
#: WP-1937): a BVLS solve costs 2-34 ms at 128 columns, 0.13-0.8 s at 400,
#: 1.5-11 s at 1000 and 10-177 s at 2000, the range spanning few to most
#: intensities on their floor.  On real Pawley systems (WP-1953) it cost
#: 0.04-0.25 s at 343 columns and 0.66-3.1 s at 1 493-1 495, where the
#: projected CG took 0.002-0.04 s and at most 0.64 s.  Every table-only stage
#: in the acceptance fits is far below the cut, so only a Pawley block
#: crosses it.
BVLS_MAX_COLUMNS = 128
#: passes :func:`_block_step` may take re-guessing the active set of the
#: columns no row reaches before :func:`_proximal_block_step` takes the step,
#: and each pass of that route's too, the dense route coming last.  A pass that
#: takes the flipped guess costs one sparse factorisation of the free block
#: (about 0.05-0.08 s at 1 655 columns), one handed to the projected CG 4-12
#: more, the dense route an eigensolve and ``nnls`` over every column
#: (3.7-4.6 s there), so the cap stays under the route it falls back to;
#: the most a call took on the user's Stephens fits was 7 (WP-2315).
#: *(Chosen: WP-2315, 2026-12-04 — 16 over 8, a cost bound well above the
#: measured 2-7 passes.)*
_BLOCK_PASSES = 16

#: the diagonal shifts :func:`_proximal_block_step` lowers through, on the
#: equilibrated matrix's unit diagonal.  The answer is certified on the
#: unshifted model, so the schedule decides cost, and on an exactly singular
#: block which of the equal minimisers comes back.  A tenth a pass lets
#: each active set start the next: of 19 captured steps, a hundredth a pass
#: left 12 unsettled and a tenth 3, which the back-off then settled.
#: *(Chosen: WP-2315, 2026-12-23 — tenths from 1e-1 to 1e-8, by that count.)*
_PROXIMAL_SHIFTS = tuple(10.0 ** -k for k in range(1, 9))
#: passes :func:`_proximal_block_step` may take before the dense route takes
#: the step.  A cost bound: a pass took 0.01-0.1 s at 1 621 columns, the
#: dense route 21-28 s.
#: *(Chosen: WP-2315, 2026-12-23 — 40, over the 8-14 measured.)*
_PROXIMAL_PASSES = 40


@dataclass(frozen=True)
class LinearInequality:
    """Rows ``T·θ + c ≥ 0`` the solver must keep satisfied.

    This is the piece published BCCG explicitly cannot do: its §4 states that a
    constraint which is a function of several parameters "cannot be handled in
    the loop — a restraint which modifies the A matrix is necessary".  Rather
    than turn the constraint into a soft restraint, which would let it be
    violated whenever the data pull hard enough, the step holds the rows
    exactly, so *every* iterate is feasible.

    A box is the special case ``T = ±I``, and the step solves boxes and rows
    in one problem when a row binds (:func:`_solve_constrained_step`).  Bounds
    inside the solve rather than applied after it is the gap Coelho (2005)
    measured (Pawley, Rwp 3.901 in 16 iterations against 4.351 in 84), and
    WP-1938 D8 closed it for the rows a box cannot express.

    Seven builders make them, all in :mod:`.least_squares`:
    ``strain_cone_inequalities``, ``texture_positivity_inequalities``,
    ``gaussian_width_inequalities``, ``lorentzian_width_inequalities``,
    ``tof_gamma_inequalities`` (a bank's γ(d), #1548),
    ``tof_sigma_sq_inequalities`` (its σ²(d), WP-2146) and
    ``tied_bound_inequalities`` (WP-1325).  A
    row the starting point violates is left out by each, since the step keeps
    feasibility and cannot restore it: at an iterate a row's slack is never
    asked to grow, only not to fall below its :meth:`floor`, ``min(slack, 0)``
    for every row but an :attr:`interior` one.

    ``T`` is (n_rows, n_free) and frozen for the whole least-squares run — the
    same frozen-per-stage discipline the hkl list and window ranges follow.
    """

    T: np.ndarray
    c: np.ndarray
    #: what the rows mean, for diagnostics: ``"phases.0.microstrain"`` for the
    #: cone, ``"instrument.profile (phases.0)"`` for the Γ_G² floor
    label: str = ""
    #: the residual is not differentiable on these rows' faces, so a step
    #: takes a row it starts inside at most :data:`INTERIOR_FRACTION` of the
    #: way to its face, unless the step for the box alone would go past the
    #: face by at least the row's slack (:meth:`floor`).  The
    #: Stephens cone is such a block: a reflection's width goes as √σ², whose
    #: slope is infinite on the face (WP-2317).  The Γ_G² floor is a √ too,
    #: but its face is a clamp at 1e-8 deg², where the slope is finite, and
    #: landing on it exactly is what ended WP-1938's stalls; it stays exact
    #: and was not measured interior.
    interior: bool = False

    def floor(self, slack: np.ndarray, after: np.ndarray | None = None) -> np.ndarray:
        """The lowest slack a step may leave each row at, from ``slack``.

        A row is never asked to grow its slack, only not to fall below
        ``min(slack, 0)``.  An :attr:`interior` row starting inside may fall
        to ``(1 − INTERIOR_FRACTION)·slack`` and no further, unless ``after``,
        the slack the step for the box alone leaves, is at or below −slack.
        For a width going as √x the Gauss-Newton step from x reaches −x
        exactly when the data asks for no width there, so such a step says
        the row's minimum lies on its face, and the row may land on it.
        """
        floor = np.minimum(slack, 0.0)
        if self.interior:
            keep = (1.0 - INTERIOR_FRACTION) * np.maximum(slack, 0.0)
            if after is not None:
                keep = np.where(after <= -slack, 0.0, keep)
            floor = floor + keep
        return floor

    def violated(self, theta: np.ndarray) -> np.ndarray:
        """Rows below their face by more than :data:`_ON_FACE` of the
        block's largest |slack| or of 1, whichever is larger: the guards' own
        reading of "on the face" (``check_resolution_positive``,
        ``check_stephens_positive``).

        A row an exact step left on its face reads a rounding either side of
        it, and a strict test would call half of those violated.  The
        builders drop a block or row the start violates, so a stage that
        ended on the cone handed the next stage no cone at all: brucite +
        Stephens left it at −1.5e-11 against a largest σ²(M) of 6.3e6, and
        the stages after it took 19 of 43 reflections out of the cone.

        The floor of 1 is for a block whose *every* row is on its face, where
        the largest |slack| is itself a rounding and the test was strict
        again.  Γ_L = X/cosθ + Y·tanθ is that block once X sits on its floor
        at 0 and Y follows to 0: a stage left them at 4e-22 and −4e-21, every
        row read violated, and the next stage, built with no row, walked Y to
        −0.0137 with Γ_L negative at every reflection.  On the planted
        cooling ramp under ``reseed=False`` with no first-rung bound, the 40
        patterns warm-started from there each converged at Rwp 0.433 against
        0.042 (WP-2003, X16).
        """
        slack = self.slack(theta)
        scale = max(float(np.max(np.abs(slack), initial=0.0)), 1.0)
        return slack < -_ON_FACE * scale

    def slack(self, theta: np.ndarray) -> np.ndarray:
        return self.T @ theta + self.c

    def crossed(self, theta: np.ndarray, step: np.ndarray, *,
                face: bool = False) -> bool:
        """Whether ``step`` from ``theta`` takes a row below its
        :meth:`floor` by more than the rounding of its evaluation
        (:data:`_ROW_ROUNDING`).  With ``face``, below the face itself,
        ``min(slack, 0)``, for an :attr:`interior` row too: whether the row
        holds the step, where :meth:`floor` asks only whether it shortens it."""
        end = theta + step
        slack = self.slack(theta)
        floor = (np.minimum(slack, 0.0) if face
                 else self.floor(slack, self.slack(end)))
        scale = self._abs_T @ np.abs(end) + np.abs(self.c)
        return bool(np.any(self.slack(end) < floor - _ROW_ROUNDING * scale))

    @cached_property
    def _abs_T(self) -> np.ndarray:
        """|T|, built once: :meth:`crossed` runs at every inner step, and a
        Pawley block's T is thousands of rows across every intensity column
        (41 MB a block at 1 601 reflections, WP-2315).  ``abs`` is exact and
        T is frozen for the run, so the reuse moves no bit."""
        return np.abs(self.T)

    @cached_property
    def _support(self) -> np.ndarray:
        """The columns some row reaches, built once for
        :func:`_block_step`: T is frozen for the run."""
        return np.any(self.T != 0.0, axis=0)

    def max_feasible_fraction(self, theta: np.ndarray, step: np.ndarray) -> float:
        """Largest τ ∈ [0, 1] with ``T·(θ + τ·step) + c`` at or above each
        row's :meth:`floor`.

        Only :func:`minimize`'s fallback reads it, when the constrained solve
        fails.  Rows the step moves *away* from the surface, or along it,
        never bind, so only negative ``T·step`` entries can shorten it.
        """
        g0 = self.slack(theta)
        dg = self.T @ step
        closing = dg < 0.0
        if not np.any(closing):
            return 1.0
        with np.errstate(divide="ignore", invalid="ignore"):
            tau = np.where(closing, (self.floor(g0, g0 + dg) - g0) / dg, np.inf)
        return min(1.0, float(np.min(tau)))


@dataclass(frozen=True)
class ProfileStop:
    """When a profile's refit knows its χ² well enough (WP-2017).

    A profile pins one parameter, refits the rest and asks one question of the
    χ²: is it under a cut.  So its refits stop on χ² itself, in the cut's
    units, where a fit stops on its parameters.  Two tests.

    **The fall still to come is under** ``tol``.  At each accepted point the
    undamped Gauss-Newton step, over the box and the rows, predicts how far S
    falls to the model's minimum, 2Δᵀb − ΔᵀAΔ.  This is MINUIT's test: MIGRAD
    stops on the estimated distance to the minimum, in units of the Δχ² that
    defines an error (James, F. & Roos, M. (1975). *Comput. Phys. Commun.*
    **10**, 343-367).  Termination ``chi2_fall``, status ``converged``.

    **The cut is out of reach** (:meth:`out_of_reach`).  A width pinned far
    from anything the pattern supports leaves the other parameters crawling at
    a χ² thousands of cuts up, for as long as the budget lasts.  Termination
    ``chi2_out_of_reach``, status ``max_iter``: the χ² is an upper bound.
    """

    tol: float
    #: the data χ² a refit has to come under to matter
    ceiling: float = float("inf")
    #: how many of the leading residual rows are the data's, whose χ² the
    #: ceiling is on; ``None`` is every row
    n_data: int | None = None

    def out_of_reach(self, r: np.ndarray, accepted_at: list[int],
                     accepted_s: list[float], n_fev: int, max_nfev: int) -> bool:
        """Whether the rest of the budget, at the rate S fell over the last
        :data:`_SLOW_DESCENT_WINDOW` evaluations, would leave the data's χ²
        above :attr:`ceiling`.  The window is the slow-descent rule's, which
        reads the same rate.  A refit that falls faster later is the case it
        misses, as that rule does: pinned at a ``gauss_strain`` width of 29.8°,
        cpd-1a's corundum is given up and would have come under the cut.

        Forms without a window of their own were measured on cpd-1a's profiles
        and left (WP-2017, 2026-12-25).  The Gauss-Newton model's minimum over
        the box, read against the ceiling, ended refits that went on to come
        under the cut: a model at one point does not see the next basin.  The
        later half of the evaluations so far read the rate while λ was still
        settling, and ended ``tests/test_slow_descent.py``'s rescue at its
        fifth.  A window of 20 took 0.55 to 0.7 of the time on zincite and
        fluorite, with the same ends, and no less on corundum, where it gave up
        more refits that come under the cut.
        """
        start = n_fev - _SLOW_DESCENT_WINDOW
        if start < 1 or not np.isfinite(self.ceiling):
            return False
        i = bisect.bisect_right(accepted_at, start) - 1
        rate = (accepted_s[i] - accepted_s[-1]) / _SLOW_DESCENT_WINDOW
        data = r[:self.n_data]
        return float(data @ data) - rate * (max_nfev - n_fev) > self.ceiling


@dataclass
class LMOutcome:
    """What :func:`minimize` returns — deliberately scipy-``OptimizeResult``-shaped
    so :func:`.least_squares.run_least_squares` can consume either driver."""

    x: np.ndarray
    fun: np.ndarray            # residual at x (fp64, freshly evaluated)
    jac: np.ndarray            # Jacobian at x (a BlockJacobian if the closure returns one)
    cost: float                # ½·rᵀr, scipy's convention
    #: residual evaluations, the initial one included — scipy's ``nfev``, and
    #: the unit both drivers' budget is in (WP-1937)
    nfev: int
    njev: int
    n_outer: int
    #: >0 converged, 0 budget spent.  Never negative: like scipy's TRF, which
    #: returns −1 only from MINPACK's ``method="lm"``, this driver accepts only
    #: steps that lower S, so a run that found nothing downhill stopped at a
    #: point it could not improve rather than diverging from one (WP-1937)
    status: int
    lambda_final: float = 0.0
    n_bound_hits: int = 0
    #: trial steps a linear-inequality row shaped: the box-only step crossed a
    #: row, and the constrained step replaced it (WP-1938 D8).  The name is
    #: from before D8, when such a step was truncated instead.  A rejected
    #: trial counts too, so this is the search's record and never the
    #: answer's: :attr:`blocks_on_face` says where the answer sits.
    n_truncated: int = 0
    #: ``n_truncated`` by the :attr:`LinearInequality.label` of each block the
    #: box-only step crossed, so a step crossing two blocks counts once in each
    #: (WP-1938 D7: the Stephens cone and the Γ_G² floor, and a diagnostic
    #: names which pressed)
    truncated_by: dict[str, int] = field(default_factory=dict)
    #: the labels of the blocks with a row the returned point sits on the face
    #: of (:func:`_rows_on_face`), whether or not a step crossed it.  A block
    #: in :attr:`truncated_by` and not here pressed on the way and let go
    #: (WP-2018).  Weaker than :attr:`active_rows`, which asks for a positive
    #: multiplier: two rows that coincide share one load, and either can be
    #: given all of it.
    blocks_on_face: frozenset[str] = frozenset()
    #: inner iterations burned on a point where the linearised model promised
    #: descent the true objective did not deliver (a corner, not a minimum)
    n_stalled: int = 0
    #: which criterion ended the run (WP-1113), the LM half of
    #: :data:`~.least_squares._TRF_TERMINATION`'s vocabulary:
    #: ``ftol_runs`` (relative decrease under ftol for three consecutive outer
    #: iterations — Coelho's rule), ``exhausted_fp64`` (every remaining step
    #: promises less than fp64 can measure against S, a zero step included:
    #: the bounded model's minimum is the current point), ``no_descent`` (the
    #: inner loop found nothing downhill even at large λ), ``slow_descent``
    #: (the rest of the budget would buy less than :data:`SLOW_DESCENT_ESD`
    #: esd of travel, WP-1334), ``shift_over_esd`` (every shift of the
    #: undamped step under ``shift_tol`` of its esd, and the fall the step
    #: predicts within ``fall_tol``, WP-2317), ``chi2_fall``
    #: and ``chi2_out_of_reach`` (:class:`ProfileStop`'s two), ``max_nfev``
    #: (the evaluation budget, TRF's token for the same stop).
    termination: str = "max_nfev"
    #: the largest shift over its esd in the undamped step at the last point
    #: the shift test read (:func:`_max_shift_over_esd`, a bound where A is
    #: sparse), which is the returned point when the test ended the run.
    #: Written only under ``shift_tol``; ``None`` where the test was not run.
    gauss_newton_shift: float | None = None
    #: how far that same step is predicted to lower S, as a fraction of S
    #: (:func:`_predicted_fall`), the number ``fall_tol`` is compared with.
    #: Written wherever :attr:`gauss_newton_shift` is.
    gauss_newton_fall: float | None = None
    #: the undamped step the test read at the returned point, landed on the
    #: box, where the test ended the run; ``None`` otherwise.  It is the step
    #: the convergence claim rests on, so a solve that stopped before
    #: accepting any step still reports a final shift (WP-2317).
    gauss_newton_step: np.ndarray | None = None
    #: the bounds that hold the returned point, scipy's ``active_mask``
    #: convention (−1 lower, +1 upper, 0 neither) and exact: the variable sits
    #: *on* the bound, the step having landed it there, and the gradient at
    #: the returned point pushes it outward, so its multiplier is positive
    #: (WP-1937).  Exact up to :data:`BVLS_MAX_COLUMNS`.  Above it the step
    #: is projected CG's, which lands a variable exactly on a bound too, but
    #: a solve that spends its budget can stop before a variable reaches the
    #: bound the exact minimiser would put it on, which then stays out of
    #: this set.  scipy's TRF reports the same field within ``xtol`` of a
    #: bound whatever the gradient, its iterates being strictly feasible.
    #: Beside an inequality row on its face the gradient carries the row's
    #: share too, so there the multiplier is the bound's own, solved for with
    #: the rows' (:func:`_limits_holding`, issue #2507).
    active_mask: np.ndarray | None = None
    #: the columns on a limit whose multiplier has no single value, a boolean
    #: mask over ``x``: more limits meet there than the gradient can tell
    #: apart, and it splits among them with this bound holding or not.
    #: ``active_mask`` is 0 on these and says nothing about them.
    active_undetermined: np.ndarray | None = None
    #: the inequality rows' share of ½∇S at the returned point, Σ μ_i T_i over
    #: ``x``, measured only where a row on its face reaches a column on a
    #: limit; ``None`` elsewhere, where the gradient on such a column is the
    #: limit's own multiplier.
    row_gradient: np.ndarray | None = None
    #: the inequality rows that hold the returned point, as :attr:`active_mask`
    #: holds a box (WP-2018 Q4): per :attr:`LinearInequality.label`, the
    #: columns those rows reach, a boolean mask over ``x``.  A row holds when
    #: it sits on its face and its multiplier is positive, read off the same
    #: gradient (:func:`_active_rows`).  A block none of whose rows hold is
    #: absent, so ``{}`` is the answer for an interior point, and ``None``
    #: says the multipliers were not measured (``nnls`` ran out of
    #: iterations, or :attr:`active_undetermined` names a column whose load
    #: may be a row's).  Exact on the same terms as :attr:`active_mask`.
    active_rows: dict[str, np.ndarray] | None = None


def _clip_to_bounds(x: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    return np.clip(x, lo, hi)


def _next_lambda(lam: float, r_u: float | None, q: float) -> float:
    """Coelho (2018) equation (9).

    ``r_u is None`` marks a failed step (ΔS ≥ 0), condition (i).  The three
    remaining branches all apply to steps that *lowered* S, and the novelty is
    condition (iv): damping although S dropped, because a step that overshoots
    the minimum still lowers S while wasting most of its length.
    """
    if r_u is None:                                     # (i) ΔS ≥ 0
        return _LAMBDA_FAIL_FACTOR * max(lam, _LAMBDA_FAIL_FLOOR)
    if q > _Q_TRIGGER:                                  # (ii) rare: mostly overshoots
        return lam / _LAMBDA_FAIL_FACTOR
    m_u = min(max(r_u, _M_LO), _M_HI)
    if m_u <= 1.0:                                      # (iii) at or under prediction
        return 0.5 * m_u * lam
    return m_u * (lam + 0.5) - 0.5                      # (iv) overshoot → damp


def minimize(residual: Callable[[np.ndarray], np.ndarray],
             jacobian: Callable[[np.ndarray], np.ndarray],
             x0: np.ndarray, *,
             lo: np.ndarray, hi: np.ndarray,
             max_nfev: int = 400,
             ftol: float = FTOL,
             inequalities: list[LinearInequality] | None = None,
             callback: Callable[[np.ndarray, float], None] | None = None,
             on_trial: Callable[[np.ndarray, float, bool, float, float,
                                 np.ndarray], None] | None = None,
             normal_equations: Callable[[np.ndarray, np.ndarray],
                                        tuple] | None = None,
             check: Callable[[], None] | None = None,
             shift_tol: float | None = None,
             fall_tol: float | None = None,
             profile_stop: ProfileStop | None = None,
             ) -> LMOutcome:
    """Minimise ``S(θ) = r(θ)ᵀr(θ)`` subject to ``lo ≤ θ ≤ hi`` (and ``T·θ+c ≥ 0``).

    Two nested loops, exactly Coelho (2018) Fig. 1: the outer one recomputes A
    and b at an accepted point; the inner one raises λ until a step lowers S.
    ``max_nfev`` caps residual evaluations, the initial one included, which is
    what scipy's ``max_nfev`` caps, so one budget means one thing on both
    drivers (WP-1937).  A budget under one evaluation raises ``ValueError``,
    as it does under scipy.  The inner loop is also bounded on its own, so a
    point with nothing downhill cannot spin.

    Termination: relative decrease in S below ``ftol`` for three consecutive
    outer iterations (Coelho's own criterion — a single small step is not
    convergence, it is a small step), or an inner loop that cannot find any
    downhill step even at large λ.  Both are convergence, including at the
    first outer iteration: a stage that starts at its minimum has nothing
    downhill to find.

    ``shift_tol``, when given, adds the shift test (WP-2317;
    :func:`_max_shift_over_esd` has the rule and its sources): each outer
    iteration first solves the
    undamped step at the point it stands on, and stops there, before stepping,
    when no free parameter would move by ``shift_tol`` of its esd.  The step
    costs one solve beside the trial steps.  Where λ is 0, as Coelho's
    schedule starts it, that solve is the first trial's step and is reused.
    Elsewhere it is read, and reported at a stop, but never taken.  There it
    starts from the active set the last undamped solve ended on (WP-2315,
    :func:`_solve_step`), so the start moves no step the fit takes.
    The point is not moved by the step it tested, so the answer lies within
    ``shift_tol`` esd of the model's minimum along every parameter, and the
    Jacobian already formed there is the one returned.

    ``fall_tol`` holds that stop back (#2721): the test does not end the run
    while the same step is predicted to lower S by more than ``fall_tol`` of
    it (:func:`_predicted_fall`).  It can only delay the stop, never cause
    one.  ``None`` is the shift test alone.

    ``profile_stop`` is a profile refit's stop on χ² (:class:`ProfileStop`),
    read off the same undamped step.

    **Each column keeps the largest norm it has had this stage** as its
    scale (Moré, J. J. (1978). *Lecture Notes in Mathematics* **630**,
    105-116, the scaling MINPACK calls ``mode=1``).  Scaled afresh at every
    iteration instead, a column that shrinks towards a stationary point, such
    as a moment angle at a direction the symmetry fixes, took the largest
    step, and λ grew to hold it until every parameter crawled.  Three tiny
    decreases then ended the stage on ``ftol_runs`` far from a minimum
    (χ²_red 11.03 at λ ≈ 1e11 on a one-site moment fit, WP-1938 D12; 35.5
    from the same start on the tag v1.8.0), or the
    budget ran out (``test_e8``'s axial stage, 400 evaluations at λ ≈ 1e3,
    WP-1953).  With the scale held, both converge, the second in 22
    evaluations.  The scale resets with each call, so a stage starts from its
    own columns.

    **A column that is small from a stage's first iteration** has no larger
    norm to keep.  Its Gauss-Newton curvature ‖J_i‖² can sit orders of
    magnitude under the curvature of S, so the model's step along it is far
    too long, and λ climbs to hold it.  A moment angle 3e-8 rad from the
    direction the symmetry fixes carried ‖J_i‖² = 2.2e-5 where ½∂²S/∂θ_i² was
    3.4e5, and a profile refit started there stopped at λ ≈ 1e10 without
    moving (WP-1953).  So when a rejected trial leaves λ at
    :data:`_CURVATURE_GATE` or above, the driver measures ½∂²S/∂θ_i²
    (:func:`_measured_curvature`) along the coordinate that trial moved
    furthest for its size (:func:`_furthest_moved`).  Where that curvature is
    positive and exceeds what the damped model gives the coordinate,
    ``A_ii + λ·d_i²``, it becomes the coordinate's diagonal for the rest of the
    stage, and λ restarts from its value at the start of the iteration.  A
    crawl measures each coordinate at most once a stage.  A negative curvature
    is not taken, since the model must stay positive semidefinite, and
    Gauss-Newton's long steps are what leave a maximum.  So at a would-be stop
    each held curvature is measured again, and one that has turned negative is
    dropped, with the scale it lent its column and the λ that climbed against
    it, and the stage goes on.  Held there, it made a maximum read as a
    minimum: the first pattern of ``test_moment_angle_chart``'s series stopped
    with the azimuth on −a at χ²_red 0.994003, where the twin minimum beside
    it reads 0.992763.  A measurement's two evaluations are
    derivative information, like scipy's finite-difference Jacobian calls, so
    ``max_nfev`` does not count them.

    Each step solves the damped model over the box (:func:`_solve_step`).
    When that step crosses a row of ``inequalities``, the step is solved again
    over the box and every row together (:func:`_solve_constrained_step`), so
    a step that crosses nothing is the box-only step bit for bit (WP-1938 D8).

    ``callback(x, cost)`` fires on each *accepted* point; ``on_trial(x_try,
    cost, accepted, lam, step_norm, r_try)`` fires once per trial the residual
    actually measured (WP-1113), with ``cost = ½·rᵀr`` at the trial, the λ
    that produced the step, the norm of the *taken* step, after the box
    clamp, and the residual itself, which a preview reads ``y_calc`` off
    (WP-1949; the driver's own array, not to be written into).  A trial the
    linear model discards unevaluated (no descent promised, or a promise
    under the fp64 floor) never reaches the residual and never fires it.

    ``normal_equations(J, r)`` returns ``(A, b) = (JᵀJ, −Jᵀr)`` in place of
    :func:`_normal_equations`.  It may return A as a ``scipy.sparse`` matrix,
    which a caller does only above :data:`BVLS_MAX_COLUMNS`, where the step is
    projected CG's and a sparse A is what lets it precondition
    (:func:`_solve_step`).  A Pawley stage passes one that knows each
    intensity column's rows (``least_squares._pawley_normal_equations``).

    ``check()``, when given, is called before every trial step and, above
    :data:`BVLS_MAX_COLUMNS`, inside the step's projected CG before each
    factorisation attempt and CG product.  It abandons the fit by raising,
    which is how a cancel reaches a step that outlasts a deadline (one Pawley
    step refactorised 1099 times in 27 s, WP-2063).  A BVLS step at or below
    the cut, and a constrained step's one eigendecomposition, run unread.
    """
    if max_nfev < 1:
        # scipy's TRF refuses the same budget in the same words.  Run on, it
        # was one evaluation that moved nothing, reported as ``max_iter``
        # (#890's triage).  WP-1947 owns a refusal that names ``max_iter``.
        raise ValueError("`max_nfev` must be None or positive integer.")
    x = _clip_to_bounds(np.asarray(x0, dtype=np.float64).copy(), lo, hi)
    ineqs = list(inequalities or [])
    build = _normal_equations if normal_equations is None else normal_equations

    r = residual(x)
    require_fp64(r, "least-squares residual")
    if not np.all(np.isfinite(r)):
        # scipy's TRF refuses the same start in the same words.  Run on, every
        # trial compares against S = nan and is rejected, which now reads as
        # convergence rather than the first-iteration "diverged" it was.
        raise ValueError("Residuals are not finite in the initial point.")
    s = float(r @ r)
    n_fev, n_jev = 1, 0
    # the incumbent's S after each accepted evaluation, the start included,
    # for the slow-descent rule's window (:func:`_descent_too_slow`)
    accepted_at, accepted_s = [1], [s]
    lam = 0.0
    signs: list[int] = []
    small_runs = 0
    n_truncated = 0
    truncated_by: dict[str, int] = {}
    n_stalled = 0
    status = 0
    n_outer = 0
    termination = "max_nfev"
    gauss_newton_shift = None
    gauss_newton_fall = None
    gauss_newton_step = None
    # the bounds the last undamped solve ended on, the next one's start
    undamped_side = None
    scale = None
    # the largest norm each column of J has had this stage, apart from any
    # curvature held for it, so a dropped curvature leaves its scale too
    col_max = None
    # ½∂²S/∂θ_i² measured this stage where Gauss-Newton under-reads it, and
    # which coordinates have been measured (each at most once)
    curvature = np.zeros(len(x))
    measured = np.zeros(len(x), dtype=bool)

    while n_fev < max_nfev:
        n_outer += 1
        J = jacobian(x)
        n_jev += 1
        A, b = build(J, r)
        # each column keeps the largest norm it has had this stage (Moré
        # 1978, MINPACK's ``mode=1``): a column that shrinks towards a
        # stationary point keeps the damping its scale earned, rather than
        # taking the largest step and dragging λ up for every parameter.  A
        # curvature measured this stage stays its column's diagonal where it
        # is the larger.
        col = np.sqrt(np.maximum(_diagonal(A), 0.0))
        col_max = col if col_max is None else np.maximum(col_max, col)
        if np.any(curvature > 0.0):
            A = _with_diagonal(A, np.maximum(_diagonal(A), curvature))
        scale = np.maximum(col_max, np.sqrt(curvature))
        lam_start = lam

        # the shift test (WP-2317 R6, :func:`_max_shift_over_esd`): the
        # undamped step from where we stand, read before any trial
        pending = None
        if shift_tol is not None or profile_stop is not None:
            if check is not None:
                check()
            undamped = _trial_step(A, b, 0.0, x, lo, hi, ineqs, n_rows=len(r),
                                   scale=scale, check=check,
                                   start=undamped_side if lam > 0.0 else None)
            undamped_side = undamped[1]
            tested = _landed(undamped[0], undamped[1], x, lo, hi) - x
            stop = None
            fall = _predicted_fall(A, b, tested)
            if shift_tol is not None:
                gauss_newton_shift = _max_shift_over_esd(A, tested, s,
                                                         n_dof=len(r) - len(x))
                # standing still is in the box and keeps the rows, so the
                # model's minimum is never above S but by rounding
                gauss_newton_fall = max(fall, 0.0) / s if s > 0.0 else 0.0
                # correlated columns each have a wide esd, so a step S feels
                # can pass on every shift at once (#2721)
                if gauss_newton_shift < shift_tol and (
                        fall_tol is None or gauss_newton_fall <= fall_tol):
                    stop = "shift_over_esd"
            if stop is None and profile_stop is not None and fall < profile_stop.tol:
                stop = "chi2_fall"
            if stop is not None:
                # a would-be stop, so a held curvature is read again first,
                # as at the other stops below
                turned = _turned_curvatures(curvature, residual, x, s, lo, hi, ineqs)
                if turned:
                    curvature[turned] = 0.0
                    small_runs = 0
                    lam = min(lam, lam_start)
                    continue
                if undamped[2]:
                    # the rows hold the step the stop rests on, so the stage
                    # pressed them even where it stops at its start
                    n_truncated += 1
                    for label in undamped[2]:
                        truncated_by[label] = truncated_by.get(label, 0) + 1
                status = 1
                termination = stop
                gauss_newton_step = tested
                break
            if lam == 0.0:
                # the first trial's own step: the same solve at the same λ
                pending = undamped

        accepted = False
        exhausted = False
        spent = False
        for _inner in range(_INNER_MAX):
            if check is not None:
                check()
            if pending is not None:
                (step, side, crossed), pending = pending, None
            else:
                step, side, crossed = _trial_step(A, b, lam, x, lo, hi, ineqs,
                                                  n_rows=len(r), scale=scale,
                                                  check=check)
            if crossed:
                # the box-only step left the feasible set, and the step is the
                # same model solved over the box and the rows together
                # (WP-1938 D8)
                n_truncated += 1
                for label in crossed:
                    truncated_by[label] = truncated_by.get(label, 0) + 1
            if not np.any(step):
                # the model's minimum over the box and the rows is where we
                # stand
                exhausted = True
                break
            floor = -_PREDICTED_FLOOR * max(abs(s), 1.0)
            x_try = _landed(step, side, x, lo, hi)
            step = x_try - x            # the *taken* step, after every clamp
            promise = -float(step @ b)
            if promise >= 0.0:
                # Not a descent direction *for the model* — which is a
                # statement about the model, not the objective.  Neither exact
                # solve can return one, since Δ = 0 is feasible and its model
                # value is zero, short of rounding.  BCCG's truncated CG
                # could before WP-1937 (measured on brucite: ‖Δ‖ ≈ 2e10
                # promising +1.7e5).  Either is what λ exists for: damp and
                # retry.
                lam = _next_lambda(lam, None, 0.0)
                continue
            if promise > floor:
                # a genuine descent direction, but promising less than fp64 can
                # measure against S: trying it would sample rounding noise, and
                # every further λ increase promises less still
                exhausted = True
                break
            if n_fev >= max_nfev:
                spent = True
                break
            r_try = residual(x_try)
            n_fev += 1
            s_try = float(r_try @ r_try)
            ds = s_try - s
            if on_trial is not None:
                on_trial(x_try, 0.5 * s_try, bool(ds < 0.0), float(lam),
                         float(np.linalg.norm(step)), r_try)
            if ds < 0.0:
                # ΔS_t = −Δθᵀb (see module docstring — the paper drops this sign)
                ds_t = -float(step @ b)
                r_u = ds_t / ds
                signs.append(1 if r_u > 1.0 else -1)
                q = min(max(sum(signs[-_Q_WINDOW:]), 0), 10)
                lam = _next_lambda(lam, r_u, q)
                rel = -ds / max(abs(s), 1e-300)
                x, r, s = x_try, r_try, s_try
                accepted = True
                accepted_at.append(n_fev)
                accepted_s.append(s)
                if callback is not None:
                    callback(x, 0.5 * s)
                small_runs = small_runs + 1 if rel < ftol else 0
                break
            lam = _next_lambda(lam, None, 0.0)
            if lam >= _CURVATURE_GATE:
                # a crawl has begun: the coordinate the rejected trial moved
                # furthest may be one Gauss-Newton cannot see curve
                i = _furthest_moved(step, x, measured)
                if i is not None:
                    measured[i] = True
                    c = _measured_curvature(residual, x, s, i, lo, hi, ineqs)
                    if c is not None and c > A[i, i] + lam * scale[i] ** 2:
                        curvature[i] = c
                        diag = _diagonal(A).copy()
                        diag[i] = c
                        A = _with_diagonal(A, diag)
                        scale[i] = max(scale[i], np.sqrt(c))
                        lam = lam_start
        if spent:
            break
        if (not accepted or small_runs >= _CONVERGED_RUNS) and np.any(curvature > 0.0):
            # a would-be stop: a held curvature that has turned negative made
            # a maximum read as a minimum, so it is dropped and the stage goes on
            turned = _turned_curvatures(curvature, residual, x, s, lo, hi, ineqs)
            if turned:
                # λ climbed against the dropped diagonal: left there, the
                # next iteration's first trial is too short to measure and
                # the stage stops where it would have
                curvature[turned] = 0.0
                small_runs = 0
                lam = min(lam, lam_start)
                continue
        if not accepted:
            # No downhill step exists that the cost can resolve.  That is
            # convergence, on the first outer iteration as on any later one,
            # since a stage can start at its minimum (WP-1937; it reported
            # "diverged" before, and a series quarantines on that word) — and
            # *not* always because a minimum was reached: an objective with a
            # corner (the FCJ profile at S/L = H/L is one, and the default
            # instrument starts both apertures equal) presents a linearised
            # model that promises descent in a direction the true function
            # climbs.  ``n_stalled`` records it; the correlation guard reports
            # the degeneracy.  TRF says ``xtol`` at the same point.
            n_stalled = _INNER_MAX if not exhausted else 0
            status = 1
            termination = "exhausted_fp64" if exhausted else "no_descent"
            break
        if small_runs >= _CONVERGED_RUNS:
            status = 1
            termination = "ftol_runs"
            break
        if _descent_too_slow(accepted_at, accepted_s, n_fev, max_nfev,
                    n_dof=len(r) - len(x)):
            status = 1
            termination = "slow_descent"
            break
        if profile_stop is not None and profile_stop.out_of_reach(
                r, accepted_at, accepted_s, n_fev, max_nfev):
            termination = "chi2_out_of_reach"
            break

    # J must be the Jacobian *at the returned point* — covariance_estimates
    # reads it together with ``fun``, and a stale one silently mis-scales
    # every esd.  Re-evaluating at an already-visited θ is nearly free: the
    # FCJ node memo (WP-0605) keys on exact input equality.
    if termination not in ("shift_over_esd", "chi2_fall"):
        # those two stop before stepping, at the point whose Jacobian they
        # have just formed
        J = jacobian(x)
        n_jev += 1
    at_bounds = (np.isclose(x, lo) & np.isfinite(lo)) | (np.isclose(x, hi) & np.isfinite(hi))
    n_bound_hits = int(np.count_nonzero(at_bounds))
    # ½∇S = Jᵀr: positive means S falls as the variable decreases
    half_grad = J.rmatvec(r) if isinstance(J, BlockJacobian) else to_host_fp64(J).T @ r
    active, undetermined, row_gradient = _limits_holding(ineqs, x, lo, hi,
                                                         half_grad, J)
    # a limit whose own share is unknown is kept from the rows' solve as a
    # holding one is, so no row is credited with what the limit may carry
    rows_holding = _active_rows(ineqs, x, half_grad,
                                np.where(undetermined, 1, active))
    if not rows_holding and undetermined.any():
        rows_holding = None     # the load may be a row's: nothing was measured
    return LMOutcome(x=x, fun=r, jac=J, cost=0.5 * s, nfev=n_fev, njev=n_jev,
                     n_outer=n_outer, status=status, lambda_final=lam,
                     n_bound_hits=n_bound_hits, n_truncated=n_truncated,
                     truncated_by=truncated_by,
                     blocks_on_face=frozenset(_rows_on_face(ineqs, x)[0]),
                     n_stalled=n_stalled, termination=termination,
                     active_mask=active, gauss_newton_shift=gauss_newton_shift,
                     gauss_newton_fall=gauss_newton_fall,
                     gauss_newton_step=gauss_newton_step,
                     active_rows=rows_holding,
                     active_undetermined=undetermined,
                     row_gradient=row_gradient)


def _rows_on_face(ineqs: list[LinearInequality], x: np.ndarray
                  ) -> tuple[list[str], np.ndarray]:
    """The rows ``x`` sits on the face of, by label, and their coefficients.

    "On its face" is :meth:`LinearInequality.violated`'s reading turned both
    ways: within :data:`_ON_FACE` of the block's largest |slack| or of 1.
    """
    labels: list[str] = []
    rows: list[np.ndarray] = []
    for iq in ineqs:
        slack = iq.slack(x)
        scale = max(float(np.max(np.abs(slack), initial=0.0)), 1.0)
        for k in np.flatnonzero(np.abs(slack) <= _ON_FACE * scale):
            labels.append(iq.label)
            rows.append(np.asarray(iq.T[k], dtype=np.float64))
    return labels, np.vstack(rows) if rows else np.zeros((0, len(x)))


def _limits_holding(ineqs: list[LinearInequality], x: np.ndarray,
                    lo: np.ndarray, hi: np.ndarray, half_grad: np.ndarray, jac
                    ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """:attr:`LMOutcome.active_mask`, :attr:`LMOutcome.active_undetermined` and
    :attr:`LMOutcome.row_gradient`: the box limits whose multipliers are
    positive at ``x`` (Nocedal & Wright, *Numerical Optimization* 2nd ed.
    ch. 12, the KKT conditions).

    At a constrained minimum ½∇S = Σ μ_i T_i + Σ ν_k (±e_k), over the
    inequality rows on their faces and the limits ``x`` sits on, every
    multiplier ≥ 0.  A column no such row reaches has ν_k = ±½∇S_k, and its
    sign is the test.  Beside a row the gradient holds the row's share too,
    which can turn that sign (issue #2507: three species tied to fill one
    site, two of them on 0, and the free one read as not held).  There the
    limits' and the rows' multipliers are solved for together, by
    non-negative least squares in columns scaled to ``jac``'s norms, so the
    answer does not depend on a parameter's units.

    **A row the limits already imply is left out**: every column it reaches
    is on a limit, and the row points the way that limit does.  Dropping it
    changes no feasible point here, so the load is the limits'.  A Lorentzian
    width's row on the X = Y = 0 floor is one.

    **Where the active normals are dependent the split is not unique.**  A
    limit then holds if it carries load in every split of the same gradient,
    does not if it carries none in any, and is undetermined otherwise: its
    smallest and largest multiplier are two linear programs.  ``nnls``
    reaching its iteration cap leaves every limit it was asked about
    undetermined.
    """
    from scipy.optimize import linprog, nnls

    at_lo, at_hi = x == lo, x == hi
    active = np.zeros(len(x), dtype=np.int8)
    active[at_lo & (half_grad > 0.0)] = -1
    active[at_hi & (half_grad < 0.0)] = 1
    undetermined = np.zeros(len(x), dtype=bool)
    _, G = _rows_on_face(ineqs, x)
    # the way each limit's normal points: +1 off a lower, -1 off an upper
    inward = np.where(at_lo, 1.0, np.where(at_hi, -1.0, 0.0))
    G = G[np.any((G != 0.0) & (np.sign(G) != inward), axis=1)]
    touched = np.flatnonzero((inward != 0.0) & np.any(G != 0.0, axis=0))
    if not len(touched):
        return active, undetermined, None
    norm = (np.sqrt(jac.column_sumsq()) if isinstance(jac, BlockJacobian)
            else np.linalg.norm(to_host_fp64(jac), axis=0))
    norm = np.where(norm > 0.0, norm, 1.0)
    # a column on a limit no row reaches is that limit's alone
    used = np.any(G != 0.0, axis=0) | (inward == 0.0)
    rows = (G / norm)[:, used]
    size = np.linalg.norm(rows, axis=1)
    box = np.zeros((len(touched), len(x)))
    box[np.arange(len(touched)), touched] = inward[touched]
    N = np.vstack([rows / size[:, None], box[:, used]]).T
    active[touched] = 0
    try:
        z, _ = nnls(N, (np.asarray(half_grad, dtype=np.float64) / norm)[used])
    except RuntimeError:                    # the iteration cap
        undetermined[touched] = True
        return active, undetermined, None
    n_rows = len(G)
    holds = z[n_rows:] > 0.0
    top = float(np.max(z, initial=0.0))
    if top > 0.0 and lapack.matrix_rank(N) < N.shape[1]:
        for j in range(len(touched)):
            c = np.zeros(N.shape[1])
            c[n_rows + j] = 1.0
            # an unbounded maximum has no ``fun``: some split loads the limit
            least, most = (linprog(sign * c, A_eq=N, b_eq=N @ (z / top))
                           for sign in (1.0, -1.0))
            never = most.success and -most.fun <= _ON_FACE
            holds[j] = least.success and least.fun > _ON_FACE
            undetermined[touched[j]] = not (holds[j] or never)
    side = np.where(at_lo, -1, 1)
    active[touched[holds]] = side[touched[holds]]
    return active, undetermined, (z[:n_rows] / size) @ G


def _active_rows(ineqs: list[LinearInequality], x: np.ndarray,
                 half_grad: np.ndarray, box: np.ndarray
                 ) -> dict[str, np.ndarray] | None:
    """:attr:`LMOutcome.active_rows`: the rows the returned point sits on
    whose multipliers are positive, as the columns they reach, by label.

    The box's test (:attr:`LMOutcome.active_mask`) generalised to a row: a
    lower bound is the row ``e_k·θ − lo ≥ 0``, held when ½∇S points into it
    (``half_grad[k] > 0``), its multiplier.  With several rows on their faces
    the multipliers are one problem, ½∇S = Σ μ_i T_i with μ ≥ 0 over the
    columns no box holds, solved by non-negative least squares
    (``scipy.optimize.nnls``); a row holds where μ_i > 0.  The multiplier,
    never the proximity, is what makes a limit active
    (``staged.bound_findings`` gives the source).  ``box`` is
    :func:`_limits_holding`'s answer, with a limit whose share is not known
    marked as holding.

    ``None`` where ``nnls`` reaches its iteration cap: the solve has already
    converged, so a missing multiplier is recorded and never raised.
    """
    from scipy.optimize import nnls

    labels, G = _rows_on_face(ineqs, x)
    if not labels:
        return {}
    free = box == 0
    if not np.any(G[:, free] != 0.0):
        return {}
    try:
        mu, _ = nnls(G[:, free].T, np.asarray(half_grad, dtype=np.float64)[free])
    except RuntimeError:                    # the iteration cap
        return None
    out: dict[str, np.ndarray] = {}
    for label, row, m in zip(labels, G, mu, strict=True):
        if m > 0.0:
            mask = out.setdefault(label, np.zeros(len(x), dtype=bool))
            mask |= row != 0.0
    return out


def _trial_step(A, b: np.ndarray, lam: float, x: np.ndarray, lo: np.ndarray,
                hi: np.ndarray, ineqs: list[LinearInequality], *, n_rows: int,
                scale: np.ndarray | None,
                check: Callable[[], None] | None,
                start: np.ndarray | None = None
                ) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """One trial step at damping ``lam``: the box-only step, or, where it
    crosses an inequality row, the same model solved over the box and the rows
    together (WP-1938 D8).  Returns the step, the bound each variable was
    solved onto, and the labels of the rows whose face the box-only step
    crossed.  An :attr:`~LinearInequality.interior` row the step goes past
    its floor but not its face shortens the step without being named: the
    count built on these labels says a row held the answer (WP-2317).
    ``start`` is :func:`_solve_step`'s, and on a sparse A the constrained
    solve's first guess too."""
    step, side = _solve_step(A, b, lam, x, lo, hi, n_rows=n_rows,
                             scale=scale, check=check, start=start)
    crossed = [iq.label for iq in ineqs if iq.crossed(x, step, face=True)]
    if crossed or any(iq.crossed(x, step) for iq in ineqs if iq.interior):
        guess = side if start is None or not sparse.issparse(A) else start
        try:
            step, side = _solve_constrained_step(A, b, lam, x, lo, hi, ineqs,
                                                 n_rows=n_rows, scale=scale,
                                                 check=check,
                                                 box_side=guess,
                                                 box_step=step)
        except _NoConstrainedStep:
            # nnls ran out of iterations: shorten the box-only step to the
            # first row it reaches, the pre-D8 rule without the projection
            tau = min(iq.max_feasible_fraction(x, step) for iq in ineqs)
            step, side = tau * step, np.zeros_like(side)
    return step, side, crossed


def _landed(step: np.ndarray, side: np.ndarray, x: np.ndarray,
            lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """The point ``step`` from ``x`` lands on: clipped to the box, with a
    variable the solve put on a bound landed on it exactly, since
    (lo − x)·d/d need not round back to lo − x and the active set is read as
    x == bound."""
    x_try = _clip_to_bounds(x + step, lo, hi)
    x_try = np.where(side < 0, lo, np.where(side > 0, hi, x_try))
    return x_try


def _turned_curvatures(curvature: np.ndarray, residual, x: np.ndarray, s: float,
                       lo: np.ndarray, hi: np.ndarray,
                       ineqs: list[LinearInequality]) -> list[int]:
    """The coordinates whose held curvature now measures negative, read at a
    would-be stop (:func:`minimize`): a maximum must not read as a minimum."""
    return [int(i) for i in np.flatnonzero(curvature > 0.0)
            if (c := _measured_curvature(residual, x, s, int(i), lo, hi, ineqs))
            is not None and c < 0.0]


def _descent_too_slow(accepted_at: list[int], accepted_s: list[float],
                      n_fev: int, max_nfev: int, *, n_dof: int) -> bool:
    """Whether the slow-descent rule stops the stage here.

    The rule is :data:`SLOW_DESCENT_ESD`'s.

    ``accepted_at``/``accepted_s`` are the evaluation count and S after each
    accepted step, the start first, so the incumbent ``window`` evaluations
    ago is the last entry at or before ``n_fev − window``.  Every count is in
    residual evaluations, the unit the budget is in (WP-1937), never steps.
    """
    if SLOW_DESCENT_ESD is None or n_dof <= 0:
        return False
    window = _SLOW_DESCENT_WINDOW
    if n_fev - window < 1 or n_fev >= max_nfev:
        return False
    i = bisect.bisect_right(accepted_at, n_fev - window) - 1
    s_now = accepted_s[-1]
    projected = (accepted_s[i] - s_now) * _SLOW_DESCENT_HORIZON / window
    return projected < SLOW_DESCENT_ESD ** 2 * s_now / n_dof


def _predicted_fall(A, b: np.ndarray, step: np.ndarray) -> float:
    """How far the linear model says S falls along ``step``: 2Δᵀb − ΔᵀAΔ, S
    being rᵀr (:class:`ProfileStop`).

    The last stage reads it too, as a fraction of S
    (``schemas.plan.PREDICTED_CHI2_REDUCTION_TOL``, #2721).  A test on single
    shifts is blind to a step along a combination of correlated columns,
    which S feels while each column's own esd is wide."""
    return float(2.0 * (step @ b) - step @ (A @ step))


def _max_shift_over_esd(A, step: np.ndarray, s: float, *, n_dof: int) -> float:
    """The largest |Δ_i|/σ_i of ``step``, the shift test's reading (WP-2317 R6).

    **The rule**, ruled 2026-11-27.  Given ``shift_tol``, :func:`minimize`
    stops, with termination ``shift_over_esd``, at the first accepted point
    where every free parameter's shift in the *undamped* Gauss-Newton step,
    solved over the box and the inequality rows, is under ``shift_tol`` of its
    esd.  That is the field's test of a converged refinement, the shift over
    its esd in the final cycle (McCusker, L. B., Von Dreele, R. B., Cox, D. E.,
    Louër, D. & Scardi, P. (1999). *J. Appl. Cryst.* **32**, 36-50, §7; the
    test behind FullProf's ``Eps``).  The step tested is the undamped one,
    never the damped step the driver takes, because a crawl keeps its damped
    steps short at any distance from the minimum.  Tested on the damped step,
    a 0.2 stop ended a fit of the cpd-1 series 18 esd from its answer and
    called it converged (``docs/wp/2317-probe/convnoise/RESULTS.md``).
    FullProf's own steps are undamped, and its 0.2 stopped within 0.08 esd of
    its tight answer there (``docs/wp/2317-probe/foreign_stops/``).

    **The esd is the driver's own reading**, √(χ²_red · (A⁺)_ii), χ²_red =
    ``s``/``n_dof`` over every row the driver sees (as the slow-descent rule
    reads it), and A Jacobi-equilibrated before a pseudo-inverse that inverts
    each kept eigenvalue by its magnitude, as
    :func:`.statistics.normal_covariance` does, at its cut
    (:data:`.statistics.PINV_RCOND`).  It leaves out the Bérar-Lelann factor the reported
    esd carries, which is never under 1, so this test is the stricter reading.
    A column with no gradient has no esd: a shift along it reads infinite, and
    none reads 0.

    **The gate: χ²_red is read at no more than 1**, so σ_i is
    √(min(χ²_red, 1) · (A⁺)_ii).  Scaling an esd by χ²_red assumes the
    residual left is noise, which holds only near the minimum.  Far from the
    data χ²_red is the misfit, and every σ is too wide by its square root.
    Tutorial 05's 2 % cell jump, refitted warm, reached χ²_red 632 in one step
    that lowered S 956-fold; the next undamped step read 0.076 esd at χ²_red
    and 1.9 at 1, so the scaled test stopped the stage at Rwp 0.966 with the
    cell 2 % short, where the 1e-9 stop goes on to Rwp 0.039.  χ²_red alone
    cannot tell that point from a converged fit with real model error, so no
    bound above 1 has a source; 1 is the value correct weights give χ²_red,
    and σ at 1 is the esd of counting statistics alone.  Under it the test
    can only stop later than either reading: a converged fit at χ²_red > 1
    stops once every shift is under ``shift_tol``/√χ²_red of its reported
    esd, and otherwise stops on ``ftol`` as before the test.  Two gates that
    keep the scaled σ fail on the same case, since both re-read it.  Requiring
    the step just accepted to pass the scaled test too stopped it at χ²_red
    632 two steps later (that step read 0.019, the undamped one 0.066).  A
    bound on the last relative fall in S derived from ``shift_tol``,
    ``shift_tol``²/n_dof ≈ 2.4e-6, passes the 4.4e-7 fall there.  No step test sees a
    column that is flat far from the data (an unseen phase at zero scale);
    ``PHASE_UNCONSTRAINED`` and ``Statistics.rwp_without_phases`` report that.

    **Where A is sparse** (a Pawley block past :data:`BVLS_MAX_COLUMNS`) the
    diagonal of A⁻¹ costs a dense eigensolve per iteration, so the bound is
    read instead: Δ_i² ≤ (A⁻¹)_ii · ΔᵀAΔ (Cauchy-Schwarz in A's inner
    product), so the joint shift √(ΔᵀAΔ / χ²_red) is never under the largest
    single one, and a stop it allows the exact reading allows too.  A dense A
    is read exactly at any size, since forming JᵀJ costs more than its
    eigensolve once there are more rows than columns.
    """
    if n_dof <= 0 or not s > 0.0:
        return float("inf") if np.any(step) else 0.0
    # χ²_red widens σ only up to 1, the value correct weights give it (the
    # docstring's gate): above 1 it may be misfit rather than noise
    chi2 = min(s / n_dof, _SHIFT_CHI2_CAP)
    if sparse.issparse(A):
        if A.shape[0] > BVLS_MAX_COLUMNS:
            q = float(step @ (A @ step))
            return float(np.sqrt(max(q, 0.0) / chi2))
        A = A.toarray()
    A = np.asarray(A, dtype=np.float64)
    d = np.sqrt(np.maximum(np.diag(A), 0.0))
    live = d > 0.0
    if np.any(step[~live]):
        return float("inf")
    if not np.any(live):
        return 0.0
    dl = d[live]
    w, V = lapack.eigh(A[np.ix_(live, live)] / np.outer(dl, dl))
    mag = np.abs(w)
    keep = mag > statistics.PINV_RCOND * float(np.max(mag))
    inv_diag = (V[:, keep] ** 2) @ (1.0 / mag[keep])
    sigma = np.sqrt(chi2 * inv_diag) / dl
    shift = np.abs(step[live])
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(shift > 0.0, shift / sigma, 0.0)
    return float(np.max(ratio))


def _normal_equations(J, r: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(A, b) = (JᵀJ, −Jᵀr)``, the two quantities every outer iteration forms.

    A joint fit's :class:`~.blocked.BlockJacobian` scatters them block by block
    into a dense A (WP-1325, the WP's route (i)): everything after this point
    is the dense driver's, so the step is BVLS's or projected CG's on the same
    model, and the box is held as it always was.
    """
    if isinstance(J, BlockJacobian):
        return J.normal_equations(r)
    # invariant 2: cond(JᵀJ) = cond(J)², so the normal equations are the one
    # step that can never run below fp64 whatever built the columns
    Jh = to_host_fp64(J)
    return lapack.gram(Jh.T), -(Jh.T @ r)


def _diagonal(A) -> np.ndarray:
    """A's diagonal, dense or ``scipy.sparse`` (``normal_equations``)."""
    return A.diagonal() if sparse.issparse(A) else np.diag(A)


def _with_diagonal(A, values: np.ndarray):
    """A with its diagonal replaced by ``values``: in place for a dense A, as
    a new matrix for a sparse one, whose stored pattern need not hold every
    diagonal entry.  The old diagonal is subtracted out and ``values`` added
    to the zero left, so each entry is ``values`` exactly, as the dense write
    makes it: ``a + (v − a)`` need not round back to v."""
    if sparse.issparse(A):
        return (A - sparse.diags(A.diagonal()) + sparse.diags(values)).tocsr()
    A[np.diag_indices(len(values))] = values
    return A


def _furthest_moved(step: np.ndarray, x: np.ndarray,
                    measured: np.ndarray) -> int | None:
    """The coordinate a rejected step moved furthest for its size, among those
    not yet measured this stage.

    The size is ``max(|θ_i|, 1)``, the reading
    :func:`.least_squares.fd_step` gives a coordinate of typical size 1.
    Returns ``None`` when the step moved no unmeasured coordinate.
    """
    moved = np.abs(step) / np.maximum(np.abs(x), 1.0)
    moved[measured] = 0.0
    if not moved.size:
        return None
    i = int(np.argmax(moved))
    return i if moved[i] > 0.0 else None


def _measured_curvature(residual: Callable[[np.ndarray], np.ndarray],
                        x: np.ndarray, s: float, i: int,
                        lo: np.ndarray, hi: np.ndarray,
                        inequalities: list[LinearInequality] | None = None
                        ) -> float | None:
    """½∂²S/∂θ_i² at ``x``, by a second difference of ``S = rᵀr``: central,
    or one-sided into the feasible side at a bound or a row's face.

    The step is ``h = ε^¼·max(|θ_i|, 1)``.  The difference's truncation error
    is ``h²·S⁗/12`` and its rounding error about ``4u·S/h²`` (u = ε/2), so
    their sum is least for h near ``u^¼`` in the coordinate's own size.

    Where the central difference would leave the box, as for a coordinate on
    its bound or within ``h`` of it, the difference is one-sided into the box:
    ``S(x) − 2S(x+h) + S(x+2h)`` from a lower bound, ``S(x) − 2S(x−h) +
    S(x−2h)`` from an upper one, with the same ``h``.  That is the central
    difference at ``x ± h``, so the step's argument above holds there: the
    reading is the curvature ``h`` into the box, which serves a diagonal that
    need only exceed the damped model's.  Numerical differentiation does the same at a
    bound: scipy's ``approx_derivative`` turns its scheme one-sided where the
    central one would cross a bound, keeping its step where the box has room
    (it shrinks the step in a narrower box, where this returns ``None``).  Without it the
    coordinate a crawl most needs measured, one an earlier stage left on its
    bound with a column that vanishes there, kept its flat diagonal, and the
    stage stopped at its start cost (WP-1955, #1991: an FCJ aperture on 0).

    A row of ``inequalities`` is a bound on a combination of coordinates, so
    the same rule holds at its face.  Where either central point crosses a
    row (:meth:`LinearInequality.crossed`), as for a parameter whose tied
    bound is a row (``tied_bound_inequalities``), the difference is the
    one-sided one whose two points cross none.  A point past a row is never
    evaluated, since the model is clamped there.  The three stencils are
    tried in the order central, forward, backward, so a point the central
    one measures reads as before.  An :attr:`~LinearInequality.interior`
    row is the exception, and a central stencil crossing one returns
    ``None`` as before: its face is a √ kink (the Stephens cone), where the
    curvature goes as distance^(−3/2), so a reading ``h`` inside it, held
    for the rest of the stage, would over-read it everywhere further in.  On
    ``(0.3 − √φ)·e^(−t)`` at φ = 0 it read 1.3e6, against 10.3 for
    ‖e^(−t)‖² (WP-1955 task 10).

    Returns ``None`` when no stencil has both outer points in the box and
    on the feasible side of every row, or when the difference is under what fp64 resolves
    against S (:data:`_PREDICTED_FLOOR`), or not finite.  It may be
    negative.
    """
    h = _CURVATURE_STEP * max(abs(float(x[i])), 1.0)
    for outer in ((h, -h), (h, 2.0 * h), (-h, -2.0 * h)):   # central, forward, backward
        if not (lo[i] <= x[i] + min(outer) and x[i] + max(outer) <= hi[i]):
            continue
        steps = []
        for d in outer:
            e = np.zeros_like(x)
            e[i] = d
            steps.append(e)
        hit = [iq for iq in inequalities or ()
               if any(iq.crossed(x, e) for e in steps)]
        if not hit:
            break
        if outer[0] == -outer[1] and any(iq.interior for iq in hit):
            return None                 # an interior row's face is not smooth
    else:
        return None
    r_a, r_b = residual(x + steps[0]), residual(x + steps[1])
    s_a, s_b = float(r_a @ r_a), float(r_b @ r_b)
    if outer[0] == -outer[1]:
        diff = s_a + s_b - 2.0 * s
    else:
        diff = s - 2.0 * s_a + s_b
    if not np.isfinite(diff) or abs(diff) <= _PREDICTED_FLOOR * max(abs(s), 1.0):
        return None
    return 0.5 * diff / h**2


def _zero_columns(A) -> np.ndarray:
    """Which columns of J are exactly zero, read off A = JᵀJ's diagonal: A_ii
    is ‖J_i‖², or the curvature :func:`minimize` holds for the column, and a
    column holding one is live."""
    return _diagonal(A) == 0.0


def _solve_large_box(H, g: np.ndarray, lb: np.ndarray, ub: np.ndarray, *,
                     check: Callable[[], None] | None = None,
                     start: np.ndarray | None = None
                     ) -> tuple[np.ndarray, np.ndarray]:
    """The bounded quadratic above :data:`BVLS_MAX_COLUMNS`: projected CG's walk
    where it settles, else :func:`.interior.solve_box`, else the walk's own
    unsettled point (WP-2315).  ``H`` has a unit diagonal, damping aside."""
    try:
        return bccg.projected_cg(H, g, lb, ub, check=check, start=start,
                                 must_settle=True)
    except bccg.Unsettled:
        solved = interior.solve_box(H, g, lb, ub, check=check)
    if solved is None:
        return bccg.projected_cg(H, g, lb, ub, check=check, start=start)
    return solved


def _solve_step(A: np.ndarray, b: np.ndarray, lam: float, x: np.ndarray,
                lo: np.ndarray, hi: np.ndarray, *, n_rows: int,
                scale: np.ndarray | None = None,
                check: Callable[[], None] | None = None,
                start: np.ndarray | None = None
                ) -> tuple[np.ndarray, np.ndarray]:
    """One damped Gauss-Newton step, solved exactly inside the box (WP-1937).

    Minimises the model ``½ΔᵀA_λΔ − bᵀΔ`` subject to ``lo − x ≤ Δ ≤ hi − x``.
    λ rides on the *pre-conditioned* diagonal (A_ii = 1), so adding ``lam`` to
    a copy of A scaled to unit diagonal is the same thing as Marquardt's
    multiplicative form and keeps the published constants meaningful.

    The bounded quadratic is handed to bounded-variable least squares (Stark &
    Parker 1995, ``scipy.optimize.lsq_linear(method="bvls")``) as the square
    system ``R = Λ^½Vᵀ``, ``c = Λ^-½Vᵀb`` from the eigendecomposition of the
    equilibrated A, for which ``‖RΔ − c‖² = ΔᵀAΔ − 2bᵀΔ + const``.  BVLS is an
    active-set method: a variable it holds is *on* its bound, never near it,
    and its solve is exact rather than BCCG's truncated CG.  That
    is the case scipy's TRF cannot handle — several widths pressed on zero
    together, where its interior scaling crawls (WP-1929's grid).

    **The eigenvalue cut** (:data:`_EIGEN_CUT_PER_ROW`): A is formed as JᵀJ,
    so each equilibrated entry is an inner product over m = ``n_rows`` terms
    of two unit-norm columns, and carries a rounding error up to
    γₘ = m·u/(1 − m·u) with u = ε/2 (Higham 2002, §3.1).  An eigenvalue below
    ``m·ε·λmax`` is at that error's scale, so its direction is discarded and
    the step there is zero, BVLS solving the remaining rank-deficient system
    to minimum norm.  The cut binds only near λ = 0: a damped system has every
    eigenvalue at or above λ.

    **A column of exact zeros is taken out first and steps exactly zero**
    (:func:`_zero_columns`, WP-2412).  The residual does not depend on that
    parameter here, so its row, its column and its gradient are zero and the
    minimum-norm step along it is zero.  Left in, that holds only to the
    eigenvectors' rounding: one kept at the cut, its eigenvalue about 2e-12 of
    the largest, carried 1e-6 of such a parameter, and the bounded solve moved
    it by 0.25, onto its bound.  MINPACK gives it the same zero (Moré 1978):
    its pivoted QR orders the column last and sets every component past the
    rank to zero.  GSAS-II drops a parameter whose diagonal is zero from the
    solve too (``docs/practice.md``).  The parameter stays free, and moves
    from the first iteration at which the residual depends on it.

    **Above** :data:`BVLS_MAX_COLUMNS` the step is projected conjugate
    gradients (:func:`.bccg.projected_cg`, WP-1953) on the same scaled model
    and box.  scipy's BVLS refactors the free set from scratch at each
    active-set change, so its cost grows as n³ times the number of changes,
    and a Pawley block appends one column per reflection: 0.7-3.1 s a solve at
    1 500 columns, where the projected CG takes under 0.64 s.  Its step always
    lowers the model, which BCCG's, the step here until WP-1953, did not.  It
    makes no eigenvalue cut, and on FAP.XRA's Pawley fit that is the
    difference between BVLS's Rwp 0.0803 and TRF's 0.0782, which it reaches.

    **A sparse A** (``minimize``'s ``normal_equations``, WP-2011) is scaled
    and damped sparse, and the projected CG then preconditions on the free
    block's complete sparse factor (WP-2315), the dense path's method.
    Unpreconditioned, a pseudo-symmetric Pawley candidate's solves spent
    nearly their whole budget: on 11-BM NAC's monoclinic candidate of 2224
    reflections (59 498 points, macOS arm64, ``[dev]``) the fit took 376 s,
    65 % of it in the CG and 22 % forming the dense JᵀJ.  The sparse A alone
    took it to 163 s, and an incomplete-LU preconditioner to 34-38 s.  That
    preconditioner failed on a nearly singular block, where the complete
    factor converges (:func:`.bccg.projected_cg` has the measurement).
    A sparse A at or under the cut is densified, since BVLS needs the
    eigendecomposition.

    **Where the projected CG would stop short** of the box's minimiser, the
    step is :func:`.interior.solve_box`'s (:func:`_solve_large_box`).  A Pawley block does that
    once most of its peaks overlap.  Its walk then fixes one variable a face,
    or meets a face that is singular to rounding, and it spent its budget.
    The shift test read that unsolved step, so a fit of 1 653 such reflections
    reported convergence with 74 in χ² still to fall.  The interior point
    reached the minimiser in 13-29 factorisations on each of 35 solves captured, at
    412 to 1 653 reflections, with the active set of each walk that settles.
    A walk that settles without meeting a singular face is taken as before,
    bit for bit.

    **A dense A** past the cut takes the face's Newton step through the free
    block's Cholesky factor, shifted where the block is singular, and a
    projected search along it (WP-2011).  Pseudo-symmetric Pawley candidates
    built from lab patterns put one reflection of most pairs on its zero
    floor.  Cutting CG at the first bound did that one bound per restart,
    and the largest solve spent its whole budget.  On zircon's candidate
    (601 columns) the largest solve now takes 157 products against 1204, the
    validation 1 274 against 16 851, and its step solves 0.18 s against
    0.77 s.  On corundum's (576 columns) the figures are 128 against 1154,
    787 against 12 654, and 0.14 s against 0.65 s.  Rwp, unmatched and absent
    lines are unchanged on both, and FAP.XRA's Pawley fit is unchanged to
    seven decimals with the same iterations per stage (macOS arm64,
    ``[dev]``).

    **``start``** is the bounds a neighbouring solve ended on, from which a
    sparse A's projected CG begins its walk (WP-2315).  Every other route
    ignores it.  On ``bigcell-pawley-120`` (1 583 columns) the shift test's
    undamped solves end within 4-29 variables of the one before, but from the
    Cauchy point each walked about 60 faces to get there.  Started there, the last eight took
    0.15 s of CPU against 0.72 s, to the same active sets.  A dense A
    keeps the cold start because its shift is read per parameter, and a
    singular model's minimiser is not unique along its flat directions.  The
    sparse reading, √(ΔᵀAΔ), is the same at every minimiser, since any two
    differ by a vector A sends to zero.

    Returns the step and which bound each variable was solved onto (−1 lower,
    +1 upper, 0 neither), so the caller can land those variables *exactly* on
    the bound the solve chose.
    """
    n = len(b)
    zero = _zero_columns(A)
    if np.any(zero):
        step, side = np.zeros(n), np.zeros(n, dtype=np.int8)
        live = np.flatnonzero(~zero)
        if live.size:
            A_live = (A[live][:, live].tocsr() if sparse.issparse(A)
                      else A[np.ix_(live, live)])
            step[live], side[live] = _solve_step(
                A_live, b[live], lam, x[live], lo[live], hi[live], n_rows=n_rows,
                scale=None if scale is None else scale[live], check=check,
                start=None if start is None else start[live])
        return step, side
    if sparse.issparse(A) and n <= BVLS_MAX_COLUMNS:
        A = A.toarray()
    d = np.sqrt(np.maximum(_diagonal(A), 0.0)) if scale is None else scale
    d = np.where(d > 0.0, d, 1.0)
    inv_d = 1.0 / d
    if sparse.issparse(A):
        D = sparse.diags(inv_d)
        A_s = (D @ A @ D + lam * sparse.identity(n)).tocsr()
    else:
        A_s = A * np.outer(inv_d, inv_d)
        A_s[np.diag_indices(n)] += lam
    b_s = b * inv_d
    if n > BVLS_MAX_COLUMNS:
        y, side = _solve_large_box(A_s, b_s, (lo - x) * d, (hi - x) * d, check=check,
                                   start=start if sparse.issparse(A) else None)
        return y * inv_d, side
    w, V = lapack.eigh(A_s)
    w_max = float(w[-1]) if n else 0.0
    keep = w > _EIGEN_CUT_PER_ROW * max(n_rows, n) * w_max
    side = np.zeros(n, dtype=np.int8)
    if w_max <= 0.0 or not np.any(keep):
        return np.zeros(n), side
    root = np.sqrt(w[keep])
    Vk = V[:, keep]
    R = root[:, None] * Vk.T
    c = (Vk.T @ b_s) / root
    lb, ub = (lo - x) * d, (hi - x) * d
    y, held = lapack.lsq_linear(R, c, lb, ub)
    side[held < 0] = -1
    side[held > 0] = 1
    return y * inv_d, side


class _NoConstrainedStep(RuntimeError):
    """The least-distance solve did not return a step (nnls hit its iteration
    cap, or reported the rows inconsistent where Δ = 0 satisfies them)."""


def _solve_constrained_step(A: np.ndarray, b: np.ndarray, lam: float, x: np.ndarray,
                            lo: np.ndarray, hi: np.ndarray,
                            inequalities: list[LinearInequality], *, n_rows: int,
                            scale: np.ndarray | None = None,
                            check: Callable[[], None] | None = None,
                            box_side: np.ndarray | None = None,
                            box_step: np.ndarray | None = None
                            ) -> tuple[np.ndarray, np.ndarray]:
    """The damped step over the box *and* the linear-inequality rows (WP-1938 D8).

    Minimises :func:`_solve_step`'s model ``½ΔᵀA_λΔ − bᵀΔ`` subject to
    ``lo − x ≤ Δ ≤ hi − x`` and ``T·(x + Δ) + c`` at or above each row's
    :meth:`LinearInequality.floor` for every row of every block, which is
    ``min(T·x + c, 0)`` for a row that is not interior.  ``box_step``, the
    step for the box alone, decides where an interior row may land on its
    face.  Δ = 0 satisfies all of them, so the problem always
    has a solution.  It is a least-squares problem with linear inequality
    constraints (LSI), solved exactly by the route of Lawson, C. L. & Hanson,
    R. J. (1974). *Solving Least Squares Problems*, ch. 23. Englewood Cliffs:
    Prentice-Hall:

    1. **LSI.**  In the equilibrated variable s = d·Δ the model is
       ``½sᵀHs − gᵀs`` with ``H = VΛVᵀ``, which is ``½‖Es − f‖²`` up to a
       constant for ``E = Λ^½Vᵀ`` and ``f = Λ^-½Vᵀg``.  The box limits join
       the rows as ``±s_i ≥ …``, giving ``Gs ≥ h``.
    2. **LSI → LDP.**  E is a scaled rotation, so ``z = Es − f`` inverts as
       ``s = s₀ + E⁻¹z``, with ``s₀ = H⁻¹g`` the unconstrained minimiser.  The
       model is then ``½‖z‖²``, and the step is the least-distance problem
       ``min ‖z‖`` subject to ``(GE⁻¹)z ≥ h − Gs₀``.
    3. **LDP → NNLS.**  :func:`_least_distance`, by ``scipy.optimize.nnls``,
       Lawson & Hanson's own algorithm.

    Two numerical steps sit on top of the textbook route.  The directions the
    eigenvalue cut discards get curvature :data:`_NULL_CURVATURE`·λmax, the
    tie-break that keeps E invertible.  And ``s = s₀ + E⁻¹z`` cancels when the
    unconstrained minimiser lies far outside the rows, so the rows active at
    z, those with ``u > 0``, are then solved as equalities
    (:func:`_equality_step`), which never forms s₀.  That polished point is
    kept when it satisfies the problem's optimality conditions
    (:data:`_POLISH_FEASIBLE`), and the least-distance point otherwise.

    **A column of exact zeros** (:func:`_zero_columns`, WP-2412) steps exactly
    zero where no row reaches it, as in :func:`_solve_step`.  Where a row does,
    the row is what the parameter matters to: a live parameter pressed on a
    face they share can go further if this one moves.  So it moves as far as
    the rows ask and no further, its own axis kept apart from every
    eigenvector of the rest (:func:`_eigh_apart`).

    Returns the step and which bound each variable was solved onto, as
    :func:`_solve_step` does: −1 for an active lower box row, +1 for an
    active upper one.  The caller lands those variables exactly on the bound.
    A sparse A is densified: the route is an eigendecomposition.

    **Above** :data:`BVLS_MAX_COLUMNS`, given the box-only step's ``box_side``,
    the columns no row reaches are eliminated first (:func:`_block_step`), and
    the route above runs on the few columns the rows reach.  Every step of the
    route is dense in its column count, and every Pawley intensity carries a
    box row, so on a Stephens fit of 742 Pawley columns one call cost
    0.35-0.39 s, 80 % of it in the first ``nnls``, walking the 211-227
    intensities held on their floor.  The rows reached 7 columns.  The block
    step took 0.006-0.066 s on the same captured calls, and on eight captured
    calls agreed with this route to 1.2e-14-2.8e-11 of the step (WP-2315).
    The two agree to rounding, not to the bit.  Where it cannot certify
    its step, it is taken again through a sequence of shifted problems
    (:func:`_proximal_block_step`), and where that fails too, this route
    takes it.

    ``check()``, when given, is called between the route's dense stages (the
    eigendecomposition, the product G·E⁻¹, each ``nnls``), as
    :func:`.bccg.projected_cg` calls it between factorisations (WP-2063).  On a
    Stephens fit of 1 655 Pawley columns one call took 3.7-4.6 s, and a cancel
    read only around it waited that long (WP-2315).
    """
    poll = check if check is not None else (lambda: None)
    n = len(b)
    if scale is None:
        d = np.sqrt(np.maximum(A.diagonal() if sparse.issparse(A) else np.diag(A), 0.0))
    else:
        d = scale
    d = np.where(d > 0.0, d, 1.0)
    inv_d = 1.0 / d
    g = b * inv_d
    lb, ub = (lo - x) * d, (hi - x) * d
    zero = _zero_columns(A)
    # each row's step may lower its slack to the row's floor and no further
    # (an interior row may land where the box-only step ``box_step`` goes past
    # its face by its slack, :meth:`LinearInequality.floor`)
    h_rows = np.concatenate([
        iq.floor(sl, None if box_step is None else iq.slack(x + box_step)) - sl
        for iq in inequalities for sl in (iq.slack(x),)])
    if n > BVLS_MAX_COLUMNS and box_side is not None:
        for route in (_block_step, _proximal_block_step):
            try:
                s, side = route(A, lam, inv_d, g, lb, ub, inequalities, h_rows,
                                box_side, n_rows=n_rows, poll=poll, zero=zero)
                return s * inv_d, side
            except (_BlockUnsettled, _NoConstrainedStep):
                pass                        # the dense route below decides
    if sparse.issparse(A):
        A = A.toarray()
    H = A * np.outer(inv_d, inv_d)
    H[np.diag_indices(n)] += lam
    T = np.vstack([iq.T for iq in inequalities]) * inv_d
    s, side = _least_squares_inequalities(H, g, lb, ub, T, h_rows, n_rows=n_rows,
                                          poll=poll, zero=zero)
    if np.any(zero):
        # exactly zero but for the rounding of the solves above
        untouched = zero & ~np.any(T != 0.0, axis=0)
        s[untouched], side[untouched] = 0.0, 0
    return s * inv_d, side


def _eigh_apart(H: np.ndarray, zero: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """H's eigendecomposition, with each axis in ``zero`` an eigenvector of its
    own, its eigenvalue the diagonal entry (λ, or 0).

    H has no off-diagonal entry on such an axis, so the decomposition is
    exact.  :func:`.lapack.eigh` on the whole of H returns it only to
    rounding, and an axis of eigenvalue 0 then mixes with a direction near the
    cut.  The eigenvalues are ascending only where ``zero`` is empty."""
    if not np.any(zero):
        return lapack.eigh(H)
    n = len(zero)
    live, apart = np.flatnonzero(~zero), np.flatnonzero(zero)
    w, V = np.diag(H).copy(), np.zeros((n, n))
    if live.size:
        w[live], V[np.ix_(live, live)] = lapack.eigh(H[np.ix_(live, live)])
    V[apart, apart] = 1.0
    return w, V


def _least_squares_inequalities(H: np.ndarray, g: np.ndarray, lb: np.ndarray,
                                ub: np.ndarray, T: np.ndarray, h_rows: np.ndarray, *,
                                n_rows: int, poll: Callable[[], None],
                                zero: np.ndarray
                                ) -> tuple[np.ndarray, np.ndarray]:
    """``min ½sᵀHs − gᵀs`` over ``lb ≤ s ≤ ub`` and ``T·s ≥ h_rows``, in the
    equilibrated variable, by :func:`_solve_constrained_step`'s dense route
    (Lawson & Hanson 1974, ch. 23).  ``zero`` marks the columns of exact zeros
    (:func:`_zero_columns`).  Returns s and the bound each variable is held
    on."""
    n = len(g)
    eps = float(np.finfo(np.float64).eps)
    w, V = _eigh_apart(H, zero)
    poll()
    w_max = float(np.max(w)) if n else 0.0
    side = np.zeros(n, dtype=np.int8)
    if w_max <= 0.0:
        return np.zeros(n), side
    keep = w > _EIGEN_CUT_PER_ROW * max(n_rows, n) * w_max
    w = np.where(keep, w, _NULL_CURVATURE * w_max)
    root = np.sqrt(w)
    f = np.where(keep, (V.T @ g) / root, 0.0)
    E_inv = V / root
    s0 = E_inv @ f
    H = (V * w) @ V.T                       # the model the rows are solved over

    has_lo, has_hi = np.isfinite(lb), np.isfinite(ub)
    eye = np.eye(n)
    G = np.vstack([eye[has_lo], -eye[has_hi], T])
    h = np.concatenate([lb[has_lo], -ub[has_hi], h_rows])
    # which variable and bound each box row is, for ``side``
    var = np.concatenate([np.flatnonzero(has_lo), np.flatnonzero(has_hi),
                          np.full(len(T), -1)])
    sign = np.concatenate([np.full(int(has_lo.sum()), -1), np.full(int(has_hi.sum()), 1),
                           np.zeros(len(T), dtype=int)])

    G_z = G @ E_inv
    h_z = h - G @ s0
    poll()
    norm = np.linalg.norm(G_z, axis=1)
    live = norm > 0.0
    G, h, var, sign = G[live], h[live], var[live], sign[live]
    G_z, h_z = G_z[live] / norm[live, None], h_z[live] / norm[live]
    if not np.any(h_z > 0.0):
        return s0, side                     # the unconstrained minimiser is feasible
    z, u = _least_distance(G_z, h_z)
    poll()
    s = s0 + E_inv @ z
    active = u > 0.0
    polished = _equality_step(H, g, G[active], h[active], eps)
    row_scale = np.linalg.norm(G, axis=1) * np.linalg.norm(polished) + np.abs(h)
    if np.all(G @ polished - h >= -_POLISH_FEASIBLE * row_scale):
        poll()
        try:
            _, stationary = nnls(G[active].T, H @ polished - g)
        except RuntimeError:
            # nnls's iteration cap: the polish is unverified, so the
            # least-distance point stands
            stationary = np.inf
        if stationary <= _POLISH_STATIONARY * max(np.linalg.norm(g),
                                                  np.linalg.norm(H @ polished)):
            s = polished
    on_box = active & (var >= 0)
    side[var[on_box]] = sign[on_box]
    return s, side


class _BlockUnsettled(RuntimeError):
    """:func:`_block_step` or :func:`_proximal_block_step` did not reach a step
    it can certify, and the next route takes it, the dense one last."""


def _exact_factor(H, free: np.ndarray):
    """The free block's complete Cholesky factor with no diagonal shift, or
    ``None`` where the block is not numerically positive definite."""
    idx = np.flatnonzero(free)
    if sparse.issparse(H):
        return bccg._sparse_factor(H[idx][:, idx].tocsc())
    try:
        return bccg._Cholesky(cho_factor(np.asarray(H)[np.ix_(idx, idx)],
                                         check_finite=False))
    except LinAlgError:
        return None


def _block_step(A, lam: float, inv_d: np.ndarray, g: np.ndarray, lb: np.ndarray,
                ub: np.ndarray, inequalities: list[LinearInequality],
                h_rows: np.ndarray, box_side: np.ndarray, *, n_rows: int,
                poll: Callable[[], None], zero: np.ndarray
                ) -> tuple[np.ndarray, np.ndarray]:
    """:func:`_solve_constrained_step`'s problem with the columns no row
    touches eliminated (WP-2315, Angle 3).  Returns s and ``side`` in the
    equilibrated variable, or raises :class:`_BlockUnsettled`.

    The rows reach only the columns P where some ``T`` is nonzero: a Stephens
    cone its phase's coefficients, a width floor the profile columns.  Every
    other column, R, carries its box alone.  For a guess at R's active set
    (the variables F held on a bound, the free rest Φ), the free block is
    solved through its complete factor, ``s_Φ = H_ΦΦ⁻¹(g_Φ − H_ΦF·s_F −
    H_ΦP·s_P)``, which leaves the problem in P alone with the Schur complement
    ``S = H_PP − H_PΦ·H_ΦΦ⁻¹·H_ΦP`` as its model.  The dense route solves that
    problem over P's box and every row, in |P| dimensions rather than n.

    The guess is then checked.  Where every free variable of R lies inside
    its box and every held one's gradient points out of it, read exactly, s
    is the exact minimiser of the whole problem: R is optimal on its face
    given s_P, and P's problem is the whole problem's restricted to that
    face.  Where a sign fails by more than a rounding, the same signs give
    the next guess: a free variable outside its box is held on the bound it
    crossed, and a held one whose gradient points into the box is freed.
    That is the primal-dual active set strategy (Hintermüller, M., Ito, K. &
    Kunisch, K. (2002). *SIAM J. Optim.* **13**, 865-888), and each pass
    costs one factorisation of the free block.  Where a sign fails by a
    rounding (:data:`_POLISH_FEASIBLE` of the step outside the box,
    :data:`_POLISH_STATIONARY` of the gradient into it), or the flips return
    to a guess already tried, :func:`.bccg.projected_cg` solves R's box
    problem at the chosen s_P.  Its active set is the next guess, and where
    it is the guess's own and the failure a rounding it certifies s.  The CG
    stops at a tolerance, so its agreement alone certifies nothing: on
    nearly coincident peaks at λ = 0 it agreed with face solutions 1e2-1e7
    outside the box.  The first guess is the box-only step's, and at most
    :data:`_BLOCK_PASSES` guesses are tried.

    The CG re-check was every failed pass's next guess until WP-2315's 6th
    session.  It walks R's active set from its Cauchy point one face at a
    time, refactoring the free block at each face.  On the λ = 0 calls of
    the shift test on a user's Stephens fit (1 655 Pawley columns), one call
    took 6-29 factorisations that way, against 2-7 by the flips, and its
    steps came out bit-identical, since the final pass's arithmetic depends
    on its active set alone.

    A column of exact zeros (``zero``, :func:`_zero_columns`) that no row
    reaches is in neither P nor R and its s is 0: left in R it makes the free
    block singular at λ = 0, and every such step fell to the dense route
    (WP-2412).

    A free block that is not numerically positive definite, an empty P or R,
    a re-check agreeing past a rounding, a re-check returning to a guess
    already tried, or passes that do not settle raise.
    :func:`_proximal_block_step` then takes the step, and the dense route
    where that raises too, as it does where P's least-distance solve fails.
    """
    n = len(g)
    support = np.zeros(n, dtype=bool)
    for iq in inequalities:
        support |= iq._support
    P, R = np.flatnonzero(support), np.flatnonzero(~support & ~zero)
    if not P.size or not R.size:
        raise _BlockUnsettled("no column to eliminate")
    if sparse.issparse(A):
        D = sparse.diags(inv_d)
        H = (D @ A @ D + lam * sparse.identity(n)).tocsr()
        rows_R = H[R]
        H_RR, H_RP = rows_R[:, R].tocsr(), rows_R[:, P].toarray()
        H_PP = H[P][:, P].toarray()
    else:
        H = A * np.outer(inv_d, inv_d)
        H[np.diag_indices(n)] += lam
        H_RR, H_RP, H_PP = H[np.ix_(R, R)], H[np.ix_(R, P)], H[np.ix_(P, P)]
    T_P = np.vstack([iq.T[:, P] for iq in inequalities]) * inv_d[P]
    g_R, g_P = g[R], g[P]
    lb_R, ub_R = lb[R], ub[R]
    side_R = np.asarray(box_side[R], dtype=np.int8)
    tried = {side_R.tobytes()}
    for _ in range(_BLOCK_PASSES):
        poll()
        fixed = side_R != 0
        free = ~fixed
        s_R = np.where(side_R < 0, lb_R, np.where(side_R > 0, ub_R, 0.0))
        rhs_R = g_R - H_RR @ s_R            # the fixed variables' pull, on R
        if np.any(free):
            factor = _exact_factor(H_RR, free)
            if factor is None:
                raise _BlockUnsettled("the free block is not positive definite")
            H_FP = H_RP[free]
            sol = factor.solve(np.column_stack([rhs_R[free], H_FP]))
            y, X = sol[:, 0], sol[:, 1:]
            S = H_PP - H_FP.T @ X
            S = 0.5 * (S + S.T)
            g_t = g_P - H_RP[fixed].T @ s_R[fixed] - H_FP.T @ y
        else:
            S, g_t = H_PP, g_P - H_RP.T @ s_R
        poll()
        s_P, side_P = _least_squares_inequalities(
            S, g_t, lb[P], ub[P], T_P, h_rows, n_rows=n_rows, poll=poll, zero=zero[P])
        if np.any(free):
            s_R[free] = y - X @ s_P
        # R's optimality at the chosen s_P, read exactly: every free variable
        # inside its box, and every held one's gradient pointing out of it
        grad_R = H_RR @ s_R + H_RP @ s_P - g_R
        inside = (np.all(s_R[free] >= lb_R[free]) and np.all(s_R[free] <= ub_R[free]))
        optimal = (inside and np.all(grad_R[side_R < 0] >= 0.0)
                   and np.all(grad_R[side_R > 0] <= 0.0))
        same = False
        if not optimal:
            # the re-check excuses a rounding, never more: the CG stops at a
            # tolerance, and on a nearly singular face at λ = 0 it agreed with
            # guesses whose face solution left the box by 1e2-1e7, or held
            # variables whose gradient pointed into the box at 1e-3 of |g|.
            # The floor of 1 is LinearInequality.violated's: a step of zeros
            # would otherwise make the test strict.  Columns are Jacobi
            # scaled, so 1 is one unit of each column's curvature.
            out_lo = free & (s_R < lb_R)
            out_hi = free & (s_R > ub_R)
            inward_lo = (side_R < 0) & (grad_R < 0.0)
            inward_hi = (side_R > 0) & (grad_R > 0.0)
            outside = max(float(np.max(lb_R[free] - s_R[free], initial=0.0)),
                          float(np.max(s_R[free] - ub_R[free], initial=0.0)))
            inward = max(float(np.max(-grad_R[side_R < 0], initial=0.0)),
                         float(np.max(grad_R[side_R > 0], initial=0.0)))
            rounding = not (
                outside > _POLISH_FEASIBLE * max(float(np.max(np.abs(s_R))), 1.0)
                or inward > _POLISH_STATIONARY * max(float(np.linalg.norm(g_R)),
                                                     float(np.linalg.norm(grad_R + g_R))))
            # the next guess reads the same signs (Hintermüller, Ito & Kunisch
            # 2002): a free variable outside its box is held on the bound it
            # crossed, a held one whose gradient points into the box is freed
            flipped = side_R.copy()
            flipped[out_lo], flipped[out_hi] = -1, 1
            flipped[inward_lo | inward_hi] = 0
            if rounding or flipped.tobytes() in tried:
                # R's box problem at the chosen s_P, solved: the re-check of a
                # guess a sign read on a rounding fails, and the next guess
                # where the flips return to one already tried
                _, side_check = _solve_large_box(H_RR, g_R - H_RP @ s_P, lb_R,
                                                 ub_R, check=poll)
                same = np.array_equal(side_check, side_R)
                if same and not rounding:
                    raise _BlockUnsettled("the re-check agreed with a guess it cannot certify")
            else:
                side_check = flipped
        if optimal or same:
            s = np.zeros(n)
            s[P], s[R] = s_P, s_R
            side = np.zeros(n, dtype=np.int8)
            side[P], side[R] = side_P, side_R
            return s, side
        side_R = side_check
        key = side_R.tobytes()
        if key in tried:
            # a pass is a function of its guess alone, so a guess the re-check
            # returns to repeats its passes to the cap and then falls back
            raise _BlockUnsettled("the re-check returned to a guess already tried")
        tried.add(key)
    raise _BlockUnsettled("the intensity active set did not settle")


def _proximal_block_step(A, lam: float, inv_d: np.ndarray, g: np.ndarray,
                         lb: np.ndarray, ub: np.ndarray,
                         inequalities: list[LinearInequality], h_rows: np.ndarray,
                         box_side: np.ndarray, *, n_rows: int,
                         poll: Callable[[], None], zero: np.ndarray
                         ) -> tuple[np.ndarray, np.ndarray]:
    """:func:`_block_step`'s problem where its free block is singular or its
    active set cycles, by the proximal point iteration (Rockafellar, R. T.
    (1976). *SIAM J. Control Optim.* **14**, 877-898).

    Each pass solves the model with ``½·shift·‖s − s_k‖²`` added about the
    last point s_k, which raises the free block's diagonal by ``shift`` and
    makes it positive definite.  A pass's answer misses the model's own
    optimality conditions by ``shift·(s − s_k)`` exactly, so the term leaves
    nothing behind once the passes stop moving: the iteration ends where that
    miss is under :data:`.bccg._PCG_TOL` of the gradient, the box step's own
    stop.  A pass's own signs are certified as :func:`_block_step`'s are, to
    :data:`_POLISH_STATIONARY` where one fails by a rounding.  The shift
    falls through :data:`_PROXIMAL_SHIFTS`, each pass starting from the last
    one's active set.  A pass that does not settle goes back one shift, about
    the newer point.

    The active set found is then handed to :func:`_block_step` unshifted,
    which returns the exact step where the block does factor.  Where it does
    not, because two reflections coincide, the model has a whole line of
    minimisers and the iteration's own point is one of them.  ΔᵀAΔ, which the
    shift test reads, is the same at all of them.  ``side`` is not: a member
    on its floor has its partner's gradient, zero while the partner is free,
    so a rounding decides whether it reads as held.  Only a position whose
    members are all held is a reading of the data.

    The dense route settles those directions with a small curvature of its
    own (:data:`_NULL_CURVATURE`), and it costs an eigendecomposition and an
    ``nnls`` over every column.  The shift test solves at λ = 0 once an
    iteration, and on ``docs/wp/2317-probe``'s P2₁2₁2₁ cell, whose b is 3a,
    nearly every such solve took the dense route once coincident intensities
    carried no restraint (1.14): 21-28 s a call at 1 621 columns, against
    0.1-0.9 s here, at a model value never above the dense one's (WP-2315)."""
    s, side = np.zeros(len(g)), box_side
    floor = bccg._PCG_TOL * float(np.linalg.norm(g))
    k = 0
    for _ in range(_PROXIMAL_PASSES):
        shift = _PROXIMAL_SHIFTS[k]
        try:
            landed, side_new = _block_step(A, lam + shift, inv_d, g + shift * s, lb, ub,
                                           inequalities, h_rows, side, n_rows=n_rows,
                                           poll=poll, zero=zero)
        except _BlockUnsettled:
            if k == 0:
                raise
            k -= 1
            continue
        residual = shift * float(np.linalg.norm(landed - s))
        s, side = landed, side_new
        if residual <= floor:
            try:
                return _block_step(A, lam, inv_d, g, lb, ub, inequalities, h_rows,
                                   side, n_rows=n_rows, poll=poll, zero=zero)
            except (_BlockUnsettled, _NoConstrainedStep):
                return s, side
        k = min(k + 1, len(_PROXIMAL_SHIFTS) - 1)
    raise _BlockUnsettled("the proximal passes did not settle")


def _least_distance(G: np.ndarray, h: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Lawson & Hanson (1974, ch. 23)'s problem LDP: the shortest z with Gz ≥ h.

    It is solved through non-negative least squares,
    ``min ‖Eu − f‖`` over ``u ≥ 0`` with ``E = [Gᵀ; hᵀ]`` and
    ``f = (0, …, 0, 1)``.  With ``ρ = Eu − f``, a zero ρ means the rows are
    inconsistent, and otherwise ``z = −ρ[:n]/ρ[n]``.  A row with ``u > 0`` is
    active at z, and u is its multiplier up to a common positive factor.

    The rows arrive at unit norm, and h is divided by its largest entry κ > 0
    before the solve and z multiplied by it after, which moves neither the
    solution nor the active set.  ρ shrinks as 1/‖z‖ while its rounding does
    not, so z is resolved best near unit length, and ‖z‖ ≥ max h.
    """
    n = G.shape[1]
    kappa = float(np.max(h))
    E = np.vstack([G.T, h / kappa])
    f = np.zeros(n + 1)
    f[-1] = 1.0
    try:
        u, _ = nnls(E, f, maxiter=10 * E.shape[1])
    except RuntimeError as exc:             # the iteration cap
        raise _NoConstrainedStep(str(exc)) from exc
    rho = E @ u - f
    if not rho[n] < 0.0:
        raise _NoConstrainedStep("nnls reports the rows inconsistent")
    return kappa * (-rho[:n] / rho[n]), u


def _equality_step(H: np.ndarray, g: np.ndarray, G: np.ndarray, h: np.ndarray,
                   eps: float) -> np.ndarray:
    """``min ½sᵀHs − gᵀs`` subject to ``Gs = h``, for H positive definite.

    The null-space method: the minimum-norm solution of ``Gs = h`` from the
    SVD of G, plus the minimiser along G's null space, where the reduced
    matrix ZᵀHZ is positive definite because H is.  The active rows of a
    degenerate vertex are dependent, and the SVD's rank absorbs them.  A
    rank-deficient G with slightly inconsistent h is met in the
    least-squares sense, and :func:`_solve_constrained_step` then checks the
    result against every row.
    """
    n = H.shape[0]
    if not len(G):
        return np.linalg.solve(H, g)
    U, sv, Wt = lapack.svd(G)
    rank = int(np.count_nonzero(sv > max(G.shape) * eps * sv[0]))
    s = Wt[:rank].T @ ((U[:, :rank].T @ h) / sv[:rank])
    Z = Wt[rank:].T
    if rank < n:
        s = s + Z @ np.linalg.solve(Z.T @ H @ Z, Z.T @ (g - H @ s))
    return s
