"""WP-2321, 2026-12-20 (second runner): the three next measurements on fluorite's Biso.

Run from the repository root, one arm per call::

    RIETX_TELEMETRY=0 PYTHONPATH=. .venv/bin/python docs/wp/2321-probe/biso_next.py ARM SAMPLE

SAMPLE is a stem under ``tests/data/qarr``.  Every arm is the round-robin
suite's ``qpa_plan`` with dispersion declared on, changed where the arm says.

  allrefl SAMPLE   every phase's Biso held at its own pure-phase value; each
                   phase's per-reflection obs/calc, and the Biso a weighted line
                   through ln(obs/calc) against s^2 says the held fit lacks
  pawley SAMPLE    fluorite as a Pawley phase (its intensities free, the other
                   two phases Rietveld); writes fluorite's extracted |F|^2 table
  pawcmp A B       compares two ``pawley`` tables, A over B, per reflection
  instfix SAMPLE   zero shift, specimen displacement and axial divergence held
                   at the pure-fluorite fit's values; fluorite's Biso free

Results and plots go to ``tests/output/wp2321/biso_next/``; the numbers are in
``RESULTS.md`` beside this file.
"""
import json
import sys
from pathlib import Path

import numpy as np

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import Dispersion
from rietx.viz.plots import plot_result
from tests.test_acceptance_qpa_roundrobin import (
    DATA,
    WEIGHED,
    corundum_phase,
    fluorite_phase,
    qarr_instrument,
    qpa_plan,
    seed_scales,
    zincite_phase,
)

OUT = Path("tests/output/wp2321/biso_next")
OUT.mkdir(parents=True, exist_ok=True)
#: each phase's pure-phase Biso, RESULTS.md (2026-12-04, re-measured 2026-12-20)
PURE = {"corundum": {"Al": 0.314, "O": 0.202},
        "zincite": {"Zn": 0.615, "O": 0.441},
        "fluorite": {"Ca": 0.529, "F": 0.726}}
LAM = 1.540593
MAKERS = {"corundum": corundum_phase, "zincite": zincite_phase, "fluorite": fluorite_phase}
#: fluorite's lines where it carries over 80 % of the Bragg intensity (RESULTS.md)
FL_LINES = [(1, 1, 1), (2, 2, 0), (3, 1, 1), (3, 3, 1), (4, 2, 2), (5, 1, 1),
            (4, 4, 0), (5, 3, 1), (6, 2, 0), (5, 3, 3)]


def phases_for(sample):
    if sample in MAKERS:
        return [MAKERS[sample]()]
    return [corundum_phase(), zincite_phase(), fluorite_phase()]


def instrument():
    ins = qarr_instrument()
    ins.source.dispersion = Dispersion()
    return ins


def run(sample, phases, plan, ins=None):
    data = rx.read_pattern(DATA / f"{sample}.prn")
    ins = ins or instrument()
    structure = rx.Structure(phases=phases)
    seed_scales(structure, ins, data)
    ref = rx.Refinement(structure, ins)
    return data, ref, ref.fit(data, plan=plan)


def summary(tag, sample, ref, res):
    rows = {p.path: (p.value, p.stderr) for p in res.parameters}
    out = {"tag": tag, "rwp": res.statistics.rwp, "status": res.status,
           "biso": {k: v for k, v in rows.items() if k.endswith(".biso")},
           "inst": {k: v for k, v in rows.items()
                    if k in ("instrument.zero_shift", "instrument.geometry.sample_displacement",
                             "instrument.geometry.axial_sl")}}
    names = [p.name for p in ref.structure.phases]
    if res.qpa is not None and len(names) > 1:
        wt = {r.name: (None if r.weight_fraction is None else 100 * r.weight_fraction)
              for r in res.qpa.phases}
        out["wt"] = wt
        w = WEIGHED.get(sample)
        if w and wt.get("fluorite") and wt.get("zincite"):
            out["fl_zn"] = (wt["fluorite"] / wt["zincite"]) / (w["fluorite"] / w["zincite"])
    plot_result(res, path=OUT / f"{tag}.png")
    for lo, hi in ((27.5, 29.2), (46.3, 48.0), (74.8, 76.8), (86.5, 88.5)):
        plot_result(res, path=OUT / f"{tag}_zoom{lo:.0f}.png", two_theta_limits=(lo, hi))
    print(json.dumps(out, indent=1, default=str), flush=True)
    (OUT / f"{tag}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return out


def all_reflections(sample):
    """Every phase's Biso held at its pure value; per-reflection obs/calc per phase."""
    phases = phases_for(sample)
    for ph in phases:
        for a in ph.atoms:
            a.biso.value, a.biso.vary = PURE[ph.name][a.label], False
    plan = qpa_plan()
    plan.stages = [s for s in plan.stages if s.name != "biso"]
    data, ref, res = run(sample, phases, plan)
    tag = f"allrefl_{sample}"
    summary(tag, sample, ref, res)
    model = compile_model(ref.structure, ref.instrument, data, mode="rietveld")
    table = ParameterTable(ref.structure, ref.instrument)
    y, bkg, parts = model.evaluate_parts(table.decode(table.x0()))
    y, bkg = np.asarray(y), np.asarray(bkg)
    parts = [np.asarray(p) for p in parts]
    tt = np.asarray(model.tt)
    obs = np.asarray(data.intensity)
    assert len(obs) == len(tt)
    sig = np.sqrt(np.maximum(obs, 1.0))
    out = {}
    for ip, ph in enumerate(ref.structure.phases):
        pos = np.asarray(res.ticks[ph.name])
        hkl = [tuple(h) for h in res.tick_hkl[ph.name]]
        first = {}
        for p, h in zip(pos, hkl):
            first[h] = min(p, first.get(h, 1e9))
        rows = []
        for h, p in sorted(first.items(), key=lambda kv: kv[1]):
            win = (tt > p - 0.35) & (tt < p + 0.6)
            own = parts[ip][win].sum()
            tot = (y - bkg)[win].sum()
            if own <= 0 or own / tot < 0.8:
                continue
            d = (obs - y)[win].sum()
            s2 = (np.sin(np.radians(p / 2)) / LAM) ** 2
            rows.append({"hkl": h, "tt": round(float(p), 2), "s2": round(float(s2), 4),
                         "share": round(float(own / tot), 3),
                         "ratio": round(float(1 + d / own), 4),
                         "esd": round(float(np.sqrt((sig[win] ** 2).sum()) / own), 4)})
        # ln(I_obs/I_calc) = c - 2 dB s^2 (Debye-Waller exp(-2 B s^2) on |F|^2,
        # s = sin(theta)/lambda): the slope gives the Biso the held model lacks
        if len(rows) >= 3:
            s2 = np.array([r["s2"] for r in rows])
            lr = np.log(np.array([r["ratio"] for r in rows]))
            w = (np.array([r["ratio"] for r in rows]) / np.array([r["esd"] for r in rows])) ** 2
            a = np.vstack([np.ones_like(s2), s2]).T
            cov = np.linalg.inv(a.T @ (a * w[:, None]))
            coef = cov @ (a.T @ (w * lr))
            chi2 = float(np.sum(w * (lr - a @ coef) ** 2) / max(len(rows) - 2, 1))
            dB, dB_esd = -coef[1] / 2, np.sqrt(cov[1, 1]) / 2
            line = {"dB": round(float(dB), 3), "dB_esd": round(float(dB_esd), 3),
                    "chi2_red_of_line": round(chi2, 2), "n": len(rows)}
        else:
            line = None
        out[ph.name] = {"rows": rows, "line": line}
        print(ph.name, line, flush=True)
        for r in rows:
            print("  ", r, flush=True)
    (OUT / f"{tag}_refl.json").write_text(json.dumps(out, indent=1, default=str),
                                          encoding="utf-8")


def pawley(sample):
    """Fluorite as a Pawley phase beside Rietveld corundum and zincite."""
    phases = phases_for(sample)
    i = [p.name for p in phases].index("fluorite")
    phases[i] = phases[i].model_copy(update={"intensities": "pawley"})
    data, ref, res = run(sample, phases, qpa_plan())
    summary(f"pawley_{sample}", sample, ref, res)
    held = ref.extracted_phase("fluorite").extracted_intensities
    tab = {"hkl": [list(h) for h in held.hkl], "f_squared": list(held.f_squared)}
    (OUT / f"pawley_{sample}_table.json").write_text(json.dumps(tab), encoding="utf-8")


def pawley_compare(a, b):
    """Table a over table b on fluorite's own lines, normalised to their weighted mean."""
    ta = json.loads((OUT / f"pawley_{a}_table.json").read_text(encoding="utf-8"))
    tb = json.loads((OUT / f"pawley_{b}_table.json").read_text(encoding="utf-8"))
    fa = {tuple(h): f for h, f in zip(ta["hkl"], ta["f_squared"])}
    fb = {tuple(h): f for h, f in zip(tb["hkl"], tb["f_squared"])}
    cell = 5.4631
    rows = []
    for h in FL_LINES:
        key = next((k for k in fa if sorted(map(abs, k)) == sorted(h)), None)
        kb = next((k for k in fb if sorted(map(abs, k)) == sorted(h)), None)
        if key is None or kb is None or fb[kb] <= 0:
            continue
        s2 = sum(x * x for x in h) / (4 * cell ** 2)
        rows.append((h, s2, fa[key] / fb[kb]))
    r = np.array([x[2] for x in rows])
    s2 = np.array([x[1] for x in rows])
    norm = np.exp(np.mean(np.log(r)))
    coef = np.polyfit(s2, np.log(r / norm), 1)
    out = {"pair": f"{a}/{b}", "dB_from_slope": round(float(-coef[0] / 2), 3),
           "rows": [{"hkl": h, "s2": round(float(s), 4), "ratio_norm": round(float(x / norm), 4)}
                    for h, s, x in rows]}
    print(json.dumps(out, indent=1), flush=True)
    (OUT / f"pawcmp_{a}_over_{b}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


INST = ("instrument.zero_shift", "instrument.geometry.sample_displacement",
        "instrument.geometry.axial_sl")


def instfix(sample):
    """Zero, displacement and axial held at the pure-fluorite fit's values."""
    _d, pref, pres = run("fluorite", phases_for("fluorite"), qpa_plan())
    vals = {p.path: p.value for p in pres.parameters if p.path in INST}
    print("pure-fluorite instrument values", vals, flush=True)
    ins = instrument()
    ins.zero_shift.value, ins.zero_shift.vary = vals[INST[0]], False
    ins.geometry.sample_displacement.value = vals[INST[1]]
    ins.geometry.sample_displacement.vary = False
    ins.geometry.axial_sl.value, ins.geometry.axial_sl.vary = vals[INST[2]], False
    plan = qpa_plan()
    stages = []
    for s in plan.stages:
        keep = [g for g in s.turn_on if g not in INST]
        if keep:
            stages.append(s.model_copy(update={"turn_on": keep})
                          if hasattr(s, "model_copy") else _restage(s, keep))
    plan.stages = stages
    _d, ref, res = run(sample, phases_for(sample), plan, ins)
    out = summary(f"instfix_{sample}", sample, ref, res)
    out["held"] = vals
    (OUT / f"instfix_{sample}.json").write_text(json.dumps(out, indent=1, default=str),
                                                encoding="utf-8")


def _restage(stage, keep):
    import dataclasses
    return dataclasses.replace(stage, turn_on=keep)


if __name__ == "__main__":
    arm = sys.argv[1]
    if arm == "allrefl":
        all_reflections(sys.argv[2])
    elif arm == "pawley":
        pawley(sys.argv[2])
    elif arm == "pawcmp":
        pawley_compare(sys.argv[2], sys.argv[3])
    elif arm == "instfix":
        instfix(sys.argv[2])
