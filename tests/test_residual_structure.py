"""The three on-demand residual readings (WP-2074; issues #1215, #1216, #1568).

Every pattern here is built from arrays, never from a fit: a known curve is
the model (``y_calc``) and the data are Poisson draws from it, with or without
a planted feature the model lacks.  That asks the statistic its own question
(does it stay under its null when the model is exact, does it find and size
what was planted) without a solver between them.  Two families mirror the
issues': A, a primitive cubic cell at one wavelength over 10-130°; B, the same
lines as a Cu Kα1 + Kα2 doublet, so a line's own Kα2 must not read as a copy.
The public standards are read in ``test_residual_structure_standards`` below,
which only reports, since on real data every reading is far from its null.
"""

from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from rietx.report.residual_structure import (
    NULL_LEVEL,
    REPLICA_COUNT_LEVEL,
    _scan_null,
    background_bulge,
    fitted_runs,
    replica_scan,
    structured_residual,
)

OUT = Path(__file__).parent / "output"
KA1, KA2 = 1.540593, 1.544414
A_CELL = 4.0


def _lines(lo: float, hi: float, wavelengths: tuple[float, ...]):
    """(2θ, hkl, wavelength index) of a primitive cubic cell's lines in range."""
    out = []
    for h in range(0, 9):
        for k in range(0, h + 1):
            for m in range(0, k + 1):
                if h == k == m == 0:
                    continue
                d = A_CELL / math.sqrt(h * h + k * k + m * m)
                for j, wl in enumerate(wavelengths):
                    s = wl / (2 * d)
                    if s < 1:
                        tt = 2 * math.degrees(math.asin(s))
                        if lo < tt < hi:
                            out.append((tt, [h, k, m], j))
    # one entry per distinct position and line (h00 and the like coincide in
    # no case on this cell below 130°, but 221/300 do: keep both, as a fit's
    # ticks would)
    return sorted(out)


def _fwhm(tt):
    t = np.tan(np.radians(np.asarray(tt) / 2))
    return np.sqrt(0.004 * t * t - 0.002 * t + 0.004)


def _pv(x, centre, fwhm, eta=0.3):
    u = (x - centre) / fwhm
    g = np.exp(-4 * math.log(2) * u * u)
    lor = 1 / (1 + 4 * u * u)
    return eta * lor + (1 - eta) * g


def _family(kind: str, *, step=0.01, lo=10.0, hi=130.0, peak=4000.0,
            replica=0.0, replica_fwhm=1.0):
    """(grid, background, net Bragg curve, ticks, tick_hkl, planted net curve)."""
    tt = np.arange(lo, hi + 1e-9, step)
    wls = (KA1,) if kind == "A" else (KA1, KA2)
    lines = _lines(lo, hi, wls)
    net = np.zeros_like(tt)
    planted = np.zeros_like(tt)
    for pos, hkl, j in lines:
        w = float(_fwhm(pos))
        amp = peak / (1 + sum(hkl) / 6) * (0.5 if j == 1 else 1.0)
        line = amp * _pv(tt, pos, w)
        net += line
        planted += line + replica * amp * _pv(tt, pos + replica_fwhm * w, w)
    bkg = 200.0 + 80.0 * np.exp(-(tt - lo) / 30.0)
    ticks = [p for p, _, _ in lines]
    hkl = [h for _, h, _ in lines]
    return tt, bkg, net, {"A": ticks}, {"A": hkl}, planted


def _result(tt, y_obs, y_calc, bkg, ticks, hkl, sigma=None, n_free=10):
    sig = np.sqrt(np.maximum(y_obs, 1.0)) if sigma is None else sigma
    return SimpleNamespace(
        two_theta=tt.tolist(), y_obs=y_obs.tolist(), y_calc=y_calc.tolist(),
        y_background=bkg.tolist(), ticks=ticks, tick_hkl=hkl, sig=lambda: sig,
        statistics=SimpleNamespace(n_free_parameters=n_free))


def _exact(kind, seed, **kw):
    """Poisson data from the model, weighted by the truth's own σ, so z is the
    counting noise and nothing else.  σ from the *observed* counts would bias
    every z by −1/(2√y) against a known truth (the sign flips against a
    fitted one, ``StructuredResidual.sum_z_counts_offset``), a drift a 10° window
    sums to about −1."""
    tt, bkg, net, ticks, hkl, planted = _family(kind, **kw)
    rng = np.random.default_rng(seed)
    y_obs = rng.poisson(bkg + planted).astype(float)
    return _result(tt, y_obs, bkg + net, bkg, ticks, hkl, sigma=np.sqrt(bkg + planted))


# -- the scan's own arithmetic ---------------------------------------------

def _scan_null_mc(lengths, level, draws=4000, seed=0):
    """The scan's null by brute force: the oracle for the analytic tail."""
    rng = np.random.default_rng(seed)
    best = np.zeros(draws)
    for n, w in lengths:
        for start in range(0, draws, 200):
            z = rng.standard_normal((min(200, draws - start), n))
            c = np.concatenate([np.zeros((z.shape[0], 1)), np.cumsum(z, axis=1)], axis=1)
            s = np.abs(c[:, w:] - c[:, :-w]) / math.sqrt(w)
            best[start:start + z.shape[0]] = np.maximum(best[start:start + z.shape[0]],
                                                        s.max(axis=1))
    return float(np.quantile(best, level))


@pytest.mark.parametrize("lengths", [
    ((400, 400),),            # one window: the normal 2.576
    ((400, 100),),            # four windows' worth, the shortest run scanned
    ((12000, 30),),           # a 0.3° window over 120° at 0.01°
    ((12000, 1000),),         # the 10° window
    ((300, 37),) * 24,        # SRM 660c's 24 short runs
])
def test_the_analytic_null_meets_a_monte_carlo_of_the_same_scan(lengths):
    """Siegmund's tail for the moving sum against a brute-force draw of the
    same scan: within 0.15 of the 99 % point (the Monte Carlo's own error at
    4000 draws is about 0.05), against features that read 20-100 on real
    data, where the point itself is 2.6-4.8."""
    assert _scan_null(lengths, NULL_LEVEL) == pytest.approx(
        _scan_null_mc(lengths, NULL_LEVEL), abs=0.15)


def test_a_run_breaks_at_an_excluded_gap_and_not_at_a_step_change():
    """NIST's SRM 660c file counts its lines at 0.008° and the stretches between
    at 0.016°: a step change is not a gap, one missing channel is."""
    a = np.arange(10.0, 20.0, 0.008)
    b = np.arange(a[-1] + 0.016, 30.0, 0.016)
    gap = b[-1] + 2.0
    c = np.arange(gap, 35.0, 0.016)
    tt = np.concatenate([a, b, c])
    runs = fitted_runs(tt)
    assert len(runs) == 2
    assert runs[0] == (0, a.size + b.size)
    one_missing = np.delete(np.arange(10.0, 12.0, 0.01), 100)
    assert len(fitted_runs(one_missing)) == 2


@pytest.mark.parametrize("kind", ["A", "B"])
def test_an_exact_model_stays_under_its_null(kind):
    """Acceptance: on 20 seeds per family the largest moving sum at every scale
    sits under its white-noise 99 % point on at least 19 (the issue measured
    0/20 above on both)."""
    above = 0
    for seed in range(20):
        c = structured_residual(_exact(kind, seed))
        if any(abs(s.largest.sum_z) > s.null_quantile for s in c.scales if s.largest):
            above += 1
    assert above <= 1


def test_a_hump_the_background_did_not_follow_is_found_where_it_is():
    """A broad hump at 28°, 0.1 of the mean background, left out of the model:
    the 10° scale finds it above its null, over it, in counts and as a share
    of the background, and off the peaks."""
    tt, bkg, net, ticks, hkl, planted = _family("A")
    hump = 0.1 * bkg.mean() * np.exp(-0.5 * ((tt - 28.0) / 3.0) ** 2)
    y_obs = np.random.default_rng(1).poisson(bkg + planted + hump).astype(float)
    c = structured_residual(_result(tt, y_obs, bkg + net, bkg, ticks, hkl))
    ten = next(s for s in c.scales if s.width_deg == 10.0)
    f = ten.largest
    assert f.sum_z > 5 * ten.null_quantile
    assert f.two_theta_min < 28.0 < f.two_theta_max
    assert 4.0 < f.percent_of_background < 12.0
    assert f.on_peak_share < 0.6


def test_a_low_edge_rise_reads_on_the_first_edge_window():
    tt, bkg, net, ticks, hkl, planted = _family("A")
    rise = 0.1 * bkg * np.exp(-(tt - 10.0) / 1.5)
    y_obs = np.random.default_rng(2).poisson(bkg + planted + rise).astype(float)
    c = structured_residual(_result(tt, y_obs, bkg + net, bkg, ticks, hkl))
    heads = [e for e in c.edges if e.two_theta_min == pytest.approx(10.0)]
    tails = [e for e in c.edges if e.two_theta_max == pytest.approx(130.0)]
    assert len(heads) == len(tails) == 2       # 1° and 3° at each end
    assert min(e.sum_z for e in heads) > 10
    assert max(abs(e.sum_z) for e in tails) < 4
    assert all(e.on_peak_share < 0.5 for e in heads)


def test_the_counting_offset_appears_only_where_sigma_is_the_counting_one():
    tt, bkg, net, ticks, hkl, planted = _family("A")
    y = np.random.default_rng(3).poisson(bkg + planted).astype(float)
    r = _result(tt, y, bkg + net, bkg, ticks, hkl)
    c = structured_residual(r)
    assert c.sum_z_counts_offset == pytest.approx(
        np.sum(0.5 / np.sqrt(np.maximum(y, 1))) / math.sqrt(y.size))
    measured = _result(np.asarray(r.two_theta), y, np.asarray(r.y_calc),
                       np.asarray(r.y_background), r.ticks, r.tick_hkl,
                       sigma=np.full(y.size, 17.0))
    assert structured_residual(measured).sum_z_counts_offset is None
    assert c.chi2_reduced_null_sd == pytest.approx(math.sqrt(2 / (y.size - 10)))
    assert c.durbin_watson_null_sd == pytest.approx(2 / math.sqrt(y.size))


def test_the_scan_refuses_a_flight_time_result():
    r = _exact("A", 0)
    r.tof = [1.0]
    with pytest.raises(ValueError, match="2θ"):
        structured_residual(r)


# -- the bulge -------------------------------------------------------------

def test_a_smooth_falling_background_has_no_bulge():
    tt, bkg, net, ticks, hkl, _ = _family("A")
    b = background_bulge(_result(tt, bkg + net, bkg + net, bkg, ticks, hkl))
    assert b.features == []


def test_a_broad_hump_in_the_background_is_sized():
    tt, bkg, net, ticks, hkl, _ = _family("A")
    level = 200.0 + 0.0 * tt
    hump = 30.0 * np.exp(-0.5 * ((tt - 30.0) / 4.0) ** 2)
    b = background_bulge(_result(tt, level + hump + net, level + hump + net,
                                 level + hump, ticks, hkl))
    top = b.features[0]
    assert top.two_theta == pytest.approx(30.0, abs=0.1)
    assert top.height_percent == pytest.approx(15.0, rel=0.05)
    assert top.width_deg == pytest.approx(2.3548 * 4.0, rel=0.05)
    assert top.share_of_background == pytest.approx(
        hump.sum() / (level + hump).sum(), rel=0.05)


def test_a_measured_blanks_sharp_line_is_not_a_bulge():
    """Issue #1215's prototype read a measured blank's sharp line as a 185 %
    bulge.  A line as narrow as the specimen's own is counted narrow and left
    out; a broad halo in the same blank is still reported."""
    tt, bkg, net, ticks, hkl, _ = _family("A")
    level = 200.0 + 0.0 * tt
    sharp = 370.0 * _pv(tt, 40.0, float(_fwhm(40.0)))
    halo = 30.0 * np.exp(-0.5 * ((tt - 20.0) / 3.0) ** 2)
    blank = level + sharp + halo
    b = background_bulge(_result(tt, blank + net, blank + net, blank, ticks, hkl))
    assert any(abs(f.two_theta - 40.0) < 0.2 for f in b.narrow)
    assert all(abs(f.two_theta - 40.0) > 1.0 for f in b.features)
    assert any(abs(f.two_theta - 20.0) < 0.2 for f in b.features)


# -- the replica scan ------------------------------------------------------

@pytest.mark.parametrize("kind", ["A", "B"])
def test_an_exact_models_lines_carry_no_copy(kind):
    """Acceptance: the exact model's lines stay at the level's rate.  Over ten
    seeds the count at p < 0.01 is near 1 % of the lines scanned (#1216: 1 of
    60 on the doublet), and a line's own Kα2 is never a copy."""
    hits = total = 0
    for seed in range(10):
        r = replica_scan(_exact(kind, 100 + seed))
        hits += r.n_below_level
        total += len(r.lines)
    assert total >= 50
    assert hits <= max(3, 3 * REPLICA_COUNT_LEVEL * total)


@pytest.mark.parametrize("kind", ["A", "B"])
def test_a_planted_copy_is_found_on_its_side_and_sized(kind):
    """A 5 % copy one FWHM on the high-angle side of every line, left out of
    the model: most scanned lines carry it, on the high side, at roughly its
    size (no fit absorbed it into the widths here)."""
    r = replica_scan(_exact(kind, 7, replica=0.05, replica_fwhm=1.0))
    hit = [ln for ln in r.lines if ln.p_value < REPLICA_COUNT_LEVEL]
    assert len(hit) >= 0.6 * len(r.lines)
    assert all(ln.delta_deg > 0 for ln in hit)
    assert np.median([ln.amplitude for ln in hit]) == pytest.approx(0.05, abs=0.02)
    assert np.median([ln.delta_fwhm for ln in hit]) == pytest.approx(1.0, abs=0.3)
    assert r.binomial_p < 1e-6


def test_the_readings_on_a_plot():
    """The planted hump and copy drawn, for the eye (tests/output/)."""
    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg")
    import matplotlib.pyplot as plt

    tt, bkg, net, ticks, hkl, planted = _family("B", replica=0.05)
    hump = 0.1 * bkg.mean() * np.exp(-0.5 * ((tt - 28.0) / 3.0) ** 2)
    y_obs = np.random.default_rng(5).poisson(bkg + planted + hump).astype(float)
    res = _result(tt, y_obs, bkg + net, bkg, ticks, hkl)
    c = structured_residual(res)
    r = replica_scan(res)
    OUT.mkdir(exist_ok=True)
    fig, ax = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    ax[0].plot(tt, y_obs, lw=0.5, label="obs")
    ax[0].plot(tt, bkg + net, lw=0.5, label="calc")
    ax[1].plot(tt, (y_obs - bkg - net) / np.sqrt(y_obs), lw=0.3)
    f = next(s for s in c.scales if s.width_deg == 10.0).largest
    ax[1].axvspan(f.two_theta_min, f.two_theta_max, alpha=0.2)
    for ln in r.lines:
        if ln.p_value < REPLICA_COUNT_LEVEL:
            ax[1].axvline(ln.two_theta, lw=0.5, color="k")
    ax[0].legend()
    ax[1].set_xlabel("2θ (°)")
    fig.savefig(OUT / "residual_structure_planted.png", dpi=120)
    plt.close(fig)


# -- public standards: read, not tuned -------------------------------------

@pytest.mark.slow
@pytest.mark.xdist_group("residual-structure-standards")
@pytest.mark.parametrize("key", ["fap", "lab6_capillary"])
def test_the_readings_on_public_standards(key):
    """The two standards #1215 and #1216 measured whose features are the
    readings' reason to exist, fitted under the comparison page's protocol
    (development data).  FAP: the 10° window over 43-53° sits far above its
    null and almost all on peaks, a line-shape misfit.  The 11-BM capillary:
    the background took up a broad hump near 29°, about 45 % above its hull.
    On both, more than half the isolated lines carry a shifted copy, at a
    median of a few percent: the instrument's line shape, not a phase."""
    from rietx.refine import Refinement
    from rietx.viz.compare import STANDARD_BY_KEY, default_data_dir

    standard = STANDARD_BY_KEY[key]
    if not standard.available(default_data_dir()):
        pytest.skip(f"{key} data not in the tree")
    inputs = standard.build(default_data_dir())
    res = Refinement(inputs.structure, inputs.instrument, history=False).fit(
        inputs.data, plan=inputs.plan, two_theta_limits=inputs.two_theta_limits)
    c = structured_residual(res)
    b = background_bulge(res)
    r = replica_scan(res)
    ten = next(s for s in c.scales if s.width_deg == 10.0)
    assert abs(ten.largest.sum_z) > 4 * ten.null_quantile
    hit = [ln for ln in r.lines if ln.p_value < REPLICA_COUNT_LEVEL]
    assert len(hit) > 0.4 * len(r.lines)
    assert 0.002 < np.median([ln.amplitude for ln in hit]) < 0.1
    if key == "fap":
        assert ten.largest.two_theta_min < 48.0 < ten.largest.two_theta_max
        assert ten.largest.on_peak_share > 0.8
    else:
        top = max(b.features, key=lambda f: f.height_percent)
        assert top.two_theta == pytest.approx(29.5, abs=2.0)
        assert 30.0 < top.height_percent < 60.0

    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg")
    import matplotlib.pyplot as plt

    tt = np.asarray(res.two_theta)
    y_obs, y_calc = np.asarray(res.y_obs), np.asarray(res.y_calc)
    y_bkg = np.asarray(res.y_background)
    OUT.mkdir(exist_ok=True)
    fig, ax = plt.subplots(2, 1, figsize=(10, 5.5), sharex=True)
    ax[0].plot(tt, y_obs, lw=0.4, label="obs")
    ax[0].plot(tt, y_calc, lw=0.4, label="calc")
    ax[0].plot(tt, y_bkg, lw=0.6, label="background")
    for f in b.features:
        ax[0].axvline(f.two_theta, lw=0.6, ls="--", color="k")
    ax[0].set_yscale("log")
    ax[0].legend(fontsize=7)
    ax[1].plot(tt, (y_obs - y_calc) / res.sig(), lw=0.3)
    ax[1].axvspan(ten.largest.two_theta_min, ten.largest.two_theta_max, alpha=0.2)
    for ln in hit:
        ax[1].axvline(ln.two_theta, lw=0.4, color="k")
    ax[1].set_xlabel("2θ (°)")
    ax[1].set_ylabel("Δ/σ")
    fig.savefig(OUT / f"residual_structure_{key}.png", dpi=120)
    plt.close(fig)


# -- edge cases ------------------------------------------------------------

def test_the_binomial_tail_holds_past_a_thousand_lines():
    """An open-coded sum overflowed a float at math.comb(n, n/2), n ≈ 1030."""
    from rietx.report.residual_structure import _binom_sf

    assert _binom_sf(0, 2000, 0.01) == pytest.approx(1.0)
    assert 0.0 < _binom_sf(20, 2000, 0.01) < 1.0


def test_a_line_centred_in_an_excluded_region_is_not_scanned():
    """A line whose centre an exclusion removed leaves only one flank: it is
    skipped, never read on the flank."""
    tt, bkg, net, ticks, hkl, planted = _family("A")
    y = np.random.default_rng(0).poisson(bkg + planted).astype(float)
    sig = np.sqrt(bkg + planted)
    whole = replica_scan(_result(tt, y, bkg + net, bkg, ticks, hkl, sigma=sig))
    c = whole.lines[3].two_theta
    keep = ~((tt > c - 0.02) & (tt < c + 0.3))
    cut = replica_scan(_result(tt[keep], y[keep], (bkg + net)[keep], bkg[keep],
                               ticks, hkl, sigma=sig[keep]))
    assert all(abs(ln.two_theta - c) > 1e-6 for ln in cut.lines)
    assert cut.n_skipped > whole.n_skipped


def test_the_scan_refuses_a_width_that_is_not_positive():
    with pytest.raises(ValueError, match="scales_deg"):
        structured_residual(_exact("A", 0), scales_deg=(0.0, 1.0))
