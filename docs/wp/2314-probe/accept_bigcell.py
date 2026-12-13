"""WP-2314 acceptance driver: the ``bigcell-structural`` fit, every Jacobian timed.

A measurement scaffold, not package code.

    RIETX_TELEMETRY=0 .venv/bin/python docs/wp/2314-probe/accept_bigcell.py \
        SRCROOT CASEROOT OUT.json [REPS]

SRCROOT  a ``git archive`` snapshot holding the arm's ``src/``
CASEROOT the tree whose ``examples/bench_refinement.py`` and ``tests/`` define
         the case.  Pass the current tree for every arm, so that every arm fits
         one case: main before angle 1 (94804b716) has no ``bigcell-structural``
         case of its own.  The printed data digest shows the arms agree.

Each Jacobian is timed once inside the fit.  The first Jacobian of each new
column count is evaluated REPS more times at the same θ.  That is the first of
each stage only where stages differ in width: a later stage with an earlier
one's column count (the closing stage, say) gets no repeats.  Each set is
evaluated at that one θ, and the best of the REPS + 1 is the fixed-state cost of one
evaluation.  The repeats must return the same matrix bit for bit (asserted),
and the fit continues from the first.  The fit's wall time includes the
repeats; subtract them before quoting it.  Readings: the WP-2314 file's
handover entry of 2026-12-13.
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

src_root, case_root, out = (Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(),
                            sys.argv[3])
reps = int(sys.argv[4]) if len(sys.argv) > 4 else 4
os.environ["RIETX_TELEMETRY"] = "0"
sys.path.insert(0, str(case_root / "examples"))
sys.path.insert(0, str(case_root / "tests"))
sys.path.insert(0, str(src_root / "src"))
import importlib.util  # noqa: E402

import numpy as np  # noqa: E402

import rietx  # noqa: E402

assert Path(rietx.__file__).is_relative_to(src_root), rietx.__file__
from rietx.model import compiled  # noqa: E402
from rietx.optimize import least_squares as LS  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "bench_acc", case_root / "examples" / "bench_refinement.py")
bench = importlib.util.module_from_spec(spec)
sys.modules["bench_acc"] = bench
spec.loader.exec_module(bench)

rows = []          # (ncols, wall, cpu, hash) per Jacobian in the fit
fixed = {}         # ncols -> best-of wall at the stage's first theta
real_make = LS._make_jacobian


def make(*a, **k):
    inner = real_make(*a, **k)

    def jacobian(theta):
        t0, c0 = time.perf_counter(), time.process_time()
        J = inner(theta)
        wall, cpu = time.perf_counter() - t0, time.process_time() - c0
        h = hashlib.sha256(np.ascontiguousarray(J).tobytes()).hexdigest()[:16]
        n = int(J.shape[1])
        rows.append((n, wall, cpu, h))
        if n not in fixed:
            best = [wall]
            for _ in range(reps):
                t0 = time.perf_counter()
                J2 = inner(theta)
                best.append(time.perf_counter() - t0)
                same = hashlib.sha256(np.ascontiguousarray(J2).tobytes()).hexdigest()[:16] == h
                assert same, "a repeated Jacobian differs"
            fixed[n] = best
        return J
    return jacobian


LS._make_jacobian = make
setup = bench._bigcell_structural()
data_hash = hashlib.sha256(np.asarray(setup.data.intensity).tobytes()).hexdigest()[:16]
ref = rietx.Refinement(setup.structure.model_copy(deep=True),
                       setup.instrument.model_copy(deep=True), history=False)
ties = setup.prepare(ref)
t0 = time.perf_counter()
res = ref.fit(setup.data, plan=setup.plan, mode=setup.mode,
              two_theta_limits=setup.limits)
wall = time.perf_counter() - t0
jac_total = sum(r[1] for r in rows)
print(f"src {src_root.name}  rietx {rietx.__file__}")
print(f"compiled enabled {compiled.enabled()}  unavailable {compiled.unavailable()}  "
      f"data {data_hash}  ties {ties}")
print(f"fit wall (incl. repeats) {wall:.2f} s  jacobians {len(rows)}  "
      f"jac time in fit {jac_total:.2f} s  rwp {res.statistics.rwp!r}")
for n in sorted(fixed):
    in_fit = [r[1] for r in rows if r[0] == n]
    print(f"  cols {n:4d}  fixed-state best {min(fixed[n]) * 1e3:8.1f} ms  "
          f"worst {max(fixed[n]) * 1e3:8.1f} ms  | in fit: {len(in_fit)} evals, "
          f"min {min(in_fit) * 1e3:.1f} ms  median {float(np.median(in_fit)) * 1e3:.1f} ms")
Path(out).write_text(json.dumps({
    "src": src_root.name, "rows": rows, "fixed": fixed, "wall": wall,
    "rwp": res.statistics.rwp, "data": data_hash,
    "params": {p.path: [p.value, p.stderr] for p in res.parameters}}), encoding="utf-8")
