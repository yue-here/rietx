"""Fit the d-law GSAS-II applies to beta-q and sig-q, from its own reflection list.

Usage: python laws.py <base.npz> <key.npz> <value> <column>
column 13 is beta (1/us), 6 is sigma^2 (us^2).  The key's contribution is the
difference from the baseline run, divided by the key's value, and is fitted as
c * d**k by least squares on log-log.
"""
import sys

import numpy as np

base, run, value, col = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
b = np.load(base)["refl"]
r = np.load(run)["refl"]
d = r[:, 4]
extra = (r[:, col] - b[:, col]) / value
k, logc = np.polyfit(np.log(d), np.log(extra), 1)
print(f"{run.split('/')[-1]}: extra/value = {np.exp(logc):.6f} * d**{k:.6f};"
      f" d {d.min():.3f}..{d.max():.3f}; extra/value {extra.min():.5g}..{extra.max():.5g}")
for p in (-4, -2, -1, 1, 2):
    rel = np.max(np.abs(extra - d ** p) / d ** p)
    print(f"   vs d**{p:+d}: max rel diff {rel:.2e}")
