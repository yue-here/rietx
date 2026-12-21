"""The shipped plan against the same parameters set as flags, on one comparison standard."""
import sys, warnings; warnings.simplefilter("ignore")
import rietx as rx
from pathlib import Path
from rietx.viz import compare as C
std = next(s for s in C.STANDARDS if s.key == sys.argv[1]); D = Path("tests/data")
ref0 = None
for f in (1.0, 1.001, 1.003):
    for how in ("plan", "flags"):
        inp = std.build(D); inp.plan.closing_window_tol = None
        for ph in inp.structure.phases:
            for n in "abc": getattr(ph.cell, n).value *= f
        ref = rx.Refinement(inp.structure, inp.instrument); kw = dict(two_theta_limits=inp.two_theta_limits, telemetry=False)
        if how == "plan": r = ref.fit(inp.data, plan=inp.plan, **kw)
        else:
            ref.set_vary(list(dict.fromkeys(g for s in inp.plan.stages for g in s.turn_on)), True); r = ref.fit(inp.data, **kw)
        v = {p.path: (p.value, p.stderr) for p in r.parameters if p.vary}
        if ref0 is None: ref0 = v
        d, k = max(((abs(v[k][0]-ref0[k][0])/ref0[k][1], k) for k in v if k in ref0 and ref0[k][1]), default=(0, ""))
        print(f"{std.key:15s} x{f:<6} {how:6s} Rwp {r.statistics.rwp:.4f} {r.status:9s} n={len(v):2d} same_set={set(v)==set(ref0)} worst {d:6.2f} esd {k:32s} nfev {sum(s.n_iterations for s in r.stages)}", flush=True)
