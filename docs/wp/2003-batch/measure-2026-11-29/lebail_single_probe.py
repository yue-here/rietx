"""Independent Le Bail fits of the ramp's patterns 2-4, closing stage off / on."""
import sys
from dataclasses import replace

sys.path.insert(0, ".")

import rietx as rx  # noqa: E402
from rietx.schemas.plan import CLOSING_WINDOW_TOL  # noqa: E402
from rietx.strategy.staged import resolve_plan  # noqa: E402
from tests.test_pawley import FAP_CIF, _fap_instrument, fap_series  # noqa: E402

N = 10
patterns = fap_series(N)
a0 = rx.Structure.from_cif(str(FAP_CIF)).phases[0].cell.a.value
base = resolve_plan("profile_only", "lebail")
for k in (0, 2, 3, 4, 7):
    truth = a0 * (1 + 3e-3 * k / (N - 1))
    line = [f"p{k}"]
    for closing in (None, CLOSING_WINDOW_TOL):
        ref = rx.Refinement(rx.Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
        res = ref.fit(patterns[k], mode="lebail", plan=replace(base, closing_window_tol=closing),
                      telemetry=False)
        p = next(q for q in res.parameters if q.path == "phases.0.cell.a")
        line.append(f"closing={closing}: Rwp {res.statistics.rwp:.4f} "
                    f"err {(p.value - truth) / p.stderr:+.2f} esd {res.status}")
    print("  ".join(line), flush=True)
