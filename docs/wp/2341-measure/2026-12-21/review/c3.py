from lib import *
def sec(s): print("\n##",s,flush=True)
d=synthesize()
def flagged(pre="mccusker_structural"):
    r=Refinement(*perturbed_models()); r.use_preset(pre); r.fit(d); return r
sec("series from flagged models default plan")
r=flagged()
s=tryit("seq",lambda:rx.refine_sequential([d,d],r.fitted_structure,r.fitted_instrument)); s and print(type(s))
r=flagged("mccusker_default")
s=tryit("seq default",lambda:rx.refine_sequential([d,d],r.fitted_structure,r.fitted_instrument)); s and print([ (e.status if hasattr(e,'status') else e) for e in s.entries][:2])
sec("joint")
j=tryit("joint",lambda:rx.JointRefinement(r.fitted_structure,[r.fitted_instrument,r.fitted_instrument.model_copy(deep=True)]).fit([d,d])); j and print(j.status)
r=flagged()
j=tryit("joint struct",lambda:rx.JointRefinement(r.fitted_structure,[r.fitted_instrument,r.fitted_instrument.model_copy(deep=True)]).fit([d,d])); j and print(j.status)
sec("use of plan=default after flags")
r=flagged(); tryit("plan default",lambda:r.fit(d,plan="mccusker_default")); tryit("run_stage",lambda:r.run_stage(d,Stage("one",["phases.*.scale"]))); 
sec("other verbs taking data")
import inspect
for n,m in inspect.getmembers(rx.Refinement,inspect.isfunction):
    if n.startswith("_") or n in ("fit","run_stage"): continue
    sig=inspect.signature(m); req=[p for p in list(sig.parameters.values())[1:] if p.default is p.empty and p.kind in (0,1)]
    if [p.name for p in req]==["data"]:
        r=flagged(); y=tryit(n,lambda:m(r,d)); print(n,"->",type(y).__name__)
    elif not req: print("(noarg)",n)
    else: print("(args)",n,[p.name for p in req])
sec("extinction / workflow")
for n in ("determine_extinction_symbol","pawley_validate"):
    print(n,hasattr(rx,n) or hasattr(rx.indexing,n) if hasattr(rx,"indexing") else None)
sec("refine() functional")
tryit("refine",lambda:rx.refine(d,*perturbed_models()))
