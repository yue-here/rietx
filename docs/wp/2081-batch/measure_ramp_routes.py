"""The series milestone's real-ramp row: where each documented route closes b and c.

Run from the repository root:

    python docs/wp/2081-batch/measure_ramp_routes.py OUT.json ROUTE [ROUTE ...]
    python docs/wp/2081-batch/measure_ramp_routes.py --report OUT.json ...

The ramp, models and reading of "closes" (|b - c| under 1e-4 A) are
``measure_real_ramp.py``'s: 17 CuCr2O4 + CuO patterns, APS 11-BM, 6.8 to
288.7 K, development data.  The row asks for a closure between 111 and 135 K.
The routes, each with the page that gives it (2026-12-31):

- ``held``: the instrument from the ``.prm`` held, ``series_sample_refine``
  (guides/series.md, switching/series.md, the skill's series.md).
- ``refined``: ``mccusker_default``, for a setup that may have moved (the same
  pages), with the ``.prm``'s zero shift and profile left to the plan.  A file's
  calibration loads fixed since WP-2341, so the caller sets that.
- ``refined_as_loaded``: the same with the ``.prm`` passed as it loads.  The plan
  then refines no instrument term and frees no specimen width.
- ``sharpest``: no standard, so the 288.7 K pattern, whose peaks are the
  sharpest of the ramp, calibrates under ``mccusker_default`` and is then held
  (guides/series.md § Calibrate the instrument).
- ``sharpest_axial``: the same with that section's axial-divergence stage.
- ``held_backward``, ``refined_backward``: the first two from the hot end, the
  second chain of ``direction="both"``.
- ``joint_zero``, ``joint_setup``: ``refine_joint`` with the zero shift shared,
  then with U, V, W, X, Y shared too, from the ``held`` chain's models
  (switching/series.md § One value shared by every pattern is a joint fit).  The
  shared terms are given back to the plan first: a term loaded fixed stays fixed
  under ``shared=``, and the joint fit then repeats the ``held`` chain.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("RIETX_TELEMETRY", "0")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_real_ramp as mrr  # noqa: E402

import rietx as rx  # noqa: E402

CLOSED = 1e-4
PROFILE = [f"instrument.profile.{t}" for t in "uvwxy"]
WIDTHS = ["phases.*.lor_size", "phases.*.lor_strain",
          "phases.*.gauss_size", "phases.*.gauss_strain"]


def models():
    structure, instrument = mrr.models()
    instrument.geometry.kind = "debye_scherrer"  # 11-BM's; a .prm states none
    return structure, instrument


def undecided(structure, instrument):
    """The instrument with its zero shift and profile left to the plan."""
    ref = rx.Refinement(structure, instrument)
    ref.set_vary(list(mrr.SETUP), None)
    return ref.instrument


def cells(values) -> list:
    return [[values[f"phases.0.cell.{n}"].value, values[f"phases.0.cell.{n}"].stderr]
            for n in "abc"]


def run(route: str, patterns, temps, plot: Path) -> dict:
    structure, instrument = models()
    t0 = time.time()
    note = {}
    if route.startswith("sharpest"):
        calibration = rx.Refinement(structure, undecided(structure, instrument))
        calibration.fit(patterns[-1], plan="mccusker_default")
        if route.endswith("axial"):
            calibration.run_stage(patterns[-1], rx.Stage(
                "axial", ["instrument.geometry.axial_sl", "instrument.profile.*"],
                tie_axial_ratios="auto"))
        instrument = calibration.instrument
        note = {"calibration": {p.path: [p.value, p.stderr] for p in
                                calibration.result_.parameters
                                if p.path.startswith("instrument.") and "background" not in p.path}}
    plan = "mccusker_default" if route.startswith("refined") else "series_sample_refine"
    if route in ("refined", "refined_backward"):
        instrument = undecided(structure, instrument)
    runner = rx.SequentialRefinement(structure, instrument)
    series = runner.fit(patterns, x=temps, x_label="T (K)", plan=plan,
                        direction="backward" if route.endswith("backward") else "forward")
    order = sorted(range(len(series.entries)), key=lambda i: series.entries[i].x)
    results = [runner.results_[i] for i in order]
    rows = [cells({p.path: p for p in r.parameters}) for r in results]
    status = [r.status for r in results]
    note["codes"] = [d.code for d in series.diagnostics]
    note["rungs"] = [series.entries[i].rung for i in order]
    if route.startswith("joint"):
        shared = ["instrument.zero_shift", *(PROFILE if route == "joint_setup" else [])]
        fit = rx.RefinementPlan(stages=[
            rx.Stage("scale_bkg_setup", ["phases.*.scale", "instrument.background.*", *shared]),
            rx.Stage("cell_width", ["phases.*.cell.*", *WIDTHS])])
        instruments = [undecided(s, i) for s, i in
                       zip(runner.fitted_structures, runner.fitted_instruments, strict=True)]
        joint = rx.JointRefinement(runner.fitted_structures, instruments,
                                   declare=rx.Declaration(
                                       per_pattern=["phases.*.cell.*", *WIDTHS], shared=shared))
        result = joint.fit(patterns, plan=fit)
        values = {p.path: p for p in result.parameters}
        rows = [[[values[f"pattern.{k}.phases.0.cell.{n}"].value,
                  values[f"pattern.{k}.phases.0.cell.{n}"].stderr] for n in "abc"]
                for k in range(len(patterns))]
        status = [result.status]
        note["shared"] = {p: [values[p].value, values[p].stderr] for p in shared if p in values}
        note["joint_codes"] = sorted({d.code for d in result.diagnostics})
        if not note["shared"]:
            raise SystemExit(f"{route}: nothing was shared, so this run tests no joint fit; "
                             f"codes {note['joint_codes']}")
        note["held_twins"] = [s.width_twins_held for s in result.stages]
    else:
        from rietx.viz.plots import plot_result
        for k in (5, 6):   # 111.4 and 122.7 K, either side of the closure
            plot_result(results[k], path=str(plot / f"{route}_{temps[k]:.0f}K.png"),
                        two_theta_limits=(9.5, 11.5))
    return {"route": route, "seconds": round(time.time() - t0, 1), "T": temps,
            "rows": rows, "status": status, **note}


def report(files) -> None:
    for f in files:
        for r in json.loads(Path(f).read_text(encoding="utf-8")):
            gap = [abs(b[0] - c[0]) for _, b, c in r["rows"]]
            closed = [g < CLOSED for g in gap]
            changes = [f"{r['T'][k]:.1f}-{r['T'][k + 1]:.1f} K"
                       for k in range(len(gap) - 1) if closed[k] != closed[k + 1]]
            print(f"{r['route']:17s} {r['seconds']:6.0f} s  opens/closes at {changes}  "
                  f"|b-c| at {r['T'][0]:.1f} K {gap[0]:.5f} A  status {sorted(set(r['status']))}")
            print("    1e-4 A: " + " ".join(f"{t:.0f}:{1e4 * g:.2f}" for t, g in zip(r["T"], gap)))
            for key in ("calibration", "shared", "held_twins", "joint_codes"):
                if key == "held_twins":
                    print("   ", key, sorted({p for stage in r.get(key, []) for p in stage}))
                elif key in r:
                    print("   ", key, r[key])


def main() -> None:
    if sys.argv[1] == "--report":
        return report(sys.argv[2:])
    out = Path(sys.argv[1])
    paths = sorted(mrr.DATA.glob("OH_*.fxye"))
    patterns = [rx.read_pattern(p) for p in paths]
    temps = [mrr.temperature(p) for p in paths]
    done = []
    for route in sys.argv[2:]:
        done.append(run(route, patterns, temps, out.parent))
        out.write_text(json.dumps(done), encoding="utf-8")
        print(route, done[-1]["seconds"], flush=True)


if __name__ == "__main__":
    main()
