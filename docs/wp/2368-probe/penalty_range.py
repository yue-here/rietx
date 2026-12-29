"""What a caller can do without the penalty: cut the range where reflections overlap.

python penalty_range.py ROOT SEEDS WORKERS

The four crowded cases of `penalty_api.py`, no penalty, over 3-32 deg and again over 3-25
and 3-20 deg.  A first version cut at the first d shell of `DataSupport.shells` whose
effective count is under half its reflections; in every case the median run had no such
shell, so it had nothing to cut.  The net intensity error is over the last
tenth of each range, and over the whole of the shorter one; the esd is `y_background_esd`
as a fraction of the counts.
"""
import multiprocessing as mp
import sys
from concurrent.futures import ProcessPoolExecutor

ARGS = sys.argv[1:]
sys.argv = sys.argv[:2]

import numpy as np  # noqa: E402
import penalty_api as A  # noqa: E402

CUTS = (25.0, 20.0)


def read(res, b, peaks, cut):
    tt = np.asarray(res.two_theta)
    p = np.interp(tt, A.B.TT, peaks)
    yb, y = np.asarray(res.y_background), np.asarray(res.y_obs)
    net = np.asarray(res.y_calc) - yb
    e = np.array([np.nan if v is None else v for v in res.y_background_esd])
    end, both = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0]), tt <= cut
    return (100 * (yb / np.interp(tt, A.B.TT, b) - 1)[end].mean(),
            100 * (net[end].sum() / p[end].sum() - 1), 100 * (net[both].sum() / p[both].sum() - 1),
            100 * np.nanmean(e[end]) / y[end].mean())


def job(a):
    name, seed = a
    data, b = A.B.simulate(name, seed)
    peaks, _ = A.truth(name, data, b)
    _, full = A.fit(name, data, A.B.cheb(13, data))
    out = []
    for cut in CUTS:
        ref = A.rx.Refinement(
            A.rx.Structure(phases=[A.phase(A.B.CASES[name][0], 0.21, drift=3e-4)]),
            A.B.instrument(A.B.cheb(13, data)), history=False)
        short = ref.fit(data, mode="pawley", plan=A.PLAN, telemetry=False,
                        two_theta_limits=(3.0, cut))
        out.append((*read(full, b, peaks, cut), *read(short, b, peaks, cut)))
    return name, out


if __name__ == "__main__":
    names = ("organic crowded", "organic tall", "hybrid crowded", "hybrid tall")
    jobs = [(n, s) for s in range(1, int(ARGS[1]) + 1) for n in names]
    with ProcessPoolExecutor(int(ARGS[2]), mp_context=mp.get_context("spawn")) as ex:
        rows = list(ex.map(job, jobs))
    for n in names:
        for k, cut in enumerate(CUTS):
            v = np.median([r[1][k] for r in rows if r[0] == n], axis=0)
            print(f"{n:16s} to 32: background end {v[0]:+5.0f}% net end {v[1]:+5.0f}% net below {cut:.0f} "
                  f"deg {v[2]:+4.0f}%, esd {v[3]:5.0f}% of the counts   to {cut:.0f}: background end "
                  f"{v[4]:+5.0f}% net end {v[5]:+5.0f}% net {v[6]:+4.0f}%, esd {v[7]:5.0f}%", flush=True)
