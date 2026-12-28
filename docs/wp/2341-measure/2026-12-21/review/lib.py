import sys, warnings, os
W="Code/rietx/.claude/worktrees/wp2341-refinement-flags-plans-600be6"
sys.path.insert(0,W)
import numpy as np, rietx as rx
from rietx import *
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.strategy.staged import plan_from_flags, PARAMETER_FAMILY_ORDER, PLAN_PRESETS, RefinementPlan, Stage
from tests.test_refine_synthetic import *
from tests.test_schemas import make_lab6
from tests.test_fit_from_flags import _caf2
def vals(ref):
    t=ref._table_for(ref.structure); return {e.path:e.value for e in t.entries}
def freed(r): return sorted(p.path for p in r.parameters if p.vary)
def show(tag,r,ref=None):
    print(tag,r.status,"rwp %.5f chi2 %.4f"%(r.statistics.rwp,r.statistics.gof**2),"n",len(freed(r)),"stages",[s.name for s in r.stages], "refit",getattr(ref,"_refit_how",None),flush=True)
def moved(a,b): return sorted(p for p in a if p in b and a[p]!=b[p])
def tryit(tag,f):
    try:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always"); x=f()
        for m in w: print("   WARN",tag,str(m.message)[:300])
        return x
    except Exception as e:
        print("  RAISED",tag,type(e).__name__,str(e)[:700],flush=True)
caf2=_caf2
