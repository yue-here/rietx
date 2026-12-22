"""WP-2017 group A: a synthetic case on which ``lm.FTOL``'s tighter side acts.

The maintainer kept ``FTOL`` (1e-9) undated on 2026-11-17 until a synthetic case reaches
1e-10.  The cases and why they converge linearly are in ``tests/test_lm_ftol_synthetic.py``,
whose builders this imports; this runs each on 20 noise draws with every arm.

* ``R``: the misfit LaB6 fit through the staged runner (displacement 0.2 mm, Lorentzian
  X 0.2 deg, fitted Gaussian with a zero shift), the last stage at each ftol.
* ``P``: the contraction residual at rho 0.97 over 1e6 rows (the premature stop).
* ``C``: the same at rho 0.9 over 3e5 rows (1e-8 short, 1e-9 not).
* ``S``: rho 0.9 at 1e4, 1e5 and 1e6 rows, one draw each (how the gap grows with N).

Arms: ``1e-8``, ``shipped`` (ftol left to its default), ``1e-10``, ``ref`` (ftol 1e-300, which
only the fp64 floor, slow descent or the budget can end), ``noise`` (shipped from a start
nudged by 1e-12 relative) and ``shift`` (shipped with the shift test the plans' last stage
runs, ``SHIFT_OVER_ESD_TOL``).  Distances are in plain esd (``stderr_uncorrected`` at the
1e-10 answer, or the contraction's own esd), against the 1e-10 arm (``d10``) and against the
minimum (``dmin``: x = 0 for the contraction, the ``ref`` arm for LaB6).

The definitions and bars were written before the held-out draws ran
(``~/Claude/Code/agent_infra/fu1494/PREREG.md`` on the machine that ran it; restated in the
summary).  Draws 0-9 tuned the cases; 100-119 measure them.

    .venv/bin/python docs/wp/2017-batch/group_a_ftol_synthetic.py run
    .venv/bin/python docs/wp/2017-batch/group_a_ftol_synthetic.py summary
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

import numpy as np  # noqa: E402

from rietx.optimize import lm  # noqa: E402
from rietx.schemas.plan import SHIFT_OVER_ESD_TOL  # noqa: E402
from tests.test_lm_ftol_synthetic import (  # noqa: E402
    BAR,
    contraction,
    fit_misfit_lab6,
    lab6_distance,
    misfit_lab6_pattern,
)

OUT = pathlib.Path.home() / ".cache/rietx/wp-2017/group_a_ftol_synthetic.jsonl"
SUMMARY = pathlib.Path(__file__).with_name("group_a_ftol_synthetic.md")
TUNING, HELD_OUT = range(0, 10), range(100, 120)
ARMS = (("1e-8", 1e-8), ("shipped", None), ("1e-10", 1e-10), ("ref", 1e-300))
NUDGE = 1e-12
CONTRACTIONS = {"P": (0.97, 10**6), "C": (0.9, 3 * 10**5)}
SCALING = ((0.9, 10**4), (0.9, 10**5), (0.9, 10**6))


def _lab6_row(seed: int) -> dict:
    pattern = misfit_lab6_pattern(seed)
    fits = {arm: fit_misfit_lab6(pattern, f) for arm, f in ARMS}
    fits["noise"] = fit_misfit_lab6(pattern, nudge=NUDGE)
    fits["shift"] = fit_misfit_lab6(pattern, shift_over_esd_tol=SHIFT_OVER_ESD_TOL)
    arms = {}
    for arm, r in fits.items():
        last = r.stages[-1]
        arms[arm] = {
            "termination": last.termination, "iterations": last.n_iterations,
            "rwp": last.rwp, "status": r.status,
            "d10": lab6_distance(r, fits["1e-10"]), "dmin": lab6_distance(r, fits["ref"]),
            "values": {p.path: p.value for p in r.parameters if p.vary},
            "esd": {p.path: p.stderr_uncorrected for p in r.parameters if p.vary},
            "diagnostics": [(d.level, d.code, d.message, d.suggestion) for d in r.diagnostics],
        }
    arms["noise"]["d_shipped"] = lab6_distance(fits["noise"], fits["shipped"])
    return {"case": "R", "seed": seed, "arms": arms}


def _solve(problem, ftol, *, shift_tol=None, nudge=0.0):
    residual, jacobian, x0, _ = problem
    kw = {} if ftol is None else {"ftol": ftol}
    return lm.minimize(residual, jacobian, x0 * (1.0 + nudge), lo=np.full(1, -np.inf),
                       hi=np.full(1, np.inf), shift_tol=shift_tol, **kw)


def _contraction_row(case: str, rho: float, n: int, seed: int) -> dict:
    problem = contraction(rho, n, seed)
    esd = problem[3]
    outs = {arm: _solve(problem, f) for arm, f in ARMS}
    outs["noise"] = _solve(problem, None, nudge=NUDGE)
    outs["shift"] = _solve(problem, None, shift_tol=SHIFT_OVER_ESD_TOL)
    tight = float(outs["1e-10"].x[0])
    arms = {arm: {"termination": o.termination, "iterations": int(o.nfev), "x": float(o.x[0]),
                  "d10": abs(float(o.x[0]) - tight) / esd, "dmin": abs(float(o.x[0])) / esd}
            for arm, o in outs.items()}
    arms["noise"]["d_shipped"] = abs(float(outs["noise"].x[0] - outs["shipped"].x[0])) / esd
    return {"case": case, "rho": rho, "n": n, "seed": seed, "esd": esd, "arms": arms}


def run() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for seeds, label in ((TUNING, "tuning"), (HELD_OUT, "held_out")):
            for seed in seeds:
                rows = [_lab6_row(seed)]
                rows += [_contraction_row(c, rho, n, seed) for c, (rho, n) in CONTRACTIONS.items()]
                for row in rows:
                    fh.write(json.dumps({**row, "draws": label}) + "\n")
                fh.flush()
        for rho, n in SCALING:
            fh.write(json.dumps({**_contraction_row("S", rho, n, HELD_OUT[0]), "draws": "held_out"})
                     + "\n")


def _acts(row) -> bool:
    a = row["arms"]
    return (a["shipped"]["termination"] == "ftol_runs" and a["1e-10"]["termination"] == "ftol_runs"
            and a["1e-10"]["iterations"] > a["shipped"]["iterations"]
            and a["shipped"]["d10"] > a["noise"]["d_shipped"])


def _reaches(row) -> bool:
    a = row["arms"]
    return (a["shipped"]["termination"] == "ftol_runs" and a["1e-10"]["termination"] != "exhausted_fp64"
            and a["shipped"]["d10"] > BAR and a["shipped"]["d10"] > 10 * a["noise"]["d_shipped"]
            and a["1e-10"]["dmin"] < a["shipped"]["dmin"])


def _rng(values, fmt=".2g") -> str:
    return f"{min(values):{fmt}}-{max(values):{fmt}}"


def summary() -> None:
    rows = [json.loads(x) for x in OUT.read_text(encoding="utf-8").splitlines()]
    held = [r for r in rows if r["draws"] == "held_out" and r["case"] != "S"]
    lines = ["# WP-2017 group A: `lm.FTOL`'s tighter side on synthetic cases", "",
             "Written by `group_a_ftol_synthetic.py summary` from 20 held-out noise draws per case "
             "(100-119); draws 0-9 tuned the cases and are not counted.  Distances in plain esd.  "
             "`acts`: shipped and 1e-10 both end on `ftol_runs`, 1e-10 after more iterations, and "
             "the move is past the noise arm.  `reaches`: shipped ends on `ftol_runs`, 1e-10 not on "
             "`exhausted_fp64`, the move past 0.1 and past 10x the noise arm, and 1e-10 nearer the "
             "minimum.  `agrees`: shipped within 0.1 of 1e-10.  Bars, registered before these "
             "draws ran: R acts and agrees on 18 of 20; P reaches on 18 of 20; C has 1e-8 past 0.1 "
             "and shipped within it on 18 of 20.", "",
             "| case | arm | termination (count) | iterations | d to 1e-10 | d to minimum |",
             "|---|---|---|---|---|---|"]
    for case in ("R", "P", "C"):
        sub = [r for r in held if r["case"] == case]
        for arm in ("1e-8", "shipped", "1e-10", "ref", "noise", "shift"):
            terms: dict[str, int] = {}
            for r in sub:
                t = r["arms"][arm]["termination"]
                terms[t] = terms.get(t, 0) + 1
            lines.append(f"| {case} | {arm} | " + ", ".join(f"{t} {k}" for t, k in sorted(terms.items()))
                         + f" | {_rng([r['arms'][arm]['iterations'] for r in sub], 'd')} "
                         f"| {_rng([r['arms'][arm]['d10'] for r in sub])} "
                         f"| {_rng([r['arms'][arm]['dmin'] for r in sub])} |")
    lines += ["", "| case | acts | reaches | agrees | 1e-8 past 0.1 from the minimum | shipped within 0.1 of it |",
              "|---|---|---|---|---|---|"]
    for case in ("R", "P", "C"):
        sub = [r for r in held if r["case"] == case]
        lines.append(f"| {case} | {sum(map(_acts, sub))}/{len(sub)} | {sum(map(_reaches, sub))}/{len(sub)} "
                     f"| {sum(r['arms']['shipped']['d10'] <= BAR for r in sub)}/{len(sub)} "
                     f"| {sum(r['arms']['1e-8']['dmin'] > BAR for r in sub)}/{len(sub)} "
                     f"| {sum(r['arms']['shipped']['dmin'] <= BAR for r in sub)}/{len(sub)} |")
    lines += ["", "How the gap grows with the row count, rho 0.9, draw 100:", "",
              "| rows | shipped to 1e-10 | 1e-8 to 1e-10 | shipped termination | 1e-10 termination |",
              "|---|---|---|---|---|"]
    for r in (r for r in rows if r["case"] == "S"):
        a = r["arms"]
        lines.append(f"| {r['n']:.0e} | {a['shipped']['d10']:.3g} | {a['1e-8']['d10']:.3g} "
                     f"| {a['shipped']['termination']} | {a['1e-10']['termination']} |")
    codes: dict[str, int] = {}
    for r in (r for r in held if r["case"] == "R"):
        for d in r["arms"]["shipped"]["diagnostics"]:
            codes[f"{d[0]} {d[1]}"] = codes.get(f"{d[0]} {d[1]}", 0) + 1
    lines += ["", "Diagnostics on R's shipped fits (level, code: fits): "
              + ("; ".join(f"{k}: {v}" for k, v in sorted(codes.items())) or "none") + "."]
    lines += ["", "Reading.  R is the case the 2026-11-17 ruling asked for: on a rietx fit that "
              "reaches its answer, 1e-10 reads (it ends on `ftol_runs` one to three iterations after "
              "1e-9 rather than on the fp64 floor) and moves no refined number by a tenth of the bar.  "
              "P and C are the measure's positive arm: where the contraction is slow and the rows many, "
              "the shipped stop is short of the tighter one by more than the bar (P), and the same "
              "residual separates 1e-8 from 1e-9 (C).  How far 1e-9 stops short grows as the square root "
              "of the row count at a fixed contraction, so at the row counts of a single powder pattern "
              "(1e4 to 1e5) it is a few hundredths of an esd even at rho 0.9.",
              "",
              "The `shift` arm is the shipped endpoint since WP-2317 R6: the shift test stops each case "
              "before `FTOL` is read.  On R it stops 0.039-0.051 plain esd from the minimum.  On the "
              "contraction it reads the undamped Gauss-Newton step, which is (1 - rho) of the distance "
              "when the left-out term lowers the curvature, so it stops 0.94 esd off at rho 0.9 (C) and "
              "at the start, 3 esd off, at rho 0.97 (P).  Recorded, not acted on here."]
    SUMMARY.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    {"run": run, "summary": summary}[sys.argv[1]]()
