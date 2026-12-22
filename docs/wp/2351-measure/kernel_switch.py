"""WP-2351: where the tail kernel's two branches' errors cross (the measurement
behind ``profiles.tail.TAIL_SERIES_RATIO``).

Each branch (the closed form and the six-point Gauss rule) against the
convolution done in 40-digit arithmetic (mpmath quadrature), Ω and ∂Ω/∂m
(the latter by a 1e-18 central difference at 40 digits), on 61 offsets over
±6Γ at Γ = 1, η ∈ {0, 1}.  Errors are relative to each quantity's peak.

Needs mpmath, which is not a rietx dependency:
    uv pip install --target <dir> mpmath; PYTHONPATH=<dir> .venv/bin/python \
        docs/wp/2351-measure/kernel_switch.py

Output 2026-12-15 ([dev], linux):
    R=0.08 eta=0.0  closed: om 2.4e-16 dm 2.4e-11   series: om 1.2e-16 dm 2.9e-16
    R=0.08 eta=1.0  closed: om 3.5e-16 dm 7.8e-13   series: om 1.7e-16 dm 2.5e-15
    R=0.1 eta=0.0  closed: om 2.4e-16 dm 8.7e-12   series: om 2.4e-16 dm 1.4e-16
    R=0.1 eta=1.0  closed: om 7.0e-16 dm 6.1e-13   series: om 1.7e-16 dm 2.2e-14
    R=0.12 eta=0.0  closed: om 1.2e-16 dm 7.3e-12   series: om 1.2e-16 dm 1.4e-16
    R=0.12 eta=1.0  closed: om 3.5e-16 dm 4.6e-13   series: om 3.5e-16 dm 2.0e-13
    R=0.15 eta=0.0  closed: om 3.6e-16 dm 2.4e-12   series: om 1.2e-16 dm 5.1e-16
    R=0.15 eta=1.0  closed: om 1.4e-14 dm 4.3e-11   series: om 6.1e-15 dm 2.8e-12
    R=0.2 eta=0.0  (41 offsets over -3..2) closed dm 1.8e-12  series dm 1.4e-14
    R=0.2 eta=1.0  (41 offsets over -3..2) closed dm 1.1e-11  series dm 6.5e-11
"""

import mpmath as mp
import numpy as np

from rietx.model.profiles import tail as T

mp.mp.dps = 40
LAM = mp.log(1000)


def ref(x, G, eta, m):
    x, G, eta, m = map(mp.mpf, (x, G, eta, m))

    def pv(u):
        lor = (2 / (mp.pi * G)) / (1 + 4 * (u / G) ** 2)
        gau = (2 / G) * mp.sqrt(mp.log(2) / mp.pi) * mp.exp(-4 * mp.log(2) * (u / G) ** 2)
        return eta * lor + (1 - eta) * gau

    z = (1 - mp.mpf(1) / 1000) / LAM
    pts = [0, 1]
    if m != 0 and 0 < x / m < 1:
        pts = [0, x / m, 1]
    return mp.quad(lambda t: mp.exp(-LAM * t) / z * pv(x - m * t), pts)


def dref(x, G, eta, m, h=mp.mpf("1e-18")):
    return (ref(x, G, eta, m + h) - ref(x, G, eta, m - h)) / (2 * h)


if __name__ == "__main__":
    G = 1.0
    for R in (0.08, 0.1, 0.12, 0.15, 0.2):
        for eta in (0.0, 1.0):
            m = -R * G
            xs = np.linspace(-6, 6, 61)
            r = np.array([float(ref(x, G, eta, m)) for x in xs])
            dr = np.array([float(dref(x, G, eta, m)) for x in xs])
            c = T._closed_derivs(xs, G, eta, np.full_like(xs, m))
            s = T._series_derivs(xs, G, eta, m)
            pk, dpk = r.max(), np.abs(dr).max()
            print(f"R={R} eta={eta}  closed: om {np.abs(c[0]-r).max()/pk:.1e} "
                  f"dm {np.abs(c[4]-dr).max()/dpk:.1e}   series: om "
                  f"{np.abs(s[0]-r).max()/pk:.1e} dm {np.abs(s[4]-dr).max()/dpk:.1e}")
