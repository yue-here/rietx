from lib import *
def sec(s): print("\n##",s,flush=True)
d=synthesize()
def mk(f=0.004):
    s,i=perturbed_models(); return s,i
sec("joint prototype: flags order as plan_from_flags would build")
r=Refinement(*mk()); r.use_preset("mccusker_default")
for c in "abc": getattr(r.structure.phases[0].cell,c).value=4.1566*1.003
r.structure.phases[0].scale.value=1.0
j=lambda: rx.JointRefinement(r.structure.model_copy(deep=True),[r.instrument.model_copy(deep=True),r.instrument.model_copy(deep=True)])
x=j().fit([d,d]); print("named",x.status,x.statistics.rwp); fr=[p.path for p in x.parameters if p.vary]
y=tryit("flagorder",lambda:j().fit([d,d],plan=plan_from_flags(fr))); y and print("plan_from_flags on joint paths",y.status,y.statistics.rwp,[s.name for s in y.stages])
sec("series with constrain hook + literal plan")
r=Refinement(*mk()); r.use_preset("mccusker_structural"); st,ins=r.structure,r.instrument
wants=[p.path for p in r.parameters() if p.vary and p.refinable] if hasattr(r.parameters()[0],"refinable") else None
def con(i,ref): ref.tie_equal("phases.*.atoms.*.biso")
s=tryit("series",lambda:rx.refine_sequential([d,d,d],st,ins,plan=plan_from_flags(wants),constrain=con))
if s: print([ (e.status,round(e.statistics.rwp,4),e.rung,[q.code for q in getattr(e,'diagnostics',[])]) for e in s.entries], s.code_counts)
sec("add var via hook")
def con2(i,ref): ref.add_variable("B",.5,min=0.,max=9.) if "vars.B" not in [p.path for p in ref.parameters()] else None; ref.tie_equal("phases.*.atoms.*.biso",source="vars.B")
s=tryit("series2",lambda:rx.refine_sequential([d,d,d],st,ins,plan=plan_from_flags(wants),constrain=con2))
if s: print([ (e.status,round(e.statistics.rwp,4),e.rung) for e in s.entries], s.code_counts)
sec("prepare setting a flag/adding a phase")
import inspect; print([p for p in inspect.signature(rx.SequentialRefinement.fit).parameters])
sec("undecided scale on var, codes, new default")
r=Refinement(*mk()); r.use_preset("mccusker_default"); r.add_variable("s",9e-4); r.tie("phases.0.scale","vars.s"); x=r.fit(d); show("",x,r); print([(q.code,q.level) for q in x.diagnostics])
sec("bank: extra comp added after preset; hump")
from rietx.schemas.instrument import HumpComponent
r=Refinement(*mk()); r.use_preset("mccusker_default"); r.fit(d); print([p.path for p in r.parameters() if 'extra' in p.path])
sec("branch / merge / replay keep flags")
b=r.branch(); print(type(b).__name__, sum(p.vary is True for p in (b if hasattr(b,'parameters') else r).parameters()))
sec("custom plan True-only through GUI-like PlanSpec of flags")
p=plan_from_flags(["phases.0.scale"]); print(rx.PlanSpec.from_plan(p).preset_name if hasattr(rx.PlanSpec,'preset_name') else None)
