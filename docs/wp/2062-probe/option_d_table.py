"""The per-symmetry table for option D against main (WP-2062, 10th session).

Reads ``optd_<case>.jsonl`` from two output directories written by
``option_d.py`` (one run under main's venv, one under the branch's) and prints,
per case: the cell's rms error over its esd and in ppm against the generating
cell (synthetic) or the reference (``range_cut.REFERENCE``), the median esd in
ppm, the paired shift D − main over main's esd (mean and largest |·|), the
evaluations, the off-data ratio and the warning-level codes.

    python docs/wp/2062-probe/option_d_table.py <main_out_dir> <d_out_dir>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np


def rows(d):
    out = {}
    for f in Path(d).glob("optd_*.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("variant") is None:
                out[(r["case"], r["seed"])] = r     # the last run of a key wins
    return out


def main(dm, dd):
    m, d = rows(dm), rows(dd)
    cases = sorted({c for c, _ in m} | {c for c, _ in d})
    print(f"{'case':18} {'n':>2} {'z_rms m':>8} {'z_rms D':>8} {'ppm m':>7} {'ppm D':>7} "
          f"{'esd m':>7} {'esd D':>7} {'shift mean':>10} {'shift max':>9} {'eval m':>7} "
          f"{'eval D':>7} {'off m':>7} {'off D':>7}  codes m | D")
    for c in cases:
        keys = sorted(k for k in m if k[0] == c and k in d)
        if not keys:
            continue
        zm, zd, pm, pd, em, ed, sh, nm, nd, om, od = ([] for _ in range(11))
        cm, cd = {}, {}
        for k in keys:
            a, b = m[k], d[k]
            for p, ea in a["err"].items():
                eb = b["err"].get(p)
                if eb is None or ea["z"] is None or eb["z"] is None:
                    continue
                zm.append(ea["z"])
                zd.append(eb["z"])
                pm.append(ea["ppm"])
                pd.append(eb["ppm"])
            for p, (va, sa) in a["cell"].items():
                vb, sb = b["cell"].get(p, (None, None))
                if vb is None or not sa:
                    continue
                if p in "abc":           # the median esd is the lengths', in ppm
                    em.append(1e6 * sa / abs(va))
                    if sb:
                        ed.append(1e6 * sb / abs(vb))
                sh.append((vb - va) / sa)
            nm.append(a["n_eval"])
            nd.append(b["n_eval"])
            if a.get("off_over_median") is not None:
                om.append(a["off_over_median"])
            if b.get("off_over_median") is not None:
                od.append(b["off_over_median"])
            for code, n in a["codes"].items():
                cm[code] = cm.get(code, 0) + n
            for code, n in b["codes"].items():
                cd[code] = cd.get(code, 0) + n

        def rms(v):
            return float(np.sqrt(np.mean(np.square(v)))) if v else float("nan")

        def med(v):
            return float(np.median(v)) if v else float("nan")

        sh = np.asarray(sh, dtype=float)
        print(f"{c:18} {len(keys):>2} {rms(zm):8.2f} {rms(zd):8.2f} {rms(pm):7.1f} {rms(pd):7.1f} "
              f"{med(em):7.1f} {med(ed):7.1f} {float(np.mean(np.abs(sh))) if sh.size else 0:10.3f} "
              f"{float(np.max(np.abs(sh))) if sh.size else 0:9.3f} {med(nm):7.0f} {med(nd):7.0f} "
              f"{max(om) if om else float('nan'):7.0f} {max(od) if od else float('nan'):7.0f}  "
              f"{_codes(cm)} | {_codes(cd)}")


def _codes(c):
    keep = {k: v for k, v in c.items() if k not in ("PAWLEY_OVERLAP_UNRESOLVED",
                                                    "PAWLEY_OFF_DATA_RIDGED")}
    return ",".join(f"{k}:{v}" for k, v in sorted(keep.items())) or "-"


if __name__ == "__main__":
    main(*sys.argv[1:3])
