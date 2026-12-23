from lib import *
def sec(s): print("\n##",s,flush=True)
d=synthesize()
sec("package default True rows")
from tests import test_schemas
for nm,ins in dict(ds=Instrument.debye_scherrer(wavelength=.41),bb=tryit("bb",lambda:Instrument.bragg_brentano())).items():
    if ins is None: continue
    r=Refinement(make_lab6(),ins); print(nm,[(p.path) for p in r.parameters() if p.vary is not None])
from rietx.schemas import instrument as I
print([n for n in dir(I) if n.startswith("Background")])
B=[getattr(I,n) for n in dir(I) if n.startswith("Background") and hasattr(getattr(I,n),"from_points")]
print(B)
if B:
    s,i=perturbed_models(); i.background=B[0].from_points([3,10,17,24],[40,35,32,30]); r=Refinement(s,i); print([p.path for p in r.parameters() if p.vary])
    tryit("riet",lambda:r.fit(d)); 
    for m in ("lebail","pawley"):
        s,i=perturbed_models(); i.background=B[0].from_points([3,10,17,24],[40,35,32,30]); r=Refinement(s,i); x=tryit(m,lambda:r.fit(d,mode=m)); 
        if x: show(m+" nothing set by caller",x,r); print(freed(x))
sec("box at zero with glob")
s,i=perturbed_models()
from rietx.schemas.common import Parameter
print([f for f in type(i.profile).model_fields])
try:
    i.profile.box_a=Parameter(value=0.0); i.profile.box_b=Parameter(value=0.0)
except Exception as e: print(e)
r=Refinement(s,i); r.set_vary(["phases.*.scale","instrument.background.*","instrument.profile.*"],True); print([p.path for p in r.parameters() if p.vary]); x=tryit("box",lambda:r.fit(d)); x and print(freed(x),[(q.code,q.where) for q in x.diagnostics])
n0=len(r.history) if r.history else None; print("history",n0, "vals moved",len(moved(vals(Refinement(s,i)),vals(r))))
r=Refinement(s,i); x=tryit("box-plan",lambda:r.fit(d,plan=RefinementPlan(stages=[Stage("a",["phases.*.scale","instrument.background.*"]),Stage("b",["instrument.profile.*"])]))); x and print("plan ok",freed(x))
sec("wavelength")
for c in (None,False,True):
    s,i=perturbed_models(); r=Refinement(s,i); r.set_vary(["phases.*.scale","instrument.background.*","instrument.zero_shift"],True); r.set_vary("phases.*.cell.*",c); r.set_vary("instrument.source.lines.0.wavelength",True); x=tryit("lam cell=%s"%c,lambda:r.fit(d)); x and show("lam cell=%s"%c,x,r) ; x and print(freed(x))
s,i=perturbed_models(); r=Refinement(s,i); 
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always"); r.set_vary("*",True); print([str(m.message)[:200] for m in w])
x=tryit("star",lambda:r.fit(d)); x and print(freed(x)); print([p.path for p in r.parameters() if p.vary])
sec("everything but lambda")
r.set_vary("instrument.source.lines.*.wavelength",None); x=tryit("star2",lambda:r.fit(d)); x and show("star2",x,r) ; x and print(set(p.path for p in r.parameters() if p.vary and p.tie is None)-set(freed(x)), [(q.code,q.where) for q in x.diagnostics])
