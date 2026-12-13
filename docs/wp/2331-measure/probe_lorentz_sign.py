"""Which Lorentzian-half spelling does GSAS-II's simulation follow?  Probe only."""
import math
import sys

import numpy as np

from rietx.model.profiles import tof as T

npz = sys.argv[1]
z = np.load(npz)
x, y = z["x"], z["yc"] - z["bk"]
rl = z["refl"]
d = rl[:, 4]
pos = rl[:, 5]; sig2 = rl[:, 6]; gam = rl[:, 7]; alpha = rl[:, 12]; beta = rl[:, 13]


def shape(dt, a, b, s, g, variant):
    G, eta, sg = (float(v) for v in T.tof_pseudovoigt_widths(s, g))
    norm, at, bt, _ = T._gauss_parts(dt, a, b, sg)
    hg = norm * (at + bt)
    half = 0.5 * G
    if variant == "rietx":
        p = a * dt - 1j * a * half; q = -b * dt + 1j * b * half
    elif variant == "printed":
        p = -a * dt + 1j * a * half; q = -b * dt + 1j * b * half
    elif variant == "conj":
        p = a * dt + 1j * a * half; q = -b * dt - 1j * b * half
    sp, sq = T.scaled_exp1(p), T.scaled_exp1(q)
    hl = (2 * norm / math.pi) * (np.imag(sp) - np.imag(sq))
    if variant == "conj":
        hl = -hl
    return (1 - eta) * hg + eta * hl


upos, first = np.unique(np.round(pos, 6), return_index=True)
inside = (x > upos.min() - 2000) & (x < upos.max() + 2000)
for variant in ("rietx", "printed", "conj"):
    A = np.stack([shape(x - pos[j], alpha[j], beta[j], math.sqrt(sig2[j]), gam[j], variant)
                  for j in first], axis=1)
    coef, *_ = np.linalg.lstsq(A[inside], y[inside], rcond=None)
    res = y - A @ coef
    print(f"{npz.split('/')[-1]} {variant:8s} worst {np.max(np.abs(res[inside])) / y.max():.2e}")
