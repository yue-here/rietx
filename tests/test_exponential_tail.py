"""WP-2351: the pseudo-Voigt convolved with a one-sided exponential truncated
at 0.001, of signed extent m (``model/profiles/tail.py``).

Verification only (Rule 2's gate).  The kernel against an independent
adaptive quadrature of the convolution, across both of its branches and
through m = 0; its partials against central differences; its area and its
first two cumulants against the kernel's analytic ones; the mirror between
m and −m; the Gauss rule's constants derived again.  Then the model under
the instrument's ``tail_extent`` equation: the off state's arithmetic, the
drawn pattern against the kernel, the extent read per line at the drawn
angle, a shift beside it, the refusals, the Jacobian columns against finite
differences of the residual, and the windows.  All data synthetic.
The term is *not yet validated*: no independent measurement of an
instrument's line shape is held.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from pydantic import ValidationError
from scipy.integrate import quad

import rietx as rx
from rietx.model import compiled
from rietx.model import forward as forward_module
from rietx.model.forward import WINDOW_AREA_TOL, compile_model, window_loss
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
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.optimize.statistics import count_unique_reflections, effective_observations
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from tests.test_schemas import make_lab6
from tests.test_v02_core import ANALYTIC_FAMILIES, _lab_state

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


# ----------------------------------------------------------------------
# the model: the instrument's ``tail_extent`` equation (forward)
# ----------------------------------------------------------------------
# The forward model only: every Jacobian column here is checked against
# central differences of the residual, and none is the exact tail column
# (a later item of WP-2351).  A tail extent is a fifth per-peak scalar the
# peak chain differences beside the box's slot, so the chained columns are
# held to the same bar as the box's (``test_monochromator_box.py``).


def _equation(target, expression, **coefficients) -> rx.PeakEquation:
    return rx.PeakEquation(target=target, expression=expression,
                           coefficients={k: Parameter(value=v)
                                         for k, v in coefficients.items()})


def _tailed(expression="m0", *, hi=None, **coefficients):
    """The lab state (TCHZ, FCJ, Kα doublet) with an instrument tail; ``hi``
    cuts the pattern there, for the finite-difference checks (the closed
    form's E₁ costs about a second a residual over the whole pattern)."""
    structure, ins, pattern = _lab_state()
    ins.peak_equations = [_equation("tail_extent", expression,
                                    **(coefficients or {"m0": -0.3}))]
    if hi is not None:
        keep = np.asarray(pattern.two_theta) < hi
        pattern = rx.PatternData(
            two_theta=np.asarray(pattern.two_theta)[keep].tolist(),
            intensity=np.asarray(pattern.intensity)[keep].tolist())
    return structure, ins, pattern


def _model(ins, structure, pattern, frees=(), mode="rietveld"):
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in frees:
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode=mode,
                          moving_paths=set(table.moving_paths))
    return model, table


def _assert_columns_match_fd(model, table, bar=1e-5):
    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    for c, path in enumerate(table.free_paths):
        h = 1e-6 * max(1.0, abs(theta[c]))
        tp, tm = theta.copy(), theta.copy()
        tp[c] += h
        tm[c] -= h
        fd = (residual(tp) - residual(tm)) / (2 * h)
        scale = np.linalg.norm(fd)
        assert np.all(np.isfinite(fd)) and scale > 0, f"{path}: dead FD column"
        err = np.linalg.norm(J[:, c] - fd) / scale
        assert err < bar, f"{path}: analytic vs FD column ({err:.2e})"


TAIL_PATHS = ("instrument.peak_equations.0.m0", "instrument.peak_equations.0.m1")
#: the model checks' pattern ends here: LaB6's first five reflections, each
#: a Kα doublet, which keeps a tail's sign change in range.  The closed
#: form's E₁ costs about 0.1 s a residual per reflection under FCJ's nodes
#: (``profiles.tof.scaled_exp1``), so the checks keep few
FD_HI = 50.0
AXIAL = ("instrument.geometry.axial_sl", "instrument.geometry.axial_hl")


@pytest.mark.parametrize("tier", [False, True], ids=["numpy", "compiled"])
def test_no_tail_equation_runs_no_tail_code(tier, monkeypatch):
    """The off state is the earlier arithmetic: with no ``tail_extent``
    declared, no profile site reaches ``profiles.tail`` (each entry point is
    poisoned, the compile's and the census's ``tailed_fwhm`` among them),
    ``tail_extents`` answers ``None``, and the residual and the
    analytic Jacobian are array_equal to the same state compiled with the
    poison lifted, on either tier.  An instrument ``shift`` equation alone
    compiles no tail either."""
    was = compiled.set_enabled(tier)
    try:
        structure, ins, pattern = _lab_state()
        ref_model, ref_table = _model(ins, structure, pattern, ANALYTIC_FAMILIES)
        theta = ref_table.x0()
        r_ref = _make_residual(ref_model, ref_table)(theta)
        j_ref = _make_jacobian(ref_model, ref_table)(theta)

        def poison(*_a, **_k):
            raise AssertionError("profiles.tail reached with no tail declared")

        for name in ("pv_tail", "pv_tail_basis", "pv_tail_derivs", "tailed_fwhm"):
            monkeypatch.setattr(forward_module, name, poison)
        structure2, ins2, pattern2 = _lab_state()
        model, table = _model(ins2, structure2, pattern2, ANALYTIC_FAMILIES)
        assert model.inst_tail is None
        v = table.decode(theta)
        assert model.tail_extents(v, model.phase_peaks(0, v)) is None
        # the census's interval reads no tailed width either (WP-2351)
        assert effective_observations(model, v) is not None
        assert np.array_equal(_make_residual(model, table)(theta), r_ref)
        assert np.array_equal(_make_jacobian(model, table)(theta), j_ref)
        ins2.peak_equations = [_equation("shift", "z0", z0=0.01)]
        shifted, _ = _model(ins2, structure2, pattern2)
        assert shifted.inst_tail is None and shifted.inst_shift is not None
    finally:
        compiled.set_enabled(was)


def test_a_constant_tail_draws_the_kernel_at_each_reflection():
    """m0 = -0.3 everywhere: with FCJ off, the phase is Σ I_k·Ω_m(x − pos_k)
    built from ``pv_tail`` directly on each frozen window, and its area is
    the untailed phase's (the kernel has unit area)."""
    structure, ins, pattern = _tailed(m0=-0.3)
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = 0.0
    model, table = _model(ins, structure, pattern)
    v = table.decode(table.x0())
    peaks = model.phase_peaks(0, v)
    tails = model.tail_extents(v, peaks)
    cp = model.phases[0]
    hand = np.zeros(len(model.tt))
    for il, (pos, gamma, eta, inten) in enumerate(peaks):
        assert np.all(tails[il][np.isfinite(pos)] == -0.3)
        for k in range(len(pos)):
            i0, i1 = int(cp.win[il, k, 0]), int(cp.win[il, k, 1])
            if i1 <= i0 or not np.isfinite(pos[k]):
                continue
            hand[i0:i1] += inten[k] * pv_tail(model.tt[i0:i1] - pos[k], gamma[k],
                                              eta[k], -0.3)
    got = model.phase_component(0, v)
    assert np.max(np.abs(got - hand)) <= 1e-13 * np.max(hand)
    # the tail puts intensity below each line: the drawn centroid moves down
    structure0, ins0, _ = _lab_state()
    ins0.geometry.axial_sl.value = ins0.geometry.axial_hl.value = 0.0
    plain, table0 = _model(ins0, structure0, pattern)
    y0 = plain.phase_component(0, table0.decode(table0.x0()))
    tt = np.asarray(model.tt)
    inside = (tt > 25.0) & (tt < 115.0)
    assert np.sum(got[inside]) == pytest.approx(np.sum(y0[inside]), rel=2e-3)
    assert np.sum(tt * got) / np.sum(got) < np.sum(tt * y0) / np.sum(y0)


@pytest.mark.parametrize("expression", ["m0", "m0*sin(2*theta)"])
def test_batched_forward_is_the_per_reflection_loop(expression):
    """The batched planes and the scalar loop (the traced backends' path)
    draw one pattern, FCJ ∘ tail included."""
    structure, ins, pattern = _tailed(expression, hi=FD_HI, m0=-0.4)
    model, table = _model(ins, structure, pattern)
    assert model.phases[0].fcj_n.any()
    v = table.decode(table.x0())
    batched = model.phase_component(0, v)
    loop = model._phase_component_scalar(0, v)
    assert np.max(np.abs(batched - loop)) < 1e-13 * np.max(np.abs(loop))


def test_the_extent_reads_each_lines_drawn_angle():
    """An extent in ``two_theta`` and ``theta`` is read at the position each
    emission line is drawn at, Kα2 its own, and follows the zero."""
    structure, ins, pattern = _tailed("m0*two_theta + m1*sin(theta)",
                                      m0=-4e-3, m1=-0.1)
    model, table = _model(ins, structure, pattern)
    v = table.decode(table.x0())
    peaks = model.phase_peaks(0, v)
    assert len(peaks) == 2
    tails = model.tail_extents(v, peaks)
    for (pos, *_), m in zip(peaks, tails, strict=True):
        ok = np.isfinite(pos)
        want = -4e-3 * pos[ok] - 0.1 * np.sin(np.radians(0.5 * pos[ok]))
        assert np.array_equal(m[ok], want)
    assert not np.array_equal(tails[0], tails[1])
    v2 = dict(v, **{"instrument.zero_shift": v["instrument.zero_shift"] + 0.2})
    peaks2 = model.phase_peaks(0, v2)
    moved = model.tail_extents(v2, peaks2)[0]
    ok = np.isfinite(peaks2[0][0])
    assert np.allclose(moved[ok] - tails[0][ok], -4e-3 * 0.2
                       - 0.1 * (np.sin(np.radians(0.5 * peaks2[0][0][ok]))
                                - np.sin(np.radians(0.5 * peaks[0][0][ok]))),
                       rtol=0, atol=1e-15)


def test_a_shift_and_a_tail_act_together():
    """One instrument may carry both: the shift moves every line (as the
    zero does, to the bit) and the tail draws on the moved line."""
    structure, ins, pattern = _tailed(hi=FD_HI, m0=-0.3)
    ins.zero_shift.value = 0.0
    ins.peak_equations = [_equation("shift", "z0", z0=0.05),
                          *ins.peak_equations]
    model, table = _model(ins, structure, pattern)
    assert model.inst_shift is not None and model.inst_tail is not None
    twin_s, twin_i, _ = _tailed(m0=-0.3)
    twin_i.zero_shift.value = 0.05
    twin, twin_table = _model(twin_i, twin_s, pattern)
    v, tv = table.decode(table.x0()), twin_table.decode(twin_table.x0())
    for (p, *_), (q, *_) in zip(model.phase_peaks(0, v), twin.phase_peaks(0, tv),
                                strict=True):
        assert np.allclose(p, q, rtol=0, atol=1e-12)
    y, y_twin = model.evaluate(v), twin.evaluate(tv)
    assert np.max(np.abs(y - y_twin)) < 1e-10 * np.max(np.abs(y_twin))
    untailed_s, untailed_i, _ = _lab_state()
    untailed_i.zero_shift.value = 0.05
    untailed, ut = _model(untailed_i, untailed_s, pattern)
    assert np.max(np.abs(y - untailed.evaluate(ut.decode(ut.x0())))) > 1e-2 * np.max(y)


def test_a_box_beside_a_tail_is_refused():
    structure, ins, pattern = _tailed()
    ins.profile.box_a = Parameter(value=0.05)
    with pytest.raises(ValueError, match="no closed form here convolves") as err:
        _model(ins, structure, pattern)
    assert "box_a and box_b to None" in str(err.value)
    assert "remove the tail_extent equation" in str(err.value)


def test_voigt_with_a_tail_is_refused():
    structure, ins, pattern = _tailed()
    ins.profile.shape = "voigt"
    with pytest.raises(ValueError, match="shape='tchz_pv'"):
        _model(ins, structure, pattern)


def test_a_phase_tail_is_refused():
    phase = make_lab6().phases[0]
    data = {**phase.model_dump(mode="json"),
            "peak_equations": [_equation("tail_extent", "m0", m0=-0.1)
                               .model_dump(mode="json")]}
    with pytest.raises(ValidationError, match="belongs to the instrument"):
        type(phase).model_validate(data)


def test_an_instrument_tail_reads_the_angle_alone():
    data = rx.Instrument.bragg_brentano().model_dump(mode="json")
    data["peak_equations"] = [_equation("tail_extent", "a*l", a=0.1)
                              .model_dump(mode="json")]
    with pytest.raises(ValidationError, match="belong to a phase's reflections"):
        rx.Instrument.model_validate(data)
    data["peak_equations"] = [_equation("tail_extent", "a", a=0.1)
                              .model_dump(mode="json")] * 2
    with pytest.raises(ValidationError, match="two equations"):
        rx.Instrument.model_validate(data)


def test_a_live_tail_reached_without_its_extents_raises():
    structure, ins, pattern = _tailed()
    model, _ = _model(ins, structure, pattern)
    with pytest.raises(AssertionError, match="no tail extent was passed"):
        model.profile_at(np.linspace(-1, 1, 5), 0.1, 0.5)


def test_tail_columns_alone_are_live_and_match_fd():
    """The silent-zero trap: the tail's coefficients move only the extent,
    so a chain that missed the fifth scalar would leave both columns
    exactly zero.  Through zero too: m1·cos θ puts m's sign change at
    2θ ≈ 41°, inside the pattern."""
    structure, ins, pattern = _tailed("m0 + m1*cos(theta)", hi=FD_HI, m0=-0.3,
                                      m1=0.32)
    model, table = _model(ins, structure, pattern, TAIL_PATHS)
    _assert_columns_match_fd(model, table)


def test_every_analytic_column_matches_fd_with_a_tail_live():
    """u..y, the zero, the cell, displacement, transparency, a line weight
    and the tail's own two coefficients, on a TCHZ Kα-doublet state whose
    extent reads the drawn angle: every position column also moves the
    extent, and the chain carries it.  FCJ is off here and on in the next
    test, which frees the apertures."""
    structure, ins, pattern = _tailed("m0 + m1*tan(theta)", hi=FD_HI, m0=-0.05,
                                      m1=-0.2)
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = 0.0
    frees = [p for p in ANALYTIC_FAMILIES if p not in AXIAL]
    model, table = _model(ins, structure, pattern, [*frees, *TAIL_PATHS])
    _assert_columns_match_fd(model, table)


def test_the_axial_and_position_columns_match_fd_under_fcj_and_a_tail():
    """FCJ ∘ tail: the apertures' node-difference columns, the cell and the
    zero, and the tail's coefficient, each against FD."""
    structure, ins, pattern = _tailed("m0 + m1*tan(theta)", hi=FD_HI, m0=-0.05,
                                      m1=-0.2)
    ins.geometry.axial_sl.value, ins.geometry.axial_hl.value = 0.012, 0.008
    model, table = _model(ins, structure, pattern,
                          [*AXIAL, "phases.0.cell.a", "instrument.zero_shift",
                           TAIL_PATHS[1]])
    assert model.phases[0].fcj_n.any()
    _assert_columns_match_fd(model, table)


def test_an_instrument_shift_column_declines_its_exact_form_under_a_tail():
    """The exact instrument-shift column carries ∂pos alone, and a tail read
    at the drawn angle moves with the shift: the exact form declines and the
    chain's column matches FD."""
    structure, ins, pattern = _tailed("m1*tan(theta)", hi=FD_HI, m1=-0.3)
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = 0.0
    ins.peak_equations = [_equation("shift", "z0*cos(theta)", z0=0.02),
                          *ins.peak_equations]
    model, table = _model(ins, structure, pattern,
                          ["instrument.peak_equations.0.z0",
                           "instrument.peak_equations.1.m1", "phases.0.cell.a"])
    v = table.decode(table.x0())
    assert model.instrument_equation_partials(v, "instrument.peak_equations.0.z0") is None
    _assert_columns_match_fd(model, table)


def test_a_phase_shift_column_declines_its_exact_form_under_a_tail():
    """The phase twin: a phase's own ``shift`` moves the angle the tail is
    read at, so ∂position alone is a short column there too."""
    structure, ins, pattern = _tailed("m1*tan(theta)", hi=FD_HI, m1=-0.3)
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = 0.0
    structure.phases[0].peak_equations = [_equation("shift", "z0*cos(theta)", z0=0.02)]
    path = "phases.0.peak_equations.0.z0"
    model, table = _model(ins, structure, pattern, [path])
    assert model.peak_equation_partials(0, table.decode(table.x0()), path) is None
    _assert_columns_match_fd(model, table)


def test_the_batched_cell_and_width_columns_carry_the_tail(monkeypatch):
    """WP-1945's column batch builds a cell or width column's per-peak
    scalars in one broadcast; with the tail live it must carry the extent
    in the fifth slot.  Held to the per-column bytes."""
    from tests.test_batched_columns import _assert_bytes, _both
    structure, ins, pattern = _tailed("m0 + m1*tan(theta)", hi=FD_HI, m0=-0.05,
                                      m1=-0.2)
    was = compiled.set_enabled(False)
    try:
        model, table = _model(ins, structure, pattern,
                              [*ANALYTIC_FAMILIES, *TAIL_PATHS])
        batched, oracle, sizes = _both(model, table, monkeypatch)
    finally:
        compiled.set_enabled(was)
    assert sizes and sizes[0] >= 2, "no column took the batch"
    _assert_bytes(batched, oracle, table)


def test_the_window_keeps_a_long_tail():
    """m = -0.6°, several FWHM: the frozen windows grow by |m| and drop no
    more than the compile's tolerance; the windows are wider than the
    untailed model's by about |m| each way, and ``window_sizing``'s
    half-widths by |m| exactly."""
    from rietx.model.forward import window_sizing

    structure, ins, pattern = _tailed(hi=80.0, m0=-0.6)
    model, table = _model(ins, structure, pattern)
    v = table.decode(table.x0())
    loss = window_loss(model, v)
    assert loss is not None and loss < WINDOW_AREA_TOL
    structure0, ins0, _ = _lab_state()
    plain, table0 = _model(ins0, structure0, pattern)
    ((_, _, half),) = window_sizing(model, v)
    ((_, _, half0),) = window_sizing(plain, table0.decode(table0.x0()))
    finite = np.isfinite(half0)
    assert finite.sum() >= 10
    assert np.allclose((half - half0)[finite], 0.6, rtol=0.0, atol=1e-12)
    step = float(model.tt[1] - model.tt[0])
    win, win0 = model.phases[0].win, plain.phases[0].win
    grown = (np.diff(win, axis=-1) - np.diff(win0, axis=-1))[..., 0]
    # windows the grid's ends do not clip
    inner = ((win0[..., 1] > win0[..., 0]) & (win[..., 0] > 0)
             & (win[..., 1] < len(model.tt)))
    assert inner.sum() >= 10
    assert np.all(grown[inner] >= 2 * 0.6 / step - 2)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_extraction_modes_draw_the_tail(mode):
    """The Le Bail partition and the Pawley block draw the tailed line too:
    a cycle runs, the curves are finite, and the census counts the same
    reflections with the tail as without."""
    structure, ins, pattern = _tailed(hi=FD_HI, m0=-0.3)
    model, table = _model(ins, structure, pattern, mode=mode)
    v = table.decode(table.x0())
    if mode == "lebail":
        model.lebail_update(v, n_cycles=1)
    y = model.evaluate(v)
    assert np.all(np.isfinite(y)) and np.max(y) > 0.0
    structure0, ins0, _ = _lab_state()
    plain, t0 = _model(ins0, structure0, pattern, mode=mode)
    v0 = t0.decode(t0.x0())
    assert count_unique_reflections(model, v) == count_unique_reflections(plain, v0)
    m_tail = effective_observations(model, v)
    assert m_tail is not None and 0.0 < m_tail <= count_unique_reflections(model, v)


def test_a_flight_time_bank_refuses_a_tail():
    from rietx.model.forward_tof import compile_tof_model
    from tests.test_forward_tof import bank, blank_pattern, silicon
    ins = bank()
    ins.peak_equations = [_equation("tail_extent", "m0", m0=-0.1)]
    with pytest.raises(ValueError, match="declares a tail_extent"):
        compile_tof_model(silicon(), ins, blank_pattern())


def test_the_numpy_e1_is_the_mask_form_bit_for_bit():
    """``profiles.tof.scaled_exp1`` on numpy runs each element through its
    own branch and drops it from the continued fraction once converged
    (WP-2351, a 3-5× cheaper tail); every value is the mask form's, the
    traced backends' path, ``array_equal`` across both branches, their
    boundary and the far field, in any array shape."""
    from rietx.model.profiles import tof

    rng = np.random.default_rng(2351)
    z = (rng.uniform(-300.0, 300.0, 19998)
         + 1j * 10.0 ** rng.uniform(-4.0, 2.0, 19998))
    edge = np.array([1e-3 + 1e-9j, 4.0 + 1e-12j, 60.0 + 1.0j, -7.9 + 0.1j,
                     -30.0 + 1e-3j, 2.0 - 2.0j])
    z = np.concatenate([z, edge]).reshape(-1, 2, 3)
    got = tof._scaled_exp1_numpy(z)
    assert got.shape == z.shape
    assert np.array_equal(got, tof._scaled_exp1_mask(z))
    assert np.array_equal(tof.scaled_exp1(z), got)


def test_a_line_beyond_the_range_whose_tail_reaches_in_is_generated():
    """A reflection drawn past the range's high edge reaches |m| back into it
    on a low-angle tail, so the reflection list widens by that reach: LaB6
    cut at 42.6° keeps its 43.5° line under m = −1.5°, and drops it with no
    tail (its plain window ends near 43.1°)."""
    def positions(structure, ins, pattern):
        model, table = _model(ins, structure, pattern)
        v = table.decode(table.x0())
        return np.asarray(model.phase_peaks(0, v)[0], dtype=np.float64)

    structure, ins, pattern = _tailed(hi=42.6, m0=-1.5)
    tailed = positions(structure, ins, pattern)
    ins.peak_equations = []
    plain = positions(structure, ins, pattern)
    assert np.any(np.abs(tailed - 43.5) < 0.2)
    assert not np.any(np.abs(plain - 43.5) < 0.2)


def test_the_magnetic_line_report_draws_with_a_tail_live():
    """``report.magnetic``'s per-line profile is given each line's tail
    extent (and box width) at the drawn peaks, so the line-shift census runs
    on a model with the instrument's tail live rather than tripping the
    "no tail extent was passed" guard."""
    from rietx.report.magnetic import _line_shifts
    from tests import _synthetic_crsbr as G

    ins = G.instrument()
    ins.peak_equations = [_equation("tail_extent", "m0", m0=-0.05)]
    structure = rx.Structure(phases=[G.child_phase()])
    blank = G.blank()
    keep = np.asarray(blank.two_theta) < 40.0
    pattern = rx.PatternData(
        two_theta=np.asarray(blank.two_theta)[keep].tolist(),
        intensity=np.ones(int(keep.sum())).tolist())
    model, table = _model(ins, structure, pattern)
    assert model.inst_tail is not None
    values = table.decode(table.x0())
    r = np.asarray(model.y_obs) - np.asarray(model.evaluate(values))
    lines = _line_shifts(model, values, r, np.asarray(model.sigma))
    assert lines and all(np.isfinite(row[1]) for row in lines)


def _tail_columns(model, table):
    """Each tail coefficient's exact column and the chain's, unweighted."""
    from rietx.optimize.least_squares import (
        _instrument_equation_column,
        _peak_chain_column,
    )
    theta = table.x0()
    values = table.decode(theta)
    bases = model.derivative_bases(values)
    out = {}
    for c, path in enumerate(table.free_paths):
        if not path.startswith("instrument.peak_equations."):
            continue
        exact = _instrument_equation_column(model, bases, values, path)
        chain = _peak_chain_column(model, table, bases, theta, values, c, path)
        out[path] = (exact, chain)
    return out


@pytest.mark.parametrize("expression", ["m0 + m1*cos(theta)",
                                        "m0*F(two_theta) + m1*tan(theta)"])
def test_a_tail_coefficient_takes_the_exact_column(expression, monkeypatch):
    """∂y/∂c = Σ I·(∂m/∂c)·∂Ω/∂m: the exact branch answers for each tail
    coefficient, agrees with the chain's difference of the extent to the
    chain's own step error, and is what the Jacobian uses — with the chain
    poisoned for those paths, every column still matches FD.  The second
    expression reads a table, whose segment slope the gradient carries;
    the first puts m's sign change inside the pattern."""
    from rietx.optimize import least_squares as ls
    nodes = np.arange(10.0, 60.0, 2.5)
    structure, ins, pattern = _tailed(hi=FD_HI)
    # the tables first: an equation naming a table the instrument lacks is
    # refused on assignment
    ins.tables = {"F": rx.Table1D(
        nodes=nodes.tolist(),
        values=(1.0 + 0.4 * np.sin(np.radians(nodes))).tolist())}
    ins.peak_equations = [_equation("tail_extent", expression, m0=-0.3, m1=0.32)]
    model, table = _model(ins, structure, pattern, [*TAIL_PATHS, "phases.0.cell.a"])
    cols = _tail_columns(model, table)
    assert set(cols) == set(TAIL_PATHS)
    for path, (exact, chain) in cols.items():
        assert exact is not None, path
        scale = np.linalg.norm(exact)
        assert scale > 0, f"{path}: the exact column is zero"
        assert np.linalg.norm(exact - chain) / scale < 1e-6, path

    real = ls._peak_chain_column

    def poisoned(model, table, bases, theta, values, c, path, *a, **k):
        assert path not in TAIL_PATHS, f"{path} took the chain"
        return real(model, table, bases, theta, values, c, path, *a, **k)

    monkeypatch.setattr(ls, "_peak_chain_column", poisoned)
    _assert_columns_match_fd(model, table)


def test_the_tail_column_is_sized_by_the_points_not_the_two_theta_axis():
    """The tail's exact column sized its answer by ``len(model.tt)``, where its
    siblings read ``model.n_points`` (#2018, round 4): the same column on a
    constant-wavelength model, and an ``AttributeError`` on one with no 2θ
    axis."""
    from rietx.optimize.least_squares import _instrument_equation_column
    from tests.test_peak_equations import _SizedByPoints

    structure, ins, pattern = _tailed(hi=FD_HI)
    model, table = _model(ins, structure, pattern, TAIL_PATHS[:1])
    values = table.decode(table.x0())
    bases = model.derivative_bases(values)
    plain = _instrument_equation_column(model, bases, values, TAIL_PATHS[0])
    assert plain is not None and np.linalg.norm(plain) > 0.0
    got = _instrument_equation_column(_SizedByPoints(model), bases, values,
                                      TAIL_PATHS[0])
    assert got is not None and len(got) == model.n_points
    assert np.array_equal(got, plain)


def test_the_exact_tail_column_declines_beside_a_magnetic_family():
    """A phase drawing its magnetic component on its own family has a second
    set of positions the nuclear planes do not hold, so the exact column
    declines (``None``) and the chain takes it."""
    from rietx.optimize.least_squares import _instrument_equation_column
    from tests.test_magnetic_width import _mnf2

    structure = rx.Structure(phases=[_mnf2(size=0.20, strain=0.08)])
    ins = rx.Instrument.constant_wavelength_neutron(2.4)
    ins.peak_equations = [_equation("tail_extent", "m0", m0=-0.05)]
    grid = np.arange(8.0, 60.0, 0.05)
    pattern = rx.PatternData(two_theta=grid.tolist(),
                             intensity=np.ones_like(grid).tolist())
    model, table = _model(ins, structure, pattern,
                          ["instrument.peak_equations.0.m0",
                           "phases.0.magnetic_lor_size"])
    assert model.mag_split(0)
    values = table.decode(table.x0())
    assert _instrument_equation_column(
        model, model.derivative_bases(values), values,
        "instrument.peak_equations.0.m0") is None


def _neutron_tailed(tail: bool):
    structure = make_lab6()
    ins = rx.Instrument.constant_wavelength_neutron(1.5)
    if tail:
        ins.peak_equations = [_equation("tail_extent", "m0", m0=-0.2)]
    return structure, ins


def test_foreign_profile_writers_refuse_a_tail(tmp_path):
    """TOPAS and FullProf would state symmetric lines where rietx draws
    tailed ones, so both refuse, as they refuse the box; without the
    equation both write as before."""
    from rietx.io.projects.fullprof import write_fullprof_pcr
    from rietx.io.projects.topas_input import from_structure_refined
    structure, ins = _neutron_tailed(True)
    with pytest.raises(ValueError, match="tail_extent"):
        write_fullprof_pcr(structure, tmp_path / "x.pcr", instrument=ins)
    with pytest.raises(ValueError, match="tail_extent"):
        from_structure_refined(structure, instrument=ins)
    structure, ins = _neutron_tailed(False)
    write_fullprof_pcr(structure, tmp_path / "y.pcr", instrument=ins)
    from_structure_refined(structure, instrument=ins)


@pytest.mark.parametrize("which", ["prm", "instprm"])
def test_gsas_instrument_writers_say_the_tail_was_not_written(which):
    """The GSAS writers keep the widths and name a declared tail as left out.
    With no tail this instrument loses nothing, so no row is written (WP-2006
    Ruling 9)."""
    from rietx.io.instrument_profile import from_instrument, from_instrument_gsas2
    write, code = ((from_instrument, "GSAS_PRM_FIELD_NOT_WRITTEN") if which == "prm"
                   else (from_instrument_gsas2, "GSAS2_INSTPRM_FIELD_NOT_WRITTEN"))
    for tail in (True, False):
        ins = rx.Instrument.bragg_brentano()
        if tail:
            ins.peak_equations = [_equation("tail_extent", "m0", m0=-0.2)]
        diagnostics = []
        write(ins, diagnostics=diagnostics)
        rows = [d.message for d in diagnostics if d.code == code]
        assert len(rows) == (1 if tail else 0), rows
        assert all("peak tail" in message for message in rows)


def test_a_saved_profile_keeps_the_tail_frozen(tmp_path):
    """The tail is the goniometer's, so ``save_instrument_profile`` keeps the
    equation, and the loaded profile holds its coefficients (``vary=False``)
    at their saved values, as every calibrated term comes back."""
    from rietx.io.instrument_profile import load_instrument_profile, save_instrument_profile
    _, ins, _ = _tailed("m0 + m1*tan(theta)", m0=-0.05, m1=-0.2)
    for c in ins.peak_equations[0].coefficients.values():
        c.vary = True
    save_instrument_profile(ins, tmp_path / "p.json")
    back = load_instrument_profile(tmp_path / "p.json")
    (eq,) = back.peak_equations
    assert eq.target == "tail_extent" and eq.expression == "m0 + m1*tan(theta)"
    assert {k: (c.value, c.vary) for k, c in eq.coefficients.items()} == {
        "m0": (-0.05, False), "m1": (-0.2, False)}


def test_a_hold_keeps_the_tail_coefficients_fixed():
    """``Refinement.hold`` reaches a tail coefficient by its dot-path, and a
    plan's glob that would free it is refused by the hold, as for any entry.

    The hold is the setting ``False`` (WP-2341), so the glob that meets it is
    a stage's ``turn_on``, the table's ``set_vary``; a later
    ``Refinement.set_vary`` replaces the setting (clause 5)."""
    structure, ins, _ = _tailed("m0 + m1*tan(theta)", m0=-0.05, m1=-0.2)
    ref = rx.Refinement(structure, ins, history=False)
    assert ref.hold("instrument.peak_equations.0.*") == list(TAIL_PATHS)
    table = ref._working_table()
    assert [p for p in table.paths_with_setting(False)
            if not p.startswith("instrument.source.")] == list(TAIL_PATHS)
    assert not set(table.set_vary(["instrument.peak_equations.*"], True)) & set(TAIL_PATHS)
    assert not set(table.free_paths) & set(TAIL_PATHS)
    rows = {r.path: r for r in ref.parameters() if r.path in TAIL_PATHS}
    assert set(rows) == set(TAIL_PATHS)
    assert all(r.vary is False and not r.free and r.held_because
               for r in rows.values())


#: the planted tail: m = m0 + m1·tanθ, low-angle, about 0.11° at 20° and
#: 0.24° at 55° (a transparency-like growth with angle)
PLANTED = {"m0": -0.05, "m1": -0.4}


def _planted_tail_pattern(seed):
    """The lab state cut at 60°, drawn with :data:`PLANTED`, peaks near
    2·10⁴ counts over a flat 200, Poisson noise."""
    structure, ins, pattern = _tailed("m0 + m1*tan(theta)", hi=60.0, **PLANTED)
    model, table = _model(ins, structure, pattern)
    y = np.asarray(model.evaluate(table.decode(table.x0())))
    y = y / np.max(y) * 2.0e4 + 200.0
    obs = np.random.default_rng(seed).poisson(y).astype(float)
    return rx.PatternData(two_theta=model.tt.tolist(), intensity=obs.tolist(),
                          sigma=np.sqrt(np.maximum(obs, 1.0)).tolist())


def test_a_planted_tail_is_recovered():
    """From a tail a quarter of the planted one, a two-stage fit (scale and
    background, then the tail with the zero and scale) recovers both
    coefficients within 3 esd; obs/calc/diff to ``tests/output/``.  The
    zero is free beside the tail because a tail moves the centroid
    (0.14·m), so the two share a direction; the shape separates them."""
    from pathlib import Path

    from rietx.viz.plots import plot_result
    pattern = _planted_tail_pattern(seed=7)
    structure, ins, _ = _tailed("m0 + m1*tan(theta)", hi=60.0,
                                m0=PLANTED["m0"] / 4, m1=PLANTED["m1"] / 4)
    tail = ["instrument.peak_equations.0.*"]
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("tail", ["phases.*.scale", "instrument.background.*",
                          "instrument.zero_shift", *tail])])
    result = rx.Refinement(structure, ins, history=False).fit(
        pattern, plan=plan, telemetry=False)
    assert result.status == "converged"
    for name, truth in PLANTED.items():
        row = result.parameter(f"instrument.peak_equations.0.{name}")
        assert abs(row.value - truth) < 3 * row.stderr, (name, row.value, row.stderr)
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    plot_result(result, path=str(out / "exponential_tail_planted.png"))
    plot_result(result, path=str(out / "exponential_tail_planted_zoom.png"),
                two_theta_limits=(28.0, 32.0))


# ----------------------------------------------------------------------
# the tailed line's FWHM, and the two readers that take it (WP-2351)
# ----------------------------------------------------------------------
def _fwhm_by_grid(gamma: float, eta: float, m: float) -> float:
    """The FWHM of ``pv_tail`` the brute way: a grid of Γ/4000 locates the
    maximum and both crossings, then scipy refines each to the last bit."""
    from scipy.optimize import brentq, minimize_scalar

    def line(t):
        return float(pv_tail(np.array([t]), gamma, eta, m)[0])

    reach = 40.0 * gamma + 1.2 * abs(m)
    x = np.arange(-reach, reach, gamma / 4000.0)
    y = pv_tail(x, gamma, eta, m)
    i = int(np.argmax(y))
    top = -minimize_scalar(lambda t: -line(t), bracket=(x[i - 1], x[i], x[i + 1]),
                           tol=1e-12).fun
    above = np.flatnonzero(y >= 0.5 * top)
    lo = brentq(lambda t: line(t) - 0.5 * top, x[above[0] - 1], x[above[0]],
                xtol=1e-15, rtol=1e-15)
    hi = brentq(lambda t: line(t) - 0.5 * top, x[above[-1]], x[above[-1] + 1],
                xtol=1e-15, rtol=1e-15)
    return hi - lo


@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("ratio", [-100.0, -10.0, -2.0, -0.1, 0.1, 2.0, 10.0, 100.0])
def test_tailed_fwhm_is_the_lines_half_width(eta, ratio):
    """``tailed_fwhm`` against a brute-force FWHM of the drawn line, to the
    1e-9 relative its docstring states; and far under Γ + |m|."""
    from rietx.model.profiles.tail import tailed_fwhm

    m = ratio * GAMMA
    got = float(tailed_fwhm(GAMMA, eta, m))
    assert abs(got / _fwhm_by_grid(GAMMA, eta, m) - 1.0) < 1e-9
    assert GAMMA < got < GAMMA + abs(m)


def test_tailed_fwhm_never_meets_its_step_cap(monkeypatch):
    """``_FWHM_MAX_STEPS`` is a runaway guard with a margin of five: cut to a
    fifth, every root find and doubling over η ∈ {0, ½, 1} and |m|/Γ from
    1e-3 to 100, both signs, still stops on its bracket, so the widths come
    back bit for bit (the generality review's invariance test, WP-2351)."""
    from rietx.model.profiles import tail

    etas = np.array(ETAS)[:, None]
    ms = np.concatenate([-np.logspace(-3, 2, 41), np.logspace(-3, 2, 41)])[None, :] * GAMMA
    full = tail.tailed_fwhm(GAMMA, etas, ms)
    monkeypatch.setattr(tail, "_FWHM_MAX_STEPS", tail._FWHM_MAX_STEPS // 5)
    assert np.array_equal(tail.tailed_fwhm(GAMMA, etas, ms), full)


def test_tailed_fwhm_is_gamma_at_zero_and_continuous_through_the_switch():
    """m = 0 gives Γ to the bit (the pseudo-Voigt's two components share Γ);
    the width is one function across the small-extent switch, through zero
    and under the mirror; vectorised calls agree with scalar ones, and a
    non-finite input returns Γ as given."""
    from rietx.model.profiles.tail import tailed_fwhm

    etas = np.array(ETAS)
    assert np.array_equal(tailed_fwhm(GAMMA, etas, 0.0), np.full(3, GAMMA))
    edge = TAIL_SERIES_RATIO * GAMMA
    for eta in ETAS:
        below = float(tailed_fwhm(GAMMA, eta, edge * (1 - 1e-9)))
        above = float(tailed_fwhm(GAMMA, eta, edge * (1 + 1e-9)))
        assert abs(above / below - 1.0) < 1e-9
        assert float(tailed_fwhm(GAMMA, eta, -edge)) == pytest.approx(
            float(tailed_fwhm(GAMMA, eta, edge)), rel=1e-11)
        tiny = float(tailed_fwhm(GAMMA, eta, 1e-7 * GAMMA))
        assert abs(tiny / GAMMA - 1.0) < 1e-9
    ms = np.array([-3.0, -0.05, 0.0, 0.2, 5.0]) * GAMMA
    grid = tailed_fwhm(GAMMA, etas[:, None], ms[None, :])
    each = [[float(tailed_fwhm(GAMMA, e, m)) for m in ms] for e in etas]
    assert np.allclose(grid, each, rtol=1e-11, atol=0.0)
    out = tailed_fwhm(np.array([np.nan, GAMMA]), 0.5, np.array([0.5, np.inf]))
    assert np.isnan(out[0]) and out[1] == GAMMA


@pytest.mark.parametrize("scale", [2.0 ** -20, 2.0 ** 10])
def test_tailed_fwhm_scales_with_the_line(scale):
    """The width has the units of Γ and m, so scaling both scales it.  By a
    power of two every product in it is exact, and the two agree to the bit
    if every tolerance scales with Γ as documented; a tolerance that does not
    would stop a line 1e-7° wide on a bracket wider than itself."""
    from rietx.model.profiles.tail import tailed_fwhm

    etas = np.array(ETAS)[:, None]
    ms = np.array([-10.0, -2.0, -0.1, 0.1, 2.0, 10.0]) * GAMMA
    wide = tailed_fwhm(GAMMA, etas, ms[None, :])
    assert np.array_equal(tailed_fwhm(scale * GAMMA, etas, scale * ms[None, :]),
                          scale * wide)


def test_the_root_finder_bisects_where_the_secant_leaves_the_bracket():
    """``_illinois``'s fallback: with a root on the upper end, or an infinite
    value at the lower one, the secant point is no interior point and the step
    is the bracket's midpoint.  Each root is closed-form, beside one a secant
    finds, and no step leaves its bracket."""
    from rietx.model.profiles.tail import _illinois

    lo, hi = np.array([1.0, 0.0, 1.0]), np.array([4.0, 5.0, 4.0])
    root = np.array([4.0, 2.0, 3.0])
    fs = (lambda x: 4.0 - x, lambda x: -np.log(x / 2.0), lambda x: 9.0 - x * x)
    probes: list[list[float]] = [[], [], []]

    def f(x, k):
        for j, v in zip(k, x, strict=True):
            probes[j].append(float(v))
        with np.errstate(divide="ignore"):
            return np.array([fs[j](v) for j, v in zip(k, x, strict=True)])

    got = _illinois(f, lo.copy(), hi.copy(), np.full(3, 1e-9))
    assert np.all(np.abs(got - root) <= 1e-9)
    # after the two ends, the first step
    assert probes[0][2] == 2.5 and probes[1][2] == 2.5
    for j in range(3):
        assert all(lo[j] <= v <= hi[j] for v in probes[j])


def test_pawley_overlap_groups_read_the_tailed_fwhm():
    """A tail 9° long on LaB₆ lines 4° apart: Γ + |m| would group the pairs,
    and the tailed line's own FWHM, about a degree, leaves them resolved.
    The width the compile freezes is ``tailed_fwhm`` of its (Γ, η, m), and
    ``pawley_layout_at`` reads the same width at the answer."""
    from rietx.model.forward import _overlap_groups, pawley_layout_at
    from rietx.model.profiles.tail import tailed_fwhm

    structure, ins, pattern = _tailed(hi=80.0, m0=-9.0)
    model, table = _model(ins, structure, pattern, mode="pawley")
    v = table.decode(table.x0())
    cp = model.phases[0]
    pos0, w1, w2, _ = model.phase_peaks(0, v)[0]
    m = np.asarray(model.tail_extents(v, model.phase_peaks(0, v))[0])
    gamma, eta = model.peak_gamma_eta(w1, w2)
    fwhm = np.asarray(cp.fwhm_primary)
    finite = np.isfinite(fwhm)
    assert finite.sum() >= 10
    assert np.allclose(fwhm[finite], tailed_fwhm(gamma, eta, m)[finite], rtol=1e-6)
    tt = np.asarray(cp.tt_primary)
    old = [g for g in _overlap_groups(tt, gamma + np.abs(m))
           if len({round(float(tt[k]), 6) for k in g}) > 1]
    assert old, "the pair this test is about is not grouped by Γ + |m|"
    assert model.pawley.groups == []
    groups, _off = pawley_layout_at(model, v)
    assert groups == []


def test_the_observation_interval_is_two_tailed_fwhm():
    """Altomare's interval around a tailed reflection is ±α times the tailed
    line's FWHM about each line's position, the doublet's lines spanned, and
    no longer widened by |m| on the tail's side."""
    from rietx.model.profiles.tail import tailed_fwhm
    from rietx.optimize.statistics import EFFECTIVE_OBS_ALPHA, _reflection_peaks

    structure, ins, pattern = _tailed(hi=FD_HI, m0=-0.6)
    model, table = _model(ins, structure, pattern)
    v = table.decode(table.x0())
    lines = model.phase_peaks(0, v)
    tails = model.tail_extents(v, lines)
    entries = _reflection_peaks(model, v)
    assert len(entries) >= 4
    pos0 = np.asarray(lines[0][0])
    for lo, hi, peaks, _d in entries:
        k = int(np.argmin(np.abs(pos0 - peaks[0][0])))
        edges = []
        for (pos, w1, w2, _i), m in zip(lines, tails, strict=True):
            f = float(tailed_fwhm(w1[k], w2[k], m[k]))
            assert f < float(w1[k]) + abs(float(m[k]))
            edges.append((pos[k] - EFFECTIVE_OBS_ALPHA * f,
                          pos[k] + EFFECTIVE_OBS_ALPHA * f))
        assert lo == pytest.approx(min(e[0] for e in edges), abs=1e-12)
        assert hi == pytest.approx(max(e[1] for e in edges), abs=1e-12)


def _census_pattern(m0):
    """The lab state cut at 60°, drawn with a constant tail ``m0`` at peaks
    near 2·10⁴ counts over 200, Poisson noise; then compiled *on* that draw,
    so the census reads its counts."""
    structure, ins, pattern = _tailed("m0", hi=60.0, m0=m0)
    model, table = _model(ins, structure, pattern)
    y = np.asarray(model.evaluate(table.decode(table.x0())))
    y = y / np.max(y) * 2.0e4 + 200.0
    obs = np.random.default_rng(5).poisson(y).astype(float)
    data = rx.PatternData(two_theta=model.tt.tolist(), intensity=obs.tolist(),
                          sigma=np.sqrt(np.maximum(obs, 1.0)).tolist())
    model, table = _model(ins, structure, data)
    return structure, model, table.decode(table.x0())


def test_the_width_census_reads_the_tailed_lines_width():
    """WP-2351 lifted the census's tail decline: under a tail each phase's
    width is the tailed line's FWHM at the census lines, which is what the
    census's half-height crossings measure.  At m = -1.2° the untailed law
    is over :data:`WIDTH_MISMATCH_RATIO` below the census, so a check
    reading it would call the declared instrument wrong; the tailed width
    sits within 20 % of it, and the check is quiet.  Declaring a tail a
    hundredth of the drawn one fires it, so with a tail declared the
    comparison runs rather than declines.  (Not a tail four times too long:
    a tailed line's FWHM grows by about 0.1·|m|, so that stays inside the
    factor.)"""
    from rietx.indexing.diagnostics import WIDTH_MISMATCH_RATIO
    from rietx.indexing.peaks import width_census
    from rietx.refine import _width_census_diagnostics

    m0 = -1.2
    structure, model, v = _census_pattern(m0)
    tt = np.asarray(model.tt)
    positions, measured = width_census(
        tt, np.asarray(model.y_obs), np.asarray(model.sigma),
        np.asarray(model.instrument_fwhm_deg(tt, v)))
    (w1, w2), = model._width_block(0, v, [positions], 0.0)
    plain = float(np.median(model.peak_fwhm(w1, w2)))
    tailed = float(np.median(model.peak_fwhm(
        w1, w2, tail=model._tail_extent_at(positions, v) + 0.0 * positions)))
    assert measured / plain > WIDTH_MISMATCH_RATIO
    assert 1.0 < measured / tailed < 1.2
    seen = np.array([1e9])                   # the phase is plainly visible
    assert _width_census_diagnostics(model, v, structure, significance=seen) == []

    short = dict(v, **{"instrument.peak_equations.0.m0": m0 / 100.0})
    (fired,) = _width_census_diagnostics(model, short, structure, significance=seen)
    assert fired.code == "PEAK_WIDTH_LAW_MISMATCH"
