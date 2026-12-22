"""What the data-only esd is quoted against: a user has neither the truth nor a Rietveld fit.

python levels.py ROOT

The esd at the end of the pattern (last 3 deg simulated, last 10 % real), as a % of three levels
a user does have: the observed intensity, the fitted background, and the counting esd of the
observed intensity (sigma, so the number reads in units of the noise).  Seed 1 of each simulated
case, and the three real patterns of real_patterns.py.
"""
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor

import background_band as B
import numpy as np
import real_patterns as R

import rietx as rx


def levels(r, res, end, truth):
    d = B.data_band(r, res)
    y, yb, s = (np.asarray(v) for v in (res.y_obs, res.y_background, res.sigma))
    return dict(truth=100 * (d / truth)[end].mean(), obs=100 * (d / y)[end].mean(),
                fitted=100 * (d / np.abs(yb))[end].mean(), sigma=(d / s)[end].mean())


def simulated(job):
    name, arm = job
    data, b = B.simulate(name, 1)
    bkg = rx.auto_background(data, seed=True).background if arm == "auto p-spline" else B.cheb(int(arm.split()[1]), data)
    r, res, _ = B.fit(name, data, bkg)
    tt = np.asarray(res.two_theta)
    return job, levels(r, res, tt >= 29.0, np.interp(tt, B.TT, b))


def real(job):
    name, arm = job
    _, ref, _ = R.run(name, "rietveld")
    r, res, _ = R.run(name, "pawley", arm)
    tt = np.asarray(res.two_theta)
    return job, levels(r, res, tt >= tt[-1] - 0.1 * (tt[-1] - tt[0]), np.asarray(ref.y_background))


if __name__ == "__main__":
    arms = ("chebyshev 4", "chebyshev 13", "auto p-spline")
    with ProcessPoolExecutor(6, mp_context=mp.get_context("spawn")) as ex:
        out = list(ex.map(simulated, [(n, a) for n in B.CASES for a in arms]))
        out += list(ex.map(real, [(n, a) for n in R.PATTERNS for a in R.ARMS]))
    for (name, arm), v in out:
        print(f"{name:16s} {arm:14s} esd at the end, % of: true or Rietveld background {v['truth']:8.1f}"
              f"  observed {v['obs']:8.1f}  fitted background {v['fitted']:8.1f}   in sigma {v['sigma']:7.2f}")
