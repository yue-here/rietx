"""Real public standards: the background's two esds, and both remedies, in Pawley.

Every curve is compared with the Rietveld fit of the same pattern (the `rietx compare`
recipe). That is a reference, not a truth. python standards_band.py ROOT
"""
import time

import background_band as B
import numpy as np

import rietx as rx
import rietx.model.forward as F
from rietx.viz import compare as C

KEYS = ("srm660c", "corundum", "zincite", "fluorite", "fap", "nac", "lab6_capillary")


def run(key, mode, background=None, refine=True):
    i = C.STANDARD_BY_KEY[key].build(B.ROOT / "tests" / "data")
    if background is not None:
        i.instrument.background = background(i.data)
    plan = i.plan
    r = rx.Refinement(i.structure, i.instrument, history=False)
    if not refine:
        r.hold("instrument.background.*")
    t = time.perf_counter()
    res = r.fit(i.data, plan=plan, two_theta_limits=i.two_theta_limits, mode=mode, telemetry=False)
    return r, res, time.perf_counter() - t


def fixed(tt, curve, terms):
    return B.BackgroundFixedPlusChebyshev(
        fixed_two_theta=[float(v) for v in tt], fixed_intensity=[float(v) for v in curve],
        chebyshev=B.BackgroundChebyshev.with_terms(terms or 1, vary=terms > 0))


def show(key, arm, r, res, seconds, ref, esd=True):
    tt, yb = np.asarray(res.two_theta), np.asarray(res.y_background)
    end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    line = (f"{key:15s}{arm:22s} Rwp {100*res.statistics.rwp:5.2f}  against Rietveld: end "
            f"{100*(yb/ref-1)[end].mean():+6.1f}% mean |.| {100*abs(yb/ref-1).mean():5.1f}%")
    if esd:
        t = time.perf_counter()
        d = B.data_band(r, res)
        ms = 1e3 * (time.perf_counter() - t)
        k, _ = B.band(r)
        line += (f"  kept esd end {100*(k/ref)[end].mean():5.2f}%  data-only end {100*(d/ref)[end].mean():5.2f}%"
                 f" max {100*(d/ref).max():6.2f}%  fit {seconds:.2f} s esd {ms:.0f} ms")
    print(line, flush=True)


if __name__ == "__main__":
    for key in KEYS:
        _, res, _ = run(key, "rietveld")
        ref = np.asarray(res.y_background)
        r, res, s = run(key, "pawley")
        show(key, "recipe chebyshev", r, res, s, ref)
        chi2 = float((((np.asarray(res.y_obs) - np.asarray(res.y_calc)) / np.asarray(res.sigma)) ** 2).sum())
        r, res, s = run(key, "pawley", lambda d: rx.auto_background(d, seed=True).background)
        show(key, "auto p-spline", r, res, s, ref)
        r, res, s = run(key, "pawley", lambda d: fixed(d.two_theta, B.estimate("arpls", d), 2))
        show(key, "arpls + line", r, res, s, ref, False)
        for w in (0.1, 0.3, 1.0):
            F.CompiledModel.build_pawley_restraint = B.ridge(w, chi2)
            try:
                _, res, _ = run(key, "pawley")
            finally:
                F.CompiledModel.build_pawley_restraint = B.BUILD
            x, y = np.asarray(res.two_theta), np.asarray(res.y_background)
            r, res, s = run(key, "pawley", lambda d: fixed(x, y, 0), refine=False)
            show(key, f"penalty {w}, then held", r, res, s, ref, False)
