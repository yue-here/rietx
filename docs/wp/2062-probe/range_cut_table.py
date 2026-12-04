"""Tables from ``range_cut.py``'s JSON lines (WP-2062, 9th session).

    .venv/bin/python docs/wp/2062-probe/range_cut_table.py [OUT_DIR]

Three tables.  ``census``: per case, the fraction of on-data Pawley columns in
an overlap group, by tenth of the range, and the computed cut.  ``lam``: per
case, λ and range, the cell's error against its truth in esd (rms over the
cell's free lengths and angles, then over seeds), the median relative esd in
ppm, convergence, the largest off-data intensity over the on-data median, and
the codes.  ``cut``: per case at λ 1, the cell's rms error in ppm and its
median esd in ppm for every upper limit, against the full range.  On a real
case with no reference, a row is read against the full-range λ 1 fit: the
shift over that fit's esd.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else
           Path.home() / ".cache/ghostshift/rietx/wp-2062-range/out")
LEN = ("a", "b", "c")


def rows():
    for f in sorted(OUT.glob("range_*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            yield json.loads(line)


def main():
    fits, cen = defaultdict(list), defaultdict(list)
    for r in rows():
        if r.get("kind") == "census":
            cen[r["case"]].append(r)
        else:
            fits[r["case"]].append(r)

    print("## census (fraction of on-data columns grouped, per tenth of the range)")
    for case, cs in sorted(cen.items()):
        c = cs[0]
        cuts = [x["cut"] for x in cs]
        print(f"{case:18s} n_on {c['n_on']:5d} grouped {c['frac_grouped']:.2f} "
              f"range {c['lo']:.1f}-{c['hi']:.1f} cut {', '.join('none' if u is None else f'{u:.1f}' for u in cuts)}")
        print("   ", " ".join("-" if f is None else f"{f:.2f}" for _a, _n, f in c["curve"]))

    print("\n## lam (z = error/esd, rms over cell params then seeds; esd median ppm)")
    for case, fs in sorted(fits.items()):
        base = {r["seed"]: r for r in fs if r.get("lam") == 1.0 and r.get("range") == "full"
                and "cell" in r}
        for rng in ("full", "cut"):
            for lam in (0.0, 0.01, 0.1, 1.0):
                sel = [r for r in fs if r.get("lam") == lam and r.get("range") == rng]
                if not sel:
                    continue
                errs = [r for r in sel if "error" in r]
                ok = [r for r in sel if "cell" in r]
                z, zmean_a, esd_ppm, shift = [], [], [], []
                for r in ok:
                    if r["err"]:
                        z.extend(v["z"] for v in r["err"].values() if v["z"] is not None)
                        if "a" in r["err"]:
                            zmean_a.append(r["err"]["a"]["z"])
                    else:
                        b = base.get(r["seed"])
                        if b:
                            for k, (v, e) in r["cell"].items():
                                be = b["cell"][k][1]
                                if be:
                                    shift.append((v - b["cell"][k][0]) / be)
                    for k, (v, e) in r["cell"].items():
                        if k in LEN and e:
                            esd_ppm.append(1e6 * e / v)
                conv = sum(r["converged"] for r in ok)
                offm = [r["off_over_median"] for r in ok if r["off_over_median"] is not None]
                codes = defaultdict(int)
                for r in ok:
                    for k, v in r["codes"].items():
                        if k != "PAWLEY_OVERLAP_UNRESOLVED":
                            codes[k] += 1
                upper = ok[0]["upper"] if ok else None
                zs = (f"rms z {np.sqrt(np.mean(np.square(z))):5.2f} mean z(a) "
                      f"{np.mean(zmean_a):+5.2f}" if z else
                      f"shift/esd max {np.max(np.abs(shift)):5.2f}" if shift else "")
                print(f"{case:18s} {rng:4s} to {upper!s:8s} lam {lam:<5} n {len(ok)} conv {conv} "
                      f"{zs} esd {np.median(esd_ppm) if esd_ppm else float('nan'):7.1f} ppm "
                      f"off/med {max(offm) if offm else float('nan'):9.3g} "
                      f"codes {dict(codes)} errors {len(errs)}")

    print("\n## cut at lam 1 (rms error ppm over lengths and seeds; median esd ppm; rms z)")
    for case, fs in sorted(fits.items()):
        groups = defaultdict(list)
        for r in fs:
            if r.get("lam") == 1.0 and "cell" in r:
                groups[r["range"]].append(r)
        for rng in ["full", "cut"] + sorted(k for k in groups if k.startswith("sweep")):
            sel = groups.get(rng, [])
            if not sel:
                continue
            ppm = [v["ppm"] for r in sel for k, v in r["err"].items() if k in LEN]
            z = [v["z"] for r in sel for k, v in r["err"].items() if v["z"] is not None]
            esd = [1e6 * e / v for r in sel for k, (v, e) in r["cell"].items() if k in LEN and e]
            print(f"{case:18s} {rng:10s} to {sel[0]['upper']:8.3f} "
                  f"rms err {np.sqrt(np.mean(np.square(ppm))) if ppm else float('nan'):7.2f} ppm "
                  f"esd {np.median(esd):7.2f} ppm "
                  f"rms z {np.sqrt(np.mean(np.square(z))) if z else float('nan'):5.2f} "
                  f"grouped {np.mean([r['n_grouped'] / max(r['n_on'], 1) for r in sel]):.2f}")


if __name__ == "__main__":
    main()
