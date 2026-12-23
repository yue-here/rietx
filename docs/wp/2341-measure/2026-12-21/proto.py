"""Prototype on PR 2129's tree: fit() with no plan named refines what is free, in the
order of mccusker_structural; with nothing free it runs the default plan."""
import sys, time, fnmatch
sys.argv, which = [sys.argv[0], sys.argv[1]], sys.argv[2]
exec(open(__file__.replace("proto.py", "idioms.py")).read().split("def c1():")[0])
from rietx.strategy.staged import RefinementPlan
PROF = ["instrument.profile.*"]; XYZ = ["phases.*.atoms.*.dof.*"]
def f2(ref, one=False):
    free = [r.path for r in ref.parameters() if r.free]
    if not free: return fit(ref)
    left, stages = list(free), []
    if one: stages = [Stage("one", left)]
    else:
        for s in RefinementPlan.mccusker_structural().stages:
            m = [p for p in left if any(fnmatch.fnmatch(p, g) for g in s.turn_on)]
            if m: stages.append(Stage(s.name, m)); left = [p for p in left if p not in m]
        if left: raise ValueError(f"no standard place for {left}")
    return fit(ref, plan=RefinementPlan(stages=stages))
def p_few():
    ref = new(); ref.set_vary(SB + CELL, True); show("flag few, fit()", f2(ref), ["scale","bkg","cell"])
def p_incr():
    ref = new()
    ref.set_vary(SB, True); show("1", f2(ref), ["scale","bkg"])
    ref.set_vary(CELL, True); show("2 +cell", f2(ref), ["scale","bkg","cell"])
    ref.set_vary(BISO, True); show("3 +biso", f2(ref), ["scale","bkg","cell","biso"])
def p_after():
    full = ["scale","bkg","cell","zero_shift"] + ["profile."+c for c in "uvwxy"]
    ref = new(); show("fit(), nothing flagged", f2(ref), full)
    ref.set_vary(BISO, True); show("then flag biso, fit()", f2(ref), full + ["biso"])
    ref.set_vary(CELL, False); show("then cell off, fit()", f2(ref), [x for x in full if x != "cell"] + ["biso"])
def p_fix():
    ref = new(); ref.set_vary(ZERO, False); show("fix zero, fit()", f2(ref), ["scale","bkg","cell"] + ["profile."+c for c in "uvwxy"])
def rough(k):
    for one in (False, True):
        ref = new()
        if k != 1.0:
            s = ref.structure.model_copy(deep=True); a = s.phases[0].cell.a.value * k
            for n in "abc": getattr(s.phases[0].cell, n).value = a
            ref = rx.Refinement(s, ref.instrument)
        ref.set_vary(SB + ZERO + CELL + PROF + XYZ + BISO, True)
        t = time.time(); r = f2(ref, one)
        a = next(p for p in r.parameters if p.path.endswith("cell.a"))
        print(f"  cell x{k} {'one stage ' if one else 'std order'}: Rwp={r.statistics.rwp:.4f} a={a.value:.6f}({a.stderr:.6f}) {r.status} n={sum(p.vary for p in r.parameters)} {time.time()-t:.1f}s errors={[d.code for d in r.diagnostics if d.level=='error']}")
J = {"few": p_few, "incr": p_incr, "after": p_after, "fix": p_fix,
     "r0": lambda: rough(1.0), "r1": lambda: rough(1.0005), "r2": lambda: rough(1.001)}
for j in which.split(","): case(j, J[j])
