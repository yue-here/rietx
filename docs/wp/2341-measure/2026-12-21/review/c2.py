from lib import *
def sec(s): print("\n##",s,flush=True)
d=synthesize(extra_phases=[ (lambda p:(setattr(p.scale,'value',2e-4),p)[1])(caf2())])
def mk(inten=None):
    s,i=perturbed_models(); s.phases.append(caf2()); s.phases[1].scale.value=1e-4
    if inten: s.phases[1].intensities=inten
    return Refinement(s,i)
for inten in (None,"pawley"):
    for mode in ("rietveld","lebail","pawley"):
        for pre in ("mccusker_default","mccusker_structural"):
            sec(f"{inten} {mode} {pre}")
            r=mk(inten); r.use_preset(pre); x=tryit("flags",lambda:r.fit(d,mode=mode)); x and show("flags",x,r)
            q=mk(inten); y=tryit("plan",lambda:q.fit(d,mode=mode,plan=pre)); y and show("plan",y,q)
            if x and y: print("same set",freed(x)==freed(y), set(freed(x))^set(freed(y)))
sec("mode switches")
r=mk(); r.use_preset("mccusker_structural")
for m in ("pawley","lebail","rietveld","pawley","rietveld"):
    x=tryit(m,lambda:r.fit(d,mode=m)); x and show(m,x,r)
q=mk(); y=q.fit(d,plan="mccusker_structural"); show("direct",y,q)
sec("pawley phase undecided scale")
r=mk("pawley"); r.use_preset("pawley_default"); tryit("p",lambda:r.fit(d)); r.set_vary("phases.0.scale",True); x=tryit("p",lambda:r.fit(d)); x and show("p",x,r)
r=mk("pawley"); r.set_vary("phases.1.scale",True); tryit("only fixed flagged",lambda:r.fit(d))
sec("extracted")
r=mk(); r.use_preset("mccusker_default"); r.fit(d)
import inspect
from rietx.schemas import structure as S
print([l for l in inspect.getsource(S).splitlines() if '"extracted"' in l][:12])
sec("lebail with cell flagged, undecided bkg")
r=mk(); r.set_vary("phases.*.cell.*",True); x=tryit("lb",lambda:r.fit(d,mode="lebail")); x and show("lb",x,r); x and print(freed(x), [q.code for q in x.diagnostics])
