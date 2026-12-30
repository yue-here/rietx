"""The box-bounded quadratic by a primal-dual interior point (WP-2315).

:func:`.bccg.projected_cg` walks from face to face of the box.  Where the
block is ill-conditioned the walk fixes or frees one variable a face, or
meets a face its factor cannot solve, and it stops short of the minimiser.
A Pawley block is ill-conditioned wherever peaks overlap: with reflections
0.03° apart under peaks 0.2° wide, most of its directions are nearly flat.

An interior point does not visit faces.  Every variable stays off its bounds
until the end, and the barrier adds a positive number to the diagonal of each
bounded one, so the matrix factored is far better conditioned than the block.
The number of iterations hardly depends on the size or the conditioning.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
from scipy import sparse
from scipy.linalg import LinAlgError, cho_factor

from . import bccg

#: iterations before :func:`solve_box` gives up, each one factorisation.  A
#: cost bound: the answer is certified by its own gradient, and the caller
#: falls back.  *(Chosen: WP-2315, 2026-12-26 — 60, over the 13-29 measured.)*
_MAX_ITERATIONS = 60
#: the share of the way to the nearest bound one iteration may go, short of
#: it so every slack stays positive.  SciPy's TRF takes 0.995 here and Ipopt
#: 0.99 (``docs/practice.md``).  It moves the iteration count and not the
#: answer.  *(Chosen: WP-2315, 2026-12-26 — SciPy's.)*
_TO_THE_BOUND = 0.995


def _factor(H, barrier: np.ndarray):
    """The complete factor of H + diag(``barrier``), or ``None``.

    Two reflections at one position, neither near its bound, leave the sum
    singular to rounding.  The diagonal is then raised from rounding's own
    level, n·ε of H's unit diagonal, a hundredfold at a time.  The iteration
    reads its residual off H itself, so a raised diagonal bends the direction
    and leaves the answer alone."""
    n = len(barrier)
    raised = 0.0
    while raised < 1.0:
        diagonal = barrier + raised
        if sparse.issparse(H):
            factor = bccg._sparse_factor((H + sparse.diags(diagonal)).tocsc())
        else:
            M = np.array(H, dtype=np.float64)
            M[np.diag_indices(n)] += diagonal
            try:
                factor = bccg._Cholesky(cho_factor(M, overwrite_a=True,
                                                   check_finite=False))
            except LinAlgError:
                factor = None
        if factor is not None:
            return factor
        raised = max(100.0 * raised, n * np.finfo(np.float64).eps)
    return None


def solve_box(H, g: np.ndarray, lo: np.ndarray, hi: np.ndarray, *,
              check: Callable[[], None] | None = None
              ) -> tuple[np.ndarray, np.ndarray] | None:
    """Minimise ``½yᵀHy − gᵀy`` over ``lo ≤ y ≤ hi``, ``lo ≤ 0 ≤ hi``.

    ``H``, dense or ``scipy.sparse``, is symmetric positive semi-definite
    with a unit diagonal, damping aside.  The method is Mehrotra's
    predictor-corrector (Mehrotra, S. (1992). *SIAM J. Optim.* **2**,
    575-601), which Portugal, L. F., Júdice, J. J. & Vicente, L. N. (1994).
    *Math. Comp.* **63**, 625-643, ran through the normal equations on large
    non-negative least squares.  With s and z each bound's slack and multiplier, an
    iteration takes two Newton steps through one factor of ``H + Z/S``: one
    towards ``s·z = 0``, and one towards the ``s·z`` that step suggests, with
    its second-order error taken off.

    **The answer is certified as the walk's is.**  A variable whose slack is
    under its multiplier is put on its bound, and the point is returned once
    the gradient left over, on the free variables or into the box, is under
    :data:`.bccg._PCG_TOL` of ``g``.  ``None`` where that is not reached.

    **Where two reflections coincide** the minimisers form a face, and this
    lands near its middle, where a walk stops at the end it met first.  Their
    sum and ``½yᵀHy − gᵀy`` are the same at every point of it.

    Returns the step and which bound each variable is on, as
    :func:`.bccg.projected_cg` does.
    """
    n = len(g)
    has_lo, has_hi = np.isfinite(lo), np.isfinite(hi)
    # the two sides stacked: slack = sign·y − offset, all of them ≥ 0
    at = np.concatenate([np.flatnonzero(has_lo), np.flatnonzero(has_hi)])
    sign = np.concatenate([np.ones(int(has_lo.sum())), -np.ones(int(has_hi.sum()))])
    offset = np.concatenate([lo[has_lo], -hi[has_hi]])
    floor = bccg._PCG_TOL * float(np.linalg.norm(g))
    # g is the step's own size under a unit diagonal, so it sets how far
    # inside its bound each variable starts, and s·z starts equal throughout
    size = max(float(np.max(np.abs(g), initial=0.0)), np.finfo(np.float64).tiny)
    y = np.zeros(n)
    s = size - offset
    z = size * (size / s)

    def onto(values: np.ndarray) -> np.ndarray:
        return np.bincount(at, weights=values, minlength=n)

    def reach(v: np.ndarray, dv: np.ndarray) -> float:
        falling = dv < 0.0
        return float(np.min(-v[falling] / dv[falling], initial=np.inf))

    for _ in range(_MAX_ITERATIONS):
        if check is not None:
            check()
        pressed = s < z
        point = np.clip(y, lo, hi)
        point[at[pressed]] = (sign * offset)[pressed]
        side = np.zeros(n, dtype=np.int8)
        side[at[pressed]] = -sign[pressed]
        grad = H @ point - g
        left = np.where(side == 0, grad, side * np.maximum(side * grad, 0.0))
        if float(np.linalg.norm(left)) <= floor:
            return point, side
        factor = _factor(H, onto(z / s))
        if factor is None:
            return None
        dual = g - H @ y + onto(sign * z)
        primal = sign * y[at] - offset - s

        def newton(target: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
            """The step that solves the linearised conditions for z·ds + s·dz = target."""
            dy = factor.solve(dual + onto(sign * (target - z * primal) / s))
            ds = sign * dy[at] + primal
            return dy, ds, (target - z * ds) / s

        mu = float(s @ z) / len(s) if len(s) else 0.0
        dy, ds, dz = newton(-s * z)
        if len(s):
            alpha = min(1.0, reach(s, ds), reach(z, dz))
            left_over = float((s + alpha * ds) @ (z + alpha * dz)) / len(s)
            dy, ds, dz = newton((left_over / mu) ** 3 * mu - s * z - ds * dz)
        alpha = min(1.0, _TO_THE_BOUND * min(reach(s, ds), reach(z, dz)))
        y, s, z = y + alpha * dy, s + alpha * ds, z + alpha * dz
        if not np.all(np.isfinite(y)):
            return None
    return None
