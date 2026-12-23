"""Bound-constrained conjugate gradient solver (WP-0601, Coelho 2005).

The anchor the paper itself supplies: with bounds inactive and the removal
scheme off, BCCG must reproduce the unconstrained solution.  Everything else
here pins the three modifications that make it *not* textbook CG — including
the one place where the paper's printed formula and its prose disagree.
"""

from __future__ import annotations

import numpy as np
import pytest
from scipy import sparse

from rietx.optimize import bccg


def _spd(n: int, cond: float, seed: int = 0) -> np.ndarray:
    """A symmetric positive-definite matrix with a prescribed condition number."""
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.standard_normal((n, n)))
    eig = np.logspace(0.0, -np.log10(cond), n)
    return q @ np.diag(eig) @ q.T


def _rel_error(x: np.ndarray, x_ref: np.ndarray) -> float:
    return float(np.linalg.norm(x - x_ref) / max(np.linalg.norm(x_ref), 1e-300))


def _system(n: int, cond: float, seed: int = 7):
    A = _spd(n, cond=cond, seed=seed)
    b = np.random.default_rng(seed + 1).standard_normal(n)
    return A, b, np.linalg.solve(A, b)


@pytest.mark.parametrize(("n", "cond"), [(1, 1.0), (5, 1e2), (40, 1e3), (60, 1e6)])
def test_cg_core_matches_direct_solve(n, cond):
    """Coelho's sanity anchor: no bounds, no removal ⇒ the exact solution.

    Run with the two published *stopping* rules relaxed, because they are what
    makes the shipped solve deliberately inexact (see the next test); this
    isolates the conjugate-gradient core itself.
    """
    A, b, ref = _system(n, cond)
    out = bccg.solve(A, b, removal=False, damping="off",
                     tol=1e-24, k_max_rule=False, max_iter=40 * n + 40)
    assert _rel_error(out.x, ref) < 1e-9
    assert out.n_clamped == 0 and out.n_dropped == 0


def _decrease_captured(A: np.ndarray, b: np.ndarray, x: np.ndarray,
                       x_star: np.ndarray) -> float:
    """Fraction of the available decrease in φ(x) = ½xᵀAx − bᵀx that ``x`` takes.

    This, not ‖x − x*‖, is what an LM inner solve owes its caller: the outer
    loop re-measures the true cost at the trial point, so a step that captures
    most of the modelled decrease is a good step even when it is far from the
    exact solution in parameter space.
    """
    def phi(v):
        return 0.5 * float(v @ A @ v) - float(b @ v)
    return (phi(np.zeros_like(x)) - phi(x)) / (phi(np.zeros_like(x)) - phi(x_star))


def test_published_termination_is_deliberately_inexact():
    """The shipped defaults stop ~1e-3 short in x while taking ~all of φ.

    s is a *squared* residual norm, so ``s_k < 1e-4·s_0`` means ‖Ax−b‖ fell
    100×.  The outer LM loop re-measures the true cost at the trial point, so
    a machine-precision inner solve would be wasted work — the paper says as
    much ("the minimization of |Ax − b| … is not adhered to").
    """
    A, b, ref = _system(40, 1e3)
    cheap = bccg.solve(A, b, removal=False)
    exact = bccg.solve(A, b, removal=False, damping="off",
                       tol=1e-24, k_max_rule=False, max_iter=2000)
    assert 1e-6 < _rel_error(cheap.x, ref) < 1e-2   # close, nowhere near exact
    assert cheap.n_iterations < exact.n_iterations
    assert _decrease_captured(A, b, cheap.x, ref) > 0.999


def test_damping_readings_under_the_published_rules():
    """Which reading of their equation (1) actually solves the system.

    The paper prints ``Max`` and describes ``Min``; this is the measurement
    that settles it for us rather than an argument from the prose.  With no
    removals, ``Max`` is *bit-identical* to no damping at all — the
    amplification branch needs k+1 > N_k, which the k_max rule then forbids —
    while the prose reading stalls two orders of magnitude short.
    """
    A, b, ref = _system(60, 1e2)
    errs = {d: _rel_error(bccg.solve(A, b, removal=False, damping=d).x, ref)
            for d in bccg._DAMPINGS}
    assert errs["max"] == pytest.approx(errs["off"], rel=1e-12)
    assert errs["min"] > 100 * errs["off"]


def test_printed_damping_hurts_once_removal_shrinks_the_loop():
    """Why the shipped default is ``"off"`` rather than the printed formula.

    Removal is what makes k+1 > N_k reachable inside k_max, and that is where
    the printed ``Max`` stops being a no-op and starts amplifying α past the
    exact line minimiser.  Measured on a dense N = 40 system: 1.000 → 0.62 of
    the available decrease.  ``"off"`` matches the printed formula everywhere
    the printed formula is safe, without that failure mode.
    """
    A, b, ref = _system(40, 1e3)
    amplified = bccg.solve(A, b, removal=True, damping="max")
    plain = bccg.solve(A, b, removal=True, damping="off")
    assert amplified.n_dropped > 0
    assert _decrease_captured(A, b, plain.x, ref) > 0.99
    assert _decrease_captured(A, b, amplified.x, ref) < 0.9


def test_printed_damping_is_safe_only_because_of_the_k_max_rule():
    """``Max`` amplifies α once k+1 > N_k, and unchecked that diverges.

    Measured: with the k_max rule lifted, the printed formula leaves the
    solution *further* from the truth than the zero vector, while the prose
    reading merely converges slowly.  So the two published stopping rules are
    not an optimisation on top of the step rule — they are what makes it safe,
    and neither may be relaxed without the other.
    """
    A, b, ref = _system(60, 1e2)
    loose = dict(removal=False, tol=1e-24, k_max_rule=False, max_iter=1200)
    amplified = bccg.solve(A, b, damping="max", **loose)
    damped = bccg.solve(A, b, damping="min", **loose)
    undamped = bccg.solve(A, b, damping="off", **loose)

    assert _rel_error(amplified.x, ref) > 1e-2
    assert _rel_error(damped.x, ref) < 1e-4
    assert _rel_error(undamped.x, ref) < 1e-9


def test_removal_scheme_is_cheap_and_harmless():
    """Equation (2) drops converged directions; the answer must survive it.

    A block-diagonal system is the case the paper singles out: the easy block
    converges and leaves the loop while the hard block carries on.

    Measured cost of the scheme on this system: it drops ‖x − x*‖ accuracy by
    ~30× (3.5e-3 → 1.1e-1) while still capturing >99 % of the modelled
    decrease.  That is the paper's own trade — "increases the number of
    refinement iterations in a marginal sense, while speeding up the solution
    of the normal equations" — and it is only sound because the outer loop
    re-measures the true cost.
    """
    easy = _spd(20, cond=1.5, seed=1)
    hard = _spd(20, cond=1e4, seed=2)
    A = np.block([[easy, np.zeros((20, 20))], [np.zeros((20, 20)), hard]])
    b = np.random.default_rng(11).standard_normal(40)
    ref = np.linalg.solve(A, b)

    with_removal = bccg.solve(A, b, removal=True)
    without = bccg.solve(A, b, removal=False)

    assert with_removal.n_dropped > 0
    assert with_removal.n_active_avg < without.n_active_avg
    assert _decrease_captured(A, b, with_removal.x, ref) > 0.99
    assert _rel_error(with_removal.x, ref) > _rel_error(without.x, ref)


def test_bounds_are_enforced_and_reported():
    """A bound the unconstrained solution violates is respected exactly."""
    A, b, free = _system(10, 1e3, seed=5)

    # bound the three largest components at half their free value
    lo = np.full(10, -np.inf)
    hi = np.full(10, np.inf)
    for i in np.argsort(-np.abs(free))[:3]:
        if free[i] > 0:
            hi[i] = 0.5 * free[i]
        else:
            lo[i] = 0.5 * free[i]

    out = bccg.solve(A, b, lo=lo, hi=hi)
    assert np.all(out.x >= lo - 1e-12)
    assert np.all(out.x <= hi + 1e-12)
    assert out.n_clamped > 0
    assert set(out.clamped) <= set(range(10))


def test_inactive_bounds_change_nothing():
    """Bounds the solution never reaches must not perturb it."""
    A, b, _ = _system(15, 1e4, seed=9)
    ref = bccg.solve(A, b, removal=False).x
    wide = bccg.solve(A, b, lo=np.full(15, -1e6), hi=np.full(15, 1e6),
                      removal=False)
    assert wide.n_clamped == 0
    assert _rel_error(wide.x, ref) < 1e-12


def test_zero_diagonal_column_is_survivable():
    """A parameter with an identically zero Jacobian column must not divide by 0.

    This is the dead-softplus-gradient case (WP-0310): the column is zero, so
    A_ii = 0 and b_i = 0, and the parameter simply never moves.
    """
    A = _spd(6, cond=1e3, seed=4)
    A[2, :] = 0.0
    A[:, 2] = 0.0
    b = np.array([1.0, -0.5, 0.0, 2.0, 0.3, -1.2])
    out = bccg.solve(A, b)
    assert np.isfinite(out.x).all()
    assert out.x[2] == 0.0


def test_empty_system():
    out = bccg.solve(np.zeros((0, 0)), np.zeros(0))
    assert out.x.shape == (0,)
    assert out.n_iterations == 0


def test_rejects_unknown_damping():
    with pytest.raises(ValueError, match="damping"):
        bccg.solve(np.eye(2), np.ones(2), damping="sometimes")


# ---------------------------------------------------------------------------
# projected CG, the LM driver's step above its BVLS cut since WP-1953
# ---------------------------------------------------------------------------

def _model(H, g, y):
    return 0.5 * float(y @ H @ y) - float(g @ y)


def test_a_clamp_past_a_bound_raises_the_model_and_projected_cg_does_not():
    """WP-1953: BCCG's first CG step here runs along the weak eigenvector to
    (−300, 300).  It clamps the first variable at −0.1 and keeps the second at
    300, so the step ends at model value +44 070, worse than not moving.  On
    FAP.XRA's Pawley fit that was most steps at λ > 0.  Projected CG stops at
    the bound, restarts, and lands on the exact minimiser."""
    H = np.array([[1.0, 0.99], [0.99, 1.0]])
    g = np.array([-3.0, 3.0])
    lo, hi = np.full(2, -0.1), np.full(2, np.inf)
    coelho = bccg.solve(H, g, lo=lo, hi=hi).x
    assert _model(H, g, coelho) == pytest.approx(44070.005, rel=1e-9)
    y, side = bccg.projected_cg(H, g, lo, hi)
    np.testing.assert_allclose(y, [-0.1, 3.099], rtol=1e-12)
    assert y[0] == -0.1 and side.tolist() == [-1, 0]
    assert _model(H, g, y) < 0.0


@pytest.mark.parametrize("seed", range(6))
def test_projected_cg_reaches_the_box_minimiser(seed):
    """On well-conditioned bounded problems the projected CG is exact: its
    point satisfies the KKT conditions and matches a dense active-set solve."""
    from scipy.optimize import lsq_linear

    rng = np.random.default_rng(seed)
    n = 12
    J = rng.standard_normal((3 * n, n))
    H, g = J.T @ J, J.T @ rng.standard_normal(3 * n)
    lo = -rng.uniform(0.0, 0.3, n)
    hi = rng.uniform(0.0, 0.3, n)
    y, side = bccg.projected_cg(H, g, lo, hi, budget=50 * n)
    w, V = np.linalg.eigh(H)
    R = np.sqrt(w)[:, None] * V.T
    exact = lsq_linear(R, (V.T @ g) / np.sqrt(w), bounds=(lo, hi), method="bvls").x
    np.testing.assert_allclose(y, exact, atol=1e-9)
    assert np.all(y[side < 0] == lo[side < 0]) and np.all(y[side > 0] == hi[side > 0])
    assert np.all((lo <= y) & (y <= hi))


def test_a_spent_budget_still_returns_a_descent_step():
    rng = np.random.default_rng(3)
    n = 40
    J = rng.standard_normal((n, n)) @ np.diag(np.logspace(0, -4, n))
    H, g = J.T @ J, J.T @ rng.standard_normal(n)
    lo, hi = np.full(n, -0.05), np.full(n, 0.05)
    y, _ = bccg.projected_cg(H, g, lo, hi, budget=3)
    assert np.all((lo <= y) & (y <= hi))
    assert _model(H, g, y) < 0.0


def _banded_box_qp(n: int = 300, seed: int = 4):
    """A Pawley-shaped bounded model: each column of J a window of 20 rows
    overlapping its neighbours', so H = JᵀJ is banded, with a floor at 0 that
    about a third of the variables would cross unbounded."""
    from scipy import sparse

    rng = np.random.default_rng(seed)
    m = 4 * n + 20
    rows = np.concatenate([np.arange(4 * j, 4 * j + 20) for j in range(n)])
    cols = np.repeat(np.arange(n), 20)
    J = sparse.csc_matrix((rng.uniform(0.2, 1.0, len(rows)), (rows, cols)),
                          shape=(m, n))
    g = J.T @ (J @ rng.uniform(-0.5, 1.0, n))
    return (J.T @ J).tocsr(), g, np.zeros(n), np.full(n, np.inf)


def test_a_sparse_h_is_preconditioned_to_the_dense_minimiser():
    """WP-2011, WP-2315: a sparse H takes the face step through the free
    block's sparse Cholesky-type factor.  It must land on the minimiser the
    dense solve reaches, put the same variables on their floor and lower the
    model."""
    H, g, lo, hi = _banded_box_qp()
    n = len(g)
    y_dense, side_dense = bccg.projected_cg(H.toarray(), g, lo, hi, budget=200 * n)
    y, side = bccg.projected_cg(H, g, lo, hi, budget=200 * n)
    np.testing.assert_allclose(y, y_dense, rtol=0.0,
                               atol=1e-8 * float(np.max(np.abs(y_dense))))
    assert np.array_equal(side, side_dense) and np.count_nonzero(side) > n // 10
    assert np.all(y[side < 0] == 0.0)
    assert _model(H.toarray(), g, y) < 0.0


@pytest.mark.parametrize("wrong", [0, 3, None])
def test_a_start_reaches_the_cold_answer(wrong):
    """WP-2315: ``start`` guesses the active set, so it moves the walk and not
    the answer, from the right set, from one three variables off and from
    every variable held."""
    H, g, lo, hi = _banded_box_qp()
    y_cold, side_cold = bccg.projected_cg(H, g, lo, hi)
    start = np.full(len(g), -1, dtype=np.int8) if wrong is None else side_cold.copy()
    if wrong:
        flip = np.random.default_rng(0).choice(len(g), wrong, replace=False)
        start[flip] = np.where(start[flip] == 0, -1, 0)
    y, side = bccg.projected_cg(H, g, lo, hi, start=start)
    assert np.array_equal(side, side_cold)
    np.testing.assert_allclose(y, y_cold, rtol=0.0,
                               atol=1e-9 * float(np.max(np.abs(y_cold))))


def test_a_start_that_does_not_settle_is_the_cold_solve_bit_for_bit():
    """A start can lie above the model's value at 0, so a walk from it that
    the budget cuts short is dropped, never returned as a step."""
    H, g, lo, hi = _banded_box_qp()
    cold = bccg.projected_cg(H, g, lo, hi, budget=3)
    warm = bccg.projected_cg(H, g, lo, hi, budget=3,
                             start=np.full(len(g), -1, dtype=np.int8))
    assert all(np.array_equal(p, q) for p, q in zip(cold, warm))


def test_a_failed_factorisation_falls_back_to_plain_cg(monkeypatch):
    """A factor that cannot be built leaves the CG unpreconditioned, and the
    solve still reaches the same minimiser."""
    H, g, lo, hi = _banded_box_qp(n=150, seed=2)
    n = len(g)
    y_dense, _ = bccg.projected_cg(H.toarray(), g, lo, hi, budget=200 * n)

    def singular(*_args, **_kwargs):
        raise RuntimeError("Factor is exactly singular")

    monkeypatch.setattr(bccg, "splu", singular)
    free = np.ones(n, dtype=bool)
    assert bccg._factor(H, free) is None
    y, _ = bccg.projected_cg(H, g, lo, hi, budget=200 * n)
    np.testing.assert_allclose(y, y_dense, rtol=0.0,
                               atol=1e-8 * float(np.max(np.abs(y_dense))))


class _CountingCSR(sparse.csr_matrix):
    """A sparse H that counts its products, the cost
    :func:`bccg.projected_cg` budgets."""

    products = 0

    def _matmul_vector(self, other):
        type(self).products += 1
        return super()._matmul_vector(other)


def _coincident_sparse_qp(n_pairs: int = 150, sep: float = 0.05,
                          width: float = 3.0, n_table: int = 6, lam: float = 1e-6,
                          seed: int = 1):
    """A large-cell Pawley step in miniature: reflections in pairs ``sep``
    points apart in windows of ±5 widths, six Chebyshev background columns
    coupled to all of them, about 30 % of the true intensities zero, scaled to
    unit diagonal and damped by ``lam``, as :func:`.lm._solve_step` hands it
    over.  The near-coincident pairs make the intensity block nearly singular,
    like a user's large-cell two-phase case (WP-2315, 4th session)."""
    rng = np.random.default_rng(seed)
    step = 3.0 * width
    m = int(step * n_pairs + 10 * width)
    x = np.arange(m, dtype=float)
    rows, cols, vals = [], [], []
    for k in range(2 * n_pairs):
        centre = 5 * width + step * (k // 2) + sep * (k % 2)
        r = np.arange(int(max(0, centre - 5 * width)), int(min(m, centre + 5 * width)))
        rows.append(r)
        cols.append(np.full(len(r), k))
        vals.append(np.exp(-0.5 * ((x[r] - centre) / width) ** 2))
    peaks = sparse.csc_matrix((np.concatenate(vals),
                               (np.concatenate(rows), np.concatenate(cols))),
                              shape=(m, 2 * n_pairs))
    t = np.linspace(-1.0, 1.0, m)
    table = np.column_stack([np.polynomial.chebyshev.chebval(t, np.eye(n_table)[i])
                             for i in range(n_table)])
    J = sparse.hstack([sparse.csc_matrix(table), peaks]).tocsc()
    n = J.shape[1]
    truth = np.concatenate([rng.uniform(-1, 1, n_table), rng.uniform(0, 1, 2 * n_pairs)])
    truth[n_table:][rng.uniform(size=2 * n_pairs) < 0.3] = 0.0
    obs = J @ truth + 0.05 * rng.standard_normal(m)
    A = (J.T @ J).tocsr()
    inv_d = sparse.diags(1.0 / np.sqrt(A.diagonal()))
    H = (inv_d @ A @ inv_d + lam * sparse.identity(n)).tocsr()
    lo = np.concatenate([np.full(n_table, -np.inf), np.zeros(2 * n_pairs)])
    return H, inv_d @ (J.T @ obs), lo, np.full(n, np.inf)


def test_a_nearly_singular_sparse_block_reaches_the_box_minimiser():
    """WP-2315, 4th session: on the user's large-cell case the incomplete LU
    the sparse path used to take did not precondition a nearly singular free
    block.  The face's CG never reached its floor, so no bound was released,
    and 57 of 66 solves spent the whole 2n budget and stopped short of the
    box minimiser.  The free block is now factored completely, and the step
    is the one the dense path takes.  On this miniature the incomplete LU at
    scipy's defaults spent its 612 products and stopped 17 below the
    minimiser's model value of -1025 (measured before the change).  The
    complete factor reaches the dense solve's minimiser to rounding, inside
    the default budget, with the same variables on their floor."""
    H, g, lo, hi = _coincident_sparse_qp()
    n = len(g)
    y_dense, side_dense = bccg.projected_cg(H.toarray(), g, lo, hi)
    _CountingCSR.products = 0
    y, side = bccg.projected_cg(_CountingCSR(H), g, lo, hi)
    dense = H.toarray()
    assert _model(dense, g, y) == pytest.approx(_model(dense, g, y_dense), rel=1e-12)
    assert np.array_equal(side, side_dense) and np.count_nonzero(side) > n // 10
    # measured: 83 products of the 612 budgeted; the first bound fails if the
    # counter's hook on scipy's private product method stops being reached
    assert 0 < _CountingCSR.products < n // 2


def test_a_singular_sparse_block_is_factored_shifted(monkeypatch):
    """The sparse twin of :func:`test_a_singular_dense_block_is_factored_shifted`:
    at λ = 0 a reflection counted twice makes the block singular, and an
    eigenvalue a rounding below zero gives the complete factor a pivot that is
    not positive.  The diagonal is raised as the dense path raises it, and
    with no shift left to try the factor is ``None``."""
    J, obs, _, _, lo, hi = _paired_box_qp(n_pairs=60, seed=3)
    J = np.column_stack([J, J[:, 0]])   # one reflection twice
    H, g = J.T @ J, J.T @ obs
    n = len(g)
    v = np.zeros(n)
    v[0], v[-1] = 1.0, -1.0
    H -= 0.5e-15 * float(H[0, 0]) * np.outer(v, v)
    Hs = sparse.csr_matrix(H)
    free = np.ones(n, dtype=bool)
    assert isinstance(bccg._factor(Hs, free), bccg._Cholesky)
    y, _ = bccg.projected_cg(Hs, g, np.zeros(n), np.full(n, np.inf))
    exact, _ = bccg.projected_cg(H, g, np.zeros(n), np.full(n, np.inf))
    assert _model(H, g, y) == pytest.approx(_model(H, g, exact), rel=1e-9)
    monkeypatch.setattr(bccg, "_CHOLESKY_SHIFTS", 1)
    assert bccg._factor(Hs, free) is None


class _Counting(np.ndarray):
    """A dense H that counts its products, the cost :func:`bccg.projected_cg`
    budgets."""

    products = 0

    def __matmul__(self, v):
        type(self).products += 1
        return np.asarray(self) @ v


def _paired_box_qp(n_pairs: int = 100, seed: int = 1):
    """A pseudo-symmetric Pawley block: reflections in pairs a fraction of a
    width apart, the data pulling one of each pair below its floor at 0."""
    rng = np.random.default_rng(seed)
    m = 8 * n_pairs + 50
    x = np.arange(m, dtype=float)
    cols = [np.exp(-0.5 * ((x - 8 * j - 15 - off) / 3.0) ** 2)
            for j in range(n_pairs) for off in (0.0, 2.0)]
    J = np.array(cols).T
    truth = np.zeros(2 * n_pairs)
    truth[0::2] = rng.uniform(0.5, 1.5, n_pairs)
    obs = J @ truth - 0.3 * J[:, 1::2].sum(axis=1) + 0.01 * rng.standard_normal(m)
    n = 2 * n_pairs
    return J, obs, J.T @ J, J.T @ obs, np.zeros(n), np.full(n, np.inf)


def test_a_projected_search_activates_many_bounds_at_once():
    """WP-2011: the subspace step's projected search (Lin & Moré 1999) puts
    many variables on their floor in one step.  Cutting the CG step at the
    first bound puts one there per restart, at least two Hessian products
    each, so the 99 floors here cost that path over 2·99 (measured: 203
    against 24, n = 200).  The search reaches the box minimiser the dense
    active-set solve finds."""
    from scipy.optimize import lsq_linear

    J, obs, H, g, lo, hi = _paired_box_qp()
    n = len(g)
    exact = lsq_linear(J, obs, bounds=(lo, hi), method="bvls").x
    _Counting.products = 0
    y, side = bccg.projected_cg(H.view(_Counting), g, lo, hi)
    np.testing.assert_allclose(y, exact, rtol=0.0,
                               atol=1e-6 * float(np.max(np.abs(exact))))
    on_floor = int(np.count_nonzero(side < 0))
    assert np.all(y[side < 0] == 0.0) and on_floor > n // 4
    assert _Counting.products < on_floor


def test_a_singular_dense_block_is_factored_shifted(monkeypatch):
    """WP-2011: at λ = 0 a Pawley block whose reflections coincide is
    singular.  The worst systems of probe 17's zircon and FAP candidates had
    23-54 eigenvalues within 2e-15 of zero, some of them negative, so the
    Cholesky factorisation of the free block failed and the face step was
    unpreconditioned CG.  The block's diagonal is raised until the
    factorisation succeeds, as Lin & Moré's ICFS does, and the solve reaches
    the box minimiser's model value within its default budget."""
    from scipy.optimize import lsq_linear

    J, obs, _, _, lo, hi = _paired_box_qp(n_pairs=60, seed=3)
    J = np.column_stack([J, J[:, 0]])   # one reflection twice
    H, g = J.T @ J, J.T @ obs
    n = len(g)
    lo, hi = np.zeros(n), np.full(n, np.inf)
    # the null direction's eigenvalue at -1e-15 of the diagonal, as measured
    v = np.zeros(n)
    v[0], v[-1] = 1.0, -1.0
    H -= 0.5e-15 * float(H[0, 0]) * np.outer(v, v)
    with pytest.raises(np.linalg.LinAlgError):
        np.linalg.cholesky(H)
    free = np.ones(n, dtype=bool)
    assert isinstance(bccg._factor(H, free), bccg._Cholesky)
    exact = lsq_linear(J, obs, bounds=(lo, hi), method="bvls").x
    _Counting.products = 0
    y, _ = bccg.projected_cg(H.view(_Counting), g, lo, hi)
    assert np.all((lo <= y) & (y <= hi))
    assert _model(H, g, y) == pytest.approx(_model(H, g, exact), rel=1e-9)
    # measured: 29 products shifted, 169 unpreconditioned, of 242 budgeted
    assert _Counting.products < n // 2
    monkeypatch.setattr(bccg, "_CHOLESKY_SHIFTS", 1)
    assert bccg._factor(H, free) is None


class _Stop(Exception):
    pass


@pytest.mark.parametrize("layout", ["sparse", "dense"])
def test_a_cancel_read_mid_solve_abandons_the_step_on_either_path(layout):
    """WP-2063, issue #1231: one Pawley step refactorised 1099 times in 27 s,
    so ``check`` is read before every factorisation attempt and CG product,
    on the sparse and the dense path alike.  A
    check that fires on its fifth read stops the solve there; a check that
    never fires changes nothing."""
    H, g, lo, hi = _banded_box_qp()
    if layout == "dense":
        H = H.toarray()
    reads = {"n": 0}

    def check():
        reads["n"] += 1
        if reads["n"] == 5:
            raise _Stop

    with pytest.raises(_Stop):
        bccg.projected_cg(H, g, lo, hi, check=check)
    assert reads["n"] == 5
    quiet = {"n": 0}

    def count():
        quiet["n"] += 1

    y, side = bccg.projected_cg(H, g, lo, hi, check=count)
    y_plain, side_plain = bccg.projected_cg(H, g, lo, hi)
    assert quiet["n"] > 5, "the solve reads the check more than five times"
    assert np.array_equal(y, y_plain) and np.array_equal(side, side_plain)


def test_a_face_inside_a_factored_one_is_solved_through_its_factor():
    """WP-2315, 7th session: a face holding some of a factored block's
    variables is solved through that block's factor and the Schur
    complement of the held ones (:class:`bccg._Restricted`), to rounding of
    the face's own factor.  A face freeing a variable the factor did not
    cover is factored afresh."""
    H, _, _, _ = _banded_box_qp(n=200, seed=5)
    n = H.shape[0]
    cover = np.ones(n, dtype=bool)
    faces = bccg._FaceFactors(H, None)
    assert faces.factor(cover) is faces.base
    free = cover.copy()
    free[np.random.default_rng(0).choice(n, 40, replace=False)] = False
    restricted = faces.factor(free)
    assert isinstance(restricted, bccg._Restricted)
    r = np.random.default_rng(1).standard_normal(int(free.sum()))
    direct = bccg._factor(H, free).solve(r)
    np.testing.assert_allclose(restricted.solve(r), direct, rtol=0.0,
                               atol=1e-10 * float(np.max(np.abs(direct))))
    faces.drop()
    faces.factor(free)
    assert not isinstance(faces.factor(cover), bccg._Restricted)
    assert np.array_equal(faces.cover, cover)


def _plain_faces(monkeypatch):
    """Factor every face afresh, the walk before WP-2315's 7th session."""
    def factor(self, free):
        return bccg._factor(self.H, free, self.check)
    monkeypatch.setattr(bccg._FaceFactors, "factor", factor)


@pytest.mark.parametrize("case", ["banded", "coincident"])
def test_reusing_a_factor_leaves_the_step_and_saves_factorisations(case, monkeypatch):
    """WP-2315, 7th session: the walk fixes one or two variables a face, and
    refactored the free block at each one: on ``bigcell-pawley-120`` 1 072
    sparse factorisations in 50 solves, half the fit.  A face inside the last
    factored one is now solved through that factor, and the walk visits the
    same faces: the same variables end on their floor and the step agrees to
    rounding, in fewer factorisations."""
    if case == "banded":
        H, g, lo, hi = _banded_box_qp(n=300, seed=4)
    else:
        H, g, lo, hi = _coincident_sparse_qp()
    calls = {"n": 0}
    factor = bccg._factor

    def counted(*args, **kwargs):
        calls["n"] += 1
        return factor(*args, **kwargs)

    monkeypatch.setattr(bccg, "_factor", counted)
    y, side = bccg.projected_cg(H, g, lo, hi)
    reused = calls["n"]
    with monkeypatch.context() as m:
        _plain_faces(m)
        calls["n"] = 0
        y_plain, side_plain = bccg.projected_cg(H, g, lo, hi)
        plain = calls["n"]
    assert np.array_equal(side, side_plain)
    np.testing.assert_allclose(y, y_plain, rtol=0.0,
                               atol=1e-9 * float(np.max(np.abs(y_plain))))
    dense = H.toarray()
    assert _model(dense, g, y) == pytest.approx(_model(dense, g, y_plain), rel=1e-12)
    assert reused < plain


def test_a_reused_factor_that_stops_solving_its_face_is_replaced(monkeypatch):
    """Where the CG through a reused factor does not reach its floor within
    :data:`bccg._RESTRICTED_PRODUCTS`, the face is factored afresh.  On the
    bench the Schur correction's error grew with each variable held, from
    1e-4 to order 1 on a nearly singular block, and the face's CG then spent
    the whole budget.  With no product allowed every face is refactored, and
    the walk is the plain one."""
    H, g, lo, hi = _coincident_sparse_qp()
    monkeypatch.setattr(bccg, "_RESTRICTED_PRODUCTS", 0)
    y, side = bccg.projected_cg(H, g, lo, hi)
    _plain_faces(monkeypatch)
    y_plain, side_plain = bccg.projected_cg(H, g, lo, hi)
    assert np.array_equal(side, side_plain)
    np.testing.assert_allclose(y, y_plain, rtol=0.0,
                               atol=1e-12 * float(np.max(np.abs(y_plain))))


@pytest.mark.parametrize("lam", [1e-6, 0.0])
def test_the_reuse_cap_moves_cost_alone(lam, monkeypatch):
    """:data:`bccg._RESTRICTED_PRODUCTS` chooses only which factor a face is
    solved through: on a nearly singular block, damped and undamped, caps of
    5 and 40 end on the same active set and step as refactoring every face."""
    H, g, lo, hi = _coincident_sparse_qp(lam=lam)
    steps = {}
    for cap in (5, 40):
        monkeypatch.setattr(bccg, "_RESTRICTED_PRODUCTS", cap)
        steps[cap] = bccg.projected_cg(H, g, lo, hi)
    _plain_faces(monkeypatch)
    y_plain, side_plain = bccg.projected_cg(H, g, lo, hi)
    for y, side in steps.values():
        assert np.array_equal(side, side_plain)
        np.testing.assert_allclose(y, y_plain, rtol=0.0,
                                   atol=1e-9 * float(np.max(np.abs(y_plain))))


def test_the_projected_search_reads_its_trials_off_one_product():
    """WP-2315, 7th session: a trial's sᵀHs is assembled from H·w and H's
    block on the variables clipped at β = 1, and the search returns what a
    product a trial returns: here the same point to rounding, the same
    variables on their bound and the same trial count."""
    _, _, H, g, lo, hi = _paired_box_qp()
    y = np.full(len(g), 0.1)
    # four times the Newton step, so the model rises at β = 1 and 1/2
    w = 4.0 * np.linalg.solve(H + 1e-6 * np.eye(len(g)), g - H @ y)

    def per_trial(H, grad, y, w, lo, hi, budget):
        with np.errstate(divide="ignore", invalid="ignore"):
            reach = np.where(w > 0.0, (hi - y) / w,
                             np.where(w < 0.0, (lo - y) / w, np.inf))
        spent, beta = 0, 1.0
        while beta > float(np.min(reach)) and spent < budget:
            trial = np.clip(y + beta * w, lo, hi)
            s = trial - y
            gs = float(grad @ s)
            spent += 1
            if gs + 0.5 * float(s @ (H @ s)) <= bccg._CAUCHY_ARMIJO * gs:
                return trial, (w != 0.0) & ((trial <= lo) | (trial >= hi)), spent
            beta *= 0.5
        raise AssertionError("the reference reached the breakpoint")

    grad = H @ y - g
    point, hit, spent = bccg._projected_search(H, grad, y, w, lo, hi, 100)
    ref_point, ref_hit, ref_spent = per_trial(H, grad, y, w, lo, hi, 100)
    assert spent == ref_spent > 1 and np.array_equal(hit, ref_hit) and hit.any()
    np.testing.assert_allclose(point, ref_point, rtol=0.0, atol=1e-14)


def test_a_shifted_factor_is_not_reused():
    """A factor :func:`bccg._factor` had to shift is another matrix's, so a
    face inside it is factored afresh rather than solved through it."""
    J, _, _, _, _, _ = _paired_box_qp(n_pairs=60, seed=3)
    J = np.column_stack([J, J[:, 0]])   # one reflection twice
    H = J.T @ J
    n = H.shape[0]
    v = np.zeros(n)
    v[0], v[-1] = 1.0, -1.0
    H -= 0.5e-15 * float(H[0, 0]) * np.outer(v, v)
    faces = bccg._FaceFactors(H, None)
    full = np.ones(n, dtype=bool)
    assert faces.factor(full).shifted and faces.base is None
    part = full.copy()
    part[-1] = False
    assert not isinstance(faces.factor(part), bccg._Restricted)
