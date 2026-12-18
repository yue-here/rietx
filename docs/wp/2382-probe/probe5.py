"""WP-2382, the held-point check's cut under Yue's ruling of 2026-12-18
("held peak: parsimony and never false positive").

The statistic stays as built: the mean of (obs - calc)/sigma over a window
centred on the held point, times sqrt(n).  This probe asks which cut keeps
every *correct* held point silent and what that cut still catches.

Arms, each on sharp and broad peaks, every seed:

- clicked: the twelve points a person clicks at troughs (they sit on peak
  tails on broad peaks, so they bias the fit), profile true;
- true: twelve points on the true background, profile true;
- true, Lorentzian width x1.3 / x0.7, Gaussian width x1.3 / x0.7: the same
  correct points under a profile held 30 % wrong (Gaussian FWHM is sqrt(W)
  here, so W goes by 1.69 / 0.49);
- broad only, partial: the clicked positions with heights moved a fraction
  f of the way from the true background to the clicked height, profile true,
  to measure the Biso bias a held curve below the cut still causes.

Each row carries, per held point, z = (obs - calc)/sigma over +-60 channels,
so a window other than 21 can be read without refitting.

Usage: python probe5.py ROOT OUT.jsonl [SEEDS [PLOTDIR]]
"""
import json
import sys
import warnings

sys.path[:0] = [sys.argv[1]]
warnings.simplefilter("ignore")
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
from tests.test_background_manual import (  # noqa: E402
    BISO,
    BROAD,
    SHARP,
    TT,
    _clicked,
    _instrument,
    _phase,
    _simulate,
    _true_background,
)

out = open(sys.argv[2], "w", encoding="utf-8")
seeds = int(sys.argv[3]) if len(sys.argv) > 3 else 8
plotdir = sys.argv[4] if len(sys.argv) > 4 else None
HALF = 60
S = rx.Stage
plan = rx.RefinementPlan(stages=[
    S("scale", ["phases.*.scale"]), S("cell", ["phases.*.cell.*"]),
    S("biso", ["phases.*.atoms.*.biso"])])
FRACTIONS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8)

for case, size in (("sharp", SHARP), ("broad", BROAD)):
    for seed in range(seeds):
        data, k = _simulate(size, seed)
        y = np.asarray(data.intensity)
        truth = _true_background()
        xc, hc = _clicked(y)
        xt = list(np.linspace(TT[0], TT[-1], 12))
        ht = list(np.interp(xt, TT, truth))
        arms = [("clicked", xc, hc, 1.0, 1.0), ("true", xt, ht, 1.0, 1.0),
                ("true, L x1.3", xt, ht, 1.3, 1.0), ("true, L x0.7", xt, ht, 0.7, 1.0),
                ("true, G x1.3", xt, ht, 1.0, 1.3), ("true, G x0.7", xt, ht, 1.0, 0.7)]
        if case == "broad":
            tc = np.interp(xc, TT, truth)
            arms += [(f"partial {f:.1f}", xc, list(tc + f * (np.asarray(hc) - tc)), 1.0, 1.0)
                     for f in FRACTIONS]
        for arm, xs, hs, lf, gf in arms:
            s = rx.Structure(phases=[_phase(lf * size, start=True)])
            s.phases[0].scale.value = 1.1 * k
            ins = _instrument(rx.BackgroundManual.from_points(xs, hs))
            ins.profile.w.value *= gf ** 2
            ref = rx.Refinement(s, ins, history=False)
            ref.hold("instrument.background.h*")
            res = ref.fit(data, plan=plan, telemetry=False)
            z = ((np.asarray(res.y_obs) - np.asarray(res.y_calc))
                 / np.asarray(res.sig()))
            idx = [int(np.argmin(np.abs(TT - x))) for x in xs]
            zs = [[float(v) for v in z[max(i - HALF, 0):i + HALF + 1]] for i in idx]
            offs = [i - max(i - HALF, 0) for i in idx]
            info = [d for d in res.diagnostics if d.code == "BACKGROUND_POINTS_HELD"][0]
            reads = [float(t.split(" reads ")[1].split(" ")[0].rstrip(","))
                     for t in info.message.split(": ", 1)[1].split(" (the mean")[0].split(", ")]
            P = {p.path: p for p in res.parameters}
            row = dict(case=case, seed=seed, arm=arm, gof=float(res.statistics.gof),
                       rwp=float(res.statistics.rwp), scale_err=P["phases.0.scale"].value / k - 1,
                       reads=reads, z=zs, centre=offs, x=[float(v) for v in xs])
            for i, lab in enumerate(BISO):
                b = P[f"phases.0.atoms.{i}.biso"]
                row[f"{lab}_err"] = b.value - BISO[lab]
                row[f"{lab}_esd"] = b.stderr
            out.write(json.dumps(row) + "\n")
            out.flush()
            if plotdir and seed == 0:
                from rietx.viz.plots import plot_result
                stem = f"{plotdir}/{case}_{arm.replace(' ', '_').replace(',', '')}"
                plot_result(res, path=stem + ".png")
                plot_result(res, path=stem + "_zoom.png", two_theta_limits=(15.0, 30.0))
