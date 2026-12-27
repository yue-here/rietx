"""Is σ on a picked peak position calibrated, and what does it leave out (WP-2007, 2026-12-26).

    .venv/bin/python docs/wp/2007-batch/position_error.py mc [REPLICATES]
    .venv/bin/python docs/wp/2007-batch/position_error.py KEY

``mc`` picks Poisson replicates of patterns whose line positions are known. The lines have an
FWHM of 0.1 deg. Four replicates (the default) are 80 to 160 lines a row and take a minute.
KEY is one of `pick_sweep.PATTERNS`: a measured pattern, compared with the primary lines of its
refined structure. The second number is after one smooth shift, a + b cosθ + c sin2θ, fitted to
the distances themselves, is taken out.

A calibrated σ gives a median distance over σ of 0.67. README.md § The error on a picked
position holds the run's numbers.
"""
from __future__ import annotations

import os
import sys
import warnings
from multiprocessing import Pool

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "RIETX_KERNEL_THREADS"):
    os.environ.setdefault(_v, "1")
os.environ.setdefault("RIETX_TELEMETRY", "0")

import numpy as np  # noqa: E402  (after the thread counts)

import rietx as rx  # noqa: E402
from rietx.model.corrections import lorentz_polarization  # noqa: E402
from rietx.model.profiles.fcj import fcj_offsets_weights  # noqa: E402
from rietx.model.profiles.pseudovoigt import pseudo_voigt, tch_gamma_eta  # noqa: E402

FWHM = 0.1
HEIGHTS = (100.0, 1e3, 1e4, 1e5)
#: name → what differs from single lines on a flat background of 50 counts, 8 points a width
CASES: dict[str, dict] = {
    "single line": {}, "single line, 3 points a width": {"points": 3},
    "Cu Kα doublet": {"anode": True},
    "pair 3 FWHM apart, equal": {"pair": (3.0, 1.0)},
    "pair 1.5 FWHM apart, equal": {"pair": (1.5, 1.0)},
    "pair 1.5 FWHM apart, 10 to 3": {"pair": (1.5, 0.3)},
    "pair 1 FWHM apart, equal": {"pair": (1.0, 1.0)},
    "steep slope": {"background": lambda t: 50.0 + 3000.0 * (104.0 - t) / 80.0},
    "curved background": {"background": lambda t: 50.0 + 1500.0 * np.exp(-0.5 * ((t - 45) / 6) ** 2)},
    "axial S/L = H/L = 0.03, declared": {"axial": 0.03, "declared": True},
    "axial S/L = H/L = 0.03, not declared": {"axial": 0.03},
    "the same, Cu Kα doublet": {"axial": 0.03, "anode": True},
    "low side 15 % wider": {"split": 0.15},
}


def _instrument(case: dict, axial: float):
    ins = (rx.Instrument.bragg_brentano(radiation="CuKa") if case.get("anode")
           else rx.Instrument.debye_scherrer(wavelength=1.5405929))
    for name in "uvy":
        getattr(ins.profile, name).value = 0.0
    ins.profile.w.value, ins.profile.x.value = (0.7 * FWHM) ** 2, 0.225 * FWHM
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = axial
    return ins


def _pattern(grid, positions, areas, ins, split: float):
    from rietx.indexing.peaks import gaussian_fwhm, lorentzian_fwhm
    y, p = np.zeros_like(grid), ins.profile
    first, pol = ins.source.lines[0].wavelength.value, ins.source.polarization.value
    sl, hl = ins.geometry.axial_sl.value, ins.geometry.axial_hl.value
    for t, area in zip(positions, areas):
        theta = np.array(t / 2)
        width, eta = tch_gamma_eta(
            float(gaussian_fwhm(theta, p.u.value, p.v.value, p.w.value)),
            float(lorentzian_fwhm(theta, p.x.value, p.y.value)))
        for k, line in enumerate(ins.source.lines):
            at = 2 * np.degrees(np.arcsin(
                line.wavelength.value / first * np.sin(np.radians(t / 2))))
            lp = lorentz_polarization(np.array([at, t]), pol)
            share = area * (1.0 if k == 0 else line.weight.value * float(lp[0] / lp[1]))
            nodes = fcj_offsets_weights(at, sl, hl, 60) if sl > 0 else ([at], [1.0])
            for node, w in zip(*nodes):
                near = np.abs(grid - node) < 60 * width
                x = grid[near] - node
                low, high = width * (1 + split / 2), width * (1 - split / 2)
                shape = np.where(x < 0, pseudo_voigt(x, low, eta) * low,
                                 pseudo_voigt(x, high, eta) * high) / width
                y[near] += share * w * shape
    return y


def _replicates(job):
    name, height, seed, n = job
    case = CASES[name]
    truth = _instrument(case, case.get("axial", 0.0))
    used = truth if case.get("declared") or "axial" not in case else _instrument(case, 0.0)
    where, factor = np.arange(22.0, 100.0, 4.0), np.ones(20)
    if "pair" in case:
        gap, ratio = case["pair"]
        where, factor = np.ravel(np.c_[where, where + gap * FWHM]), np.tile([1.0, ratio], 20)
    grid = np.arange(18.0, 102.0, FWHM / case.get("points", 8))
    mean = _pattern(grid, where, factor * height * FWHM / 0.85, truth, case.get("split", 0.0))
    mean = mean + case.get("background", lambda t: 50.0 + 0 * t)(grid)
    rng, found = np.random.default_rng(seed), []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for _ in range(n):
            lines = rx.pick_peaks(rx.PatternData(
                two_theta=grid, intensity=rng.poisson(mean).astype(float)), used).usable()
            for t in where if lines else ():
                p = min(lines, key=lambda q: abs(q.two_theta - t))
                if abs(p.two_theta - t) < 0.5 * FWHM:
                    found.append((p.two_theta - t, p.two_theta_esd))
    return name, height, n * len(where), found


def monte_carlo(replicates: int) -> None:
    jobs = [(name, h, 1000 * i + j, replicates)
            for i, name in enumerate(CASES) for j, h in enumerate(HEIGHTS)]
    print("| case | peak counts | lines found | median distance over σ | mean shift, FWHM | "
          "median σ, FWHM |\n|---|---|---|---|---|---|")
    with Pool(3) as pool:
        for name, height, n, found in pool.imap(_replicates, jobs):
            d, s = np.array(found).reshape(-1, 2).T
            print(f"| {name} | {height:.0f} | {len(d)}/{n} | {np.median(np.abs(d / s)):.2f} | "
                  f"{np.mean(d) / FWHM:+.4f} | {np.median(s) / FWHM:.4f} |", flush=True)


def smooth_shift(x, d, s):
    """The a + b cosθ + c sin2θ nearest the distances, with outliers weighted down."""
    theta = np.radians(x / 2)
    a = np.c_[np.ones(len(x)), np.cos(theta), np.sin(2 * theta)]
    w = 1 / np.hypot(s, np.median(np.abs(d)))
    for _ in range(5):
        r = d - a @ np.linalg.lstsq(a * w[:, None], d * w, rcond=None)[0]
        scale = np.median(np.abs(r))
        w = 1 / np.hypot(s, scale) / np.sqrt(1 + (r / (3 * scale + 1e-12)) ** 2)
    return d - r


def measured(key: str) -> None:
    from pick_sweep import PATTERNS, known

    data, instrument, limits, fit = known(key)
    first: dict = {}
    for phase, positions in fit.ticks.items():
        for hkl, t in zip(fit.tick_hkl[phase], positions):
            first[phase, tuple(hkl)] = min(t, first.get((phase, tuple(hkl)), t))
    lines = np.sort(np.array(list(first.values())))
    picked = rx.pick_peaks(data, instrument.model_copy(deep=True),
                           two_theta_limits=PATTERNS[key][1] or limits).usable()
    x, s, w = (np.array([getattr(p, a) for p in picked])
               for a in ("two_theta", "two_theta_esd", "fwhm"))
    d = x - lines[np.argmin(np.abs(lines[None] - x[:, None]), axis=1)]
    x, s, w, d = (v[np.abs(d) <= 0.35 * w] for v in (x, s, w, d))
    rest = d - smooth_shift(x, d, s)
    print(f"{key}: {len(x)} lines, σ/FWHM {np.median(s / w):.4f}, median distance over σ "
          f"{np.median(np.abs(d / s)):.2f}, after the smooth shift {np.median(np.abs(rest / s)):.2f}; "
          f"distance/FWHM {np.median(np.abs(d) / w):.4f}, after {np.median(np.abs(rest) / w):.4f}")


if __name__ == "__main__":
    if sys.argv[1] == "mc":
        monte_carlo(int(sys.argv[2]) if len(sys.argv) > 2 else 4)
    else:
        measured(sys.argv[1])
