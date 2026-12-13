"""Is the X/Y/Z shape residual the TCH mixing?  Fit each half's weight freely.  Probe only."""
import math
import sys

import numpy as np

from rietx.model.profiles import tof as T

z = np.load(sys.argv[1])
x, y = z["x"], z["yc"] - z["bk"]
rl = z["refl"]
pos, sig2, gam, alpha, beta = rl[:, 5], rl[:, 6], rl[:, 7], rl[:, 12], rl[:, 13]
upos, first = np.unique(np.round(pos, 6), return_index=True)
inside = (x > upos.min() - 2000) & (x < upos.max() + 2000)
cols, etas = [], []
for j in first:
    G, eta, sg = (float(v) for v in T.tof_pseudovoigt_widths(math.sqrt(sig2[j]), gam[j]))
    norm, at, bt, _ = T._gauss_parts(x - pos[j], alpha[j], beta[j], sg)
    cols += [norm * (at + bt), T.back_to_back_lorentzian(x - pos[j], alpha[j], beta[j], G)]
    etas.append(eta)
A = np.stack(cols, axis=1)
coef, *_ = np.linalg.lstsq(A[inside], y[inside], rcond=None)
res = y - A @ coef
fit_eta = coef[1::2] / (coef[0::2] + coef[1::2])
print(f"free eta: worst {np.max(np.abs(res[inside])) / y.max():.2e}")
print("TCH eta ", np.round(etas, 4))
print("fit eta ", np.round(fit_eta, 4))
