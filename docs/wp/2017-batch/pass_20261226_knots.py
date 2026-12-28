"""WP-2017, 2026-12-26: does ``auto_background`` need its second knot step?

``auto_background`` spaces its spline knots 3 deg apart, or 8 deg where the pattern scores at or
under ``HUMP_TRIGGER`` (0.05).  Two parts.

``blank``: the four APS 11-BM patterns in the tree measured in a Kapton capillary (NIST SRM 640c
Si, SRM 660b LaB6 with cubic BN, SRM 660a LaB6, NAC; one instrument, development data).  Each is
fitted with the measured empty capillary (``11BM_Kapton.xy``) under three Chebyshev terms at a
refined scale, and with ``auto_background``'s spline at each knot step.  The blank fit is the
independent measurement of the background.

``planted``: ZnO and LaB6 simulated with peaks widened to crystallites of 3 to 50 nm, on a
background of known shape (flat, or a hump 20 deg wide), Poisson counts, five seeds.  The truth
is known, so this checks the arithmetic of what a spline absorbs, and is no family.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_knots.py          # about 6 minutes
    .venv/bin/python docs/wp/2017-batch/pass_20261226_knots.py summary
"""

from __future__ import annotations

import json
import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE)]
RAW = Path(os.environ.get("WP2017_RAW", Path.home() / ".cache" / "rietx" / "wp-2017-pass"))
JSONL = RAW / "knots.jsonl"
SUMMARY = HERE / "pass_20261226_knots_summary.md"
FAMILIES = ("si640c", "lab6_cbn", "lab6_660a", "nac")
STEPS = (1.5, 3.0, 5.0, 8.0)
SIZES_NM = (3.0, 6.0, 12.0, 50.0)


def _quiet() -> None:
    os.environ.update(RIETX_TELEMETRY="0", RIETX_COMPILED_THREADS="1", OPENBLAS_NUM_THREADS="1",
                      MPLBACKEND="Agg")
    warnings.simplefilter("ignore")


def _build(family: str):
    """data, structure, instrument, plan, fit keywords, a hook on the Refinement."""
    if family == "si640c":
        import group_f

        data, st, ins, plan, kw, prepare, _ = group_f.build(family)
        return data, st, ins, plan, kw, prepare
    import rietx as rx

    if family == "lab6_cbn":
        from tests import test_acceptance_lab6_cbn as lc

        st, ins = lc._inputs()
        return (rx.read_pattern(lc.PATTERN), st, ins, lc.PLAN_SHARED,
                {"two_theta_limits": lc.LIMITS}, None)
    from rietx.viz import compare as c

    key = "nac" if family == "nac" else "lab6_capillary"
    inp = c.STANDARD_BY_KEY[key].build(c.default_data_dir())
    kw = {"two_theta_limits": inp.two_theta_limits} if inp.two_theta_limits else {}
    if key == "lab6_capillary":                  # the empty capillary's pattern ends at 49.996
        kw = {"two_theta_limits": (2.0, 49.9)}
    return inp.data, inp.structure, inp.instrument, inp.plan, kw, None


def blank(task, keep: bool = False) -> dict:
    _quiet()
    import rietx as rx
    from rietx.background.auto import auto_background
    from rietx.schemas.instrument import BackgroundFixedPlusChebyshev, BackgroundPSpline
    from tests import test_window_domain as w
    from tests.test_acceptance_si640c import BLANK

    family, step = task
    row = {"part": "blank", "family": family, "step": step}
    try:
        data, st, ins, plan, kw, prepare = _build(family)
        plan.closing_window_tol = "auto"
        if step is None:
            ins.background = BackgroundFixedPlusChebyshev.from_pattern(
                rx.read_pattern(BLANK), n_terms=3, vary_scale=True, scale=1.0,
                source="APS 11-BM, empty Kapton capillary")
            if family == "si640c":               # its plan names each background row
                plan.stages[0].turn_on = [*plan.stages[0].turn_on, "instrument.background.scale"]
        else:
            choice = auto_background(data, **kw)
            row.update(hump=choice.amorphous_hump_score, shipped=choice.knot_step_deg,
                       air=choice.air_scatter)
            lo, hi = kw.get("two_theta_limits") or (data.two_theta[0], data.two_theta[-1])
            ins.background = BackgroundPSpline.for_range(
                float(lo), float(hi), knot_step_deg=step,
                lambda_smooth=choice.background.lambda_smooth)
        ref = rx.Refinement(st, ins, history=False)
        if prepare:
            prepare(ref)
        res = ref.fit(data, plan=plan, **kw)
        row.update(rows={k: list(v) for k, v in w._rows(res).items()}, rwp=res.statistics.rwp,
                   status=res.status)
        if keep:
            row["result"] = res
    except Exception as exc:  # noqa: BLE001  a refused fit is a result of the sweep
        row["error"] = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"
    return row


def planted(task) -> dict:
    _quiet()
    import numpy as np

    import rietx as rx
    from rietx.background.auto import auto_background
    from rietx.schemas.instrument import BackgroundChebyshev, BackgroundPSpline
    from tests import test_acceptance_qpa_roundrobin as q

    size, shape, seed = task
    row = {"part": "planted", "size": size, "shape": shape, "seed": seed, "steps": {}}
    try:
        phase = q.zincite_phase()
        phase.scale.value = 1.0
        for atom in phase.atoms:
            atom.biso.value = 0.6
        # 0.9 lambda / L in degrees, the Lorentzian size width at theta = 0
        phase.lor_size.value = float(np.degrees(0.9 * 1.5406 / (10.0 * size)))
        st = rx.Structure(phases=[phase])
        ins = q.qarr_instrument()
        ins.background = BackgroundChebyshev.with_terms(1)
        tt = np.arange(15.0, 120.0, 0.02)
        y = np.asarray(rx.Refinement(st, ins, history=False).predict(tt))
        y0 = np.asarray(ins.background.coefficients[0].value)
        peaks = (y - y0) * 5000.0 / float((y - y0).max())
        k = 5000.0 / float((y - y0).max())
        bkg = np.full(len(tt), 300.0)
        if shape == "hump":
            bkg = bkg + 300.0 * np.exp(-4 * np.log(2) * ((tt - 30.0) / 20.0) ** 2)
        rng = np.random.default_rng(20261226 + seed)
        counts = rng.poisson(peaks + bkg).astype(float)
        data = rx.PatternData(two_theta=tt.tolist(), intensity=counts.tolist())
        choice = auto_background(data)
        row.update(hump=choice.amorphous_hump_score, shipped=choice.knot_step_deg)
        plan = rx.RefinementPlan(stages=[
            rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]),
            rx.Stage("size", ["phases.*.lor_size"]),
            rx.Stage("biso", ["phases.*.atoms.*.biso"])])
        for step in (3.0, 8.0):
            s, i = st.model_copy(deep=True), ins.model_copy(deep=True)
            s.phases[0].scale.value = k * 0.9
            s.phases[0].lor_size.value *= 1.1
            i.background = BackgroundPSpline.for_range(15.0, 120.0, knot_step_deg=step,
                                                       lambda_smooth=choice.background.lambda_smooth)
            res = rx.Refinement(s, i, history=False).fit(data, plan=plan)
            got = {}
            for r in res.parameters:
                truth = {"phases.0.scale": k, "phases.0.lor_size": phase.lor_size.value}.get(
                    r.path, 0.6 if r.path.endswith(".biso") else None)
                if truth is not None:
                    got[r.path] = [r.value, r.stderr_uncorrected, truth]
            row["steps"][str(step)] = got
    except Exception as exc:  # noqa: BLE001
        row["error"] = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"
    return row


def run() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = [(blank, (f, s)) for f in FAMILIES for s in (None, *STEPS)]
    jobs += [(planted, (n, shape, seed)) for n in SIZES_NM for shape in ("flat", "hump")
             for seed in range(5)]
    with ProcessPoolExecutor(int(os.environ.get("WP2017_WORKERS", "4"))) as pool, \
            JSONL.open("w", encoding="utf-8", newline="\n") as f:
        for future in [pool.submit(fn, task) for fn, task in jobs]:
            row = future.result()
            f.write(json.dumps(row) + "\n")
            f.flush()
            print({k: v for k, v in row.items() if k not in ("rows", "steps")}, flush=True)


def summary() -> None:
    import numpy as np

    from tests import test_window_domain as w

    rows = [json.loads(line) for line in JSONL.read_text(encoding="utf-8").splitlines()]
    lines = ["# WP-2017, 2026-12-26: 3 deg knots, 8 deg knots and a measured blank", "",
             "Written by `pass_20261226_knots.py summary`; its docstring says what each part is.",
             "", "## Against the measured blank", "",
             "The largest move from the blank fit, in plain esd (the larger of the two), of a row",
             "that is no background coefficient; beside it the largest that is no profile term.",
             "", "| Pattern | Score | Shipped step | Step | Largest | Largest, no profile term "
             "| Rwp |", "|---" * 7 + "|"]
    base = {r["family"]: r for r in rows if r["part"] == "blank" and r["step"] is None}
    for r in rows:
        if r["part"] != "blank" or r["step"] is None:
            continue
        b = base[r["family"]]
        if "error" in r or "error" in b:
            lines.append(f"| {r['family']} | | | {r['step']:g} | {r.get('error', b.get('error'))} "
                         "| | |")
            continue
        cur, ref = ({k: tuple(v) for k, v in x["rows"].items()} for x in (r, b))
        cur = {k: v for k, v in cur.items() if k in ref}
        ref = {k: v for k, v in ref.items() if k in cur}
        big = w._shift(cur, ref, background=False)
        phys = [{k: v for k, v in x.items() if ".profile." not in k} for x in (cur, ref)]
        small = w._shift(*phys, background=False)
        lines.append(f"| {r['family']} | {r['hump']:.4f} | {r['shipped']:g} | {r['step']:g} | "
                     f"{big[0]:.2f} {big[1].removeprefix('instrument.')} | "
                     f"{small[0]:.2f} {small[1].removeprefix('instrument.')} | "
                     f"{r['rwp']:.4f} |")
    lines += ["", "## Planted truth, five seeds", "",
              "Mean over the seeds of (fitted - true) / plain esd.", "",
              "| Crystallite, nm | Background | Score | Shipped step | Step | "
              "scale | size | Zn Biso | O Biso |", "|---" * 9 + "|"]
    for size in SIZES_NM:
        for shape in ("flat", "hump"):
            part = [r for r in rows if r["part"] == "planted" and r["size"] == size
                    and r["shape"] == shape]
            bad = [r["error"] for r in part if "error" in r]
            if bad:
                lines.append(f"| {size:g} | {shape} | {bad[0]} | | | | | | |")
                continue
            for step in ("3.0", "8.0"):
                keys = list(part[0]["steps"][step])
                order = ["phases.0.scale", "phases.0.lor_size",
                         *[k for k in keys if k.endswith(".biso")]]
                z = [np.mean([(r["steps"][step][k][0] - r["steps"][step][k][2])
                              / r["steps"][step][k][1] for r in part]) for k in order]
                lines.append(f"| {size:g} | {shape} | {np.mean([r['hump'] for r in part]):.3f} | "
                             f"{'/'.join(sorted({format(r['shipped'], 'g') for r in part}))} | "
                             f"{float(step):g} | " + " | ".join(f"{v:+.1f}" for v in z) + " |")
    SUMMARY.write_bytes(("\n".join(lines) + "\n").encode())
    print("\n".join(lines))


if __name__ == "__main__":
    summary() if sys.argv[1:2] == ["summary"] else run()
