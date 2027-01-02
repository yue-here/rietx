"""The series milestone's first acceptance row: a series equals its patterns fitted alone.

Run from the repository root, one ramp and one plan per process:

    python docs/wp/2081-batch/measure_rule3.py lab6|cucr2o4 PLAN OUT.json

``OUT.json`` holds every refined value of every fit; ``--report OUT.json ...``
prints the comparison.  Fixed before any number was read (2026-12-31):

- **chain**: the forward series from the caller's models.
- **cold**: each pattern fitted alone from the caller's models, as rule 3 names it.
- **moved**: each pattern fitted alone from the caller's models with every
  refined start value moved by a seeded random amount (cell within 2e-4 of
  itself, scales and nonzero widths within a factor e^0.3, zero shift within
  0.002 deg).  Three draws.  Draw 1 beside ``cold`` is the pair the row's bar
  is read from, |moved_1 - cold|: two fits of one pattern that share data and
  model and nothing of the path to the answer.  Draws 2 and 3 say how lucky
  that one pair is.  A start moved in its last digit is not used: it repeats
  one path and measures rounding alone.
- The row is judged per pattern and per refined parameter, as |chain - cold|
  against the bar, then again against the widest pair of the four cold fits.

Plans: ``default`` is ``mccusker_default``; ``preset`` is ``series_sample_refine``
with the instrument held at the .prm (CuCr2O4) or at the default's fit of
pattern 0 (LaB6).  No Rwp is used.

Added after the first run, to say where a gap comes from: ``default_tight`` and
``preset_tight`` end each fit as ``examples/guides/path.py`` does, with the
closing stage and the solver's own stop in place of the stop at a shift of 0.1
esd (``PlanSpec.shift_over_esd_tol``).  They are no part of the row.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("RIETX_TELEMETRY", "0")
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]

import measure_real_ramp as mrr  # noqa: E402
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402

PLANS = {"default": "mccusker_default", "preset": "series_sample_refine"}


def plan_of(name: str):
    if not name.endswith("_tight"):
        return PLANS[name]
    from rietx.schemas.plan import CLOSING_WINDOW_TOL
    plan = getattr(rx.RefinementPlan, PLANS[name.removesuffix("_tight")])()
    plan.closing_window_tol = CLOSING_WINDOW_TOL
    plan.shift_over_esd_tol = None
    return plan


DRAWS = (1, 2, 3)


def series_of(ramp: str, plan: str):
    if ramp == "cucr2o4":
        paths = sorted(mrr.DATA.glob("OH_*.fxye"))
        structure, instrument = mrr.models()
        instrument.geometry.kind = "debye_scherrer"  # 11-BM's; a .prm states none
        if plan.startswith("default"):  # a .prm loads fixed since WP-2341
            ref = rx.Refinement(structure, instrument)
            ref.set_vary(list(mrr.SETUP), None)
            instrument = ref.instrument
        return ([rx.read_pattern(p) for p in paths],
                [mrr.temperature(p) for p in paths], structure, instrument)
    from tests.test_sequential import A0, RAMP, TEMPERATURES, _simulate, _start_models
    patterns = [_simulate(A0 * (1.0 + RAMP * k), seed=11 + k)
                for k in range(len(TEMPERATURES))]
    structure, instrument = _start_models()
    if plan.startswith("preset"):
        ref = rx.Refinement(structure, instrument)
        ref.fit(patterns[0], plan="mccusker_default")
        instrument = ref.instrument
    return patterns, list(TEMPERATURES), structure, instrument


def values(result) -> dict:
    return {p.path: [p.value, p.stderr] for p in result.parameters}


def moved(ref, refined: list[str], rng) -> None:
    rows = {r.path: r for r in ref.parameters()}
    new = {}
    for path in refined:
        row = rows.get(path)
        if row is None or not row.refinable:
            continue
        v = row.value
        if ".cell." in path:
            v *= 1.0 + rng.uniform(-2e-4, 2e-4)
        elif path == "instrument.zero_shift":
            v += rng.uniform(-2e-3, 2e-3)
        elif v != 0.0 and ".background." not in path:
            v *= float(np.exp(rng.uniform(-0.3, 0.3)))
        if v != row.value:
            new[path] = float(v)
    ref.set_values(new)


def measure(ramp: str, plan: str, out: Path) -> None:
    t0 = time.time()
    patterns, x, structure, instrument = series_of(ramp, plan)
    runner = rx.SequentialRefinement(structure, instrument)
    series = runner.fit(patterns, x=x, plan=plan_of(plan))
    rec = {"ramp": ramp, "plan": plan, "rietx": rx.__version__, "x": x,
           "platform": sys.platform, "rungs": [e.rung for e in series.entries],
           "chain": [values(r) for r in runner.results_], "cold": [],
           **{f"moved_{d}": [] for d in DRAWS}, "status": []}
    print("chain", round(time.time() - t0, 1), flush=True)
    for k, data in enumerate(patterns):
        ref = rx.Refinement(structure.model_copy(deep=True),
                            instrument.model_copy(deep=True))
        fit = ref.fit(data, plan=plan_of(plan))
        rec["cold"].append(values(fit))
        status = [fit.status]
        for d in DRAWS:
            ref = rx.Refinement(structure.model_copy(deep=True),
                                instrument.model_copy(deep=True))
            moved(ref, list(rec["cold"][-1]), np.random.default_rng([d, k]))
            fit = ref.fit(data, plan=plan_of(plan))
            rec[f"moved_{d}"].append(values(fit))
            status.append(fit.status)
        rec["status"].append(status)
        rec["seconds"] = round(time.time() - t0, 1)
        out.write_text(json.dumps(rec), encoding="utf-8")
        print(k, rec["seconds"], status, flush=True)


def report(path: Path) -> None:
    rec = json.loads(path.read_text(encoding="utf-8"))
    print(f"\n== {rec['ramp']} {rec['plan']} ({rec['seconds']} s, {rec['platform']}, "
          f"{rec['rietx']}); rungs {sorted(set(rec['rungs']))}; not converged: "
          f"{[k for k, s in enumerate(rec['status']) if set(s) != {'converged'}]}")
    alone = ["cold"] + [f"moved_{d}" for d in DRAWS]
    table: dict[str, list] = {}
    for k in range(len(rec["cold"])):
        for p, (v, e) in rec["cold"][k].items():
            if p not in rec["chain"][k]:
                print("  only alone:", k, p)
                continue
            got = [rec[a][k][p][0] for a in alone if p in rec[a][k]]
            gap = abs(rec["chain"][k][p][0] - v)
            table.setdefault(p, []).append(
                (k, gap, abs(got[1] - v) if len(got) > 1 else np.nan,
                 max(got) - min(got), e or np.nan))
        for p in set(rec["chain"][k]) - set(rec["cold"][k]):
            print("  only in the chain:", k, p)
    print(f"  {'parameter':34s} {'max gap':>9s} {'esd':>8s} {'bar':>9s} {'widest':>9s}"
          f" {'>bar':>6s} {'>widest':>7s} patterns past the widest pair (gap/esd)")
    for p, rows in table.items():
        gap, bar, wide, esd = (np.array([r[i] for r in rows]) for i in (1, 2, 3, 4))
        past = [r for r in rows if r[1] > r[3]]
        print(f"  {p:34s} {gap.max():9.2e} {np.nanmax(gap / esd):8.1e} {bar.max():9.2e} "
              f"{wide.max():9.2e} {(gap > bar).sum():3d}/{len(rows):2d} {len(past):4d}/"
              f"{len(rows):2d}  "
              + ", ".join(f"{r[0]}:{r[1] / r[4]:.1e}" for r in past[:6]))


if __name__ == "__main__":
    if sys.argv[1] == "--report":
        for arg in sys.argv[2:]:
            report(Path(arg))
    else:
        measure(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
