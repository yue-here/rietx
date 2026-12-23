from lib import *
from pathlib import Path
from rietx.viz import compare as C
D=Path(W)/"tests/data"; warnings.simplefilter("ignore")
def sec(s): print("\n##",s,flush=True)
for key in sys.argv[1:]:
    std=next(s for s in C.STANDARDS if s.key==key)
    def mk(f=1.0,z=0.0,w=1.0):
        inp=std.build(D)
        for ph in inp.structure.phases:
            for n in "abc": getattr(ph.cell,n).value*=f
        inp.instrument.profile.w.value*=w
        if z: inp.instrument.zero_shift.value+=z
        return inp,rx.Refinement(inp.structure,inp.instrument)
    print(key, mk()[0].instrument.geometry.kind, [p.path for p in mk()[1].parameters() if p.vary is not None])
    for combo in (["mccusker_structural"],["lab_bragg_brentano"],["mccusker_default","mccusker_structural"],["mccusker_default","lab_bragg_brentano"],["mccusker_default","lab_sample_refine"]):
        for kw in ({},dict(f=1.004,w=4.0)):
            inp,r=mk(**kw); 
            for p in combo: r.use_preset(p)
            t=time.time() if 'time' in globals() else 0
            x=tryit("fl",lambda:r.fit(inp.data,two_theta_limits=inp.two_theta_limits)); x and show(f"{key} {kw} flags {combo}",x,r)
            x and print("   diag",sorted({q.code for q in x.diagnostics if q.level!="info"}), "zero&disp free:",[p for p in freed(x) if p.endswith(("zero_shift","displacement"))])
            if len(combo)==1:
                inp,r=mk(**kw); y=tryit("pl",lambda:r.fit(inp.data,plan=combo[0],two_theta_limits=inp.two_theta_limits)); y and show(f"{key} {kw} plan {combo}",y,r)
                x and y and print("   same set",freed(x)==freed(y))
