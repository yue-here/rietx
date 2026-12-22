"""WP-2382 probe, round 2: which curve to draw through the user's points, held or refined.

Run from a checkout:  python probe2.py ROOT OUT.jsonl MODE [CASES [SEEDS]]
MODE is "fixed" or "refined".  results2.jsonl here is `fixed sharp,broad 8` then
`refined sharp,broad 8`; summ2.py tabulates it.

Same synthetic LaB6, background, point picking and plan as probe.py (imported from it).
Each curve is drawn through the clicked points, then either held (MODE fixed) or given
a refined height at each point (MODE refined).  The curves:

  linear     straight segments (np.interp; FullProf Nba >= 2)
  cubic      natural cubic spline (FullProf Nba <= -4)
  pchip      monotone piecewise cubic (Fritsch & Carlson 1980), never overshoots its points
  poly       one polynomial through all N points, degree N-1 (Yue's idea, reading a)
  pinned     a Chebyshev of degree N+3 forced through the points, its 4 spare
             directions refined (Yue's idea, reading b).  With its heights refined too the
             pins constrain nothing: it is the plain (N+4)-term Chebyshev.

None of these is a rietx kind.  The probe swaps the P-spline's design matrix for the
curve's own rows, so the solver and the report are rietx's.  Every curve but pchip is
linear in the heights, so its rows are its cardinal functions and the swap is exact.
pchip is not linear in the heights, but it is homogeneous of degree one, so
P(h) = J(h)·h; the refined arm re-linearises J at the refined heights and refits, three
passes (a Gauss-Newton outer loop), and records the linearisation's leftover.

Extra measures per fit:
  overshoot_pct   the largest excursion of the curve outside the band its two
                  neighbouring nodes span, over all intervals, as % of the mean node height;
                  truth_overshoot_pct is the true curve's own, at the same nodes
  bkg_maxerr_pct  the largest |curve/truth - 1| over the range
  worst_absorption the background-absorption screen's largest R² (refined mode only)
  point_z_*       at each node, the 21-channel mean of (obs - calc)/σ times √21: how far the
                  data sit from the fitted curve where the user said "background", in units
                  of that mean's own standard error (a candidate statistic for a held-points
                  diagnostic); the minimum, the median, and how many nodes fall below -3
"""
import json, sys, time
from pathlib import Path

import numpy as np
from scipy.interpolate import BarycentricInterpolator, CubicSpline, PchipInterpolator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import probe as P  # noqa: E402  (reads sys.argv[1] as ROOT and imports rietx from it)

import rietx as rx  # noqa: E402
from rietx.background.models import chebyshev_design_matrix  # noqa: E402
from rietx.schemas.common import Parameter  # noqa: E402
from rietx.schemas.instrument import BackgroundPSpline  # noqa: E402

TT, LO, HI = P.TT, P.LO, P.HI
PIN_SPARE = 4


def interp(kind, x, h):
    """grid -> curve through (x, h) for one curve kind."""
    x = np.asarray(x, float); h = np.asarray(h, float)
    if kind == "linear":
        return lambda g: np.interp(g, x, h)
    if kind == "cubic":
        f = CubicSpline(x, h, bc_type="natural"); return lambda g: f(np.clip(g, x[0], x[-1]))
    if kind == "pchip":
        f = PchipInterpolator(x, h); return lambda g: f(np.clip(g, x[0], x[-1]))
    if kind == "poly":
        u = lambda v: (2 * np.asarray(v) - LO - HI) / (HI - LO)   # [-1, 1] for conditioning
        f = BarycentricInterpolator(u(x), h); return lambda g: f(u(g))
    raise ValueError(kind)


def cardinal_rows(kind, x):
    """Rows L_i(grid): the curve is sum h_i L_i (linear kinds only)."""
    def rows(g):
        out = []
        for i in range(len(x)):
            e = np.zeros(len(x)); e[i] = 1.0
            out.append(interp(kind, x, e)(g))
        return np.array(out)
    return rows


def pchip_rows(x, h, step=1e-6):
    """J(h)(grid) by central differences; P(h) = J(h)·h by degree-one homogeneity."""
    def rows(g):
        out = []
        for i in range(len(x)):
            d = step * max(abs(h[i]), 1.0)
            hp = np.array(h, float); hm = np.array(h, float); hp[i] += d; hm[i] -= d
            out.append((interp("pchip", x, hp)(g) - interp("pchip", x, hm)(g)) / (2 * d))
        return np.array(out)
    return rows


def pinned_parts(x, h):
    """Degree N+3 Chebyshev through (x, h): the particular curve and the spare directions."""
    n = len(x) + PIN_SPARE
    A = chebyshev_design_matrix(np.asarray(x, float), n, LO, HI).T        # N x n
    c0 = np.linalg.lstsq(A, np.asarray(h, float), rcond=None)[0]           # minimum norm
    Z = np.linalg.svd(A)[2][len(x):].T                                    # n x spare, A Z = 0
    T = lambda g: chebyshev_design_matrix(np.asarray(g, float), n, LO, HI)   # n x grid
    return n, c0, Z, T


def make_background(rows_fn, values, free):
    """A P-spline whose design is swapped for rows_fn; at least 4 rows, so 2 breakpoints."""
    m = max(len(values), 4)
    vals = list(values) + [0.0] * (m - len(values))
    fr = list(free) + [False] * (m - len(free))

    def design(g, _bp):
        R = rows_fn(np.asarray(g, float))
        return np.vstack([R, np.zeros((m - R.shape[0], R.shape[1]))])
    bkg = BackgroundPSpline(breakpoints=np.linspace(LO, HI, m - 2).tolist(), lambda_smooth=0.0,
                            coefficients=[Parameter(value=float(v), vary=bool(f))
                                          for v, f in zip(vals, fr)])
    paths = [f"instrument.background.c{i}" for i, f in enumerate(fr) if f]
    return bkg, design, paths


def fit(case, data, k, bkg, design, free_paths):
    s = rx.Structure(phases=[P.phase(P.CASES[case], start=True)])
    s.phases[0].scale.value = 1.1 * k
    S = rx.Stage
    stages = [S("scale", ["phases.*.scale"] + free_paths),
              S("cell", ["phases.*.cell.*"]),
              S("biso", ["phases.*.atoms.*.biso"])]
    r = rx.Refinement(s, P.instrument(bkg), history=False)
    P.F.bspline_design_matrix = design
    try:
        return r.fit(data, plan=rx.RefinementPlan(stages=stages), telemetry=False)
    finally:
        P.F.bspline_design_matrix = P.bspline_design_matrix


def point_z(res, xn, half=10):
    tt = np.asarray(res.two_theta); r = (np.asarray(res.y_obs) - np.asarray(res.y_calc)) / np.asarray(res.sigma)
    z = []
    for x in xn:
        i = int(np.argmin(np.abs(tt - x))); w = r[max(i - half, 0):i + half + 1]
        z.append(float(w.mean() * np.sqrt(len(w))))
    return dict(point_z_min=round(min(z), 2), point_z_median=round(float(np.median(z)), 2),
                point_z_below_3=int(sum(v < -3 for v in z)))


def overshoot(curve_on_tt, xn, hn):
    """Largest excursion outside the band of each interval's two nodes, % of mean height."""
    worst = 0.0
    for a, b, ha, hb in zip(xn[:-1], xn[1:], hn[:-1], hn[1:]):
        m = (TT > a) & (TT < b)
        if not m.any():
            continue
        seg = curve_on_tt[m]
        worst = max(worst, seg.max() - max(ha, hb), min(ha, hb) - seg.min())
    return round(100 * worst / float(np.mean(hn)), 2)


ARMS = [("linear", 12), ("cubic", 12), ("pchip", 12), ("poly", 12), ("pinned", 12),
        ("cubic", 5), ("pinned", 5), ("poly", 30)]


def run_arm(case, data, k, b, kind, pts, mode):
    x = [p[0] for p in pts]; h = [p[1] for p in pts]
    extra = {}
    if mode == "fixed":
        if kind == "pinned":
            n, c0, Z, T = pinned_parts(x, h)
            rows = lambda g: np.vstack([(c0 @ T(g))[None, :], (T(g).T @ Z).T])
            bkg, design, paths = make_background(rows, [1.0] + [0.0] * Z.shape[1],
                                                 [False] + [True] * Z.shape[1])
        else:
            f = interp(kind, x, h)
            bkg, design, paths = make_background(lambda g: f(g)[None, :], [1.0], [False])
        res = fit(case, data, k, bkg, design, paths)
        node_h = h
    elif kind == "pinned":                      # heights free: the plain Chebyshev of degree N+3
        n, c0, Z, T = pinned_parts(x, h)
        bkg, design, paths = make_background(T, c0, [True] * n)
        res = fit(case, data, k, bkg, design, paths)
        node_h = None
    elif kind == "pchip":
        hh = np.array(h, float)
        for _ in range(3):
            bkg, design, paths = make_background(pchip_rows(x, hh), hh, [True] * len(x))
            res = fit(case, data, k, bkg, design, paths)
            Pv = {p.path: p.value for p in res.parameters}
            new = np.array([Pv.get(f"instrument.background.c{i}", hh[i]) for i in range(len(x))])
            step = float(np.max(np.abs(new - hh)) / np.mean(hh)); hh = new
        exact = interp("pchip", x, hh)(np.asarray(res.two_theta))
        extra = dict(pchip_last_step_pct=round(100 * step, 3),
                     pchip_linearisation_pct=round(100 * float(
                         np.max(np.abs(np.asarray(res.y_background) - exact)) / np.mean(hh)), 3))
        node_h = None
    else:
        bkg, design, paths = make_background(cardinal_rows(kind, x), h, [True] * len(x))
        res = fit(case, data, k, bkg, design, paths)
        node_h = None
    yb = np.interp(TT, np.asarray(res.two_theta), np.asarray(res.y_background))
    if node_h is None:                           # refined: the curve's own height at each node
        node_h = list(np.interp(x, TT, yb))
    bt = b
    extra.update(overshoot_pct=overshoot(yb, x, node_h),
                 truth_overshoot_pct=overshoot(bt, x, list(np.interp(x, TT, bt))),
                 bkg_maxerr_pct=round(100 * float(np.max(np.abs(yb / bt - 1))), 2),
                 **point_z(res, x))
    return res, extra


def main():
    out = open(sys.argv[2], "w", encoding="utf-8")
    mode = sys.argv[3]
    cases = sys.argv[4].split(",") if len(sys.argv) > 4 else list(P.CASES)
    nseed = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    for case in cases:
        for seed in range(nseed):
            data, b, k = P.simulate(case, seed)
            y = np.asarray(data.intensity)
            pts = {n: P.user_points(y, n) for n in (5, 12, 30)}
            for kind, n in ARMS:
                arm = f"{mode} {kind} {n}"
                t = time.perf_counter()
                try:
                    res, extra = run_arm(case, data, k, b, kind, pts[n], mode)
                    rec = P.row(case, seed, arm, res, time.perf_counter() - t, k, b, pts[n])
                    rec.pop("points_vs_truth_pct", None); rec.update(extra)
                except Exception as e:  # a failed arm is a result too
                    rec = dict(case=case, seed=seed, arm=arm, error=f"{type(e).__name__}: {e}"[:300])
                out.write(json.dumps(rec) + "\n"); out.flush()
                print(case, seed, arm, rec.get("d_La"), rec.get("d_B"),
                      rec.get("overshoot_pct"), rec.get("error", ""), flush=True)


if __name__ == "__main__":
    main()
