from lib import *
import copy
from pathlib import Path
from rietx.viz import compare as C
key=sys.argv[1]; std=next(s for s in C.STANDARDS if s.key==key); D=Path(W)/"tests/data"
def run(which,how,f=1.0,sf=1.0):
    inp=std.build(D); 
    for ph in inp.structure.phases:
        ph.scale.value*=sf
        for n in "abc": getattr(ph.cell,n).value*=f
    ref=rx.Refinement(inp.structure,inp.instrument)
    paths=[]
    if which=="scale": paths=[f"phases.{i}.scale" for i in range(len(inp.structure.phases))]
    if which=="cell": paths=["phases.0.cell.a"]+(["phases.0.cell.c"] if not next(r for r in ref.parameters() if r.path=="phases.0.cell.c").tie else [])
    v=vals(ref)
    if which=="scale":
        ref.add_variable("s",v["phases.0.scale"])
        for p in paths: ref.tie(p,"vars.s",scale=v[p]/v["phases.0.scale"])
        names={"phases.*.scale":["vars.s"]}
    else:
        for p in paths:
            n=p.split(".")[-1]; ref.add_variable(n,v[p]); ref.tie(p,"vars."+n)
        names={"phases.*.cell.*":["vars."+p.split(".")[-1] for p in paths]}
    if how=="flags":
        gl=list(dict.fromkeys(g for s in inp.plan.stages for g in s.turn_on))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore"); ref.set_vary(gl,True); ref.set_vary("vars.*",True)
        r=tryit("",lambda:ref.fit(inp.data,two_theta_limits=inp.two_theta_limits))
    else:
        for s in inp.plan.stages:
            for g,nn in names.items():
                if g in s.turn_on: s.turn_on+=nn
        inp.plan.closing_window_tol=None
        r=tryit("",lambda:ref.fit(inp.data,plan=inp.plan,two_theta_limits=inp.two_theta_limits))
    if r: show(f"{key} {which} {how} f={f} sf={sf}",r,ref)
for which in ("scale","cell"):
    for f,sf in ((1.0,1.0),(1.001,1),(1.0,30.0),(1.0,1/30.)):
        if which=="cell" and sf!=1: continue
        for how in ("plan","flags"): run(which,how,f,sf)
