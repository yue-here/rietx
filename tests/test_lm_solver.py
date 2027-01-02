"""Bounded Levenberg-Marquardt driver (WP-0601, Coelho 2018 + 2005).

The load-bearing test here is :func:`test_ru_is_one_on_a_linear_model`: the
λ schedule is fed ``r_u = ΔS_t/ΔS``, and the paper's printed ``ΔS_t = Δpᵀb``
has a sign that makes ``r_u < 0`` for every descent step.  The identity
``r_u ≡ 1`` on an exactly linear model is the only way to know the schedule is
receiving the quantity its constants (0.4, 1, 10) were tuned against.
"""

from __future__ import annotations

import numpy as np
import pytest
from scipy.optimize import least_squares as scipy_lsq

from rietx.optimize import bccg, lm


# ----------------------------------------------------------------------
# problems
# ----------------------------------------------------------------------
def _linear_problem(n_data=40, n_par=4, seed=0):
    """r(θ) = Xθ − y — exactly quadratic S, so the GN step is exact."""
    rng = np.random.default_rng(seed)
    X = rng.standard_normal((n_data, n_par))
    y = rng.standard_normal(n_data)

    def residual(theta):
        return X @ theta - y

    def jacobian(theta):
        return X

    return residual, jacobian, np.linalg.lstsq(X, y, rcond=None)[0]


def _rosenbrock():
    """Classic non-quadratic pair; S = 100(x₂−x₁²)² + (1−x₁)², minimum (1, 1)."""
    def residual(t):
        return np.array([10.0 * (t[1] - t[0] ** 2), 1.0 - t[0]])

    def jacobian(t):
        return np.array([[-20.0 * t[0], 10.0], [-1.0, 0.0]])

    return residual, jacobian, np.array([1.0, 1.0])


def _exponential_problem(seed=3):
    """y = a·exp(b·x) + c — the shape a peak-height/width pair really has."""
    rng = np.random.default_rng(seed)
    x = np.linspace(0.0, 3.0, 60)
    truth = np.array([2.5, -0.8, 0.4])
    y = truth[0] * np.exp(truth[1] * x) + truth[2]
    y = y + 0.01 * rng.standard_normal(len(x))

    def residual(t):
        return t[0] * np.exp(t[1] * x) + t[2] - y

    def jacobian(t):
        e = np.exp(t[1] * x)
        return np.column_stack([e, t[0] * x * e, np.ones_like(x)])

    return residual, jacobian, truth


_UNBOUNDED = (np.full(4, -np.inf), np.full(4, np.inf))


# ----------------------------------------------------------------------
# the sign calibration
# ----------------------------------------------------------------------
def test_ru_is_one_on_a_linear_model(monkeypatch):
    """ΔS_t = −Δθᵀb, verified against the exact-quadratic identity r_u ≡ 1.

    With r(θ+Δ) = r + JΔ: S(θ+Δ) = S − 2Δᵀb + ΔᵀAΔ, and at the exact
    Gauss-Newton step Δ = A⁻¹b that is S − Δᵀb.  So ΔS = −Δᵀb = ΔS_t exactly,
    and any other sign or factor shows up here immediately.  The paper's
    printed ``ΔS_t = Δpᵀb`` would give −1.
    """
    seen: list[float] = []
    real = lm._next_lambda

    def spy(lam, r_u, q):
        if r_u is not None:
            seen.append(r_u)
        return real(lam, r_u, q)

    monkeypatch.setattr(lm, "_next_lambda", spy)

    residual, jacobian, ref = _linear_problem()
    out = lm.minimize(residual, jacobian, np.zeros(4),
                      lo=_UNBOUNDED[0], hi=_UNBOUNDED[1])

    assert np.allclose(out.x, ref, atol=1e-9)
    assert seen, "no accepted step was scored"
    # the first step is taken at λ = 0, i.e. the exact GN step on an exactly
    # quadratic S — the identity has to hold to round-off there
    assert seen[0] == pytest.approx(1.0, abs=1e-9)


def test_lambda_schedule_branches():
    """Coelho (2018) equation (9), branch by branch."""
    # (i) failed step: 10·max(λ, 0.1)
    assert lm._next_lambda(0.0, None, 0.0) == pytest.approx(1.0)
    assert lm._next_lambda(5.0, None, 0.0) == pytest.approx(50.0)
    # (iii) good step at or under the quadratic prediction: m_u·λ/2
    assert lm._next_lambda(2.0, 1.0, 0.0) == pytest.approx(1.0)
    assert lm._next_lambda(2.0, 0.1, 0.0) == pytest.approx(0.4)   # m_u floored at 0.4
    # (iv) good step that overshoots: m_u(λ + ½) − ½ — damping although S fell
    assert lm._next_lambda(0.0, 2.0, 0.0) == pytest.approx(0.5)
    assert lm._next_lambda(1.0, 3.0, 0.0) == pytest.approx(4.0)
    # m_u capped at 10
    assert lm._next_lambda(0.0, 1e6, 0.0) == pytest.approx(4.5)
    # (ii) the rare Q_u > 5 branch: λ/10 even though the step was good
    assert lm._next_lambda(20.0, 3.0, 6.0) == pytest.approx(2.0)


def test_overshoot_damps_even_though_the_step_lowered_s():
    """The whole novelty of λ_new: λ rises after a *successful* step.

    Condition (iv) fires when r_u > 1, i.e. the linear prediction promised more
    than the step delivered — the step went too far.  λ_std would only ever cut
    λ here, so the shorter step it needs never happens.
    """
    assert lm._next_lambda(0.0, 5.0, 0.0) > 0.0


# ----------------------------------------------------------------------
# it actually minimises
# ----------------------------------------------------------------------
def test_linear_problem_converges_in_one_step():
    residual, jacobian, ref = _linear_problem()
    out = lm.minimize(residual, jacobian, np.zeros(4),
                      lo=_UNBOUNDED[0], hi=_UNBOUNDED[1])
    assert np.allclose(out.x, ref, atol=1e-10)
    assert out.status > 0


def test_a_start_at_the_minimum_is_converged():
    """Nothing downhill on the first outer iteration is convergence, as on any
    later one (WP-1937; it was ``status = -1``, read as "diverged")."""
    residual, jacobian, ref = _linear_problem()
    out = lm.minimize(residual, jacobian, ref.copy(),
                      lo=_UNBOUNDED[0], hi=_UNBOUNDED[1])
    assert out.status > 0
    assert out.termination in {"exhausted_fp64", "no_descent"}


def test_a_non_finite_start_is_refused_not_converged():
    """With first-iteration "diverged" gone, a nan cost would reject every
    trial and read as convergence; the start is refused instead, as TRF does."""
    def residual(t):
        return np.array([t[0] - 1.0, np.nan])

    def jacobian(t):
        return np.array([[1.0], [0.0]])

    with pytest.raises(ValueError, match="not finite"):
        lm.minimize(residual, jacobian, np.zeros(1),
                    lo=np.full(1, -np.inf), hi=np.full(1, np.inf))


def test_the_budget_is_in_residual_evaluations():
    """``max_nfev`` caps what scipy's ``max_nfev`` caps: residual evaluations,
    the initial one included."""
    residual, jacobian, _ = _rosenbrock()
    calls = []

    def counting(t):
        calls.append(t)
        return residual(t)

    out = lm.minimize(counting, jacobian, np.array([-1.2, 1.0]),
                      lo=np.full(2, -np.inf), hi=np.full(2, np.inf), max_nfev=7)
    assert out.nfev == len(calls) == 7
    assert out.status == 0
    assert out.termination == "max_nfev"


@pytest.mark.parametrize("start", [[-1.2, 1.0], [2.0, 2.0], [0.0, 0.0]])
def test_rosenbrock(start):
    residual, jacobian, ref = _rosenbrock()
    out = lm.minimize(residual, jacobian, np.array(start, dtype=float),
                      lo=np.full(2, -np.inf), hi=np.full(2, np.inf),
                      max_nfev=1600)
    assert np.allclose(out.x, ref, atol=1e-5)


@pytest.mark.parametrize("tol", [1e-2, 1e-4, 1e-6])
def test_a_profile_stop_leaves_about_its_tolerance(tol):
    """``ProfileStop.tol`` is what S may still fall (WP-2017), estimated from the
    undamped step, and a looser one never costs more evaluations."""
    residual, jacobian, _ = _exponential_problem()
    x0 = np.array([1.0, -0.2, 0.0])
    bounds = dict(lo=np.full(3, -np.inf), hi=np.full(3, np.inf))
    run_out = lm.minimize(residual, jacobian, x0, **bounds)
    out = lm.minimize(residual, jacobian, x0, **bounds,
                      profile_stop=lm.ProfileStop(tol=tol))
    assert out.termination == "chi2_fall" and out.status == 1 and out.nfev > 1
    assert 0.0 <= 2.0 * (out.cost - run_out.cost) + 1e-12 <= 2.0 * tol
    assert out.nfev <= run_out.nfev


def test_matches_scipy_trf_on_a_nonlinear_fit():
    """Same minimum as the reference driver, from the same start."""
    residual, jacobian, truth = _exponential_problem()
    x0 = np.array([1.0, -0.3, 0.0])
    lo, hi = np.full(3, -np.inf), np.full(3, np.inf)

    ours = lm.minimize(residual, jacobian, x0.copy(), lo=lo, hi=hi, max_nfev=800)
    theirs = scipy_lsq(residual, x0.copy(), jac=jacobian, method="trf",
                       ftol=1e-12, xtol=1e-12, gtol=1e-12)

    assert ours.cost == pytest.approx(theirs.cost, rel=1e-6)
    assert np.allclose(ours.x, theirs.x, rtol=1e-4, atol=1e-6)
    assert np.allclose(ours.x, truth, rtol=0.05)


def test_returns_jacobian_and_residual_at_the_returned_point():
    """``covariance_estimates`` reads both; a stale one mis-scales every esd."""
    residual, jacobian, _ = _exponential_problem()
    out = lm.minimize(residual, jacobian, np.array([1.0, -0.3, 0.0]),
                      lo=np.full(3, -np.inf), hi=np.full(3, np.inf))
    assert np.allclose(out.fun, residual(out.x))
    assert np.allclose(out.jac, jacobian(out.x))
    assert out.cost == pytest.approx(0.5 * float(out.fun @ out.fun))


# ----------------------------------------------------------------------
# constraints
# ----------------------------------------------------------------------
def test_bounds_are_never_violated():
    residual, jacobian, free = _linear_problem(seed=2)
    lo = np.full(4, -np.inf)
    hi = np.full(4, np.inf)
    # bind the two largest components well inside their free values
    for i in np.argsort(-np.abs(free))[:2]:
        if free[i] > 0:
            hi[i] = 0.5 * free[i]
        else:
            lo[i] = 0.5 * free[i]

    out = lm.minimize(residual, jacobian, np.zeros(4), lo=lo, hi=hi, max_nfev=800)
    assert np.all(out.x >= lo - 1e-12)
    assert np.all(out.x <= hi + 1e-12)
    assert out.n_bound_hits > 0
    # and the constrained optimum is worse than the free one, as it must be
    assert out.cost > 0.5 * float(residual(free) @ residual(free)) - 1e-12


def test_linear_inequality_keeps_every_iterate_feasible():
    """T·θ + c ≥ 0 on a functional of θ — what a box cannot express.

    Constrain θ₀ + θ₁ ≥ 0 on a problem whose unconstrained solution violates
    it, and check the returned point is feasible and sits on the boundary.
    """
    residual, jacobian, free = _linear_problem(seed=4)
    T = np.zeros((1, 4))
    T[0, 0] = T[0, 1] = 1.0
    offset = -(free[0] + free[1]) / 2.0    # the free solution violates it
    cone = lm.LinearInequality(T=T, c=np.array([offset]), label="test")
    assert cone.violated(free)[0]

    out = lm.minimize(residual, jacobian, np.zeros(4),
                      lo=np.full(4, -np.inf), hi=np.full(4, np.inf),
                      inequalities=[cone], max_nfev=1200)

    slack = float((T @ out.x + cone.c)[0])
    assert out.n_truncated > 0
    assert out.truncated_by == {"test": out.n_truncated}
    # the step solves the rows exactly, so the answer is on the surface to
    # rounding, where truncation left it 0.5 % short of each step's crossing
    assert abs(slack) < 1e-12 * (np.abs(T) @ np.abs(out.x) + abs(offset))


def test_a_row_left_on_its_face_by_rounding_is_not_violated():
    """The builders drop a block or row the stage's start violates.  An exact
    step leaves a row on its face to rounding, either side of zero, and a
    strict test handed the next stage no cone: brucite + Stephens left a row
    at −1.5e-11 against a largest σ²(M) of 6.3e6, and the stages after took 19
    of 43 reflections out of the cone (``test_acceptance_stephens``)."""
    rows = lm.LinearInequality(T=np.array([[1.0, -1.0], [1.0, 1.0]]), c=np.zeros(2))
    on_face = np.array([1.0, 1.0 + 4.0 * np.finfo(float).eps])
    assert rows.slack(on_face)[0] < 0.0
    assert not rows.violated(on_face).any()
    assert rows.violated(np.array([1.0, 1.1])).tolist() == [True, False]


def test_a_block_whose_every_row_is_on_its_face_is_not_violated():
    """With every row on its face the largest |slack| is itself a rounding,
    so a test against it alone is strict again.  The Lorentzian width block
    at X = Y = 0 is that block: a stage left them at 4e-22 and −4e-21, and the
    next one was built with no row (WP-2003, X16).  The guards floor their
    scale at 1 in the row's units, and so does this test."""
    th = np.radians(np.linspace(1.5, 10.0, 10))
    rows = lm.LinearInequality(T=np.column_stack([1.0 / np.cos(th), np.tan(th)]),
                               c=np.zeros(th.size))
    on_face = np.array([4e-22, -4e-21])
    assert (rows.slack(on_face) < 0.0).any()
    assert not rows.violated(on_face).any()
    # a genuine violation of a few millidegrees still reads as one
    assert rows.violated(np.array([0.0, -0.0137])).all()


def test_inactive_inequality_changes_nothing():
    residual, jacobian, _ = _exponential_problem()
    x0 = np.array([1.0, -0.3, 0.0])
    lo, hi = np.full(3, -np.inf), np.full(3, np.inf)
    free = lm.minimize(residual, jacobian, x0.copy(), lo=lo, hi=hi, max_nfev=800)

    T = np.zeros((1, 3))
    T[0, 0] = 1.0
    slack = lm.LinearInequality(T=T, c=np.array([1e6]), label="slack")
    constrained = lm.minimize(residual, jacobian, x0.copy(), lo=lo, hi=hi,
                              inequalities=[slack], max_nfev=800)

    assert constrained.n_truncated == 0
    assert np.array_equal(constrained.x, free.x)
    assert (constrained.cost, constrained.nfev) == (free.cost, free.nfev)


def _collinear_pair():
    """Two columns 30 % apart in shape, an exactly linear residual and the
    unconstrained minimum at (1, 1)."""
    x = np.linspace(-1.0, 1.0, 50)
    X = np.column_stack([x, x + 0.3 * x * x])
    y = X @ np.ones(2)
    return (lambda t: X @ t - y), (lambda t: X), X, y


def _truncated_step(A, b, lam, x, lo, hi, inequalities, *, n_rows, scale=None,
                    check=None, box_side=None, box_step=None):
    """The rule before WP-1938 D8, kept here as the counterfactual: the
    box-only step, projected off rows already on their face and shortened to
    99.5 % of the way to the first row it reaches."""
    step, _ = lm._solve_step(A, b, lam, x, lo, hi, n_rows=n_rows, scale=scale)
    for iq in inequalities:
        g0 = iq.slack(x)
        rows = iq.T[g0 <= 1e-9 * max(float(np.max(np.abs(g0))), 1.0)]
        rows = rows[rows @ step < 0.0]
        if len(rows):
            mu = np.linalg.lstsq(rows @ rows.T, rows @ step, rcond=None)[0]
            step = step - rows.T @ mu
    tau = min(iq.max_feasible_fraction(x, step) for iq in inequalities)
    return (0.995 * tau if tau < 1.0 else 1.0) * step, np.zeros(len(x), dtype=np.int8)


def test_the_step_reaches_a_face_where_truncation_stalls(monkeypatch):
    """WP-1938 D8's case in two parameters: the optimum on a row's face.

    The constrained optimum of an exactly linear residual has a closed form,
    θ* = θ_u + (β − aᵀθ_u)/(aᵀA⁻¹a)·A⁻¹a.  The exact step is the model's
    constrained minimiser, so one step lands there.  The truncated step runs
    along the Newton direction towards θ_u and stops at the face.  The next
    one points at θ_u again from almost the same line, so it meets the face
    at almost the same point.

    A change of 1e-15 in the start picks one of two ways of failing, and the
    platform picks too.  The fit stops ``exhausted_fp64`` after 7 evaluations,
    2.1 from θ* with S 70 % above its minimum, as brucite + Stephens stopped
    on the cone.  Or it crawls along the face to the 400-evaluation cap and
    stops 0.83 from θ* with S 11 % above, which Linux CI does from (3, 3).
    Since WP-1334 the crawl stops before the cap, ``slow_descent``, once the
    rest of the budget would buy less than one esd of travel.  The three
    starts below take both ways on macOS arm64, and the test asserts what
    every way shares.
    """
    residual, jacobian, X, y = _collinear_pair()
    a = np.array([np.cos(0.7), np.sin(0.7)])
    beta = float(a @ np.ones(2)) + 0.5       # the free minimum violates aᵀθ ≥ β
    row = lm.LinearInequality(T=a[None, :], c=np.array([-beta]), label="face")
    A = X.T @ X
    free = np.linalg.solve(A, X.T @ y)
    A_inv_a = np.linalg.solve(A, a)
    star = free + (beta - a @ free) / (a @ A_inv_a) * A_inv_a
    s_star = float(residual(star) @ residual(star))
    inf = np.full(2, np.inf)
    x0 = np.array([3.0, 3.0])

    out = lm.minimize(residual, jacobian, x0, lo=-inf, hi=inf, inequalities=[row])
    assert out.status == 1 and out.nfev <= 3
    assert np.allclose(out.x, star, rtol=0.0, atol=1e-12)
    assert 2.0 * out.cost == pytest.approx(s_star, rel=1e-12)
    assert out.n_truncated >= 1

    monkeypatch.setattr(lm, "_solve_constrained_step", _truncated_step)
    for nudge in (0.0, 1e-15, -1e-14):
        start = x0 * np.array([1.0, 1.0 + nudge])
        stalled = lm.minimize(residual, jacobian, start, lo=-inf, hi=inf,
                              inequalities=[row])
        assert stalled.termination in ("exhausted_fp64", "slow_descent", "max_nfev")
        assert np.linalg.norm(stalled.x - star) > 0.5
        assert 2.0 * stalled.cost > 1.05 * s_star


def test_an_interior_row_keeps_the_step_off_a_face_the_residual_has_a_cusp_on():
    """WP-2317: a width going as √(row) has unbounded slope on the row's face.

    The minimum, S 0.4946, sits on the face, approached along it.  With the
    √'s own slope and a plain row, the exact step lands the first iterate on
    the face at the wrong place, where the width's column is zero and the
    model sees no way along: the fit stops ``exhausted_fp64`` 38 % above the
    minimum, the Stephens cone's crawl in two parameters.  The slope read no
    closer to the face than ``least_squares._STRAIN_TANGENT_FLOOR`` of the
    block's largest |σ²| (floored at 1), the package's form, reaches the
    minimum with a plain row and with an interior one.  The floor is what
    this case needs; the interior row is measured on real fits (WP-2317).
    """
    def residual(t):
        s2 = t[0] - t[1]
        width = np.sqrt(s2) if s2 > 0 else 0.0
        return np.array([3.0 * width, np.exp(0.5 * t[0]) - np.exp(0.5),
                         0.3 * (t[1] ** 2 - 4.0), 0.1 * (t[0] + t[1] - 3.0)])

    def jacobian(t, floor):
        J = np.array([[0.0, 0.0], [0.5 * np.exp(0.5 * t[0]), 0.0],
                      [0.0, 0.6 * t[1]], [0.1, 0.1]])
        s2 = max(t[0] - t[1], floor * max(abs(t[0] - t[1]), 1.0))
        if s2 > 0:
            J[0] = 3.0 / (2.0 * np.sqrt(s2)) * np.array([1.0, -1.0])
        return J

    from rietx.optimize.least_squares import _STRAIN_TANGENT_FLOOR

    inf = np.full(2, np.inf)
    out = {}
    arms = ((False, 0.0), (False, _STRAIN_TANGENT_FLOOR), (True, _STRAIN_TANGENT_FLOOR))
    for interior, floor in arms:
        row = lm.LinearInequality(T=np.array([[1.0, -1.0]]), c=np.array([0.0]),
                                  label="cone", interior=interior)
        out[interior, floor] = lm.minimize(residual, lambda t, f=floor: jacobian(t, f),
                                    np.array([3.0, 0.5]), lo=-inf, hi=inf,
                                    inequalities=[row], max_nfev=400)
    assert 2.0 * out[False, 0.0].cost > 1.3 * 0.4946
    for interior in (False, True):
        fit = out[interior, _STRAIN_TANGENT_FLOOR]
        assert 2.0 * fit.cost == pytest.approx(0.494625752167, rel=1e-9)
        # The minimum is on the face, so the landing reads a rounding either
        # side of it: py3.14 on Linux ended at −2.2e-16.  ``violated`` is the
        # solver's own reading of "on the face", not a strict sign.
        assert not row.violated(fit.x).any()


def test_an_interior_row_changes_only_its_own_floor():
    """An interior row changes only its own floor: a plain row's floor is
    ``min(slack, 0)`` bit for bit, and the interior floor sits inside the face."""
    T = np.array([[1.0, 0.0], [0.0, 1.0]])
    plain = lm.LinearInequality(T=T, c=np.zeros(2), label="p")
    inner = lm.LinearInequality(T=T, c=np.zeros(2), label="i", interior=True)
    slack = np.array([2.0, -1e-3])
    assert np.array_equal(plain.floor(slack), np.minimum(slack, 0.0))
    assert inner.floor(slack)[0] == pytest.approx((1.0 - lm.INTERIOR_FRACTION) * 2.0)
    assert inner.floor(slack)[1] == plain.floor(slack)[1]


def test_a_step_that_crosses_no_row_is_the_box_step_bit_for_bit(monkeypatch):
    """WP-1938 D8 changes a step only where a row binds.  Every trial of a fit
    whose rows never bind is the bounded solve's step landed on its bounds,
    to the bit, with no inequality block and with one that never binds."""
    residual, jacobian, free = _linear_problem(seed=2)
    lo, hi = np.full(4, -np.inf), np.full(4, np.inf)
    i = int(np.argmax(np.abs(free)))
    lo[i], hi[i] = (-np.inf, 0.5 * free[i]) if free[i] > 0 else (0.5 * free[i], np.inf)
    far = lm.LinearInequality(T=np.ones((1, 4)), c=np.array([1e6]), label="far")

    def refused(*args, **kwargs):
        raise AssertionError("the constrained solve ran where no row binds")

    monkeypatch.setattr(lm, "_solve_constrained_step", refused)
    real = lm._solve_step
    for blocks in ([], [far]):
        steps, trials = [], []

        def spy(A, b, lam, x, lo_, hi_, **kwargs):
            step, side = real(A, b, lam, x, lo_, hi_, **kwargs)
            landed = np.where(side < 0, lo_, np.where(side > 0, hi_,
                                                      np.clip(x + step, lo_, hi_)))
            steps.append(landed)
            return step, side

        monkeypatch.setattr(lm, "_solve_step", spy)
        out = lm.minimize(residual, jacobian, np.zeros(4), lo=lo, hi=hi,
                          inequalities=blocks, max_nfev=200,
                          on_trial=lambda x, *rest: trials.append(x.copy()))
        assert out.n_bound_hits == 1 and out.n_truncated == 0 and trials
        assert all(np.array_equal(t, s) for t, s in zip(trials, steps))


def test_an_interior_row_that_only_shortens_a_step_is_not_counted_as_holding_it():
    """WP-2317: ``n_truncated`` feeds CONSTRAINT_ACTIVE, which tells a user
    the answer sits on a face.  An interior row whose minimum is inside it,
    0.4 from a start at 1, stops the first step at 0.5 and holds nothing.
    One whose minimum is past the face, at −0.4, lands on it and counts."""
    inf = np.full(1, np.inf)
    out = {}
    for target in (0.4, -0.4):
        row = lm.LinearInequality(T=np.array([[1.0]]), c=np.array([0.0]),
                                  label="cone", interior=True)
        out[target] = lm.minimize(lambda t, a=target: np.array([t[0] - a]),
                                  lambda t: np.array([[1.0]]), np.array([1.0]),
                                  lo=-inf, hi=inf, inequalities=[row], max_nfev=50)
    assert out[0.4].x[0] == pytest.approx(0.4, abs=1e-9)
    assert out[0.4].n_truncated == 0
    assert out[-0.4].x[0] == pytest.approx(0.0, abs=1e-12)
    assert out[-0.4].n_truncated > 0


def _kkt_rows(H, g, step, G, h):
    """Largest breach, relative, of ``min ½sᵀHs − gᵀs`` s.t. ``Gs ≥ h``:
    (most negative row slack, stationarity residual).  The multipliers are
    the non-negative combination of near-active rows closest to the
    gradient."""
    from scipy.optimize import nnls

    scale = np.linalg.norm(G, axis=1) * np.linalg.norm(step) + np.abs(h)
    slack = (G @ step - h) / scale
    near = slack <= 1e-9
    grad = H @ step - g
    _, res = nnls(G[near].T, grad) if near.any() else (None, np.linalg.norm(grad))
    return float(slack.min()), res / np.linalg.norm(g)


def _crossing_problem(seed):
    """A box, twelve rows and a model whose box-only step crosses a row."""
    rng = np.random.default_rng(seed)
    n = 6
    J = rng.standard_normal((80, n)) @ np.diag(10.0 ** rng.uniform(-3, 3, n))
    if seed >= 4:
        J[:, -1] = 2.0 * J[:, 0]
    A = J.T @ J
    d = np.sqrt(np.diag(A))
    b = J.T @ rng.standard_normal(80) * 100.0
    x = rng.standard_normal(n)
    lo = x - np.where(rng.random(n) < 0.5, 0.05 / d, np.inf)
    hi = x + np.where(rng.random(n) < 0.3, 0.05 / d, np.inf)
    T = rng.standard_normal((12, n)) / d
    rows = lm.LinearInequality(T=T, c=-T @ x + rng.uniform(0.0, 0.05, 12))
    lam = 0.0 if seed % 2 == 0 else 1e-3
    box, _ = lm._solve_step(A, b, lam, x, lo, hi, n_rows=80)
    assert rows.crossed(x, box), "the case was meant to bind a row"
    # the problem in the equilibrated variable s = d·Δ, where it is O(1)
    H = A / np.outer(d, d) + lam * np.eye(n)
    eye = np.eye(n)
    has_lo, has_hi = np.isfinite(lo), np.isfinite(hi)
    G = np.vstack([eye[has_lo], -eye[has_hi], T / d])
    h = np.concatenate([((lo - x) * d)[has_lo], -((hi - x) * d)[has_hi],
                        -rows.slack(x)])
    return A, b, lam, x, lo, hi, rows, box, d, H, G, h


@pytest.mark.parametrize("seed", range(6))
def test_the_constrained_step_is_the_exact_minimiser(seed):
    """The step over the box and the rows satisfies the problem's optimality
    conditions to rounding: every row held, and the gradient a non-negative
    combination of the active ones.  Seeds 4 and 5 are rank-deficient at
    λ = 0, where the eigenvalue cut binds."""
    A, b, lam, x, lo, hi, rows, box, d, H, G, h = _crossing_problem(seed)
    step, side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=80)
    worst_row, stationarity = _kkt_rows(H, b / d, step * d, G, h)
    assert worst_row > -1e-11
    if seed < 4:                      # exact only where the model is not flat
        assert stationarity < 1e-8
    # a variable it puts on a bound is reported there, for the exact landing
    for k in np.flatnonzero(side):
        bound = lo[k] if side[k] < 0 else hi[k]
        assert x[k] + step[k] == pytest.approx(bound, rel=1e-12, abs=1e-12 / d[k])
    # and it is never worse for the model than the box step cut to the rows
    tau = rows.max_feasible_fraction(x, box)

    def model(D):
        return 0.5 * D @ (A + lam * np.diag(d * d)) @ D - b @ D

    assert model(step) <= model(tau * box) + 1e-12 * abs(model(tau * box))


def test_a_capped_optimality_check_keeps_the_least_distance_point(monkeypatch):
    """The polish is kept only once an nnls call shows the gradient a
    non-negative combination of its rows, and that call has a cap too.
    Capped, the polish is unverified and the least-distance point is the step,
    where the uncaught RuntimeError ended the whole fit."""
    A, b, lam, x, lo, hi, rows, box, d, H, G, h = _crossing_problem(0)
    real = lm.nnls
    checks = []

    def capped_check(E, f, maxiter=None):
        if maxiter is None:                 # only the optimality check passes none
            checks.append(1)
            raise RuntimeError("Maximum number of iterations reached.")
        return real(E, f, maxiter=maxiter)

    monkeypatch.setattr(lm, "nnls", capped_check)
    step, _ = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=80)
    assert checks == [1]
    worst_row, _ = _kkt_rows(H, b / d, step * d, G, h)
    assert worst_row > -1e-9


def test_the_constrained_step_reads_the_cancel_between_its_stages():
    """WP-2315, a sibling of #1231: on a Stephens fit of 1 655 Pawley columns
    one constrained step took 3.7-4.6 s, and a cancel read only around it
    waited that long.  The trial step hands its ``check`` on, the solve calls
    it between its dense stages, and a check that never fires leaves the step
    bit-identical."""
    A, b, lam, x, lo, hi, rows, box, d, H, G, h = _crossing_problem(0)
    plain = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=80)
    calls = []
    read = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=80,
                                      check=lambda: calls.append(1))
    assert len(calls) >= 3
    assert all(np.array_equal(p, r) for p, r in zip(plain, read))

    class Stop(Exception):
        pass

    def stop():
        raise Stop

    # the box-only step at this size is BVLS, which reads no check, so the
    # raise can come only from inside the constrained solve
    with pytest.raises(Stop):
        lm._trial_step(A, b, lam, x, lo, hi, [rows], n_rows=80, scale=None,
                       check=stop)


def _pawley_crossing_problem(seed, *, as_sparse, lam, pair=None, level=(0.0, 0.05)):
    """A Pawley-shaped step above the BVLS cut whose rows reach four profile
    columns only: 164 overlapping peak columns on a zero floor, about half
    pulled below it, and twelve rows the box-only step crosses.  ``pair``
    puts every second peak that far from the one before it, the nearly
    singular block of a pseudo-symmetric candidate; ``level`` is the range
    the intensities off the floor start in."""
    from scipy import sparse

    rng = np.random.default_rng(seed)
    t = np.linspace(0.0, 1.0, 900)
    n_int, n_prof = 164, 4
    centres = np.sort(rng.uniform(0.02, 0.98, n_int))
    if pair is not None:
        centres[1::2] = centres[0::2] + pair
    peaks = np.exp(-((t[:, None] - centres[None, :]) / 0.006) ** 2)
    peaks[peaks < 1e-12] = 0.0
    prof = np.column_stack([np.cos((k + 1) * np.pi * t) for k in range(n_prof)])
    J = np.column_stack([prof, peaks])
    n = n_prof + n_int
    A = J.T @ J
    b = J.T @ rng.standard_normal(len(t)) * 10.0
    d = np.sqrt(np.diag(A))
    x = np.concatenate([np.zeros(n_prof), np.where(rng.random(n_int) < 0.5, 0.0,
                                                   rng.uniform(*level, n_int))])
    lo = np.concatenate([np.full(n_prof, -np.inf), np.zeros(n_int)])
    hi = np.full(n, np.inf)
    T = np.zeros((12, n))
    T[:, :n_prof] = rng.standard_normal((12, n_prof)) / d[:n_prof]
    rows = lm.LinearInequality(T=T, c=-T @ x + rng.uniform(0.0, 0.002, 12))
    if as_sparse:
        A = sparse.csr_matrix(A)
    box, side = lm._solve_step(A, b, lam, x, lo, hi, n_rows=len(t))
    assert rows.crossed(x, box), "the case was meant to bind a row"
    return A, b, lam, x, lo, hi, rows, side, len(t)


@pytest.mark.parametrize("as_sparse", [False, True])
@pytest.mark.parametrize("seed, lam", [(0, 0.0), (1, 1e-3), (2, 0.1)])
def test_the_block_step_is_the_dense_step_to_rounding(monkeypatch, seed, lam, as_sparse):
    """WP-2315, Angle 3: above the BVLS cut the columns no row reaches are
    eliminated through their free block's factor, and the rows are solved in
    the four columns they reach.  It is the same problem, so the step is the
    dense route's to rounding, with the same variables on their floor.  On
    the user's Stephens fit the captured steps agreed to 1e-13 of the step."""
    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        seed, as_sparse=as_sparse, lam=lam)
    assert len(b) > lm.BVLS_MAX_COLUMNS
    settled = []
    real = lm._block_step

    def spy(*a, **k):
        out = real(*a, **k)             # raises where the passes do not settle
        settled.append(1)
        return out

    monkeypatch.setattr(lm, "_block_step", spy)
    dense, dense_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m)
    assert not settled, "no box side, no block route"
    block, block_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m, box_side=side)
    assert settled
    assert np.count_nonzero(dense_side) > 20, "the floor was meant to bind"
    assert np.array_equal(block_side, dense_side)
    np.testing.assert_allclose(block, dense, rtol=0.0,
                               atol=1e-9 * float(np.max(np.abs(dense))))
    assert float(np.min(rows.slack(x + block))) > -1e-9


@pytest.mark.parametrize("as_sparse", [False, True])
@pytest.mark.parametrize("seed, pair", [(1, 1e-4), (2, 1e-4), (0, 1e-6), (1, 1e-6)])
def test_a_nearly_singular_block_step_is_optimal_and_the_dense_step_to_1e7(seed, pair, as_sparse):
    """At λ = 0 on nearly coincident peaks the re-check's CG stops at its
    tolerance, and it agreed with guesses whose face solution left the box by
    1e2-1e5 or held intensities whose gradient pointed into it.  The block
    route certifies only what is a rounding, so the step meets the model's
    optimality conditions whichever route took it.  The dense route's own
    answer misses them by up to 3e-7 at a separation of 1e-6, the curvature it
    gives a flat direction, so the two steps are compared at that size."""
    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        seed, as_sparse=as_sparse, lam=0.0, pair=pair, level=(0.5, 1.0))
    dense, dense_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m)
    block, block_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m, box_side=side)
    assert np.array_equal(block_side, dense_side)
    np.testing.assert_allclose(block, dense, rtol=0.0,
                               atol=1e-7 * float(np.max(np.abs(dense))))
    assert _intensity_kkt(A, b, block, block_side) < 1e-12
    assert float(np.min(x[4:] + block[4:])) > -1e-9


def _intensity_kkt(A, b, step, side):
    """The largest breach of the optimality conditions over the columns no row
    reaches, in the equilibrated variable: a free one's gradient is zero and
    one held on its zero floor pushes outward."""
    d = np.sqrt(A.diagonal())
    grad, held = ((A @ step - b) / d)[4:], side[4:]
    return max(float(np.max(np.abs(grad[held == 0]))),
               float(np.max(-grad[held < 0], initial=0.0)))


@pytest.mark.parametrize("as_sparse", [False, True])
@pytest.mark.parametrize("seed", [3, 4, 5])
def test_coincident_reflections_do_not_need_the_dense_route(monkeypatch, seed, as_sparse):
    """WP-2315: two reflections at one position make the intensity block
    singular at λ = 0, which is where the shift test solves.  The proximal
    passes take that step, and the dense route, minutes a fit on a large cell,
    does not run.  The model has a line of minimisers there, so the two steps
    may split a pair differently, but the model value and ΔᵀAΔ, the shift
    test's reading, are one number for all of them.  A dense A's reading is
    per parameter, and it agrees too: a flat direction carries no esd, and no
    pass steps along it."""
    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        seed, as_sparse=as_sparse, lam=0.0, pair=0.0, level=(0.5, 1.0))
    dense, _ = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=m)
    solved = []
    real = lm._least_squares_inequalities

    def lsi(H, g, *a, **k):
        solved.append(len(g))
        return real(H, g, *a, **k)

    monkeypatch.setattr(lm, "_least_squares_inequalities", lsi)
    step, step_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                 n_rows=m, box_side=side)
    assert solved and max(solved) == 4, "the dense route ran"
    # the stop: the miss is under bccg._PCG_TOL of the gradient's norm
    scale = float(np.linalg.norm(b / np.sqrt(A.diagonal())))
    assert _intensity_kkt(A, b, step, step_side) < 1e-10 * scale
    assert float(np.min(rows.slack(x + step))) > -1e-9
    assert float(np.min(x[4:] + step[4:])) > -1e-9

    def model(s):
        return 0.5 * float(s @ (A @ s)) - float(b @ s)

    assert model(step) <= model(dense) + 1e-12 * abs(model(dense))
    assert float(step @ (A @ step)) == pytest.approx(float(dense @ (A @ dense)), rel=1e-6)
    shifts = [lm._max_shift_over_esd(A, s, 1.0e3, n_dof=700) for s in (step, dense)]
    assert shifts[0] == pytest.approx(shifts[1], rel=1e-3)


@pytest.mark.parametrize("as_sparse", [False, True])
@pytest.mark.parametrize("pair", [0.0, 1e-6, None])
def test_a_started_constrained_solve_reads_the_same_shift(as_sparse, pair):
    """The start guesses the constrained solve's bounds too, on a sparse A.  A
    guess that holds one of two coincident reflections may split them
    differently, and the shift test's reading must not see it.  A dense A,
    read per parameter, ignores the start."""
    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        3, as_sparse=as_sparse, lam=0.0, pair=pair, level=(0.5, 1.0))
    kw = dict(n_rows=m, scale=None, check=None)
    cold, cold_side, crossed = lm._trial_step(A, b, lam, x, lo, hi, [rows], **kw)
    assert crossed
    start = cold_side.copy()
    start[4::2] = np.where(start[4::2] == 0, -1, start[4::2])
    warm, _, _ = lm._trial_step(A, b, lam, x, lo, hi, [rows], start=start, **kw)
    if not as_sparse:
        assert np.array_equal(warm, cold)
    # sparse at any size the driver reads this way: √(ΔᵀAΔ)
    assert lm._max_shift_over_esd(A, warm, 1.0e3, n_dof=700) == pytest.approx(
        lm._max_shift_over_esd(A, cold, 1.0e3, n_dof=700), rel=1e-6)


@pytest.mark.parametrize("shifts, passes", [
    (tuple(10.0 ** -(k / 2) for k in range(2, 17)), 40), (lm._PROXIMAL_SHIFTS[:6], 40),
    (lm._PROXIMAL_SHIFTS, 200), (lm._PROXIMAL_SHIFTS, 1)])
@pytest.mark.parametrize("pair", [0.0, 1e-6])
def test_the_proximal_schedule_moves_cost_alone(monkeypatch, shifts, passes, pair):
    """The answer is certified on the unshifted model, so another schedule or
    cap (1 leaves the step to the dense route) reaches the same model value,
    ΔᵀAΔ and answer.

    Two coincident reflections (``pair`` 0) are one column twice, so the
    answer is their sum.  A member held on its floor feels its partner's
    gradient, which is zero while the partner is free: held or free there is a
    rounding, and Windows and a Mac nudged by 1e-14 read it both ways.  What
    the data decide is which positions are held whole (gradient 1e-2 and up)
    and each position's sum, compared here in its esd.  Apart by 1e-6 the
    minimiser is one point, and the active set is compared itself."""
    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        3 if pair == 0.0 else 1, as_sparse=True, lam=0.0, pair=pair, level=(0.5, 1.0))

    def solve():
        step, on = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=m,
                                              box_side=side)
        q = float(step @ (A @ step))
        return step, on, 0.5 * q - float(b @ step), q

    step, on, model, q = solve()
    monkeypatch.setattr(lm, "_PROXIMAL_SHIFTS", shifts)
    monkeypatch.setattr(lm, "_PROXIMAL_PASSES", passes)
    other, other_on, other_model, other_q = solve()
    if pair == 0.0:
        whole = (on[4::2] != 0) & (on[5::2] != 0)
        assert np.array_equal((other_on[4::2] != 0) & (other_on[5::2] != 0), whole)
        assert np.count_nonzero(whole) > 5
        # the same problem with one column a position; the data's σ is 10
        one = np.r_[0:4, 4 + 2 * np.flatnonzero(~whole)]
        esd = 10.0 * np.sqrt(np.diag(np.linalg.inv(A.toarray()[np.ix_(one, one)])))
        moved = other - step
        moved[4::2] += moved[5::2]
        assert float(np.max(np.abs(moved[one]) / esd)) < 1e-6
    else:
        assert np.array_equal(other_on, on)
    assert other_model == pytest.approx(model, rel=1e-9)
    assert other_q == pytest.approx(q, rel=1e-6)


@pytest.mark.parametrize("as_sparse", [False, True])
def test_a_zero_column_beside_coincident_reflections(monkeypatch, as_sparse):
    """WP-2412's column of exact zeros meets WP-2315's proximal passes: the
    passes settle, that intensity takes no step from any of them, and the
    undamped box solve still starts from the bounds it was given."""
    from scipy import sparse

    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        3, as_sparse=False, lam=0.0, pair=0.0, level=(0.5, 1.0))
    gone = 4 + 2 * int(np.flatnonzero((x[4::2] > 0.0) & (x[5::2] > 0.0))[0])
    A[gone], A[:, gone], b[gone] = 0.0, 0.0, 0.0
    if as_sparse:
        A = sparse.csr_matrix(A)
    starts, real = [], bccg.projected_cg

    def cg(*a, start=None, **k):
        starts.append(start)
        return real(*a, start=start, **k)

    box, side = lm._solve_step(A, b, lam, x, lo, hi, n_rows=m)
    monkeypatch.setattr(bccg, "projected_cg", cg)
    again, _ = lm._solve_step(A, b, lam, x, lo, hi, n_rows=m, start=side)
    expected = np.delete(side, gone) if as_sparse else None
    assert len(starts) == 1 and np.array_equal(starts[0], expected)
    assert again[gone] == 0.0

    passes, block = [], lm._block_step

    def spy(A, lam, *a, **k):
        passes.append(lam)
        return block(A, lam, *a, **k)

    monkeypatch.setattr(lm, "_block_step", spy)
    solved, lsi = [], lm._least_squares_inequalities
    monkeypatch.setattr(lm, "_least_squares_inequalities",
                        lambda H, *a, **k: solved.append(len(H)) or lsi(H, *a, **k))
    step, on = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=m,
                                          box_side=side)
    assert max(passes) > 0.0 and max(solved) == 4, "the proximal route takes the step"
    assert step[gone] == 0.0 and on[gone] == 0
    dense, _ = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=m)
    assert float(step @ (A @ step)) == pytest.approx(float(dense @ (A @ dense)), rel=1e-6)
    assert float(b @ step) == pytest.approx(float(b @ dense), rel=1e-6)


def test_the_undamped_solve_starts_from_the_last_ones_bounds(monkeypatch):
    """WP-2315: past the first iteration the shift test's undamped solve is
    read and never taken, and it starts from the bounds the last one ended on.
    λ = 0, whose undamped solve is the trial step itself, starts cold, so
    every point the fit visits is bit-identical without the start."""
    from scipy import sparse

    n = lm.BVLS_MAX_COLUMNS + 30
    rng = np.random.default_rng(0)
    t = np.linspace(0.0, 1.0, 1200)
    centres = np.sort(rng.uniform(0.02, 0.98, n - 1))
    truth = np.where(rng.random(n - 1) < 0.4, 0.0, rng.uniform(0.2, 1.0, n - 1))

    def peaks(width):
        return np.exp(-((t[:, None] - centres[None, :]) / width) ** 2)

    y = peaks(0.004) @ truth + 0.02 * rng.standard_normal(len(t))

    def residual(p):
        return peaks(p[0]) @ p[1:] - y

    def jacobian(p):
        G = peaks(p[0])
        u = (t[:, None] - centres[None, :]) ** 2 * 2.0 / p[0] ** 3
        return np.column_stack([(G * u) @ p[1:], G])

    def normal(J, r):
        return sparse.csr_matrix(J.T @ J), -(J.T @ r)

    real = lm._solve_step
    starts = []

    def fit(warm):
        visited = []

        def spy(A, b, lam, *a, start=None, **k):
            if warm:
                starts.append((lam, start is not None))
            return real(A, b, lam, *a, start=start if warm else None, **k)

        monkeypatch.setattr(lm, "_solve_step", spy)
        lo = np.concatenate([[1e-4], np.zeros(n - 1)])
        out = lm.minimize(residual, jacobian, np.concatenate([[0.0045], np.full(n - 1, 0.5)]),
                          lo=lo, hi=np.full(n, np.inf), normal_equations=normal,
                          shift_tol=1e-3,
                          on_trial=lambda x, *rest: visited.append(x.copy()))
        return out, visited

    out, visited = fit(True)
    cold, cold_visited = fit(False)
    assert any(warm for _, warm in starts), "no solve was given a start"
    # an undamped solve followed by another is the step the fit took
    taken = [i for i in range(len(starts) - 1) if starts[i][0] == starts[i + 1][0] == 0.0]
    assert len(taken) >= 2 and not any(starts[i][1] for i in taken)
    assert not any(warm for lam, warm in starts if lam > 0.0)
    assert out.termination == "shift_over_esd" and np.any(out.x[1:] == 0.0)
    assert len(visited) == len(cold_visited)
    assert all(np.array_equal(p, q) for p, q in zip(visited, cold_visited))
    assert out.gauss_newton_shift == pytest.approx(cold.gauss_newton_shift, rel=1e-6)


@pytest.mark.parametrize("as_sparse", [False, True])
@pytest.mark.parametrize("seed, lam, pair", [(1, 1e-3, None), (2, 0.1, None), (4, 0.0, 1e-4)])
def test_a_failed_guess_is_followed_by_its_flipped_signs(monkeypatch, seed, lam, pair,
                                                         as_sparse):
    """WP-2315, 6th session: where a pass fails by more than a rounding, the
    next guess holds each free intensity that left its box on the bound it
    crossed and frees each held one whose gradient points inward (the
    primal-dual active set strategy).  No projected CG runs, and the step
    is the dense route's to rounding.  On the user's Stephens fit the CG
    re-check took 6-29 factorisations a call where the flips take 2-7."""
    from rietx.optimize import bccg

    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        seed, as_sparse=as_sparse, lam=lam, pair=pair,
        level=(0.0, 0.05) if pair is None else (0.5, 1.0))
    dense, dense_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m)
    passes, cg = [], []
    real_lsi, real_cg = lm._least_squares_inequalities, bccg.projected_cg

    def lsi(H, g, *a, **k):
        passes.append(len(g))
        return real_lsi(H, g, *a, **k)

    def counted_cg(*a, **k):
        cg.append(1)
        return real_cg(*a, **k)

    monkeypatch.setattr(lm, "_least_squares_inequalities", lsi)
    monkeypatch.setattr(bccg, "projected_cg", counted_cg)
    block, block_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m, box_side=side)
    assert len(passes) >= 3 and max(passes) == 4, "several block passes, no dense route"
    assert not cg
    assert np.array_equal(block_side, dense_side)
    np.testing.assert_allclose(block, dense, rtol=0.0,
                               atol=1e-9 * float(np.max(np.abs(dense))))


@pytest.mark.parametrize("seed, pair", [(1, 1e-6), (5, 1e-4)])
def test_a_guess_the_recheck_returns_to_is_not_solved_again(monkeypatch, seed, pair):
    """A pass is a function of its guess alone, so a guess the projected CG
    returns to would repeat its passes to the cap.  On these nearly
    coincident pairs at λ = 0 the re-check returns to one, and the proximal
    passes take the step, no problem in the rows' columns solved twice."""
    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        seed, as_sparse=True, lam=0.0, pair=pair, level=(0.5, 1.0))
    dense, dense_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m)
    seen, dense_calls = [], []
    real = lm._least_squares_inequalities

    def lsi(H, g, *a, **k):
        if len(g) == 4:                 # a block pass, not the dense route
            seen.append(np.asarray(H).tobytes() + g.tobytes())
        else:
            dense_calls.append(1)
        return real(H, g, *a, **k)

    monkeypatch.setattr(lm, "_least_squares_inequalities", lsi)
    block, block_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m, box_side=side)
    assert seen and len(seen) == len(set(seen)), "a guess was solved twice"
    assert not dense_calls
    assert np.array_equal(block_side, dense_side)
    assert _intensity_kkt(A, b, block, block_side) < 1e-12
    np.testing.assert_allclose(block, dense, rtol=0.0,
                               atol=1e-7 * float(np.max(np.abs(dense))))


@pytest.mark.parametrize("as_sparse", [False, True])
def test_a_zero_column_leaves_the_block_step_its_factor(monkeypatch, as_sparse):
    """WP-2412: an intensity whose column is exactly zero made the free block
    singular at λ = 0, so every such step fell to the dense route.  It is in
    neither block now, the block route settles, and both routes leave that
    intensity exactly where it is."""
    from scipy import sparse

    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        0, as_sparse=False, lam=0.0)
    gone = 4 + int(np.flatnonzero(x[4:] > 0.0)[0])
    A[gone], A[:, gone], b[gone] = 0.0, 0.0, 0.0
    if as_sparse:
        A = sparse.csr_matrix(A)
    box, side = lm._solve_step(A, b, lam, x, lo, hi, n_rows=m)
    assert box[gone] == 0.0 and rows.crossed(x, box)
    dense, dense_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=m)
    real, settled = lm._block_step, []

    def spy(*a, **k):
        out = real(*a, **k)
        settled.append(1)
        return out

    monkeypatch.setattr(lm, "_block_step", spy)
    block, block_side = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows],
                                                   n_rows=m, box_side=side)
    assert settled
    assert dense[gone] == 0.0 and block[gone] == 0.0
    assert np.array_equal(block_side, dense_side)
    np.testing.assert_allclose(block, dense, rtol=0.0,
                               atol=1e-9 * float(np.max(np.abs(dense))))


def test_an_unsettled_block_step_is_the_dense_step_bit_for_bit(monkeypatch):
    """The dense route stays the fallback, so the step's exactness never
    rests on the block route alone: with no pass allowed, the step is the
    dense route's, bit for bit."""
    A, b, lam, x, lo, hi, rows, side, m = _pawley_crossing_problem(
        0, as_sparse=True, lam=1e-3)
    dense = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=m)
    monkeypatch.setattr(lm, "_BLOCK_PASSES", 0)
    unsettled = lm._solve_constrained_step(A, b, lam, x, lo, hi, [rows], n_rows=m,
                                           box_side=side)
    assert all(np.array_equal(p, q) for p, q in zip(dense, unsettled))


def test_a_failed_constrained_solve_falls_back_to_the_first_row(monkeypatch):
    """nnls can stop at its iteration cap.  The step is then the box-only
    step shortened to the first row it reaches, and the fit stays feasible."""
    residual, jacobian, X, y = _collinear_pair()
    a = np.array([np.cos(0.7), np.sin(0.7)])
    row = lm.LinearInequality(T=a[None, :], c=np.array([-(a @ np.ones(2) + 0.5)]))

    def capped(*args, **kwargs):
        raise RuntimeError("Maximum number of iterations reached.")

    monkeypatch.setattr(lm, "nnls", capped)
    inf = np.full(2, np.inf)
    out = lm.minimize(residual, jacobian, np.array([3.0, 3.0]), lo=-inf, hi=inf,
                      inequalities=[row])
    assert out.n_truncated >= 1
    assert float(row.slack(out.x)[0]) >= 0.0


def test_empty_parameter_vector():
    def residual(theta):
        return np.array([1.0, 2.0])

    def jacobian(theta):
        return np.zeros((2, 0))

    out = lm.minimize(residual, jacobian, np.zeros(0),
                      lo=np.zeros(0), hi=np.zeros(0))
    assert out.x.shape == (0,)
    assert out.cost == pytest.approx(2.5)


def test_residual_must_be_fp64():
    """Invariant 2 at the driver boundary: a reduced-precision residual raises."""
    def residual(theta):
        return np.zeros(3, dtype=np.float32)

    def jacobian(theta):
        return np.zeros((3, 2))

    with pytest.raises(TypeError, match="fp64"):
        lm.minimize(residual, jacobian, np.zeros(2),
                    lo=np.full(2, -np.inf), hi=np.full(2, np.inf))


def test_callback_sees_every_accepted_point():
    seen = []
    residual, jacobian, _ = _exponential_problem()
    lm.minimize(residual, jacobian, np.array([1.0, -0.3, 0.0]),
                lo=np.full(3, -np.inf), hi=np.full(3, np.inf),
                callback=lambda x, cost: seen.append(cost))
    assert len(seen) >= 2
    assert seen == sorted(seen, reverse=True)   # accepted steps only ⇒ monotone


# ----------------------------------------------------------------------
# the bounded step (WP-1937): exact, and on its bound rather than near it
# ----------------------------------------------------------------------
def _kkt_violation(A, b, step, lo, hi):
    """Largest breach of the bounded quadratic's optimality conditions.

    The model is ½ΔᵀAΔ − bᵀΔ, so its gradient is g = AΔ − b: zero on a free
    variable, ≥ 0 on one held at its lower bound, ≤ 0 at its upper.
    """
    g = A @ step - b
    at_lo = np.isclose(step, lo, rtol=0.0, atol=1e-12)
    at_hi = np.isclose(step, hi, rtol=0.0, atol=1e-12)
    free = ~(at_lo | at_hi)
    return max(np.max(np.abs(g[free]), initial=0.0),
               np.max(-g[at_lo], initial=0.0),
               np.max(g[at_hi], initial=0.0))


@pytest.mark.parametrize("seed", range(5))
def test_step_is_the_exact_minimiser_of_the_bounded_model(seed):
    """The step satisfies the bounded quadratic's KKT conditions to round-off,
    where BCCG stopped once ‖AΔ − b‖² had fallen 10⁴-fold."""
    rng = np.random.default_rng(seed)
    J = rng.standard_normal((60, 6)) @ np.diag([1e3, 1.0, 1.0, 1e-2, 5.0, 1.0])
    A = J.T @ J
    b = rng.standard_normal(6) * np.sqrt(np.diag(A))
    x = np.zeros(6)
    lo = np.array([-np.inf, -0.1, 0.0, -np.inf, -1e-3, 0.0])
    hi = np.array([np.inf, 0.1, np.inf, 1e-3, np.inf, 0.0 + 1e-9])
    step, side = lm._solve_step(A, b, 0.0, x, lo, hi, n_rows=60)
    assert np.all(step >= lo - 1e-15) and np.all(step <= hi + 1e-15)
    scale = np.max(np.abs(b))
    assert _kkt_violation(A, b, step, lo, hi) < 1e-9 * scale
    assert np.any(side != 0), "the case was meant to bind at least one bound"


def test_a_rank_deficient_system_gets_a_finite_minimum_norm_step():
    """Two identical columns: A is singular at λ = 0, and the cut discards the
    null direction rather than stepping along it without limit."""
    rng = np.random.default_rng(7)
    J = rng.standard_normal((40, 3))
    J = np.column_stack([J, J[:, 0]])
    A, b = J.T @ J, J.T @ rng.standard_normal(40)
    inf = np.full(4, np.inf)
    step, _ = lm._solve_step(A, b, 0.0, np.zeros(4), -inf, inf, n_rows=40)
    assert np.all(np.isfinite(step))
    assert step[0] == pytest.approx(step[3], rel=1e-9)
    assert np.allclose(A @ step, b, atol=1e-9 * np.max(np.abs(b)))


def _zero_column_beside_a_near_degeneracy(seed, ratio=4e-12):
    """Eight columns: 3 and 4 nearly equal, their difference an eigenvalue of
    about ``ratio``/2 of the largest, and column 2 exactly zero on a box of
    [0, 0.3]."""
    rng = np.random.default_rng(seed)
    n, m = 8, 3000
    J = rng.standard_normal((m, n))
    J[:, 4] = J[:, 3] + np.sqrt(ratio) * rng.standard_normal(m)
    J[:, 2] = 0.0
    x = np.full(n, 0.05)
    lo, hi = np.full(n, -np.inf), np.full(n, np.inf)
    lo[2], hi[2] = 0.0, 0.3
    return J.T @ J, J.T @ rng.standard_normal(m) * 30.0, x, lo, hi, m


@pytest.mark.parametrize("scale_seen", [False, True])
@pytest.mark.parametrize("lam", [0.0, 1e-13, 0.1])
@pytest.mark.parametrize("seed", range(3))
def test_a_column_of_exact_zeros_takes_no_step(seed, lam, scale_seen):
    """WP-2412: the residual does not depend on parameter 2, and the step
    along it is exactly zero, as MINPACK's is.  The eigenvector of the nearly
    degenerate pair, solved with the zero column in, carried a rounding of
    parameter 2, and the pair's long step then put it on its bound: by 0.25
    on 60 of 60 seeds at λ = 0 (Windows x86-64).  The column may
    still carry the scale it had earlier in the stage.  The other seven
    parameters get the step they get without it."""
    A, b, x, lo, hi, m = _zero_column_beside_a_near_degeneracy(seed)
    scale = np.sqrt(np.diag(A))
    if scale_seen:
        scale[2] = 50.0
    step, side = lm._solve_step(A, b, lam, x, lo, hi, n_rows=m, scale=scale)
    assert step[2] == 0.0 and side[2] == 0
    live = np.delete(np.arange(8), 2)
    alone, _ = lm._solve_step(A[np.ix_(live, live)], b[live], lam, x[live], lo[live],
                              hi[live], n_rows=m, scale=scale[live])
    assert np.array_equal(step[live], alone)


def test_a_zero_column_moves_only_as_far_as_a_row_it_shares_asks():
    """WP-2412: a row makes a parameter matter that the residual does not.
    Parameters 0 (live) and 1 (zero column) share θ₀ + θ₁ ≥ 0, and the data
    pull θ₀ to −1.  Held, θ₁ would stop θ₀ at 0 and the fit there.  So it moves
    by the 1 the row asks, and no further, while parameter 2, a zero column no
    row reaches, stays exactly where it is."""
    A, b = np.diag([4.0, 0.0, 0.0]), np.array([-4.0, 0.0, 0.0])
    x = np.array([0.0, 0.0, 0.7])
    inf = np.full(3, np.inf)
    row = lm.LinearInequality(T=np.array([[1.0, 1.0, 0.0]]), c=np.zeros(1), label="sum")
    step, _, crossed = lm._trial_step(A, b, 0.0, x, -inf, inf, [row], n_rows=100,
                                      scale=None, check=None)
    assert crossed == ["sum"]
    assert step[:2] == pytest.approx([-1.0, 1.0], abs=1e-7)
    assert step[2] == 0.0
    # its own bound still holds it, and then the row stops the live one
    hi = np.array([np.inf, 0.25, np.inf])
    step, side, _ = lm._trial_step(A, b, 0.0, x, -inf, hi, [row], n_rows=100,
                                   scale=None, check=None)
    assert step == pytest.approx([-0.25, 0.25, 0.0], abs=1e-12) and side[1] == 1


@pytest.mark.parametrize("seed", range(3))
def test_a_zero_column_no_row_reaches_takes_no_constrained_step(seed):
    """WP-2412: the same nearly degenerate pair under a row the step crosses.
    The constrained step moves the zero column exactly nowhere, and holds the
    row."""
    A, b, x, lo, hi, m = _zero_column_beside_a_near_degeneracy(seed)
    box, _ = lm._solve_step(A, b, 0.0, x, lo, hi, n_rows=m)
    T = np.zeros((1, 8))
    T[0, [0, 3]] = -np.sign(box[[0, 3]])
    row = lm.LinearInequality(T=T, c=-T @ x + 1e-3 * abs(box[0]))
    assert row.crossed(x, box)
    step, side = lm._solve_constrained_step(A, b, 0.0, x, lo, hi, [row], n_rows=m,
                                            box_step=box)
    assert step[2] == 0.0 and side[2] == 0
    assert np.any(step != 0.0) and not row.crossed(x, step)


def test_a_held_curvature_keeps_a_zero_column_live():
    """WP-2412: a curvature measured this stage is the column's diagonal, so
    the column is not taken out where it is exactly zero, and the would-be
    stop's re-check still reads it.  With no gradient its step is zero too."""
    A = np.diag([4.0, 0.0])
    assert lm._zero_columns(A).tolist() == [False, True]
    held = lm._with_diagonal(A.copy(), np.array([4.0, 5.0]))
    assert not lm._zero_columns(held).any()
    inf = np.full(2, np.inf)
    step, _ = lm._solve_step(held, np.array([1.0, 0.0]), 0.0, np.zeros(2), -inf, inf,
                             n_rows=50)
    assert step == pytest.approx([0.25, 0.0], abs=1e-15)


def test_widths_pressed_on_zero_together_reach_the_bound_exactly():
    """Several non-negative terms whose free optimum is negative, coupled
    through near-collinear columns — WP-1929's QARR shape in miniature.  The
    driver lands each on 0.0 exactly, and the residual's descent direction
    points out of the box there."""
    rng = np.random.default_rng(11)
    x_axis = np.linspace(-3.0, 3.0, 200)
    basis = np.column_stack([np.exp(-(x_axis / w) ** 2) for w in (1.0, 1.05, 1.1, 1.15)])
    basis = np.column_stack([basis, np.ones_like(x_axis)])
    truth = np.array([0.0, 0.0, 0.0, 0.0, 1.0])
    y = basis @ truth - 0.05 * basis[:, 1] + 0.001 * rng.standard_normal(len(x_axis))
    # floors at awkward values, so that x + (lo − x) computed through the
    # step's scaling need not round back to lo
    floor = np.array([0.1, 1.0 / 3.0, 0.7, 2.0 / 7.0])

    def residual(t):
        return basis @ np.concatenate([t[:4] - floor, t[4:]]) - y

    def jacobian(t):
        return basis

    lo = np.concatenate([floor, [-np.inf]])
    hi = np.full(5, np.inf)
    out = lm.minimize(residual, jacobian, np.array([0.9, 0.9, 0.9, 0.9, 0.5]),
                      lo=lo, hi=hi, max_nfev=200)
    assert out.status > 0
    pinned = out.x[:4] == floor
    assert pinned.sum() >= 2
    grad = basis.T @ residual(out.x)       # ½∇S
    assert np.all(grad[:4][pinned] > 0.0)  # S would fall only below the bound
    # and nothing is left a rounding error above its floor
    assert np.all(pinned | (out.x[:4] - floor > 1e-9))
    # the active set is exactly the pinned floors
    assert out.active_mask.tolist() == [-1 if p else 0 for p in pinned] + [0]


def test_a_block_above_the_bvls_cut_takes_the_projected_cg_step(monkeypatch):
    """A Pawley-sized system is solved by projected CG inside the same box
    (WP-1953); BVLS's cost grows as n³ per active-set change
    (``BVLS_MAX_COLUMNS``).  On a well-conditioned system the two agree, and
    the variables the CG puts on a bound are reported, so the driver lands
    them exactly as it does BVLS's."""
    from rietx.optimize import bccg

    n = lm.BVLS_MAX_COLUMNS + 1
    rng = np.random.default_rng(5)
    J = rng.standard_normal((3 * n, n))
    A, b = J.T @ J, J.T @ rng.standard_normal(3 * n)
    lo, hi = np.zeros(n), np.full(n, np.inf)
    calls = []
    real = bccg.projected_cg
    monkeypatch.setattr(bccg, "projected_cg",
                        lambda *a, **k: calls.append(1) or real(*a, **k))
    step, side = lm._solve_step(A, b, 0.0, np.zeros(n), lo, hi, n_rows=3 * n)
    assert calls and side.any() and np.all(step[side < 0] == 0.0)
    assert np.all(step >= 0.0)
    monkeypatch.setattr(lm, "BVLS_MAX_COLUMNS", n)
    calls.clear()
    exact, exact_side = lm._solve_step(A, b, 0.0, np.zeros(n), lo, hi, n_rows=3 * n)
    assert not calls
    np.testing.assert_allclose(step, exact, atol=1e-9 * float(np.max(np.abs(exact))))
    assert np.array_equal(side, exact_side)


def _bounded_linear_fit(n: int, seed: int):
    """A linear fit above the BVLS cut whose floor binds on some columns."""
    rng = np.random.default_rng(seed)
    J = rng.standard_normal((3 * n, n))
    y = J @ rng.uniform(-0.5, 1.0, n)
    return (lambda x: J @ x - y), (lambda x: J), np.zeros(n), np.full(n, np.inf)


def test_a_bounded_step_reads_the_cancel_and_changes_nothing_while_unset():
    """WP-2063, issue #1231: one LM step on a Pawley block refactorised 1099
    times in 27 s, so a cancel read only between residual evaluations landed
    20 s past a deadline.  The token is also read inside the step's projected
    CG.  Set, it abandons the stage from there, before any trial residual;
    unset, the fit is bit-identical to one with no token."""
    from rietx.optimize.cancel import CancelToken, RefinementCancelled
    from rietx.optimize.least_squares import _lm_outcome

    n = lm.BVLS_MAX_COLUMNS + 8
    residual, jacobian, lo, hi = _bounded_linear_fit(n, seed=11)
    x0 = np.full(n, 0.5)
    calls = {"n": 0}

    def counted(x):
        calls["n"] += 1
        return residual(x)

    kw = dict(max_nfev=400, ftol=1e-9, inequalities=None, events=None,
              stage="s")
    token = CancelToken()
    token.cancel()
    with pytest.raises(RefinementCancelled):
        _lm_outcome(counted, jacobian, x0, lo, hi, cancel=token, **kw)
    assert calls["n"] == 1, "only the starting residual ran"
    plain = _lm_outcome(residual, jacobian, x0, lo, hi, **kw)
    unset = _lm_outcome(residual, jacobian, x0, lo, hi, cancel=CancelToken(),
                        **kw)
    assert plain.status > 0 and np.array_equal(plain.x, unset.x)


def test_a_sparse_normal_matrix_reaches_the_dense_answer():
    """WP-2011: ``normal_equations`` may hand the driver a sparse A above the
    BVLS cut, as a Pawley stage does, and the step is then the preconditioned
    projected CG's.  On a banded, mildly nonlinear fit with a floor that
    binds, both builds converge to the same point."""
    from scipy import sparse

    n = lm.BVLS_MAX_COLUMNS + 72
    rng = np.random.default_rng(8)
    m = 4 * n + 20
    rows = np.concatenate([np.arange(4 * j, 4 * j + 20) for j in range(n)])
    cols = np.repeat(np.arange(n), 20)
    B = sparse.csc_matrix((rng.uniform(0.2, 1.0, len(rows)), (rows, cols)),
                          shape=(m, n)).toarray()
    y = B @ rng.uniform(-0.5, 1.0, n) + 0.05 * rng.standard_normal(m)

    def residual(x):
        return y - B @ x - 0.1 * np.sin(B @ x)

    def jacobian(x):
        return -(B * (1.0 + 0.1 * np.cos(B @ x))[:, None])

    def sparse_normal(J, r):
        Js = sparse.csc_matrix(J)
        return (Js.T @ Js).tocsr(), -(Js.T @ r)

    lo, hi = np.zeros(n), np.full(n, np.inf)
    x0 = np.full(n, 0.5)
    dense = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi)
    out = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi,
                      normal_equations=sparse_normal)
    assert dense.status > 0 and out.status > 0
    assert np.count_nonzero(out.active_mask) > n // 10
    np.testing.assert_allclose(out.x, dense.x, rtol=0.0,
                               atol=1e-8 * float(np.max(np.abs(dense.x))))
    assert out.cost == pytest.approx(dense.cost, rel=1e-10)


def test_a_sparse_normal_matrix_takes_every_dense_operation():
    """The curvature the driver holds rewrites A's diagonal, and a sparse A
    at or under the cut is solved by BVLS on its dense copy, bit for bit."""
    from scipy import sparse

    rng = np.random.default_rng(2)
    J = rng.standard_normal((30, 10))
    A, b = J.T @ J, J.T @ rng.standard_normal(30)
    A[0, 9] = A[9, 0] = 0.0
    values = np.diag(A) + rng.uniform(0.0, 1.0, 10)
    As = sparse.csr_matrix(A)
    np.testing.assert_array_equal(lm._with_diagonal(As, values).toarray(),
                                  lm._with_diagonal(A.copy(), values))
    # a curvature far above the diagonal it replaces: a + (v − a) misses v by
    # an ulp on ~0.4 % of such entries, so the write must not take that route
    a = rng.uniform(1.0, 2.0, 4000)
    v = a * rng.uniform(3.0, 1000.0, 4000)
    np.testing.assert_array_equal(
        lm._with_diagonal(sparse.diags(a).tocsr(), v).diagonal(), v)
    lo, hi = np.full(10, -0.1), np.full(10, 0.1)
    dense = lm._solve_step(A, b, 0.3, np.zeros(10), lo, hi, n_rows=30)
    out = lm._solve_step(As, b, 0.3, np.zeros(10), lo, hi, n_rows=30)
    np.testing.assert_array_equal(out[0], dense[0])
    np.testing.assert_array_equal(out[1], dense[1])


def _vanishing_column():
    """φ enters only as φ²·bump against data carrying the opposite bump, so
    φ = 0 is the minimum, its column 2φ·bump vanishes there, and χ² keeps a
    curvature Gauss-Newton cannot see: a moment angle at a direction the
    symmetry fixes, or FCJ's H/L beside zero on ``test_e8``."""
    t = np.linspace(0.0, 3.0, 60)
    bump = np.exp(-0.5 * ((t - 1.5) / 0.2) ** 2)
    y = 2.0 * np.exp(-0.7 * t) + 0.4 * bump

    def residual(th):
        return y - th[0] * np.exp(-th[1] * t) + 0.5 * th[2] ** 2 * bump

    def jacobian(th):
        e = np.exp(-th[1] * t)
        return np.stack([-e, th[0] * t * e, th[2] * bump], axis=1)

    return residual, jacobian


def test_a_column_that_vanishes_at_its_minimum_keeps_its_scale(monkeypatch):
    """WP-1953: each column is scaled by the largest norm it has had this
    stage (Moré 1978).  Re-scaled to unit norm at every iteration instead,
    φ's shrinking column took the largest step, λ climbed to 1.7e10 to hold
    it, and three tiny decreases ended the run on ``ftol_runs`` at χ² 1.891
    with a and k far from their answer.  Held, it converges to the minimum
    with φ at 0, χ² 0.744854 (scipy's TRF on a and k alone agrees)."""
    residual, jacobian = _vanishing_column()
    x0 = np.array([1.0, 0.2, 0.8])
    free = np.full(3, -np.inf), np.full(3, np.inf)
    held = lm.minimize(residual, jacobian, x0, lo=free[0], hi=free[1])
    assert held.termination == "ftol_runs" and held.lambda_final < 1.0
    assert 2.0 * held.cost == pytest.approx(0.7448542326231441, rel=1e-8)
    assert abs(held.x[2]) < 1e-4

    # the crawl itself, with the curvature measurement off as well: it would
    # catch this crawl too, by the other route
    real = lm._solve_step
    monkeypatch.setattr(lm, "_solve_step", lambda *a, scale=None, **k: real(*a, **k))
    monkeypatch.setattr(lm, "_CURVATURE_GATE", np.inf)
    fresh = lm.minimize(residual, jacobian, x0, lo=free[0], hi=free[1])
    assert fresh.termination == "ftol_runs" and fresh.lambda_final > 1e8
    assert 2.0 * fresh.cost > 2.0 * held.cost * 2.0


@pytest.mark.parametrize("phi0", [3e-8, 0.0])
def test_a_column_small_from_the_first_iteration_has_its_curvature_measured(
        monkeypatch, phi0):
    """WP-1953: φ starts a hair from its minimum, so its column is tiny from
    the first iteration and the held scale has no larger norm to keep.
    Gauss-Newton's curvature for φ is ‖φ·bump‖², while ½∂²S/∂φ² adds
    r·bump, which does not vanish with φ.  So the model's step along φ is
    long, and λ climbs.  Measured, the curvature takes the diagonal and the
    run converges in ten evaluations.  Unmeasured, λ climbs past 1e10 and the
    run stops short of the minimum 0.744854.  From φ = 3e-8 it stops where it
    started, χ² 9.571 with a and k unmoved.  From φ = 0 the column is exactly
    zero, so φ takes no step (WP-2412) and the run reaches the minimum with
    nothing measured.  Before, rounding moved φ, λ climbed past 1e10 there
    too, and the crawl stopped at χ² 0.746097 on macOS arm64 and 0.744872 on
    Linux x86-64 (#923's run 38322068261)."""
    residual, jacobian = _vanishing_column()
    x0 = np.array([1.0, 0.2, phi0])
    free = np.full(3, -np.inf), np.full(3, np.inf)
    out = lm.minimize(residual, jacobian, x0, lo=free[0], hi=free[1])
    assert 2.0 * out.cost == pytest.approx(0.7448542326231441, rel=1e-8)
    assert out.nfev <= 12 and abs(out.x[2]) < 1e-6

    monkeypatch.setattr(lm, "_CURVATURE_GATE", np.inf)
    blind = lm.minimize(residual, jacobian, x0, lo=free[0], hi=free[1])
    if phi0:
        assert blind.lambda_final > 1e10
        assert 2.0 * blind.cost > 2.0 * out.cost + 1e-3
    else:
        assert blind.x[2] == 0.0 and blind.lambda_final < 1.0
        assert blind.cost == pytest.approx(out.cost, rel=1e-12)


def test_a_run_that_never_crawls_never_measures_a_curvature(monkeypatch):
    """From φ = 0.8 λ never reaches the gate, so the run is bit-identical with
    the measurement switched off: it costs an ordinary fit nothing."""
    residual, jacobian = _vanishing_column()
    x0 = np.array([1.0, 0.2, 0.8])
    free = np.full(3, -np.inf), np.full(3, np.inf)
    on = lm.minimize(residual, jacobian, x0, lo=free[0], hi=free[1])
    monkeypatch.setattr(lm, "_CURVATURE_GATE", np.inf)
    off = lm.minimize(residual, jacobian, x0, lo=free[0], hi=free[1])
    assert on.nfev == off.nfev
    np.testing.assert_array_equal(on.x, off.x)


def test_the_measured_curvature_is_the_gauss_newton_one_on_a_linear_column():
    """½∂²S/∂θ² of a residual linear in θ is ‖J‖² exactly, and the
    measurement reads it to the difference's rounding."""
    t = np.linspace(0.0, 1.0, 50)
    col = np.exp(-t)

    def residual(th):
        return 3.0 - th[0] * col

    x = np.array([2.0])
    s = float(residual(x) @ residual(x))
    inf = np.full(1, np.inf)
    c = lm._measured_curvature(residual, x, s, 0, -inf, inf)
    assert c == pytest.approx(float(col @ col), rel=1e-6)


def test_a_coordinate_on_a_rows_face_is_measured_one_sided_into_the_feasible_side():
    """WP-1955 task 10: a row of ``inequalities`` is a bound on a combination,
    so at its face the measurement turns one-sided as at a box bound, on the
    side whose two points cross no row.  Before, a central difference that
    crossed a row returned nothing.  Rows pinning both sides leave the
    coordinate unmeasured, and a point the central difference measures reads
    as before."""
    interior = False
    t = np.linspace(0.0, 1.0, 50)
    col = np.exp(-t)

    def residual(th):
        return 3.0 - th[0] * col

    x = np.array([2.0])
    s = float(residual(x) @ residual(x))
    inf = np.full(1, np.inf)
    h = lm._CURVATURE_STEP * 2.0

    def row(sign, at):            # sign·θ ≥ sign·at
        return lm.LinearInequality(T=np.array([[float(sign)]]),
                                   c=np.array([-sign * at]), interior=interior)

    for rows in ([row(1, 2.0)],                    # θ ≥ 2, on its face
                 [row(-1, 2.0)],                   # θ ≤ 2
                 [row(-1, 2.0 + 1e-6)],            # θ ≤ 2 + 1e-6, within h
                 [row(1, 2.0 - 0.5 * h)]):         # θ ≥ 2 − h/2, within h
        c = lm._measured_curvature(residual, x, s, 0, -inf, inf, rows)
        assert c == pytest.approx(float(col @ col), rel=1e-6), rows
    # rows on both sides closer than two steps: no stencil fits
    assert lm._measured_curvature(residual, x, s, 0, -inf, inf,
                                  [row(1, 2.0), row(-1, 2.0 + 1.5 * h)]) is None
    # a row and a box bound on opposite sides: the same
    assert lm._measured_curvature(residual, x, s, 0, x, inf,
                                  [row(-1, 2.0 + 1.5 * h)]) is None
    # a row far from the point changes nothing: the central difference, bit
    # for bit
    far = lm._measured_curvature(residual, x, s, 0, -inf, inf, [row(1, -5.0)])
    assert far == lm._measured_curvature(residual, x, s, 0, -inf, inf)


def test_an_interior_rows_face_is_not_measured():
    """WP-1955 task 10: an ``interior`` row's face is a √ kink (the Stephens
    cone, Λ = √σ²), where the curvature goes as distance^(−3/2).  On
    (0.3 − √φ)·e^(−t) at φ = 0 the one-sided reading is 1.3e6, against 10.3
    for ‖e^(−t)‖², and held for the stage it would over-damp φ wherever the
    fit takes it.  So a central stencil an interior row refuses returns
    nothing, as before task 10; the same row without the flag is read."""
    t = np.linspace(0.0, 3.0, 60)
    e = np.exp(-t)

    def residual(th):
        return (0.3 - np.sqrt(max(th[0], 0.0))) * e

    x = np.array([0.0])
    s = float(residual(x) @ residual(x))
    inf = np.full(1, np.inf)
    T, c = np.array([[1.0]]), np.zeros(1)
    cone = lm.LinearInequality(T=T, c=c, interior=True)
    assert lm._measured_curvature(residual, x, s, 0, -inf, inf, [cone]) is None
    smooth = lm.LinearInequality(T=T, c=c)
    read = lm._measured_curvature(residual, x, s, 0, -inf, inf, [smooth])
    assert read > 1e4 * float(e @ e)


def test_a_coordinate_on_its_bound_is_measured_one_sided_into_the_box():
    """WP-1955, #1991: where the central difference would leave the box, the
    curvature is read from the two points inside it, forward from a lower
    bound and backward from an upper one.  S is quadratic in θ here, so the
    one-sided difference is exact too, and reads ‖J‖² to its rounding.  A
    box narrower than the two steps, or a row the far point crosses, leaves
    the coordinate unmeasured."""
    t = np.linspace(0.0, 1.0, 50)
    col = np.exp(-t)

    def residual(th):
        return 3.0 - th[0] * col

    x = np.array([2.0])
    s = float(residual(x) @ residual(x))
    inf = np.full(1, np.inf)
    h = lm._CURVATURE_STEP * 2.0
    for lo, hi in ((x, inf),                       # on the floor
                   (x - 0.5 * h, inf),             # within h of it
                   (-inf, x),                      # on the ceiling
                   (-inf, x + 0.5 * h)):           # within h of it
        c = lm._measured_curvature(residual, x, s, 0, lo, hi)
        assert c == pytest.approx(float(col @ col), rel=1e-6), (lo, hi)
    # a box too narrow for either side's two steps
    assert lm._measured_curvature(residual, x, s, 0, x - 0.5 * h, x + 1.5 * h) is None
    # θ ≤ 2 + 1.5h: the forward difference's near point is feasible, its far
    # point is not
    row = lm.LinearInequality(T=np.array([[-1.0]]), c=np.array([2.0 + 1.5 * h]))
    assert lm._measured_curvature(residual, x, s, 0, x, inf, [row]) is None


def test_a_held_curvature_on_its_bound_is_rechecked_one_sided_at_a_stop():
    """WP-1955: the would-be stop's re-check shares the measurement, so a
    held curvature whose coordinate now sits on its bound is read one-sided,
    and dropped where it has turned negative.  S = (2 − θ²)² has ½S'' = −4
    near θ = 0; before #1991 the re-check returned nothing on the bound and
    the held curvature stood."""
    def residual(th):
        return np.array([2.0 - th[0] ** 2])

    x = np.array([0.0])
    s = float(residual(x) @ residual(x))
    lo, hi = np.zeros(1), np.full(1, np.inf)
    assert lm._measured_curvature(residual, x, s, 0, lo, hi) < 0.0
    assert lm._turned_curvatures(np.array([5.0]), residual, x, s, lo, hi, []) == [0]


def _vanishing_column_on_a_bound(sign, flip=0):
    """``_vanishing_column`` with φ ≥ 0 (``sign`` +1) or φ ≤ 0 (−1) and φ
    started on that bound.  The column at φ = 0 is rounding, as FCJ's at a
    zero aperture is, so its sign is noise: the Jacobian gives it 1e-9·bump
    pointing into the box after ``flip`` calls, and into the bound before.
    Pointing out, the Gauss-Newton step along φ is about 0.4/1e-9."""
    residual, jacobian = _vanishing_column()
    calls = [0]

    def noisy(th):
        calls[0] += 1
        J = jacobian(th)
        d = -1e-9 if calls[0] > flip else 1e-9
        J[:, 2] += sign * d * np.exp(-0.5 * ((np.linspace(0.0, 3.0, 60) - 1.5) / 0.2) ** 2)
        return J

    lo = np.array([-np.inf, -np.inf, 0.0 if sign > 0 else -np.inf])
    hi = np.array([np.inf, np.inf, np.inf if sign > 0 else 0.0])
    return residual, noisy, lo, hi


def _central_only(real):
    """The measurement before #1991: unmeasured wherever the central
    difference would leave the box."""
    def measured(residual, x, s, i, lo, hi, inequalities=None):
        h = lm._CURVATURE_STEP * max(abs(float(x[i])), 1.0)
        if x[i] - h < lo[i] or x[i] + h > hi[i]:
            return None
        return real(residual, x, s, i, lo, hi, inequalities)
    return measured


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("flip", [0, 1])
def test_a_crawl_on_a_bounded_vanishing_column_is_measured(monkeypatch, sign, flip):
    """WP-1955, #1991: an FCJ aperture an earlier stage left on 0 has a column
    of rounding there.  When rounding points it out of the box the trial
    along it is enormous and rejected, λ climbs, and the gate's measurement
    is the only rescue, but a central difference leaves the box there.  So
    the stage stopped ``exhausted_fp64`` with λ at 1e12: at its start cost
    (χ² 9.571) when the sign points out from the first iteration, as in the
    issue's first-trial stalls, and after one accepted step (χ² 1.663) when it
    turns after one, as in the issue's mid-stage ones.  Measured one-sided,
    each run reaches the minimum, χ² 0.744854, the value the free problem
    reaches, with φ on its bound to the 1e-9 the noise puts it at."""
    residual, jacobian, lo, hi = _vanishing_column_on_a_bound(sign, flip)
    x0 = np.array([1.0, 0.2, 0.0])
    out = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi)
    assert 2.0 * out.cost == pytest.approx(0.7448542326231441, rel=1e-8)
    assert out.lambda_final < 1.0 and abs(out.x[2]) < 2e-9

    monkeypatch.setattr(lm, "_measured_curvature", _central_only(lm._measured_curvature))
    residual, jacobian, lo, hi = _vanishing_column_on_a_bound(sign, flip)
    blind = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi)
    assert blind.lambda_final > 1e10
    assert 2.0 * blind.cost > 2.0 * out.cost + 0.5
    if not flip:
        np.testing.assert_array_equal(blind.x, x0)


def _central_at_rows(real):
    """The measurement before WP-1955 task 10: unmeasured wherever the central
    difference fits the box but crosses a row."""
    def measured(residual, x, s, i, lo, hi, inequalities=None):
        h = lm._CURVATURE_STEP * max(abs(float(x[i])), 1.0)
        if x[i] - h >= lo[i] and x[i] + h <= hi[i]:
            for d in (h, -h):
                e = np.zeros_like(x)
                e[i] = d
                if any(iq.crossed(x, e) for iq in inequalities or ()):
                    return None
        return real(residual, x, s, i, lo, hi, inequalities)
    return measured


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("flip", [0, 1])
def test_a_crawl_on_a_rows_face_is_measured(monkeypatch, sign, flip):
    """WP-1955 task 10: the bounded vanishing column of the test above, with
    φ ≥ 0 (or φ ≤ 0) held by a row, as ``tied_bound_inequalities`` holds a
    tied parameter's bound, instead of by the box.  The box is open, so the central
    difference fits it, and then crossed the row and returned nothing: the
    run stopped ``exhausted_fp64`` with λ at 1e12, at its start cost (χ²
    9.571) or after one accepted step (χ² 1.663), as at a box bound before
    #1991.  Measured one-sided, each run reaches the minimum χ² 0.744854.

    With ``flip`` 1 the first step, a Gauss-Newton step of about 4e8 solved
    over the row, lands φ some 4e-7 past the face, a rounding of its length;
    the bar on φ is that rounding's, and is not this test's subject."""
    residual, jacobian, _, _ = _vanishing_column_on_a_bound(sign, flip)
    inf = np.full(3, np.inf)
    row = lm.LinearInequality(T=np.array([[0.0, 0.0, float(sign)]]),
                              c=np.zeros(1), label="φ")
    x0 = np.array([1.0, 0.2, 0.0])
    out = lm.minimize(residual, jacobian, x0, lo=-inf, hi=inf, inequalities=[row])
    assert 2.0 * out.cost == pytest.approx(0.7448542326231441, rel=1e-8)
    assert out.lambda_final < 1.0 and abs(out.x[2]) < 1e-8

    monkeypatch.setattr(lm, "_measured_curvature",
                        _central_at_rows(lm._measured_curvature))
    residual, jacobian, _, _ = _vanishing_column_on_a_bound(sign, flip)
    blind = lm.minimize(residual, jacobian, x0, lo=-inf, hi=inf, inequalities=[row])
    assert blind.lambda_final > 1e10
    assert 2.0 * blind.cost > 2.0 * out.cost + 0.5
    if not flip:
        np.testing.assert_array_equal(blind.x, x0)


def test_a_budget_under_one_evaluation_is_refused_as_trf_refuses_it():
    """``max_iter=0`` reached scipy as ``max_nfev=0`` and was refused, while
    LM ran it as one evaluation that moved nothing (#890's triage).  The
    default flip would have turned the refusal into a quiet ``max_iter``."""
    residual, jacobian, _, _ = _collinear_pair()
    inf = np.full(2, np.inf)
    for budget in (0, -4):
        with pytest.raises(ValueError, match="max_nfev"):
            scipy_lsq(residual, np.zeros(2), jac=jacobian, method="trf",
                      max_nfev=budget)
        with pytest.raises(ValueError, match="max_nfev"):
            lm.minimize(residual, jacobian, np.zeros(2), lo=-inf, hi=inf,
                        max_nfev=budget)


@pytest.mark.parametrize("solver", ["lm", "trf"])
@pytest.mark.parametrize("max_iter", [0, -4])
def test_a_stage_with_max_iter_0_is_refused_on_either_driver(solver, max_iter,
                                                             tmp_path):
    """rietx owns the refusal now (WP-1947): the stage is refused where it is
    built, naming ``max_iter`` and the evaluation verb, so nothing is
    compiled or recorded on the way.  It reached the driver as ``max_nfev``
    and was refused there, mid-fit and in scipy's words.  A stored plan says
    the same thing when ``fit`` converts it, on either driver."""
    import rietx as rx
    from rietx.schemas.plan import StageSpec
    from tests.test_refine_synthetic import perturbed_models, synthesize

    with pytest.raises(ValueError, match=r"max_iter=.*ref\.evaluate\(data\)"):
        rx.Stage("scale", ["phases.*.scale"], max_iter=max_iter)
    # an empty stage too: a budget under one iteration says nothing about
    # what is free, and the empty stage's evaluation has its own verb
    with pytest.raises(ValueError, match="max_iter"):
        rx.Stage("evaluate", [], max_iter=max_iter)

    # the stored mirror takes it, so an old project holding 0 still opens; the
    # refusal comes where the stored stage becomes a runnable one
    stored = StageSpec(name="scale", turn_on=["phases.*.scale"], max_iter=max_iter)
    with pytest.raises(ValueError, match=r"max_iter=.*ref\.evaluate\(data\)"):
        stored.to_stage()

    structure, instrument = perturbed_models()
    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    plan.stages[0].max_iter = max_iter     # past the constructor, as a mutation
    ref = rx.Refinement(structure, instrument, history=tmp_path / "h.jsonl",
                        solver=solver)
    with pytest.raises(ValueError, match="max_nfev|max_iter"):
        ref.fit(synthesize(), plan=plan, telemetry=False)


@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_joint_stage_with_max_iter_0_is_refused_on_either_driver(solver):
    """The joint fit reaches ``lm.minimize`` through its own call site, so the
    refusal is checked there too rather than inferred from the single fit."""
    import rietx as rx
    from tests.test_joint_xray_neutron import _flat, _neutron, _xray, corundum

    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    plan.stages[0].max_iter = 0            # past the constructor, as a mutation
    with pytest.raises(ValueError, match="max_nfev|max_iter"):
        rx.refine_joint([_flat(20.0, 80.0), _flat(20.0, 80.0)],
                        rx.Structure(phases=[corundum()]), [_xray(), _neutron()],
                        plan=plan, solver=solver)


# ----------------------------------------------------------------------
# Coelho (2018)'s cusp, equation (12): the schedule's rarer branches
# ----------------------------------------------------------------------
def _cusp_fit(power, start, max_nfev=2000):
    """Y_o = |x|^n against Y_c = |x − a|^n on x = −10..10; the minimum is a = 0.

    Ordinary fits barely read these constants (WP-2017 group A).  This problem
    does, so the audit rows of ``_M_HI``, ``_LAMBDA_FAIL_FACTOR``,
    ``_LAMBDA_FAIL_FLOOR``, ``_Q_TRIGGER`` and ``_Q_WINDOW`` close on it.
    Returns the outcome, the largest r_u and how many steps took branch (ii).
    """
    x = np.arange(-10.0, 11.0)
    y_obs = np.abs(x) ** power

    def residual(theta):
        return y_obs - np.abs(x - theta[0]) ** power

    def jacobian(theta):
        u = x - theta[0]
        size = np.abs(u)
        safe = np.where(size > 0.0, size, np.inf)
        return (power * safe ** (power - 1.0) * np.sign(u))[:, None]

    seen = {"largest_r_u": 0.0, "fired": 0}
    real = lm._next_lambda

    def spy(lam, r_u, q):
        if r_u is not None:
            seen["largest_r_u"] = max(seen["largest_r_u"], r_u)
            seen["fired"] += int(q > lm._Q_TRIGGER)
        return real(lam, r_u, q)

    lm._next_lambda = spy
    try:
        out = lm.minimize(residual, jacobian, np.array([start]), lo=np.array([-np.inf]),
                          hi=np.array([np.inf]), max_nfev=max_nfev)
    finally:
        lm._next_lambda = real
    return out, seen["largest_r_u"], seen["fired"]


@pytest.mark.parametrize("name, below, above", [("_M_HI", 5.0, 20.0),
                                                ("_LAMBDA_FAIL_FACTOR", 5.0, 20.0),
                                                ("_LAMBDA_FAIL_FLOOR", 0.01, 1.0)])
def test_a_schedule_constant_the_cusp_reaches_gives_one_answer(monkeypatch, name, below, above):
    """Either side of the value changes the path and never the answer."""
    shipped, largest_r_u, _ = _cusp_fit(0.1, 0.25)
    assert largest_r_u > 20.0                   # past every cap tried, so ``_M_HI`` is read
    assert abs(shipped.x[0]) < 1e-3
    for value in (below, above):
        monkeypatch.setattr(lm, name, value)
        moved, _, _ = _cusp_fit(0.1, 0.25)
        assert abs(moved.x[0]) < 1e-3
        assert moved.nfev != shipped.nfev or moved.x[0] != shipped.x[0]


def test_the_overshoot_branch_stalls_on_the_cusp(monkeypatch):
    """A known failing case of equation (9)'s branch (ii), pinned and not wanted.

    From a = 0.2375 to 0.243 at n = 0.5 every step overshoots, so Q stays at
    10 and branch (ii) takes λ to exactly 0.  Branch (iv), the damper, is never
    reached, so a zigzags across the minimum, shrinking 0.04 % a step, to the
    budget.  This is the zigzag the paper built the schedule to remove.  No
    diffraction start has fired the branch (WP-2017 group A), so it stays as
    the paper prints it.  A change that cures the stall fails this test on
    purpose: rewrite it, and the ``_Q_TRIGGER`` row that names it.
    """
    stuck, _, fired = _cusp_fit(0.5, 0.24, max_nfev=300)
    assert stuck.termination == "max_nfev"
    assert fired > 250
    assert abs(stuck.x[0]) > 1e-5

    for name, value in (("_Q_TRIGGER", 7), ("_Q_WINDOW", 5)):   # sums to 5 at most: off
        with monkeypatch.context() as patch:
            patch.setattr(lm, name, value)
            free, _, fired = _cusp_fit(0.5, 0.24, max_nfev=300)
        assert fired == 0
        assert free.nfev < 50
        assert abs(free.x[0]) < 1e-9


# ----------------------------------------------------------------------
# the shift test (WP-2317 R6)
def _esds(J, r, n_par, *, gated=False):
    """Each parameter's esd at a point, √(χ²_red · pinv(JᵀJ)_ii), Jacobi
    equilibrated; ``gated`` reads χ²_red at no more than 1, the reading the
    shift test makes, written out here."""
    A = J.T @ J
    d = np.sqrt(np.diag(A))
    C = np.linalg.pinv(A / np.outer(d, d), hermitian=True)
    chi2 = float(r @ r) / (len(r) - n_par)
    if gated:
        chi2 = min(chi2, 1.0)
    return np.sqrt(chi2 * np.diag(C)) / d


def test_the_shift_reading_takes_chi2_red_at_no_more_than_one():
    """The gate (WP-2317 R6): χ²_red widens σ up to 1 and no further, since
    above 1 it may be misfit, and σ wider by its root lets a fit far from the
    data stop.  At χ²_red = 400 the reading is the counting-statistics one,
    20× the scaled one; under 1 it is the scaled one."""
    _, jacobian, best = _linear_problem(n_data=60, n_par=5, seed=4)
    J = jacobian(best)
    A = J.T @ J
    step = np.array([0.3, -0.2, 0.05, 0.4, -0.1])
    n_dof = 55
    unit = lm._max_shift_over_esd(A, step, float(n_dof), n_dof=n_dof)
    assert lm._max_shift_over_esd(A, step, 400.0 * n_dof, n_dof=n_dof) == unit
    assert lm._max_shift_over_esd(A, step, 0.25 * n_dof, n_dof=n_dof) == (
        pytest.approx(2.0 * unit, rel=1e-12))


def test_the_shift_reading_is_the_largest_shift_over_its_esd():
    """On a linear model the undamped step from any point is the whole way to
    the minimum, so the reading is max |θ* − θ|/σ exactly, and the sparse
    bound √(ΔᵀAΔ/χ²_red) is never under it."""
    from scipy import sparse

    residual, jacobian, best = _linear_problem(n_data=60, n_par=5, seed=4)
    x = best + np.array([0.3, -0.2, 0.05, 0.4, -0.1])
    J, r = jacobian(x), residual(x)
    step = best - x
    s = float(r @ r)
    exact = lm._max_shift_over_esd(J.T @ J, step, s, n_dof=55)
    assert exact == pytest.approx(
        float(np.max(np.abs(step) / _esds(J, r, 5, gated=True))), rel=1e-10)
    # at or under the cut a sparse A is read exactly
    bound = lm._max_shift_over_esd(sparse.csr_matrix(J.T @ J), step, s, n_dof=55)
    assert bound == pytest.approx(exact, rel=1e-12)
    A_big = sparse.csr_array(np.kron(np.eye(30), J.T @ J))      # past the cut
    big = lm._max_shift_over_esd(A_big, np.tile(step, 30), 30 * s, n_dof=30 * 55)
    assert big >= exact
    # a shift along a column with no gradient has no esd to be small against
    A0 = J.T @ J
    A0[:, 0] = 0.0
    A0[0, :] = 0.0
    assert lm._max_shift_over_esd(A0, step, s, n_dof=55) == np.inf
    assert lm._max_shift_over_esd(A0, np.r_[0.0, step[1:]], s, n_dof=55) < np.inf


def test_the_shift_test_stops_within_its_fraction_of_the_esd():
    """From a start far off, the test ends the run on ``shift_over_esd``
    within a tenth of an esd of the 1e-9 answer, on fewer evaluations, and
    hands back the residual and Jacobian of the point it returns."""
    residual, jacobian, _ = _exponential_problem()
    x0 = np.array([1.0, -0.3, 0.0])
    lo, hi = np.full(3, -np.inf), np.full(3, np.inf)
    tight = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi)
    loose = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi, shift_tol=0.1)
    assert (loose.status, loose.termination) == (1, "shift_over_esd")
    assert loose.gauss_newton_shift < 0.1
    assert tight.gauss_newton_shift is None
    esd = _esds(tight.jac, tight.fun, 3)
    assert float(np.max(np.abs(loose.x - tight.x) / esd)) < 0.1
    assert loose.nfev < tight.nfev
    np.testing.assert_array_equal(loose.jac, jacobian(loose.x))
    np.testing.assert_array_equal(loose.fun, residual(loose.x))


def test_a_start_at_the_minimum_stops_on_the_shift_test_unmoved():
    residual, jacobian, best = _linear_problem()
    lo, hi = _UNBOUNDED
    out = lm.minimize(residual, jacobian, best, lo=lo, hi=hi, shift_tol=0.1)
    assert (out.status, out.termination, out.nfev) == (1, "shift_over_esd", 1)
    np.testing.assert_array_equal(out.x, best)


def test_a_crawl_does_not_pass_the_shift_test():
    """The trap the test reads the undamped step to avoid.  At λ = 300 the
    damped step is short at any distance, so a test on it would stop here,
    three esd from the minimum.  The undamped step measures the distance."""
    residual, jacobian, best = _linear_problem(n_data=60, n_par=4, seed=2)
    esd = _esds(jacobian(best), residual(best), 4)
    x = best + 3.0 * esd
    lo, hi = _UNBOUNDED
    J, r = jacobian(x), residual(x)
    A, b = lm._normal_equations(J, r)
    scale = np.sqrt(np.diag(A))
    s = float(r @ r)
    damped, _ = lm._solve_step(A, b, 300.0, x, lo, hi, n_rows=60, scale=scale)
    undamped, _ = lm._solve_step(A, b, 0.0, x, lo, hi, n_rows=60, scale=scale)
    assert lm._max_shift_over_esd(A, damped, s, n_dof=56) < 0.1
    assert lm._max_shift_over_esd(A, undamped, s, n_dof=56) > 2.0
    out = lm.minimize(residual, jacobian, x, lo=lo, hi=hi, shift_tol=0.1)
    assert out.termination == "shift_over_esd"
    assert float(np.max(np.abs(out.x - best) / esd)) < 0.1


def test_the_shift_test_waits_while_the_step_still_lowers_s():
    """#2721: two columns that differ by 1e-3 of their length each have a
    wide esd, so a start one part in a thousand off along their sum passes on
    every shift while S would still fall.  ``fall_tol`` holds the stop back,
    and it reads the fall exactly on a linear model."""
    rng = np.random.default_rng(5)
    u, v = rng.normal(size=(2, 400))
    J = np.column_stack([u, u + 1e-3 * v])
    best = np.array([1.0, 2.0])
    noise = rng.normal(size=400)
    noise -= J @ np.linalg.lstsq(J, noise, rcond=None)[0]   # so best is the minimum
    lo, hi = np.full(2, -np.inf), np.full(2, np.inf)

    def run(t, **kw):
        return lm.minimize(lambda x: J @ (x - best) + noise, lambda x: J,
                           best + t, lo=lo, hi=hi, shift_tol=0.1, **kw)

    left = 1.0 - float(noise @ noise) / float(np.sum((J @ [0.3, 0.3] + noise) ** 2))
    assert left > 0.2
    alone = run(0.3)
    assert (alone.termination, alone.nfev) == ("shift_over_esd", 1)
    assert alone.gauss_newton_fall == pytest.approx(left, rel=1e-6)
    held = run(0.3, fall_tol=0.01)
    assert held.termination == "shift_over_esd" and held.nfev > 1
    assert held.gauss_newton_fall < 1e-9
    assert 2.0 * held.cost == pytest.approx(float(noise @ noise), rel=1e-9)
    # a fall within the limit holds nothing back, and the run is the shift
    # test's own to the bit
    near, off = run(0.03, fall_tol=0.01), run(0.03)
    assert 1e-3 < near.gauss_newton_fall < 0.01
    assert near.nfev == off.nfev == 1
    np.testing.assert_array_equal(near.x, off.x)


def test_the_shift_test_off_is_the_driver_before_it():
    """``shift_tol=None`` takes the code path the driver had before the test,
    and a test that never fires leaves the run as it was, to the bit."""
    residual, jacobian, _ = _exponential_problem()
    x0 = np.array([1.0, -0.3, 0.0])
    lo, hi = np.full(3, -np.inf), np.full(3, np.inf)
    off = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi)
    never = lm.minimize(residual, jacobian, x0, lo=lo, hi=hi, shift_tol=1e-300)
    np.testing.assert_array_equal(off.x, never.x)
    assert (off.nfev, off.termination) == (never.nfev, never.termination)
