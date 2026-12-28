from lib import *
from pathlib import Path
import tempfile, json
def sec(s): print("\n##",s,flush=True)
d=synthesize()
def mk(): return Refinement(*perturbed_models())
sec("verbs after flag fit, biso flagged")
r=mk(); r.use_preset("mccusker_structural"); x=r.fit(d); show("s",x,r); b=vals(r)
for n,f in dict(report=lambda:r.report(),summary=lambda:r.summary(),suggest=lambda:r.suggest(d) ,evaluate=lambda:r.evaluate(d),predict=lambda:r.predict(),refl=lambda:r.reflection_table(d),qpa=lambda:r.qpa(),replay=lambda:r.replay(d) if hasattr(r,'replay') else None,split=lambda:r.split_site_tests(d)).items():
    y=tryit(n,f)
    if n=="summary" and y: print(y[:3500])
    if n=="suggest" and y: print(str(y)[:1500])
    if n=="evaluate" and y: print("evaluate rwp",y.statistics.rwp)
print("values intact",vals(r)==b)
rep=r.report(); print([ (a.__class__.__name__, str(a)[:300]) for a in getattr(rep,'actions',getattr(rep,'suggested_actions',[]))][:6])
sec("undecided False scale rows in misfit report")
r=mk(); r.set_vary(["phases.*.scale","instrument.background.*"],True); x=r.fit(d); show("scale+bkg",x,r); print(r.report().summary[:1200]); 
s=tryit("suggest",lambda:r.suggest(d)); print(str(s)[:1500])
sec("refit after adding flags vs cold")
r=mk(); r.set_vary(["phases.*.scale","instrument.background.*"],True); r.fit(d); r.set_vary(["phases.*.cell.*","instrument.profile.*","instrument.zero_shift"],True); x=r.fit(d); show("added",x,r)
c=mk(); c.set_vary(["phases.*.scale","instrument.background.*","phases.*.cell.*","instrument.profile.*","instrument.zero_shift"],True); y=c.fit(d); show("cold",y,c)
va,vb={p.path:p for p in x.parameters if p.vary},{p.path:p for p in y.parameters if p.vary}
print("max esd diff",max((abs(va[k].value-vb[k].value)/vb[k].stderr,k) for k in vb if vb[k].stderr))
x=r.fit(d); show("again",x,r); r.set_vary("phases.*.cell.*",None); bb=vals(r); x=r.fit(d); show("removed",x,r); print("cell" ,"phases.0.cell.a" in moved(bb,vals(r)))
r.set_vary("phases.*.cell.*",True); x=r.fit(d); show("re-added",x,r)
sec("JSON round trip")
s=rx.Structure.model_validate_json(r.structure.model_dump_json()); i=rx.Instrument.model_validate_json(r.instrument.model_dump_json()); r2=Refinement(s,i); x=r2.fit(d); show("json",x,r2)
sec("Project")
tmp=Path(tempfile.mkdtemp(dir=os.path.dirname(__file__)))
np.savetxt(tmp/"p.xy",np.c_[d.two_theta,d.intensity])
s,i=perturbed_models(); s.phases[0].scale.vary=True
def pj():
    p=rx.Project.create(tmp/"a.rex",pattern=tmp/"p.xy",structure=s,instrument=i); return p
p=tryit("create",pj)
if p:
    x=tryit("fit",lambda:p.fit()); 
    if x: print(freed(x), p.doc.plan)
    p.refinement.set_vary(["instrument.background.*","phases.*.cell.*"],True); x=tryit("fit",lambda:p.fit()); x and show("p",x,p.refinement); p.save(); p.close() if hasattr(p,"close") else None
    q=tryit("open",lambda:rx.Project.open(tmp/"a.rex"));
    if q: x=tryit("fit",lambda:q.fit()); x and show("reopened",x,q.refinement); print(q.refinement._refit_how); print(x and freed(x)); 
