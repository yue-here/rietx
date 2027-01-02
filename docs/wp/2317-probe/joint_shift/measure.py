"""R6's bench under the four stopping tests of #2721 (WP-2317).

usage: python measure.py single KEY [KEY ...]   -> results/single_<key>.json
       python measure.py series cucr2o4|cpd1    -> results/series_<name>.json

The fixtures and the two series are ``../r6/measure.py``'s, imported.  The arms
are ``arms.py``'s, run interleaved ``REPEATS`` times (default 2).  Each value and
each esd is compared with the ``ref`` arm's, over that arm's esd.
"""
from __future__ import annotations

import json
import os
import platform
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r6"))
sys.path.insert(0, str(HERE))

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("r6_measure", HERE.parent / "r6" / "measure.py")
r6 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r6)

import arms  # noqa: E402

import rietx as rx  # noqa: E402
import rietx.optimize.lm as lm  # noqa: E402

lm.minimize = r6._ORIG            # undo r6's own spy: arms.py has one
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
_values = r6._values


def values(fit):
    out = _values(fit)
    out["chi2"] = (fit.statistics.chi2, None)
    return out


r6._values = values
r6._arm = lambda plan, arm: plan  # the arm is arms.use's, the plan is as shipped


def compare(ref: dict, got: dict) -> dict:
    """The worst value departure in esds, and the worst change of an esd."""
    worst, where, esd, esd_at = 0.0, None, 0.0, None
    lost = sorted(p for p, (_, e) in ref.items()
                  if e is not None and (p not in got or got[p][1] is None))
    for path, (v0, e0) in ref.items():
        if path not in got or e0 is None or not e0 > 0.0 or got[path][1] is None:
            continue
        v, e = got[path]
        if abs(v - v0) / e0 > worst:
            worst, where = abs(v - v0) / e0, path
        if abs(e / e0 - 1.0) > abs(esd):
            esd, esd_at = e / e0 - 1.0, path
    return {"value_esd": worst, "value_at": where, "esd_change": esd, "esd_at": esd_at,
            "chi2_rel": got["chi2"][0] / ref["chi2"][0] - 1.0, "esd_absent_here": lost}


def run(kind, key, arm):
    arms.use(arm, trace=(arm == "ref"))
    out = (r6.run_single if kind == "single" else r6.run_series)(key, arm)
    out["solves"] = [dict(s) for s in arms.SOLVES]
    out["nfev"] = sum(s["nfev"] for s in arms.SOLVES)
    out["njev"] = sum(s["njev"] for s in arms.SOLVES)
    out["iterations_last"] = sum(s["n_outer"] for s in arms.SOLVES if s["last"])
    out["patterns"] = out.get("patterns") or [out.pop("values")]
    return out


def slim(runs):
    """The first run of each arm, without its trace: repeats gave the same counts."""
    first = {}
    for r in runs:
        first.setdefault(r["arm"], {**r, "solves": [
            {k: v for k, v in s.items() if k != "trace"} for s in r["solves"]]})
    return list(first.values())


def main():
    kind, keys = sys.argv[1], sys.argv[2:]
    repeats = int(os.environ.get("REPEATS", "2"))
    head = {"platform": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(), "rietx": rx.__version__}
    for key in keys:
        runs = [run(kind, key, arm) for _ in range(repeats) for arm in arms.ARMS]
        by = {a: [r for r in runs if r["arm"] == a] for a in arms.ARMS}
        ref = by["ref"][0]["patterns"]
        summary = {}
        for arm, rs in by.items():
            rows = [compare(r0, r) for r0, r in zip(ref, rs[0]["patterns"], strict=True)]
            v = max(range(len(rows)), key=lambda i: rows[i]["value_esd"])
            e = max(range(len(rows)), key=lambda i: abs(rows[i]["esd_change"]))
            summary[arm] = {
                "nfev": sorted({r["nfev"] for r in rs}),
                "njev": sorted({r["njev"] for r in rs}),
                "iterations_last": rs[0]["iterations_last"],
                "wall_s": [round(r["wall_s"], 2) for r in rs],
                "value_esd": round(rows[v]["value_esd"], 4),
                "value_at": f"{v}: {rows[v]['value_at']}",
                "esd_change": round(rows[e]["esd_change"], 5),
                "esd_at": f"{e}: {rows[e]['esd_at']}",
                "chi2_rel": max((r["chi2_rel"] for r in rows), key=abs),
                "esd_absent": sum(len(r["esd_absent_here"]) for r in rows),
                "last_stops": sorted({s["termination"] for s in rs[0]["solves"] if s["last"]}),
                "per_pattern": rows}
            print(key, arm, json.dumps({k: x for k, x in summary[arm].items()
                                        if k != "per_pattern"}), flush=True)
        (OUT / f"{kind}_{key}.json").write_text(
            json.dumps({**head, "summary": summary, "runs": slim(runs)}), encoding="utf-8")


if __name__ == "__main__":
    main()
