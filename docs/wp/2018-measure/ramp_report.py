"""Print § Measured's ramp numbers from ``ramp_results.jsonl`` (WP-2018, task 3).

usage (repo root): python docs/wp/2018-measure/ramp_report.py [results.jsonl]

The intensity lines need the files ``ramp.py`` wrote under ``$WP2018_OUT``.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from common import OUT

FLOOR = 1e-10            # LEBAIL_INTENSITY_FLOOR


def shift(a, b):
    """The largest move of any value both arms give an esd, in the larger plain esd."""
    best = (0.0, None, None)
    for fa, fb in zip(a, b, strict=True):
        for p, (v, e) in fa["values"].items():
            w, f = fb["values"][p]
            if e and f:
                best = max(best, (abs(v - w) / max(e, f), p, fa["frame"]),
                           key=lambda t: t[0])
    return best


def acted(rows):
    """Per stage: how many frames held, released, collapsed or reset, and what."""
    out: dict = {}
    for r in rows:
        for s in r["acted"]:
            for kind in ("held", "released", "collapsed", "cell_reset"):
                if s[kind]:
                    key = f"{s['stage']}.{kind}"
                    out.setdefault(key, {}).setdefault(tuple(sorted(s[kind])), []).append(r["frame"])
    return {k: {", ".join(p): len(f) for p, f in v.items()} for k, v in out.items()}


def minor_support(rows, scale):
    """The least scale / esd along the ramp."""
    z = [(r["values"][scale][0] / r["values"][scale][1], r["frame"])
         for r in rows if r["values"][scale][1]]
    return min(z) if z else None


def intensities(arm, base):
    """Reflections on the floor, and the largest share of a frame's total
    intensity one reflection moved between the two arms."""
    a, b = (json.loads((OUT / f"ramp_{x}_intensities.json").read_text(encoding="utf-8"))
            for x in (arm, base))
    floored, worst = {}, (0.0, None, None)
    for f in a:
        ia, ib = ({tuple(h): v for h, v in x[f]} for x in (a, b))
        floored[f] = sum(v <= FLOOR for v in ia.values())
        total = sum(ib.values())
        for h in ia.keys() & ib.keys():
            worst = max(worst, (abs(ia[h] - ib[h]) / total, h, f), key=lambda t: t[0])
    return floored, worst


def main(path):
    arms = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if "error" in rec:
            print(rec["arm"], rec["error"])
        elif "arm" in rec:
            arms[rec["arm"]] = rec["frames"]
    for arm, rows in arms.items():
        base = ("lebail_carry" + ("_back" if arm.endswith("_back") else "")
                if arm.startswith("lebail_")
                else "absent_default" if arm.startswith("absent_") else "default")
        print(f"\n{arm}: {len(rows)} frames, statuses {sorted({r['status'] for r in rows})}, "
              f"rungs {sorted({r['rung'] for r in rows})}, "
              f"iterations {sum(r['iterations'] for r in rows)}")
        print("  acted:", acted(rows) or "nothing")
        for ph in (1, 2):
            if f"phases.{ph}.scale" in rows[0]["values"]:
                print(f"  phase {ph} least scale/esd:", minor_support(rows, f"phases.{ph}.scale"),
                      " a:", min(r["values"][f"phases.{ph}.cell.a"][0] for r in rows), "to",
                      max(r["values"][f"phases.{ph}.cell.a"][0] for r in rows))
        codes: dict = {}
        for r in rows:
            for c in r["codes"]:
                codes[c] = codes.get(c, 0) + 1
        print("  codes:", codes)
        if arm != base and base in arms:
            z, p, f = shift(rows, arms[base])
            same = all(r["values"] == q["values"] and r["acted"] == q["acted"]
                       for r, q in zip(rows, arms[base], strict=True))
            print(f"  against {base}: identical {same}; largest move {z:.3g} esd ({p}, {f})")
        if arm.startswith("lebail_"):
            floored, worst = intensities(arm, base)
            print(f"  on the floor per frame: {list(floored.values())}; largest intensity "
                  f"move {worst[0]:.3g} of the frame's total ({worst[1]}, {worst[2]})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "ramp_results.jsonl")
