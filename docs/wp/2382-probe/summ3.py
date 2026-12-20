"""Tabulate probe3.py's rows: mean over seeds per case and arm."""
import json, sys
from collections import defaultdict

import numpy as np

rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
groups = defaultdict(list)
for r in rows:
    groups[(r["case"], r["arm"])].append(r)
print("| Case | Arm | La Biso − true (Å²) | B Biso − true (Å²) | B in esd | Scale error | Rwp | Held points below −3 | Seconds |")
print("|---|---|---|---|---|---|---|---|---|")
for (case, arm), g in groups.items():
    m = lambda k: float(np.mean([r[k] for r in g]))
    b_esd = float(np.mean([r["B_err"] / r["B_esd"] for r in g if r["B_esd"]]))
    print(f"| {case} | {arm} | {m('La_err'):+.3f} | {m('B_err'):+.3f} | {b_esd:+.1f} | "
          f"{100 * m('scale_err'):+.2f} % | {100 * m('rwp'):.2f} % | {m('points_above'):.1f} of 12 | {m('seconds'):.1f} |")
