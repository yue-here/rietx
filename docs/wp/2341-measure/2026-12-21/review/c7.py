from lib import *
import tests.test_peak_equations as T
warnings.simplefilter("ignore")
pat=T._row_pattern(T.ROW_TCHZ,T.ROW_TRUE); B=T._ROW_B; E=T._ROW_EQ; print(B,E)
W0=float(sys.argv[1]) if len(sys.argv)>1 else 1.0
def mk(w0): s,i=T._row_models(T.ROW_TCHZ,{"u":0.,"v":0.,"w":w0},False); return Refinement(s,i,history=False)
for w0 in (1.0,0.1,0.01,1e-3):
    r=mk(w0); r.set_vary([*B,E+"*","instrument.profile.x"],True); x=r.fit(pat); show(f"w0={w0} flags",x,r)
    for nm,st in {"eq_w,eq":[["w"],["*"]],"one shot":[["*"]]}.items():
        r=mk(w0); pl=[Stage("sb",B)]+[Stage("e%d"%k,[E+g for g in gs]) for k,gs in enumerate(st)]; pl[-1].turn_on.append("instrument.profile.x"); x=r.fit(pat,plan=RefinementPlan(stages=pl)); show(f"   plan {nm}",x,r)
    r=mk(w0); x=r.fit(pat,plan=RefinementPlan(stages=[Stage("sb",B),Stage("x",["instrument.profile.x"]),Stage("e",[E+"*"])])); show("   plan x then eq (= flags order)",x,r)
