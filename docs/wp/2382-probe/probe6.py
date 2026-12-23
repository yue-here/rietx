"""WP-2382 validation probe: a manual background on Si 640c against its Kapton blank.

Run from the repo root: python docs/wp/2382-probe/probe6.py . out.jsonl arm[,arm...]
Results of 2026-12-19 (win32 x86-64, [dev] venv): results6.jsonl.
arms: blank_free | man<N>[h][l] | halo<N>[h][l]  (h = held, l = linear curve)
"""
import json, sys, time
from pathlib import Path
import numpy as np
WT = sys.argv[1]
sys.path.insert(0, WT); sys.path.insert(0, WT + "/tests")
import rietx as rx
from scipy.ndimage import uniform_filter1d
import test_acceptance_si640c as T

def clicks(tt, y, nominal_deg):
    ys = uniform_filter1d(y, 41, mode="nearest")
    out = {}
    step = np.median(np.diff(tt))
    for k, t in enumerate(nominal_deg):
        c = int(np.searchsorted(tt, t)); c = min(c, len(y) - 1)
        if k == 0: i = 0
        elif k == len(nominal_deg) - 1: i = len(y) - 1
        else:
            gap = min(t - nominal_deg[k-1], nominal_deg[k+1] - t)
            half = max(int(gap / 3 / step), 25)
            lo, hi = max(c - half, 0), min(c + half, len(y))
            i = lo + int(np.argmin(ys[lo:hi]))
        a, z = max(i - 10, 0), min(i + 11, len(y))
        out[float(tt[i])] = float(y[a:z].mean())
    return sorted(out.items())

def nominal(kind, n):
    lo, hi = T.FULL_LIMITS
    if kind == "man":
        return list(np.linspace(lo, hi, n))
    # halo: n even points plus points across the container halo 2.5-7 deg
    ev = list(np.linspace(lo, hi, n))
    extra = [2.6, 3.4, 4.2, 5.0, 5.8, 6.6]
    return sorted(set([e for e in ev if not 2.3 < e < 7.0] + extra))

def fit_manual(kind, n, held, curve):
    data = rx.read_pattern(T.PATTERN)
    tt, y = np.asarray(data.two_theta), np.asarray(data.intensity)
    m = (tt >= T.FULL_LIMITS[0]) & (tt <= T.FULL_LIMITS[1])
    pts = clicks(tt[m], y[m], nominal(kind, n))
    ins = T._instrument(T.FULL_LIMITS)
    ins.background = rx.BackgroundManual.from_points([p[0] for p in pts], [p[1] for p in pts], curve=curve)
    S = rx.Stage
    plan = rx.RefinementPlan(stages=[
        S("scale_bkg", ["phases.*.scale", "instrument.background.h*"]),
        S("gauss", ["instrument.profile.w", "instrument.profile.u", "instrument.profile.v"]),
        S("lorentz", ["phases.0.lor_size", "phases.0.lor_strain"]),
        S("axial", ["instrument.geometry.axial_sl", "instrument.geometry.axial_hl"]),
        S("zero", ["instrument.zero_shift"]),
        S("lam", ["instrument.source.lines.0.wavelength", "phases.*.atoms.*.biso"])])
    plan.intermediate_ftol = 1e-6
    plan.closing_window_tol = 1e-3
    ref = rx.Refinement(T._structure(), ins, history=False)
    ref.tie_equal(["instrument.geometry.axial_sl", "instrument.geometry.axial_hl"])
    if held:
        ref.hold("instrument.background.h*")
    return ref.fit(data, plan=plan, two_theta_limits=T.FULL_LIMITS, telemetry=False), pts

def summary(res):
    b = res.parameter("phases.0.atoms.0.biso")
    lam = res.parameter("instrument.source.lines.0.wavelength")
    return dict(status=res.status, rwp=res.statistics.rwp, gof=res.statistics.gof,
                biso=b.value, biso_sd=b.stderr, lam_ppm=1e6*(lam.value-T.LAM_NOMINAL)/T.LAM_NOMINAL,
                lam_sd_ppm=1e6*(lam.stderr or 0)/T.LAM_NOMINAL,
                codes=sorted({d.code for d in res.diagnostics}),
                absorb={k: round(v,3) for k,v in ((res.identifiability.background_absorption if res.identifiability else {}) or {}).items()})

out = Path(sys.argv[2])
for arm in sys.argv[3].split(","):
    t0 = time.time()
    if arm == "blank_free":
        f = T._fit_chebyshev(3, blank_scale=1.0, free_scale=True); res = f.result; pts = None
        np.save(out.with_name("blank_free_bkg.npy"), np.vstack([res.two_theta, res.y_background, res.y_obs, res.sigma]))
        extra = dict(scale=res.parameter("instrument.background.scale").value)
    elif arm == "pspline":
        res = T._fit(limits=T.FULL_LIMITS, asymmetric=True); pts = None; extra = {}
    else:
        kind = "man" if arm.startswith("man") else "halo"
        rest = arm[len(kind):]
        held, curve = "h" in rest, ("linear" if "l" in rest else "cubic")
        n = int(rest.rstrip("hl"))
        res, pts = fit_manual(kind, n, held, curve)
        np.save(out.with_name(f"{arm}_bkg.npy"), np.vstack([res.two_theta, res.y_background, res.y_obs, res.sigma]))
        extra = dict(points=pts, msgs=[d.message for d in res.diagnostics if d.code.startswith("BACKGROUND_POINT")])
    row = dict(arm=arm, secs=round(time.time()-t0, 1), **summary(res), **extra)
    with out.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row) + "\n")
    print(arm, row["secs"], row["rwp"], row["biso"], row["biso_sd"], flush=True)
