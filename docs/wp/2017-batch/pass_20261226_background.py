"""WP-2017, 2026-12-26: the numbers behind ``auto_background``, halved and doubled.

``pass_20261226.py``'s question and method (its docstring), asked of the numbers that choose a
background: one process an arm, the number changed in the source as its module loads.  Each fit
is the family's own protocol with the instrument's background replaced by ``auto_background``'s
pick: ``pspline`` is its default and ``chebyshev`` the other kind.  Five development
families: the four of ``pass_20261226.py`` and 11-BM's Si SRM 640c in its Kapton capillary, whose
hump was measured on its own (``group_f.py``'s ``blank`` arm, run here as the constant ``blank``).

    .venv/bin/python docs/wp/2017-batch/pass_20261226_background.py          # every arm, resumes
    .venv/bin/python docs/wp/2017-batch/pass_20261226_background.py summary
"""

from __future__ import annotations

import ast
import importlib
import json
import os
import subprocess
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pass_20261226 as p  # noqa: E402

JSONL = p.RAW / "background.jsonl"
SUMMARY = HERE / "pass_20261226_background_summary.md"
AUTO = "rietx.background.auto."
DIAG = "rietx.background.diagnostics."
SEL = "rietx.background.select."
A, C = "pspline", "chebyshev"
FAMILIES = ("lab6", "fap", "cpd1a", "nac", "si640c")
#: constant -> (arms, the kinds run); 3.6 is past any d the scan reaches, so it never stops it
ARMS: dict[str, tuple[tuple, tuple[str, ...]]] = {
    AUTO + "HUMP_TRIGGER": ((0.025, 0.1), (A,)),
    AUTO + "_KNOT_STEP_HUMPY_DEG": ((1.5, 6.0), (A,)),
    AUTO + "_KNOT_STEP_SMOOTH_DEG": ((4.0, 16.0), (A,)),
    AUTO + "AIR_SCATTER_TRIGGER": ((0.15, 0.6), (A,)),
    DIAG + "AIR_GAIN_CHEBYSHEV_TERMS": ((2, 8), (A,)),
    DIAG + "ENVELOPE_WINDOW_DEG": ((1.5, 6.0), (A,)),
    DIAG + "ENVELOPE_QUANTILE": ((5.0, 20.0), (A,)),
    "rietx.schemas.instrument.PSPLINE_LAMBDA_SMOOTH": ((0.5, 2.0), (A,)),
    SEL + "PEAK_MASK_SIGMA": ((1.5, 6.0), (C,)),
    SEL + "PEAK_MASK_BASELINE_LAMBDA": ((5e6, 2e7), (C,)),
    SEL + "CHEBYSHEV_MAX_ORDER": ((8, 32), (C,)),
    SEL + "DW_STOP": ((0.9, 3.6), (C,)),
}


def _fit(family: str, kind: str, constant: str) -> dict:
    import rietx as rx
    from rietx.background import auto_background
    from tests import test_window_domain as w

    if family == "si640c":
        data, st, ins, plan, kw, prepare, akw = importlib.import_module("group_f").build(family)
    else:
        data, st, ins, plan, kw = w._protocol(family)
        prepare, akw = None, dict(kw)
    plan.closing_window_tol = "auto"
    out: dict = {}
    if constant == "blank":
        from tests import test_acceptance_si640c as si

        res = si._fit_chebyshev(3, blank_scale=1.0, free_scale=True).result
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            c = auto_background(data, kind=kind, **akw)
        out["pick"] = {"hump": c.amorphous_hump_score, "air_gain": c.air_scatter_gain,
                       "knots": c.knot_step_deg, "air": c.air_scatter,
                       "order": c.selection and c.selection.selected}
        ins.background = c.background
        if family == "si640c" and c.air_scatter:
            plan.stages[0].turn_on = [*plan.stages[0].turn_on, "instrument.background.air"]
        ref = rx.Refinement(st, ins, history=False)
        if prepare:
            prepare(ref)
        if constant == "noise":
            p._nudge(ref)
        res = ref.fit(data, plan=plan, **kw)
    out.update(rows={k: list(v) for k, v in w._rows(res).items()},
               qpa=({q.name: [q.weight_fraction, q.weight_fraction_stderr]
                     for q in res.qpa.phases} if res.qpa is not None else None),
               rwp=res.statistics.rwp, status=res.status,
               n_eval=int(sum(s.n_iterations for s in res.stages)),
               codes=sorted({d.code for d in res.diagnostics}))
    return out


def one(constant: str, value) -> None:
    os.environ.setdefault("RIETX_TELEMETRY", "0")
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ["RIETX_COMPILED_THREADS"] = "1"
    sys.path.insert(0, str(p.ROOT))
    if constant in ARMS:
        module, _, name = constant.rpartition(".")
        rewrite = p._Rewrite(module, name, value)
        sys.meta_path.insert(0, rewrite)
        importlib.import_module(module)
        assert rewrite.done == 1, (constant, rewrite.done)
        assert getattr(sys.modules[module], name) == value
    warnings.simplefilter("ignore")
    kinds = ARMS[constant][1] if constant in ARMS else (A,) if constant == "blank" else (A, C)
    for kind in kinds:
        for family in ("si640c",) if constant == "blank" else FAMILIES:
            row = {"constant": constant, "value": value, "mode": kind, "family": family}
            t0 = time.perf_counter()
            try:
                row.update(_fit(family, kind, constant))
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
    p.RAW.mkdir(parents=True, exist_ok=True)
    done = {(r["constant"], repr(r["value"])) for r in _load()}
    tasks = [("shipped", None), ("noise", None), ("blank", None)]
    tasks += [(c, v) for c, (values, _) in ARMS.items() for v in values]
    with ThreadPoolExecutor(p.WORKERS) as pool:
        list(pool.map(_run, [t for t in tasks if (t[0], repr(t[1])) not in done]))


def _pick(row: dict) -> str:
    c = row.get("pick")
    if not c:
        return ""
    if c["order"] is not None:
        return f"order {c['order']:.0f}"
    return f"{c['knots']:g}°" + (" + air" if c["air"] else "")


def _against(row: dict) -> str:
    """The distance from the independent measurement, where the family has one."""
    if row["family"] == "cpd1a" and row["qpa"]:
        from tests.test_acceptance_qpa_roundrobin import WEIGHED
        return ", ".join(f"{k} {100 * row['qpa'][k][0] - v:+.2f}"
                         for k, v in WEIGHED["cpd-1a"].items()) + " wt %"
    if row["family"] == "lab6":
        from tests.test_acceptance_srm660c import A_REFERENCE
        return f"a {1e6 * (row['rows']['phases.0.cell.a'][0] / A_REFERENCE - 1):+.1f} ppm"
    if row["family"] == "si640c":
        blank = next(r for r in _load() if r["constant"] == "blank")
        shifts = []
        for path, short in (("instrument.source.lines.0.wavelength", "λ"),
                            ("instrument.zero_shift", "zero"),
                            ("phases.0.atoms.Si1.biso", "Biso"), ("phases.0.lor_size", "size")):
            path = next((k for k in row["rows"] if k == path or
                         (short == "Biso" and k.endswith(".biso"))), None)
            if path and path in blank["rows"]:
                (v, e), (v0, e0) = row["rows"][path], blank["rows"][path]
                shifts.append(f"{short} {(v - v0) / max(e, e0):+.2f}")
        return "against the measured blank " + ", ".join(shifts) + " esd"
    return ""


def summary() -> None:
    sys.path.insert(0, str(p.ROOT))
    rows = _load()
    base = {(r["mode"], r["family"]): r for r in rows if r["constant"] == "shipped"}
    order = [("shipped", "None"), ("noise", "None"), ("blank", "None")]
    order += [(c, repr(v)) for c, (vs, _) in ARMS.items() for v in vs]
    lines = ["# WP-2017, 2026-12-26: the numbers behind a chosen background", "",
             "Written by `pass_20261226_background.py summary`; its docstring says what an arm is.",
             "The shift is the largest move of a row that is no background coefficient, in plain",
             "esd, against the shipped pick. An arm identical to the shipped one to the bit is",
             "left out and counted under the table.", "",
             "| Number | Value | Kind | Family | Pick | Shift | Rwp | Against a measurement |",
             "|---|---|---|---|---|---|---|---|"]
    same = {}
    for constant, value in order:
        for r in rows:
            if (r["constant"], repr(r["value"])) != (constant, value):
                continue
            name = constant.removeprefix("rietx.")
            if "error" in r:
                lines.append(f"| `{name}` | {value} | {r['mode']} | {r['family']} | | "
                             f"{r['error'][:120]} | | |")
                continue
            m = p._measure(r, base[(r["mode"], r["family"])])
            if m["same"] and constant != "shipped":
                same.setdefault((name, value), []).append(r["family"])
                continue
            lines.append(f"| `{name}` | {value} | {r['mode']} | {r['family']} | {_pick(r)} | "
                         f"{m['shift']:.2g} {(m['path'] or '').replace('instrument.', '')} | "
                         f"{r['rwp']:.4f} | {_against(r)} |")
    lines += ["", "Identical to the shipped pick to the bit:", ""]
    lines += [f"- `{n}` at {v}: {', '.join(f)}" for (n, v), f in same.items()]
    SUMMARY.write_bytes(("\n".join(lines) + "\n").encode())
    print("\n".join(lines))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "one":
        one(sys.argv[2], ast.literal_eval(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif len(sys.argv) > 1 and sys.argv[1] == "summary":
        summary()
    else:
        sweep()
