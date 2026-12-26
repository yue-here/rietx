"""WP-2017, 2026-12-26: every tier-3 number a default fit reads, halved and doubled on today's code.

The November groups measured these numbers behind a closing stage that a plan no longer runs
by default (WP-2222), and before the changes to the LM step, the overlap groups and the zero
columns (WP-2315, WP-2317, WP-2412).  This script asks one question of all of them on one tree:
with one number changed, does the answer a user gets by default move?

One arm is one process.  The number is changed in the **source** as its module is loaded
(:class:`_Rewrite`), so a keyword default bound at ``def`` time, a dataclass default and a
number derived from it all follow, as they would for an edit of the file.

Fits (development data, four families by laboratory, instrument and material):

- ``rietveld``: ``tests.test_window_domain._protocol``'s four, SRM 660c LaB6 (``lab6``), the
  GSAS-II fluorapatite (``fap``), IUCr CPD cpd-1a (``cpd1a``) and 11-BM NAC (``nac``), with the
  closing stage the package picks by default, which is none.  NAC's own Le Bail pass runs under
  the arm too, as a user's would.
- ``pawley``: ``fap``, ``cpd1a`` and ``nac`` in Pawley mode under ``mccusker_default()``.

A shift is ``tests.test_window_domain._shift``: the largest move of a row that is no background
coefficient, over the larger of the two plain esds, against the shipped arm.  The ``noise`` arm
multiplies every free start by 1 + 1e-12.  A row past the bar of 0.1 is read against the
independent measurement where one exists: cpd-1a's weighed fractions, and SRM 660c's certified
cell.  FAP's and NAC's cells are other programs' and verify only.

    .venv/bin/python docs/wp/2017-batch/pass_20261226.py          # every arm, resumes
    .venv/bin/python docs/wp/2017-batch/pass_20261226.py summary  # write pass_20261226_summary.md
    .venv/bin/python docs/wp/2017-batch/pass_20261226.py one rietx.optimize.lm._M_LO 0.2

``BISO_SEED`` is not here: the four protocols state each Biso, so ``pass_20261226_biso.py``
sets the starts instead.

``WP2017_RAW`` names the raw directory, ``WP2017_WORKERS`` the pool (default 4).
"""

from __future__ import annotations

import ast
import importlib
import importlib.abc
import importlib.machinery
import json
import os
import subprocess
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
RAW = Path(os.environ.get("WP2017_RAW", Path.home() / ".cache" / "rietx" / "wp-2017-pass"))
JSONL = RAW / "pass.jsonl"
SUMMARY = HERE / "pass_20261226_summary.md"
WORKERS = int(os.environ.get("WP2017_WORKERS", "4"))
BAR = 0.1

F = "rietx.model.forward."
FCJ = "rietx.model.profiles.fcj."
LM = "rietx.optimize.lm."
LS = "rietx.optimize.least_squares."
CG = "rietx.optimize.bccg."
V = "rietx.params.vector."
R, P = "rietveld", "pawley"

#: constant -> (arms, the modes run)
ARMS: dict[str, tuple[tuple, tuple[str, ...]]] = {
    F + "AXIAL_SIZING_FLOOR": ((0.01, 0.04), (R, P)),
    F + "AXIAL_SL_START": ((0.01, 0.04), (R, P)),
    F + "AXIAL_HL_START": ((0.005, 0.04), (R, P)),
    F + "AXIAL_NODE_STEP": ((1.5e-6, 6e-6), (R, P)),
    F + "REFLECTION_MARGIN_DEG": ((0.25, 1.0), (R, P)),
    F + "WINDOW_AREA_TOL": ((0.01, 0.04), (R, P)),
    F + "WINDOW_MIN_DEG": ((0.15, 0.6), (R, P)),
    F + "WINDOW_MOVE_FWHM": ((1.5, 6.0), (R, P)),
    F + "HKL_INTENSITY_START_FLOOR": ((0.5, 2.0), (P,)),
    F + "PAWLEY_OVERLAP_FWHM_FRAC": ((0.25, 1.0), (P,)),
    F + "PAWLEY_OFF_DATA_LAMBDA": ((0.5, 2.0), (P,)),
    F + "PAWLEY_OFF_DATA_SCALE_FLOOR": ((0.5, 2.0), (P,)),
    FCJ + "NODES_PER_FWHM": ((3.0, 12.0), (R, P)),
    FCJ + "MIN_NODES": ((4, 16), (R, P)),
    FCJ + "MAX_NODES": ((32, 128), (R, P)),
    FCJ + "SKIP_EXTENT_FWHM_RATIO": ((0.01, 0.04), (R, P)),
    "rietx.model.profiles.caglioti._MIN_GAMMA_G2": ((5e-9, 2e-8), (R, P)),
    LM + "FTOL": ((5e-10, 2e-9, 1e-8), (R, P)),
    LM + "_CONVERGED_RUNS": ((2, 6), (R, P)),
    LM + "SLOW_DESCENT_ESD": ((0.5, 2.0), (R, P)),
    LM + "_SLOW_DESCENT_WINDOW": ((50, 200), (R, P)),
    LM + "_SLOW_DESCENT_HORIZON": ((150, 600), (R, P)),
    LM + "_CURVATURE_GATE": ((50.0, 200.0), (R, P)),
    LM + "_LAMBDA_FAIL_FACTOR": ((5.0, 20.0), (R, P)),
    LM + "_LAMBDA_FAIL_FLOOR": ((0.05, 0.2), (R, P)),
    LM + "_M_HI": ((5.0, 20.0), (R, P)),
    LM + "_M_LO": ((0.2, 0.8), (R, P)),
    LM + "_Q_TRIGGER": ((3, 10), (R, P)),
    LM + "_Q_WINDOW": ((5, 20), (R, P)),
    LM + "_POLISH_FEASIBLE": ((5e-11, 2e-10), (R, P)),
    LM + "_POLISH_STATIONARY": ((5e-9, 2e-8), (R, P)),
    LM + "BVLS_MAX_COLUMNS": ((64, 256), (P,)),
    LS + "FD_STEP": ((5e-7, 2e-6), (R, P)),
    LS + "TIED_BOUND_MARGIN": ((5e-10, 2e-9), (R,)),
    LS + "PAWLEY_SPARSE_DENSITY": ((0.025, 0.1), (P,)),
    CG + "_PCG_TOL": ((5e-11, 2e-10), (P,)),
    CG + "_PCG_BUDGET_PER_VARIABLE": ((1, 4), (P,)),
    CG + "_CAUCHY_ARMIJO": ((5e-5, 2e-4), (P,)),
    "rietx.optimize.statistics.FD_COLUMN_ERROR": ((0.5, 2.0), (R, P)),
    V + "CELL_SAFETY_FRACTION": ((0.075, 0.3), (R, P)),
    V + "CELL_SAFETY_ANGLE_DEG": ((3.0, 12.0), (R, P)),
    V + "CELL_SAFETY_PAD_A": ((0.025, 0.1), (R, P)),
    V + "FLOOR_SEED_DEG": ((5e-4, 2e-3), (R, P)),
    V + "FLOOR_SEED_UM2": ((5e-4, 2e-3), (R, P)),
    "rietx.schemas.plan.INTERMEDIATE_FTOL": ((5e-7, 2e-6, 1e-9), (R, P)),
    "rietx.schemas.plan.PHASE_SUPPORT_SIGMA": ((1.5, 6.0), (R,)),
    "rietx.strategy.staged.BOUND_HIT_COS_MIN": ((5e-5, 2e-4), (R,)),
    "rietx.strategy.staged.BOUND_HIT_ESD_FRAC": ((0.005, 0.02), (R,)),
    "rietx.schemas.instrument.TCHZ_CEILING_DEG": ((90.0, 360.0), (R,)),
}
FAMILIES = {R: ("lab6", "fap", "cpd1a", "nac"), P: ("fap", "cpd1a", "nac")}


class _Rewrite(importlib.abc.MetaPathFinder):
    """Load ``module`` from its own file with ``name``'s assigned value replaced."""

    def __init__(self, module: str, name: str, value):
        self.module, self.name, self.value, self.done = module, name, value, 0

    def find_spec(self, fullname, path, target=None):
        if fullname != self.module:
            return None
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        spec.loader = _Loader(self, fullname, spec.origin)
        return spec


class _Loader(importlib.machinery.SourceFileLoader):
    def __init__(self, rewrite, fullname, path):
        super().__init__(fullname, path)
        self.rewrite = rewrite

    def get_code(self, fullname):
        tree = ast.parse(Path(self.path).read_text(encoding="utf-8"), self.path)
        new = ast.parse(repr(self.rewrite.value), mode="eval").body
        for node in tree.body:
            targets = (node.targets if isinstance(node, ast.Assign)
                       else [node.target] if isinstance(node, ast.AnnAssign) else [])
            for t in targets:
                if isinstance(t, ast.Name) and t.id == self.rewrite.name:
                    node.value = new
                    self.rewrite.done += 1
                elif isinstance(t, ast.Tuple) and isinstance(node.value, ast.Tuple):
                    for i, e in enumerate(t.elts):
                        if isinstance(e, ast.Name) and e.id == self.rewrite.name:
                            node.value.elts[i] = new
                            self.rewrite.done += 1
        return compile(ast.fix_missing_locations(tree), self.path, "exec")


def _nudge(ref) -> None:
    values = {}
    for row in ref.parameters():
        if row.refinable and row.value != 0.0:
            value = row.value * (1.0 + 1e-12)
            values[row.path] = value if row.lo <= value <= row.hi else row.value * (1 - 1e-12)
    ref.set_values(values)


def one(constant: str, value) -> None:
    """Run one arm and print a JSON line per fit.  ``constant`` "shipped" or "noise" too."""
    os.environ.setdefault("RIETX_TELEMETRY", "0")
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ["RIETX_COMPILED_THREADS"] = "1"
    sys.path.insert(0, str(ROOT))
    rewrite = None
    if constant not in ("shipped", "noise"):
        module, _, name = constant.rpartition(".")
        rewrite = _Rewrite(module, name, value)
        sys.meta_path.insert(0, rewrite)
    warnings.simplefilter("ignore")
    import rietx as rx
    from tests import test_window_domain as w

    if rewrite is not None:
        assert rewrite.done == 1, (constant, rewrite.done)
        assert getattr(sys.modules[rewrite.module], rewrite.name) == value
    modes = ARMS[constant][1] if constant in ARMS else (R, P)
    for mode in modes:
        for family in FAMILIES[mode]:
            row = {"constant": constant, "value": value, "mode": mode, "family": family}
            t0 = time.perf_counter()
            try:
                data, st, ins, plan, kw = w._protocol(family)
                plan.closing_window_tol = "auto"
                if mode == P:
                    plan = rx.RefinementPlan.mccusker_default()
                    kw = {**kw, "mode": "pawley"}
                ref = rx.Refinement(st, ins, history=False)
                if constant == "noise":
                    _nudge(ref)
                res = ref.fit(data, plan=plan, **kw)
                row.update(
                    rows={k: list(v) for k, v in w._rows(res).items()},
                    qpa=({q.name: [q.weight_fraction, q.weight_fraction_stderr]
                          for q in res.qpa.phases} if res.qpa is not None else None),
                    rwp=res.statistics.rwp, status=res.status,
                    n_eval=int(sum(s.n_iterations for s in res.stages)),
                    codes=sorted({d.code for d in res.diagnostics}),
                    held=sorted({p for s in res.stages for p in (s.held or [])}),
                    resets=sorted({str(s.cell_reset) for s in res.stages if s.cell_reset}))
            except Exception as exc:  # noqa: BLE001  a refused fit is a result of the sweep
                row["error"] = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"
            row["seconds"] = time.perf_counter() - t0
            print("ROW " + json.dumps(row), flush=True)


def _run(task) -> None:
    constant, value = task
    out = subprocess.run([sys.executable, __file__, "one", constant, repr(value)],
                         capture_output=True, text=True, encoding="utf-8")
    rows = [line[4:] for line in out.stdout.splitlines() if line.startswith("ROW ")]
    with JSONL.open("a", encoding="utf-8", newline="\n") as f:
        f.writelines(r + "\n" for r in rows)
    print(constant, value, len(rows), "" if rows else out.stderr[-600:], flush=True)


def _load() -> list[dict]:
    if not JSONL.exists():
        return []
    return [json.loads(line) for line in JSONL.read_text(encoding="utf-8").splitlines()]


def sweep() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    done = {(r["constant"], repr(r["value"])) for r in _load()}
    tasks = [("shipped", None), ("noise", None)]
    tasks += [(c, v) for c, (values, _) in ARMS.items() for v in values]
    tasks = [t for t in tasks if (t[0], repr(t[1])) not in done]
    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(_run, tasks))


def _measure(row: dict, base: dict) -> dict:
    sys.path.insert(0, str(ROOT))
    from tests import test_window_domain as w

    if "error" in row or "error" in base:
        return {"error": row.get("error") or base.get("error")}
    cur = {k: tuple(v) for k, v in row["rows"].items()}
    ref = {k: tuple(v) for k, v in base["rows"].items()}
    shift, path = w._shift(cur, ref, background=False)
    wt = None
    if row["qpa"] and base["qpa"]:
        wt = max(100 * abs(row["qpa"][k][0] - base["qpa"][k][0]) for k in base["qpa"]
                 if row["qpa"][k][0] is not None and base["qpa"][k][0] is not None)
    return {"shift": shift, "path": path, "drwp": row["rwp"] - base["rwp"],
            "evals": row["n_eval"] / base["n_eval"], "wt": wt,
            "same": cur == ref and row["n_eval"] == base["n_eval"],
            "codes": sorted(set(row["codes"]) ^ set(base["codes"])),
            "status": None if row["status"] == base["status"] else row["status"]}


def table() -> dict:
    rows = _load()
    base = {(r["mode"], r["family"]): r for r in rows if r["constant"] == "shipped"}
    out: dict = {}
    for r in rows:
        if r["constant"] == "shipped":
            continue
        key = (r["mode"], r["family"])
        out.setdefault((r["constant"], repr(r["value"])), {})[key] = _measure(r, base[key])
    return out


def _cell(m: dict | None) -> str:
    if m is None:
        return ""
    if "error" in m:
        return "error"
    if m["same"]:
        return "same"
    text = f"{m['shift']:.2g}"
    if m["shift"] > BAR:
        text = f"**{text}** {m['path'].replace('instrument.', '').replace('phases.', 'p')}"
    if m["codes"]:
        text += " (" + ", ".join(m["codes"]) + ")"
    if m["status"]:
        text += f" [{m['status']}]"
    return text


def summary() -> None:
    t = table()
    cols = [(m, f) for m in (R, P) for f in FAMILIES[m]]
    lines = ["# WP-2017, 2026-12-26: each number halved and doubled on one tree", "",
             "Written by `pass_20261226.py summary`; its docstring says what an arm, a fit and a",
             "shift are.  A cell is the largest move of a row that is no background coefficient,",
             "in plain esd, and names the row where it is over 0.1.  `same` is bit-identical rows",
             "and evaluations.  A code that comes or goes stands in brackets.", "",
             "| Number | Value | " + " | ".join(f"{m[0].upper()} {f}" for m, f in cols) + " |",
             "|---" * (len(cols) + 2) + "|"]
    order = [("noise", "None")] + [(c, repr(v)) for c, (vs, _) in ARMS.items() for v in vs]
    for key in order:
        if key in t:
            name = key[0].removeprefix("rietx.")
            lines.append(f"| `{name}` | {key[1]} | "
                         + " | ".join(_cell(t[key].get(c)) for c in cols) + " |")
    SUMMARY.write_bytes(("\n".join(lines) + "\n").encode())
    print("\n".join(lines))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "one":
        one(sys.argv[2], ast.literal_eval(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif len(sys.argv) > 1 and sys.argv[1] == "summary":
        summary()
    else:
        sweep()
