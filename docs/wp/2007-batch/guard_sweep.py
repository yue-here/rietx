"""Does an indexing engine's answer move when one of its guards does (WP-2007, 2026-12-23)?

    .venv/bin/python docs/wp/2007-batch/guard_sweep.py [dichotomy|trial_error|svd]

Each engine searches one crystal system per list, alone, over synthetic lists of a known
cell: 30 lines, 0.005° of noise, about 12 % of the lines lost, four lattices a system.
Every variant changes one module constant in a fresh process and searches the same lists.
A line prints how many lists changed at all, how many first cells changed, and where the
rank of the true cell changed. README.md § The guard sweep holds the run's counts.

The unit has 120 s of wall clock, so an orthorhombic list may be cut, and its tail then
moves with the machine's load. Read "complete" in the base line before reading a variant.
A constant bound as a default argument (`svd.MAX_ITERATIONS`) cannot be changed this way.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "RIETX_KERNEL_THREADS"):
    os.environ.setdefault(_v, "1")
os.environ.setdefault("RIETX_TELEMETRY", "0")

import numpy as np  # noqa: E402  (after the thread counts)

LAM = 1.5405929
SG = {"cubic": ["P m -3 m", "I m -3 m", "F m -3 m"], "tetragonal": ["P 4/m m m", "I 4/m m m"],
      "hexagonal": ["P 6/m m m"], "trigonal": ["R -3 m:H"],
      "orthorhombic": ["P m m m", "C m m m", "I m m m"]}
HIGH = ["cubic", "tetragonal", "hexagonal", "trigonal"]
COS20 = float(np.cos(np.radians(20.0)))
#: engine → (systems, [(module.CONSTANT, value), …])
SWEEPS = {
    "dichotomy": (HIGH + ["orthorhombic"], [
        ("dichotomy.DEDUP_EVERY", 200), ("dichotomy.DEDUP_EVERY", 10**9),
        ("dichotomy.MAX_DEPTH", 40), ("dichotomy.MAX_DEPTH", 200),
        ("dichotomy.MAX_ANGLE_COSINE", COS20),
        ("dichotomy.MAX_ASSIGN_PASSES", 3), ("dichotomy.MAX_ASSIGN_PASSES", 8),
        ("dichotomy.ANNEAL_FACTOR", 3.0), ("dichotomy.ANNEAL_FACTOR", 6.0),
        ("dichotomy._SAME_BOX_RTOL", 1e-4), ("dichotomy._SAME_BOX_RTOL", 3e-3),
        ("engines.DEDUP_VOLUME_RTOL", 0.005), ("engines.DEDUP_VOLUME_RTOL", 0.05)]),
    "trial_error": (HIGH, [
        ("engines.SAME_SOLUTION_RTOL", 3e-4), ("engines.SAME_SOLUTION_RTOL", 3e-3),
        ("engines.DEDUP_VOLUME_RTOL", 0.05), ("trial_error.MAX_ASSIGN_PER_BASE", 8_000_000)]),
    "svd": (HIGH + ["orthorhombic"], [
        ("svd.KAPPA_PROBES", 12), ("svd.KAPPA_PROBES", 96),
        ("svd.KAPPA_VOLUME", 250.0), ("svd.KAPPA_VOLUME", 1000.0),
        ("svd.MAX_BOX_INDEX", 25), ("svd.MAX_BOX_INDEX", 80), ("svd.TRIM_RETRY", 2),
        ("svd.ZERO_ERROR_LIMIT_DEG", 0.05), ("svd.ZERO_ERROR_LIMIT_DEG", 0.2)]),
}


def case(system: str, seed: int, n: int = 30, noise: float = 0.005):
    """``(peaks, cell, centring)``: one noisy, incomplete list of a known cell."""
    from rietx.crystallography.symmetry import generate_reflections
    from rietx.schemas.indexing import PeakList

    rng = np.random.default_rng([seed, len(system)])
    sg = SG[system][seed % len(SG[system])]
    a, b, c = np.exp(rng.uniform(np.log(4.0), np.log(13.0), 3))
    cell = {"cubic": (a, a, a, 90.0, 90.0, 90.0), "tetragonal": (a, a, c, 90.0, 90.0, 90.0),
            "orthorhombic": (*sorted((a, b, c)), 90.0, 90.0, 90.0),
            }.get(system, (a, a, c, 90.0, 90.0, 120.0))
    for tt_max in np.arange(20.0, 150.0, 5.0):
        d = np.unique(np.round(generate_reflections(sg, cell, LAM, tt_max).d, 5))
        if len(d) >= n:
            break
    tt = np.sort(np.degrees(2.0 * np.arcsin(LAM / (2.0 * d))))[:n]
    keep = [0]
    for i in range(1, len(tt)):
        if tt[i] - tt[keep[-1]] > 0.06:
            keep.append(i)
    tt = tt[keep]
    seen = rng.uniform(size=len(tt)) > 0.12
    seen[:2] = True
    tt = np.sort(tt[seen] + rng.normal(0.0, noise, int(seen.sum())))
    return PeakList.from_positions(tt, LAM, two_theta_esd=noise), cell, sg.split()[0]


def answer(job) -> dict:
    engine, system, seed, change = job
    from rietx.indexing.engines import SearchSpec
    from rietx.indexing.quality import assess_peak_list
    from rietx.indexing.reduce import reduce_cell

    if change:
        module, name = change[0].rsplit(".", 1)
        target = importlib.import_module("rietx.indexing." + module)
        if not hasattr(target, name):
            raise AttributeError(change[0])
        setattr(target, name, change[1])
    peaks, cell, centring = case(system, seed)
    search = getattr(importlib.import_module("rietx.indexing." + engine), "search_" + engine)
    spec = SearchSpec(systems=(system,), budget_seconds=120, shift_allowance_deg=1e-9)
    start = time.process_time()
    got = search(peaks, spec=spec, quality=assess_peak_list(peaks),
                 **({"probe": False} if engine == "trial_error" else {}))
    want = reduce_cell(cell, centring).cell
    rank = next((i for i, c in enumerate(got.candidates, 1)
                 if np.allclose(reduce_cell(c.cell, c.centring).cell, want, rtol=3e-3, atol=0)),
                None)
    return {"list": f"{system} {seed}", "rank": rank, "cpu": round(time.process_time() - start, 1),
            "complete": bool(got.search_complete.get(system)),
            "cells": [[c.centring, *map(float, c.cell)] for c in got.candidates]}


def same(a: list, b: list) -> bool:
    return len(a) == len(b) and all(
        x[0] == y[0] and np.allclose(x[1:], y[1:], rtol=1e-9, atol=1e-9) for x, y in zip(a, b))


def main(engine: str = "dichotomy", workers: int = 9) -> None:
    systems, changes = SWEEPS[engine]
    lists = [(s, k) for s in systems for k in range(4)]
    jobs = [(engine, s, k, change) for change in (None, *changes) for s, k in lists]
    # one job a process, so a changed constant cannot reach the next job
    with ProcessPoolExecutor(workers, max_tasks_per_child=1) as pool:
        rows = list(pool.map(answer, jobs))
    n = len(lists)
    base = rows[:n]
    print(engine, "base", [(b["list"], b["rank"], "complete" if b["complete"] else "cut") for b in base])
    for i, change in enumerate(changes, 1):
        now = rows[n * i:n * (i + 1)]
        moved = [(b, v) for b, v in zip(base, now) if not same(b["cells"], v["cells"])]
        print(*change, "| lists moved", len(moved), "of", n,
              "| of which finished", sum(b["complete"] and v["complete"] for b, v in moved),
              "| first cell moved", sum(not same(b["cells"][:1], v["cells"][:1]) for b, v in moved),
              "| truth's rank moved", [(b["list"], b["rank"], v["rank"]) for b, v in moved
                                       if b["rank"] != v["rank"]])
    out = Path(os.environ.get("GUARD_SWEEP_OUT", "")) if "GUARD_SWEEP_OUT" in os.environ else None
    if out:
        out.write_text(json.dumps(rows), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:2])
