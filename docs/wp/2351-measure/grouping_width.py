"""What width a tailed line's Pawley grouping and census should read (WP-2351).

The generality review (2026-12-15) asked whether the Pawley overlap grouping's
Γ + |m| and the census's |m| widening are right for a line convolved with the
one-sided tail.  The grouping rule (``forward._overlap_groups``) joins two
reflections whose centres sit within ``PAWLEY_OVERLAP_FWHM_FRAC`` (0.5) of
their mean FWHM, "the point past which the least squares cannot cleanly
apportion intensity between them".  For two equal unit profiles that
apportioning is governed by their normalised overlap
ρ(Δ) = ∫f(x)f(x−Δ)dx / ∫f², the cosine between the two intensity columns.
So the rule's own criterion, carried to a tailed line, is the separation Δ*
at which ρ falls to ρ_pV(0.5·Γ), the value it has for the untailed line at
the rule's threshold.  The width the grouping should read is then 2·Δ*.

Printed per (η, m): the tailed line's FWHM, 2·Δ*, and Γ + |m| (what the
grouping reads today), all in units of Γ; and the area the census interval
holds, pos ± 2·FWHM (Altomare's α = 2) with and without the |m| widening on
the tail's side.  Γ = 0.1°; the shapes scale with Γ, so only |m|/Γ matters.

Run: ``.venv/bin/python docs/wp/2351-measure/grouping_width.py``.  Output
(2026-12-15, ``[dev,jax,torch]`` venv, linux)::

     eta   m/G  FWHM/G   2D*/G (G+|m|)/G  area a=2 area +|m|
     0.0  -0.0   1.000   1.000     1.000    1.0000    1.0000
     0.0  -0.5   1.013   1.013     1.500    1.0000    1.0000
     0.0  -1.0   1.047   1.049     2.000    1.0000    1.0000
     0.0  -2.0   1.136   1.154     3.000    0.9994    1.0000
     0.0  -3.0   1.234   1.271     4.000    0.9955    1.0000
     0.0  -6.0   1.537   1.617     7.000    0.9682    1.0000
     0.0 -10.0   1.952   2.043    11.000    0.9305    1.0000
     0.5  -0.0   1.000   1.000     1.000    0.9220    0.9220
     0.5  -0.5   1.018   1.015     1.500    0.9232    0.9310
     0.5  -1.0   1.061   1.056     2.000    0.9257    0.9388
     0.5  -2.0   1.172   1.170     3.000    0.9307    0.9502
     0.5  -3.0   1.291   1.297     4.000    0.9328    0.9579
     0.5  -6.0   1.655   1.668     7.000    0.9249    0.9709
     0.5 -10.0   2.144   2.125    11.000    0.9076    0.9792
     1.0  -0.0   1.000   1.000     1.000    0.8440    0.8440
     1.0  -0.5   1.027   1.020     1.500    0.8476    0.8631
     1.0  -1.0   1.090   1.069     2.000    0.8554    0.8803
     1.0  -2.0   1.244   1.199     3.000    0.8702    0.9049
     1.0  -3.0   1.403   1.336     4.000    0.8808    0.9208
     1.0  -6.0   1.868   1.725     7.000    0.8943    0.9465
     1.0 -10.0   2.454   2.188    11.000    0.8954    0.9620

So 2·Δ* is the tailed FWHM to 5 % (11 % at η = 1, |m| = 10Γ), and
Γ + |m| overstates it 1.5-5 times.  The census interval with the full |m|
holds more of a tailed line than Altomare's ±2·FWHM holds of an untailed
one (0.96 against 0.84 at η = 1); ±2 times the tailed FWHM holds about
what it holds untailed.
"""
import numpy as np
from scipy.optimize import brentq

from rietx.model.profiles.pseudovoigt import pseudo_voigt
from rietx.model.profiles.tail import pv_tail

G = 0.1
x = np.arange(-30 * G - 1.5, 30 * G + 0.5, G / 400)
dx = x[1] - x[0]


def fwhm(y):
    top = y.max()
    above = np.flatnonzero(y >= 0.5 * top)
    i0, i1 = above[0], above[-1]
    lo = np.interp(0.5 * top, [y[i0 - 1], y[i0]], [x[i0 - 1], x[i0]])
    hi = np.interp(0.5 * top, [y[i1 + 1], y[i1]], [x[i1 + 1], x[i1]])
    return hi - lo


def rho(f, d):
    g = np.interp(x - d, x, f, left=0.0, right=0.0)
    return float(np.sum(f * g) / np.sum(f * f))


print(f"{'eta':>4} {'m/G':>5} {'FWHM/G':>7} {'2D*/G':>7} {'(G+|m|)/G':>9} "
      f"{'area a=2':>9} {'area +|m|':>9}")
for eta in (0.0, 0.5, 1.0):
    pv = pseudo_voigt(x, G, eta)
    target = rho(pv, 0.5 * G)
    for r in (0.0, 0.5, 1.0, 2.0, 3.0, 6.0, 10.0):
        m = -r * G
        f = pv if r == 0 else np.asarray(pv_tail(x, G, eta, m))
        w = fwhm(f)
        dstar = brentq(lambda d: rho(f, d) - target, 1e-6, 20 * G)
        pos = 0.0
        inside = (x >= pos - 2 * w) & (x <= pos + 2 * w)
        wide = (x >= pos - 2 * w + min(m, 0)) & (x <= pos + 2 * w)
        a0 = np.sum(f[inside]) * dx
        a1 = np.sum(f[wide]) * dx
        print(f"{eta:4.1f} {-r:5.1f} {w / G:7.3f} {2 * dstar / G:7.3f} "
              f"{(G + abs(m)) / G:9.3f} {a0:9.4f} {a1:9.4f}")
