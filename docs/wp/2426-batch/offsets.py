"""REC=<dir> python offsets.py k n: finer cell offsets, planted 2 wt% pairs and the CPD round-robin mixtures"""

# isort: skip_file
from arms import *  # sets sys.path for the tests' helpers
import test_acceptance_qpa_roundrobin as q

from rietx.schemas.instrument import Dispersion

k, n = int(sys.argv[1]), int(sys.argv[2])
PH = dict(
    corundum=q.corundum_phase,
    zincite=q.zincite_phase,
    fluorite=q.fluorite_phase,
    brucite=q.brucite_phase,
    magnetite=q.magnetite_phase,
    zircon=q.zircon_phase,
)


def real(name, plan, off, arm):
    W = q.WEIGHED[name]
    names = sorted(W, key=lambda x: -W[x])
    s = rx.Structure(phases=[PH[x]() for x in names])
    i = q.qarr_instrument()
    i.source.dispersion = Dispersion()
    d = rx.read_pattern(q.DATA / f"{name}.prn")
    q.seed_scales(s, i, d)
    start = s.model_copy(deep=True)
    for p, o in zip(s.phases, off):
        for x in "abc":
            getattr(p.cell, x).value *= 1 + o / 100
    r = rx.Refinement(s, i, history=False)
    t = time.perf_counter()
    try:
        res = r.fit(d, plan=plan_for(plan, arm, i.geometry.kind, len(s.phases)))
    except Exception as e:
        return dict(offs=off, arm=arm, err=str(e)[:100])
    z = {x.name: x.weight_fraction for x in res.qpa.phases}
    return dict(
        offs=off,
        arm=arm,
        s=time.perf_counter() - t,
        it=sum(x.n_iterations for x in res.stages),
        gof=res.statistics.gof,
        rwp=res.statistics.rwp,
        weighed=[W[x] for x in names],
        wt=[z[x] for x in names],
        cells=[[getattr(p.cell, x).value for x in "abc"] for p in r.fitted_structure.phases],
        start=[[getattr(p.cell, x).value for x in "abc"] for p in start.phases],
        dc=[
            max(abs(getattr(a.cell, x).value / getattr(b.cell, x).value - 1) * 100 for x in "abc")
            for a, b in zip(r.fitted_structure.phases, start.phases)
        ],
        pick=next(([x.first_phase] for x in res.stages if x.first_phase is not None), None),
        codes=[x.code for x in res.diagnostics if x.level != "info"],
    )


jobs = []
A = ("base", "real")
for w in (0.01, 0.02):
    for sdx in (0, 100):
        for j, (a, b) in enumerate(PAIRS, 1):

            def go(a=a, b=b, sd=j + sdx, w=w):
                d, tr, ins = mixture((a, b), (1 - w, w), sd)
                return [
                    fit(d, tr, ins, (o, 0), "mccusker_default", arm)
                    for o in (0.3, -0.3, 0.5, -0.5, 0.75, -0.75, 1, -1)
                    for arm in A
                ]

            jobs.append((f"{a}_{b}_{w}_{j + sdx}", go))
for name in q.WEIGHED:

    def go(name=name):
        m = len(q.WEIGHED[name])
        return [
            real(name, "mccusker_default", (o,) + (0,) * (m - 1), arm)
            for o in (0.2, -0.2, 0.4, -0.4, 0.6, -0.6, 0.7, -0.7, 0.8, -0.8, 0.9, -0.9, 1, -1)
            for arm in A
        ]

    jobs.append((name, go))
jobs_run(jobs, k, n, "v1")
