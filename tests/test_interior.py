"""The interior point that solves an overlapped Pawley block (WP-2315)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import sparse

from rietx.optimize import bccg, interior, lm
from tests.test_bccg import _banded_box_qp


def _overlapped(n: int, *, step: float = 0.15, noise_seed: int = 7):
    """A Pawley block of ``n`` peaks ``step`` widths (σ) apart, a third of
    them absent, scaled to a unit diagonal, each intensity bounded at zero.
    The step starts from a positive guess, so 0 is inside every bound."""
    rng = np.random.default_rng(noise_seed)
    centres = 5.0 + step * np.arange(n)
    x = np.arange(0.0, centres[-1] + 5.0, 0.1)
    J = np.exp(-0.5 * (x[:, None] - centres[None, :]) ** 2)
    J[J < 1e-9] = 0.0
    truth = np.where(rng.random(n) < 0.33, 0.0, rng.uniform(1.0, 20.0, n))
    r = J @ (truth - 5.0) + rng.standard_normal(len(x))
    d = np.linalg.norm(J, axis=0)
    J = sparse.csr_matrix(J / d)
    return (J.T @ J).tocsr(), J.T @ r, -5.0 * d, np.full(n, np.inf)


def _model(H, g, y):
    return 0.5 * float(y @ (H @ y)) - float(g @ y)


def _left(H, g, y, side):
    grad = H @ y - g
    return np.linalg.norm(np.where(side == 0, grad, side * np.maximum(side * grad, 0.0)))


def _counted(monkeypatch):
    calls = []
    real = interior._factor
    monkeypatch.setattr(interior, "_factor",
                        lambda *a: calls.append(1) or real(*a))
    return calls


@pytest.mark.parametrize("dense", [False, True])
def test_the_interior_point_agrees_with_a_walk_that_settles(dense):
    H, g, lo, hi = _banded_box_qp()
    hi = np.where(np.arange(len(g)) % 3, hi, 0.3)     # both sides bind
    H = H.toarray() if dense else H
    want, want_side = bccg.projected_cg(H, g, lo, hi, budget=200 * len(g))
    y, side = interior.solve_box(H, g, lo, hi)
    assert (side > 0).any() and (side < 0).any()
    assert np.array_equal(side, want_side)
    np.testing.assert_allclose(y, want, atol=1e-7 * np.max(np.abs(want)))
    assert np.all(y[side < 0] == lo[side < 0]) and np.all(y[side > 0] == hi[side > 0])


@pytest.mark.parametrize("n", [150, 300, 600])
@pytest.mark.parametrize("dense", [False, True])
def test_an_overlapped_block_is_solved_in_a_count_that_does_not_grow(
        monkeypatch, n, dense):
    """The walk stops short here and says so.  The interior point reaches the
    minimiser in a number of factorisations that hardly depends on the size."""
    H, g, lo, hi = _overlapped(n)
    H = H.toarray() if dense else H
    with pytest.raises(bccg.Unsettled):
        bccg.projected_cg(H, g, lo, hi, must_settle=True)
    short, _ = bccg.projected_cg(H, g, lo, hi)
    calls = _counted(monkeypatch)
    y, side = interior.solve_box(H, g, lo, hi)
    assert len(calls) <= 30
    assert np.all((y >= lo) & (y <= hi)) and (side < 0).any()
    assert _left(H, g, y, side) <= bccg._PCG_TOL * np.linalg.norm(g)
    assert _model(H, g, y) <= _model(H, g, short)


def test_the_flag_changes_no_walk_that_settles():
    H, g, lo, hi = _banded_box_qp()
    for A in (H, H.toarray()):
        plain, told = (bccg.projected_cg(A, g, lo, hi, must_settle=m)
                       for m in (False, True))
        assert np.array_equal(plain[0], told[0]) and np.array_equal(plain[1], told[1])


@pytest.mark.parametrize("dense", [False, True])
def test_two_coincident_reflections_carry_their_sum(dense):
    """A split the data cannot see is free, and the sum is the answer the
    pair merged into one column gives."""
    H, g, lo, hi = _banded_box_qp()
    n = len(g)
    one, _ = interior.solve_box(H, g, lo, hi)
    k = int(np.argmax(one))
    P = sparse.csr_matrix(sparse.vstack([sparse.eye(n), sparse.eye(n).tocsr()[[k]]]))
    H2 = (P @ H @ P.T).tocsr()
    two, side = interior.solve_box(H2.toarray() if dense else H2, P @ g,
                                   np.append(lo, lo[k]), np.append(hi, hi[k]))
    assert two[k] + two[-1] == pytest.approx(one[k], rel=1e-7)
    np.testing.assert_allclose(np.delete(two[:-1], k), np.delete(one, k),
                               atol=1e-7 * np.max(one))


def test_a_cancel_is_read_at_every_iteration():
    H, g, lo, hi = _overlapped(150)
    seen = []

    def check():
        seen.append(1)
        if len(seen) == 3:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        interior.solve_box(H, g, lo, hi, check=check)
    assert len(seen) == 3


def test_the_step_takes_the_interior_point_only_where_the_walk_stops_short(monkeypatch):
    asked = []
    real = interior.solve_box
    monkeypatch.setattr(interior, "solve_box",
                        lambda *a, **k: asked.append(1) or real(*a, **k))
    H, g, lo, hi = _banded_box_qp()
    lm._solve_step(H, g, 0.0, np.zeros(len(g)), lo, hi, n_rows=2000)
    assert not asked
    H, g, lo, hi = _overlapped(300)
    step, side = lm._solve_step(H, g, 0.0, np.zeros(300), lo, hi, n_rows=2000)
    assert len(asked) == 1
    assert _left(H, g, step, side) <= 1e-9 * np.linalg.norm(g)
    # and where the interior point declines, the walk's own step is the answer
    monkeypatch.setattr(interior, "solve_box", lambda *a, **k: None)
    walk, _ = lm._solve_step(H, g, 0.0, np.zeros(300), lo, hi, n_rows=2000)
    assert _model(H, g, step) < _model(H, g, walk) < 0.0
