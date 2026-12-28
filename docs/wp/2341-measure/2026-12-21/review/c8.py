from lib import *
from pathlib import Path
from rietx.viz import compare as C
D=Path(W)/"tests/data"; warnings.simplefilter("ignore")
key,pre=sys.argv[1:3]; std=next(s for s in C.STANDARDS if s.key==key)
def mk():
    inp=std.build(D); return inp,rx.Refinement(inp.structure,inp.instrument)
def go(tag,plan=None,closing=False):
    inp,r=mk()
    if plan is None: r.use_preset(pre); x=r.fit(inp.data,two_theta_limits=inp.two_theta_limits)
    else: x=r.fit(inp.data,plan=plan,two_theta_limits=inp.two_theta_limits)
    show(f"{key} {tag}",x,r); return {p.path:p for p in x.parameters if p.vary},r,inp
def cmp(a,b): 
    l=sorted(((abs(a[k].value-b[k].value)/b[k].stderr,k,a[k].value,b[k].value,b[k].stderr) for k in b if k in a and b[k].stderr),reverse=True)[:5]
    for q in l: print("    %.2f esd %s %.6g vs %.6g (esd %.2g)"%q)
T=PLAN_PRESETS[pre]()
c=PLAN_PRESETS[pre](); c.closing_window_tol=1e-3
best,_,_=go("plan+closing",c)
f,r,inp=go("flags"); cmp(f,best)
p,_,_=go("plan",T); cmp(p,best)
geo=inp.instrument; tb=r._table_for(r.structure)
t=PLAN_PRESETS[pre](); t.stages=[s for s in t.stages if tb.would_free(s.turn_on)]
q,_,_=go("plan minus empty stages",t); cmp(q,f)
x=r.fit(inp.data,two_theta_limits=inp.two_theta_limits); show("flags refit",x,r); cmp({p.path:p for p in x.parameters if p.vary},best)
