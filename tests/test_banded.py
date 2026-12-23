"""``optimize.banded`` against the dense solve it replaced (WP-1335).

The oracle is ``np.linalg.lstsq`` on the whole design.  It is LAPACK's
``gelsd``, which discards every singular value at or under ``rcond`` of the
largest and returns the minimum-norm solution, so the cases that matter are
the ones where something is discarded.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx.optimize import lapack
from rietx.optimize.banded import _triangle, banded_lstsq

RCOND = 1e-6


def _peaks(centres, n_rows, fwhm=12.0, reach=40):
    """Each peak's Gaussian and its derivative by width, on its own window."""
    blocks = []
    for c in centres:
        lo, hi = max(int(c) - reach, 0), min(int(c) + reach + 1, n_rows)
        u = (np.arange(lo, hi) - c) / fwhm
        g = np.exp(-4 * np.log(2) * u * u)
        blocks.append((lo, np.stack([g, 8 * np.log(2) * u * u * g / fwhm], axis=1)))
    return blocks


def _dense(blocks, n_rows):
    a = np.zeros((n_rows, 2 * len(blocks)))
    for i, (lo, v) in enumerate(blocks):
        a[lo:lo + len(v), 2 * i:2 * i + 2] = v
    return a


def _case(name):
    rng = np.random.default_rng(5)
    if name == "separate":              # windows that share no row
        n, centres = 1200, np.arange(60, 1200, 120.0)
    elif name == "chained":             # each window overlaps its neighbours
        n, centres = 1500, rng.permutation(np.arange(20, 1480, 20.0))
    elif name == "coincident":          # two peaks at one place, and near ones
        n, centres = 600, np.array([200.0, 200.0, 201.0, 350.0, 350.001, 500.0])
    elif name == "crowded":             # ten peaks to a width, rank far short
        n, centres = 700, np.sort(rng.uniform(20, 680, 500))
    elif name == "wide":                # more columns than rows
        n, centres = 150, np.sort(rng.uniform(0, 150, 200))
    blocks = _peaks(centres, n)
    # column norms over several decades, as weak reflections have them
    low = -2 if name in ("separate", "chained") else -4
    scale = 10.0 ** rng.uniform(low, 1, len(blocks))
    return [(lo, v * s) for (lo, v), s in zip(blocks, scale, strict=True)], \
        rng.standard_normal(n) + 3.0, n


CASES = ["separate", "chained", "coincident", "crowded", "wide"]


@pytest.mark.parametrize("name", CASES)
def test_the_step_is_the_dense_minimum_norm_solution(name):
    blocks, b, n = _case(name)
    a = _dense(blocks, n)
    want, _, rank, s = np.linalg.lstsq(a, b, rcond=RCOND)
    # the fixture is the case its name says
    assert (rank < min(a.shape)) == (name in ("coincident", "crowded", "wide"))
    assert (a.shape[1] > n) == (name in ("crowded", "wide"))
    got = banded_lstsq(blocks, b, RCOND).ravel()
    # A backward error of eps·σ_max moves a solution kept down to 1e-6·σ_max
    # by eps·1e6 ≈ 2e-10 of itself, times a modest factor of the size
    assert np.linalg.norm(got - want) <= 1e-8 * np.linalg.norm(want)


@pytest.mark.parametrize("name", CASES)
def test_the_triangle_carries_the_designs_spectrum_and_its_right_side(name):
    """The identity behind the answer: RᵀR = AᵀA and Rᵀc = Aᵀb, so the
    singular values the cut reads are the design's."""
    blocks, b, n = _case(name)
    r, c, order = _triangle(blocks, b)
    a = _dense([blocks[i] for i in order], n)
    assert len(r) <= min(a.shape)
    np.testing.assert_allclose(r.T @ r, a.T @ a, atol=1e-12 * (a * a).sum())
    np.testing.assert_allclose(
        r.T @ c, a.T @ b, atol=1e-12 * np.linalg.norm(a) * np.linalg.norm(b))


def test_a_non_finite_column_is_lapacks_own_error():
    """``_strain_errors`` catches ``LinAlgError`` and no other (#225)."""
    blocks, b, _ = _case("chained")
    blocks[3][1][5, 0] = np.nan
    before = lapack.retries()
    with pytest.raises(np.linalg.LinAlgError):
        banded_lstsq(blocks, b, RCOND)
    assert lapack.retries() == before
