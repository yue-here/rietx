"""WP-2382 probe: what a background drawn through hand-placed points does to Biso and the scale.

Run from a checkout:  python probe.py ROOT OUT.jsonl [CASES [SEEDS [ARMS]]]
(results.jsonl here is `sharp,broad 8`, then `sharp,broad 8 "B cubic 12,B cubic 30"`;
summ.py tabulates it.)
Synthetic LaB6 (Poisson counts) over a known smooth background with a broad hump,
so the truth is known.  "Points" are placed the way a person clicks troughs: at
twelve evenly spaced 2θ, the lowest point of a 41-channel running mean within a
window around each, at the mean count of the 21 channels there.  Each arm then
refines scale, cell and both Biso with the profile held at the truth.

Arms:
  truth held     the true curve held (the reference)
  C held         linear interpolation through the points, held (FullProf Nba>=2, codes 0)
  C + cheb3      the same, plus three refined Chebyshev terms (Jana2006's manual background)
  A seeded       8-term Chebyshev fitted to the points, then refined (GSAS-II fixed points)
  unseeded       8-term Chebyshev from rietx's flat seed, then refined
  B-like 12/30   unpenalised cubic B-spline with knots at the points (rietx's P-spline, λ = 0)
  B linear 12/30 linear interpolation with a refined height at each point (FullProf Nba >= 2)
  B cubic 12/30  natural cubic spline with a refined height at each point (FullProf Nba <= -4)
The last two have no rietx kind: the probe swaps the P-spline's design matrix for theirs.
"""
import json, sys, time, warnings
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

ROOT = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "tests")]
warnings.simplefilter("ignore")
import rietx as rx  # noqa: E402
from rietx.background.models import bspline_design_matrix, chebyshev_design_matrix  # noqa: E402
import rietx.model.forward as F  # noqa: E402
from rietx.model.forward import compile_model  # noqa: E402
from rietx.params.vector import ParameterTable  # noqa: E402
from rietx.schemas.common import Parameter  # noqa: E402
from rietx.schemas.instrument import (BackgroundChebyshev,  # noqa: E402
                                      BackgroundFixedPlusChebyshev, BackgroundPSpline)
from test_schemas import make_lab6  # noqa: E402

assert ROOT in Path(rx.__file__).resolve().parents, rx.__file__
TT = np.arange(4.0, 50.0, 0.01)
LO, HI = float(TT[0]), float(TT[-1])
BISO = {"La": 0.30, "B": 0.40}
LEVEL, RATIO = 300.0, 20.0
CASES = {"sharp": 0.03, "broad": 0.40}       # lor_size, so FWHM of ~0.03° and ~0.4°


def true_background():
    hump = 0.35 * np.exp(-4 * np.log(2) * ((TT - 22.0) / 9.0) ** 2)
    return LEVEL * (1.0 + 1.2 * np.exp(-(TT - 4.0) / 8.0) + hump)


def phase(lor_size, start=False):
    p = make_lab6().phases[0]
    p.scale.value = 1.0
    for a in p.atoms:
        a.biso.value = 1.0 if start else BISO[a.label]
    if start:
        for n in "abc":
            getattr(p.cell, n).value *= 1 + 3e-4
    p.lor_size.value, p.lor_strain.value = lor_size, 0.0
    p.lor_size.vary = p.lor_strain.vary = False
    return p


def instrument(bkg):
    ins = rx.Instrument.debye_scherrer(wavelength=0.7)
    ins.source.dispersion = None
    ins.profile.w.value = 0.0016
    ins.background = bkg
    return ins


def simulate(case, seed):
    s = rx.Structure(phases=[phase(CASES[case])])
    ins = instrument(BackgroundChebyshev.with_terms(1, vary=False))
    m = compile_model(s, ins, rx.PatternData(two_theta=TT.tolist(), intensity=[1.0] * len(TT)))
    t = ParameterTable(s, ins)
    pk = np.asarray(m.evaluate(t.decode(t.x0())))
    k = RATIO * LEVEL / pk.max()
    b = true_background()
    y = np.random.default_rng(seed).poisson(b + k * pk).astype(float)
    return rx.PatternData(two_theta=TT.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1)).tolist()), b, k


def user_points(y, n):
    """n troughs, as a person clicks them; the two ends always included."""
    ys = uniform_filter1d(y, 41, mode="nearest")
    nominal = np.linspace(0, len(y) - 1, n).astype(int)
    half = max((len(y) // (n - 1)) // 3, 25)
    out = []
    for c in nominal:
        lo, hi = max(c - half, 0), min(c + half, len(y))
        i = lo + int(np.argmin(ys[lo:hi]))
        if c == 0:
            i = 0
        if c == len(y) - 1:
            i = len(y) - 1
        a, z = max(i - 10, 0), min(i + 11, len(y))
        out.append((float(TT[i]), float(y[a:z].mean())))
    return sorted(dict(out).items())


def cheb_from_points(pts, n):
    x = np.array([p[0] for p in pts]); h = np.array([p[1] for p in pts])
    T = chebyshev_design_matrix(x, n, LO, HI)
    c = np.linalg.lstsq(T.T, h, rcond=None)[0]
    return BackgroundChebyshev(coefficients=[Parameter(value=float(v), vary=True) for v in c])


def hat_design(two_theta, breakpoints):
    """Linear interpolation with a height at each breakpoint (FullProf Nba >= 2, the
    prototype's Points), padded with two zero rows so the P-spline schema's
    len(breakpoints) + 2 coefficients still validate; those two are flat directions."""
    x = np.asarray(two_theta, dtype=np.float64); b = np.asarray(breakpoints, dtype=np.float64)
    H = np.zeros((len(b) + 2, len(x)))
    for i in range(len(b)):
        e = np.zeros(len(b)); e[i] = 1.0
        H[i] = np.interp(x, b, e)
    return H


def cubic_design(two_theta, breakpoints):
    """Natural cubic spline through a height at each breakpoint (FullProf Nba <= -4),
    padded like hat_design."""
    from scipy.interpolate import CubicSpline
    x = np.clip(np.asarray(two_theta, dtype=np.float64), breakpoints[0], breakpoints[-1])
    b = np.asarray(breakpoints, dtype=np.float64)
    H = np.zeros((len(b) + 2, len(x)))
    for i in range(len(b)):
        e = np.zeros(len(b)); e[i] = 1.0
        H[i] = CubicSpline(b, e, bc_type="natural")(x)
    return H


def bspline_from_points(pts, linear=False):
    x = np.array([p[0] for p in pts]); h = np.array([p[1] for p in pts])
    B = {True: hat_design, False: bspline_design_matrix, "cubic": cubic_design}[linear](TT, x)
    target = np.interp(TT, x, h)               # seed: the linear curve through the points
    c = np.linalg.lstsq(B.T, target, rcond=None)[0]
    return BackgroundPSpline(breakpoints=x.tolist(), lambda_smooth=0.0,
                             coefficients=[Parameter(value=float(v), vary=True) for v in c])


def held(tt, yy, terms=0):
    cheb = BackgroundChebyshev.with_terms(max(terms, 1), vary=terms > 0)
    return BackgroundFixedPlusChebyshev(fixed_two_theta=list(tt), fixed_intensity=list(yy),
                                        chebyshev=cheb)


def arms(data, b, pts12, pts30):
    y = np.asarray(data.intensity)
    flat = BackgroundChebyshev.with_terms(8)
    flat.coefficients[0].value = float(np.percentile(y, 10))
    x12 = [p[0] for p in pts12]; h12 = [p[1] for p in pts12]
    return {"truth held": held(TT.tolist(), b.tolist()),
            "C held": held(x12, h12),
            "C + cheb3": held(x12, h12, 3),
            "A seeded": cheb_from_points(pts12, 8),
            "unseeded": flat,
            "B-like 12": bspline_from_points(pts12),
            "B-like 30": bspline_from_points(pts30),
            "B linear 12": bspline_from_points(pts12, linear=True),
            "B linear 30": bspline_from_points(pts30, linear=True),
            "B cubic 12": bspline_from_points(pts12, linear="cubic"),
            "B cubic 30": bspline_from_points(pts30, linear="cubic")}


def fit(case, data, bkg, k, arm):
    s = rx.Structure(phases=[phase(CASES[case], start=True)])
    s.phases[0].scale.value = 1.1 * k
    S = rx.Stage
    # a plan replaces vary flags, so a held curve is held by freeing none of it;
    # "C + cheb3" frees its three terms and never the curve's scale
    free_bkg = ([] if arm in ("truth held", "C held") else
                ["instrument.background.c*"] if arm == "C + cheb3" else
                ["instrument.background.*"])
    stages = [S("scale", ["phases.*.scale"] + free_bkg),
              S("cell", ["phases.*.cell.*"]),
              S("biso", ["phases.*.atoms.*.biso"])]
    r = rx.Refinement(s, instrument(bkg), history=False)
    t = time.perf_counter()
    F.bspline_design_matrix = (hat_design if arm.startswith("B linear") else
                               cubic_design if arm.startswith("B cubic") else bspline_design_matrix)
    try:
        res = r.fit(data, plan=rx.RefinementPlan(stages=stages), telemetry=False)
    finally:
        F.bspline_design_matrix = bspline_design_matrix
    return res, time.perf_counter() - t


def row(case, seed, arm, res, dt, k, b, pts):
    P = {p.path: p for p in res.parameters}
    z = {}
    for i, lab in enumerate(("La", "B")):
        p = P.get(f"phases.0.atoms.{i}.biso")
        z[lab] = None if p is None or not p.stderr else round((p.value - BISO[lab]) / p.stderr, 2)
        z[lab + "_d"] = None if p is None else round(p.value - BISO[lab], 3)
    sc = P.get("phases.0.scale")
    ab = res.identifiability.background_absorption if res.identifiability else None
    yb = np.asarray(res.y_background); bt = np.interp(np.asarray(res.two_theta), TT, b)
    ptsdev = [round(100 * (h / np.interp(x, TT, b) - 1), 1) for x, h in pts]
    return dict(case=case, seed=seed, arm=arm, rwp=round(100 * res.statistics.rwp, 3),
                z_La=z["La"], z_B=z["B"], d_La=z["La_d"], d_B=z["B_d"],
                scale_pct=None if sc is None else round(100 * (sc.value / k - 1), 2),
                scale_z=None if sc is None or not sc.stderr else round((sc.value - k) / sc.stderr, 2),
                bkg_err_pct=round(float(np.mean(np.abs(yb / bt - 1))) * 100, 2),
                worst_absorption=None if not ab else round(max(ab.values()), 3),
                nfev=sum(st.n_iterations for st in res.stages), wall=round(dt, 1),
                points_vs_truth_pct=ptsdev if arm == "C held" else None)


def main():
    out = open(sys.argv[2], "w", encoding="utf-8")
    cases = sys.argv[3].split(",") if len(sys.argv) > 3 else list(CASES)
    nseed = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    for case in cases:
        for seed in range(nseed):
            data, b, k = simulate(case, seed)
            y = np.asarray(data.intensity)
            pts12, pts30 = user_points(y, 12), user_points(y, 30)
            only = sys.argv[5].split(",") if len(sys.argv) > 5 else None
            for arm, bkg in arms(data, b, pts12, pts30).items():
                if only and arm not in only:
                    continue
                try:
                    res, dt = fit(case, data, bkg, k, arm)
                    rec = row(case, seed, arm, res, dt, k, b, pts12)
                except Exception as e:  # a failed arm is a result too
                    rec = dict(case=case, seed=seed, arm=arm, error=f"{type(e).__name__}: {e}"[:300])
                out.write(json.dumps(rec) + "\n"); out.flush()
                print(case, seed, arm, rec.get("z_La"), rec.get("z_B"), rec.get("error", ""), flush=True)


if __name__ == "__main__":
    main()
