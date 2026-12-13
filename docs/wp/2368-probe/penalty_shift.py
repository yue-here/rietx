"""A second candidate for the check: refit once with the penalty and read how far the background moves.

Shift = (penalised - free) background, % of the true (simulated) or Rietveld (real) one, mean over
the last 3 deg (simulated) or last 10 % of the range (real). python penalty_shift.py ROOT
"""
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor

import background_band as B
import numpy as np
import standards_band as S

import rietx as rx
import rietx.model.forward as F

W = (0.1, 0.3)


def backgrounds(data):
    return {"chebyshev 4": B.cheb(4, data), "chebyshev 13": B.cheb(13, data),
            "auto p-spline": rx.auto_background(data, seed=True).background}


def chi2(res):
    return float((((np.asarray(res.y_obs) - np.asarray(res.y_calc)) / np.asarray(res.sigma)) ** 2).sum())


def shifts(fit, ref, end):
    """fit() -> result; returns free error and, per weight, (shift, chi2 rise in %)."""
    res = fit()
    free, c0 = np.asarray(res.y_background), chi2(res)
    out = [100 * (free / ref - 1)[end].mean()]
    for w in W:
        F.CompiledModel.build_pawley_restraint = B.ridge(w, c0)
        try:
            res = fit()
        finally:
            F.CompiledModel.build_pawley_restraint = B.BUILD
        out += [100 * ((np.asarray(res.y_background) - free) / ref)[end].mean(), 100 * (chi2(res) / c0 - 1)]
    return out


def simulated(a):
    name, seed, arm = a
    data, b = B.simulate(name, seed)
    tt = np.asarray(B.fit(name, data, B.held(b), False)[1].two_theta)
    return a, shifts(lambda: B.fit(name, data, backgrounds(data)[arm])[1], np.interp(tt, B.TT, b), tt >= 29)


def real(a):
    key, arm = a
    res = S.run(key, "rietveld")[1]
    tt = np.asarray(res.two_theta)
    bkg = (lambda d: rx.auto_background(d, seed=True).background) if arm == "auto p-spline" else None
    return a, shifts(lambda: S.run(key, "pawley", bkg)[1], np.asarray(res.y_background),
                     tt >= tt[-1] - 0.1 * (tt[-1] - tt[0]))


if __name__ == "__main__":
    with ProcessPoolExecutor(6, mp_context=mp.get_context("spawn")) as ex:
        arms = ("chebyshev 4", "chebyshev 13", "auto p-spline")
        rows = {}
        for (n, _, arm), v in ex.map(simulated, [(n, s, arm) for n in B.CASES for s in range(1, 6) for arm in arms]):
            rows.setdefault((n, arm), []).append(v)
        for (n, arm), v in rows.items():
            v = np.array(v)
            print(f"{n:15s}{arm:17s} free error {np.median(v[:,0]):+8.1f}%", *(
                f"| w {w}: shift {np.median(v[:,1+2*i]):+8.1f} [{v[:,1+2*i].min():+.1f}, {v[:,1+2*i].max():+.1f}]% chi2 {np.median(v[:,2+2*i]):+.2f}%"
                for i, w in enumerate(W)), flush=True)
        for (k, arm), v in ex.map(real, [(k, arm) for k in S.KEYS for arm in ("recipe chebyshev", "auto p-spline")]):
            print(f"{k:15s}{arm:17s} against Rietveld {v[0]:+6.1f}%", *(
                f"| w {w}: shift {v[1+2*i]:+6.2f}% chi2 {v[2+2*i]:+.2f}%" for i, w in enumerate(W)), flush=True)
