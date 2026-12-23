from lib import *
from tests.test_magnetic_width import _mnf2,_neutron_data
def sec(s): print("\n##",s,flush=True)
sec("magnetic width: preset, refit")
ins=rx.Instrument.constant_wavelength_neutron(1.5); ins.profile.u.value,ins.profile.w.value=.05,.02
ph=_mnf2(size=.3,moment=(0,0,4.6)); ph.scale.value=50.
try: d=_neutron_data(ph,ins)
except Exception as e: print("nd",e); d=None
d=d[0] if isinstance(d,tuple) else d
def mk(): 
    p=_mnf2(moment=(0,0,3.5)); p.scale.value=30.; i=ins.model_copy(deep=True); return Refinement(rx.Structure(phases=[p]),i)
r=mk(); print([p.path for p in r.parameters() if p.vary]); 
x=tryit("no preset",lambda:r.fit(d)); 
r=mk(); r.use_preset("magnetic_width"); x=r.fit(d); show("mw flags",x,r); print([(q.code,q.message[:140]) for q in x.diagnostics if "MAG" in q.code or "STAGE" in q.code]); x=r.fit(d); show("refit",x,r); print([(q.code,q.message[:140]) for q in x.diagnostics if "MAG" in q.code or "STAGE" in q.code])
q=mk(); y=q.fit(d,plan="magnetic_width"); show("mw plan",y,q); y=q.fit(d,plan="magnetic_width"); show("mw plan refit",y,q); print([(q.code,q.message[:140]) for q in y.diagnostics if "MAG" in q.code or "STAGE" in q.code])
r=mk(); r.use_preset("magnetic_structural"); x=r.fit(d); show("ms",x,r)
