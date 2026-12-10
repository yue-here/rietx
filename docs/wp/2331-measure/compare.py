"""Compare a GSAS-II simulated time-of-flight bank with rietx's bank profile.

Usage: .venv/bin/python compare.py <sim.npz> <file.instprm> [KEY=field*factor ...]

``sim.npz`` is ``g2sim.py``'s output.  Each ``KEY=field*factor`` maps a
GSAS-II key onto a rietx ``ProfileTOF`` field (``X=gam1*1``); with none, only
the keys the reader maps today are used.  The intensities are fitted by linear
least squares, one per distinct reflection position, so the comparison is of
profile shape and position alone.  Printed: GSAS-II's own per-reflection
position, σ², α, β and γ (its reflection list) against rietx's laws, and the
worst |residual| over the pattern as a fraction of the tallest peak, with
where it sits.
"""
import sys

import numpy as np

from rietx.model.profiles import tof as T

npz, instprm, *maps = sys.argv[1:]
z = np.load(npz)
x, y = z["x"], z["yc"] - z["bk"]
rl = z["refl"]
kv = {}
for line in open(instprm, encoding="utf-8"):
    s = line.strip()
    if s and not s.startswith("#"):
        k, v = (p.strip() for p in s.split(":", 1))
        kv[k] = v


def f(key):
    return float(kv.get(key, 0.0))


prof = dict(alpha0=0.0, alpha1=f("alpha"), beta0=f("beta-0"), beta1=f("beta-1"),
            sig0=f("sig-0"), sig1=f("sig-1"), sig2=f("sig-2"),
            gam0=0.0, gam1=0.0, gam2=0.0)
for m in maps:
    key, rhs = m.split("=")
    field, fac = rhs.split("*")
    prof[field] += float(fac) * f(key)

# GSAS-II reflection-list columns (GSASIIobj, "Powder Reflection Data
# Structure", TOF): 4 d, 5 position (us), 6 sigma^2 (us^2), 7 gamma (us),
# 12 alpha, 13 beta (1/us).
d = rl[:, 4]
pos = np.asarray(T.tof_from_d(d, f("difC"), f("difA"), f("Zero"), f("difB")))
alpha = np.asarray(T.tof_alpha(d, prof["alpha0"], prof["alpha1"]))
beta = np.asarray(T.tof_beta(d, prof["beta0"], prof["beta1"]))
sig2 = np.asarray(T.tof_sigma_sq(d, prof["sig0"], prof["sig1"], prof["sig2"]))
gam = np.asarray(T.tof_gamma(d, prof["gam0"], prof["gam1"], prof["gam2"]))


def rel(a, b):
    return np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-300))


print(f"position   max rel diff {rel(pos, rl[:, 5]):.2e}")
print(f"sigma^2    max rel diff {rel(sig2, rl[:, 6]):.2e}")
print(f"alpha      max rel diff {rel(alpha, rl[:, 12]):.2e}")
print(f"beta       max rel diff {rel(beta, rl[:, 13]):.2e}")
print(f"gamma      max abs diff {np.max(np.abs(gam - rl[:, 7])):.2e} us "
      f"(GSAS-II {rl[:, 7].min():.4g}..{rl[:, 7].max():.4g} us)")

# One column per distinct position.  Where rietx's gamma is zero, GSAS-II's
# own (the 1e6 um size term, <1e-5 us) is used, so both sides take the
# pseudo-Voigt branch.
upos, first = np.unique(np.round(pos, 6), return_index=True)
cols = []
for j in first:
    g = gam[j] if np.any(gam != 0.0) else rl[j, 7]
    cols.append(np.asarray(T.back_to_back_pseudovoigt(
        x - pos[j], alpha[j], beta[j], np.sqrt(sig2[j]), g)))
A = np.stack(cols, axis=1)
inside = (x > upos.min() - 2000) & (x < upos.max() + 2000)
coef, *_ = np.linalg.lstsq(A[inside], y[inside], rcond=None)
res = y - A @ coef
k = np.argmax(np.abs(res) * inside)
j = np.argmin(np.abs(pos - x[k]))
big_gamma = float(T.tof_pseudovoigt_widths(np.sqrt(sig2[j]), gam[j])[0])
print(f"profile    worst |resid| / peak height = "
      f"{np.max(np.abs(res[inside])) / y.max():.2e} "
      f"(rms {np.sqrt(np.mean(res[inside] ** 2)) / y.max():.2e}; "
      f"{inside.sum()} points, {upos.size} peaks); "
      f"at d={d[j]:.3f}, dt={(x[k] - pos[j]) / big_gamma:+.2f} Gamma")
