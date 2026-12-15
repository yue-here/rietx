"""WP-2351: the pseudo-Voigt convolved with a one-sided exponential truncated
at 0.001, of signed extent m (``model/profiles/tail.py``).

Verification only (Rule 2's gate).  The kernel against an independent
adaptive quadrature of the convolution, across both of its branches and
through m = 0; its partials against central differences; its area and its
first two cumulants against the kernel's analytic ones; the mirror between
m and −m; the Gauss rule's constants derived again.  All data synthetic.
The term is *not yet validated*: no independent measurement of an
instrument's line shape is held.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.integrate import quad

from rietx.model.profiles.pseudovoigt import pseudo_voigt, pseudo_voigt_basis
from rietx.model.profiles.tail import (
    _GAUSS_T,
    _GAUSS_W,
    TAIL_DECAY,
    TAIL_GAUSS_ORDER,
    TAIL_MEAN_FRACTION,
    TAIL_SERIES_RATIO,
    TAIL_TRUNCATION,
    _by_mask,
    _by_rows,
    _closed_derivs,
    _series_derivs,
    pv_tail,
    pv_tail_basis,
    pv_tail_derivs,
)

ETAS = (0.0, 0.5, 1.0)
GAMMA = 0.8


# ----------------------------------------------------------------------
# the kernel
# ----------------------------------------------------------------------
def _weight(t):
    return TAIL_DECAY * math.exp(-TAIL_DECAY * t) / (1.0 - TAIL_TRUNCATION)


def _tail_by_quad(x: float, gamma: float, eta: float, m: float) -> float:
    """∫₀¹ w(t)·pV(x − m·t) dt by adaptive quadrature, split where the
    integrand's peak falls inside the kernel."""
    if m == 0.0:
        return float(pseudo_voigt(np.array(x), gamma, eta))
    pts = []
    tc = x / m
    if 0.0 < tc < 1.0:
        pts = [tc]
    val, _err = quad(lambda t: _weight(t) * float(pseudo_voigt(np.array(x - m * t), gamma, eta)),
                     0.0, 1.0, points=pts or None, epsabs=0.0, epsrel=1e-13, limit=400)
    return val


@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("ratio", [-5.0, -1.0, -TAIL_SERIES_RATIO * (1 + 1e-6),
                                   -TAIL_SERIES_RATIO * (1 - 1e-6), -0.01, 1e-6,
                                   0.1, 0.5, 3.0])
def test_the_kernel_is_the_convolution(eta, ratio):
    """Ω_m against an adaptive quadrature of the convolution, on both
    branches and both signs, from 10 FWHM before the line to 10 past its
    tail: within 1e-11 of the peak.  (Both branches sit within 1e-14 of
    40-digit arithmetic, measured when the switch was set.)"""
    m = ratio * GAMMA
    x = np.linspace(min(m, 0.0) - 10 * GAMMA, max(m, 0.0) + 10 * GAMMA, 61)
    got = pv_tail(x, GAMMA, eta, m)
    want = np.array([_tail_by_quad(xi, GAMMA, eta, m) for xi in x])
    assert np.max(np.abs(got - want)) < 1e-11 * np.max(want)


@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("sign", [-1.0, 1.0])
def test_the_small_extent_switch_is_continuous(eta, sign):
    """At the switch and one ulp under it, Ω_m within 3e-13 of its peak and
    every partial within 3e-10 of its own: the switch moves no value by more
    than the closed form's own error there (∂Ω/∂m within 4.3e-11 of 40-digit
    arithmetic at η = 1, Ω within 1.4e-14; measured when the switch was set,
    and the branches' disagreement measured at up to 9e-14 and 1e-10)."""
    x = np.linspace(-6 * GAMMA, 6 * GAMMA, 241)
    at = sign * TAIL_SERIES_RATIO * GAMMA
    below = pv_tail_derivs(x, GAMMA, eta, np.nextafter(at, 0.0))
    above = pv_tail_derivs(x, GAMMA, eta, at)
    for k, bar in ((0, 3e-13), (1, 3e-10), (2, 3e-10), (3, 3e-10), (4, 3e-10)):
        scale = np.max(np.abs(above[k]))
        assert np.max(np.abs(above[k] - below[k])) < bar * scale, k


@pytest.mark.parametrize("eta", ETAS)
def test_zero_extent_is_the_pseudo_voigt_exactly(eta):
    """m = 0 draws pV in its basis arithmetic, bit for bit, and its partial
    in m is −⟨t⟩·∂pV/∂x: a tail first moves the line."""
    x = np.linspace(-5, 5, 101)
    assert np.array_equal(pv_tail(x, GAMMA, eta, 0.0), pseudo_voigt_basis(x, GAMMA, eta))
    assert np.array_equal(pv_tail_basis(x, GAMMA, eta, -0.3), pv_tail(x, GAMMA, eta, -0.3))
    om, dx, _dg, _de, dm = pv_tail_derivs(x, GAMMA, eta, 0.0)
    assert np.array_equal(om, pv_tail(x, GAMMA, eta, 0.0))
    assert np.allclose(dm, -TAIL_MEAN_FRACTION * dx, rtol=1e-14, atol=1e-16 * np.abs(dx).max())


@pytest.mark.parametrize("eta", [0.0, 0.5, 1.0])
def test_through_zero_is_continuous_and_finite(eta):
    """Extents straddling zero by a few ulp and by a part in a thousand of
    a FWHM: every value finite and Ω_m within a first-order step of pV."""
    x = np.linspace(-4, 4, 161)
    pv = pseudo_voigt_basis(x, GAMMA, eta)
    for m in (-1e-3 * GAMMA, -5e-324, 5e-324, 1e-3 * GAMMA):
        got = pv_tail_derivs(x, GAMMA, eta, m)
        assert all(np.all(np.isfinite(g)) for g in got)
        assert np.max(np.abs(got[0] - pv)) < 2e-3 * np.max(pv)


@pytest.mark.parametrize("eta", [0.1, 0.5, 0.9])
@pytest.mark.parametrize("m", [-4.0, -1.5, -0.3, -0.05, 0.02, 0.6])
def test_partials_match_central_differences(eta, m):
    x = np.linspace(min(m, 0.0) - 6, max(m, 0.0) + 6, 241)
    an = pv_tail_derivs(x, GAMMA, eta, m)
    h = 1e-6

    def f(dx=0.0, dg=0.0, de=0.0, dm=0.0):
        return pv_tail(x + dx, GAMMA + dg, eta + de, m + dm)

    for k, kw in ((1, "dx"), (2, "dg"), (3, "de"), (4, "dm")):
        fd = (f(**{kw: h}) - f(**{kw: -h})) / (2 * h)
        scale = np.max(np.abs(an[k]))
        assert np.max(np.abs(an[k] - fd)) < 1e-6 * scale, (kw, m)


@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("m", [0.0, -0.02, -1.0, 6.0])
def test_unit_area(eta, m):
    area, _ = quad(lambda s: float(pv_tail(np.array(s), GAMMA, eta, m)),
                   -np.inf, np.inf, points=None, epsabs=1e-13, limit=400)
    assert area == pytest.approx(1.0, abs=1e-9)


@pytest.mark.parametrize("m", [-2.0, -0.05, 0.7])
def test_cumulants_are_the_kernels_plus_the_lines(m):
    """On a Gaussian line, whose moments exist: the mean is m·⟨t⟩ and the
    variance σ² + m²·Var t, with ⟨t⟩ and ⟨t²⟩ the kernel's analytic
    moments (∫₀¹ tⁿ e^{−λt} dt in closed form)."""
    lam, e = TAIL_DECAY, TAIL_TRUNCATION
    z = (1.0 - e) / lam
    t1 = (1.0 / lam ** 2 - e * (1.0 / lam + 1.0 / lam ** 2)) / z
    t2 = (2.0 / lam ** 3 - e * (1.0 / lam + 2.0 / lam ** 2 + 2.0 / lam ** 3)) / z
    assert t1 == pytest.approx(TAIL_MEAN_FRACTION, rel=1e-14)
    sigma2 = GAMMA ** 2 / (8.0 * math.log(2.0))
    lo, hi = min(m, 0.0) - 12 * GAMMA, max(m, 0.0) + 12 * GAMMA
    pts = sorted({0.0, m})

    def moment(n):
        return quad(lambda s: s ** n * float(pv_tail(np.array(s), GAMMA, 0.0, m)),
                    lo, hi, points=pts, epsabs=1e-14, epsrel=1e-12, limit=400)[0]

    mean = moment(1)
    var = moment(2) - mean ** 2
    assert mean == pytest.approx(m * t1, rel=1e-9, abs=1e-12)
    assert var == pytest.approx(sigma2 + m * m * (t2 - t1 * t1), rel=1e-9)


@pytest.mark.parametrize("eta", ETAS)
def test_a_tail_and_its_mirror_are_one_shape(eta):
    """Ω_m(x) = Ω_{−m}(−x), bit for bit on both branches: pV is even, so
    the mirror is exact."""
    x = np.linspace(-3, 3, 121)
    for m in (0.05, 0.9):
        a = pv_tail_derivs(x, GAMMA, eta, m)
        b = pv_tail_derivs(-x, GAMMA, eta, -m)
        assert np.array_equal(a[0], b[0])
        assert np.array_equal(a[1], -b[1])
        assert np.array_equal(a[4], -b[4])


def _mixed_rows(n_rows=60, n_points=121):
    rng = np.random.default_rng(2351)
    gamma = rng.uniform(0.05, 0.9, (n_rows, 1))
    eta = rng.uniform(0.0, 1.0, (n_rows, 1))
    m = rng.uniform(-2.0, 0.5, (n_rows, 1))
    m[::5] = 0.0
    m[1::5] = -TAIL_SERIES_RATIO * gamma[1::5] * (1.0 + 1e-6)
    m[2::5] = TAIL_SERIES_RATIO * gamma[2::5] * (1.0 - 1e-6)
    x = np.linspace(-1.0, 1.0, n_points)[None, :] * (30.0 * gamma + 2.0 * np.abs(m))
    return x, gamma, eta, m


@pytest.mark.parametrize("fcj_shaped", [False, True])
def test_one_branch_per_row_is_the_mask_form_bit_for_bit(fcj_shaped):
    """numpy sends each row to its own branch; the traced backends evaluate
    both and select.  ``array_equal`` in Ω_m and all four partials, on the
    symmetric rows' shape and an FCJ bucket's."""
    x, gamma, eta, m = _mixed_rows()
    if fcj_shaped:
        nodes = np.linspace(-0.2, 0.2, 4)[None, :, None]
        x, gamma, eta, m = (x[:, None, :] - nodes, gamma[:, :, None],
                            eta[:, :, None], m[:, :, None])
    small = (np.abs(m) < TAIL_SERIES_RATIO * gamma).ravel()
    assert small.any() and not small.all()
    by_rows = _by_rows(_closed_derivs, _series_derivs, x, gamma, eta, m)
    assert by_rows is not None
    by_mask = _by_mask(_closed_derivs, _series_derivs, x, gamma, eta, m)
    got = pv_tail_derivs(x, gamma, eta, m)
    for k in range(5):
        assert np.array_equal(by_rows[k], by_mask[k]), k
        assert np.array_equal(got[k], by_mask[k]), k
        assert np.all(np.isfinite(got[k])), k
    assert np.array_equal(pv_tail(x, gamma, eta, m), by_mask[0])


def test_the_gauss_rule_is_the_kernels_own():
    """The six nodes and weights derived again in double precision, by the
    Stieltjes procedure on a 400-point Gauss–Legendre grid and Golub &
    Welsch's eigenproblem; and the rule integrates t^11 exactly."""
    n = TAIL_GAUSS_ORDER
    assert len(_GAUSS_T) == len(_GAUSS_W) == n
    g, gw = np.polynomial.legendre.leggauss(400)
    t = 0.5 * (g + 1.0)
    w = 0.5 * gw * np.array([_weight(ti) for ti in t])
    a, b = np.zeros(n), np.zeros(n)
    p_prev, p = np.zeros_like(t), np.ones_like(t)
    norm_prev = 1.0
    for k in range(n):
        norm = np.sum(w * p * p)
        a[k] = np.sum(w * t * p * p) / norm
        b[k] = norm / norm_prev if k else 0.0
        p_prev, p = p, (t - a[k]) * p - b[k] * p_prev
        norm_prev = norm
    jac = np.diag(a) + np.diag(np.sqrt(b[1:]), 1) + np.diag(np.sqrt(b[1:]), -1)
    nodes, vecs = np.linalg.eigh(jac)
    weights = vecs[0] ** 2 * np.sum(w)
    assert np.allclose(nodes, _GAUSS_T, rtol=0, atol=1e-13)
    assert np.allclose(weights, _GAUSS_W, rtol=0, atol=1e-13)
    assert sum(_GAUSS_W) == pytest.approx(1.0, abs=1e-15)
    exact = np.sum(w * t ** (2 * n - 1))
    assert sum(wk * tk ** (2 * n - 1) for tk, wk in zip(_GAUSS_T, _GAUSS_W)) == pytest.approx(exact, rel=1e-13)
