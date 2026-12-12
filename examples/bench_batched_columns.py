"""WP-1945: a Jacobian's peak-chain columns per column against in one pass per phase.

Run from the repository root::

    .venv/bin/python examples/bench_batched_columns.py "$PWD" trigger 10

Arguments: the repository root, a case key from ``bench_refinement.CASES``
(``trigger``, ``cpd-1a``, ``nac``, ``bigcell-structural``, ...) and EVERY
(default 10).  ``REPO/src`` goes first on the path, so a ``git archive``
snapshot runs its own tree.  The case's fit runs as the bench runs it.  At every EVERY-th
Jacobian the same Jacobian is built twice more as two arms, interleaved
three times, best of three each:

* **A, per column**: ``least_squares._COLUMN_BATCH_MIN`` set past any column
  count, so every lone peak-chain column decodes θ + h·e_c and calls
  ``phase_peaks`` on its own, as before WP-1945.
* **B, batched**: the shipped path.  The width, position-shift and cell
  columns share one decode, and a ``phase_peaks`` call per phase (the
  cell columns their own).

Each arm's Jacobian is compared byte for byte with the other's, and with the
one the fit itself used.  The times are of ``_chained_columns`` alone, the
function both arms run every peak-chain column through, scatter included
since both arms scatter once per column.  The fit's own wall clock is
printed beside them for the share.

**Reported, never gated.**  Wall clock is a property of one machine on one
day; what is asserted is the bytes.
"""
from __future__ import annotations

import os
import sys
import time

repo, case = sys.argv[1], sys.argv[2]
every = int(sys.argv[3]) if len(sys.argv) > 3 else 10
sys.path.insert(0, os.path.join(repo, "src"))
sys.path.insert(0, os.path.join(repo, "examples"))
sys.path.insert(0, os.path.join(repo, "tests"))
os.environ.setdefault("RIETX_TELEMETRY", "0")

import bench_refinement as br  # noqa: E402
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
import rietx.optimize.least_squares as lsq  # noqa: E402

assert rx.__file__.startswith(os.path.abspath(repo)), rx.__file__

setup = {c.key: c for c in br.CASES}[case].build()
real_make = lsq._make_jacobian
real_chain = lsq._chained_columns
clock = {"chain": 0.0}
record = {"A": 0.0, "B": 0.0, "sampled": 0, "calls": 0, "columns": 0,
          "batched": 0, "differ": 0}


def timed_chain(*args, **kwargs):
    t0 = time.perf_counter()
    try:
        return real_chain(*args, **kwargs)
    finally:
        clock["chain"] += time.perf_counter() - t0


def counted_batch(real):
    def inner(*args, **kwargs):
        record["batched"] += len(args[5])
        return real(*args, **kwargs)
    return inner


def arm(jac, theta, minimum):
    lsq._COLUMN_BATCH_MIN = minimum
    clock["chain"] = 0.0
    try:
        out = jac(theta)
    finally:
        lsq._COLUMN_BATCH_MIN = 2
    return out, clock["chain"]


def make_jacobian(model, table):
    jac = real_make(model, table)

    def wrapped(theta):
        record["calls"] += 1
        out = jac(theta)
        if record["calls"] % every:
            return out
        record["sampled"] += 1
        best = {"A": np.inf, "B": np.inf}
        differs = False
        for _ in range(3):
            for name, minimum in (("A", 10 ** 9), ("B", 2)):
                J, t = arm(jac, theta, minimum)
                best[name] = min(best[name], t)
                differs = differs or J.tobytes() != out.tobytes()
        # one count per sampled Jacobian, whichever arm or repeat differed
        record["differ"] += differs
        record["A"] += best["A"]
        record["B"] += best["B"]
        return out
    return wrapped


lsq._make_jacobian = make_jacobian
lsq._chained_columns = timed_chain
lsq._batched_chain_columns = counted_batch(lsq._batched_chain_columns)
ref = rx.Refinement(setup.structure.model_copy(deep=True),
                    setup.instrument.model_copy(deep=True), history=False)
t0 = time.perf_counter()
ref.fit(setup.data, plan=setup.plan, mode=setup.mode,
        two_theta_limits=setup.limits)
wall = time.perf_counter() - t0
a, b = record["A"], record["B"]
print(f"{case}: fit {wall:.2f} s with the arms inside; "
      f"{record['sampled']} of {record['calls']} Jacobians sampled; "
      f"{record['batched']} columns through the batch (all arms)")
print(f"{case}: peak-chain columns A {a:.4f} s -> B {b:.4f} s, "
      f"ratio {a / b if b else float('nan'):.2f}x; "
      f"Jacobians differing from the fit's: {record['differ']}")
