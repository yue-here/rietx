from lib import *
print(rx.__file__)
d=synthesize()
# variables driving scale / cell
def mk(): return Refinement(*perturbed_models())
def base(ref): ref.set_vary(["instrument.background.*","instrument.zero_shift","instrument.profile.*"],True)
r0=mk(); base(r0); r0.set_vary(["phases.*.scale","phases.*.cell.*"],True); res=tryit("direct",lambda:r0.fit(d)); show("direct",res,r0)
for name,path in (("s","phases.0.scale"),("a","phases.0.cell.a")):
    r=mk(); v=vals(r)[path]
    r.add_variable(name,v)
    r.tie(path,"vars."+name) if True else 0
    base(r); r.set_vary([p for p in ("phases.0.scale","phases.0.cell.a") if p!=path],True)
    x=tryit("var None "+name,lambda:r.fit(d))
    if x: show("var UNDECIDED "+name,x,r); print(vals(r)[path])
    r.set_vary("vars.*",True)
    r=mk(); r.add_variable(name,v); r.tie(path,"vars."+name); base(r); r.set_vary([p for p in ("phases.0.scale","phases.0.cell.a") if p!=path]+["vars."+name],True)
    x=tryit("var True "+name,lambda:r.fit(d))
    if x: show("var True "+name,x,r); print([ (s.name,s.freed if hasattr(s,'freed') else '') for s in x.stages])
