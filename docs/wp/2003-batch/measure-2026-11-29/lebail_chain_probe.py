"""WP-2003 item: does a carried Le Bail chain drift without the closing stage?

The WP-2222 Pawley measurement, repeated under mode="lebail" on the same
ten-pattern fluorapatite ramp (tests/test_pawley.fap_series), four arms:
carried / re-seeded intensities x closing stage off / on.  Writes JSON.
"""
import json
import sys
import time
from dataclasses import replace

sys.path.insert(0, ".")

import rietx as rx  # noqa: E402
from rietx.schemas.plan import CLOSING_WINDOW_TOL  # noqa: E402
from rietx.sequential import SequentialRefinement  # noqa: E402
from rietx.strategy.staged import resolve_plan  # noqa: E402
from tests.test_pawley import FAP_CIF, _fap_instrument, fap_series  # noqa: E402

N = 10
patterns = fap_series(N)
a0 = rx.Structure.from_cif(str(FAP_CIF)).phases[0].cell.a.value
truth = [a0 * (1 + 3e-3 * k / (N - 1)) for k in range(N)]
base = resolve_plan("profile_only", "lebail")
out = {"plan": "profile_only", "truth_a": truth, "arms": {}}
for carry in (True, False):
    for closing in (None, CLOSING_WINDOW_TOL):
        plan = replace(base, closing_window_tol=closing)
        t0 = time.perf_counter()
        sr = SequentialRefinement(rx.Structure.from_cif(str(FAP_CIF)), _fap_instrument(False),
                                  carry_hkl_intensities=carry)
        series = sr.fit(patterns, mode="lebail", plan=plan, reseed=False)
        rows = []
        for e, ta in zip(series.entries, truth):
            a, esd = e.value("phases.0.cell.a"), e.stderr("phases.0.cell.a")
            rows.append({"label": e.label, "rung": e.rung, "status": e.status,
                         "rwp": e.statistics.rwp, "a": a, "esd": esd,
                         "err_esd": None if not esd else (a - ta) / esd,
                         "iters": e.n_iterations})
        key = f"carry={carry} closing={closing}"
        out["arms"][key] = {"seconds": time.perf_counter() - t0, "rows": rows}
        print(key, f"{out['arms'][key]['seconds']:.1f}s",
              " ".join(f"{r['rwp']:.4f}" for r in rows), flush=True)
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
