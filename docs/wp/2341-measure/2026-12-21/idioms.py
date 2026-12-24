"""What each natural flag idiom refines, against what the script says."""
import sys, warnings, fnmatch
from pathlib import Path
import rietx as rx
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.strategy.staged import Stage
D = Path(sys.argv[1]) / "tests/data"
data = rx.read_pattern(D / "11BM_NAC.fxye")
LIM = (2.0, 24.0)
SB = ["phases.*.scale", "instrument.background.*"]
CELL = ["phases.*.cell.*"]
W = ["instrument.profile.w"]
BISO = ["phases.*.atoms.*.biso"]
ZERO = ["instrument.zero_shift"]

def new():
    s = rx.Structure.from_cif(str(D / "cod_1000236.cif"))
    i = rx.Instrument.debye_scherrer(wavelength=0.4139090)
    i.profile.w.value = 2e-5; i.profile.x.value = 2e-3
    i.background = BackgroundChebyshev.with_terms(6)
    return rx.Refinement(s, i)

def fam(p):
    if ".background." in p: return "bkg"
    if ".cell." in p: return "cell"
    if ".biso" in p: return "biso"
    if ".dof." in p: return "coords"
    if p.endswith(".scale"): return "scale"
    return p.replace("instrument.", "")

def show(tag, r, want):
    got = sorted({fam(p.path) for p in r.parameters if p.vary})
    n = sum(1 for p in r.parameters if p.vary)
    codes = sorted({d.code for d in r.diagnostics})
    missing = sorted(set(want) - set(got)); extra = sorted(set(got) - set(want))
    print(f"  {tag}: Rwp={r.statistics.rwp:.4f} {r.status} n={n}\n     asked  {sorted(want)}\n     MISSING {missing}\n     EXTRA   {extra}\n     codes  {codes}")

def case(name, fn):
    print(f"\n## {name}")
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try: fn()
        except Exception as e: print("  RAISED", type(e).__name__, str(e)[:700])
        for x in {str(x.message)[:200] for x in w}: print("  warn:", x)

def fit(ref, **k): return ref.fit(data, two_theta_limits=LIM, telemetry=False, **k)

def c1():
    ref = new(); ref.set_vary(ZERO, False); show("fit()", fit(ref), ["scale","bkg","cell","profile.w"])
def c2():
    ref = new(); ref.set_vary(SB + CELL, True); show("fit()", fit(ref), ["scale","bkg","cell"])
def c3():
    ref = new()
    ref.set_vary(SB, True); show("1 scale+bkg", fit(ref), ["scale","bkg"])
    ref.set_vary(CELL, True); show("2 +cell", fit(ref), ["scale","bkg","cell"])
    ref.set_vary(BISO, True); show("3 +biso", fit(ref), ["scale","bkg","cell","biso"])
def c4():
    ref = new(); ref.set_vary(["*"], False); ref.set_vary(SB + CELL, True); show("fit()", fit(ref), ["scale","bkg","cell"])
def c5():
    ref = new(); ref.set_vary(["*"], False); ref.set_vary(SB + CELL + W + BISO, True); show("fit()", fit(ref), ["scale","bkg","cell","profile.w","biso"])
def c6():
    ref = new(); ref.set_vary(SB + CELL, True)
    show("run_stage([])", ref.run_stage(data, Stage("mine", []), two_theta_limits=LIM, telemetry=False), ["scale","bkg","cell"])
def c7():
    ref = new(); fit(ref); ref.set_vary(CELL, False); show("refit, cell off", fit(ref), ["scale","bkg","zero_shift","profile.w"])
def c8():
    ref = new(); ref.set_vary(SB + CELL, True); show("fit(plan=None)", fit(ref, plan=None), ["scale","bkg","cell"])
for n, f in [("1 fix one parameter, then fit()", c1), ("2 flag a few, then fit()", c2),
    ("3 GSAS-II/FullProf idiom: flag, fit, flag more, fit", c3), ("4 clear all, flag a few, fit()", c4),
    ("5 clear all, flag a few + biso, fit()", c5), ("6 flag a few, run_stage with an empty stage", c6),
    ("7 fit(), switch the cell off, fit()", c7), ("8 flag a few, fit(plan=None)", c8)]:
    case(n, f)
