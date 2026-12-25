"""Tabulate probe2.py's rows: mean over seeds per case and arm (max for overshoot)."""
import json, sys, statistics as st

rows = [json.loads(line) for f in sys.argv[1:] for line in open(f, encoding="utf-8")]
for r in rows:
    if "error" in r:
        print("ERR", r["case"], r["seed"], r["arm"], r["error"][:150])
arms = list(dict.fromkeys(r["arm"] for r in rows))
COLS = [("d_La", "mean", 3), ("d_B", "mean", 3), ("z_La", "mean", 1), ("z_B", "mean", 1),
        ("scale_pct", "mean", 2), ("rwp", "mean", 2), ("bkg_err_pct", "mean", 1),
        ("overshoot_pct", "mean", 1), ("overshoot_pct", "max", 1), ("truth_overshoot_pct", "max", 1),
        ("worst_absorption", "mean", 2), ("point_z_min", "mean", 1),
        ("point_z_median", "mean", 1), ("point_z_below_3", "mean", 1)]
for case in ("sharp", "broad"):
    R0 = [r for r in rows if r["case"] == case and "error" not in r]
    if not R0:
        continue
    print(f"\n{case}: arm | " + " | ".join(f"{c}:{h}" for c, h, _ in COLS))
    for a in arms:
        R = [r for r in R0 if r["arm"] == a]
        if not R:
            continue
        cells = []
        for c, how, p in COLS:
            v = [r.get(c) for r in R if r.get(c) is not None]
            cells.append("-" if not v else f"{(max(v) if how == 'max' else st.mean(v)):+.{p}f}")
        print(f"  {a:18s} | " + " | ".join(cells) + f"  (n={len(R)})")
