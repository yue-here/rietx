"""Is rietx's function-3 shape the exact pulse ⊗ TCH pseudo-Voigt?  Probe only.

Convolves the back-to-back pulse with each half of the TCH pseudo-Voigt
kernel by FFT on a 0.01 µs grid, at the widths of the X = 10 run's
d = 2.939 Å reflection (GSAS-II's own α, β, σ², γ).  The Lorentzian half is
convolved on ±300 Γ; the shape is compared after a least-squares scale, so the
mass beyond (printed) moves only that scale.  Compared with
``back_to_back_pseudovoigt`` over ±3 Γ.  Run: .venv/bin/python probe_exact_convolution.py
"""
import math

import numpy as np
from scipy.signal import fftconvolve

from rietx.model.profiles import tof as T

alpha, beta, sig2, gam = 0.34022, 0.03007, 863.941, 29.3929   # X_10, d = 2.939
sigma = math.sqrt(sig2)
G, eta, sg = (float(v) for v in T.tof_pseudovoigt_widths(sigma, gam))
h = 0.01
half = 300 * G
t = np.arange(-round(half / h), round(half / h) + 1) * h
gauss = np.exp(-0.5 * (t / sg) ** 2) / (sg * math.sqrt(2 * math.pi))
lor = (G / (2 * math.pi)) / ((G / 2) ** 2 + t ** 2)
lor_missing = 1.0 - (2 / math.pi) * math.atan(2 * half / G)
norm = alpha * beta / (alpha + beta)
pulse = np.where(t <= 0, norm * np.exp(alpha * np.minimum(t, 0)),
                 norm * np.exp(-beta * np.maximum(t, 0)))
conv_g = fftconvolve(pulse, gauss, mode="same") * h
conv_l = fftconvolve(pulse, lor, mode="same") * h
sel = np.abs(t) <= 3 * G
conv_l_full = conv_l
exact = (1 - eta) * conv_g[sel] + eta * conv_l_full[sel]
analytic = np.asarray(T.back_to_back_pseudovoigt(t[sel], alpha, beta, sigma, gam))
scale = float(analytic @ exact / (exact @ exact))
err = analytic - scale * exact
k = np.argmax(np.abs(err))
print(f"Gamma {G:.3f} us, eta {eta:.4f}; truncated Lorentz mass {lor_missing:.1e}; "
      f"scale {scale:.6f}; worst |analytic - numerical| / peak = "
      f"{np.max(np.abs(err)) / analytic.max():.2e} at dt = {t[sel][k] / G:+.2f} Gamma")
