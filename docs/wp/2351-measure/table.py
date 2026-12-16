import json
import sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
names = list(d)
paths = sorted({k for r in d.values() for k in r if k.startswith(("phases", "instrument"))})
print("case".ljust(14), "status rwp gof infl")
for n in names:
    r = d[n]
    print(n.ljust(14), r["status"], f"{r['rwp']:.4f} {r['gof']:.2f} {r['infl']:.2f}")
print()
print("(fit - truth)/esd".ljust(34), *[n.rjust(12) for n in names])
for p in paths:
    cells = []
    for n in names:
        v = d[n].get(p)
        if v is None or v[1] in (None, 0) or v[2] is None:
            cells.append("-".rjust(12))
        else:
            cells.append(f"{(v[0] - v[2]) / v[1]:12.1f}")
    print(p.ljust(34), *cells)
print("weight fraction (wt%) and esd; shift vs case none in its esd")
base = {q[0]: q[1] for q in d["none"]["qpa"]}
for i, q in enumerate(d["none"]["qpa"]):
    row = []
    for n in names:
        nm, w, e = d[n]["qpa"][i]
        row.append(f"{100*w:6.2f}({100*e:.2f}) {((w-base[nm])/e):5.1f}")
    print(q[0].ljust(10), *row)
print("scale: (fit / truth - 1) in %")
for p in [p for p in paths if p.endswith(".scale")]:
    print(p.ljust(34), *[f"{100 * (d[n][p][0] / d[n][p][2] - 1):12.2f}" for n in names])
