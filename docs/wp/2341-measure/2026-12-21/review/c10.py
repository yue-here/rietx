import sys; B="/private/tmp/claude-501/s/312777856922/scratchpad/review/base"; sys.path[:0]=[B+"/src",B]
import warnings; warnings.simplefilter("ignore")
import rietx as rx; print(rx.__file__, hasattr(rx.Refinement,"use_preset"))
from tests.test_refine_synthetic import *; from rietx.schemas.common import Parameter; from rietx import Stage, RefinementPlan
d=synthesize()
def T(n,f):
    try: x=f(); print(n,"ok",getattr(getattr(x,"statistics",None),"rwp",type(x).__name__)); return x
    except Exception as e: print(n,"RAISED",type(e).__name__,str(e)[:160])
r=Refinement(*perturbed_models()); r.set_vary("phases.0.cell.a",True); T("fit default plan",lambda:r.fit(d)); T("evaluate",lambda:r.evaluate(d)); T("reflection_table(data)",lambda:r.reflection_table(d))
s,i=perturbed_models(); s.phases[0].cell.b.vary=True; r=Refinement(s,i); x=T("b flagged, plan scale only",lambda:r.fit(d,plan=RefinementPlan(stages=[Stage("s",["phases.*.scale"])]))); print([q.code for q in x.diagnostics])
s,i=perturbed_models(); i.profile.box_a=Parameter(value=0.); i.profile.box_b=Parameter(value=0.); r=Refinement(s,i); r.set_vary("instrument.profile.*",True); T("box glob flagged, plan w/ glob",lambda:r.fit(d,plan=RefinementPlan(stages=[Stage("a",["phases.*.scale"]),Stage("b",["instrument.profile.*"])]))); print("history",None if r.history is None else len(r.history))
s,i=perturbed_models(); r=Refinement(s,i); r.add_variable("s",s.phases[0].scale.value); r.tie("phases.0.scale","vars.s"); x=T("scale on undecided var, default plan",lambda:r.fit(d)); print([q.code for q in x.diagnostics])
