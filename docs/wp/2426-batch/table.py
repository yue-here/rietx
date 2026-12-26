"""python table.py <dir>: the grids as one table: tag, weight, start -> per arm wrong/fits, seconds"""

import glob
import json
import re
import sys
from collections import defaultdict

R = sys.argv[1] + "/"
N = defaultdict(lambda: [0, 0, 0.0, 0, 0])
for f in glob.glob(R + "*.json"):
    tag, key = re.split(r"[\\/]", f)[-1][:-5].split("__")
    if tag in ("r1", "v1"):
        continue
    w = next((x for x in key.split("_") if re.fullmatch(r"0?\.\d+|1\.0", x)), "0.02")
    if tag == "g6":
        w += " " + key.split("_")[-1]
    try:
        J = json.load(open(f))
    except ValueError:
        continue
    for r in J:
        o = r["offs"]
        g = (
            "both"
            if o[0] and any(o[1:])
            else "major"
            if o[0]
            else "minor"
            if any(o[1:])
            else "right"
        )
        n = N[tag, w, g, r["arm"]]
        n[1] += 1
        if "err" in r:
            n[4] += 1
            continue
        m = r["dc"][0] > 0.1
        bad = m or max(r["dc"][1:]) > 0.2
        n[0] += bad
        n[2] += r["s"]
        n[3] += bool(bad and not r.get("codes"))
A = sorted({k[3] for k in N})
for t, w, g in sorted({k[:3] for k in N}):
    print(
        t,
        w,
        g,
        "  ".join(
            f"{a}: {N[t, w, g, a][0]}/{N[t, w, g, a][1]} ({N[t, w, g, a][3]} no code) {N[t, w, g, a][2]:.0f}s"
            + (f" raised {N[t, w, g, a][4]}" if N[t, w, g, a][4] else "")
            for a in A
            if (t, w, g, a) in N
        ),
    )
