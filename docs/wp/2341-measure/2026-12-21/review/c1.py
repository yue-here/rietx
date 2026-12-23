from lib import *
def sec(s): print("\n##",s,flush=True)
d=synthesize()
def mk(): return Refinement(*perturbed_models())
sec("two phases added/reordered/removed")
s,i=perturbed_models(); s.phases.append(caf2()); s.phases[1].scale.value=1e-5
r=Refinement(s,i); r.use_preset("mccusker_default"); x=r.fit(d); show("2ph",x,r); print(freed(x)); print([(q.code,q.where) for q in x.diagnostics if q.code.startswith("PHASE")]); print({st.name:st.held for st in x.stages if st.held})
st=r.fitted_structure.model_copy(deep=True); st.phases.reverse(); r.edit(structure=st); x=tryit("rev",lambda:r.fit(d)); show("reversed",x,r); print(freed(x))
st=r.fitted_structure.model_copy(deep=True); del st.phases[0]; r.edit(structure=st); x=tryit("del",lambda:r.fit(d)); show("removed",x,r); print(freed(x))
sec("absent-phase held by plan, then flags: carried holds")
s,i=perturbed_models(); s.phases.append(caf2()); s.phases[1].scale.value=1e-5
r=Refinement(s,i); r.fit(d,plan="mccusker_structural"); r.set_vary(["phases.*.scale","instrument.background.*"],True); b=vals(r); x=r.fit(d); print(freed(x),moved(b,vals(r)))
sec("scale False both? all phases scale fixed")
r.set_vary("phases.*.scale",False); x=tryit("f",lambda:r.fit(d)); print(freed(x))
sec("scale tied to scale None/other")
s,i=perturbed_models(); s.phases.append(caf2()); s.phases[1].scale.value=1e-5
r=Refinement(s,i); r.tie("phases.1.scale","phases.0.scale",scale=0.01); r.set_vary(["instrument.background.*"],True); tryit("tied-undecided",lambda:r.fit(d)); r.set_vary("phases.0.scale",True); x=r.fit(d); show("ok",x,r)
r.untie("phases.1.scale"); tryit("untie",lambda:r.fit(d)); 
sec("tie moving the free row off a flagged path")
r=mk(); r.use_preset("mccusker_structural"); r.fit(d); print(r.tie_equal("phases.*.atoms.*.biso")); x=r.fit(d); show("tied biso",x,r); print([p for p in freed(x) if "biso" in p])
r=mk(); r.use_preset("mccusker_structural"); r.set_vary("phases.0.atoms.0.biso",None); r.tie_equal("phases.*.atoms.*.biso"); x=r.fit(d); print("flag on tied, source None:",[p for p in freed(x) if "biso" in p],[(q.code,q.message[:120]) for q in x.diagnostics]); print([str(q) for q in r.parameters() if "biso" in q.path])
sec("add_variable via tie_equal undecided default")
r=mk(); r.use_preset("mccusker_structural"); r.add_variable("B",0.5,min=0,max=10); r.tie_equal("phases.*.atoms.*.biso",source="vars.B"); x=r.fit(d); print("B moved?",vals(r)["vars.B"],[p for p in freed(x) if "vars" in p or "biso" in p],[(q.code,q.message[:120]) for q in x.diagnostics])
sec("hold/unhold")
r=mk(); r.use_preset("mccusker_default"); r.hold("phases.0.cell.*"); x=r.fit(d); print("cell" in str(freed(x))); r.unhold("phases.0.cell.*"); x=r.fit(d); print("after unhold refined?","phases.0.cell.a" in freed(x)); 
sec("occ, biso False partial; coordinate x False")
r=mk(); r.set_vary("phases.0.atoms.1.x",False); r.use_preset("mccusker_structural"); x=r.fit(d); print([p for p in freed(x) if "dof" in p])
sec("edit changing values keeps a False row fixed")
r=mk(); r.use_preset("mccusker_default"); r.set_vary("instrument.zero_shift",False); r.set_values({"instrument.zero_shift":0.004}); x=r.fit(d); print(vals(r)["instrument.zero_shift"])
sec("flag on a bound")
s,i=perturbed_models(); s.phases[0].cell.a.max=4.1606; s.phases[0].cell.a.min=4.1595; r=Refinement(s,i); r.use_preset("mccusker_default"); x=r.fit(d); show("bound",x,r); print([(q.code,q.where) for q in x.diagnostics])
sec("cancel")
from rietx.optimize.cancel import CancelToken
r=mk(); r.use_preset("mccusker_default"); tk=CancelToken(); 
def ev(e,*a,**k):
    n=getattr(e,"kind",None) or (e.get("kind") if isinstance(e,dict) else None)
    if n=="stage_end": tk.cancel() if hasattr(tk,"cancel") else tk.set()
tryit("cancel",lambda:r.fit(d,events=ev,cancel=tk)); x=r.fit(d); show("after cancel",x,r)
r=mk(); r.use_preset("mccusker_default"); r.fit(d); hid=r._head_id; first=[n for n in r.history.order][1]; r.checkout(first); print("checkout free set flags",[p.path for p in r.parameters() if p.vary]); x=tryit("ck",lambda:r.fit(d)); x and show("ck",x,r)
sec("checkout to a node before the preset")
r=mk(); r.set_vary("phases.*.scale",True); r.fit(d); n0=r._head_id; r.use_preset("mccusker_default"); r.fit(d); r.checkout(n0); x=r.fit(d); print(freed(x))
