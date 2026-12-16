"""Which width does each half of GSAS-II's blend take?  Probe only."""
import math
import sys

import numpy as np

from rietx.model.profiles import tof as T

npz = sys.argv[1]
z = np.load(npz)
x, y = z["x"], z["yc"] - z["bk"]
rl = z["refl"]
pos = rl[:, 5]
sig2 = rl[:, 6]
gam = rl[:, 7]
alpha = rl[:, 12]
beta = rl[:, 13]


def shape(dt, a, b, s, g, gwidth, lwidth):
    G, eta, sg = (float(v) for v in T.tof_pseudovoigt_widths(s, g))
    gs = {"sigG": sg, "sig": s}[gwidth]
    lwid = {"Gam": G, "gam": g}[lwidth]
    norm, at, bt, _ = T._gauss_parts(dt, a, b, gs)
    hg = norm * (at + bt)
    hl = T.back_to_back_lorentzian(dt, a, b, lwid)
    return (1 - eta) * hg + eta * hl


upos, first = np.unique(np.round(pos, 6), return_index=True)
inside = (x > upos.min() - 2000) & (x < upos.max() + 2000)
for gwidth in ("sigG", "sig"):
    for lwidth in ("Gam", "gam"):
        A = np.stack([shape(x - pos[j], alpha[j], beta[j], math.sqrt(sig2[j]), gam[j],
                            gwidth, lwidth) for j in first], axis=1)
        coef, *_ = np.linalg.lstsq(A[inside], y[inside], rcond=None)
        res = y - A @ coef
        print(f"{npz.split('/')[-1]} gauss={gwidth:4s} lorentz={lwidth}  "
              f"worst {np.max(np.abs(res[inside])) / y.max():.2e}")
