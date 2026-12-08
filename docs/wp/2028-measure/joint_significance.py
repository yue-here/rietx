"""WP-2028 task 4: what the joint fit's significance test moves, on three datasets.

    .venv/bin/python docs/wp/2028-measure/joint_significance.py [lab6] [blank] [ramp]
        > docs/wp/2028-measure/joint_significance_results.txt

Run from the repository root.  Since WP-2003 C10 q2 (a) (ruled 2026-11-03) the
joint absent-phase hold reads ``joint._joint_answer_significance``: each
pattern keeps the smaller of the screen ``CompiledModel.phase_support`` and
the scale's marginal z off the joint normal matrix at unit weights.  Before,
it read the screen alone.  Each dataset is fitted twice on the current tree:

* ``aligned``: the default.
* ``screen``: ``_joint_answer_significance`` patched to return the screen,
  and ``_hold_unsupported_phases_multi`` called with no ``prior``: the pre-C10
  reading at both the answer and the next stage's start.  C10's other change,
  the instrument ``tried`` prior, runs in both arms.

Datasets, the three WP-2028's Context names:

* ``lab6``: ``tests/test_multi_histogram.py``'s LaB6 pair (0.4139 and
  0.7107 Å), ``mccusker_default`` and ``mccusker_structural``, and the same
  pair with every phase path declared per pattern.
* ``blank``: #481's seed-107 blank frame twice
  (``tests/test_joint_phase_significance.py``), shared and per pattern,
  ``mccusker_default`` as a caller runs it.
* ``ramp``: WP-1325's ZrMo2O8 ramp (Durham TOPAS tutorial 9.2, 33 patterns,
  local-only), set up by ``docs/wp/1325-measure/real_ramp.py``: the chain,
  then the joint fit with every phase path per pattern, untied and with the
  three linear equations in T.

For each fit it prints the stage holds, the support findings, every
parametric form test's pattern count, χ² and the free count, and the values
that differ between the arms.  Task 8's denominator, the free structural
columns per pattern (``statistics.structural_free_paths``), is printed beside
it.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
from rietx import joint  # noqa: E402
from rietx.model.forward import PHASE_SUPPORT_SIGMA  # noqa: E402
from rietx.optimize.statistics import data_support, structural_free_paths  # noqa: E402

SUPPORT_CODES = ("PHASE_UNCONSTRAINED", "PHASE_HELD_IN_PATTERNS",
                 "PARAMETRIC_TARGET_UNSEEN", "PARAMETRIC_FORM_REJECTED")


def _screen_only(models, mtable, outcome, held, reach, backend, **kw):
    return joint._joint_screen(models, mtable)


class Arm:
    """``with Arm(name):`` runs the body under that arm's statistic, and
    records each stage answer's (screen, significance) per pattern."""

    def __init__(self, name: str):
        self.name = name
        self.record: list[list[list[tuple[float, float]]]] = []

    def __enter__(self):
        self._saved = joint._joint_answer_significance
        self._saved_hold = joint._hold_unsupported_phases_multi
        inner = self._saved if self.name == "aligned" else _screen_only

        def spy(models, mtable, outcome, held, reach, backend, **kw):
            out = inner(models, mtable, outcome, held, reach, backend, **kw)
            screen = joint._joint_screen(models, mtable)
            self.record.append([[(float(s), float(z)) for s, z in zip(sp, zp, strict=True)]
                                for sp, zp in zip(screen, out, strict=True)])
            return out

        joint._joint_answer_significance = spy
        if self.name != "aligned":
            hold = self._saved_hold

            def screen_start(*args, **kw):
                # pre-C10, a stage's start read the screen alone: no prior
                return hold(*args, **{**kw, "prior": None})

            joint._hold_unsupported_phases_multi = screen_start
        return self

    def __exit__(self, *exc):
        joint._joint_answer_significance = self._saved
        joint._hold_unsupported_phases_multi = self._saved_hold


def fit(arm: str, make, patterns, **fit_kw) -> dict:
    with Arm(arm) as a:
        ref = make()
        t0 = time.perf_counter()
        result = ref.fit(patterns, **fit_kw)
        seconds = time.perf_counter() - t0
    s = result.statistics
    values = {p.path: (p.value, p.stderr) for p in result.parameters}
    struct = [len(structural_free_paths(t)) for t in ref.mtable.tables]
    # task 8's candidates where a structural column is free: (a) each
    # pattern's own ratio, and (c) the sum of M_ind over the joint columns
    support = None
    if any(struct):
        per = [data_support(m, t.decode(t.x0()), t)
               for m, t in zip(ref._models, ref.mtable.tables, strict=True)]
        joint_cols = {c for h, t in enumerate(ref.mtable.tables)
                      for c in structural_free_paths(t)
                      for c in [ref.mtable.free_paths[ref.mtable.col_map(h)[
                          t.free_paths.index(c)]]]}
        m_sum = sum(d.n_effective_observations or 0.0 for d in per)
        support = dict(a=[d.effective_observations_per_parameter for d in per],
                       n_joint=len(joint_cols),
                       c=m_sum / len(joint_cols) if joint_cols else None)
    return dict(arm=arm, result=result, ref=ref, seconds=seconds, record=a.record,
                support=support,
                chi2=s.chi2 * max(s.n_points - s.n_free_parameters, 1),
                n_free=s.n_free_parameters, values=values, struct=struct)


def _short(paths, n=4) -> str:
    paths = sorted(paths)
    return ", ".join(paths[:n]) + (f", … ({len(paths)})" if len(paths) > n else "")


def report(label: str, run: dict) -> None:
    r = run["result"]
    print(f"  {run['arm']:8s} {run['seconds']:6.1f} s; status {r.status}; "
          f"χ² {run['chi2']:.2f} with {run['n_free']} free; "
          f"structural free per pattern {run['struct']}")
    if run["support"]:
        sp = run["support"]
        print(f"    task 8: (a) per pattern {[None if x is None else round(x, 2) for x in sp['a']]}; "
              f"(c) Σ M_ind over {sp['n_joint']} joint columns {sp['c']:.2f}")
    for k, st in enumerate(r.stages):
        if st.held or st.released or st.collapsed:
            print(f"    stage {k} {st.name}: held {len(st.held)}, released "
                  f"{len(st.released)}, collapsed {len(st.collapsed)}")
    rec = run["record"]
    if rec:
        # per reading, in call order (a stage that solves twice reads twice):
        # the smallest (screen, z) over patterns, per phase
        for k, row in enumerate(rec):
            cells = []
            for ip in range(len(row[0])):
                s = min(p[ip][0] for p in row)
                z = min(p[ip][1] for p in row)
                cells.append(f"p{ip} {s:.3g}/{z:.3g}")
            n_below = sum(1 for p in row for ip in range(len(p)) if p[ip][1] < PHASE_SUPPORT_SIGMA)
            print(f"    reading {k}: min screen/z {'; '.join(cells)}; "
                  f"{n_below} (pattern, phase) below {PHASE_SUPPORT_SIGMA:g}σ")
    for d in r.diagnostics:
        if d.code in SUPPORT_CODES:
            print(f"    {d.code} value={d.value!r} where={_short(d.where)}")
    for t in r.parametric_form or []:
        print(f"    form {t.equation}: n_patterns {t.n_patterns}, n_subset {t.n_subset}, "
              f"rejected {t.rejected}")


def compare(a: dict, b: dict) -> None:
    """Rows present in one arm only, and values moved by more than 0.1 esd."""
    va, vb = a["values"], b["values"]
    only_a = sorted(set(va) - set(vb))
    only_b = sorted(set(vb) - set(va))
    moved = []
    for p in set(va) & set(vb):
        (x, e), (y, f) = va[p], vb[p]
        esd = max(e or 0.0, f or 0.0)
        if esd > 0 and abs(x - y) > 0.1 * esd:
            moved.append((abs(x - y) / esd, p, x, y, esd))
    moved.sort(reverse=True)
    print(f"  diff: {len(only_a)} rows only in {a['arm']}, {len(only_b)} only in {b['arm']}, "
          f"{len(moved)} shared rows moved > 0.1 esd")
    if only_a:
        print(f"    only {a['arm']}: {_short(only_a, 6)}")
    if only_b:
        print(f"    only {b['arm']}: {_short(only_b, 6)}")
    for r, p, x, y, esd in moved[:8]:
        print(f"    {p}: {x:.6g} vs {y:.6g} ({r:.2f} esd, esd {esd:.3g})")
    codes = [sorted({(d.code, d.value if isinstance(d.value, (int, float)) else None)
                     for d in run["result"].diagnostics if d.code in SUPPORT_CODES})
             for run in (a, b)]
    print(f"  support codes equal: {codes[0] == codes[1]}")


def both(label: str, make, patterns, **fit_kw) -> None:
    print(f"{label}")
    runs = [fit(arm, make, patterns, **fit_kw) for arm in ("aligned", "screen")]
    for run in runs:
        report(label, run)
    compare(*runs)
    print(flush=True)


# -- the datasets ------------------------------------------------------------

def lab6() -> None:
    from tests.test_multi_histogram import perturbed_inputs, synthesize
    patterns = [synthesize(0.41390, 3.0, 24.0, scale=5e-4, zero=0.006,
                           bkg=[40.0, -6.0, 1.5], seed=1),
                synthesize(0.71070, 6.0, 46.0, scale=9e-4, zero=-0.010,
                           bkg=[70.0, 5.0, -2.0], seed=2)]
    for declare, tag in ((None, "shared"),
                         (rx.Declaration(per_pattern=["phases.*"]), "per pattern")):
        def make(declare=declare):
            structure, instruments = perturbed_inputs()
            return rx.JointRefinement(structure, instruments, declare=declare)
        for plan in ("mccusker_default", "mccusker_structural"):
            both(f"lab6 pair, {tag}, {plan}", make, patterns, plan=plan)


def blank() -> None:
    from tests.test_phase_significance import A0, _draw, _lab6, _unfitted
    pattern = _draw(_lab6(A0, 0.0), np.random.default_rng(107))
    patterns = [pattern, pattern.model_copy(deep=True)]
    for declare, tag in ((None, "shared"),
                         (rx.Declaration(per_pattern=["phases.*"]), "per pattern")):
        def make(declare=declare):
            structure, ins = _unfitted()
            return rx.JointRefinement(structure, [ins, ins.model_copy(deep=True)],
                                      declare=declare)
        both(f"#481 blank frame twice, {tag}, mccusker_default", make, patterns,
             plan="mccusker_default")
        plan = dataclasses.replace(rx.RefinementPlan.mccusker_default(),
                                   shift_over_esd_tol=None)
        both(f"#481 blank frame twice, {tag}, mccusker_default with the 1e-9 stop "
             "(the test's plan)", make, patterns, plan=plan)


def ramp() -> None:
    spec = importlib.util.spec_from_file_location(
        "real_ramp", REPO / "docs/wp/1325-measure/real_ramp.py")
    rr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rr)
    from tests import local_data
    where = local_data.dataset(rr.DATASET)
    if where is None:
        print(f"ramp: {rr.DATASET} is not on this machine; skipped\n")
        return
    text = (where / rr.INP).read_text(encoding="utf-8", errors="replace")
    proto = rr.protocol(text)
    radius = rx.read_topas_inp(where / rr.INP).goniometer_radius_mm or 217.5
    window = range(35, 68)
    temps = [proto["temps"][k] for k in window]
    patterns = [rx.read_pattern(where / rr.RAW, scan=k) for k in window]
    start = (rr.structure(where / rr.INP), rr.instrument(proto, radius))
    t0 = time.perf_counter()
    series = rx.SequentialRefinement(*start)
    chain = series.fit(patterns, x=temps, x_label="T (K)", plan=rr.plan(),
                       two_theta_limits=proto["limits"])
    counts = [f"{c.code}{'' if c.path is None else ' on ' + c.path} {c.count} of "
              f"{c.n_patterns}" for c in chain.code_counts or [] if c.code in SUPPORT_CODES]
    print(f"ramp chain: {time.perf_counter() - t0:.1f} s; {len(chain.entries)} patterns; "
          f"support codes over the chain {counts}\n", flush=True)
    for keys, tag in (([], "untied"), (list(rr.TARGETS), "three linear equations")):
        def make(keys=keys):
            equations = [rx.ParametricEquation(name=k, target=rr.TARGETS[k],
                                               basis="polynomial", terms=[[], ["T"]])
                         for k in keys]
            return rx.JointRefinement(
                list(series.fitted_structures), list(series.fitted_instruments),
                declare=rx.Declaration(per_pattern=["phases.*"], parametric=equations),
                coordinates=rx.CoordinateTable(columns={"T": temps}, units={"T": "K"}))
        both(f"ZrMo2O8 ramp, 33 patterns, phases per pattern, {tag}", make, patterns,
             plan=rr.plan(), two_theta_limits=proto["limits"])


def main() -> None:
    which = sys.argv[1:] or ["lab6", "blank", "ramp"]
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    print("WP-2028 task 4: the joint significance test against the screen alone")
    print(f"machine   {platform.system()} {platform.machine()}, {os.cpu_count()} CPUs, "
          f"python {platform.python_version()}, numpy {np.__version__}")
    print(f"rietx     {rx.__version__} at {head}")
    print(f"load      {' '.join(f'{x:.2f}' for x in os.getloadavg())}\n", flush=True)
    for name in which:
        {"lab6": lab6, "blank": blank, "ramp": ramp}[name]()


if __name__ == "__main__":
    main()
