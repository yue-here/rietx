"""Run test-module builders with every explicit-plan fit twinned by a flag fit."""
from lib import *
import importlib, inspect, signal, time, itertools, copy, traceback
RR=sys.modules["rietx.refine"]
orig=RR.Refinement.fit; busy=[False]; N=[0]
def fit(self,data,*,plan=None,mode="rietveld",**kw):
    if busy[0] or plan is None: return orig(self,data,plan=plan,mode=mode,**kw)
    busy[0]=True
    try:
        try:
            p=RR.resolve_plan(plan,mode,self.instrument.geometry.kind)
            A=self._trial(record=False); B=self._trial(record=False)
            lim={k:v for k,v in kw.items() if k=="two_theta_limits"}
            simple=RefinementPlan(stages=[copy.deepcopy(s) for s in p.stages])
            if any(s.turn_off for s in p.stages) or not p.stages or not any(s.turn_on for s in p.stages): raise StopIteration
            t=B._table_for(B.structure)
            want=[q for q in dict.fromkeys(q for s in p.stages for q in t.would_free(s.turn_on)) if t.setting(q) is None]
            if want: B.set_vary(want,True)
            ra=rb=None
            try: ra=orig(A,data,plan=simple,mode=mode,telemetry=False,**lim)
            except Exception as e: ea=type(e).__name__+": "+str(e)[:160]
            try: rb=orig(B,data,mode=mode,telemetry=False,**lim)
            except Exception as e: eb=type(e).__name__+": "+str(e)[:300]
            N[0]+=1
            special=[s.name for s in p.stages if s.restraint_weight_scale!=1.0 or s.ftol or s.max_iter!=Stage("x",[]).max_iter or s.seed or s.strain_seed]
            if ra is None or rb is None:
                if (ra is None)!=(rb is None): print("  DIFF-RAISE",cur[0],"plan:",ra and ra.status or ea,"| flags:",rb and rb.status or eb,flush=True)
            else:
                ca,cb=ra.statistics.gof**2,rb.statistics.gof**2
                fa,fb=set(freed(ra)),set(freed(rb))
                va={q.path:q for q in ra.parameters if q.vary}; vb={q.path:q for q in rb.parameters if q.vary}
                w=max(((abs(va[k].value-vb[k].value)/va[k].stderr,k) for k in va if k in vb and va[k].stderr),default=(0,""))
                if fa!=fb or abs(ca-cb)>1e-3*ca or ra.status!=rb.status or w[0]>0.5:
                    print("  DIFF",cur[0],mode,"chi2 plan %.5g flags %.5g"%(ca,cb),ra.status,rb.status,"worst %.2f esd %s"%w,"set^",sorted(fa^fb)[:6],"special",special,"| stages",[(s.name,len(s.turn_on)) for s in p.stages],"->",[s.name for s in rb.stages],flush=True)
        except StopIteration: pass
        except Exception as e: print("  HARNESS",cur[0],type(e).__name__,str(e)[:300],flush=True)
    finally: busy[0]=False
    return orig(self,data,plan=plan,mode=mode,**kw)
RR.Refinement.fit=fit
class TO(Exception): pass
def alarm(*a): raise TO()
signal.signal(signal.SIGALRM,alarm)
cur=[""]; T0=time.time()
warnings.simplefilter("ignore")
for modname in sys.argv[1:]:
    m=importlib.import_module("tests."+modname); n0=N[0]; ran=0
    for n,f in list(vars(m).items()):
        if not n.startswith("test_") or not callable(f): continue
        if "fit(" not in (src:=inspect.getsource(f)) and "_fit" not in src: continue
        marks=getattr(f,"pytestmark",[]); g=f
        ps=[k for k in marks if k.name=="parametrize"]; args=[{}]
        try:
            for k in ps:
                names=[a.strip() for a in k.args[0].split(",")] if isinstance(k.args[0],str) else list(k.args[0])
                vs=[getattr(v,"values",v) if hasattr(v,"values") and hasattr(v,"marks") else (v if len(names)>1 else (v,)) for v in k.args[1]]
                args=[{**a,**dict(zip(names,v))} for a in args for v in vs]
        except Exception: continue
        need=set(inspect.signature(f).parameters)
        if any(need-set(a) for a in args): 
            fx=need-set(args[0])
            if fx!={"history"}: continue
        for a in args[:4]:
            if time.time()-T0>420: break
            cur[0]=modname+"::"+n+str({k:str(v)[:20] for k,v in a.items()}); signal.alarm(70)
            try: f(**a); ran+=1
            except TO: print("  timeout",cur[0],flush=True)
            except BaseException as e: print("  testfail",cur[0],type(e).__name__,str(e)[:100].replace("\n"," "),flush=True)
            finally: signal.alarm(0); busy[0]=False
    print(modname,"tests",ran,"twinned fits",N[0]-n0,flush=True)
