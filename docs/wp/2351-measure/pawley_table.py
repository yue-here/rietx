import json
import sys

import numpy as np

d = json.load(open(sys.argv[1], encoding="utf-8"))
base = d["none"]


def index(case):
    pos = {(r[0], r[1], r[2], r[3]): r[4] for r in case["tab"]}
    rows = {}
    for ph, h, k, l_, i, e in case["rows"]:
        key = (ph, h, k, l_)
        if key in pos and e not in (None, "inf", "Infinity") and np.isfinite(float(e)):
            rows[key] = (pos[key], float(i), float(e))
    return rows


b = index(base)
keys = sorted(b, key=lambda k: b[k][0])
tt = np.array([b[k][0] for k in keys])
I0 = np.array([b[k][1] for k in keys])
for name, case in d.items():
    print(name, case["status"], f"rwp {case['rwp']:.4f} infl {case['infl']:.2f}",
          sorted(set(case["codes"])))
print("n reflections with finite esd:", len(keys))
for name, case in d.items():
    if name == "none":
        continue
    c = index(case)
    z, cls = [], []
    for j, k in enumerate(keys):
        if k not in c:
            continue
        p, i, e = c[k]
        z.append((i - b[k][1]) / e)
        others = np.abs(tt - tt[j])
        others[j] = np.inf
        near = others < 0.15
        strong_hi = (others < 0.6) & (tt > tt[j]) & (I0 > 5 * I0[j])
        cls.append("weak-below-strong" if strong_hi.any() else
                   "overlapped" if near.any() else "isolated")
    z, cls = np.array(z), np.array(cls)
    print(f"\n{name}: (I_tail - I_none)/esd_tail")
    for c_ in ("isolated", "overlapped", "weak-below-strong"):
        zz = z[cls == c_]
        if len(zz):
            print(f"  {c_:18s} n={len(zz):3d}  median {np.median(zz):6.1f}  "
                  f"max|z| {np.max(np.abs(zz)):6.1f}  n(|z|>3) {int(np.sum(np.abs(zz) > 3))}")
    rel = []
    for k in keys:
        if k in c and b[k][1] > 0:
            rel.append(c[k][1] / b[k][1] - 1)
    print(f"  relative change: median {100*np.median(rel):.2f} %  "
          f"5-95 % {100*np.percentile(rel, 5):.2f} .. {100*np.percentile(rel, 95):.2f} %")
