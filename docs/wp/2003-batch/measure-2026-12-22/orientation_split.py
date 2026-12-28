"""Does a March r per pattern stay determined for a minor phase or on a short pattern?

A joint fit of calcite, axis (104), at true r 0.80 on a flat plate (Cu) and 1.05 in a
0.8 A capillary.  Below 100 wt% the other phase is fluorite.  Poisson noise, strongest
line 1e4 counts on a background of 100, four seeds.  Each case is fitted per pattern
(the default) and shared, then a few from three starting values of r.  Synthetic.

Usage, from the worktree top level (about 90 s):
  RIETX_TELEMETRY=0 .venv/bin/python docs/wp/2003-batch/measure-2026-12-22/orientation_split.py
orientation_split.txt holds the output of 2026-12-22, Windows, the worktree [dev] venv.
"""
import time
import warnings
import numpy as np
import rietx as rx
from rietx.schemas.structure import PreferredOrientation
warnings.simplefilter("ignore")
p = lambda v, **k: rx.Parameter(value=v, **k)
at = lambda s, x, y, z, b: rx.Atom(label=s, species=s, x=p(x), y=p(y), z=p(z), biso=p(b))
MASS = {"calcite": 6*100.087*367.8, "fluorite": 4*78.07*163.0}   # Z M V

def calcite(scale, r=1.0):
    return rx.Phase(name="calcite", space_group="R -3 c:H",
        cell=rx.Cell(a=p(4.989), b=p(4.989), c=p(17.062), alpha=p(90.), beta=p(90.), gamma=p(120.)),
        scale=p(scale, min=0.), preferred_orientation=PreferredOrientation(axis=(1,0,4), r=p(r, min=1e-6)),
        atoms=[at("Ca",0,0,0,.5), at("C",0,0,.25,.6), at("O",.2578,0,.25,.9)])
def fluorite(scale):
    return rx.Phase(name="fluorite", space_group="F m -3 m", cell=rx.Cell.cubic(5.4631),
        scale=p(scale, min=0.), atoms=[at("Ca",0,0,0,.5), at("F",.25,.25,.25,.7)])
def ins():
    return [rx.Instrument.bragg_brentano(), rx.Instrument.debye_scherrer(0.8)]
RANGES = {"full": [(20,110,.03),(10,60,.015)], "short plate": [(25,40,.03),(10,60,.015)],
          "short plate, 1 line": [(27.5,31.5,.03),(10,60,.015)],
          "both short": [(25,40,.03),(12,20,.015)]}
B = ["phases.*.scale", "instrument.background.*"]
plan = lambda: rx.RefinementPlan(stages=[rx.Stage("scale", B), rx.Stage("cell", B+["phases.*.cell.*"]),
    rx.Stage("po", B+["phases.*.cell.*","phases.*.preferred_orientation.r"])])

def run(w, rng_name, seed, mode, counts=1e4, start=1.0):
    true = (0.80, 1.05)
    k = 1e-3
    sc = w/MASS["calcite"]; sf = (1-w)/MASS["fluorite"]; n = k/max(sc, sf)
    phases = lambda r: ([calcite(sc*n, r)] + ([fluorite(sf*n)] if w < 1 else []))
    g = np.random.default_rng(seed); data = []; facs = []
    for r, i, (a, b, d) in zip(true, ins(), RANGES[rng_name]):
        x = np.arange(a, b, d)
        fx = np.arange(*{0.03:(20,110,.03), .015:(10,60,.015)}[d])
        rf = rx.Refinement(rx.Structure(phases=phases(r)), i, history=False)
        f = counts/np.asarray(rf.predict(fx)).max(); facs.append(f)
        data.append(rx.PatternData(two_theta=x, intensity=g.poisson(100+f*np.asarray(rf.predict(x))).astype(float)))
    dec = rx.Declaration(shared=["phases.*.preferred_orientation.*"]) if mode == "shared" else None
    j = rx.JointRefinement(rx.Structure(phases=phases(start)), ins(), declare=dec)
    for h in range(2):
        for q in range(len(phases(1))):
            j.set_values({f"pattern.{h}.phases.{q}.scale": (sc if q == 0 else sf)*n*facs[h]})
    res = j.fit(data, plan=plan())
    row = {x.path: x for x in res.parameters}
    out = []
    for h in range(2):
        q = row.get(f"pattern.{h}.phases.0.preferred_orientation.r") or row.get("phases.0.preferred_orientation.r")
        s = row.get(f"pattern.{h}.phases.0.scale")
        out.append((q.value if q else np.nan, (q.stderr if q and q.stderr else np.nan),
                    100*(s.value/(sc*n*facs[h])-1) if s else np.nan,
                    100*s.stderr/s.value if s and s.stderr else np.nan))
    codes = {}
    for d in list(res.diagnostics)+[d for x in res.patterns for d in x.diagnostics]:
        hit = any("preferred_orientation" in w_ for w_ in d.where)
        if hit or d.code in ("PHASE_UNCONSTRAINED","PHASE_HELD_IN_PATTERNS","DATA_SUPPORT_LOW"):
            codes[d.code] = [w_ for w_ in d.where][:3]
    return out, codes, res.status

t0 = time.time()
cases = [(1.0,"full"),(.05,"full"),(.03,"full"),(.01,"full"),(1.0,"short plate"),(1.0,"short plate, 1 line"),(1.0,"both short"),(.03,"short plate"),(.01,"short plate")]
for w, rn in cases:
    for mode in ("per pattern", "shared"):
        rs = [run(w, rn, s, mode) for s in range(4)]
        a = np.array([r[0] for r in rs])
        print(f"\n{100*w:g} wt% | {rn} | {mode}  status={sorted({r[2] for r in rs})}")
        for h, nm in enumerate(("plate .80","capil 1.05")):
            v = a[:, h]
            print(f"  {nm}: r {' '.join(f'{x:.3f}({e:.3f})' for x, e in v[:, :2])} | scale err% {' '.join(f'{x:+.1f}({e:.1f})' for x, e in v[:, 2:])}")
        merged = {}
        for r in rs:
            for c, wh in r[1].items(): merged.setdefault(c, []).append(wh)
        for c, wh in merged.items(): print(f"  {c} x{len(wh)}: {wh[0]}")
for w, rn in [(.03,"full"),(.01,"full"),(1.0,"both short"),(1.0,"short plate, 1 line")]:
    print(f"\nstarts | {100*w:g} wt% | {rn}")
    for seed in (0, 2):
        for st in (0.6, 1.0, 1.5):
            o, c, s = run(w, rn, seed, "per pattern", start=st)
            print(f"  seed {seed} start {st}: " + " | ".join(f"r {a:.3f}({b:.3f}) scale {d:+.1f}({e:.1f})%" for a, b, d, e in o), s, c)
print("seconds", round(time.time()-t0))
