"""Does the Pawley off-data ridge bias a line whose tail reaches the data?

A reflection centred past the last channel is ``off_data`` and ridged toward
zero (WP-1459) whether or not a tail carries part of its area back onto the
data.  Draw the three-phase pattern of ``draw.py`` with a constant m = -0.6°
tail, model the tail at its drawn value, and fit Pawley twice: over the whole
range, where a chosen line is on the data, and cut ``delta`` below that line,
where only its tail (and its flank) reach the data.  Each cut fit's intensity
for the line is quoted against the whole-range one in the cut fit's own esd,
beside the share of the line's area that lies on the data.

Usage: ``python docs/wp/2351-measure/ridge_reach.py [ARM]`` (minutes: every
residual pays the tail's E1).  ARM is ``tail`` (the default), ``untailed``
(no tail drawn or modelled: the ridge on a bare flank, the control) or
``noridge`` (the tail with ``PAWLEY_OFF_DATA_LAMBDA`` at 0).  A second
argument pins the line, ``fluorite`` for fluorite (2 2 0) at 47.0°, its
phase's strongest line in range, or ``corundum`` for corundum (2 -1 3) at
43.35°, whose phase keeps its strongest line on the data; the ridge's width is
its phase's largest on-data intensity, so the two separate the tail from the
phase.  Without one, the strongest line in 40-56° with nothing within 0.7°
below it.

Measured 2026-12-16 (``[dev,jax,torch]``, Linux x86-64; I at the whole range,
then each cut's I and its shift in the cut fit's esd; "share" is the bare
kernel's area below the cut, the tail alone)::

    tail corundum      I = 1611 (5.8)
      delta 0.05  off_data  share 0.562  I = 1636 (35)    +0.73 esd
      delta 0.15  off_data  share 0.177  I = 1610 (54)    -0.00 esd
      delta 0.30  off_data  share 0.031  I = 1642 (81)    +0.39 esd
      delta 0.50  off_data  share 0.002  I = 1677 (230)   +0.28 esd
    tail fluorite      I = 1612 (5.8)
      delta 0.05  off_data  share 0.562  I = 682 (39)     -23.86 esd
      delta 0.15  off_data  share 0.177  I = 290 (11)     -116.49 esd
      delta 0.30  off_data  share 0.031  I = 57 (3.7)     -420.46 esd
      delta 0.50  off_data  share 0.002  I = 6.9 (12)     -132.77 esd
    untailed fluorite  I = 1612 (5.7)
      delta 0.05  on                     I = 1491 (65)    -1.85 esd
      delta 0.15  on                     I = 40 (3.1)     -501.80 esd
      delta 0.30  off_data               I = 8.3 (13)     -123.01 esd
      delta 0.50  off_data               I = 1.2 (8.7)    -184.46 esd
    noridge fluorite   I = 1612 (5.8)
      delta 0.05  off_data  share 0.562  I = 1687 (100)   +0.72 esd
      delta 0.15  off_data  share 0.177  I = 1313 (300)   -1.00 esd
      delta 0.30  off_data  share 0.031  I = 1297 (300)   -1.06 esd
      delta 0.50  off_data  share 0.002  I = 1155 (370)   -1.22 esd

So the tail does not cause the bias: a tailed line whose phase keeps its
strongest line on the data is recovered within 0.73 esd even with 56 % of its
tail on the data, and the fluorite line is as wrong with no tail at all.  But
where it bites, a tail-reached line has a data column the ridge overrides:
the tailed fluorite line with the ridge off stays within 1.22 esd.  What biases it is losing its phase's strongest line from the
data, which narrows the ridge's width (the phase's largest on-data
intensity); and at delta 0.15 untailed a line the compile still flags on
the data lands at 40 (3.1) against 1612, a cause not traced here.  ``on_data``
stays the drawn-position test the margin lines take.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from draw import draw, truth  # noqa: E402

import rietx as rx  # noqa: E402
from rietx.refine import _extract_reflections  # noqa: E402

ARM = sys.argv[1] if len(sys.argv) > 1 else "tail"
M = 0.0 if ARM == "untailed" else -0.6
if ARM == "noridge":
    from rietx.model import forward
    forward.PAWLEY_OFF_DATA_LAMBDA = 0.0
LO, HI = 30.0, 60.0


def tailed(s, ins):
    if not M:
        return s, ins
    ins.peak_equations = [rx.PeakEquation(
        target="tail_extent", expression="m0",
        coefficients={"m0": rx.Parameter(value=M)})]
    return s, ins


def fit(data, hi):
    s, ins = tailed(*truth())
    ref = rx.Refinement(s, ins, history=False)
    res = ref.fit(data, mode="pawley", plan="pawley_default",
                  two_theta_limits=(LO, hi), telemetry=False)
    rows = {}
    for st in _extract_reflections(ref._model):
        for hkl, i, e in zip(st.hkl, st.intensity, st.stderr or [], strict=False):
            rows[(st.phase_index, tuple(hkl))] = (i, e)
    off = {}
    for ip, cp in enumerate(ref._model.phases):
        for k, h in enumerate(cp.reflections.hkl.tolist()):
            off[(ip, tuple(h))] = (bool(cp.off_data[k]), float(cp.tt_primary[k]))
    return res, rows, off


def area_on_data(pos, hi):
    """The share of a bare kernel's area below ``hi`` for a line at ``pos``
    (the tail alone; the pseudo-Voigt's own flank adds to it)."""
    if not M:
        return 0.0
    kappa = -np.log(0.001) / abs(M)
    d = pos - hi
    return max(np.exp(-kappa * d) - 0.001, 0.0) / 0.999


data, _ = draw((lambda x: M + 0 * x) if M else None, seed=11, lo=LO, hi=HI)
res, full, off_full = fit(data, HI)
print(*sys.argv[1:], "whole range", res.status, round(res.statistics.rwp, 4), flush=True)
# the strongest line between 40 and 56 with nothing else within 0.7° below it
lines = sorted((p, key) for key, (o, p) in off_full.items() if 40 < p < 56 and not o)
best = max(
    (key for p, key in lines
     if not any(0 < p - q < 0.7 for q, k2 in lines if k2 != key)),
    key=lambda k: full.get(k, (0, 0))[0])
PINNED = {"fluorite": (2, (2, 2, 0)), "corundum": (0, (2, -1, 3))}
if len(sys.argv) > 2:
    best = PINNED[sys.argv[2]]
pos = off_full[best][1]
i0, e0 = full[best]
print(f"line {best} at {pos:.3f}: I = {i0:.4g} ({e0:.2g}) on the whole range")
for delta in (0.05, 0.15, 0.3, 0.5):
    hi = pos - delta
    cut = data.model_copy(update={})
    res_c, rows_c, off_c = fit(cut, hi)
    o = off_c[best][0]
    i1, e1 = rows_c.get(best, (np.nan, np.nan))
    print(f"delta {delta:.2f}: off_data={o} kernel share on data "
          f"{area_on_data(pos, hi):.3f}  I = {i1:.4g} ({e1:.2g})  "
          f"shift {(i1 - i0) / e1:+.2f} esd  [{res_c.status}, "
          f"Rwp {res_c.statistics.rwp:.4f}]", flush=True)
