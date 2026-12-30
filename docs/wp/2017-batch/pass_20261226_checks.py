"""WP-2017, 2026-12-26: two checks behind the pass's evidence lines.

``overlap``: cpd-1a in Pawley mode at ``PAWLEY_OVERLAP_FWHM_FRAC`` 0.5 and 1.0, and at 0.5 with a
closing stage and with windows of 1e-3.  At 1.0 the last stage is solved again on fresh windows.
``diagnose``: the seconds ``rx.diagnose`` takes with its baseline stiffness chosen and given.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_checks.py      # under a minute
"""

from __future__ import annotations

import os
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2])]
os.environ.update(RIETX_TELEMETRY="0", RIETX_COMPILED_THREADS="1", OPENBLAS_NUM_THREADS="1")


def main() -> None:
    import rietx as rx
    from rietx.model import forward
    from rietx.strategy.staged import PLAN_PRESETS
    from tests import test_window_domain as w

    warnings.simplefilter("ignore")
    lines = ["# WP-2017, 2026-12-26: two checks", "", "Written by `pass_20261226_checks.py`.", "",
             "| cpd-1a, Pawley | Groups | Last stages (evaluations, regrouped) | corundum a, A "
             "| c, A |", "|---|---|---|---|---|"]
    shipped = forward.PAWLEY_OVERLAP_FWHM_FRAC, forward.WINDOW_AREA_TOL
    for name, frac, closing, area in (("0.5, shipped", 0.5, None, shipped[1]),
                                      ("1.0", 1.0, None, shipped[1]),
                                      ("0.5, closing stage", 0.5, 1e-3, shipped[1]),
                                      ("0.5, 1e-3 windows", 0.5, None, 1e-3)):
        forward.PAWLEY_OVERLAP_FWHM_FRAC, forward.WINDOW_AREA_TOL = frac, area
        data, st, ins, _, kw = w._protocol("cpd1a")
        plan = PLAN_PRESETS["mccusker_default"]()
        if closing:
            plan.closing_window_tol = closing
        res = rx.Refinement(st, ins, history=False).fit(
            data, plan=plan, mode="pawley", **{k: v for k, v in kw.items() if k != "mode"})
        row = {p.path: p.value for p in res.parameters}
        ran = ", ".join(f"{s.name} {s.n_iterations} {s.pawley_regrouped}" for s in res.stages[-2:])
        lines.append(f"| {name} | {len(res.overlap_groups)} | {ran} | "
                     f"{row['phases.0.cell.a']:.5f} | {row['phases.0.cell.c']:.5f} |")
    forward.PAWLEY_OVERLAP_FWHM_FRAC, forward.WINDOW_AREA_TOL = shipped
    lines += ["", "| diagnose() | Stiffness chosen, s | given, s | Other fields differ |",
              "|---|---|---|---|"]
    for family in ("lab6", "fap", "nac"):
        data, _, _, _, _ = w._protocol(family)
        best, seen = [], []
        for kw in ({}, {"baseline_lambda": 1e7}):
            took = []
            for _ in range(3):
                t = time.perf_counter()
                got = rx.diagnose(data, **kw)
                took.append(time.perf_counter() - t)
            best.append(min(took))
            seen.append(got.model_dump(mode="json"))
        differ = sorted(k for k in seen[0] if seen[0][k] != seen[1].get(k))
        lines.append(f"| {family} | {best[0]:.3f} | {best[1]:.3f} | {', '.join(differ)} |")
    print("\n".join(lines))
    (HERE / "pass_20261226_checks_summary.md").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    main()
