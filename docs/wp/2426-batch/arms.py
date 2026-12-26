"""WP-2426's mixtures and plans.  Arms: "base" is the plan with the option off, "real" what ships (B), "one-gain" the first round's A as a stage of its own.  A stage named pick:<rule>:<n> frees the cells of <n> phases and is resolved at its start."""

import dataclasses
import json
import os
import sys
import time

W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../..")) + "/"
sys.path[:0] = [W + "tests", W]
import numpy as np

import rietx as rx
from rietx import Parameter as P
from rietx.strategy.staged import resolve_plan

D = W + "tests/data/"
PICKED = []
_run = rx.Refinement._run_stage


def order(model, table, rule):
    v = table.decode(table.x0())
    if rule == "norm":
        z = np.asarray(model.phase_support(v))
    elif rule == "area":
        z = np.array(
            [
                float(np.sum(np.asarray(model.phase_component(i, v))))
                for i in range(len(model.phases))
            ]
        )
    elif rule == "first":
        z = -np.arange(len(model.phases), dtype=float)
    return [int(i) for i in np.argsort(-z, kind="stable")]


def gain(self, stage, data, mode, table, model, *a, **k):
    """each phase's cell alone from the same start; the order of the costs they reach"""
    cost = []
    snap = [(e, e.value, e.vary) for e in table.entries]
    held = list(self._held)
    for i in range(len(model.phases)):
        s = dataclasses.replace(stage, turn_on=[f"phases.{i}.cell.*"])
        m, out, *_ = _run(self, s, data, mode, table, model, *a, **k)
        cost.append(out.cost_final)
        for e, v, w in snap:
            e.value = v
            e.vary = w
        self._held = list(held)
    return [int(i) for i in np.argsort(cost, kind="stable")]


def run(self, stage, data, mode, table, model, *a, **k):
    if stage.name.startswith("pick:"):
        _, rule, n = stage.name.split(":")
        o = (
            gain(self, stage, data, mode, table, model, *a, **k)
            if rule == "gain"
            else order(model, table, rule)
        )
        if n == "1":
            PICKED.append(o)
        else:
            o = PICKED[-1]
        s = dataclasses.replace(stage, turn_on=[f"phases.{o[int(n) - 1]}.cell.*"])
        return _run(self, s, data, mode, table, model, *a, **k)
    return _run(self, stage, data, mode, table, model, *a, **k)


rx.Refinement._run_stage = run


def plan_for(name, arm, kind, nph, mode="rietveld"):
    p = resolve_plan(name, mode, kind)
    p = dataclasses.replace(
        p, stages=[dataclasses.replace(s, one_phase_first=False) for s in p.stages]
    )
    st = list(p.stages)
    i = [s.name for s in st].index("cell")
    c = st[i]
    if arm == "base":
        return p
    if arm == "real":
        return resolve_plan(name, mode, kind)
    if arm.startswith("one-"):
        new = [dataclasses.replace(c, name=f"pick:{arm[4:]}:1")]
        st[i:i] = new
    elif arm.startswith("desc-"):
        st[i : i + 1] = [
            dataclasses.replace(c, name=f"pick:{arm[5:]}:{n + 1}") for n in range(nph)
        ]  # last frees all, cumulative
    elif arm.startswith("late-"):  # minors wait until the widths have followed the major
        j = max(k for k, s in enumerate(st) if s.name in ("profile", "sample_profile"))
        st[i] = dataclasses.replace(c, name=f"pick:{arm[5:]}:1")
        st.insert(j + 1, c)
    return dataclasses.replace(p, stages=st)


def cell(a, b=None, c=None, al=90, be=90, ga=90):
    b = b or a
    c = c or a
    return rx.Cell(
        a=P(value=a),
        b=P(value=b),
        c=P(value=c),
        alpha=P(value=al),
        beta=P(value=be),
        gamma=P(value=ga),
    )


def at(l, s, x, y, z, b):
    return rx.Atom(label=l, species=s, x=P(value=x), y=P(value=y), z=P(value=z), biso=P(value=b))


def ph(name, sg, c, atoms):
    return rx.Phase(name=name, space_group=sg, cell=c, atoms=atoms, scale=P(value=1.0, min=0))


def nacl():
    return ph(
        "NaCl",
        "F m -3 m",
        cell(5.6402),
        [at("Na1", "Na", 0, 0, 0, 1.0), at("Cl1", "Cl", 0.5, 0.5, 0.5, 1.0)],
    )


def rutile():
    return ph(
        "Rutile",
        "P 42/m n m",
        cell(4.5937, 4.5937, 2.9587),
        [at("Ti1", "Ti", 0, 0, 0, 0.4), at("O1", "O", 0.3053, 0.3053, 0, 0.6)],
    )


def cor():
    return ph(
        "Corundum",
        "R -3 c:H",
        cell(4.7592, 4.7592, 12.9918, 90, 90, 120),
        [at("Al1", "Al", 0, 0, 0.3522, 0.3), at("O1", "O", 0.3063, 0, 0.25, 0.35)],
    )


def quartz():
    return ph(
        "Quartz",
        "P 32 2 1",
        cell(4.9134, 4.9134, 5.4052, 90, 90, 120),
        [at("Si1", "Si", 0.4697, 0, 2 / 3, 0.5), at("O1", "O", 0.4135, 0.2669, 0.7858, 1.0)],
    )


def zro2():
    return ph(
        "ZrO2",
        "P 1 21/c 1",
        cell(5.1505, 5.2116, 5.3173, 90, 99.23, 90),
        [
            at("Zr1", "Zr", 0.2754, 0.0395, 0.2083, 0.4),
            at("O1", "O", 0.0700, 0.3317, 0.3447, 0.6),
            at("O2", "O", 0.4496, 0.7569, 0.4792, 0.6),
        ],
    )


def si():
    return ph("Si", "F d -3 m:2", cell(5.4310), [at("Si1", "Si", 0.125, 0.125, 0.125, 0.5)])


def fap():
    p = rx.Structure.from_cif(D + "fluorapatite.cif").phases[0].model_copy(deep=True)
    p.name = "FAP"
    p.scale.value = 1.0
    return p


def pbso4():
    import test_acceptance_pbso4_round_robin as q

    p = q._single_crystal_structure().phases[0].model_copy(deep=True)
    p.name = "PbSO4"
    p.scale.value = 1.0
    return p


F = dict(zro2=zro2, fap=fap, pbso4=pbso4, quartz=quartz, cor=cor, rutile=rutile, nacl=nacl, si=si)
MAJ = ["zro2", "fap", "pbso4", "quartz", "cor"]
MIN = ["rutile", "nacl", "si", "cor", "quartz"]
PAIRS = [(a, b) for a in MAJ for b in MIN if a != b and (a, b) != ("quartz", "cor")]
M = dict(
    zro2=492.9,
    fap=1008.6,
    pbso4=1213.0,
    quartz=180.25,
    cor=611.8,
    rutile=159.7,
    nacl=233.8,
    si=224.7,
)
V = dict(
    zro2=140.9, fap=523.0, pbso4=318.0, quartz=113.0, cor=254.8, rutile=62.4, nacl=179.4, si=160.2
)


def bg(*v):
    return rx.BackgroundChebyshev(coefficients=[P(value=x) for x in v])


def lab():
    i = rx.Instrument.bragg_brentano(radiation="CuKa")
    i.profile.w.value = 0.004
    i.profile.x.value = 0.04
    i.background = bg(200.0, -40.0, 16.0, 0.0)
    return i


def cap():
    i = rx.Instrument.debye_scherrer(0.7)
    i.profile.w.value = 0.0006
    i.profile.x.value = 0.01
    i.background = bg(200.0, -40.0, 16.0, 0.0)
    return i


def make(st, ins, tt, seed, peak=2e4):
    r = rx.Refinement(st, ins, history=False)
    y = np.asarray(r.predict(tt))
    b = np.asarray(r.background(tt))
    f = peak / np.max(y - b)
    for p in st.phases:
        p.scale.value *= f
    y = np.asarray(rx.Refinement(st, ins, history=False).predict(tt))
    yo = np.random.default_rng(seed).poisson(np.maximum(y, 0)).astype(float)
    return rx.PatternData(two_theta=list(map(float, tt)), intensity=list(map(float, yo)))


def mixture(names, wts, seed, geo="lab"):
    """planted weight fractions wts; scales are s ~ w/(M V)"""
    s = rx.Structure(phases=[F[n]() for n in names])
    for p, n, w in zip(s.phases, names, wts):
        p.scale.value = w / (M[n] * V[n]) * 1e4
    ins = lab() if geo == "lab" else cap()
    tt = np.arange(18, 110, 0.02) if geo == "lab" else np.arange(5, 50, 0.005)
    return make(s, ins, tt, seed), s, ins


def shift(st, offs):
    for p, o in zip(st.phases, offs):
        for x in "abc":
            getattr(p.cell, x).value *= 1 + o / 100


def fit(d, tr, ins, offs, plan, arm, flat=False):
    st = tr.model_copy(deep=True)
    i = ins.model_copy(deep=True)
    i.background = rx.BackgroundChebyshev.with_terms(6)
    i.background.coefficients[0].value = float(np.percentile(d.intensity, 5))
    shift(st, offs)
    if flat:  # the scales a user types: one number for all
        g = float(np.mean([p.scale.value for p in st.phases]))
        for p in st.phases:
            p.scale.value = g
    PICKED.clear()
    r = rx.Refinement(st, i, history=False)
    t = time.perf_counter()
    try:
        res = r.fit(d, plan=plan_for(plan, arm, i.geometry.kind, len(st.phases)))
    except Exception as e:
        return dict(offs=offs, arm=arm, err=str(e)[:100])
    q = {x.name: x for x in res.qpa.phases} if res.qpa else {}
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
        wt=[q[p.name].weight_fraction for p in tr.phases] if q else None,
        pick=PICKED[-1]
        if PICKED
        else next(([x.first_phase] for x in res.stages if x.first_phase is not None), None),
        codes=[x.code for x in res.diagnostics if x.level != "info"],
    )


def jobs_run(jobs, k, n, tag, budget=1e9):
    """each job: (key, function returning a list); files are the record, so a killed run resumes"""
    O = os.environ["REC"] + "/"
    t0 = time.time()
    for q, (key, fn) in enumerate(jobs):
        f = O + f"{tag}__{key}.json"
        if q % n != k or os.path.exists(f):
            continue
        json.dump(fn(), open(f, "w"))
