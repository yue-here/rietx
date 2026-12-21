"""X14: the joint parametric form test above and below lm.BVLS_MAX_COLUMNS.

The same joint problem is solved twice: once with the step's exact BVLS and
the driver's exact active set read by ``staged.bound_findings`` (the cut
raised past the column count), once with projected CG and the conjunction
test (the cut lowered under it).  Recorded per arm: the column count, which
paths read at a bound, the form test's statistic/p/verdict, the slope and the
status.  The family is tests/test_parametric_series.py's LaB6 ramp (synthetic,
Poisson noise), at n patterns, its truth a line or the line bowed by 1 %.
``plant`` caps every pattern's scale 1 % under its truth and the shared
Lorentzian Y under its free value, so the form test has bounds to hold.

Usage, from the worktree top level:
  RIETX_TELEMETRY=0 .venv/bin/python docs/wp/2003-batch/measure-2026-12-20/x14_measure.py \
      N BOW PLANT REGIME
one JSON line on stdout; x14_unplanted.jsonl and x14_planted.jsonl hold the
grid N in (10, 32), BOW in (0, 0.01), REGIME in (exact, cg), 2026-12-20,
macOS arm64, the worktree [dev] venv, compiled tier on.
"""
import json
import sys
import time

import numpy as np

sys.path.insert(0, ".")
import rietx as rx  # noqa: E402
import rietx.joint as joint  # noqa: E402
import rietx.optimize.lm as lm  # noqa: E402
from rietx.schemas.parametric import CoordinateTable, ParametricEquation  # noqa: E402
from tests.test_sequential import A0, RAMP, _simulate, _start_models  # noqa: E402

n, bow, plant, regime = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3] == "1", sys.argv[4]

cols = []
_orig = joint._exact_active_bounds


def _spy(outcome):
    cols.append(len(outcome.theta) + getattr(outcome, "n_aux", 0))
    return _orig(outcome)


joint._exact_active_bounds = _spy
lm.BVLS_MAX_COLUMNS = {"exact": 10**6, "cg": 1, "default": 128}[regime]

temps = np.array([300.0 + 900.0 * k / (n - 1) for k in range(n)])
u = (temps - 750.0) / 450.0
a = A0 * (1.0 + RAMP * (temps - 300.0) / 100.0) + bow * A0 * RAMP * 4.5 * (u * u - 1.0)
patterns = [_simulate(float(a[k]), seed=k) for k in range(n)]
structure, ins = _start_models()
if plant:
    # mccusker_default frees no Biso, so the bounds planted are on columns it
    # frees: every pattern's phase scale capped 1 % under its truth (one
    # load-bearing bound a pattern), and the shared Lorentzian Y capped at
    # 1e-4, under the 2.2e-4 it reaches free
    from tests.test_sequential import TRUE_SCALE
    structure.phases[0].scale.value = 0.99 * TRUE_SCALE
    structure.phases[0].scale.max = 0.99 * TRUE_SCALE
    ins.profile.y.value = min(ins.profile.y.value, 1e-4)
    ins.profile.y.max = 1e-4
t0 = time.perf_counter()
result = rx.refine_joint(
    patterns, structure, [ins] * n, plan="mccusker_default",
    declare=rx.Declaration(
        shared=["instrument.zero_shift", "instrument.profile.*"],
        parametric=[ParametricEquation(name="a", target="phases.0.cell.a",
                                       basis="polynomial", terms=[[], ["T"]])]),
    coordinates=CoordinateTable(columns={"T": temps.tolist()}, units={"T": "K"}))
dt = time.perf_counter() - t0
(form,) = result.parametric_form
tied = form.tied
at_bound = sorted(p.path for p in result.parameters if p.at_bound)
codes = sorted({d.code for d in result.diagnostics if "BOUND" in d.code or "FLOOR" in d.code
                or d.code.startswith("PARAMETRIC")})
slope = result.parametric[1]
print(json.dumps(dict(
    n=n, bow=bow, plant=plant, regime=regime, cut=lm.BVLS_MAX_COLUMNS,
    columns_last=cols[-1] if cols else None, status=result.status, seconds=round(dt, 1),
    statistic=tied.statistic, dof=tied.dof, p=tied.p_value, rejected=form.rejected,
    slope=slope.value, slope_esd=slope.esd, rwp=result.statistics.rwp,
    n_at_bound=len(at_bound), at_bound=at_bound, codes=codes)))
