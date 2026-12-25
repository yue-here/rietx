"""Break the rule. 'ticks': fit() refines the rows free now. 'plan': fit() repeats the last
plan's globs plus rows set True; with no plan run yet, the rows set True alone."""
import sys
job = sys.argv[2]; src = open(__file__.replace("proto2.py", "proto.py")).read().split("def p_few():")[0]
__file__ = __file__.replace("proto2.py", "proto.py"); sys.argv = [sys.argv[0], sys.argv[1], ""]
exec(src)
last = {}
def f3(ref, mode="rietveld"):
    rows = ref.parameters(); on = [r.path for r in rows if r.vary is True]
    base = last.get(id(ref)); std = RefinementPlan.mccusker_structural().stages
    if base is None and not on: last[id(ref)] = RefinementPlan.mccusker_default(); return fit(ref, mode=mode)
    globs = [g for s in (base.stages if base else []) for g in s.turn_on]
    left = [r.path for r in rows if r.path in on or any(fnmatch.fnmatch(r.path, g) for g in globs)]
    stages = []
    for s in std:
        m = [p for p in left if any(fnmatch.fnmatch(p, g) for g in s.turn_on)]
        if m: stages.append(Stage(s.name, m)); left = [p for p in left if p not in m]
    return fit(ref, plan=RefinementPlan(stages=stages), mode=mode)
def scales(tag, r): print(f"  {tag}: Rwp={r.statistics.rwp:.4f} {r.status} errors={[d.code for d in r.diagnostics if d.level=='error']} free scales={[p.path for p in r.parameters if p.vary and p.path.endswith('.scale')]}")
def pawley(rule):
    ref = new(); scales("pawley", fit(ref, mode="pawley")); last[id(ref)] = RefinementPlan.mccusker_default()
    ref.set_vary(PROF + ZERO, False)
    scales("then Rietveld fit()", f2(ref) if rule == "ticks" else fit(ref) if rule == "today" else f3(ref))
def phase(rule):
    ref = new(); r = fit(ref); last[id(ref)] = RefinementPlan.mccusker_default(); scales("fit()", r)
    s = ref.fitted_structure.model_copy(deep=True)
    s.phases.append(rx.Phase(name="CaF2", space_group="F m -3 m", cell=rx.Cell.cubic(5.4631),
      atoms=[rx.Atom(label="Ca1", species="Ca", x=rx.Parameter(value=0), y=rx.Parameter(value=0), z=rx.Parameter(value=0), biso=rx.Parameter(value=0.6)), rx.Atom(label="F1", species="F", x=rx.Parameter(value=0.25), y=rx.Parameter(value=0.25), z=rx.Parameter(value=0.25), biso=rx.Parameter(value=0.8))], scale=rx.Parameter(value=1e-6)))
    ref.edit(structure=s)
    scales("add CaF2, fit()", f2(ref) if rule == "ticks" else fit(ref) if rule == "today" else f3(ref))
def idioms(rule):
    prof = ["profile."+c for c in "uvwxy"]; full = ["scale","bkg","cell","zero_shift"] + prof
    ref = new(); ref.set_vary(SB + CELL, True); show("flag few, fit()", f3(ref), ["scale","bkg","cell"])
    ref = new(); ref.set_vary(SB, True); show("incr 1", f3(ref), ["scale","bkg"]); ref.set_vary(CELL, True); show("incr 2", f3(ref), ["scale","bkg","cell"])
    ref = new(); show("fit()", f3(ref), full); ref.set_vary(BISO, True); show("then flag biso, fit()", f3(ref), full + ["biso"])
    ref = new(); ref.set_vary(ZERO, False); show("fix zero, fit()", f3(ref), [x for x in full if x != "zero_shift"])
name, rule = job.split(":"); case(job, lambda: {"pawley": pawley, "phase": phase, "idioms": idioms}[name](rule))
