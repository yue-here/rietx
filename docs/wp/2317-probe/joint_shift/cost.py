"""What one reading of each test costs beside the Jacobian product it reads.

usage: python cost.py
"""
from __future__ import annotations

import timeit

import numpy as np

import rietx.optimize.lm as lm

rng = np.random.default_rng(0)
print("   p   A = J'J  undamped solve  one parameter  joint shift  predicted fall   (ms, best of 7)")
for p in (3, 18, 40, 117, 400):
    J = rng.normal(size=(7000, p)) @ (np.eye(p) + 0.3 * rng.normal(size=(p, p)))
    r = rng.normal(size=7000)
    A, b = lm._normal_equations(J, r)
    x, inf = np.zeros(p), np.full(p, np.inf)
    s = float(r @ r)

    def solve(A=A, b=b, x=x, inf=inf):
        return lm._trial_step(A, b, 0.0, x, -inf, inf, [], n_rows=7000, scale=None, check=None)

    step = solve()[0]

    def ms(f):
        n = max(1, int(0.02 / max(timeit.timeit(f, number=1), 1e-7)))
        return 1e3 * min(timeit.repeat(f, number=n, repeat=7)) / n

    print(f"{p:4d} {ms(lambda J=J, r=r: lm._normal_equations(J, r)):9.3f} {ms(solve):15.3f} "
          f"{ms(lambda A=A, step=step, s=s, p=p: lm._max_shift_over_esd(A, step, s, n_dof=7000 - p)):14.3f} "
          f"{ms(lambda A=A, step=step: np.sqrt(step @ (A @ step))):12.4f} "
          f"{ms(lambda A=A, b=b, step=step: lm._predicted_fall(A, b, step)):15.4f}")
