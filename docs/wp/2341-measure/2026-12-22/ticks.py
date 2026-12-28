"""Ticking by hand, a group per click, or all in one click: one joint fit against staged."""
import sys, time, warnings; warnings.simplefilter("ignore")
import rietx as rx
from pathlib import Path
from rietx.viz import compare as C
from rietx.strategy.staged import RefinementPlan, Stage
std = next(s for s in C.STANDARDS if s.key == sys.argv[1]); D = Path("tests/data")
GROUPS = [("scale","background"),("zero_shift","displacement","cell","transparency","offset"),("profile","lor_","gauss_","axial","lines","asym"),()]
def build(f):
    inp = std.build(D)
    for ph in inp.structure.phases:
        for n in "abc": getattr(ph.cell, n).value *= f
    r = rx.Refinement(inp.structure, inp.instrument); r.set_vary("*", None)
    rows = r.use_preset(inp.plan) if isinstance(inp.plan, str) else None
    if rows is None:
        g = list(dict.fromkeys(x for s in inp.plan.stages for x in s.turn_on)); rows = r.set_vary(g, True)
    r.set_vary("*", None); return inp, r, rows
def group(p):
    for i, ks in enumerate(GROUPS):
        if any(k in p for k in ks) and not (i == 0 and "profile" in p): return i
    return 3
def go(inp, r, how, on):
    kw = dict(mode=getattr(inp, "mode", "rietveld"), two_theta_limits=getattr(inp, "two_theta_limits", None), telemetry=False)
    return r.fit(inp.data, plan=(RefinementPlan(stages=[Stage("all", on)]) if how == "one" else None), **kw)
ref = None
for f in (1.0, 1.001, 1.003):
    for clicks in ("groups", "allatonce"):
        for how in ("staged", "one"):
            inp, r, rows = build(f); t = time.time(); on = []
            try:
                for i in (range(4) if clicks == "groups" else [None]):
                    new = [p for p in rows if i is None or group(p) == i]
                    if not new: continue
                    r.set_vary(new, True); on += new; res = go(inp, r, how, on)
                dt = time.time() - t; v = {p.path: (p.value, p.stderr) for p in res.parameters if p.vary and p.stderr}
                t = time.time(); again = go(inp, r, how, on); dt2 = time.time() - t
                if ref is None: ref = v
                d = max(((abs(v[k][0]-ref[k][0])/ref[k][1], k) for k in v if k in ref), default=(0, ""))
                a = {p.path: p.value for p in again.parameters}; m = max((abs(a[k]-v[k][0])/v[k][1] for k in v if k in a), default=0)
                print(f"{std.key:14s} x{f:<6}{clicks:10s}{how:7s} chi2 {res.statistics.chi2_reduced if hasattr(res.statistics,'chi2_reduced') else res.statistics.gof**2:9.3f} Rwp {res.statistics.rwp:.4f} {res.status:9s} n={len(on)} off {d[0]:9.2f} esd {d[1][-24:]:24s} {dt:5.1f}s | press again: moved {m:7.2f} esd, {dt2:4.1f}s", flush=True)
            except Exception as e: print(f"{std.key:14s} x{f:<6}{clicks:10s}{how:7s} RAISED {type(e).__name__} {str(e)[:170]}", flush=True)
