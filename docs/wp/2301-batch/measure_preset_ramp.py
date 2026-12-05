"""WP-2301: the ``series_sample_refine`` preset on the real CuCr2O4 ramp.

Run from the repository root:

    .venv/bin/python docs/wp/2301-batch/measure_preset_ramp.py

The series, the models and the instrument are WP-2081's
(``docs/wp/2081-batch/measure_real_ramp.py``, imported here): 17 APS 11-BM
patterns of CuCr2O4 + CuO, 6.8 to 288.7 K, development data, with the
instrument from the tutorial's own ``.prm``.  Two chains:

- ``preset``: all 17 frames under ``plan="series_sample_refine"``.
- ``preset_short``: the four frames from 99 to 134 K, started cold from the
  CIF at 99 K, the chain ``tests/test_sequential_acceptance.py`` runs.  Series
  rule 3 says it gives the same values as the long chain's frames.

What is independent of rietx (``tests/data/README.md``, Suchomel et al.
2012): b = c in truth above about 130 K.  "Closes" means |b - c| under
0.0001 A, WP-2081's reading.  No Rwp is used as evidence.

Writes ``preset_ramp.json`` beside this file; ``--report`` reprints it.
"""

from __future__ import annotations

import importlib.util
import json
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "measure_real_ramp", HERE.parent / "2081-batch" / "measure_real_ramp.py")
ramp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ramp)
rx = ramp.rx

SHORT = (95.0, 135.0)


def closes(rows) -> str:
    """The pair of temperatures |b - c| closes between, as WP-2081 reads it."""
    for before, after in zip(rows, rows[1:]):
        if abs(after["b"][0] - after["c"][0]) < 1e-4 <= abs(before["b"][0] - before["c"][0]):
            return f"{before['T']:.1f} and {after['T']:.1f} K"
    return "nowhere"


def main() -> None:
    saved = HERE / "preset_ramp.json"
    if "--report" in sys.argv:
        routes = json.loads(saved.read_text(encoding="utf-8"))["routes"]
    else:
        t0 = time.time()
        paths = sorted(ramp.DATA.glob("OH_*.fxye"))
        patterns = [rx.read_pattern(p) for p in paths]
        temps = [ramp.temperature(p) for p in paths]
        keep = [k for k, t in enumerate(temps) if SHORT[0] <= t <= SHORT[1]]
        routes = [ramp.run("preset", "series_sample_refine", patterns, temps),
                  ramp.run("preset_short", "series_sample_refine",
                           [patterns[k] for k in keep], [temps[k] for k in keep])]
        record = {"platform": f"{platform.system()} {platform.machine()}",
                  "python": platform.python_version(), "rietx": rx.__version__,
                  "venv": "worktree .venv, [dev]", "routes": routes,
                  "seconds": round(time.time() - t0, 1)}
        saved.write_text(json.dumps(record, indent=1), encoding="utf-8")
    ramp.report(routes[0])  # the short chain has no frame above 160 K to report
    for route in routes:
        print(f"  b - c closes between {closes(route['rows'])}")
        print("  b - c by frame (1e-4 A): " + ", ".join(
            f"{r['T']:.0f} K {1e4 * (r['b'][0] - r['c'][0]):+.1f}" for r in route["rows"]))
    long = {round(r["T"], 1): r for r in routes[0]["rows"]}
    for r in routes[1]["rows"]:
        twin = long[round(r["T"], 1)]
        print(f"  short vs long at {r['T']:.1f} K: b {r['b'][0] - twin['b'][0]:+.2e} A, "
              f"c {r['c'][0] - twin['c'][0]:+.2e} A")


if __name__ == "__main__":
    main()
