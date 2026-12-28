"""How much order does a first fit need? Same start, same final free set, four orders."""
import sys, time, warnings; warnings.simplefilter("ignore")
import rietx as rx
from pathlib import Path
from rietx.viz import compare as C
from rietx.strategy.staged import RefinementPlan, Stage
std = next(s for s in C.STANDARDS if s.key == sys.argv[2]); D = Path(sys.argv[1]) / "tests/data"
def globs(p):
    g = list(dict.fromkeys(x for s in p.stages for x in s.turn_on)); return g
LIN = ("scale", "background"); POS = ("zero_shift", "displacement", "cell", "transparency", "offset")
def order(plan, kind):
    g = globs(plan); lin = [x for x in g if any(k in x for k in LIN)]; pos = [x for x in g if any(k in x for k in POS)]
    if kind == "plan": return plan
    import dataclasses
    st = {"one": [g], "lin": [lin, g], "lin_pos": [lin, pos, g]}[kind]
    return dataclasses.replace(plan, stages=[Stage(f"s{i}", x) for i, x in enumerate(st) if x])
ref_vals = None
for f in (1.0, 1.001, 1.003):
    for kind in ("plan", "one", "lin", "lin_pos"):
        inp = std.build(D)
        for ph in inp.structure.phases:
            for n in "abc": getattr(ph.cell, n).value *= f
        t = time.time()
        try:
            r = rx.Refinement(inp.structure, inp.instrument).fit(inp.data, mode=getattr(inp, "mode", "rietveld"), plan=order(inp.plan, kind), two_theta_limits=getattr(inp, "two_theta_limits", None), telemetry=False)
        except Exception as e: print(f"{std.key:18s} x{f:<6} {kind:8s} RAISED {type(e).__name__} {str(e)[:120]}", flush=True); continue
        v = {p.path: (p.value, p.stderr) for p in r.parameters if p.vary and p.stderr}
        if ref_vals is None: ref_vals = v
        d = max(((abs(v[k][0]-ref_vals[k][0])/ref_vals[k][1], k) for k in v if k in ref_vals), default=(0, ""))
        nf = sum(s.n_iterations for s in r.stages)
        print(f"{std.key:18s} x{f:<6} {kind:8s} Rwp {r.statistics.rwp:.4f} {r.status:9s} n={len(v)} worst {d[0]:9.2f} esd {d[1]:34s} nfev {nf:4d} {time.time()-t:5.1f}s err={[x.code for x in r.diagnostics if x.level=='error']}", flush=True)
