"""WP-0405 — the opt-in true-Voigt profile and its shared Faddeeva w(z).

Covers the algorithm accuracy (Weideman N=32 vs ``scipy.special.wofz``), the
unit-area normalization, the exact Gaussian (γ→0) and Lorentzian (σ→0) limits,
cross-backend agreement of w(z) *and* the forward model, the analytic
∂V/∂(σ,γ) partials vs finite differences, and — the integration that matters —
the full peak-chain analytic Jacobian and FCJ composition under ``shape =
"voigt"``.  Every claim is checked against an independent reference; the
end-to-end refinement writes obs/calc/diff PNGs to ``tests/output/``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import WINDOW_AREA_TOL, compile_model
from rietx.model.profiles.faddeeva import WEIDEMAN_N, faddeeva_w
from rietx.model.profiles.pseudovoigt import pseudo_voigt
from rietx.model.profiles.voigt import (
    GAUSS_FWHM_TO_SIGMA,
    fwhm_to_voigt_params,
    voigt,
    voigt_derivs,
    voigt_fwhm,
)
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.vector import ParameterTable

OUT = Path(__file__).parent / "output"


def _wide_grid() -> np.ndarray:
    """A dense core plus far coarse tails, so the slowly-decaying Lorentzian
    wing is captured well enough to test the *analytic* unit-area constant to
    <1e-6 (a bare ±30·FWHM window truncates ~2 %, shared with the pV)."""
    core = np.linspace(-200.0, 200.0, 4_000_001)
    tail = np.linspace(200.0, 2e5, 2_000_001)
    return np.unique(np.concatenate([-tail[::-1], core, tail]))


# ----------------------------------------------------------------------
# w(z): the shared Faddeeva
# ----------------------------------------------------------------------
def test_faddeeva_matches_scipy_over_upper_half_plane():
    """Weideman N=32 reproduces the complex error function to ~fp64 over the
    upper half-plane (Im z ≥ 0 — the only region the Voigt argument visits)."""
    wofz = pytest.importorskip("scipy.special").wofz
    assert WEIDEMAN_N == 32
    rng = np.random.default_rng(0)
    z = rng.uniform(-60, 60, 40_000) + 1j * rng.uniform(0.0, 60.0, 40_000)
    err = np.abs(faddeeva_w(z) - wofz(z))
    assert err.max() < 1e-12
    # on and near the real axis (the γ→0 Gaussian edge) and far out (σ→0)
    edge = np.linspace(-15, 15, 4001) + 0j
    assert np.abs(faddeeva_w(edge) - wofz(edge)).max() < 1e-12
    far = np.linspace(-1e4, 1e4, 4001) + 1j * 50.0
    assert np.abs(faddeeva_w(far) - wofz(far)).max() < 1e-12


def test_faddeeva_cross_backend_identical():
    """numpy and jax evaluate the *same* w(z) to <1e-12 in fp64 — the whole
    reason WP-0405 refuses each backend's native ``wofz``."""
    pytest.importorskip("jax")
    import jax.numpy as jnp

    from rietx.backend.jax_backend import _enable_x64

    rng = np.random.default_rng(1)
    z = rng.uniform(-40, 40, 5_000) + 1j * rng.uniform(0.0, 40.0, 5_000)
    w_np = faddeeva_w(z)
    with _enable_x64():
        w_jax = np.asarray(faddeeva_w(jnp.asarray(z)))
    assert w_jax.dtype == np.complex128
    assert np.abs(w_np - w_jax).max() < 1e-12


# ----------------------------------------------------------------------
# the profile: normalization + exact limits
# ----------------------------------------------------------------------
@pytest.mark.parametrize("gam_g,gam_l", [(0.10, 0.0), (0.10, 0.05),
                                         (0.05, 0.10), (0.06, 0.04),
                                         (0.20, 0.20)])
def test_voigt_unit_area(gam_g, gam_l):
    sigma, gamma = (float(v) for v in fwhm_to_voigt_params(np.array(gam_g),
                                                           np.array(gam_l)))
    x = _wide_grid()
    area = np.trapezoid(voigt(x, sigma, gamma), x)
    assert abs(area - 1.0) < 1e-6


def test_voigt_gaussian_limit_is_exact_gaussian():
    """γ_L → 0: the Voigt collapses to the unit Gaussian of the same FWHM —
    identical to the pseudo-Voigt's Gaussian component."""
    gam_g = 0.1
    sigma = gam_g / GAUSS_FWHM_TO_SIGMA
    x = np.linspace(-1.0, 1.0, 2001)
    v = voigt(x, sigma, 0.0)
    gauss = pseudo_voigt(x, gam_g, 0.0)   # η = 0 → pure Gaussian, FWHM γ_G
    assert np.abs(v - gauss).max() < 1e-8
    # and it is a true FWHM: half-max at ±γ_G/2
    peak = float(voigt(np.array([0.0]), sigma, 0.0)[0])
    half = float(voigt(np.array([gam_g / 2.0]), sigma, 0.0)[0])
    assert half / peak == pytest.approx(0.5, rel=1e-9)


def test_voigt_lorentzian_limit_is_exact_lorentzian():
    """σ → 0: the Voigt collapses to the unit Lorentzian of FWHM Γ_L = 2γ."""
    gam_l = 0.1
    gamma = gam_l / 2.0
    sigma = 1e-6                        # σ ≪ γ; error is O(σ)
    x = np.linspace(-1.0, 1.0, 2001)
    v = voigt(x, sigma, gamma)
    lorentz = (1.0 / np.pi) * gamma / (x**2 + gamma**2)
    assert np.abs(v - lorentz).max() < 1e-8


# ----------------------------------------------------------------------
# analytic derivatives
# ----------------------------------------------------------------------
def test_voigt_analytic_derivs_match_fd():
    """∂V/∂x, ∂V/∂σ, ∂V/∂γ from the w'(z) identity vs central differences."""
    sigma, gamma = 0.07, 0.04
    x = np.linspace(-0.6, 0.6, 41)
    v, d_dx, d_dsigma, d_dgamma = voigt_derivs(x, sigma, gamma)
    np.testing.assert_allclose(v, voigt(x, sigma, gamma), rtol=0, atol=1e-14)

    h = 1e-7
    fd_x = (voigt(x + h, sigma, gamma) - voigt(x - h, sigma, gamma)) / (2 * h)
    fd_s = (voigt(x, sigma + h, gamma) - voigt(x, sigma - h, gamma)) / (2 * h)
    fd_g = (voigt(x, sigma, gamma + h) - voigt(x, sigma, gamma - h)) / (2 * h)
    for name, an, fd in [("x", d_dx, fd_x), ("sigma", d_dsigma, fd_s),
                         ("gamma", d_dgamma, fd_g)]:
        err = np.linalg.norm(an - fd) / np.linalg.norm(fd)
        assert err < 5e-3, f"dV/d{name}: rel-L2 {err:.2e}"


# ----------------------------------------------------------------------
# forward-model integration: the peak-chain Jacobian and FCJ under Voigt
# ----------------------------------------------------------------------
def test_shape_defaults_to_tchz_and_threads_to_compiled_model():
    from tests.test_lab_instrument import _lab6_phase, _lab_instrument
    ins = _lab_instrument()
    assert ins.profile.shape == "tchz_pv"        # default
    structure = rx.Structure(phases=[_lab6_phase()])
    pattern = rx.PatternData(two_theta=np.arange(20.0, 90.0, 0.05).tolist(),
                             intensity=[50.0] * len(np.arange(20.0, 90.0, 0.05)))
    assert compile_model(structure, ins, pattern).shape == "tchz_pv"
    ins.profile.shape = "voigt"
    assert compile_model(structure, ins, pattern).shape == "voigt"


def test_voigt_shape_rejects_unknown_value():
    from tests.test_lab_instrument import _lab_instrument
    with pytest.raises(Exception):
        _lab_instrument().profile.__class__(shape="pearson_vii")


def test_voigt_forward_analytic_jacobian_matches_fd():
    """The peak-chain analytic Jacobian must match plain forward differences
    under ``shape="voigt"`` for every column family — same bar as the TCHZ
    ``test_analytic_jacobian_matches_fd`` (widths now chain through σ,γ; FCJ,
    positions and intensities are unchanged)."""
    from tests.test_v02_core import ANALYTIC_FAMILIES, _lab_state
    structure, ins, pattern = _lab_state()
    ins.profile.shape = "voigt"
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ANALYTIC_FAMILIES:
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    assert model.shape == "voigt"

    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    r0 = residual(theta)
    for c, path in enumerate(table.free_paths):
        h = 1e-6 * max(1.0, abs(theta[c]))
        tp = theta.copy()
        tp[c] += h
        col_fd = (residual(tp) - r0) / h
        col_an = J[:, c]
        scale = np.linalg.norm(col_fd)
        assert scale > 0, f"{path}: dead FD column — test state is degenerate"
        err = np.linalg.norm(col_an - col_fd) / scale
        assert err < 5e-3, f"{path}: analytic vs FD mismatch ({err:.2e})"
        cos = float(col_an @ col_fd) / (np.linalg.norm(col_an) * scale)
        assert cos > 0.99999, f"{path}: direction off (cos={cos:.6f})"


def test_fcj_composes_smoothly_under_voigt():
    """FCJ convolves whatever unit-area profile it is handed: the composite
    response to S/L must stay C¹ under the Voigt shape too (frozen-node design),
    or FD Jacobians would break.  Second differences scale O(h²)."""
    from rietx.model.profiles.fcj import fcj_offsets_weights
    x = np.array([21.80, 21.88, 21.95])       # low-angle tail below a 22° peak
    sigma, gamma = 0.07 / GAUSS_FWHM_TO_SIGMA, 0.02

    def composite(sl):
        phi, omega = fcj_offsets_weights(22.0, sl, 0.03, 24)
        return omega @ voigt(x[None, :] - phi[:, None], sigma, gamma)

    def second_diff_max(n):
        sls = np.linspace(0.0305, 0.045, n)   # strictly above hl: no s=h kink
        vals = np.array([composite(s) for s in sls])
        return np.abs(np.diff(vals, 2, axis=0)).max(axis=0)

    coarse, fine = second_diff_max(41), second_diff_max(81)
    assert np.all(fine < 0.4 * coarse)


def test_voigt_cross_backend_forward_residual():
    """The whole forward residual (not just w(z)) is backend-invariant under
    the Voigt shape: the jax-traced residual equals the numpy one."""
    pytest.importorskip("jax")
    from rietx.backend import set_backend
    from rietx.backend.jax_backend import _enable_x64, make_traced_residual
    from tests.test_v02_core import ANALYTIC_FAMILIES, _lab_state

    structure, ins, pattern = _lab_state()
    ins.profile.shape = "voigt"
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ANALYTIC_FAMILIES:
        table.set_vary([path], True)
    # the cross-backend matrix's windows, declared as tests/test_cross_backend.py says
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    theta = table.x0()
    r_np = _make_residual(model, table)(theta)
    set_backend("jax")
    try:
        with _enable_x64():
            r_jax = np.asarray(make_traced_residual(model, table)(theta))
    finally:
        set_backend("numpy")
    np.testing.assert_allclose(r_jax, r_np, rtol=1e-9,
                               atol=1e-12 * float(np.abs(r_np).max()))


@pytest.mark.slow
def test_voigt_end_to_end_refines_and_plots():
    """A staged lab refinement under the Voigt shape converges and recovers the
    cell; writes obs/calc/diff PNGs (tests/output/, gitignored) for inspection."""
    from rietx.viz.plots import plot_result
    from tests.test_lab_instrument import _lab6_phase, _lab_instrument

    rng = np.random.default_rng(5)
    true_a = 4.1568
    structure = rx.Structure(phases=[_lab6_phase(true_a)])
    ins = _lab_instrument()
    ins.profile.shape = "voigt"
    ins.geometry.axial_sl.value = 0.03
    ins.geometry.axial_hl.value = 0.03
    tt = np.arange(18.0, 130.0, 0.02)
    pattern0 = rx.PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
    model = compile_model(structure, ins, pattern0)
    table = ParameterTable(structure, ins)
    y = model.evaluate(table.decode(table.x0())) + 50.0
    y_noisy = rng.poisson(np.maximum(y, 1.0) * 20.0) / 20.0
    data = rx.PatternData(two_theta=model.tt.tolist(), intensity=y_noisy.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1.0) / 20.0).tolist())

    start_structure = rx.Structure(phases=[_lab6_phase(true_a + 0.002)])
    start = _lab_instrument()
    start.profile.shape = "voigt"
    start.geometry.axial_sl.value = 0.03
    start.geometry.axial_hl.value = 0.03
    ref = rx.Refinement(start_structure, start)
    result = ref.fit(data, plan="lab_bragg_brentano")

    assert result.status == "converged"
    assert result.statistics.rwp < 0.05
    a = ref.fitted_structure.phases[0].cell.a.value
    assert abs(a - true_a) < 5e-4

    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / "voigt_lab6_fit.png"))
    plot_result(result, path=str(OUT / "voigt_lab6_fit_lowangle.png"),
                two_theta_limits=(20.6, 22.2))
    plot_result(result, path=str(OUT / "voigt_lab6_fit_highangle.png"),
                two_theta_limits=(115.0, 125.0))


# -- the basis-only twins (WP-1109) ---------------------------------------

def test_basis_forms_match_their_derivative_forms_to_the_last_bit():
    """``*_basis`` exists so a Jacobian caller can take Ω without the three
    partials, which means it must produce the **same** Ω — not a Ω agreeing to
    12 digits.  A 1-ulp difference here is a different converged fit: it was
    measured, on the QPA round-robin cpd-2 protocol, as an Rwp moving in its
    9th digit and a stage taking 54 iterations instead of 82."""
    from rietx.model.profiles.pseudovoigt import (
        pseudo_voigt_basis,
        pseudo_voigt_derivs,
    )
    from rietx.model.profiles.voigt import voigt_basis, voigt_derivs

    rng = np.random.default_rng(11)
    x = rng.normal(size=(6, 257)) * 0.4
    for gamma, eta in [(0.08, 0.3), (0.12, 0.7), (0.05, 0.0), (0.2, 1.0)]:
        assert np.array_equal(pseudo_voigt_basis(x, gamma, eta),
                              pseudo_voigt_derivs(x, gamma, eta)[0])
    for sigma, gamma in [(0.05, 0.03), (0.10, 0.20), (0.02, 0.30)]:
        assert np.array_equal(voigt_basis(x, sigma, gamma),
                              voigt_derivs(x, sigma, gamma)[0])


def test_basis_is_not_the_plain_profile_and_that_is_the_point():
    """The plain forward forms spell the same algebra differently — ``(x/Γ)**2``
    against ``u*u``, a division against a multiply by a reciprocal — and land
    1-2 ulp away.  Pinned rather than tidied away: substituting the plain form
    into the analytic bases is the exact mistake this pair of functions was
    written to prevent, and it is invisible to any ``allclose`` check."""
    from rietx.model.profiles.pseudovoigt import pseudo_voigt, pseudo_voigt_basis
    from rietx.model.profiles.voigt import voigt, voigt_basis

    rng = np.random.default_rng(12)
    x = rng.normal(size=(4, 1024)) * 0.4
    pv_a = pseudo_voigt_basis(x, 0.08, 0.3)
    pv_b = pseudo_voigt(x, 0.08, 0.3)
    assert not np.array_equal(pv_a, pv_b)
    assert np.allclose(pv_a, pv_b, rtol=0, atol=1e-13 * np.abs(pv_a).max())

    v_a = voigt_basis(x, 0.05, 0.03)
    v_b = voigt(x, 0.05, 0.03)
    assert np.allclose(v_a, v_b, rtol=0, atol=1e-13 * np.abs(v_a).max())


# -- what the pseudo-Voigt approximation costs (WP-1408) -------------------

#: The bounds `docs/docs/theory/profiles.md` quotes for the TCH approximation, as
#: percentages. They are in the manual because a reader deciding between
#: `"tchz_pv"` and `"voigt"` needs them; they are asserted here because a
#: number in print with nothing measuring it is the class of defect that
#: chapter's own guards exist for.
MANUAL_FWHM_ERROR_PCT = 0.43
MANUAL_SHAPE_ERROR_PCT = 1.3
MANUAL_CENTRE_ERROR_PCT = 0.25
#: The bound `docs/docs/theory/profiles.md` quotes for Olivero & Longbothum's
#: width, the reported FWHM under `"voigt"` (WP-1926).
MANUAL_OLIVERO_FWHM_ERROR_PCT = 0.024


def _voigt_fwhm(gamma_g: float, gamma_l: float) -> float:
    """The exact Voigt's FWHM, by bisection on the Faddeeva form.

    The reference has to be independent of the thing under test, so it is the
    *shape* that is bisected rather than any published width formula. Checked
    against Olivero & Longbothum (1977) — the two agree to 0.023 %, which is
    that approximation's own published bound.
    """
    from scipy.optimize import brentq

    sigma, gamma = fwhm_to_voigt_params(np.float64(gamma_g), np.float64(gamma_l))
    peak = float(voigt(np.array([0.0]), sigma, gamma)[0])
    half = brentq(
        lambda x: float(voigt(np.array([x]), sigma, gamma)[0]) - peak / 2.0,
        1e-14, 50.0 * max(gamma_g, gamma_l) + 1.0, xtol=1e-16, rtol=8.9e-16,
    )
    return 2.0 * half


def test_tch_reproduces_the_voigt_fwhm_to_the_bound_the_manual_quotes():
    """(3.6) is a *fit* to the Voigt FWHM, and the manual says how good a one.

    Measured across the whole mixing range rather than at a convenient point:
    the worst case sits near Γ_L ≈ Γ_G/2, where neither limit helps.
    """
    from rietx.model.profiles.pseudovoigt import tch_gamma_eta

    worst = 0.0
    for ratio in [0.0, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 10.0, 100.0]:
        true = _voigt_fwhm(1.0, max(ratio, 1e-12))
        tch = float(tch_gamma_eta(np.float64(1.0), np.float64(ratio))[0])
        worst = max(worst, abs(tch - true) / true)
    assert worst * 100.0 <= MANUAL_FWHM_ERROR_PCT, (
        f"TCH FWHM error {worst:.3%} exceeds the {MANUAL_FWHM_ERROR_PCT} % "
        "docs/docs/theory/profiles.md quotes")
    # ...and the bound is not slack by an order of magnitude, or the manual is
    # telling the reader something looser than the truth.
    assert worst * 100.0 > MANUAL_FWHM_ERROR_PCT / 2.0


def test_olivero_reproduces_the_voigt_fwhm_to_the_bound_the_manual_quotes():
    """Olivero & Longbothum's width against the bisected Faddeeva FWHM (WP-1926).

    A denser sweep than the TCH test's, because the bound is eighteen times
    tighter and the worst case (Γ_L ≈ 0.28 Γ_G) sits between that test's
    points. Both pure limits are checked by value: the Gaussian is exact by
    construction, the Lorentzian 0.5346 + √0.2166 above one by 3.1e-6.
    """
    worst, worst_at = 0.0, 0.0
    for ratio in np.concatenate([[1e-12], np.geomspace(1e-3, 1e3, 121)]):
        true = _voigt_fwhm(1.0, ratio)
        got = float(voigt_fwhm(1.0, ratio))
        if abs(got - true) / true > worst:
            worst, worst_at = abs(got - true) / true, float(ratio)
    assert worst * 100.0 <= MANUAL_OLIVERO_FWHM_ERROR_PCT, (
        f"Olivero-Longbothum FWHM error {worst:.4%} at Γ_L/Γ_G = {worst_at:.3g} "
        f"exceeds the {MANUAL_OLIVERO_FWHM_ERROR_PCT} % docs/docs/theory/profiles.md quotes")
    assert worst * 100.0 > MANUAL_OLIVERO_FWHM_ERROR_PCT / 2.0
    assert 0.2 < worst_at < 0.4
    assert float(voigt_fwhm(1.0, 0.0)) == 1.0
    assert float(voigt_fwhm(0.0, 1.0)) == pytest.approx(1.0, abs=4e-6)


def test_peak_fwhm_under_voigt_is_olivero_and_window_sizing_keeps_the_quintic():
    """The reported width is the evaluated shape's; the frozen sizing is not moved.

    Under ``"voigt"`` :meth:`CompiledModel.peak_fwhm` matches the bisected
    Faddeeva FWHM of each reflection's own (σ, γ) to the Olivero bound, while
    :meth:`peak_gamma_eta` — what ``rewindow`` and the FCJ node counts read —
    still returns the TCH quintic bit for bit. Under the default shape the two
    readers agree exactly, so nothing moves for a TCHZ fit.
    """
    from rietx.model.profiles.pseudovoigt import tch_gamma_eta
    from tests.test_lab_instrument import _lab6_phase, _lab_instrument

    structure = rx.Structure(phases=[_lab6_phase()])
    tt = np.arange(18.0, 130.0, 0.05)
    pattern = rx.PatternData(two_theta=tt.tolist(), intensity=[50.0] * len(tt))
    ins = _lab_instrument()
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())

    tch_model = compile_model(structure, ins, pattern)
    _, w1, w2, _ = tch_model.phase_peaks(0, values)[0]
    assert np.array_equal(tch_model.peak_fwhm(w1, w2), tch_model.peak_gamma_eta(w1, w2)[0])

    ins.profile.shape = "voigt"
    model = compile_model(structure, ins, pattern)
    _, sigma, gamma, _ = model.phase_peaks(0, values)[0]
    sigma, gamma = np.asarray(sigma, dtype=np.float64), np.asarray(gamma, dtype=np.float64)
    gam_g, gam_l = sigma * GAUSS_FWHM_TO_SIGMA, 2.0 * gamma
    assert len(sigma) > 5 and np.all(gam_l > 0.0) and np.all(gam_g > 0.0)

    reported = np.asarray(model.peak_fwhm(sigma, gamma), dtype=np.float64)
    true = np.array([_voigt_fwhm(float(g), float(lo)) for g, lo in zip(gam_g, gam_l, strict=True)])
    assert np.max(np.abs(reported - true) / true) * 100.0 <= MANUAL_OLIVERO_FWHM_ERROR_PCT

    sizing = np.asarray(model.peak_gamma_eta(sigma, gamma)[0], dtype=np.float64)
    assert np.array_equal(sizing, np.asarray(tch_gamma_eta(gam_g, gam_l)[0], dtype=np.float64))


def test_pseudo_voigt_shape_error_is_on_the_flanks_at_the_quoted_size():
    """The pseudo-Voigt's departure from the exact Voigt, where it lives.

    Two claims in `docs/docs/theory/profiles.md`, and the second is the one that
    matters: the error is not a peak-height error. The centre departure stays
    under 0.25 % across the range, while the worst, five times that, sits at
    x ≈ ±0.28 Γ — the steepest part of the flank, which is where a position or
    width derivative is taken.
    """
    from rietx.model.profiles.pseudovoigt import pseudo_voigt, tch_gamma_eta

    worst, worst_at = 0.0, 0.0
    for ratio in np.linspace(0.05, 6.0, 60):
        sigma, gam = fwhm_to_voigt_params(np.float64(1.0), np.float64(ratio))
        gamma, eta = tch_gamma_eta(np.float64(1.0), np.float64(ratio))
        gamma, eta = float(gamma), float(eta)
        x = np.linspace(-10.0 * gamma, 10.0 * gamma, 40_001)
        exact = voigt(x, sigma, gam)
        approx = pseudo_voigt(x, np.float64(gamma), np.float64(eta))
        err = np.abs(approx - exact) / float(exact.max())
        if err.max() > worst:
            worst, worst_at = float(err.max()), abs(float(x[int(err.argmax())]) / gamma)
        centre = float(err[len(x) // 2])
        assert centre < MANUAL_CENTRE_ERROR_PCT / 100.0, (
            f"centre error {centre:.3%} at Γ_L/Γ_G = {ratio} exceeds the "
            f"{MANUAL_CENTRE_ERROR_PCT} % docs/docs/theory/profiles.md quotes")
    assert worst * 100.0 <= MANUAL_SHAPE_ERROR_PCT, (
        f"pseudo-Voigt shape error {worst:.3%} exceeds the "
        f"{MANUAL_SHAPE_ERROR_PCT} % docs/docs/theory/profiles.md quotes")
    assert 0.2 < worst_at < 0.4, f"worst departure at x/Γ = {worst_at:.3f}, not the flank"


# -- what the approximation costs a whole refinement (WP-1926) -------------

#: The pattern-level biases `docs/docs/theory/profiles.md` quotes. A pattern
#: drawn with the exact Voigt is refined twice under one plan, once with the
#: TCH pseudo-Voigt and once with the Voigt, and each bias is the TCH answer
#: minus the Voigt answer. Keyed by (case, counts in the strongest line): per
#: path, the signed bias as the manual prints it (``pct`` as a percentage of
#: the true value, ``abs`` in the parameter's own unit) and in the TCH fit's
#: esd (``esd``), and the paths the manual calls unmoved with the esd they stay
#: inside (``below``). A bias is held to 5 % of its quoted value, which covers
#: the manual's two figures; an esd count to 15 %.
MANUAL_PATTERN_BIAS = {
    ("sample", 1e4): {
        "pct": {"phases.0.lor_size": -1.4, "phases.0.scale": 0.54},
        "esd": {"phases.0.lor_size": -2.1, "phases.0.scale": 1.6},
        "below": {"phases.0.cell.a": 0.5, "phases.0.atoms.La.biso": 0.5,
                  "phases.0.atoms.B.biso": 0.5},
    },
    ("calib", 1e4): {
        "pct": {"instrument.profile.x": -5.8, "instrument.profile.w": 5.8},
        "abs": {"instrument.profile.y": 0.0032, "phases.0.atoms.La.biso": -0.0090},
        "esd": {"instrument.profile.x": -2.5, "instrument.profile.y": 1.7},
        "below": {"instrument.profile.w": 1.0, "phases.0.atoms.La.biso": 1.0},
    },
    ("sample", 1e6): {
        "pct": {"phases.0.lor_size": -2.8},
        "esd": {"phases.0.lor_size": -2.6},
        "below": {"phases.0.scale": 0.5},
    },
    ("calib", 1e6): {
        "pct": {"instrument.profile.x": -7.9},
        "esd": {"instrument.profile.x": -2.5},
    },
}
#: The Poisson draw every case is refined against. Fixed, so the numbers are
#: one realisation's; both shapes see the same noise, which largely cancels in
#: the difference, and the esds are those of a measured pattern (reduced χ²
#: near one at 10⁴ counts), never a noise-free fit's.
PATTERN_BIAS_SEED = 1926

_BIAS_U, _BIAS_V, _BIAS_W, _BIAS_X, _BIAS_LOR = 4e-3, -2e-3, 2e-3, 5e-3, 0.03


def _tch_bias_on_a_voigt_pattern(case: str, counts: float):
    """Refine one Voigt-drawn LaB6 pattern twice, once per shape; both answers.

    The pattern is Cu Kα1/Kα2 LaB6 at 18-140° 2θ with ``counts`` in the
    strongest line over a flat background of 100, Poisson-drawn with
    :data:`PATTERN_BIAS_SEED` and weighted by σ = √max(y, 1). Γ_L/Γ_G runs
    0.64-0.88 across the lines, near where the pseudo-Voigt departs most from
    the Voigt (issue #790). The pattern is drawn with windows that drop 1e-6 of
    each peak, so it carries the tails a measured pattern has. Both refinements
    run at the default cut, whose own bias is common to both and cancels in the
    difference.

    ``case="sample"`` puts the Lorentzian width on the phase (``lor_size``)
    and refines it with the instrument held. ``"calib"`` puts it on the
    instrument (X) and refines U, V, W, X and Y with the cell held, as a
    standard is calibrated. Returns the truth, ``{shape: {path: (value,
    esd)}}`` and the TCH result, which the test plots.
    """
    from tests.test_lab_instrument import _lab6_phase

    def instrument(shape):
        ins = rx.Instrument.bragg_brentano(monochromator_two_theta=26.6)
        ins.source.dispersion = rx.Dispersion()     # declared, not inherited
        ins.profile.shape = shape
        ins.profile.u.value, ins.profile.v.value = _BIAS_U, _BIAS_V
        ins.profile.w.value = _BIAS_W
        ins.profile.x.value = _BIAS_X + (_BIAS_LOR if case == "calib" else 0.0)
        return ins

    def phase(scale):
        ph = _lab6_phase()
        ph.scale.value = scale
        if case == "sample":
            ph.lor_size.value = _BIAS_LOR
        return ph

    tt = np.arange(18.0, 140.0, 0.02)
    structure, ins = rx.Structure(phases=[phase(5e-5)]), instrument("voigt")
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
    table = ParameterTable(structure, ins)
    peaks = compile_model(structure, ins, blank, window_area_tol=1e-6).evaluate(
        table.decode(table.x0()))
    k = counts / float(peaks.max())
    y = np.random.default_rng(PATTERN_BIAS_SEED).poisson(peaks * k + 100.0)
    y = y.astype(np.float64)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1.0)).tolist())

    truth = {"phases.0.scale": 5e-5 * k, "phases.0.cell.a": 4.1568,
             "phases.0.atoms.La.biso": 0.36, "phases.0.atoms.B.biso": 0.28}
    free = ["phases.*.scale", "phases.*.atoms.*.biso", "instrument.background.*"]
    if case == "sample":
        truth["phases.0.lor_size"] = _BIAS_LOR
        free += ["phases.*.cell.*", "phases.*.lor_size"]
    else:
        del truth["phases.0.cell.a"]
        truth.update({"instrument.profile.u": _BIAS_U, "instrument.profile.v": _BIAS_V,
                      "instrument.profile.w": _BIAS_W,
                      "instrument.profile.x": _BIAS_X + _BIAS_LOR,
                      "instrument.profile.y": 0.0})
        free += [f"instrument.profile.{c}" for c in "uvwxy"]

    answers, tch_result = {}, None
    for shape in ("voigt", "tchz_pv"):
        start = instrument(shape)
        start.background.coefficients[0].value = 100.0
        ref = rx.Refinement(rx.Structure(phases=[phase(5e-5 * k)]), start)
        result = ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", free)]))
        assert result.status == "converged", (shape, result.status)
        rows = {r.path: r for r in result.parameters}
        answers[shape] = {p: (rows[p].value, rows[p].stderr) for p in truth}
        tch_result = result
    return truth, answers, tch_result


@pytest.mark.parametrize(("case", "counts"), list(MANUAL_PATTERN_BIAS))
def test_tch_pattern_bias_on_a_voigt_pattern_is_the_size_the_manual_quotes(case, counts):
    """The pseudo-Voigt's 1.3 % shape error, read where a user reads it.

    The manual's point is the esd column: the widths stay about 2.5 esd off
    from 10⁴ counts to 10⁶, because the bias grows with the counts while the
    shape misfit, carried into every esd through χ², stops the esd shrinking.
    The scale's bias falls inside one esd by 10⁶.
    """
    from rietx.viz.plots import plot_result

    truth, answers, tch_result = _tch_bias_on_a_voigt_pattern(case, counts)
    OUT.mkdir(exist_ok=True)
    stem = f"voigt_pattern_bias_{case}_{counts:.0e}"
    plot_result(tch_result, path=str(OUT / f"{stem}.png"))
    plot_result(tch_result, path=str(OUT / f"{stem}_zoom.png"), two_theta_limits=(28.5, 31.0))

    def bias(path):
        """(TCH - Voigt) for one path, and the same in the TCH fit's esd."""
        delta = answers["tchz_pv"][path][0] - answers["voigt"][path][0]
        return delta, delta / answers["tchz_pv"][path][1]

    quoted = MANUAL_PATTERN_BIAS[(case, counts)]
    measured = {
        "pct": {p: 100.0 * bias(p)[0] / truth[p] for p in quoted.get("pct", {})},
        "abs": {p: bias(p)[0] for p in quoted.get("abs", {})},
        "esd": {p: bias(p)[1] for p in quoted.get("esd", {})},
    }
    for kind, tolerance in (("pct", 0.05), ("abs", 0.05), ("esd", 0.15)):
        for path, value in quoted.get(kind, {}).items():
            got = measured[kind][path]
            assert abs(got - value) <= tolerance * abs(value), (
                f"{path}: measured {got:.4g} ({kind}), the manual quotes {value}")
    for path, bound in quoted.get("below", {}).items():
        assert abs(bias(path)[1]) < bound, f"{path}: {bias(path)[1]:.2f} esd, not under {bound}"
