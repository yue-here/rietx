"""Both candidates for the check on cases chosen to break them (found by the WP's second review).

Everything over the last 3 deg, in % of the true background; net intensity in % of its truth.
python stress.py ROOT
"""
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor

import background_band as B
import intensities as N
import numpy as np
import penalty_shift as P
from test_large_cell_refinement import H_NB2O5

from rietx.viz import compare as C

PHASE = B.phase


def phase(kind, strain, drift=0.0):
    if kind in ("big", "lab6"):
        return PHASE(kind, strain, drift)
    if kind == "big, Biso + 8":
        p = PHASE("big", strain, drift)
        for a in p.atoms:
            a.biso.value += 8
        return p
    if kind == "H-Nb2O5":
        p = B.large_cell_phase(H_NB2O5, scale=1.0, drift=drift)
    else:
        p = C.STANDARD_BY_KEY[kind].build(B.ROOT / "tests" / "data").structure.phases[0]
        p.scale.value, p.gauss_size.value, p.gauss_strain.value, p.microstrain = 1.0, 0.0, 0.0, None
        for n in "abc":
            getattr(p.cell, n).value *= 1 + drift
    p.lor_size.value, p.lor_strain.value = 0.03, strain
    return p


B.phase = phase
# name: structure, strain width, tallest peak / background, background counts
CASES = {"LaB6 wide": ("lab6", 2.0, 5, 200), "LaB6 low counts": ("lab6", 0.3, 5, 15),
         "fluorapatite": ("fap", 0.3, 5, 200), "fluorapatite wide": ("fap", 0.9, 5, 200),
         "fluorapatite low counts": ("fap", 0.3, 5, 15), "corundum": ("corundum", 0.3, 5, 200),
         "NbWO peaks 200x": ("big", 0.3, 200, 200), "NbWO B+8 peaks 50x": ("big, Biso + 8", 0.3, 50, 200),
         "NbWO B+8 peaks 500x": ("big, Biso + 8", 0.3, 500, 200), "H-Nb2O5": ("H-Nb2O5", 0.3, 5, 200)}
B.CASES.update(CASES)


def job(a):
    name, seed, arm = a
    data, b = B.simulate(name, seed)
    r, res, _ = B.fit(name, data, P.backgrounds(data)[arm])
    tt = np.asarray(res.two_theta)
    end, ref = tt >= tt[-1] - 3, np.interp(tt, B.TT, b)
    kept, only = B.band(r)[0], B.data_band(r, res)
    net = N.record(name, res)[0][0]
    s = P.shifts(lambda: B.fit(name, data, P.backgrounds(data)[arm])[1], ref, end)
    return a, [s[0], net, 100 * (kept / ref)[end].mean(), 100 * (only / ref)[end].mean(), s[1], s[3]]


if __name__ == "__main__":
    jobs = [(n, s, arm) for n in CASES for arm in ("chebyshev 4", "chebyshev 13", "auto p-spline") for s in (1, 2, 3)]
    rows = {}
    with ProcessPoolExecutor(6, mp_context=mp.get_context("spawn")) as ex:
        for (n, _, arm), v in ex.map(job, jobs):
            rows.setdefault((n, arm), []).append(v)
    print("median [min, max] of three seeds")
    for (n, arm), v in rows.items():
        v = np.array(v)
        print(f"{n:24s}{arm:14s}", *(
            f"{k} {np.median(c):+.3g} [{c.min():+.3g}, {c.max():+.3g}]" for k, c in
            zip(("error", "| net I", "| kept esd", "| data-only esd", "| shift w 0.1", "| w 0.3"), v.T, strict=True)))
