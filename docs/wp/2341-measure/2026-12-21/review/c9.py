from lib import *
def sec(s): print("\n##",s,flush=True)
d=synthesize()
r=Refinement(*perturbed_models()); r.use_preset("mccusker_default")
j=rx.JointRefinement(r.structure,[r.instrument,r.instrument.model_copy(deep=True)])
x=j.fit([d,d]); print(type(x).__name__); 
fr=[p.path for p in x.parameters if p.vary]; print(fr)
print([(s.name,s.turn_on) for s in plan_from_flags(fr).stages])
sec("BB default then structural: cell")
from pathlib import Path
from rietx.viz import compare as C
std=next(s for s in C.STANDARDS if s.key=="srm660c")
for combo in (["mccusker_default"],["mccusker_structural"],["mccusker_default","mccusker_structural"]):
    inp=std.build(Path(W)/"tests/data"); r=Refinement(inp.structure,inp.instrument); [r.use_preset(p) for p in combo]; x=r.fit(inp.data,two_theta_limits=inp.two_theta_limits)
    print(combo,[(p.path,round(p.value,6),p.stderr) for p in x.parameters if p.path in("phases.0.cell.a","instrument.zero_shift","instrument.geometry.sample_displacement") and p.vary])
sec("magnetic truth: |m|=4.6, size .30")
from tests.test_magnetic_width import _mnf2,_neutron_data
for sc in (1.0,50.0):
  ins=rx.Instrument.constant_wavelength_neutron(1.5); ins.profile.u.value,ins.profile.w.value=.05,.02
  ph=_mnf2(size=.3); ph.scale.value=sc; d=_neutron_data(ph,ins); d=d[0] if isinstance(d,tuple) else d
  def mk():
    p=_mnf2(moment=(0,0,3.5)); p.scale.value=.6*sc; return Refinement(rx.Structure(phases=[p]),ins.model_copy(deep=True))
  a=mk(); a.use_preset("magnetic_width"); b=mk()
  for n,q,k in (("flags",a,{}),("flags again",a,{}),("plan",b,dict(plan="magnetic_width"))):
    x=q.fit(d,**k); print(sc,n,x.status,"rwp %.4f"%x.statistics.rwp,[(p.path[-12:],round(p.value,4),round(p.stderr or 0,4)) for p in x.parameters if p.vary and "background" not in p.path])
