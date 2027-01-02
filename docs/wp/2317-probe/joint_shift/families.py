"""The worst departure of each kind of quantity in a results file, arm by arm.

usage: python families.py results/series_cucr2o4.json [MINOR_PHASE_INDEX]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

doc = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
minor = f"phases.{sys.argv[2]}." if len(sys.argv) > 2 else None


def family(path: str) -> str:
    if minor and path.startswith(minor):
        return "minor phase"
    if path.startswith("qpa."):
        return "weight fraction"
    if ".cell." in path:
        return "cell"
    if ".atoms." in path:
        return "atoms"
    return "scale" if path.endswith(".scale") else "profile, shifts, background"


by = {}
for r in doc["runs"]:
    by.setdefault(r["arm"], r)
ref = by.pop("ref")["patterns"]
for arm, r in by.items():
    val, esd = {}, {}
    for k, (a, b) in enumerate(zip(ref, r["patterns"], strict=True)):
        for path, (v0, e0) in a.items():
            if e0 is None or not e0 > 0.0 or b.get(path, (0, None))[1] is None:
                continue
            v, e = b[path]
            f = family(path)
            val[f] = max(val.get(f, (0.0,)), (abs(v - v0) / e0, k, path))
            esd[f] = max(esd.get(f, (0.0,)), (abs(e / e0 - 1.0), k, path))
    print(arm)
    for f in val:
        print(f"   {f:28s} value {val[f][0]:.3f} esd (pattern {val[f][1]}, {val[f][2]})"
              f"   its esd {100 * esd[f][0]:.2f} % (pattern {esd[f][1]}, {esd[f][2]})"
              if len(val[f]) > 1 and len(esd[f]) > 1 else f"   {f:28s} 0")
