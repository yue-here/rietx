"""What a file's refine flags change in a fit (WP-2341, task B2).

Run with the tree to read as the one argument and on PYTHONPATH.  The table it
fills is in the WP file, § What the flags change."""
import sys, warnings, time, copy, hashlib
warnings.simplefilter("ignore")
import rietx as rx
print(rx.__file__)
from pathlib import Path
from rietx.io.projects import read_project_model
D = Path(sys.argv[1]) / "tests" / "data"

def free_of(ref):
    return [r.path for r in ref.parameters() if r.vary and r.refinable]

def run(name, make, limits, params, stated):
    s, ins, data = make()
    kw = {"two_theta_limits": limits} if limits else {}
    ref = rx.Refinement(copy.deepcopy(s), copy.deepcopy(ins), history=False)
    free = free_of(ref)
    struct = [p for p in free if p.startswith("phases.")]
    print(f"== {name}: set to refine after reading: {len(free)} ({len(struct)} on the phases); stated {stated}")
    def go(label, plan, extra):
        ref = rx.Refinement(copy.deepcopy(s), copy.deepcopy(ins), history=False)
        if extra: ref.set_vary(extra, True)
        t = time.perf_counter()
        try:
            r = ref.fit(data, plan=plan, telemetry=False, **kw)
        except Exception as e:
            print(f"  {label}: {type(e).__name__}: {str(e)[:170]}"); return
        fp = sorted(p.path for p in r.parameters if p.vary)
        vals = {p.path: (p.value, p.stderr) for p in r.parameters}
        c = ref.fitted_structure.phases[0].cell
        print(f"  {label}: {r.status if hasattr(r,'status') else ''} Rwp {r.statistics.rwp:.5f} gof {r.statistics.gof:.3f} n_free {r.statistics.n_free_parameters} "
              f"[{hashlib.md5(' '.join(fp).encode()).hexdigest()[:6]}] {time.perf_counter()-t:.1f}s cell {c.a.value:.5f} {c.b.value:.5f} {c.c.value:.5f} "
              f"esd_a {vals.get('phases.0.cell.a',(0,None))[1]} errors {[d.code for d in r.diagnostics if d.level=='error']}")
    go("fit() as read", None, None)
    go("fit(), background set to refine", None, ["instrument.background.*"])
    go("fit(), and the instrument terms the file refines", None, ["instrument.background.*", *params])
    go("mccusker_default", "mccusker_default", None)
    go("mccusker_structural", "mccusker_structural", None)

def fap():
    from tests.test_acceptance_fap import build_fap_inputs, EXP, _HIST
    from rietx.io.projects.gsas import to_structure
    data, held, ins = build_fap_inputs()
    s = to_structure(EXP)
    for f in ("scale", "lor_size", "lor_strain"):
        getattr(s.phases[0], f).value = getattr(held.phases[0], f).value
    return s, ins, data
def pbso4():
    import tests.test_acceptance_pbso4_round_robin as m
    from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
    data = rx.read_pattern(m.GPX, scan=0)
    return to_structure(read_gsas2_gpx(m.GPX)), m._neutron(data), data
def srm():
    import tests.test_acceptance_srm1976a_texture as m
    model = read_project_model(m.TOPAS_INP)
    s = model.to_structure(scale="rietx") if True else None
    return s, m._instrument(), rx.read_pattern(m.PATTERN)
def recipe(n):
    def f():
        r = rx.read_recipe(D / "powderline" / n / "input.json")
        return r.structure, r.instrument, r.pattern
    return f
cases = {
 "FAP.EXP": (fap, (15, 130), ["phases.0.lor_*", "instrument.geometry.sample_displacement"], "28 variables, 21 on the phase plus the scale; Rwp 0.1005; a 9.3717 c 6.8859"),
 "gsas2_pbso4.gpx": (pbso4, None, ["instrument.profile.u","instrument.profile.v","instrument.profile.w","instrument.zero_shift"], "Rwp 0.06171 joint"),
 "srm1976a.inp": (srm, (20.0, 118.6), ["instrument.profile.*","instrument.geometry.sample_displacement"], "TOPAS"),
 "LaB6 recipe": (recipe("example_LaB6"), "r", [], ""),
 "DRX recipe": (recipe("example_DRX_33"), "r", [], ""),
}
for k, (mk, lim, par, st) in cases.items():
    if lim == "r":
        r = rx.read_recipe(D / "powderline" / ("example_LaB6" if "LaB6" in k else "example_DRX_33") / "input.json"); lim = r.limits
    try: run(k, mk, lim, par, st)
    except Exception as e: print("==", k, type(e).__name__, str(e)[:250])
