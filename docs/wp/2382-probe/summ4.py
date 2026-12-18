"""Tabulate probe4: per arm, mean GoF, median reading, points at or below -3,
raw and divided by GoF.  Usage: python summ4.py results4.jsonl"""
import json
import sys
from collections import defaultdict

import numpy as np

rows = defaultdict(list)
for line in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(line)
    rows[(r["case"], r["arm"])].append(r)
print("| Case | Arm | GoF | Median reading | Below -3 (of 12) | Median / GoF | Below -3 after / GoF |")
print("|---|---|---|---|---|---|---|")
for (case, arm), rs in rows.items():
    g = np.mean([r["gof"] for r in rs])
    raw = np.concatenate([r["reads"] for r in rs])
    sc = np.concatenate([np.asarray(r["reads"]) / r["gof"] for r in rs])
    n = len(rs)
    print(f"| {case} | {arm} | {g:.2f} | {np.median(raw):+.1f} | {np.sum(raw <= -3) / n:.1f} "
          f"| {np.median(sc):+.1f} | {np.sum(sc <= -3) / n:.1f} |")
