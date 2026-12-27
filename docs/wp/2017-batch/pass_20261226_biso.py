"""WP-2017, 2026-12-26: every Biso started at half and twice ``BISO_SEED``.

``pass_20261226.py`` changes the seed in the source, and its four protocols state each Biso
themselves, so that arm never read the seed.  Here every atom of a protocol starts at 0.25, 0.5
(the seed) and 1.0 A^2, with the plan a default fit runs.  ``noise`` is 0.5 with every free
start x (1 + 1e-12).  Weighed fractions (cpd-1a) and the certified cell (SRM 660c) are beside.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_biso.py      # under a minute, one process
"""

from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE)]
os.environ.update(RIETX_TELEMETRY="0", RIETX_COMPILED_THREADS="1", OPENBLAS_NUM_THREADS="1",
                  MPLBACKEND="Agg")


def main() -> None:
    import pass_20261226 as p

    import rietx as rx
    from tests import test_window_domain as w
    from tests.test_acceptance_qpa_roundrobin import WEIGHED
    from tests.test_acceptance_srm660c import A_REFERENCE

    warnings.simplefilter("ignore")
    lines = ["# WP-2017, 2026-12-26: Biso started at half and twice its seed", "",
             "Written by `pass_20261226_biso.py`; its docstring says what an arm is.  The move is",
             "the largest of a row that is no background coefficient, in plain esd, against the",
             "start at 0.5.", "", "| Family | Start, A^2 | Move | Rwp | Evaluations "
             "| Against a measurement |", "|---|---|---|---|---|---|"]
    for family in ("lab6", "fap", "cpd1a", "nac"):
        base = None
        for start in (0.5, "noise", 0.25, 1.0):
            data, st, ins, plan, kw = w._protocol(family)
            plan.closing_window_tol = "auto"
            for phase in st.phases:
                for atom in phase.atoms:
                    atom.biso.value = 0.5 if start == "noise" else start
            ref = rx.Refinement(st, ins, history=False)
            if start == "noise":
                p._nudge(ref)
            res = ref.fit(data, plan=plan, **kw)
            rows = w._rows(res)
            base = base or rows
            move, path = w._shift(rows, base, background=False)
            ref_ = ""
            if family == "cpd1a":
                got = {q.name: 100 * q.weight_fraction for q in res.qpa.phases}
                ref_ = ", ".join(f"{k} {got[k] - v:+.2f}" for k, v in WEIGHED["cpd-1a"].items())
                ref_ += " wt %"
            if family == "lab6":
                ref_ = f"a {1e6 * (rows['phases.0.cell.a'][0] / A_REFERENCE - 1):+.1f} ppm"
            lines.append(f"| {family} | {start} | {move:.2g} {path if move else ''} | "
                         f"{res.statistics.rwp:.5f} | "
                         f"{int(sum(s.n_iterations for s in res.stages))} | {ref_} |")
            print(lines[-1], flush=True)
    (HERE / "pass_20261226_biso_summary.md").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    main()
