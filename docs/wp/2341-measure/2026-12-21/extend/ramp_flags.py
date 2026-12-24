"""The CuCr2O4 ramp (17 frames, APS 11-BM, 6.8 to 288.7 K, development data) as one series.

``plan`` names ``mccusker_default``; ``flags`` sets the same parameters to refine and names no
plan. The instrument file's terms are returned to undecided first, so both routes free them.

    .venv/bin/python docs/wp/2341-measure/2026-12-21/extend/ramp_flags.py plan OUT.json
    .venv/bin/python docs/wp/2341-measure/2026-12-21/extend/ramp_flags.py flags OUT.json
    .venv/bin/python docs/wp/2341-measure/2026-12-21/extend/ramp_flags.py report PLAN.json FLAGS.json
"""
import importlib.util, json, os, sys, time, warnings
os.environ["RIETX_TELEMETRY"] = "0"; warnings.simplefilter("ignore")
if sys.argv[1] == "report":
    a, b = (json.load(open(p)) for p in sys.argv[2:4])
    print(f"seconds: plan {a['s']:.0f}, flags {b['s']:.0f}")
    for x, y in zip(a["rows"], b["rows"], strict=True):
        P, F = x["par"], y["par"]
        worst = max(((abs(F[k][0]-P[k][0])/P[k][1], k) for k in P if k in F and P[k][1]), default=(0, ""))
        gap = [1e3*(r["phases.0.cell.c"][0]-r["phases.0.cell.b"][0]) for r in (P, F)]
        print(f"{x['T']:6.1f} K  Rwp {x['rwp']:.4f} {y['rwp']:.4f}  {x['status']} {y['status']}  c-b {gap[0]:7.3f} {gap[1]:7.3f} mA"
              f"  same_set={set(P)==set(F)} worst {worst[0]:.2f} esd {worst[1]}")
    raise SystemExit
import rietx as rx
spec = importlib.util.spec_from_file_location("ramp", "docs/wp/2081-batch/measure_real_ramp.py")
ramp = importlib.util.module_from_spec(spec); spec.loader.exec_module(ramp)
files = sorted(ramp.DATA.glob("OH_*.fxye"), key=ramp.temperature)
s, i = ramp.models()
ref = rx.Refinement(s, i); ref.set_vary("instrument.*", None); kw = {"plan": "mccusker_default"}
if sys.argv[1] == "flags":
    ref.use_preset("mccusker_default"); kw = {}
t = time.time()
out = rx.SequentialRefinement(ref.structure, ref.instrument).fit([rx.read_pattern(f) for f in files], telemetry=False, **kw)
rows = [{"T": ramp.temperature(f), "status": e.status, "rwp": e.statistics.rwp,
         "par": {k: (p.value, p.stderr) for k, p in ((p.path, p) for p in e.parameters) if p.vary}}
        for f, e in zip(files, out.entries, strict=True)]
json.dump({"s": time.time()-t, "rows": rows}, open(sys.argv[2], "w"))
print(sys.argv[1], round(time.time()-t), [e.status for e in out.entries], out.code_counts)
