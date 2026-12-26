"""WP-2017, 2026-12-26: the solver's and the holds' numbers from starts far from the answer.

``pass_20261226.py``'s method (its docstring), Rietveld mode, from the nine harder starts group A
fixed on 2026-11-05: each family's protocol with every phase's cell lengths 1 % and 3 % long
(NAC's after its Le Bail pass, which fixes the cell), and cpd-1a with zircon declared, a phase it
does not hold.  A start ``reaches`` when every row that is no background coefficient lands
within 0.1 plain esd of the family's answer from its own start, zircon's rows aside.  An arm is
read twice: does it change which starts reach, and how far does it move a start that does.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_hard.py          # every arm, resumes
    .venv/bin/python docs/wp/2017-batch/pass_20261226_hard.py summary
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

JSONL = p.RAW / "hard.jsonl"
SUMMARY = HERE / "pass_20261226_hard_summary.md"
NAMES = [n for n in p.ARMS if n.startswith(p.LM) and not n.endswith("BVLS_MAX_COLUMNS")]
NAMES += [n for n in p.ARMS if "CELL_SAFETY" in n or n.endswith(
    ("INTERMEDIATE_FTOL", "PHASE_SUPPORT_SIGMA", "WINDOW_MOVE_FWHM", "TIED_BOUND_MARGIN"))]
STARTS = [(f, x) for f in p.FAMILIES[p.R] for x in (1.0, 1.01, 1.03)] + [("cpd1a", "zircon")]


def _build(family: str, start):
    from tests import test_window_domain as w

    if start == "zircon":
        import rietx as rx
        from tests import test_acceptance_qpa_roundrobin as q

        data = rx.read_pattern(q.DATA / "cpd-1a.prn")
        st = rx.Structure(phases=[q.corundum_phase(), q.zincite_phase(), q.fluorite_phase(),
                                  q.zircon_phase()])
        ins = q.qarr_instrument()
        q.seed_scales(st, ins, data)
        return data, st, ins, q.qpa_plan(), {}
    data, st, ins, plan, kw = w._protocol(family)
    plan.closing_window_tol = "auto"
    for phase in st.phases:
        for name in ("a", "b", "c"):
            getattr(phase.cell, name).value *= start
    return data, st, ins, plan, kw


def one(constant: str, value) -> None:
    os.environ.setdefault("RIETX_TELEMETRY", "0")
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ["RIETX_COMPILED_THREADS"] = "1"
    sys.path.insert(0, str(p.ROOT))
    if constant not in ("shipped", "noise"):
        module, _, name = constant.rpartition(".")
        rewrite = p._Rewrite(module, name, value)
        sys.meta_path.insert(0, rewrite)
        importlib.import_module(module)
        assert rewrite.done == 1, (constant, rewrite.done)
    warnings.simplefilter("ignore")
    import rietx as rx
    from tests import test_window_domain as w

    for family, start in STARTS:
        if start == 1.0 and constant != "shipped":
            continue
        row = {"constant": constant, "value": value, "family": family, "start": start}
        t0 = time.perf_counter()
        try:
            data, st, ins, plan, kw = _build(family, start)
            ref = rx.Refinement(st, ins, history=False)
            if constant == "noise":
                p._nudge(ref)
            res = ref.fit(data, plan=plan, **kw)
            row.update(rows={k: list(v) for k, v in w._rows(res).items()}, qpa=None,
                       rwp=res.statistics.rwp, status=res.status,
                       n_eval=int(sum(s.n_iterations for s in res.stages)),
                       codes=sorted({d.code for d in res.diagnostics}),
                       terminations=[s.termination for s in res.stages])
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
    tasks = [("shipped", None), ("noise", None)]
    tasks += [(c, v) for c in NAMES for v in p.ARMS[c][0]]
    with ThreadPoolExecutor(p.WORKERS) as pool:
        list(pool.map(_run, [t for t in tasks if (t[0], repr(t[1])) not in done]))


def summary() -> None:
    sys.path.insert(0, str(p.ROOT))
    from tests import test_window_domain as w

    rows = _load()
    at = {(r["constant"], repr(r["value"]), r["family"], r["start"]): r for r in rows}
    answer = {f: at[("shipped", "None", f, 1.0)] for f in p.FAMILIES[p.R]}

    def reaches(r) -> bool:
        if "error" in r:
            return False
        ref = {k: tuple(v) for k, v in answer[r["family"]]["rows"].items()}
        cur = {k: tuple(v) for k, v in r["rows"].items()}
        return set(ref) <= set(cur) and w._shift(cur, ref, background=False)[0] < p.BAR

    starts = [s for s in STARTS if s[1] != 1.0]
    lines = ["# WP-2017, 2026-12-26: starts far from the answer", "",
             "Written by `pass_20261226_hard.py summary`; its docstring says what a start is.",
             "A cell is the largest move of a row that is no background coefficient, in plain",
             "esd, against the shipped constants from the same start; `reach` says the fit lands",
             "on the family's answer, `miss` that it does not, and Rwp follows a miss.", "",
             "| Number | Value | " + " | ".join(f"{f} {s}" for f, s in starts) + " |",
             "|---" * (len(starts) + 2) + "|"]
    order = [("shipped", "None"), ("noise", "None")]
    order += [(c, repr(v)) for c in NAMES for v in p.ARMS[c][0]]
    for constant, value in order:
        cells = []
        for f, s in starts:
            r, base = at.get((constant, value, f, s)), at[("shipped", "None", f, s)]
            if r is None:
                cells.append("")
                continue
            m = p._measure(r, base)
            word = "reach" if reaches(r) else "miss"
            if "error" in m:
                cells.append("error")
            elif constant == "shipped":
                cells.append(f"{word} {r['rwp']:.4f}, {r['n_eval']} ev")
            else:
                flip = "**" if reaches(r) != reaches(base) else ""
                text = "same" if m["same"] else f"{m['shift']:.2g}, {m['evals']:.2f}x"
                cells.append(f"{flip}{word}{flip} {text}"
                             + (f", {r['rwp']:.4f}" if word == "miss" and not m["same"] else ""))
        lines.append(f"| `{constant.removeprefix('rietx.')}` | {value} | " + " | ".join(cells)
                     + " |")
    SUMMARY.write_bytes(("\n".join(lines) + "\n").encode())
    print("\n".join(lines))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "one":
        one(sys.argv[2], ast.literal_eval(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif len(sys.argv) > 1 and sys.argv[1] == "summary":
        summary()
    else:
        sweep()
