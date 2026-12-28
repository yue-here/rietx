"""Brucite with and without the last stage's S/L restart, beside its own plan.

    .venv/bin/python docs/wp/2341-measure/2026-12-21/extend/brucite_lift.py
"""
import sys, warnings; warnings.simplefilter("ignore")
from pathlib import Path
import rietx as rx
from rietx.viz import compare as C
std = C.STANDARD_BY_KEY["brucite"]
R = sys.modules["rietx.refine"]; build = R.plan_from_flags
def unlifted(*a, **k):
    plan = build(*a, **k); plan.stages[-1].seed = 0.0; return plan
got = {}
for how in ("plan", "no lift", "lift"):
    inp = std.build(Path("tests/data")); ref = rx.Refinement(inp.structure, inp.instrument)
    kw = dict(two_theta_limits=inp.two_theta_limits, telemetry=False)
    if how == "plan": r = ref.fit(inp.data, plan=inp.plan, **kw)
    else:
        R.plan_from_flags = unlifted if how == "no lift" else build
        ref.set_vary(list(dict.fromkeys(g for s in inp.plan.stages for g in s.turn_on)), True); r = ref.fit(inp.data, **kw)
    got[how] = {p.path: p for p in r.parameters if p.vary and ".background." not in p.path}
    print(how, r.status, f"chi2 {r.statistics.chi2:.2f}" if hasattr(r.statistics, "chi2") else f"Rwp {r.statistics.rwp:.5f}")
for k in got["plan"]:
    print(f"{k:34s}" + "".join(f" {got[h][k].value:12.6f}({(got[h][k].stderr or 0):.6f})" for h in got))
