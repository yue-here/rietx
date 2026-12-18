"""WP-2382, the held-point check's false-alarm question (generality review).

The reading is the mean of (obs - calc)/sigma over 21 channels, times sqrt(21),
with no division by the fit's goodness of fit.  This probe asks how it reads on
held points that sit on the TRUE background while the peak profile is wrong:
the Lorentzian size width held 30 % too wide or 30 % too narrow.  It also reads
every arm both raw and divided by GoF = sqrt(chi2_red).

Usage: python probe4.py ROOT OUT.jsonl [SEEDS]
"""
import json
import sys
import warnings

sys.path[:0] = [sys.argv[1]]
warnings.simplefilter("ignore")
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
from tests.test_background_manual import (  # noqa: E402
    BROAD, SHARP, TT, _clicked, _instrument, _phase, _simulate, _true_background)

out = open(sys.argv[2], "w", encoding="utf-8")
seeds = int(sys.argv[3]) if len(sys.argv) > 3 else 4
S = rx.Stage
plan = rx.RefinementPlan(stages=[
    S("scale", ["phases.*.scale"]), S("cell", ["phases.*.cell.*"]),
    S("biso", ["phases.*.atoms.*.biso"])])
for case, size in (("sharp", SHARP), ("broad", BROAD)):
    for seed in range(seeds):
        data, k = _simulate(size, seed)
        y = np.asarray(data.intensity)
        xs_clicked, hs_clicked = _clicked(y)
        truth = _true_background()
        xs_true = list(np.linspace(TT[0], TT[-1], 12))
        hs_true = list(np.interp(xs_true, TT, truth))
        for arm, xs, hs, width in (
                ("clicked, profile true", xs_clicked, hs_clicked, size),
                ("true points, profile true", xs_true, hs_true, size),
                ("true points, width x1.3", xs_true, hs_true, 1.3 * size),
                ("true points, width x0.7", xs_true, hs_true, 0.7 * size)):
            s = rx.Structure(phases=[_phase(width, start=True)])
            s.phases[0].scale.value = 1.1 * k
            ref = rx.Refinement(s, _instrument(rx.BackgroundManual.from_points(xs, hs)),
                                history=False)
            ref.hold("instrument.background.h*")
            res = ref.fit(data, plan=plan, telemetry=False)
            info = [d for d in res.diagnostics if d.code == "BACKGROUND_POINTS_HELD"][0]
            reads = [float(t.split(" reads ")[1].split(",")[0].split(" ")[0])
                     for t in info.message.split(": ", 1)[1].split(" (the mean")[0].split(", ")]
            gof = float(res.statistics.gof)
            out.write(json.dumps({"case": case, "seed": seed, "arm": arm, "gof": gof,
                                  "reads": reads}) + "\n")
            out.flush()
