"""Tabulate probe5: per case and arm, the means over seeds and the held-point
check at a cut.  Usage: python summ5.py results5.jsonl [CUT]

The window study (11 to 121 channels) needs each point's residual, which the
committed results5.jsonl drops for size; probe5.py writes it."""
import json
import sys
from collections import defaultdict

import numpy as np

cut = float(sys.argv[2]) if len(sys.argv) > 2 else -15.0
rows = defaultdict(list)
for line in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(line)
    rows[(r["case"], r["arm"])].append(r)
print(f"| Case | Arm | La Biso − true (Å²) | B Biso − true (Å²) | Scale error | Rwp "
      f"| Lowest reading | Named at {cut:g} (of 12; min-max over seeds) |")
print("|---|---|---|---|---|---|---|---|")
for (case, arm), rs in rows.items():
    def m(k):
        return np.mean([r[k] for r in rs])
    reads = np.array([r["reads"] for r in rs])
    n = (reads <= cut).sum(1)
    print(f"| {case} | {arm} | {m('La_err'):+.3f} | {m('B_err'):+.3f} | "
          f"{100 * m('scale_err'):+.2f} % | {100 * m('rwp'):.2f} % | {reads.min():+.1f} | "
          f"{n.mean():.1f} ({n.min()}-{n.max()}) |")
