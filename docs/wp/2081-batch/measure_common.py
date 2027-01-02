"""The series milestone's third acceptance row: a common parameter gives honest esds.

Run from the repository root; 150 replicates split over processes:

    python docs/wp/2081-batch/measure_common.py FIRST LAST OUT.jsonl
    python docs/wp/2081-batch/measure_common.py --report OUT.jsonl ...

Each replicate is ``tests/test_sequential.py``'s seven-pattern LaB6 ramp (true
zero shift 0.008 deg, W 2.5e-4) with its own Poisson noise, seeds 1000 r + k.
Three arms, all under ``mccusker_default``:

- ``joint``: ``refine_joint``, the zero shift and U, V, W, X, Y declared shared,
  the cell declared per pattern.
- ``free``: ``refine_sequential``, every parameter refined on every pattern.
- ``held``: the zero shift and profile held at pattern 0's ``free`` values, the
  arm issue #1556 measured at 2.30 to 2.43.  No part of the row.

Read before any number was seen (2026-12-31): the pull is (fit - truth) / esd.
Per pattern, |sd(joint pull) - 1| is compared with |sd(free pull) - 1| on the
same noise.  "The common zero shift is within 2 esd of the truth" is read three
ways and all are printed: the mean over the replicates in units of one fit's esd,
the share of replicates inside 2 esd, and the ramp ``tests/test_sequential.py``
itself uses (seeds 11 to 17, replicate -1).
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("RIETX_TELEMETRY", "0")
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
from tests.test_sequential import A0, RAMP, TRUE_ZERO, _simulate, _start_models  # noqa: E402

N = 7
TRUTH = [A0 * (1.0 + RAMP * k) for k in range(N)]
SETUP = ["instrument.zero_shift", *(f"instrument.profile.{t}" for t in "uvwxy")]
PLAN = "mccusker_default"


def of(result, path):
    p = {q.path: q for q in result.parameters}.get(path)
    return [p.value, p.stderr] if p is not None else None


def replicate(r: int) -> dict:
    seeds = [11 + k for k in range(N)] if r < 0 else [1000 * (r + 1) + k for k in range(N)]
    patterns = [_simulate(a, seed=s) for a, s in zip(TRUTH, seeds)]
    structure, instrument = _start_models()
    t0 = time.time()
    joint = rx.refine_joint(patterns, structure,
                            [instrument.model_copy(deep=True) for _ in patterns], plan=PLAN,
                            declare=rx.Declaration(per_pattern=["phases.*.cell.*"], shared=SETUP))
    t1 = time.time()
    free = rx.SequentialRefinement(structure, instrument)
    free.fit(patterns, plan=PLAN)
    t2 = time.time()
    held = rx.SequentialRefinement(structure, free.fitted_instruments[0])
    held.fit(patterns, plan=PLAN, declare=rx.Declaration(held=SETUP))
    rec = {"r": r, "status": [joint.status, *(x.status for x in free.results_)],
           "seconds": [round(t1 - t0, 2), round(t2 - t1, 2)],
           "shared": {p: of(joint, p) for p in SETUP},
           "joint": [of(joint, f"pattern.{k}.phases.0.cell.a") for k in range(N)],
           "free": [of(x, "phases.0.cell.a") for x in free.results_],
           "held": [of(x, "phases.0.cell.a") for x in held.results_],
           "free_zero": [of(x, SETUP[0]) for x in free.results_]}
    if r < 0:
        rec["joint_paths"] = [p.path for p in joint.parameters]
    return rec


def report(files) -> None:
    recs = [json.loads(line) for f in files
            for line in Path(f).read_text(encoding="utf-8").splitlines()]
    base = [r for r in recs if r["r"] < 0]
    recs = [r for r in recs if r["r"] >= 0]
    print(f"{len(recs)} replicates; not converged: "
          f"{sum(set(r['status']) != {'converged'} for r in recs)}; "
          f"median seconds joint, series {np.median([r['seconds'] for r in recs], axis=0)}")
    for r in base:
        v, e = r["shared"][SETUP[0]]
        print(f"test ramp: common zero {v:.7f} esd {e:.2e}, {(v - TRUE_ZERO) / e:+.2f} esd "
              "from the truth")
    z = np.array([r["shared"][SETUP[0]] for r in recs], float)
    pull = (z[:, 0] - TRUE_ZERO) / z[:, 1]
    print(f"common zero shift: mean {z[:, 0].mean():.7f}, one fit's esd {z[:, 1].mean():.2e}, "
          f"mean pull {pull.mean():+.3f} +- {pull.std(ddof=1) / len(pull) ** .5:.3f}, "
          f"sd {pull.std(ddof=1):.3f}, within 2 esd {np.mean(np.abs(pull) < 2):.3f}")
    sds = {}
    for arm in ("joint", "free", "held"):
        v = np.array([r[arm] for r in recs], float)
        p = (v[:, :, 0] - TRUTH) / v[:, :, 1]
        sds[arm] = p.std(axis=0, ddof=1)
        print(f"{arm:6s} cell pull sd by pattern " + " ".join(f"{s:.3f}" for s in sds[arm])
              + f"  pooled {np.sqrt(np.mean(p.var(axis=0, ddof=1))):.3f}"
              + f"  mean esd {1e6 * v[:, :, 1].mean() / A0:.2f} ppm, rms error "
              f"{1e6 * np.sqrt(np.mean((v[:, :, 0] - TRUTH) ** 2)) / A0:.2f} ppm")
    print("joint no further from 1 than free:",
          list(np.abs(sds["joint"] - 1) <= np.abs(sds["free"] - 1)),
          f"(one sd's own error {1 / np.sqrt(2 * len(recs)):.3f})")


if __name__ == "__main__":
    if sys.argv[1] == "--report":
        report(sys.argv[2:])
    else:
        out = Path(sys.argv[3])
        for r in range(int(sys.argv[1]), int(sys.argv[2])):
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(replicate(r)) + "\n")
