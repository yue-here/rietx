"""WP-2321, 2026-12-20: why fluorite's Biso rises in the CPD sample-1 mixtures.

Run from the repository root, one arm per call::

    RIETX_TELEMETRY=0 PYTHONPATH=. .venv/bin/python docs/wp/2321-probe/biso_rise.py ARM SAMPLE

SAMPLE is a stem under ``tests/data/qarr`` (``fluorite``, ``cpd-1e``, ...).
Every arm is the round-robin suite's ``qpa_plan`` with dispersion declared on.

  base SAMPLE          Biso, fluorite Biso's largest correlations, background absorption
  rough SAMPLE         plus Suortti roughness refined in a last stage
  synth SAMPLE SEED    fit SAMPLE, rebuild its model with fluorite's Biso at the pure
                       value, add Poisson noise, refit with the same protocol
  refl SAMPLE hold|free  fluorite's per-reflection obs/calc after the fit, its Biso
                       held at the pure value (hold) or refined (free)
  po SAMPLE            plus March-Dollase on fluorite along [111], started at r = 0.9
  zoom SAMPLE          zoomed plots of fluorite's 111, 220 and 422 lines
  no111 SAMPLE         fluorite's 111 region (27.6-29.0 deg) cut from the data

Results and plots go to ``tests/output/wp2321/biso_rise/``; the numbers are in
``RESULTS.md`` beside this file.
"""
import json
import sys
from pathlib import Path

import numpy as np

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import Dispersion, RoughnessSuortti
from rietx.viz.plots import plot_result
from tests.test_acceptance_qpa_roundrobin import (
    DATA,
    corundum_phase,
    fluorite_phase,
    qarr_instrument,
    qpa_plan,
    seed_scales,
    zincite_phase,
)

OUT = Path("tests/output/wp2321/biso_rise")
OUT.mkdir(parents=True, exist_ok=True)
#: fluorite's pure-phase Biso, the 2026-12-04 entry's (re-measured by ``base fluorite``)
PURE_FL = {"Ca": 0.529, "F": 0.726}


def phases_for(sample):
    if sample in ("corundum", "zincite", "fluorite"):
        return [{"corundum": corundum_phase, "zincite": zincite_phase,
                 "fluorite": fluorite_phase}[sample]()]
    return [corundum_phase(), zincite_phase(), fluorite_phase()]


def fit(data, phases, *, rough=False):
    ins = qarr_instrument()
    ins.source.dispersion = Dispersion()
    plan = qpa_plan()
    if rough:
        ins.geometry.surface_roughness = RoughnessSuortti()
        plan.stages.append(rx.Stage("roughness",
                                    ["instrument.geometry.surface_roughness.*"], seed=0.3))
    structure = rx.Structure(phases=phases)
    seed_scales(structure, ins, data)
    ref = rx.Refinement(structure, ins)
    return ref, ref.fit(data, plan=plan)


def report(tag, ref, result):
    names = [p.name for p in ref.structure.phases]
    ifl = names.index("fluorite") if "fluorite" in names else None
    rows = {p.path: p for p in result.parameters}
    out = {"tag": tag, "rwp": result.statistics.rwp, "status": result.status}
    out["biso"] = {k: [v.value, v.stderr] for k, v in rows.items() if k.endswith(".biso")}
    out["scale"] = {k: [v.value, v.stderr] for k, v in rows.items() if k.endswith(".scale")}
    out["other"] = {k: [v.value, v.stderr] for k, v in rows.items()
                    if "surface_roughness" in k or k.endswith(("lor_size", "lor_strain",
                                                              "gauss_size", "gauss_strain"))
                    or k.startswith("instrument.profile")}
    if result.qpa is not None and len(names) > 1:
        out["wt"] = {r.name: 100 * r.weight_fraction for r in result.qpa.phases}
    if result.identifiability is not None:
        out["bkg_abs"] = {k: v for k, v in result.identifiability.background_absorption.items()
                          if k.endswith(".biso") or k.endswith(".scale")}
    if ifl is not None and ref._answer_covariance is not None:
        _res, table, _t, _se, corr, _d = ref._answer_covariance
        paths = list(table.free_paths)
        corr = None if corr is None else np.asarray(corr)
        cc = {}
        for lab_i, lab in enumerate(("Ca", "F")):
            p = f"phases.{ifl}.atoms.{lab_i}.biso"
            if corr is not None and p in paths and corr.ndim == 2:
                i = paths.index(p)
                order = np.argsort(-np.abs(corr[i]))
                cc[lab] = [(paths[j], round(float(corr[i, j]), 3))
                           for j in order if j != i][:8]
        out["corr"] = cc
    plot_result(result, path=OUT / f"{tag}.png")
    print(json.dumps(out, indent=1, default=str), flush=True)
    (OUT / f"{tag}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return out


def synthetic(ref, data, fl_biso, seed):
    s = ref.structure.model_copy(deep=True)
    ins = ref.instrument.model_copy(deep=True)
    model0 = compile_model(s, ins, data, mode="rietveld")
    t0 = ParameterTable(s, ins)
    y0 = np.asarray(model0.evaluate(t0.decode(t0.x0())))
    fl = [p for p in s.phases if p.name == "fluorite"][0]
    for a in fl.atoms:
        a.biso.value = fl_biso[a.label]
    model = compile_model(s, ins, data, mode="rietveld")
    table = ParameterTable(s, ins)
    y = np.asarray(model.evaluate(table.decode(table.x0())))
    rng = np.random.default_rng(seed)
    yn = rng.poisson(np.clip(y, 0, None)).astype(float)
    yc = np.asarray(ref.result_.y_calc)
    print("synthetic: model at fitted values vs y_calc, max rel diff",
          float(np.max(np.abs(y0 - yc) / np.maximum(yc, 1))), flush=True)
    return rx.PatternData(two_theta=np.asarray(data.two_theta), intensity=yn)


if __name__ == "__main__":
    arm, sample = sys.argv[1], sys.argv[2]
    data = rx.read_pattern(DATA / f"{sample}.prn")
    if arm == "base":
        ref, res = fit(data, phases_for(sample))
        report(f"base_{sample}", ref, res)
    elif arm == "rough":
        ref, res = fit(data, phases_for(sample), rough=True)
        report(f"rough_{sample}", ref, res)
    elif arm == "synth":
        seed = int(sys.argv[3])
        ref, res = fit(data, phases_for(sample))
        biso = {a.label: a.biso.value for a in ref.structure.phases[2].atoms}
        print("fitted fluorite Biso on data", biso, flush=True)
        syn = synthetic(ref, data, PURE_FL, seed)
        ref2, res2 = fit(syn, phases_for(sample))
        report(f"synth_{sample}_{seed}", ref2, res2)


def per_reflection(sample, hold):
    """Fluorite's per-reflection obs/calc after a fit; fluorite's Biso held at
    the pure-phase value when ``hold``."""
    data = rx.read_pattern(DATA / f"{sample}.prn")
    phases = phases_for(sample)
    ifl = [p.name for p in phases].index("fluorite")
    ins = qarr_instrument()
    ins.source.dispersion = Dispersion()
    globs = tuple(f"phases.{i}.atoms.*.biso" for i in range(len(phases))
                  if not (hold and i == ifl))
    plan = qpa_plan(biso_globs=globs) if globs else qpa_plan()
    if hold:
        for a in phases[ifl].atoms:
            a.biso.value, a.biso.vary = PURE_FL[a.label], False
        if not globs:
            plan.stages = [s for s in plan.stages if s.name != "biso"]
    structure = rx.Structure(phases=phases)
    seed_scales(structure, ins, data)
    ref = rx.Refinement(structure, ins)
    res = ref.fit(data, plan=plan)
    tag = f"refl_{sample}_{'hold' if hold else 'free'}"
    report(tag, ref, res)
    model = compile_model(ref.structure, ref.instrument, data, mode="rietveld")
    table = ParameterTable(ref.structure, ref.instrument)
    y, bkg, parts = model.evaluate_parts(table.decode(table.x0()))
    y, bkg = np.asarray(y), np.asarray(bkg)
    parts = [np.asarray(p) for p in parts]
    tt = np.asarray(model.tt)
    obs = np.asarray(data.intensity)[np.isin(np.asarray(data.two_theta), tt)] \
        if len(tt) != len(data.intensity) else np.asarray(data.intensity)
    sig = np.sqrt(np.maximum(obs, 1.0))
    pos = np.asarray(res.ticks["fluorite"])
    hkl = [tuple(h) for h in res.tick_hkl["fluorite"]]
    first = {}
    for p, h in zip(pos, hkl):
        first[h] = min(p, first.get(h, 1e9))
    lam = 1.540593
    rows = []
    for h, p in sorted(first.items(), key=lambda kv: kv[1]):
        win = (tt > p - 0.35) & (tt < p + 0.6)
        fl = parts[ifl][win].sum()
        tot = (y - bkg)[win].sum()
        if fl <= 0:
            continue
        d = (obs - y)[win].sum()
        s2 = (np.sin(np.radians(p / 2)) / lam) ** 2
        rows.append({"hkl": h, "tt": round(float(p), 2), "s2": round(float(s2), 4),
                     "fl_share": round(float(fl / tot), 3),
                     "ratio": round(float(1 + d / fl), 4),
                     "ratio_esd": round(float(np.sqrt((sig[win] ** 2).sum()) / fl), 4)})
    for r in rows:
        print(r, flush=True)
    (OUT / f"{tag}_refl.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__" and sys.argv[1] == "refl":
    per_reflection(sys.argv[2], sys.argv[3] == "hold")


def po_fit(sample):
    """The suite's protocol plus a March-Dollase block on fluorite along [111]
    (fluorite's octahedral cleavage), refined in a last stage."""
    from rietx.schemas.structure import PreferredOrientation
    data = rx.read_pattern(DATA / f"{sample}.prn")
    phases = phases_for(sample)
    ifl = [p.name for p in phases].index("fluorite")
    phases[ifl] = phases[ifl].model_copy(
        update={"preferred_orientation": PreferredOrientation(axis=(1, 1, 1), r=rx.Parameter(value=0.9, min=0.3, max=3.0))})
    ins = qarr_instrument()
    ins.source.dispersion = Dispersion()
    plan = qpa_plan()
    plan.stages.append(rx.Stage("po", [f"phases.{ifl}.preferred_orientation.r"]))
    structure = rx.Structure(phases=phases)
    seed_scales(structure, ins, data)
    ref = rx.Refinement(structure, ins)
    res = ref.fit(data, plan=plan)
    out = report(f"po_{sample}", ref, res)
    r = {p.path: (p.value, p.stderr) for p in res.parameters}
    print("march r", r.get(f"phases.{ifl}.preferred_orientation.r"), flush=True)
    return out


def zoom(tag_sample):
    """Zoomed plots of the strongest fluorite lines from a base fit."""
    data = rx.read_pattern(DATA / f"{tag_sample}.prn")
    ref, res = fit(data, phases_for(tag_sample))
    for lo, hi in ((27.5, 29.2), (46.3, 48.0), (86.5, 88.5)):
        plot_result(res, path=OUT / f"zoom_{tag_sample}_{lo:.0f}.png",
                    two_theta_limits=(lo, hi))


if __name__ == "__main__" and sys.argv[1] == "po":
    po_fit(sys.argv[2])
if __name__ == "__main__" and sys.argv[1] == "zoom":
    zoom(sys.argv[2])


def no111(sample):
    """The suite's protocol with fluorite's 111 region (27.6-29.0 deg) cut."""
    data = rx.read_pattern(DATA / f"{sample}.prn")
    tt = np.asarray(data.two_theta)
    keep = (tt < 27.6) | (tt > 29.0)
    data = rx.PatternData(two_theta=tt[keep], intensity=np.asarray(data.intensity)[keep])
    ref, res = fit(data, phases_for(sample))
    report(f"no111_{sample}", ref, res)


if __name__ == "__main__" and sys.argv[1] == "no111":
    no111(sys.argv[2])
