"""REC=<dir> python more.py k n : three phases (g3), capillary pairs (g4), more both-off seeds (g5)"""

from arms import *

k, n = int(sys.argv[1]), int(sys.argv[2])
TR = [
    ("pbso4", "quartz", "nacl"),
    ("zro2", "rutile", "quartz"),
    ("fap", "cor", "si"),
    ("quartz", "rutile", "nacl"),
    ("cor", "quartz", "si"),
    ("zro2", "cor", "nacl"),
]
WT = [(0.88, 0.1, 0.02), (0.5, 0.3, 0.2), (0.34, 0.33, 0.33)]
OFF = [
    (0, 0, 0),
    (0.5, 0, 0),
    (-0.5, 0, 0),
    (1, 0, 0),
    (-1, 0, 0),
    (0, 0.5, 0),
    (0, -0.5, 0),
    (0.5, -0.5, 0),
    (-0.5, 0.5, 0.3),
]
jobs = []
for w in WT:
    for j, t in enumerate(TR, 201):

        def go(t=t, w=w, j=j):
            d, tr, ins = mixture(t, w, j)
            return [
                fit(d, tr, ins, o, "mccusker_default", arm)
                for o in OFF
                for arm in ("base", "real", "desc-first", "desc-area")
            ]

        jobs.append((f"{'_'.join(t)}_{w[0]}_{j}", go))
jobs_run(jobs, k, n, "g3")
jobs = []
for w in (0.02, 0.1, 0.3):
    for j, (a, b) in enumerate(
        [
            ("cor", "quartz"),
            ("quartz", "rutile"),
            ("zro2", "rutile"),
            ("fap", "quartz"),
            ("cor", "nacl"),
            ("zro2", "cor"),
        ],
        301,
    ):

        def go(a=a, b=b, w=w, j=j):
            d, tr, ins = mixture((a, b), (1 - w, w), j, "cap")
            return [
                fit(d, tr, ins, o, "mccusker_default", arm)
                for o in [
                    (0, 0),
                    (0.1, 0),
                    (-0.1, 0),
                    (0.3, 0),
                    (-0.3, 0),
                    (0.5, 0),
                    (-0.5, 0),
                    (0, 0.3),
                    (0.3, 0.3),
                    (-0.3, 0.3),
                ]
                for arm in ("base", "one-first", "real")
            ]

        jobs.append((f"{a}_{b}_{w}_{j}", go))
jobs_run(jobs, k, n, "g4")
jobs = []
for sd in (401, 501, 601):
    for j, (a, b) in enumerate(PAIRS, 1):

        def go(a=a, b=b, sd=sd, j=j):
            d, tr, ins = mixture((a, b), (0.98, 0.02), sd + j)
            return [
                fit(d, tr, ins, o, "mccusker_default", arm)
                for o in [(0.5, 0.5), (-0.5, 0.5), (0.5, -0.5), (-0.5, -0.5)]
                for arm in ("base", "one-first", "real")
            ]

        jobs.append((f"{a}_{b}_{sd + j}", go))
jobs_run(jobs, k, n, "g5")
