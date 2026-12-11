"""What a fallen background does to the extracted intensity, and to the cell.

Net Bragg counts (calculated minus background) against the simulated truth, summed over
29-32° ("end") and 15-29° ("mid"). python intensities.py ROOT
"""
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor

import background_band as B
import numpy as np

import rietx as rx
import rietx.model.forward as F
from rietx.params.vector import ParameterTable


def truth(name, tt):
    kind, strain, ratio, level = B.CASES[name]
    s = rx.Structure(phases=[B.phase(kind, strain)])
    ins = B.instrument(B.BackgroundChebyshev.with_terms(1, vary=False))
    m = B.compile_model(s, ins, rx.PatternData(two_theta=B.TT.tolist(), intensity=[1.0] * len(B.TT)))
    t = ParameterTable(s, ins)
    peaks = np.asarray(m.evaluate(t.decode(t.x0())))
    return np.interp(tt, B.TT, peaks * ratio * level / peaks.max())


def record(name, res):
    tt = np.asarray(res.two_theta)
    peaks, net = truth(name, tt), np.asarray(res.y_calc) - np.asarray(res.y_background)
    cell, par = B.phase(*B.CASES[name][:2]).cell, {p.path: p for p in res.parameters}
    z = []
    for a in "abc":
        p = par[f"phases.0.cell.{a}"]
        z.append(abs(p.value - getattr(cell, a).value) / p.stderr if p.stderr else np.nan)
    bias = [100 * (net[m].sum() / peaks[m].sum() - 1) for m in (tt >= 29, (tt >= 15) & (tt < 29))]
    return bias, z, res.usable


def job(a):
    name, seed = a
    data, b = B.simulate(name, seed)
    out = {"true background held": record(name, B.fit(name, data, B.held(b), False)[1]),
           "chebyshev 4": record(name, B.fit(name, data, B.cheb(4, data))[1]),
           "auto p-spline": record(name, B.fit(name, data, rx.auto_background(data, seed=True).background)[1]),
           "arpls + line": record(name, B.fit(name, data, B.held(B.estimate("arpls", data), 2))[1])}
    _, res, _ = B.fit(name, data, B.cheb(13, data))
    out["chebyshev 13"] = record(name, res)
    chi2 = float((((np.asarray(res.y_obs) - np.asarray(res.y_calc)) / np.asarray(res.sigma)) ** 2).sum())
    for w in (0.1, 0.3, 1.0):
        F.CompiledModel.build_pawley_restraint = B.ridge(w, chi2)
        try:
            _, res, _ = B.fit(name, data, B.cheb(13, data))
        finally:
            F.CompiledModel.build_pawley_restraint = B.BUILD
        out[f"penalty {w}, kept on"] = record(name, res)
        curve = np.interp(B.TT, np.asarray(res.two_theta), np.asarray(res.y_background))
        out[f"penalty {w}, then held"] = record(name, B.fit(name, data, B.held(curve), False)[1])
    return name, out


if __name__ == "__main__":
    rows = {}
    with ProcessPoolExecutor(6, mp_context=mp.get_context("spawn")) as ex:
        for name, out in ex.map(job, [(n, s) for n in B.CASES for s in range(1, 6)]):
            for arm, r in out.items():
                rows.setdefault((name, arm), []).append(r)
    for (name, arm), v in rows.items():
        e, m = np.median([r[0] for r in v], axis=0)
        z = np.array([r[1] for r in v])
        print(f"{name:13s}{arm:24s} net intensity end {e:+6.0f}% mid {m:+5.0f}%   "
              f"cell |error|/esd median {np.nanmedian(z):.2f} worst {np.nanmax(z):.2f}   usable {sum(r[2] for r in v)}/5")
