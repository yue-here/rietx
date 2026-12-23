from lib import *
d=synthesize()
def mk(): return Refinement(*perturbed_models())
def sec(s): print("\n##",s,flush=True)
sec("all False -> follow message")
r=mk(); r.set_vary("*",False); tryit("fit",lambda:r.fit(d)); print("use_preset ->",tryit("up",lambda:r.use_preset("mccusker_default"))); tryit("fit2",lambda:r.fit(d))
sec("rietveld after pawley preset: follow third advice with same preset")
r=mk(); r.use_preset("pawley_default"); tryit("f",lambda:r.fit(d)); print(r.use_preset("pawley_default")); tryit("f",lambda:r.fit(d))
sec("direct flag on tied row b")
s,i=perturbed_models(); s.phases[0].cell.b.vary=True; s.phases[0].scale.vary=True
r=Refinement(s,i); x=tryit("f",lambda:r.fit(d)); 
if x: show("b flagged",x,r); print(freed(x)); print([(q.code,q.message[:150]) for q in x.diagnostics]); print([row for row in r.parameters() if row.path=="phases.0.cell.b"][0])
sec("direct flag locked alpha")
s,i=perturbed_models(); s.phases[0].cell.alpha.vary=True; s.phases[0].scale.vary=True
r=Refinement(s,i); x=tryit("f",lambda:r.fit(d)); 
if x: print(freed(x)); print([(q.code,q.message[:150]) for q in x.diagnostics])
sec("run_stage then fit")
r=mk(); r.run_stage(d,Stage("x",["phases.*.scale","instrument.background.*","phases.*.cell.*"])); tryit("f",lambda:r.fit(d))
r.set_vary("phases.*.scale",True); x=tryit("f",lambda:r.fit(d)); print(freed(x))
b=vals(r); x=r.fit(d); print("moved",moved(b,vals(r)), freed(x))
sec("named plan then flags")
r=mk(); r.fit(d,plan="mccusker_structural"); r.set_vary("phases.*.scale",True); b=vals(r); x=r.fit(d); print(freed(x),moved(b,vals(r)),r._refit_how)
sec("background replaced after flags")
r=mk(); r.use_preset("mccusker_default"); r.fit(d); ins=r.fitted_instrument.model_copy(deep=True); ins.background=BackgroundChebyshev.with_terms(8); r.edit(instrument=ins); x=tryit("f",lambda:r.fit(d)); show("newbkg",x,r); print(freed(x)); print([(q.code,q.message[:150]) for q in x.diagnostics]); x2=mk().fit(d,plan="mccusker_default")
sec("PO / extinction declared after preset structural")
r=mk(); r.use_preset("mccusker_structural"); r.fit(d); st=r.fitted_structure.model_copy(deep=True); st.phases[0].preferred_orientation=rx.PreferredOrientation(axis=(0,0,1)) if hasattr(rx,"PreferredOrientation") else None; st.phases[0].extinction=Parameter(value=0.,min=0.); r.edit(structure=st); x=tryit("f",lambda:r.fit(d)); print(x and freed(x)); 
if x: print([(q.code,q.message[:150]) for q in x.diagnostics])
sec("glob typo")
r=mk(); tryit("t",lambda:r.set_vary("phases.*.cels.*",True)); tryit("t",lambda:r.set_vary("phases.0.cel.a",True)); print([p.path for p in r.parameters() if p.vary])
sec("history untouched after refusal")
r=mk(); r.use_preset("mccusker_default"); r.fit(d); n=len(r.history); b=vals(r); hd=r._head_id; r.set_vary("phases.0.scale",None); n=len(r.history); tryit("f",lambda:r.fit(d)); print(len(r.history)==n, vals(r)==b, r.result_ is not None)
