"""The one real pattern of the census that stops short: PowderLine's LaB6 example.

usage: python powderline_lab6.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("RIETX_TELEMETRY", "0")
os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "tests")]

import arms  # noqa: E402

from tests.test_acceptance_powderline import _fit  # noqa: E402

for arm in arms.ARMS:
    arms.use(arm, trace=(arm == "ref"))
    result = _fit("example_LaB6")[2]
    st = result.statistics
    print(f"{arm:8s} chi2_red {st.chi2:.5f} Rwp {st.rwp:.5f} S {arms.SOLVES[-1]['s']:.2f} "
          f"evaluations {sum(s['nfev'] for s in arms.SOLVES)} "
          f"last {result.stages[-1].name} {result.stages[-1].termination} "
          f"{result.stages[-1].n_iterations}")
    print("   codes:", " ".join(sorted({d.code for d in result.diagnostics})))
    for p in result.parameters:
        if p.vary:
            print(f"   {p.path:44s} {p.value:14.6g} +- "
                  f"{'none' if p.stderr is None else format(p.stderr, '.4g')}")
