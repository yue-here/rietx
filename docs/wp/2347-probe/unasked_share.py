"""WP-2347 probe: what share of a fit's wall time is not the solve.

Wraps the names ``rietx.refine`` looks up for the solve, the stage compile,
the guards, the result build, its geometry table and the profile intervals,
and charges each its **own** seconds (a wrapped call's time is taken out of
the wrapped call around it, so the parts are disjoint). What no wrapper
claims is printed as ``rest``. One untimed warm-up fit, then one timed fit
per case, through the bench's own ``_run_once`` on its control configuration.

    OPENBLAS_NUM_THREADS=1 .venv/bin/python docs/wp/2347-probe/unasked_share.py nac bigcell:50 bigcell:90

``bigcell:T`` is the bench's ``bigcell-structural`` case at 2θ max T. Run it
alone on an idle box (WP-2347 § The constraint).
"""
import importlib
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "examples"))
sys.path.insert(0, str(ROOT / "tests"))

import rietx as rx  # noqa: E402
import bench_refinement as bench  # noqa: E402

refine_mod = sys.modules["rietx.refine"]   # `rietx.refine` is the function
interval_mod = importlib.import_module("rietx.strategy.parameter_interval")

PARTS = ("run_least_squares", "compile_model", "check_guards", "_build_result",
         "geometry_table", "attach_stationary_intervals")
own = dict.fromkeys(PARTS, 0.0)
calls = dict.fromkeys(PARTS, 0)
stack: list[list] = []


def wrap(name):
    # the one name refine imports at the call, not at module top
    mod = (interval_mod if name == "attach_stationary_intervals"
           else refine_mod)
    inner = getattr(mod, name)

    def timed(*args, **kwargs):
        frame = [name, 0.0]
        stack.append(frame)
        t0 = time.perf_counter()
        try:
            return inner(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - t0
            stack.pop()
            own[name] += elapsed - frame[1]
            calls[name] += 1
            if stack:
                stack[-1][1] += elapsed

    setattr(mod, name, timed)


def setup_for(key):
    if key.startswith("bigcell:"):
        from test_large_cell_refinement import tie_co_sited
        setup = bench._bigcell("rietveld", float(key.split(":")[1]),
                               rx.RefinementPlan.mccusker_structural(),
                               "mccusker_structural")
        setup.prepare = tie_co_sited
        return setup
    return next(c for c in bench.CASES if c.key == key).build()


def main(keys):
    for name in PARTS:
        wrap(name)
    print(f"{'case':<14}{'fit s':>8}" + "".join(f"{p[:14]:>16}" for p in PARTS)
          + f"{'rest':>10}{'free':>6}")
    for key in keys:
        setup = setup_for(key)
        bench._run_once(setup)
        for p in PARTS:
            own[p] = 0.0
            calls[p] = 0
        run = bench._run_once(setup)
        rest = run.wall - sum(own.values())
        cells = "".join(f"{own[p]:>9.2f} ({calls[p]:>3})" for p in PARTS)
        print(f"{key:<14}{run.wall:>8.2f}{cells}{rest:>10.2f}{run.free:>6}")
        shares = "".join(f"{100 * own[p] / run.wall:>15.1f}%" for p in PARTS)
        print(f"{'':<14}{'':>8}{shares}{100 * rest / run.wall:>9.1f}%")


if __name__ == "__main__":
    main(sys.argv[1:] or ["nac", "bigcell:50", "bigcell:90"])
