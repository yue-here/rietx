"""Tabulate probe.py's rows: mean (sd) over seeds per case and arm."""
import json, sys, statistics as st
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
err = [r for r in rows if "error" in r]
for r in err: print("ERR", r["case"], r["seed"], r["arm"], r["error"][:150])
arms = list(dict.fromkeys(r["arm"] for r in rows))
def m(v): v = [x for x in v if x is not None]; return (st.mean(v), st.stdev(v) if len(v) > 1 else 0, len(v)) if v else None
for case in ("sharp", "broad"):
    print(f"\n{case}: arm | z_La mean (sd) | z_B | dB_La | dB_B | scale % | bkg |err| % | worst R2 | nfev | rwp")
    for a in arms:
        R = [r for r in rows if r["case"] == case and r["arm"] == a and "error" not in r]
        f = lambda k: m([r[k] for r in R])
        def s(k, p=2):
            x = f(k); return "-" if x is None else f"{x[0]:+.{p}f} ({x[1]:.{p}f})"
        print(f"  {a:11s} | {s('z_La')} | {s('z_B')} | {s('d_La',3)} | {s('d_B',3)} | {s('scale_pct')} | {s('bkg_err_pct')} | {s('worst_absorption',3)} | {s('nfev',0)} | {s('rwp')}")
for case in ("sharp", "broad"):
    P = [p for r in rows if r["case"] == case and (p := r.get("points_vs_truth_pct"))]
    flat = [x for p in P for x in p]
    if flat: print(case, "points vs truth %: mean", round(st.mean(flat), 2), "min", min(flat), "max", max(flat))
