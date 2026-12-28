"""WP-1018 — peak picking, and above all the **σ pull calibration**.

The gate this file exists for is :func:`test_sigma_pull_calibration`: every
tolerance the indexing engines will use is a multiple of the σ(2θ) that
``pick_peaks`` reports, so a σ of the wrong *scale* silently mis-weights every
line downstream.  A pull ensemble is the only way to check it — fit many noise
realisations of a pattern whose peak positions are known exactly, and ask
whether ``(2θ_fit − 2θ_true)/σ_fit`` is a standard normal.  Rwp, χ² and eyeball
overlays cannot see a σ that is uniformly 40 % too small.

The truth in that ensemble comes from **the package's own forward model** rather
than from the fitter's, which is the whole point: ``compile_model`` puts each
emission line at its own Bragg angle with its own Lorentz-polarisation factor,
its own Caglioti width and its own FCJ smear, and the group fitter shares one
width across the pair, ties the Kα2 amplitude to the Kα1 one, and holds the
background at a rolling low quantile.  Every one of those is an approximation the
pull test prices.

The rest of the file is one test per defect this WP found by running it (see the
WP handover log), because none of the five was visible by reading the code.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import rietx as rx
from rietx import Instrument, PatternData, fit_peaks, pick_peaks
from rietx.crystallography.lattice import d_spacings
from rietx.indexing import peakfit
from rietx.indexing.diagnostics import peak_diagnostics
from rietx.indexing.peakfit import GroupFit, _fit_at, _GroupModel, fit_group
from rietx.indexing.peaks import (
    Detection,
    PeakGroup,
    _debiased_envelope,
    _secondary_line_two_theta,
    detect_peaks,
    group_at,
    predicted_fwhm,
)
from rietx.indexing.pick import _not_separable
from rietx.model import compiled
from rietx.model.corrections import lorentz_polarization
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.indexing import (
    PEAK_ASSUMED_ESD_DEG,
    PEAK_MIN_USABLE_LINES,
    PEAK_UNUSABLE_FLAGS,
    ObservedPeak,
    PeakList,
    q_esd_of_two_theta,
    q_of_two_theta,
)
from rietx.schemas.instrument import BackgroundChebyshev
from tests.test_schemas import make_lab6

OUT = __import__("pathlib").Path(__file__).parent / "output"

TT_LO, TT_HI, STEP = 20.0, 90.0, 0.02
#: Lab profile coefficients: FWHM ≈ 0.076-0.14° over the range.  Not the
#: ``ProfileTCHZ`` default, which is a *synchrotron* line (W = 1e-3 deg², FWHM ≈
#: 0.03°) and is wrong on lab data by an order of magnitude (WP-1028).
LAB_UVWXY = dict(u=0.004, v=-0.002, w=0.004, x=0.02, y=0.0)


# ----------------------------------------------------------------------
# Synthetic patterns from the package's own forward model
# ----------------------------------------------------------------------
def _instrument(radiation: str = "CuKa", *, synchrotron: bool = False,
                axial: tuple[float, float] = (0.0, 0.0)) -> Instrument:
    if synchrotron:
        ins = Instrument.debye_scherrer(wavelength=1.5405929)
    else:
        ins = Instrument.bragg_brentano(radiation=radiation)
    for name, value in LAB_UVWXY.items():
        getattr(ins.profile, name).value = value
    ins.geometry.axial_sl.value, ins.geometry.axial_hl.value = axial
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (200.0, -20.0, 5.0)])
    return ins


def _forward(instrument: Instrument, *, scale: float = 3e-3,
             tt_lo: float = TT_LO, tt_hi: float = TT_HI):
    """(noise-free counts, grid, true Kα1 positions) for a LaB6 pattern.

    The positions are Bragg's law on the *same* cell the forward model compiled,
    with no zero shift or displacement declared, so they are exact rather than
    fitted — which is what a pull ensemble needs.
    """
    structure = make_lab6()
    structure.phases[0].scale.value = scale
    tt = np.arange(tt_lo, tt_hi, STEP)
    blank = PatternData(two_theta=tt.tolist(),
                        intensity=np.zeros_like(tt).tolist())
    model = compile_model(structure, instrument, blank, mode="rietveld")
    table = ParameterTable(structure, instrument)
    y = model.evaluate(table.decode(table.x0()))

    ph = structure.phases[0]
    cell = (ph.cell.a.value, ph.cell.b.value, ph.cell.c.value,
            ph.cell.alpha.value, ph.cell.beta.value, ph.cell.gamma.value)
    d = d_spacings(model.phases[0].reflections.hkl, *cell)
    s = instrument.source.lines[0].wavelength.value / (2.0 * d)
    truth = 2.0 * np.degrees(np.arcsin(s[s < 1.0]))
    truth = np.sort(truth[(truth > tt_lo + 0.5) & (truth < tt_hi - 0.5)])
    # distinct reflections may share a d (cubic 300/221) — one peak, one truth
    truth = truth[np.concatenate([[True], np.diff(truth) > 1e-6])]
    return y, np.asarray(model.tt), truth


def _noisy(y_true: np.ndarray, grid: np.ndarray, seed: int) -> PatternData:
    rng = np.random.default_rng(seed)
    y = rng.poisson(np.maximum(y_true, 1.0)).astype(float)
    return PatternData(two_theta=grid.tolist(), intensity=y.tolist())


def _pulls(instrument: Instrument, y_true, grid, truth, seeds) -> dict:
    """Fit every seed's realisation and collect the position pulls."""
    pull, matched, extra = [], [], 0
    for seed in seeds:
        obs = pick_peaks(_noisy(y_true, grid, seed), instrument).usable()
        found = 0
        for p in obs:
            k = int(np.argmin(np.abs(truth - p.two_theta)))
            if abs(truth[k] - p.two_theta) < 0.5 * p.fwhm and p.two_theta_esd > 0:
                pull.append((p.two_theta - truth[k]) / p.two_theta_esd)
                found += 1
            else:
                extra += 1
        matched.append(found)
    a = np.array(pull)
    return {"pull": a, "mean": float(a.mean()), "std": float(a.std(ddof=1)),
            "n": len(a), "per_pattern": float(np.mean(matched)), "extra": extra}


# ----------------------------------------------------------------------
# The gate
# ----------------------------------------------------------------------
#: Noise realisations per configuration.  The WP asked for 200 groups, which is
#: ample for the ``std`` bar and **not enough for the mean one**: with a pull std
#: of 1 the standard error of the mean over 200 groups is 0.07, half the 0.15 bar
#: itself, so a 200-group subsample of this very ensemble wanders to -0.15 while
#: the converged value is -0.08.  100 patterns × 13 reflections puts the standard
#: error at 0.03, and :func:`test_sigma_pull_calibration` asserts that margin
#: rather than trusting it — a bar within noise of the estimate is not a gate.
PULL_PATTERNS = 100


@pytest.mark.parametrize("label,instrument", [
    # A single emission line prices the estimator, the window truncation and the
    # frozen background.  Measured: +0.03.
    ("synchrotron", _instrument(synchrotron=True)),
    # The Cu Kα doublet prices the constrained pair on top, and it is the case
    # that carries a residual bias: -0.08 ± 0.03, i.e. 2e-5° — a fortieth of a
    # channel, 1/4000 of a FWHM.  Four candidate mechanisms were measured and
    # *excluded*: the rolling-quantile background (handing the fit the exact
    # background moves it by 0.02), the neighbours' unmodelled tails (cropping to
    # one isolated reflection keeps it), the per-line Caglioti width the fitter
    # shares (generating truth with per-line widths changes nothing), and the
    # Poisson weight taken from the noisy data rather than the model (nothing).
    # In isolation — exact background, exact seed — the same doublet fit is
    # unbiased to ±0.02 over 400 realisations, so what is left is in the
    # detection-seeded window, not in the estimator.
    ("lab Cu Kα doublet", _instrument()),
])
def test_sigma_pull_calibration(label, instrument):
    """**The gate the whole downstream tolerance model rests on.**

    ~1300 fitted lines per configuration, from fixed-seed Poisson realisations of
    a forward-model LaB6 pattern.  ``std`` is the calibration proper: it is the
    ratio of the *actual* scatter of the position estimator to the σ this package
    reports, so 1.0 means a "2σ" statement downstream really is one.
    """
    mean_bar = 0.15                 # WP-1018's pre-measurement prediction
    y_true, grid, truth = _forward(instrument)
    got = _pulls(instrument, y_true, grid, truth,
                 range(1000, 1000 + PULL_PATTERNS))

    assert got["n"] >= 200, f"{label}: only {got['n']} matched lines"
    se = got["std"] / np.sqrt(got["n"])
    assert 3.0 * se < mean_bar, (
        f"{label}: standard error of the mean pull is {se:.3f}, so a "
        f"{mean_bar} bar cannot distinguish a bias from sampling — raise "
        "PULL_PATTERNS rather than the bar")
    assert got["per_pattern"] >= 0.9 * len(truth), (
        f"{label}: {got['per_pattern']:.1f} of {len(truth)} reflections found "
        "per pattern — detection is losing lines, so the pull ensemble is "
        "conditioned on the easy ones")
    assert abs(got["mean"]) < mean_bar, (
        f"{label}: mean pull {got['mean']:+.3f} — a *bias*, which no amount of "
        "counting removes and which σ cannot report")
    assert 0.85 <= got["std"] <= 1.20, (
        f"{label}: pull std {got['std']:.3f} — the reported σ(2θ) is "
        f"{'optimistic' if got['std'] > 1.2 else 'pessimistic'} by "
        f"{abs(got['std'] - 1.0) * 100:.0f} %, so every tolerance downstream is "
        "mis-scaled by the same factor")


def test_pull_calibration_writes_overlays():
    """Per-group overlays to ``tests/output/`` — Rwp hides locally-bad fits, and
    a pull statistic hides a group that fitted the wrong feature."""
    import matplotlib.pyplot as plt

    instrument = _instrument()
    y_true, grid, truth = _forward(instrument)
    data = _noisy(y_true, grid, 1000)
    det = detect_peaks(data, instrument)
    peaks = pick_peaks(data, instrument)

    OUT.mkdir(exist_ok=True)
    n = min(6, len(det.groups))
    fig, axes = plt.subplots(2, 3, figsize=(13, 7))
    for ax, group in zip(np.ravel(axes)[:n], det.groups[:n]):
        s = slice(group.i0, group.i1)
        x = det.two_theta[s]
        ax.plot(x, det.intensity[s], "k.", ms=3, label="obs")
        ax.plot(x, det.envelope[s], "g-", lw=0.8, label="frozen background")
        m = _GroupModel(det, group, instrument, group.n, group.seed_fwhm)
        m.freeze(group.seed_two_theta)
        fit = _fit_at(det, group, instrument, group.seed_two_theta)
        if fit.n:
            p = m.pack(fit.gamma_g, fit.gamma_l, fit.two_theta, fit.intensity)
            ax.plot(x, det.envelope[s] + m.model(p), "r-", lw=1.0, label="calc")
            for tt in fit.two_theta:
                ax.axvline(tt, color="r", ls=":", lw=0.8)
        for tt in truth[(truth > x[0]) & (truth < x[-1])]:
            ax.axvline(tt, color="b", ls="--", lw=0.8)
        ax.set_title(f"group {group.n} comp, χ²_red {fit.chi2_red:.2f}",
                     fontsize=9)
        ax.set_xlabel("2θ (°)")
    fig.suptitle("WP-1018 per-group fits — blue dashed = forward-model truth")
    fig.tight_layout()
    fig.savefig(OUT / "peak_picking_groups.png", dpi=110)

    fig2, ax = plt.subplots(figsize=(11, 4))
    ax.plot(det.two_theta, det.intensity, "k-", lw=0.5, label="obs")
    ax.plot(det.two_theta, det.envelope, "g-", lw=0.8, label="envelope")
    for p in peaks.usable():
        ax.axvline(p.two_theta, color="r", ls=":", lw=0.6)
    ax.set_yscale("log")
    ax.set_xlabel("2θ (°)")
    ax.set_title(f"{len(peaks.usable())} usable lines of {len(truth)} "
                 "reflections; red = fitted positions")
    ax.legend(fontsize=8)
    fig2.tight_layout()
    fig2.savefig(OUT / "peak_picking_pattern.png", dpi=110)
    assert (OUT / "peak_picking_groups.png").exists()


# ----------------------------------------------------------------------
# The analytic group Jacobian
# ----------------------------------------------------------------------
def _fd_jacobian(m: _GroupModel, p: np.ndarray) -> np.ndarray:
    """Central differences on the residual, with a per-parameter step."""
    out = np.zeros((len(m.x), len(p)))
    for k in range(len(p)):
        h = 1e-6 * max(abs(p[k]), 1.0)
        lo, hi = p.copy(), p.copy()
        lo[k] -= h
        hi[k] += h
        out[:, k] = (m.residual(hi) - m.residual(lo)) / (2.0 * h)
    return out


def _toy_group(instrument: Instrument, positions, fwhm=0.09, area=2.0e4,
               bkg=200.0):
    """A synthetic window and the group model over it, no detection involved."""
    x = np.arange(min(positions) - 5 * fwhm, max(positions) + 5 * fwhm, STEP)
    env = np.full_like(x, bkg)
    grp = PeakGroup(i0=0, i1=len(x), seed_two_theta=np.asarray(positions,
                                                              dtype=float),
                    seed_fwhm=fwhm,
                    from_shoulder=np.zeros(len(positions), dtype=bool))
    det = Detection(x, env.copy(), np.sqrt(env), env, [grp], fwhm, fwhm, 1.0, 0,
                    np.zeros(0))
    m = _GroupModel(det, grp, instrument, len(positions), fwhm)
    m.freeze(np.asarray(positions, dtype=float))
    p = m.pack(0.8 * fwhm, 0.2 * fwhm, np.asarray(positions, dtype=float),
               np.full(len(positions), area))
    det.intensity[:] = env + m.model(p)
    det.sigma[:] = np.sqrt(np.maximum(det.intensity, 1.0))
    return det, grp, m, p


@pytest.mark.parametrize("label,instrument,positions", [
    ("synchrotron single line", _instrument(synchrotron=True), [40.0]),
    ("lab doublet", _instrument(), [40.0]),
    ("symmetric FCJ", _instrument(axial=(0.02, 0.02)), [30.0]),
    # S/L == H/L is a genuine corner of the FCJ profile (WP-0601), so the
    # asymmetric case is the one that exercises the general branch
    ("asymmetric FCJ", _instrument(axial=(0.03, 0.01)), [30.0]),
    ("overlapping pair", _instrument(), [40.0, 40.06]),
    ("true Voigt", _instrument(), [40.0]),
])
def test_group_jacobian_matches_finite_differences(label, instrument, positions):
    """Analytic Jacobian against central differences, column by column.

    Covers both cheap scalar finite differences the fitter takes on purpose (the
    (Γ_G, Γ_L) → (w₁, w₂) width map and the FCJ node vectors' motion with
    position) and the emission-line chain d(2θ_l)/d(2θ₀).
    """
    if label == "true Voigt":
        instrument = instrument.model_copy(deep=True)
        instrument.profile.shape = "voigt"
    _det, _grp, m, p = _toy_group(instrument, positions)
    ana, fd = m.jacobian(p), _fd_jacobian(m, p)
    scale = np.maximum(np.abs(fd).max(axis=0), 1e-12)
    err = np.abs(ana - fd).max(axis=0) / scale
    assert err.max() < 5e-5, f"{label}: worst column {err.argmax()} off {err.max():.2e}"


@pytest.mark.skipif(not compiled.available(), reason="no rietx-kernels wheel")
@pytest.mark.parametrize("axial", [(0.0, 0.0), (0.02, 0.02), (0.03, 0.01)])
def test_the_kernels_draw_the_shapes_the_numpy_loop_draws(axial):
    """Two lines, two components, and a second emission line past 180° in one
    of them; the loop over :meth:`_GroupModel._shape_terms` is the oracle."""
    instrument = _instrument(axial=axial)
    top = 2 * np.degrees(np.arcsin(instrument.source.lines[0].wavelength.value
                                   / instrument.source.lines[1].wavelength.value))
    for positions in ([30.0, 30.1], [top - 0.1, top + 0.05]):
        *_, m, p = _toy_group(instrument, positions)
        gg, gl, pos, _inten = m.unpack(p * 1.0002)
        w1, w2 = m._widths(gg, gl)
        planes = m._compiled_shapes(pos, w1, w2)
        loop = [m._shape_terms(j, il, float(pos[j]), w1, w2)
                for j in range(m.n) for il in range(len(m.lam))]
        for got, want in zip(planes, zip(*loop, strict=True), strict=True):
            want = np.array(want)
            # the node vectors' own difference over 1e-5 deg carries the
            # position column's rounding, so its bound is the larger
            np.testing.assert_allclose(got, want, rtol=0,
                                       atol=1e-8 * np.abs(want).max())
        assert np.any(loop[0][0])


# ----------------------------------------------------------------------
# A caller's own positions are solved to the end; detection's proposals are not
# ----------------------------------------------------------------------
def _three_seeds_on_one_line():
    """One noisy line under three seeds: a valley TRF crawls along."""
    instrument = _instrument(axial=(0.02, 0.02))
    det, grp, *_ = _toy_group(instrument, [40.0])
    det.intensity[:] += (np.sqrt(det.intensity)
                         * np.random.default_rng(4).standard_normal(len(det.sigma)))
    return det, grp, instrument, np.array([39.95, 40.0, 40.05])


def test_a_callers_positions_are_finished_by_the_second_driver(monkeypatch):
    """The LM driver takes over from TRF's point and lands on TRF's own answer."""
    det, grp, instrument, seeds = _three_seeds_on_one_line()
    calls = []
    real = peakfit.minimize
    monkeypatch.setattr(peakfit, "minimize",
                        lambda *a, **k: calls.append(1) or real(*a, **k))
    slow = _fit_at(det, grp, instrument, seeds)
    assert not calls and slow.converged
    quick = peakfit.fit_group_at(det, grp, instrument, seeds)
    assert calls and quick.converged
    assert quick.chi2_red == pytest.approx(slow.chi2_red, rel=1e-8)
    for name in ("two_theta", "intensity"):
        moved = np.abs(getattr(quick, name) - getattr(slow, name))
        assert np.all(moved < 0.05 * getattr(slow, name + "_esd")), name
    np.testing.assert_allclose(quick.two_theta_esd, slow.two_theta_esd, rtol=0.05)


def test_a_solve_the_first_driver_ends_never_meets_the_second(monkeypatch):
    det, grp, instrument, _seeds = _three_seeds_on_one_line()
    monkeypatch.setattr(peakfit, "minimize",
                        lambda *a, **k: pytest.fail("TRF had converged"))
    assert peakfit.fit_group_at(det, grp, instrument, np.array([40.01])).converged


def test_detection_keeps_the_one_driver(monkeypatch):
    """A finished trial can earn a component a budget-bound one did not."""
    det, grp, instrument, seeds = _three_seeds_on_one_line()
    grp.seed_two_theta, grp.from_shoulder = seeds, np.zeros(3, dtype=bool)
    monkeypatch.setattr(peakfit, "minimize",
                        lambda *a, **k: pytest.fail("detection finished a solve"))
    monkeypatch.setattr(peakfit, "TRF_EVALUATIONS", 1)
    assert peakfit.fit_group(det, grp, instrument).n >= 1


def test_two_components_on_one_position_are_unmeasured():
    """At one position they are one line, and no split of it is a measurement."""
    instrument = _instrument()
    det, grp, *_ = _toy_group(instrument, [40.0])
    seeds = np.array([40.0, 40.0 + 1e-12])
    fit = peakfit.fit_group_at(det, grp, instrument, seeds)
    assert abs(np.diff(fit.two_theta)[0]) < 1e-9
    assert np.all(np.isinf(fit.two_theta_esd)) and np.all(np.isinf(fit.intensity_esd))
    assert fit.intensity.sum() == pytest.approx(2.0e4, rel=1e-3)


def test_a_line_beside_an_empty_component_never_reads_as_measured():
    """One of these starts gave ±75° at I/σ 1.9 and a usable line (WP-2347).

    The empty component's column makes the normal matrix singular to rounding.
    Whether the inverse keeps or cuts that direction is chance, start by start.
    """
    from tests.test_acceptance_qpa_roundrobin import DATA as QARR
    from tests.test_acceptance_qpa_roundrobin import qarr_instrument

    path = QARR / "zircon.prn"
    if not path.is_file():
        pytest.skip("IUCr round-robin zircon pattern not present")
    data = rx.read_pattern(path)
    for k in range(24):
        for p in fit_peaks(data, qarr_instrument(), [104.14, 104.1575 + 1e-4 * k]).peaks:
            assert "position_unmeasured" in p.flags and not p.usable, (k, p)


def test_recovered_positions_and_esds_on_a_clean_group():
    """A noiseless group fits its own truth to well inside a channel."""
    instrument = _instrument()
    det, grp, _m, _p = _toy_group(instrument, [40.0])
    fit = _fit_at(det, grp, instrument, np.array([40.02]))   # seeded off-truth
    assert fit.converged
    assert fit.two_theta[0] == pytest.approx(40.0, abs=1e-4)
    assert not fit.at_bound[0]


# ----------------------------------------------------------------------
# The doublet is a constrained pair: the reported position is Kα1
# ----------------------------------------------------------------------
def test_fitted_position_is_the_kalpha1_position():
    """Not the doublet centroid, which is the number a stripping method reports.

    The centroid of a Cu Kα pair sits ``weight/(1+weight)`` of the split above
    Kα1 — 0.026° at 30°, some 40σ on these lines — so the two answers are not
    within noise of each other, which is why this is a property test and not a
    tolerance.
    """
    instrument = _instrument()
    y_true, grid, truth = _forward(instrument)
    peaks = pick_peaks(_noisy(y_true, grid, 4242), instrument)
    lam = [ln.wavelength.value for ln in instrument.source.lines]
    w = instrument.source.lines[1].weight.value

    n_checked = 0
    for p in peaks.usable():
        k = int(np.argmin(np.abs(truth - p.two_theta)))
        if abs(truth[k] - p.two_theta) > 0.5 * p.fwhm:
            continue
        tt2 = float(_secondary_line_two_theta(np.array([truth[k]]), instrument)[0, 0])
        centroid = (truth[k] + w * tt2) / (1.0 + w)
        assert abs(p.two_theta - truth[k]) < 6.0 * p.two_theta_esd
        assert abs(p.two_theta - centroid) > 3.0 * p.two_theta_esd
        n_checked += 1
    assert n_checked >= 10
    assert lam[1] > lam[0]      # the alias is above its parent, always


def test_doublet_amplitude_carries_the_lorentz_polarization_ratio():
    """The held ratio is ``weight × Lp(2θ_Kα2)/Lp(2θ_Kα1)``, not ``weight``.

    Each line diffracts at its own Bragg angle, so it carries its own Lp — the
    forward model's own per-line treatment.  Ignoring it biased the fitted Kα1
    position by −2e-4° and the mean σ pull by −0.07 (WP-1018).
    """
    instrument = _instrument()
    _det, _grp, m, _p = _toy_group(instrument, [30.4])
    tt2 = float(_secondary_line_two_theta(np.array([30.4]), instrument)[0, 0])
    lp = lorentz_polarization(np.array([tt2, 30.4]),
                              instrument.source.polarization.value)
    want = instrument.source.lines[1].weight.value * float(lp[0] / lp[1])
    assert m.line_gain[0, 0] == 1.0                  # primary line is the unit
    assert m.line_gain[0, 1] == pytest.approx(want, rel=1e-12)
    assert m.line_gain[0, 1] < instrument.source.lines[1].weight.value


# ----------------------------------------------------------------------
# One test per defect found by running it
# ----------------------------------------------------------------------
def test_resolved_doublet_does_not_manufacture_lines():
    """Defect 1: at high angle the Kα2 *maximum* is its own detection.

    Each group is fitted independently *with its own full doublet*, so a
    surviving Kα2 detection comes back as a real line with real intensity.  The
    count is the assertion: one usable line per reflection, no more.
    """
    instrument = _instrument()
    y_true, grid, truth = _forward(instrument)
    data = _noisy(y_true, grid, 7)
    det = detect_peaks(data, instrument)
    peaks = pick_peaks(data, instrument)

    assert len(det.alias_two_theta) >= 8, "no Kα2 aliases recognised at all"
    assert len(peaks.usable()) <= len(truth) + 1
    codes = {d.code for d in peaks.diagnostics}
    assert "PEAK_KALPHA2_ALIAS" in codes
    # and the aliases really are at the predicted Kα2 positions
    pred = _secondary_line_two_theta(truth, instrument).ravel()
    for tt in det.alias_two_theta:
        assert np.min(np.abs(pred - tt)) < 0.05


def test_undersampled_resolved_doublet_does_not_manufacture_lines():
    """Defect 1 again, where a FWHM spans under 1/0.3 ≈ 3.3 channels.

    The alias screen compares two **channel maxima** — the candidate, and Bragg's
    law applied to its parent — so their disagreement is up to one step on top
    of any physical one.  The preset's own profile (FWHM ≈ 0.032°, not
    ``LAB_UVWXY``) at this file's 0.02° step puts the 0.3-FWHM tolerance at
    0.0097°, under that step: measured, one Kα2 alias per pattern (84.11°, and
    108.15° on one seed) slipped past and came back as a line, which is what
    took a clean Cu Kα rock salt to ``indexed_fraction_low`` (7 of 9 lines).
    """
    instrument = Instrument.bragg_brentano(radiation="CuKa")
    instrument.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (200.0, -20.0, 5.0)])
    y_true, grid, truth = _forward(instrument, tt_lo=20.0, tt_hi=130.0)
    for seed in range(5):
        usable = pick_peaks(_noisy(y_true, grid, seed), instrument).usable()
        found = np.array([p.two_theta for p in usable])
        stray = [round(float(t), 3) for t in found
                 if np.min(np.abs(truth - t)) > 0.01]
        assert not stray, f"seed {seed}: Kα2 aliases kept as lines: {stray}"
        # and the positive arm: every reflection is still found, once
        assert len(found) == len(truth)
        assert np.max(np.min(np.abs(found[:, None] - truth[None, :]),
                             axis=0)) < 0.01


def test_unresolved_kalpha2_shoulder_is_not_a_line():
    """Defect 5: the *unresolved* half of defect 1, and it is worse.

    Where the split is close to a FWHM the Kα2 has no maximum of its own, so the
    alias filter cannot see it — but it does have a curvature shoulder, which
    cleared the 5σ seeder, landed *outside* the half-FWHM grouping gap, formed a
    **singleton** group of its own, and came back as a line with an esd.  ΔBIC
    could not refuse it: a singleton is judged against "no peak at all", and
    there genuinely is intensity there.  Measured on the LaB6 110 line at
    30.387° (split 0.0775° against a 0.082° FWHM), it produced one extra line
    per pattern at ~30.46° and a −21 mean σ pull on that reflection.
    """
    instrument = _instrument()
    y_true, grid, truth = _forward(instrument, tt_lo=29.0, tt_hi=32.0)
    assert len(truth) == 1
    tt2 = float(_secondary_line_two_theta(truth, instrument)[0, 0])

    for seed in range(1000, 1006):
        data = _noisy(y_true, grid, seed)
        peaks = pick_peaks(data, instrument, two_theta_limits=(29.0, 32.0))
        usable = peaks.usable()
        assert len(usable) == 1, (
            f"seed {seed}: {[round(p.two_theta, 3) for p in usable]} — the Kα2 "
            f"shoulder at {tt2:.3f}° came back as a line")
        assert usable[0].two_theta == pytest.approx(float(truth[0]), abs=2e-3)

    # with shoulders switched off entirely the answer must be the same line
    off = pick_peaks(_noisy(y_true, grid, 1000), instrument, shoulders=False,
                     two_theta_limits=(29.0, 32.0))
    assert len(off.usable()) == 1


def test_shoulder_seeder_threshold_is_the_filters_own_noise():
    """Defect 2: differentiating twice amplifies white noise by ~1/step².

    A threshold written against the per-channel σ passed essentially every noise
    dip (hundreds of seeds on a three-peak pattern).  The Savitzky-Golay
    coefficient norm is the right noise scale, and on pure background the seeder
    must return nothing at all.
    """
    instrument = _instrument()
    tt = np.arange(20.0, 60.0, STEP)
    rng = np.random.default_rng(3)
    y = rng.poisson(np.full_like(tt, 400.0)).astype(float)
    data = PatternData(two_theta=tt.tolist(), intensity=y.tolist())

    det = detect_peaks(data, instrument)
    assert det.n_shoulder_seeds == 0, (
        f"{det.n_shoulder_seeds} curvature seeds on pure Poisson background")
    assert len(pick_peaks(data, instrument).usable()) == 0


def test_background_envelope_debias_is_unbiased_on_flat_counts():
    """Defect 4: ``background_envelope`` is a rolling *low* quantile.

    It sits ≈1.28σ below the mean for flat Poisson counts, which turns a nominal
    5σ detection threshold into ≈3.7σ.  The debiased envelope must land on the
    true level to a fraction of σ — and it is the envelope, not just ``net``,
    that has to be corrected, because the envelope is also the fitter's
    additively-held background.
    """
    tt = np.arange(20.0, 60.0, STEP)
    rng = np.random.default_rng(11)
    level = 400.0
    y = rng.poisson(np.full_like(tt, level)).astype(float)

    from rietx.background import background_envelope
    raw = background_envelope(tt, y)
    fixed = _debiased_envelope(tt, y)
    sigma = np.sqrt(level)

    assert (level - float(np.median(raw))) / sigma > 0.8       # biased low
    assert abs(float(np.median(fixed)) - level) < 0.2 * sigma  # and corrected


def test_singleton_shoulder_must_earn_its_parameters():
    """Defect 3: a shoulder seed that lands alone faced no test at all.

    ``_prune_shoulders`` must reject a component seeded on a feature that is not
    there, against the no-peak-at-all hypothesis.
    """

    instrument = _instrument()
    fwhm = 0.09
    x = np.arange(39.0, 41.0, STEP)
    env = np.full_like(x, 400.0)
    rng = np.random.default_rng(5)
    y = rng.poisson(env).astype(float)          # background only
    grp = PeakGroup(i0=0, i1=len(x), seed_two_theta=np.array([40.0]),
                    seed_fwhm=fwhm, from_shoulder=np.array([True]))
    det = Detection(x, y, np.sqrt(np.maximum(y, 1.0)),
                    _debiased_envelope(x, y), [grp], fwhm, fwhm, 1.0, 1,
                    np.zeros(0))
    assert fit_group(det, grp, instrument).n == 0

    # a real line at the same place, seeded the same way, survives
    det2, grp2, _m, _p = _toy_group(instrument, [40.0])
    grp2.from_shoulder[:] = True
    assert fit_group(det2, grp2, instrument).n == 1


# ----------------------------------------------------------------------
# Q propagation, `from_positions`, and the list-level diagnostics
# ----------------------------------------------------------------------
def test_q_esd_matches_a_central_difference():
    """σ(Q) is the exact derivative — the π/90 the docstring warns about.

    Half of that constant is the θ = (2θ)/2 chain and half the degree
    conversion, and applying only one of the two is a factor-of-two error in
    every downstream weight.
    """
    lam = 1.5405929
    tt = np.array([5.0, 20.0, 47.3, 90.0, 140.0])
    h = 1e-6
    fd = (q_of_two_theta(tt + h, lam) - q_of_two_theta(tt - h, lam)) / (2 * h)
    got = q_esd_of_two_theta(tt, np.ones_like(tt), lam)
    assert np.allclose(got, np.abs(fd), rtol=1e-7)


@settings(max_examples=40, deadline=None)
@given(st.lists(st.floats(min_value=5.0, max_value=150.0), min_size=1,
                max_size=30, unique_by=lambda v: round(v, 3)),
       st.floats(min_value=0.5, max_value=2.5))
def test_from_positions_round_trip(positions, wavelength):
    """``from_positions`` is the form an external list arrives in.

    Round-trip through JSON as well: Q is a *derived* field with a validator, so
    a list that cannot be rebuilt from its own serialisation would fail exactly
    where a project file is reloaded.
    """
    tt = np.array(sorted(positions))
    pl = PeakList.from_positions(tt, wavelength)

    assert [p.two_theta for p in pl.peaks] == pytest.approx(sorted(tt))
    assert pl.source == "positions"
    assert all("sigma_assumed" in p.flags for p in pl.peaks)
    assert all(p.two_theta_esd == PEAK_ASSUMED_ESD_DEG for p in pl.peaks)
    assert pl.usable() == pl.peaks          # assumed σ is still evidence
    assert np.allclose(pl.q(), q_of_two_theta(tt, wavelength))
    assert np.allclose([p.d for p in pl.peaks], pl.q() ** -0.5)

    again = PeakList.model_validate_json(pl.model_dump_json())
    assert again.q() == pytest.approx(pl.q())
    assert {d.code for d in peak_diagnostics(pl)} >= {"PEAK_SIGMA_ASSUMED"}


def test_q_must_not_drift_from_two_theta():
    """The derived field is self-guarding: a hand-built peak with a stale Q is an
    error at construction, not a silently mis-indexed pattern later."""
    ok = dict(two_theta=30.0, two_theta_esd=0.01, intensity=1.0,
              intensity_esd=0.1, fwhm=0.1, eta=0.5, group=0, n_in_group=1,
              chi2_red=1.0)
    lam = 1.54
    q = float(q_of_two_theta(np.array(30.0), lam))
    q_esd = float(q_esd_of_two_theta(np.array(30.0), np.array(0.01), lam))
    good = ObservedPeak(q=q, q_esd=q_esd, **ok)
    PeakList(peaks=[good], wavelength=lam, two_theta_min=20.0,
             two_theta_max=40.0)
    bad = ObservedPeak(q=q * 1.01, q_esd=q_esd, **ok)
    with pytest.raises(ValueError, match="carries q ="):
        PeakList(peaks=[bad], wavelength=lam, two_theta_min=20.0,
                 two_theta_max=40.0)


def _reloaded_with(pl: PeakList, k: int, **update) -> PeakList:
    """``pl`` with peak ``k``'s fields replaced, revalidated as a reload would."""
    peaks = [p.model_copy(update=update) if i == k else p
             for i, p in enumerate(pl.peaks)]
    return PeakList.model_validate_json(
        pl.model_copy(update={"peaks": peaks}).model_dump_json())


def test_q_esd_must_not_drift_from_two_theta_esd():
    """#1236's reproduction: an edit to one line's σ(2θ) that leaves its σ(Q)
    behind is refused on reload, by name and with the remedy.  Before the
    check the edit loaded clean and the engines, which weight lines by
    ``q_esd()``, never saw it."""
    pl = PeakList.from_positions([20.0, 28.0, 33.0, 40.0], wavelength=1.5406,
                                 two_theta_esd=0.002)
    with pytest.raises(ValueError, match=r"peak 1 at 2θ = 28\.0000° carries "
                       r"q_esd = .*PeakList\.from_positions"):
        _reloaded_with(pl, 1, two_theta_esd=3 * pl.peaks[1].two_theta_esd)
    with pytest.raises(ValueError, match="carries q_esd ="):
        _reloaded_with(pl, 2, q_esd=2 * pl.peaks[2].q_esd)
    # the remedy the message names: rebuild, and both σ move together
    tt = [p.two_theta for p in pl.peaks]
    esd = np.array([0.002, 0.006, 0.002, 0.002])
    again = PeakList.from_positions(tt, wavelength=1.5406, two_theta_esd=esd)
    assert again.q_esd()[1] / pl.q_esd()[1] == pytest.approx(3.0)


def test_a_non_finite_esd_pair_agrees_and_a_half_finite_one_does_not():
    """An infinite σ(2θ) means "unmeasured", and σ(Q) is then infinite too;
    a NaN pair is the same statement.  Only a pair where one side is finite
    and the other is not is a drift."""
    pl = PeakList.from_positions([20.0, 28.0, 33.0], wavelength=1.5406)
    inf = float("inf")
    assert _reloaded_with(pl, 0, two_theta_esd=inf, q_esd=inf).peaks[0].q_esd == inf
    nan = float("nan")
    assert np.isnan(_reloaded_with(pl, 0, two_theta_esd=nan, q_esd=nan).peaks[0].q_esd)
    with pytest.raises(ValueError, match="carries q_esd ="):
        _reloaded_with(pl, 0, two_theta_esd=inf)


def test_a_picked_list_survives_its_own_json_round_trip():
    """``pick_peaks``'s constructor (``peaks_of_group``) derives σ(Q) through
    the same function the check uses, merged lines' widened σ(2θ) included,
    so a picked list reloads exactly; this is the path a saved GUI peak
    state takes back in."""
    instrument = _instrument()
    y_true, grid, _ = _forward(instrument, tt_lo=20.0, tt_hi=45.0)
    peaks = pick_peaks(_noisy(y_true, grid, 21), instrument)
    assert peaks.peaks
    again = PeakList.model_validate_json(peaks.model_dump_json())
    assert [p.q_esd for p in again.peaks] == [p.q_esd for p in peaks.peaks]
    want = q_esd_of_two_theta(np.array([p.two_theta for p in peaks.peaks]),
                              np.array([p.two_theta_esd for p in peaks.peaks]),
                              peaks.wavelength)
    assert [p.q_esd for p in peaks.peaks] == pytest.approx(want, rel=1e-12)


def test_short_list_is_a_result_not_an_exception():
    """A short list comes back carrying ``PEAK_LIST_TOO_SHORT`` — a *warning*
    since WP-1043, because the twenty-line bar belongs to the figures of merit
    only: the list is searchable (over the systems its line count supports)
    and merely cannot be scored against published thresholds."""
    instrument = _instrument()
    y_true, grid, truth = _forward(instrument, tt_lo=20.0, tt_hi=45.0)
    peaks = pick_peaks(_noisy(y_true, grid, 21), instrument)
    assert 0 < len(peaks.usable()) < PEAK_MIN_USABLE_LINES
    assert len(truth) < PEAK_MIN_USABLE_LINES
    d = next(d for d in peaks.diagnostics if d.code == "PEAK_LIST_TOO_SHORT")
    assert d.level == "warning"
    assert "searched but not scored" in d.message


def test_synchrotron_width_default_on_lab_data_is_reported():
    """The ``ProfileTCHZ`` default (W = 1e-3 deg², FWHM ≈ 0.03°) is a
    *synchrotron* line; inherited on lab data it lands near a factor of 13, and
    the caller is told rather than having it silently absorbed."""
    truthy = _instrument()
    truthy.profile.w.value = 0.02      # FWHM ≈ 0.19°, an ordinary lab line
    truthy.profile.x.value = 0.06
    y_true, grid, _truth = _forward(truthy)
    data = _noisy(y_true, grid, 31)

    default = Instrument.bragg_brentano()        # profile left at its default
    det = detect_peaks(data, default)
    assert det.fwhm_measured / det.fwhm_predicted > 3.0
    assert det.width_scale > 3.0
    codes = {d.code for d in peak_diagnostics(pick_peaks(data, default), det)}
    assert "PEAK_WIDTH_LAW_MISMATCH" in codes


def test_predicted_fwhm_is_the_instruments_own_law():
    """Detection, the fitter's seeds and ``compile_model``'s windows must not
    disagree about how wide a peak is."""
    instrument = _instrument()
    tt = np.array([20.0, 60.0, 120.0])
    got = predicted_fwhm(tt, instrument)
    assert np.all(np.diff(got) > 0)              # widens with angle here
    assert got[0] == pytest.approx(0.0733, abs=5e-3)


def test_contamination_line_is_flagged_not_subtracted():
    """A Kβ ghost leaves ``usable()`` but stays in ``peaks`` with its reason.

    Stripping is never the alternative: it redistributes the counting noise, so
    what is left has neither the position nor the σ it appears to have.
    """
    instrument = _instrument()
    y_true, grid, truth = _forward(instrument)
    # a Kβ *leak*: every line carries its image at 6 %, which is what a beam
    # does.  Doping one line is a coincidence and since WP-1442 is not flagged.
    lam = instrument.source.lines[0].wavelength.value
    lam_kb = 1.392234
    y = y_true.copy()
    for t in truth:
        g = 2 * np.degrees(np.arcsin(
            lam_kb / lam * np.sin(np.radians(0.5 * float(t)))))
        fw = float(predicted_fwhm(np.array([g]), instrument)[0])
        h = float(y_true[np.argmin(np.abs(grid - float(t)))])
        y = y + 0.06 * h * np.exp(-0.5 * ((grid - g) / (fw / 2.355)) ** 2)
    parent = float(truth[np.argmax([y_true[np.argmin(np.abs(grid - t))]
                                    for t in truth])])
    tt_ghost = 2 * np.degrees(np.arcsin(
        lam_kb / lam * np.sin(np.radians(0.5 * parent))))

    peaks = pick_peaks(_noisy(y, grid, 77), instrument)
    ghosts = [p for p in peaks.peaks if "ghost_kbeta" in p.flags]
    assert ghosts, f"no Kβ ghost flagged at {tt_ghost:.2f}°"
    assert all(not p.usable for p in ghosts)
    assert ghosts[0] not in peaks.usable()
    assert "PEAK_CONTAMINATION_LINE" in {d.code for d in peaks.diagnostics}


@pytest.fixture(scope="module")
def leaking():
    """CPD fluorite with a Kβ image of the whole pattern at 12 %."""
    from tests.test_acceptance_qpa_roundrobin import DATA as QARR
    from tests.test_background_auto import _dope_ghost

    path = QARR / "fluorite.prn"
    if not path.exists():
        pytest.skip("IUCr QPA round-robin dataset not present")
    doped, _ = _dope_ghost(rx.read_pattern(path), 1.54056, 1.3922340, height=0.12)
    return doped, rx.Instrument.bragg_brentano(radiation="CuKa")


def _contamination(diagnostics):
    return [d for d in diagnostics if d.code == "PEAK_CONTAMINATION_LINE"]


def _cubic():
    from rietx.indexing import SearchSpec
    # a small box round fluorite (163 Å³): the claims here are about the lines
    return SearchSpec(systems=("cubic",), centrings={"cubic": ("F",)},
                      max_volume=200.0)


def test_the_left_out_lines_come_with_evidence_and_the_way_back(leaking):
    """An agent reading only the output can say which lines went, on what
    evidence, and which call keeps them (Yue, 2026-12-22, WP-2007)."""
    data, instrument = leaking
    peaks = pick_peaks(data, instrument)
    ghosts = [p for p in peaks.peaks if "ghost_kbeta" in p.flags]
    assert len(ghosts) >= 5
    (d,) = _contamination(peaks.diagnostics)
    assert len(d.where) == len(ghosts)
    assert all("Kβ copy of" in w and "of its intensity" in w for w in d.where)
    assert "strongest reflections searched carry one" in d.message
    assert "flag_contamination=False" in d.suggestion
    assert "kbeta = 'monochromator'" in d.suggestion

    result = rx.index_pattern(data=data, instrument=instrument, spec=_cubic(),
                              validate=False)
    assert _contamination(result.diagnostics) == [d]


def test_flag_contamination_false_keeps_every_line_on_every_entry_point(leaking):
    data, instrument = leaking
    kept = pick_peaks(data, instrument, flag_contamination=False)
    assert not _contamination(kept.diagnostics)
    flagged = pick_peaks(data, instrument)
    assert len(kept.usable()) > len(flagged.usable())

    named = [p.two_theta for p in flagged.usable()]
    named += [p.two_theta for p in flagged.peaks if "ghost_kbeta" in p.flags]
    assert _contamination(rx.fit_peaks(data, instrument, named).diagnostics)
    assert not _contamination(rx.fit_peaks(
        data, instrument, named, flag_contamination=False).diagnostics)

    result = rx.index_pattern(data=data, instrument=instrument, spec=_cubic(),
                              engines=["dichotomy"], validate=False,
                              flag_contamination=False)
    assert not _contamination(result.diagnostics)
    assert result.candidates[0].n_lines == len(kept.usable())

    mono = instrument.model_copy(deep=True)
    mono.source.kbeta = "monochromator"
    assert not _contamination(pick_peaks(data, mono).diagnostics)
    # the declaration reaches a pick and never a list already picked, so the
    # suggestion says to pick again
    stale = rx.index_pattern(flagged, data=data, instrument=mono, spec=_cubic(),
                             engines=["dichotomy"], validate=False)
    (d,) = _contamination(stale.diagnostics)
    assert "pick the peaks again" in d.suggestion


def test_the_switch_beside_a_picked_list_is_refused(leaking):
    """The likeliest misuse: the list already carries the choice."""
    data, instrument = leaking
    peaks = pick_peaks(data, instrument)
    with pytest.raises(ValueError, match=r"pick_peaks\(data, instrument, "
                                         r"flag_contamination=False\)"):
        rx.index_pattern(peaks, flag_contamination=False)


def test_a_line_flagged_with_no_parent_is_named_by_its_position():
    """An edited list, or a hand flag, has no matching copy to quote."""
    from rietx.indexing.diagnostics import contamination_diagnostics

    peaks = rx.PeakList.from_positions([21.07, 26.22, 27.22], 1.5406)
    peaks.peaks[1].flags.append("ghost_kbeta")
    (d,) = contamination_diagnostics(peaks)
    assert len(d.where) == 1 and "26.2200" in d.where[0]
    assert "Kβ copy" in d.where[0] and "copy of" not in d.where[0]


def test_a_line_that_copies_two_reflections_is_counted_once():
    """One line can sit at one parent's Kβ position and another's W Lα one."""
    from rietx.indexing.diagnostics import contamination_diagnostics

    peaks = rx.PeakList.from_positions([21.07, 26.22, 27.22], 1.5406)
    peaks.peaks[1].flags += ["ghost_kbeta", "ghost_tungsten"]
    (d,) = contamination_diagnostics(peaks)
    assert len(peaks.peaks) - len(peaks.usable()) == 1
    assert d.message.startswith("1 line(s) are left out")
    assert len(d.where) == 2, "each copy keeps its own evidence"


def test_unmodelled_axial_asymmetry_is_flagged():
    """FCJ is applied at the *declared* apertures.  Pick a pattern that has real
    axial asymmetry with an instrument that declares none and the odd-cubic
    residual projection must say so — an unmodelled one-sided aberration biases
    the centroid in one direction, which σ cannot see."""
    asymmetric = _instrument(axial=(0.05, 0.02))
    y_true, grid, _truth = _forward(asymmetric)
    data = _noisy(y_true, grid, 99)

    declared_none = _instrument(axial=(0.0, 0.0))
    peaks = pick_peaks(data, declared_none)
    flagged = [p for p in peaks.peaks if "asymmetry_unmodelled" in p.flags]
    assert flagged, "no line flagged asymmetric"
    assert "PEAK_ASYMMETRY_UNMODELLED" in {d.code for d in peaks.diagnostics}

    # declared correctly, the same pattern is clean
    honest = pick_peaks(data, asymmetric)
    assert len([p for p in honest.peaks
                if "asymmetry_unmodelled" in p.flags]) < len(flagged)


def test_excluded_regions_and_range_crop_compose():
    """``two_theta_range`` crops on top of ``excluded_regions``, and excluded
    channels are *removed*: a window straddling a gap has no meaningful frozen
    background."""
    instrument = _instrument()
    y_true, grid, _truth = _forward(instrument)
    noisy = _noisy(y_true, grid, 5)
    data = PatternData(two_theta=noisy.two_theta, intensity=noisy.intensity,
                       excluded_regions=[(40.0, 50.0)])
    peaks = pick_peaks(data, instrument, two_theta_limits=(25.0, 70.0))
    tt = peaks.two_theta()
    assert tt.min() > 25.0 and tt.max() < 70.0
    assert not np.any((tt > 40.0) & (tt < 50.0))

    with pytest.raises(ValueError, match="needs a pattern, not a window"):
        pick_peaks(data, instrument, two_theta_limits=(60.0, 60.1))


# ----------------------------------------------------------------------
# WP-1026 — a component the fit believes in as a shape and not as a line
# ----------------------------------------------------------------------
def test_shape_repair_is_flagged_not_reported_as_a_line():
    """The defect that stopped a certified pattern from indexing at all.

    ``fit_group``'s re-seed pass adds a component when ΔBIC prefers it, and ΔBIC
    asks whether the data prefer n+1 components to n — which is the same question
    as "is there a line here" only while the n-component model is *capable of
    fitting*.  Against a refuted model any extra component wins, so on a real
    laboratory profile the fitter bought one phantom per strong peak: ~1 FWHM
    below it, ~10 % of its area, carrying a small esd so it read downstream as a
    well-measured line.  Measured on the bundled qarr corundum pattern,
    ``detect_peaks`` returned 41 groups with **one seed each** and the fitter
    returned 63 components, and neither engine could index a cell that is
    certified.

    Reproduced here without any real data, by giving the fitter a model it cannot
    match: the pattern is generated *with* axial divergence and picked with an
    instrument that declares none.  That is exactly the real situation — a
    profile aberration the group model does not carry — and it is the mechanism
    rather than the particular aberration that is under test.
    """
    truth_ins = _instrument(axial=(0.04, 0.02))
    y_true, grid, truth = _forward(truth_ins, tt_lo=20.0, tt_hi=60.0)
    data = _noisy(y_true, grid, 4242)

    blind = _instrument(axial=(0.0, 0.0))         # the aberration is undeclared
    peaks = pick_peaks(data, blind)

    flagged = [p for p in peaks.peaks if "not_separable" in p.flags]
    assert flagged, "no shape-repair component was recognised at all"
    # every one of them is a weak satellite of a much stronger line…
    tt = np.array([p.two_theta for p in peaks.peaks])
    inten = np.array([p.intensity for p in peaks.peaks])
    for p in flagged:
        near = np.abs(tt - p.two_theta) < 1.5 * p.fwhm
        near &= tt != p.two_theta
        assert near.any() and inten[near].max() > 4.0 * p.intensity
    # …and none of them is offered as evidence of a lattice
    assert not (set(p.two_theta for p in flagged)
                & set(p.two_theta for p in peaks.usable()))
    # the component is *kept*, because it earns its place as shape: removing it
    # from the model would push the position of the line it sits on
    assert len(peaks.peaks) > len(peaks.usable())
    # and the real lines survive — this must not be a filter that eats the pattern
    matched = sum(1 for t in truth
                  if min(abs(p.two_theta - t) for p in peaks.usable()) < 0.05)
    assert matched >= len(truth) - 1


@pytest.mark.parametrize("axial", [(0.0, 0.0), (0.04, 0.02)])
def test_the_flag_never_fires_when_the_model_can_fit(axial):
    """The false-positive guard, and it is the half that decides the design.

    Same pattern, same fitter, same re-seed gate — but the instrument used to
    pick is the one the data were generated with, so the group model is capable
    of fitting.  Nothing may be flagged: on data the model can describe, an added
    component *is* evidence, and a rule that demoted it would be deleting lines.
    Measured over three noise realisations of each geometry: 6 components for
    6 reflections, median χ²_red 0.79-1.09, no flags at all — against 9-10
    components and 1-2 flags for the same pattern picked blind to its axial
    divergence (the test above).
    """
    ins = _instrument(axial=axial)
    y_true, grid, truth = _forward(ins, tt_lo=20.0, tt_hi=60.0)
    for seed in (4242, 7, 99):
        peaks = pick_peaks(_noisy(y_true, grid, seed), ins)
        flagged = [p.two_theta for p in peaks.peaks
                   if "not_separable" in p.flags]
        assert not flagged, f"seed {seed}: flagged {flagged} on a fit that works"
        assert len(peaks.usable()) == len(truth)


def test_the_refutation_condition_is_what_separates_shape_from_line():
    """Condition 3 alone, isolated: two fits identical but for their χ²_red.

    The behavioural tests above exercise the rule through the fitter, where all
    three conditions move together.  This one pins the discriminator itself, and
    it is the reason ``not_separable`` is not simply a tighter ΔBIC: the geometry
    of the component (a re-seeded satellite inside a stronger line's profile) is
    held *fixed*, and only whether the group's fit is refuted is varied.
    """
    def _fit(chi2_red: float) -> GroupFit:
        return GroupFit(
            group=None, n=2,
            two_theta=np.array([40.0, 40.10]),
            two_theta_esd=np.array([1e-3, 5e-3]),
            intensity=np.array([2.0e4, 2.0e3]),
            intensity_esd=np.array([1e2, 5e1]),
            gamma_g=0.07, gamma_l=0.02, fwhm=0.09, eta=0.3,
            chi2_red=chi2_red, converged=True,
            at_bound=np.zeros(2, dtype=bool), asymmetry_t=np.zeros(2),
            n_points=51, from_reseed=np.array([False, True]))

    dof = 51 - 2 - 4
    bar = 1.0 + 3.0 * np.sqrt(2.0 / dof)
    assert _not_separable(_fit(bar + 0.5), 1)      # refuted → shape, not a line
    assert not _not_separable(_fit(bar - 0.1), 1)  # fits → the component is a line
    # and the *stronger* group-mate is never flagged, whatever the fit quality
    assert not _not_separable(_fit(bar + 0.5), 0)


def test_shape_repair_reports_itself_rather_than_going_quiet():
    """A flag that removes lines from ``usable()`` must say so out loud.

    Every sibling flag in this module has a diagnostic — ``PEAK_UNRESOLVED_SHOULDER``,
    ``PEAK_CONTAMINATION_LINE``, ``PEAK_ASYMMETRY_UNMODELLED`` — and a new one
    that silently shrank the list would be exactly the behaviour the peak list is
    built to avoid.  Its suggestion names the *usual cause* rather than the
    symptom, because that is the actionable half: the third condition is that the
    group's fit is refuted, so a pattern full of these is normally a pattern whose
    instrument profile is mis-declared.
    """
    truth_ins = _instrument(axial=(0.04, 0.02))
    y_true, grid, _ = _forward(truth_ins, tt_lo=20.0, tt_hi=60.0)
    peaks = pick_peaks(_noisy(y_true, grid, 4242), _instrument(axial=(0.0, 0.0)))

    codes = {d.code for d in peaks.diagnostics}
    assert "PEAK_NOT_SEPARABLE" in codes
    d = next(x for x in peaks.diagnostics if x.code == "PEAK_NOT_SEPARABLE")
    assert d.level == "warning"
    assert d.where, "the flagged positions must travel with the count"
    assert "instrument profile" in d.suggestion

    # and it stays silent when nothing is flagged
    clean = pick_peaks(_noisy(*_forward(_instrument(), tt_lo=20.0, tt_hi=60.0)[:2],
                              seed=7), _instrument())
    assert "PEAK_NOT_SEPARABLE" not in {x.code for x in clean.diagnostics}


def test_not_separable_is_unusable_and_the_flag_set_says_so():
    """Flag semantics, pinned where the set is defined rather than inferred."""
    assert "not_separable" in PEAK_UNUSABLE_FLAGS
    peak = ObservedPeak(
        two_theta=30.0, two_theta_esd=0.01, intensity=10.0, intensity_esd=1.0,
        q=q_of_two_theta(np.array(30.0), 1.5406).item(), q_esd=1e-4,
        fwhm=0.1, eta=0.5, group=0, n_in_group=2, chi2_red=9.0,
        flags=["not_separable"])
    assert not peak.usable
    # …and it is *not* one of the "less precise, still evidence" flags
    assert "unresolved_shoulder" not in PEAK_UNUSABLE_FLAGS
    assert "sigma_assumed" not in PEAK_UNUSABLE_FLAGS


def test_a_component_at_its_zero_intensity_bound_locates_nothing():
    """WP-1110 item 14: ``no_intensity`` is unusable, and it is one test.

    A peak reaches its window only through ``intensity × profile``, so a
    component that refined onto its zero intensity bound has no gradient on its
    own position — the fitted 2θ is whatever the seed was.  The threshold is not
    a new one: it is the ``at its bound`` distance the refinement's bound test
    falls back on without a solve (``bound_findings``), imported rather than
    restated.

    Unusable rather than merely reported, unlike the flags below it: those are
    lines a consumer might still judge real, and there is nothing left to judge
    here.
    """
    from rietx.strategy.staged import BOUND_HIT_RTOL

    assert "no_intensity" in PEAK_UNUSABLE_FLAGS
    peak = ObservedPeak(
        two_theta=30.0, two_theta_esd=3.9e49, intensity=2.1e-49,
        intensity_esd=85.0,
        q=q_of_two_theta(np.array(30.0), 1.5406).item(), q_esd=1e-4,
        fwhm=0.1, eta=0.5, group=0, n_in_group=2, chi2_red=1.0,
        flags=["no_intensity"])
    assert not peak.usable
    assert peak.intensity <= BOUND_HIT_RTOL


def test_the_phantom_components_of_a_real_pattern_are_flagged_and_excluded():
    """The corundum pattern that found this, end to end.

    Two of its 62 components refine to intensities of 2.1e-49 and 5.5e-19 with
    position esds of 1e+49 and 1e+17 degrees.  Before the covariance was
    equilibrated (WP-1110 item 14) those esds were truncated to 0.06° and both
    were offered to the engines as ordinary measured lines; the trial index
    built from them reached 3.1e+25 and the search raised.

    The assertion is that they are *in* the list and *out* of ``usable``, which
    is the whole point of flagging rather than dropping — a report can still say
    why each line went.

    One of the two is gone since the alias screen allowed for the sampling
    step: the 5.5e-19 component at 124.91° lived in a group seeded at the
    124.57° line's Kα2 maximum (125.12°, 0.3 FWHM plus a step from its predicted
    position), and that group no longer forms.  The 2.1e-49 one at 116.71° is a
    phantom of a genuine group and still has to be flagged.
    """
    import rietx as rx
    from tests.test_acceptance_qpa_roundrobin import DATA as QARR
    from tests.test_acceptance_qpa_roundrobin import qarr_instrument

    path = QARR / "corundum.prn"
    if not path.is_file():
        pytest.skip("IUCr round-robin corundum pattern not present")
    data = rx.read_pattern(path)
    peaks = pick_peaks(data, qarr_instrument())

    flagged = [p for p in peaks.peaks if "no_intensity" in p.flags]
    assert len(flagged) == 1, [(p.two_theta, p.intensity) for p in flagged]
    assert all(p.intensity < 1e-15 for p in flagged)
    assert not any("no_intensity" in p.flags for p in peaks.usable())
    # they are the *only* thing this flag removed — the other components that
    # are unusable here are so for reasons of their own.  Both flags come off,
    # because since WP-1442 these carry ``position_unmeasured`` as well:
    # their esds are 1e+49 and 1e+17 degrees, and a component that refined to
    # no intensity has no identifiable position, which is the sentence
    # ``no_intensity``'s own docstring already made.  The two screens agree
    # here by construction and neither is redundant — WP-1442's apatite case is
    # a component with real intensity and no position, which only the second
    # one sees.
    assert all("position_unmeasured" in p.flags for p in flagged)
    keeps_without_the_flag = [
        p for p in peaks.peaks
        if not (set(p.flags) - {"no_intensity", "position_unmeasured"})
        & PEAK_UNUSABLE_FLAGS]
    assert len(keeps_without_the_flag) == len(peaks.usable()) + 1

    # and the point of removing them: every line offered to an engine now has a
    # position esd a lattice search can use.  The worst was 3.9e+49 degrees.
    assert max(p.two_theta_esd for p in peaks.usable()) < 1.0


# ----------------------------------------------------------------------
# One window-sizing arithmetic (WP-1101)
# ----------------------------------------------------------------------
def test_a_named_position_gets_detections_own_window():
    """``group_at`` and ``detect_peaks`` size a window the same way.

    They were two copies of the same four lines — ``gui/peaks.py`` sizing a
    clicked position and the detection loop sizing a found one — and nothing
    held them together.  A caller naming exactly the seeds detection found must
    therefore get exactly detection's window back, indices *and* seed width.
    LaB6 resolves, so every group here is a singleton; the multi-seed half of
    the claim is the width association, pinned in
    ``test_two_named_positions_share_one_window``.
    """
    ins = _instrument(axial=(0.03, 0.03))        # FCJ on: the low-side allowance
    y, grid, _truth = _forward(ins)
    det = detect_peaks(_noisy(y, grid, seed=7), ins)
    assert len(det.groups) > 5

    for g in det.groups:
        fresh = group_at(det, g.seed_two_theta, ins)
        assert (fresh.i0, fresh.i1) == (g.i0, g.i1)
        assert fresh.seed_fwhm == g.seed_fwhm


def test_a_position_off_the_end_of_the_pattern_is_refused_by_name():
    ins = _instrument()
    y, grid, _truth = _forward(ins)
    det = detect_peaks(_noisy(y, grid, seed=7), ins)
    with pytest.raises(ValueError, match="outside the picked range"):
        group_at(det, np.array([grid[-1] + 5.0]), ins)


def test_a_position_in_a_gap_is_refused_rather_than_fitted():
    """A gap is a place a peak cannot be fitted, and saying so is the answer.

    The refusal names the channel count, because "8 channels" and "0 channels"
    are different conversations with the caller: one is an excluded region's
    edge, the other is a position between two scan ranges.
    """
    ins = _instrument()
    lo = np.arange(20.0, 30.0, STEP)
    hi = np.arange(50.0, 60.0, STEP)
    grid = np.concatenate([lo, hi])
    data = PatternData(two_theta=grid.tolist(),
                       intensity=(np.zeros_like(grid) + 100.0).tolist())
    det = detect_peaks(data, ins)
    with pytest.raises(ValueError, match="only 0 channel.*look for a gap"):
        group_at(det, np.array([40.0]), ins)


@pytest.mark.parametrize("positions, n_par", [([25.0], 4), ([24.95, 25.05], 6)])
def test_a_window_needs_as_many_channels_as_its_fit_has_parameters(positions, n_par):
    """Two shared widths, and a position and an intensity per component."""
    ins = _instrument()
    grid = np.arange(20.0, 30.0, STEP)
    data = PatternData(two_theta=grid.tolist(),
                       intensity=(np.zeros_like(grid) + 100.0).tolist())
    det = detect_peaks(data, ins)
    whole = group_at(det, np.array(positions), ins)
    outside = np.r_[grid[:whole.i0], grid[whole.i1:]]

    def holding(n):
        inside = grid[whole.i0:whole.i1][:n]
        return dataclasses.replace(det, two_theta=np.sort(np.r_[outside, inside]))

    group = group_at(holding(n_par), np.array(positions), ins)
    assert group.i1 - group.i0 == n_par
    with pytest.raises(ValueError, match=f"only {n_par - 1} channel.*the {n_par} parameters"):
        group_at(holding(n_par - 1), np.array(positions), ins)


def test_two_named_positions_share_one_window():
    """Positions close enough to share a window are one group, not two.

    ``group_at`` takes the whole set, so the window spans them and the fit that
    follows is simultaneous — which is the only way overlapping components can
    be fitted without each biasing the other.
    """
    ins = _instrument()
    y, grid, _truth = _forward(ins)
    det = detect_peaks(_noisy(y, grid, seed=7), ins)
    fw = float(predicted_fwhm(np.array([40.0]), ins)[0] * det.width_scale)
    pair = np.array([40.0, 40.0 + 0.5 * fw])

    both = group_at(det, pair, ins)
    assert both.n == 2
    one = group_at(det, pair[:1], ins)
    assert both.i0 == one.i0 and both.i1 > one.i1

    # and the seed width of a group is the mean of its members', scaled by the
    # census *before* the mean — the association ``fwhm_seed_curve`` uses, which
    # is what keeps a multi-seed window bit-identical to detection's own
    other = group_at(det, pair[1:], ins)
    assert both.seed_fwhm == 0.5 * (one.seed_fwhm + other.seed_fwhm)


# ----------------------------------------------------------------------
# fit_peaks: exactly the components a caller names (WP-1101)
# ----------------------------------------------------------------------
def _doubled(ins: Instrument, shift: int = 5, seed: int = 11):
    """A LaB6 pattern with every line doubled 0.05° away.

    LaB6 resolves, so nothing in the plain pattern makes a group of two, and
    the case ``fit_peaks`` has to get right is precisely a window holding more
    components than the caller named.  0.05° is the narrow band where detection
    sees two maxima and grouping
    still puts them in one window (inside ``PAWLEY_OVERLAP_FWHM_FRAC``).
    """
    y, grid, _truth = _forward(ins)
    return _noisy(y + np.roll(y, shift), grid, seed)


def test_fit_peaks_measures_the_positions_it_was_given():
    """The whole point: positions in, fitted positions with esds out.

    Against the forward model's own Bragg positions, so the residuals are
    errors rather than a comparison of two fits.
    """
    ins = _instrument()
    y, grid, truth = _forward(ins)
    data = _noisy(y, grid, seed=7)

    peaks = fit_peaks(data, ins, truth[:6])
    assert len(peaks.peaks) == 6
    assert all(p.origin == "manual" for p in peaks.peaks)
    assert peaks.source == "fitted"

    got = np.array([p.two_theta for p in peaks.peaks])
    esd = np.array([p.two_theta_esd for p in peaks.peaks])
    assert np.max(np.abs(got - truth[:6])) < 1e-3
    assert np.max(np.abs(got - truth[:6]) / esd) < 3.0


def test_a_named_position_with_no_peak_comes_back_flagged_not_dropped():
    """A position where there is nothing is a *correct* request to fit.

    Williamson-Hall over a published line list, a d-spacing lookup — a caller
    naming positions will name some that are empty.  The answer is the flag,
    never a silent drop (which made the GUI's add verb do nothing) and never a
    position wearing an ordinary esd: the component has no gradient on its own
    position, so the number it comes back with means nothing and its esd says
    so in the only way it can.

    The lines are Gaussian so that 35° holds nothing.  A prediction draws a
    Lorentzian's whole tail at the closing windows (WP-2002), and the lab
    profile's ``x`` left 0.8 counts of the 30.39° and 37.44° lines there on a
    background of 209.7: the component then came back at I = 3.8e-3 ± 376,
    off its zero bound and flagged by the 1σ rule alone, with a position esd
    of 0.83°.
    """
    ins = _instrument()
    ins.profile.x.value = 0.0
    y, grid, _truth = _forward(ins)
    data = _noisy(y, grid, seed=7)

    peaks = fit_peaks(data, ins, [35.0])          # flat background, no line
    assert len(peaks.peaks) == 1
    assert "no_intensity" in peaks.peaks[0].flags
    assert peaks.peaks[0].intensity < 1e-12
    assert not peaks.usable()
    assert peaks.peaks[0].two_theta_esd > 1.0


def test_an_unnamed_component_in_the_window_is_flagged():
    """Detection saw a line the caller did not name, and fitting without it
    biases the ones that were named.

    Measured on this fixture: naming one of the two moves the fitted position
    **51 m°, 26 of its own esds**, and χ²_red goes 0.93 → 82.5.  Nothing else
    in the answer says so, which is why the flag exists — and why it is
    reported rather than refused: naming a subset is legitimate.
    """
    ins = _instrument()
    data = _doubled(ins)
    det = detect_peaks(data, ins)
    pair = next(g for g in det.groups if g.n > 1)

    both = fit_peaks(data, ins, pair.seed_two_theta)
    assert [p.flags for p in both.peaks] == [[], []]
    assert both.peaks[0].n_in_group == 2

    one = fit_peaks(data, ins, [float(pair.seed_two_theta[0])])
    assert "unnamed_neighbour" in one.peaks[0].flags
    assert one.peaks[0].chi2_red > 10.0 * both.peaks[0].chi2_red
    # reported, not refused: the line is still usable, with its esd inflated
    assert len(one.usable()) == 1
    assert one.peaks[0].two_theta_esd > both.peaks[0].two_theta_esd

    bias = abs(one.peaks[0].two_theta - both.peaks[0].two_theta)
    assert bias > 10.0 * one.peaks[0].two_theta_esd


def test_two_named_positions_in_one_window_are_fitted_together():
    """Overlapping components fitted separately each bias the other, so a
    shared window is one simultaneous solve — the same rule the group fitter
    already follows for detection's own seeds."""
    ins = _instrument()
    data = _doubled(ins)
    det = detect_peaks(data, ins)
    pair = next(g for g in det.groups if g.n > 1)

    peaks = fit_peaks(data, ins, pair.seed_two_theta)
    assert len(peaks.peaks) == 2
    assert {p.group for p in peaks.peaks} == {peaks.peaks[0].group}
    assert all(p.n_in_group == 2 for p in peaks.peaks)
    # and they came apart: two distinct lines, not one fitted twice
    assert peaks.peaks[1].two_theta - peaks.peaks[0].two_theta > 0.04


def test_fit_peaks_refuses_a_position_in_a_gap_by_name():
    ins = _instrument()
    grid = np.concatenate([np.arange(20.0, 30.0, STEP),
                           np.arange(50.0, 60.0, STEP)])
    data = PatternData(two_theta=grid.tolist(),
                       intensity=(np.zeros_like(grid) + 100.0).tolist())
    with pytest.raises(ValueError, match="look for a gap"):
        fit_peaks(data, ins, [40.0])


def test_fit_peaks_needs_a_position():
    ins = _instrument()
    y, grid, _truth = _forward(ins)
    with pytest.raises(ValueError, match="at least one position"):
        fit_peaks(_noisy(y, grid, seed=7), ins, [])


def test_the_same_position_named_twice_is_refused():
    """Two components at one 2θ are exactly singular in their intensities.

    Whatever comes back is an arbitrary split of one peak wearing two esds, so
    the answer is the refusal — the rule a gap and an off-the-end position
    already follow.
    """
    ins = _instrument()
    y, grid, truth = _forward(ins)
    with pytest.raises(ValueError, match="named more than once"):
        fit_peaks(_noisy(y, grid, seed=7), ins, [truth[0], truth[0]])


def test_a_short_named_list_is_not_told_it_is_too_short_to_index():
    """``PEAK_LIST_TOO_SHORT`` is about indexing a pattern; here the count is
    the caller's own argument, and repeating it back is noise."""
    ins = _instrument()
    y, grid, truth = _forward(ins)
    peaks = fit_peaks(_noisy(y, grid, seed=7), ins, truth[:3])
    assert "PEAK_LIST_TOO_SHORT" not in [d.code for d in peaks.diagnostics]
    # but pick_peaks on a three-line range still says it
    short = pick_peaks(_noisy(y, grid, seed=7), ins, two_theta_limits=(20.0, 45.0))
    assert "PEAK_LIST_TOO_SHORT" in [d.code for d in short.diagnostics]


def test_fit_peaks_writes_obs_calc_diff_panels(tmp_path):
    """Obs/calc/difference for the four cases ``fit_peaks`` has to get right.

    Written to ``tests/output/`` and meant to be looked at: a χ²_red and a flag
    say a window went wrong, and only the picture says *how*. The pattern is
    the bundled fluorapatite, so these are the manual chapter's own numbers.
    """
    import matplotlib.pyplot as plt

    from rietx.examples import build_example
    from rietx.indexing.peakfit import fit_group_at, group_profile
    from rietx.indexing.pick import _windows_for

    project = build_example("fap", tmp_path)
    data, ins = project.data, project.refinement.instrument
    det = detect_peaks(data, ins)

    cases = [
        ("one isolated line", [49.521]),
        ("a pair, one named", [52.253]),
        ("the same pair, both named", [52.170, 52.253]),
        ("nothing there (37.43°)", [37.43]),
    ]

    OUT.mkdir(exist_ok=True)
    fig, axes = plt.subplots(2, 4, figsize=(15, 6),
                             gridspec_kw={"height_ratios": [3, 1]})
    for col, (label, named) in enumerate(cases):
        group = _windows_for(det, np.asarray(named, dtype=float), ins)[0]
        fit = fit_group_at(det, group, ins, group.seed_two_theta)
        s = slice(group.i0, group.i1)
        x, obs, sig = det.two_theta[s], det.intensity[s], det.sigma[s]
        calc = det.envelope[s] + group_profile(det, group, ins, fit)

        top, bot = axes[0, col], axes[1, col]
        top.plot(x, obs, "k.", ms=3, label="obs")
        top.plot(x, calc, "r-", lw=1.0, label="calc")
        top.plot(x, det.envelope[s], "g-", lw=0.8, label="background")
        for tt in named:
            top.axvline(tt, color="b", ls="--", lw=0.8)
        for tt in fit.two_theta:
            top.axvline(tt, color="r", ls=":", lw=0.8)
        top.set_title(f"{label}\nχ²_red {fit.chi2_red:.2f}", fontsize=9)
        if col == 0:
            top.legend(fontsize=7)
            top.set_ylabel("counts")
            bot.set_ylabel("Δ/σ")
        bot.axhline(0.0, color="0.6", lw=0.8)
        bot.plot(x, (obs - calc) / sig, "k-", lw=0.8)
        bot.set_xlabel("2θ (°)")

    fig.suptitle("WP-1101 fit_peaks on the bundled fluorapatite — "
                 "blue dashed = the position named, red dotted = fitted")
    fig.tight_layout()
    fig.savefig(OUT / "fit_peaks_groups.png", dpi=110)
    plt.close(fig)
    assert (OUT / "fit_peaks_groups.png").exists()


# -- one line per physical peak (WP-1510) --------------------------------------

def _line(two_theta, esd, group, fwhm=0.15):
    q = float(q_of_two_theta(np.array(two_theta), 1.5406))
    return ObservedPeak(
        two_theta=two_theta, two_theta_esd=esd, intensity=100.0,
        intensity_esd=5.0, q=q, q_esd=1e-4, fwhm=fwhm, eta=0.5, group=group,
        n_in_group=2, chi2_red=1.0)


def test_a_line_two_groups_fitted_is_flagged_once_and_stays_listed():
    from rietx.indexing.pick import flag_duplicate_lines

    # group 0 owns 35.12 and borrowed 35.40; group 1 owns 35.41 and borrowed
    # 35.12 — the shape ``cpd-4`` produced, each line offered twice
    peaks = [_line(35.124, 0.004, 0), _line(35.397, 0.010, 0),
             _line(35.124, 0.006, 1), _line(35.407, 0.003, 1),
             _line(40.000, 0.004, 2)]
    flag_duplicate_lines(peaks)
    flagged = [(p.group, p.two_theta) for p in peaks
               if "duplicate_line" in p.flags]
    assert flagged == [(0, 35.397), (1, 35.124)]
    assert len(peaks) == 5
    kept = [p for p in peaks if set(p.flags).isdisjoint(PEAK_UNUSABLE_FLAGS)]
    assert sorted(p.two_theta for p in kept) == [35.124, 35.407, 40.0]


def test_a_copy_flagged_itself_owns_no_line():
    """Three copies in a chain, each within the tolerance of the next and the
    ends farther apart: the middle one loses to the best, and the far end, which
    only the flagged middle one overlapped, stays a line whatever the 2θ order."""
    from rietx.indexing.pick import flag_duplicate_lines

    # tolerance 0.5 × 0.15 = 0.075°; 35.00-35.06 and 35.06-35.12 overlap
    peaks = [_line(35.00, 0.009, 0), _line(35.06, 0.006, 1),
             _line(35.12, 0.003, 2)]
    flag_duplicate_lines(peaks)
    assert [bool(p.flags) for p in peaks] == [False, True, False]


def test_two_lines_of_one_group_are_never_duplicates():
    from rietx.indexing.pick import flag_duplicate_lines

    # an unresolved doublet is one group's business (``unresolved_shoulder``),
    # and a neighbouring group farther than the overlap fraction is a line
    peaks = [_line(30.00, 0.004, 0), _line(30.02, 0.004, 0),
             _line(30.20, 0.004, 1)]
    flag_duplicate_lines(peaks)
    assert not any(p.flags for p in peaks)


def test_the_editor_marks_only_what_it_just_refitted():
    from rietx.indexing.pick import flag_duplicate_lines

    peaks = [_line(35.0, 0.010, 0), _line(35.0, 0.004, 1)]
    flag_duplicate_lines(peaks, only={1})
    assert not any(p.flags for p in peaks)
    flag_duplicate_lines(peaks, only={0})
    assert peaks[0].flags == ["duplicate_line"]


def test_no_two_usable_lines_share_a_position_on_a_crowded_lab_pattern():
    """``cpd-4`` offered 113 usable lines, 26 of them within 0.02° of another
    (a re-seed pass in one group's window had refitted its neighbour's line);
    32 components now carry ``duplicate_line`` and none of the 75 left does (78 before the
    intensity floor of ``PEAK_NO_INTENSITY_SIGMA``, 77 before the alias screen allowed
    for the sampling step: the line it removed, 146.13°, is the Kα2 of corundum's
    145.21° line at 0.47 of its intensity, and no phase has a Kα1 line within
    0.6° of it)."""
    import rietx as rx
    from tests.test_acceptance_qpa_roundrobin import DATA as QARR
    from tests.test_acceptance_qpa_roundrobin import qarr_instrument

    path = QARR / "cpd-4.prn"
    if not path.is_file():
        pytest.skip("IUCr round-robin cpd-4 pattern not present")
    peaks = pick_peaks(rx.read_pattern(path), qarr_instrument())
    usable = np.sort([p.two_theta for p in peaks.usable()])
    assert not np.any(np.diff(usable) < 0.02)
    # 32 since the resolvability rule (#934): two components that were copies
    # are now unresolved_split, merged into their own group's line
    assert sum("duplicate_line" in p.flags for p in peaks.peaks) == 32
    # 77 once the 1-sigma intensity floor (PEAK_NO_INTENSITY_SIGMA) flagged one
    # more component here, a line of intensity 0.42 of its own esd; 76 since the
    # alias screen allowed for the step, which removes the 146.13° alias and
    # also the group that 0.42-sigma component lived in (it sat at 136.76°, a
    # Kα2 residual beside the newly recognised 136.86° alias); 75 since the
    # resolvability rule (#934): a hump at 94.44° (I/σ_I 1.5) is width_capped
    # and two unresolved splits are reported once
    assert len(usable) == 75
