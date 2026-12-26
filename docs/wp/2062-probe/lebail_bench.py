"""Le Bail against Pawley from ordinary starts (WP-2062, 21st session).

    python lebail_bench.py ARMS OUT.jsonl k n [cases] [starts]   # fit cases k mod n
    python lebail_bench.py rates OUT.jsonl                       # count the lost and the off

ARMS is a comma list of ``ref`` (the Rietveld or planted cell), ``pw`` (Pawley),
``lb1`` and ``lb10`` (Le Bail at one and ten passes).  Starts: ``preset``,
``sharp`` and ``broad`` widths and ``bkg0``, a background from zero, each with
the cell 0.1 % long, and ``cell3``, 0.3 % long.  A fit is lost at over 3 times
the pattern's best Pawley Rwp, and off where a is over 2 esd from that fit's or
the fit is lost.  The data are ``tests/data``'s: development data throughout.
"""
import json
import pathlib
import sys
import time
import warnings

import numpy as np

import rietx as rx
from rietx.schemas.structure import lebail_scaffold
from rietx.viz import compare as C

warnings.filterwarnings("ignore")
D = pathlib.Path(__file__).resolve().parents[3] / "tests" / "data"
ZERO="instrument.zero_shift"; DISP="instrument.geometry.sample_displacement"
def plan(pos=ZERO, axial=True, passes=1):
    p=rx.RefinementPlan.pawley_default()
    next(s for s in p.stages if s.name=="zero").turn_on=[pos] if pos else []
    if axial: p.stages.append(rx.Stage("axial",["instrument.geometry.axial_sl"],tie_axial_ratios="auto"))
    p.lebail_passes=passes
    return p
def scaf(*ph):
    s=lebail_scaffold(ph[0][0],ph[0][1],name=ph[0][2])
    for p in ph[1:]: s.phases+=lebail_scaffold(p[0],p[1],name=p[2]).phases
    return s
def std(key):
    def f():
        i=C.STANDARD_BY_KEY[key].build(D)
        geo=i.instrument.geometry.kind; bb=geo=="bragg_brentano"
        s=scaf(*[(p.space_group,[getattr(p.cell,k).value for k in ("a","b","c","alpha","beta","gamma")],p.name) for p in i.structure.phases])
        ins=(rx.Instrument.bragg_brentano(radiation="CuKa",monochromator_two_theta=26.6) if bb else rx.Instrument.debye_scherrer(i.instrument.source.lines[0].wavelength.value))
        def ref():
            r=rx.Refinement(i.structure,i.instrument); q=r.fit(i.data,plan=i.plan,two_theta_limits=i.two_theta_limits,telemetry=False)
            return {p.path:(p.value,p.stderr) for p in q.parameters if ".cell." in p.path}
        return i.data,s,ins,i.two_theta_limits,ref
    return f
def simple(file,ins,lim,*ph,ref=None):
    def f(): return rx.read_pattern(D/file),scaf(*ph),ins(),lim,(lambda: ref or {})
    return f
BB=lambda: rx.Instrument.bragg_brentano(radiation="CuKa",monochromator_two_theta=26.6)
DS=lambda w: (lambda: rx.Instrument.debye_scherrer(w))
NE=lambda w: (lambda: rx.Instrument.constant_wavelength_neutron(w))
c90=(90,90,90); h=(90,90,120)
CASES={k:std(k) for k in ("srm660c","corundum","zincite","fluorite","brucite","fap","nac","lab6_capillary")}
CASES.update({
 "si640c":simple("11BM_Si640c.xy",DS(.4123),(5,48),("F d -3 m:2",(5.4312,)*3+c90,"Si")),
 "lab6cbn":simple("11BM_LaB6_cBN_mg2044.xye",DS(.41368),(5.1,49.9),("P m -3 m",(4.1569,)*3+c90,"LaB6"),("F -4 3 m",(3.6155,)*3+c90,"cBN")),
 "magnetite":simple("qarr/magnetit.prn",BB,(15,150),("F d -3 m:2",(8.396,)*3+c90,"Fe3O4")),
 "zircon":simple("qarr/zircon.prn",BB,None,("I 41/a m d:2",(6.607,6.607,5.982)+c90,"ZrSiO4")),
 "xpert":simple("srm1976a_corundum_xpert.xy",BB,None,("R -3 c:H",(4.7588,4.7588,12.993)+h,"Al2O3")),
 "lamno3":simple("gsas2_bt1_lamno3_50K.gsas",NE(1.5403),None,("P n m a",(5.7327,7.6738,5.5354)+c90,"LaMnO3")),
 "cpd1b":simple("qarr/cpd-1b.prn",BB,None,("R -3 c:H",(4.7588,4.7588,12.993)+h,"Al2O3"),("P 63 m c",(3.2498,3.2498,5.2066)+h,"ZnO"),("F m -3 m",(5.4631,)*3+c90,"CaF2")),
 "yig":simple("d1b_co3o4_quench/standard_YIG_300K_1.dat",NE(2.52),(15,128),("I a -3 d",(12.376,)*3+c90,"YIG")),
 "co3o4":simple("d1b_co3o4_quench/1173q-300K.dat",NE(2.52),(15,128),("F d -3 m:2",(8.084,)*3+c90,"Co3O4")),
})
for n in ("00","19","30","38","45","53"):
    CASES["oh"+n]=simple(f"seqrefine_cucr2o4/OH_{n}.fxye",DS(.413263),(4,26),("I 41/a m d:2" if n in ("53",) else "F d d d:2",((6.03,6.03,7.78) if n=="53" else (8.53,8.53,7.78))+c90,"CuCr2O4"))
def synth(kind):
    """A calculated Rietveld pattern with Poisson noise and a planted cell."""
    def f():
        T=D; seed=11
        if kind=="syn_cor":   # lab doublet, sizeable width
            i=C.STANDARD_BY_KEY["corundum"].build(D); lim=None; tt=np.arange(20,140,.02); true=(4.7600,4.7600,12.9950); sg="R -3 c:H"; ang=h; peak=8000; bk=300.
        elif kind=="syn_fap":
            i=C.STANDARD_BY_KEY["fap"].build(D); tt=np.arange(15,130,.02); true=(9.3720,9.3720,6.8860); sg="P 63/m"; ang=h; peak=3000; bk=150.
        elif kind=="syn_cap": # capillary, low counts, tetragonal
            i=C.STANDARD_BY_KEY["nac"].build(D); tt=np.arange(3,24,.002); true=(10.2500,)*3; sg="I 21 3"; ang=c90; peak=400; bk=30.
        st=i.structure.model_copy(deep=True); st.phases=st.phases[:1]; ph=st.phases[0]
        for k,v in zip("abc",true): getattr(ph.cell,k).value=v
        ins=i.instrument.model_copy(deep=True)
        pr=ins.profile
        if kind=="syn_cap": vals=(0,0,4e-5,.004,.02)
        else: vals=(.004,-.003,.004,.01,.05)
        for k,v in zip("uvwxy",vals): getattr(pr,k).value=v
        ins.background=rx.BackgroundChebyshev.with_terms(3); ins.background.coefficients[0].value=0.0
        from rietx.params.vector import ParameterTable; from rietx.model.forward import compile_model
        blank=rx.PatternData(two_theta=tt.tolist(),intensity=np.zeros_like(tt).tolist())
        t=ParameterTable(st,ins); m=compile_model(st,ins,blank,mode="rietveld"); y=m.evaluate(t.decode(t.x0())); y=y*peak/y.max()+bk*(1+.3*np.exp(-(tt-tt[0])/30))
        y=np.random.default_rng(seed).poisson(y).astype(float)
        bb=ins.geometry.kind=="bragg_brentano"
        i2=(rx.Instrument.bragg_brentano(radiation="CuKa",monochromator_two_theta=26.6) if bb else rx.Instrument.debye_scherrer(ins.source.lines[0].wavelength.value))
        return rx.PatternData(two_theta=m.tt.tolist(),intensity=y.tolist()),scaf((sg,true+ang if len(true)==3 else true,kind)),i2,None,(lambda: {"phases.0.cell."+k:(v,0) for k,v in zip("abc",true)})
    return f
for kind in ("syn_cor","syn_fap","syn_cap"): CASES[kind]=synth(kind)
def start(s,ins,d,lim,name):
    s=s.model_copy(deep=True); i=ins.model_copy(deep=True)
    for p in s.phases:
        for k in "abc": getattr(p.cell,k).value*=(1.003 if name=="cell3" else 1.001)
    f={"sharp":1/3,"broad":3}.get(name,1)
    pr=i.profile
    for k,e in (("u",2),("v",2),("w",2),("x",1),("y",1)): getattr(pr,k).value*=f**e
    if name=="bkg0": i.background=rx.BackgroundChebyshev.with_terms(8)
    else: i.background=rx.auto_background(d,kind="chebyshev",two_theta_limits=lim).background
    return s,i
def myplan(ins,passes=1):
    bb=ins.geometry.kind=="bragg_brentano"
    return plan(DISP if bb else ZERO,axial=True,passes=passes)
def arm(a,d,s,i,lim):
    r=rx.Refinement(s,i,history=False); mode="pawley" if a.startswith("p") else "lebail"
    kw=dict(mode=mode,two_theta_limits=lim,telemetry=False)
    p=myplan(i,10 if a.endswith("10") else 1)
    q=r.fit(d,plan=p,**kw)
    m=[x for x in q.diagnostics if x.code=="LEBAIL_ALTERNATION_STOPPED"]
    return q,(m[-1].message if m else "")
def bench():
    arms=sys.argv[1].split(","); out=open(sys.argv[2],"a"); k,n=int(sys.argv[3]),int(sys.argv[4])
    for name in (sys.argv[5].split(",") if len(sys.argv)>5 else list(CASES)[k::n]):
        d,s,ins,lim,ref=CASES[name]()
        if ref is not None and "ref" in arms:
            try: print(json.dumps(dict(case=name,arm="ref",cell=ref())),file=out,flush=True)
            except Exception as e: print(name,"ref",repr(e)[:200])
        for st in (sys.argv[6].split(",") if len(sys.argv)>6 else ("preset","sharp","broad","bkg0")):
            for a in arms:
                if a=="ref": continue
                try:
                    s2,i2=start(s,ins,d,lim,st); t=time.perf_counter(); q,msg=arm(a,d,s2,i2,lim); t=time.perf_counter()-t
                    row=dict(case=name,start=st,arm=a,rwp=q.statistics.rwp,t=t,usable=bool(q.usable),cell={p.path:(p.value,p.stderr) for p in q.parameters if ".cell." in p.path},prof={p.path:(p.value,p.stderr) for p in q.parameters if "profile" in p.path},msg=msg,codes=sorted({x.level+":"+x.code for x in q.diagnostics if x.level!="info"}))
                except Exception as e: row=dict(case=name,start=st,arm=a,err=repr(e)[:300])
                print(json.dumps(row),file=out,flush=True); print(name,st,a,row.get("rwp"),round(row.get("t",0),1),row.get("err",""),flush=True)
def rates():
    R={}
    for l in open(sys.argv[2],encoding='utf-8'):
        r=json.loads(l)
        if r.get('arm') in('pw','lb1','lb10'): R[(r['case'],r.get('start'),r['arm'])]=r
    best={}
    for (c,s,a),r in R.items():
        if a=="pw" and "rwp" in r and (c not in best or r["rwp"]<best[c]["rwp"]): best[c]=r
    K="phases.0.cell.a"
    print(len(best),"patterns")
    tot={}
    for s in ("preset","broad","bkg0","sharp","cell3"):
        cs=[c for c in best if all((c,s,a) in R for a in("pw","lb1","lb10"))]
        line=[s,len(cs)]
        for a in("pw","lb1","lb10"):
            col=off=0
            for c in cs:
                r=R[(c,s,a)]; b=best[c]
                bad="rwp" not in r or r["rwp"]>3*b["rwp"]
                v=r.get("cell",{}).get(K); bv,be=b["cell"][K]
                o=bad or v is None or abs(v[0]-bv)>2*be
                col+=bad; off+=o
                tot.setdefault(a,[0,0,0]); 
            tot[a][0]+=len(cs);tot[a][1]+=col;tot[a][2]+=off
            line+= [a,col,off]
        print(line)
    print(tot)
if __name__=="__main__":
    rates() if sys.argv[1]=="rates" else bench()
