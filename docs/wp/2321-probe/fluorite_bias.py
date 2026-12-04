"""WP-2321: where rietx's fluorite excess on CPD sample 1 comes from.

Run from the repository root, one arm per call::

    RIETX_TELEMETRY=0 PYTHONPATH=. .venv/bin/python docs/wp/2321-probe/fluorite_bias.py pure
    RIETX_TELEMETRY=0 PYTHONPATH=. .venv/bin/python docs/wp/2321-probe/fluorite_bias.py rietveld base
    RIETX_TELEMETRY=0 PYTHONPATH=. .venv/bin/python docs/wp/2321-probe/fluorite_bias.py ponkcs base

``pure`` fits the three pure-phase patterns and writes their Biso to
``pure_biso.json``, which the ``*pure*`` variants read.  ``rietveld VARIANT``
fits the eight sample-1 mixtures with three Rietveld phases.  ``ponkcs
VARIANT`` runs the acceptance test's PONKCS flow (extract corundum on 1e,
calibrate it against zincite, measure the eight mixtures).  Every arm is the
round-robin suite's ``qpa_plan`` with dispersion declared on, changed in the
one place its variant names (``VARIANTS``).  Results go to
``tests/output/wp2321/`` as JSON, one file per arm and variant.  The numbers
are in ``RESULTS.md`` beside this file.
"""
import json
import sys
from pathlib import Path

import rietx as rx
from rietx.schemas.instrument import (
    BackgroundChebyshev,
    Dispersion,
    RoughnessSuortti,
)
from rietx.schemas.structure import StephensStrain
from tests.test_acceptance_qpa_roundrobin import (
    DATA,
    SAMPLE1,
    WEIGHED,
    corundum_phase,
    fluorite_phase,
    qarr_instrument,
    qpa_plan,
    seed_scales,
    zincite_phase,
)

OUT = Path("tests/output/wp2321")
PURE = OUT / "pure_biso.json"
NAMES = ("corundum", "zincite", "fluorite")
IONS = {"Al": "Al3+", "O": "O2-", "Zn": "Zn2+", "Ca": "Ca2+", "F": "F1-"}

#: variant -> one-line description; ``configure`` applies it
VARIANTS = {
    "base": "the suite's protocol, dispersion on",
    "nodisp": "dispersion declined",
    "fl_biso_pure": "fluorite's Biso held at its pure-phase value",
    "fl_biso_048_069": "fluorite's Biso held at Ca 0.48, F 0.69 (recalled, unsourced)",
    "biso_pure": "zincite's and fluorite's Biso held at their pure-phase values; "
                 "corundum's too in the Rietveld arm",
    "others_biso_pure": "corundum's and zincite's Biso held at pure-phase values, "
                        "fluorite's free",
    "biso_start": "no Biso stage: every Biso held at the phase constructors' start",
    "ionic_fl": "fluorite scatters as Ca2+ and F1-",
    "ionic_all": "every site scatters as its ion",
    "window_1e5": "closing-stage windows drop 1e-5 of each peak, not 1e-3",
    "bkg12": "12 Chebyshev background terms, not 6",
    "roughness": "Suortti surface roughness refined in a last stage",
    "brindley": "Brindley correction at the CPD's particle sizes (28, 1.4, 3.6 um diameters)",
    "voigt": "true Voigt peak shape, not TCHZ",
    "range20": "fit 20-150 deg 2theta, not 5-150",
    "no_monochromator": "polarisation K = 0.5, as for no monochromator (the suite: 0.5557)",
    "zn_fprime_itc": "Zn f' = -1.612, f'' = 0.678 (ITC Vol. C Table 4.2.6.8, recalled)",
    "stephens_zn": "Stephens anisotropic strain on zincite",
    "stephens_fl": "Stephens anisotropic strain on fluorite",
}


def _hold(phase, values):
    for atom in phase.atoms:
        if atom.label in values:
            atom.biso.value = values[atom.label]
            atom.biso.vary = False


def configure(variant, phases, ins, plan, *, ponkcs):
    """Apply ``variant`` in place; return the 2theta range to keep, or None."""
    if variant not in VARIANTS:
        raise SystemExit(f"unknown variant {variant!r}; one of {sorted(VARIANTS)}")
    by_name = {p.name: p for p in phases}
    held = {}
    if variant == "fl_biso_pure":
        held = {"fluorite": json.loads(PURE.read_text(encoding="utf-8"))["fluorite"]}
    elif variant == "fl_biso_048_069":
        held = {"fluorite": {"Ca": 0.48, "F": 0.69}}
    elif variant == "biso_pure":
        pure = json.loads(PURE.read_text(encoding="utf-8"))
        held = {n: pure[n] for n in NAMES if not (ponkcs and n == "corundum")}
    elif variant == "others_biso_pure":
        pure = json.loads(PURE.read_text(encoding="utf-8"))
        held = {n: pure[n] for n in ("corundum", "zincite")}
    elif variant == "biso_start":
        held = {n: {} for n in NAMES}
    for name, values in held.items():
        _hold(by_name[name], values)
    if held:
        keep = [f"phases.{i}.atoms.*.biso" for i, p in enumerate(phases)
                if p.name not in held]
        for stage in plan.stages:
            if stage.name == "biso":
                stage.turn_on = keep
        plan.stages = [s for s in plan.stages if s.turn_on]
    if variant == "nodisp":
        ins.source.dispersion = None
    elif variant in ("ionic_fl", "ionic_all"):
        for p in phases:
            if variant == "ionic_all" or p.name == "fluorite":
                for atom in p.atoms:
                    atom.species = IONS[atom.species]
    elif variant == "window_1e5":
        plan.closing_window_tol = 1e-5
    elif variant == "bkg12":
        ins.background = BackgroundChebyshev.with_terms(12)
    elif variant == "roughness":
        ins.geometry.surface_roughness = RoughnessSuortti()
        plan.stages.append(rx.Stage("roughness", ["instrument.geometry.surface_roughness.*"],
                                    seed=0.3))
    elif variant == "brindley":
        for name, diameter in (("corundum", 28.0), ("zincite", 1.4), ("fluorite", 3.6)):
            by_name[name].particle_radius_um = diameter / 2
    elif variant == "voigt":
        ins.profile.shape = "voigt"
    elif variant == "no_monochromator":
        ins.source.polarization.value = 0.5
    elif variant == "zn_fprime_itc":
        ins.source.dispersion = Dispersion(overrides={"Zn": (-1.612, 0.678)})
    elif variant in ("stephens_zn", "stephens_fl"):
        name = {"stephens_zn": "zincite", "stephens_fl": "fluorite"}[variant]
        i = [p.name for p in phases].index(name)
        phases[i].microstrain = StephensStrain.from_values([0.0] * 15)
        for stage in plan.stages:
            if stage.name == "sample_broadening":
                stage.turn_on = [*stage.turn_on, f"phases.{i}.microstrain.dof.*"]
                stage.strain_seed = 800.0
    return (20.0, 150.0) if variant == "range20" else None


def fit(sample, phases, variant, *, ponkcs=False):
    data = rx.read_pattern(DATA / f"{sample}.prn")
    ins = qarr_instrument()
    ins.source.dispersion = Dispersion()   # declared, never inherited
    plan = qpa_plan()
    span = configure(variant, phases, ins, plan, ponkcs=ponkcs)
    if span is not None:
        import numpy as np
        tt = np.asarray(data.two_theta)
        keep = (tt >= span[0]) & (tt <= span[1])
        data = rx.PatternData(two_theta=tt[keep], intensity=np.asarray(data.intensity)[keep])
    structure = rx.Structure(phases=phases)
    seed_scales(structure, ins, data)
    ref = rx.Refinement(structure, ins)
    return ref, ref.fit(data, plan=plan)


def record(sample, result):
    rows = {r.name: r for r in result.qpa.phases}
    out = {"sample": sample, "status": result.status}
    for name, weighed in WEIGHED[sample].items():
        r = rows[name]
        out[name] = {
            "w": 100 * r.weight_fraction,
            "bias": 100 * r.weight_fraction - weighed,       # measured - weighed
            "esd": (100 * r.weight_fraction_stderr
                    if r.weight_fraction_stderr is not None else None),
            "corrected": (100 * r.weight_fraction_corrected
                          if r.weight_fraction_corrected is not None else None),
        }
    w, t = {n: out[n]["w"] for n in NAMES}, WEIGHED[sample]
    #: fluorite over zincite, over the weighed ratio: 1 where both are right
    out["fl_over_zn"] = (w["fluorite"] / w["zincite"]) / (t["fluorite"] / t["zincite"])
    out["biso"] = {p.path: [p.value, p.stderr] for p in result.parameters
                   if p.path.endswith(".biso")}
    return out


def esd_text(value, fmt):
    """An esd for print, or "none" where the fit recorded none."""
    return "none" if value is None else format(value, fmt)


def show(arm, variant, rec):
    print(f"{arm} {variant} {rec['sample']} {rec['status']} "
          + " ".join(f"{n}={rec[n]['bias']:+.2f}({esd_text(rec[n]['esd'], '.2f')})"
                     for n in NAMES)
          + f" fl/zn={rec['fl_over_zn']:.4f}", flush=True)


def run_pure():
    pure = {}
    for name, make in zip(NAMES, (corundum_phase, zincite_phase, fluorite_phase)):
        phase = make()
        _ref, result = fit(name, [phase], "base")
        pure[name] = {}
        for p in result.parameters:
            if p.path.endswith(".biso"):
                label = phase.atoms[int(p.path.split(".")[3])].label
                pure[name][label] = p.value
                print(f"{name} {label} Biso {p.value:.3f}({esd_text(p.stderr, '.3f')})")
    PURE.write_text(json.dumps(pure, indent=1), encoding="utf-8")


def run_rietveld(variant):
    recs = []
    for sample in SAMPLE1:
        phases = [corundum_phase(), zincite_phase(), fluorite_phase()]
        _ref, result = fit(sample, phases, variant)
        recs.append(record(sample, result))
        show("rietveld", variant, recs[-1])
    (OUT / f"rietveld_{variant}.json").write_text(json.dumps(recs, indent=1), encoding="utf-8")


def run_ponkcs(variant):
    def three(first):
        return [first, zincite_phase(), fluorite_phase()]

    pawley = corundum_phase().model_copy(update={"intensities": "pawley"})
    ref, _ = fit("cpd-1e", three(pawley), variant, ponkcs=True)
    held = ref.extracted_phase("corundum")
    ref, _ = fit("cpd-1e", three(held), variant, ponkcs=True)
    cal = ref.calibrate_cell_mass("corundum", standard="zincite", weighed=WEIGHED["cpd-1e"])
    print(f"ponkcs {variant}: ZM = {cal.cell_mass:.1f} +- {esd_text(cal.stderr, '.1f')}",
          flush=True)
    recs = []
    for sample in SAMPLE1:
        _r, result = fit(sample, three(cal.calibrated_phase.model_copy(deep=True)),
                         variant, ponkcs=True)
        recs.append(record(sample, result) | {"zm": cal.cell_mass, "zm_esd": cal.stderr})
        show("ponkcs", variant, recs[-1])
    (OUT / f"ponkcs_{variant}.json").write_text(json.dumps(recs, indent=1), encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    arm = sys.argv[1]
    if arm == "pure":
        run_pure()
    elif arm == "rietveld":
        run_rietveld(sys.argv[2])
    elif arm == "ponkcs":
        run_ponkcs(sys.argv[2])
    else:
        raise SystemExit(__doc__)
