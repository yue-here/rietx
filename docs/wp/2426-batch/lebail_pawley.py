"""REC=<dir> python lebail_pawley.py k n: Le Bail and Pawley with two phases; held and unfreed cells"""

from arms import *

k, n = int(sys.argv[1]), int(sys.argv[2])


def fit2(d, tr, ins, offs, mode, plan, arm):
    st = tr.model_copy(deep=True)
    i = ins.model_copy(deep=True)
    i.background = rx.BackgroundChebyshev.with_terms(6)
    i.background.coefficients[0].value = float(np.percentile(d.intensity, 5))
    shift(st, offs)
    p = resolve_plan(plan, mode, i.geometry.kind)
    if arm == "real":
        p = dataclasses.replace(
            p, stages=[dataclasses.replace(s, one_phase_first=s.name == "cell") for s in p.stages]
        )
    if arm == "base":
        p = dataclasses.replace(
            p, stages=[dataclasses.replace(s, one_phase_first=False) for s in p.stages]
        )
    r = rx.Refinement(st, i, history=False)
    t = time.perf_counter()
    try:
        res = r.fit(d, plan=p, mode=mode)
    except Exception as e:
        return dict(offs=offs, arm=arm, err=str(e)[:100])
    dc = [
        max(abs(getattr(a.cell, x).value / getattr(b.cell, x).value - 1) * 100 for x in "abc")
        for a, b in zip(r.fitted_structure.phases, tr.phases)
    ]
    return dict(
        offs=offs,
        arm=arm,
        s=time.perf_counter() - t,
        it=sum(x.n_iterations for x in res.stages),
        gof=res.statistics.gof,
        dc=dc,
        pick=next(([x.first_phase] for x in res.stages if x.first_phase is not None), None),
        codes=[x.code for x in res.diagnostics if x.level != "info"],
    )


jobs = []
for w in (0.02, 0.1, 0.3):
    for j, (a, b) in enumerate(
        [
            ("cor", "quartz"),
            ("quartz", "rutile"),
            ("zro2", "rutile"),
            ("fap", "si"),
            ("cor", "nacl"),
            ("quartz", "nacl"),
        ],
        701,
    ):
        for mode, plan in (("lebail", "profile_only"), ("pawley", "pawley_default")):

            def go(a=a, b=b, w=w, j=j, mode=mode, plan=plan):
                d, tr, ins = mixture((a, b), (1 - w, w), j)
                return [
                    fit2(d, tr, ins, o, mode, plan, arm)
                    for o in [(0, 0), (0.3, 0), (-0.3, 0), (0.5, 0), (-0.5, 0), (0, 0.3), (0, -0.3)]
                    for arm in ("base", "real")
                ]

            jobs.append((f"{a}_{b}_{w}_{mode}", go))
jobs_run(jobs, k, n, "g6")
