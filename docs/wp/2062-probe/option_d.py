"""Option D measured against main (WP-2062, 10th session).

Option D sets ``PAWLEY_OVERLAP_LAMBDA`` to 0 (no equal-split rows) and keeps
the off-data ridge at ``PAWLEY_OFF_DATA_LAMBDA`` = 1.  This probe runs the
*default* Pawley fit a GUI Adopt or typed cell opens (``range_cut.fit``'s fit,
with no patch), so whichever tree the interpreter imports is what is measured:
the branch's venv measures D, a main snapshot's venv measures main.

    <venv>/bin/python docs/wp/2062-probe/option_d.py fit <case> [seed] [variant]

``variant`` names a speed idea tried on the pseudo-symmetric cell (``speed``
below); omitted, the fit is the tree's default.  One JSON line per fit on
stdout and appended to $WP2062_OUT/optd_<case>.jsonl.  Run each case in its
own process from the tree's root (``range_cut``'s convention).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path(__file__).parent))

import range_cut as rc  # noqa: E402

import rietx  # noqa: E402
from rietx.indexing.workflow import structure_from_candidate  # noqa: E402
from rietx.refine import Refinement  # noqa: E402

OUT = Path(os.environ.get("WP2062_OUT",
                          str(Path.home() / ".cache/ghostshift/rietx/wp-2062-D/out")))
OUT.mkdir(parents=True, exist_ok=True)


def fit(case, seed=1, variant=None):
    data, ins, cand, lim, truth = rc.load(case, seed)
    kw = {} if lim is None else {"two_theta_limits": tuple(lim)}
    kw.update(speed(variant))
    ctor = {"solver": kw.pop("solver")} if "solver" in kw else {}
    ref = Refinement(structure_from_candidate(cand), ins, history=False, **ctor)
    if os.environ.get("WP2062_TRACE"):          # every trial evaluation, for diagnosis
        kw["events"] = os.environ["WP2062_TRACE"]
    t0 = time.perf_counter()
    res = ref.fit(data, mode="pawley", plan="mccusker_default", telemetry=False, **kw)
    secs = time.perf_counter() - t0
    pb = ref._model.pawley
    par = {p.path: (p.value, p.stderr) for p in res.parameters}
    cell = {k.split(".")[-1]: v for k, v in par.items() if k.startswith("phases.0.cell.")}
    ref_cell = (dict(zip("a b c alpha beta gamma".split(), truth)) if truth is not None
                else rc.REFERENCE.get(case))
    err = {}
    for k, (v, e) in cell.items():
        if ref_cell and k in ref_cell:
            err[k] = dict(d=v - ref_cell[k], esd=e,
                          z=((v - ref_cell[k]) / e) if e else None,
                          ppm=1e6 * (v - ref_cell[k]) / ref_cell[k])
    inten = ref._model.pawley_x0()
    off = np.zeros(pb.n, dtype=bool)
    off[pb.off_data] = True
    on_med = float(np.median(inten[~off])) if (~off).any() else None
    off_max = float(inten[off].max()) if off.any() else None
    codes = {}
    for d in res.diagnostics:
        if d.level in ("warning", "error") or d.code.startswith("PAWLEY_") or d.code in (
                "FLAT_DIRECTION", "HIGH_CORRELATION"):
            codes[d.code] = codes.get(d.code, 0) + 1
    rec = dict(
        case=case, seed=seed, variant=variant, rietx=rietx.__file__,
        overlap_lambda=getattr(__import__("rietx.model.forward", fromlist=["x"]),
                               "PAWLEY_OVERLAP_LAMBDA", None),
        secs=round(secs, 1), status=res.status,
        n_eval=sum(s.n_iterations for s in res.stages),
        stages=[(s.name, s.n_iterations, s.status) for s in res.stages],
        n_cols=int(pb.n), n_groups=len(pb.groups), n_off=len(pb.off_data),
        restraint_rows=(0 if pb.restraint is None else int(pb.restraint.shape[0])),
        off_over_median=(off_max / on_med if (off_max is not None and on_med) else None),
        rwp=res.statistics.rwp, cell=cell, err=err, codes=codes,
        zero=par.get("instrument.zero"),
    )
    with (OUT / f"optd_{case}.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    print(json.dumps(rec), flush=True)
    return rec


def speed(variant):
    """Keyword arguments for one speed idea (WP-2062 task: the pseudo-symmetric
    cell's cost).  Each is a variant of the default fit, never the default."""
    if variant in (None, "default"):
        return {}
    if variant == "trf":
        return {"solver": "trf"}
    if variant.startswith("pcgbudget"):
        # the projected CG's product budget per variable (bccg, 2 by default)
        import rietx.optimize.bccg as bccg
        bccg._PCG_BUDGET_PER_VARIABLE = int(variant[9:])
        return {}
    if variant.startswith("tie"):
        # GSAS-II's rule for -1, 2/m and mmm (GSASIIstrIO.GetPawleyConstr,
        # docs/practice.md § Accidental overlaps): reflections within
        # |Δd|/d < tol at the stage's compile cell become one column, which
        # rietx shares by multiplicity (equal F²), on top of the exact
        # lattice coincidences.  ``tie`` is GSAS-II's 1e-4; ``tie1e-6`` etc.
        tol = float(variant[3:]) if len(variant) > 3 else 1e-4
        _patch_tie(tol)
        return {}
    raise SystemExit(f"unknown variant {variant!r}")


def _patch_tie(tol):
    import rietx.model.forward as fwd

    base = fwd._lattice_merge_groups

    def merge(group, cp):
        exact = base(group, cp)
        if (cp.strain_monomials is not None or cp.peq is not None
                or cp.nuclear_mask is not None or cp.magnetic is not None):
            return exact
        d = np.asarray(cp.reflections.d, dtype=float)
        parent = list(range(len(d)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def join(i, j):
            parent[find(i)] = find(j)

        for g in exact:
            for k in g[1:]:
                join(g[0], k)
        order = np.argsort(d)
        for a, b in zip(order[:-1], order[1:]):
            if abs(d[b] - d[a]) < tol * d[a]:
                join(int(a), int(b))
        out = {}
        for i in range(len(d)):
            out.setdefault(find(i), []).append(i)
        return sorted((sorted(g) for g in out.values() if len(g) > 1), key=lambda g: g[0])

    fwd._lattice_merge_groups = merge


if __name__ == "__main__":
    cmd, case, *rest = sys.argv[1:]
    assert cmd == "fit", cmd
    fit(case, int(rest[0]) if rest else 1, rest[1] if len(rest) > 1 else None)
