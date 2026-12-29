"""``fit(pawley_intensity_penalty=0.3)`` on the WP's real patterns and the seven standards.

python penalty_real.py ROOT WORKERS [PLOT_DIR]

Each background is compared with the Rietveld fit of the same pattern, a reference and not
a truth, over the last tenth of the range.  The esd shift is the change of the first free
cell length from the plain Pawley fit, in that fit's esd.
"""
import multiprocessing as mp
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ARGS = sys.argv[1:]
sys.argv = sys.argv[:2]

import numpy as np  # noqa: E402
import real_patterns as R  # noqa: E402
import standards_band as S  # noqa: E402

import rietx as rx  # noqa: E402

PLOTS = Path(ARGS[2]) if len(ARGS) > 2 else None
W = 0.3


def real(name, mode, arm, w):
    data, s, ins, _ = R.inputs(name)
    ins.background = R.background(arm, data)
    return rx.Refinement(s, ins, history=False).fit(
        data, plan=R.plan(), mode=mode, telemetry=False, pawley_intensity_penalty=w)


def standard(key, mode, arm, w):
    i = S.C.STANDARD_BY_KEY[key].build(S.B.ROOT / "tests" / "data")
    if arm == "auto p-spline":
        i.instrument.background = rx.auto_background(i.data, seed=True).background
    return rx.Refinement(i.structure, i.instrument, history=False).fit(
        i.data, plan=i.plan, two_theta_limits=i.two_theta_limits, mode=mode,
        telemetry=False, pawley_intensity_penalty=w)


def job(a):
    kind, name, arm = a
    fn = real if kind == "real" else standard
    ref = np.asarray(fn(name, "rietveld", "chebyshev 6" if kind == "real" else arm, None).y_background)
    res = {w: fn(name, "pawley", arm, w) for w in (None, W)}
    tt = np.asarray(res[None].two_theta)
    end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    line = f"{name:16s}{arm:16s}"
    for w, r in res.items():
        yb = np.asarray(r.y_background)
        line += (f"  {'penalty 0.3' if w else 'no penalty'}: Rwp {100*r.statistics.rwp:5.2f} background "
                 f"against Rietveld end {100*(yb/ref-1)[end].mean():+5.1f}% mean |.| "
                 f"{100*abs(yb/ref-1).mean():4.1f}%")
        if PLOTS is not None and arm != "auto p-spline":
            from rietx.viz.plots import plot_result
            PLOTS.mkdir(parents=True, exist_ok=True)
            tag = f"{name.replace(' ', '_')}_{'w03' if w else 'plain'}_{arm.replace(' ', '_')}"
            plot_result(r, path=PLOTS / f"{tag}.png")
            plot_result(r, path=PLOTS / f"{tag}_end.png",
                        two_theta_limits=(float(tt[end][0]), float(tt[-1])))
    p, q = ([x for x in r.parameters if ".cell." in x.path and x.stderr] for r in res.values())
    if p and q:
        line += f"  cell shift {(q[0].value - p[0].value) / p[0].stderr:+.2f} esd"
    return line


if __name__ == "__main__":
    jobs = [("real", n, a) for n in R.PATTERNS for a in R.ARMS]
    jobs += [("standard", k, a) for k in S.KEYS for a in ("recipe", "auto p-spline")]
    with ProcessPoolExecutor(int(ARGS[1]), mp_context=mp.get_context("spawn")) as ex:
        for line in ex.map(job, jobs):
            print(line, flush=True)
