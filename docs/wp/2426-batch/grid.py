"""REC=<dir> python grid.py k n: part k of n of the weight-fraction grid (220 mixtures of about 25 s; 220 parts give one mixture each)"""

from arms import *

k, n = int(sys.argv[1]), int(sys.argv[2])
OFF = [
    (0, 0),
    (0.3, 0),
    (-0.3, 0),
    (0.5, 0),
    (-0.5, 0),
    (1, 0),
    (-1, 0),
    (0, 0.5),
    (0, -0.5),
    (0.5, 0.5),
    (-0.5, 0.5),
]
ARMS = ["base", "one-first", "real"]
jobs = []
for w in (0.02, 0.1, 0.3, 0.05):
    for sdx in (0, 100) if w == 0.02 else (0,):
        for j, (a, b) in enumerate(PAIRS, 1):
            for plan in ("mccusker_structural", "mccusker_default"):

                def go(a=a, b=b, plan=plan, sd=j + sdx, w=w):
                    d, tr, ins = mixture((a, b), (1 - w, w), sd)
                    return [
                        fit(d, tr, ins, o, plan, arm)
                        for o in OFF
                        for arm in (ARMS if w == 0.02 else ARMS[::2])
                    ]

                jobs.append((f"{a}_{b}_{w}_{j + sdx}_{plan}", go))
jobs_run(jobs, k, n, "g2")
