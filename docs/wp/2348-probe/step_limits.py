"""WP-2348 probe: what each step limit of the strain arm's extraction buys.

    python docs/wp/2348-probe/step_limits.py <first seed> <seeds> <case>...

It reads the extraction of main at 7881f553a.  WP-2004 replaced that extraction
on 2026-12-24, so on a later tree only the planted cases here still run.

Run from the repository root.  A case is ``<name>-<free|held>`` with a name of
CASES.  Each plants a strain with one coefficient four times its isotropic
value, so the planted axis is twice as broad, adds Poisson noise at each seed,
fits a model with no Stephens block, and reads the arm at every VARIANT.
Printed per variant: how often the arm named the planted axis broadest
(``right``), named another (``wrong``), named a pair the truth has the other
way round (``REVERSED``) or named none (``none``), how often it said
``detected``, and the range of r2 and of the ratio over the truth's.
"""
import collections
import sys

import numpy as np

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.report import strain as arm
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev

OFF = 1e12
LIVE = {n: getattr(arm, n) for n in (
    "_STEP_BROADEN_FWHM", "_STEP_NARROW_FWHM", "_STEP_AMPLITUDE", "_SHARED_STEPS_MAX")}
VARIANTS = {
    "live": {},
    "all off": dict(_STEP_BROADEN_FWHM=OFF, _STEP_NARROW_FWHM=OFF, _STEP_AMPLITUDE=OFF),
    **{f"broaden {v:g}": dict(_STEP_BROADEN_FWHM=v) for v in (0.5, 2.0, OFF)},
    **{f"narrow {v:g}": dict(_STEP_NARROW_FWHM=v) for v in (0.25, 0.75, OFF)},
    **{f"amplitude {v:g}": dict(_STEP_AMPLITUDE=v) for v in (0.25, 0.75, OFF)},
    **{f"shared {v}": dict(_SHARED_STEPS_MAX=v) for v in (1, 2, 8)},
    **{f"iterations {v}": dict(n_iter=v) for v in (3, 6, 8, 16)},
}


def synchrotron():
    return rx.Instrument.debye_scherrer(0.4137)


def lab_capillary():
    return rx.Instrument.debye_scherrer(1.5406)


#: cif, planted coefficient, strain (ppm), instrument, 2theta grid, scale, width
CASES = {
    **{f"lamno3_{hi}": ("tests/data/gsas2_bt1_lamno3.cif", "s400", 800, synchrotron,
                        (1.5, hi, 0.001), 2e-5, 0.0054) for hi in (20, 30, 50)},
    "fluorapatite": ("tests/data/fluorapatite.cif", "s004", 3000,
                     rx.Instrument.bragg_brentano, (15, 120, 0.02), 1e-3, 0.05),
    "acridine": ("tests/data/cod_2242872.cif", "s040", 3000, lab_capillary,
                 (5, 80, 0.01), 1e-3, 0.05),
}


def planted(name: str, held: bool, seed: int):
    cif, coefficient, ppm, instrument, grid, scale, width = CASES[name]

    def models(true: bool):
        structure = rx.Structure.from_cif(cif)
        phase = structure.phases[0]
        phase.scale.value = scale * (1.0 if true else 1.5)
        for atom in phase.atoms:
            atom.biso.value = 0.5 if true else 0.8
        if true:
            phase.microstrain = rx.StephensStrain.isotropic(ppm, phase.cell)
            getattr(phase.microstrain, coefficient).value *= 4.0
        inst = instrument()
        inst.profile.w.value = width ** 2
        inst.profile.x.value = width
        inst.background = BackgroundChebyshev(
            coefficients=[Parameter(value=v) for v in (200.0, -30.0, 10.0)])
        return structure, inst

    structure, inst = models(True)
    tt = np.arange(*grid)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(structure, inst, blank, mode="rietveld")
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())
    y = np.random.default_rng(seed).poisson(
        np.maximum(model.evaluate(values), 1.0)).astype(float)
    truth = dict(zip(map(tuple, model.phases[0].reflections.hkl.tolist()),
                     arm._components(model, values, 0)[4], strict=True))
    ref = rx.Refinement(*models(False), history=False)
    if held:
        ref.hold(["instrument.profile.*"])
    ref.fit(rx.PatternData(two_theta=model.tt.tolist(), intensity=y.tolist()),
            plan="mccusker_default")
    return ref._model, ref._answer["values"], truth


def read(model, values, truth, change: dict):
    change = dict(change)
    n_iter = change.pop("n_iter", arm._GAUSS_NEWTON_ITERATIONS)
    for key, value in {**LIVE, **change}.items():
        setattr(arm, key, value)
    extract, got = arm._strain_errors, {}

    def kept(*args, **kwargs):
        got["weight"] = extract(*args, n_iter=n_iter, **kwargs)
        return got["weight"]

    arm._strain_errors = kept
    try:
        row = arm.analyse_strain(model, values)[0]
    finally:
        arm._strain_errors = extract
    ratio = float("nan")
    if row.broadest_hkl is None:
        return "none", row, ratio
    # the widest planted width among the reflections the arm may name
    weight = got["weight"][1]
    hkl = map(tuple, model.phases[0].reflections.hkl.tolist())
    widest = max(truth.get(h, 0.0) for h, w in zip(hkl, weight, strict=True)
                 if w > arm._QUOTABLE_WEIGHT_FRAC * weight.max())
    hi, lo = truth[row.broadest_hkl], truth[row.narrowest_hkl]
    ratio = row.anisotropy / (hi / lo)
    if hi < lo:
        return "REVERSED", row, ratio
    return ("right" if hi >= 0.95 * widest else "wrong"), row, ratio


def main(first: int, seeds: int, cases: list[str]) -> None:
    for case in cases:
        name, _, profile = case.rpartition("-")
        seen = collections.defaultdict(list)
        for seed in range(first, first + seeds):
            state = planted(name, profile == "held", seed)
            for variant, change in VARIANTS.items():
                seen[variant].append(read(*state, change))
        print(f"## {case}, seeds {first} to {first + seeds - 1}")
        for variant, rows in seen.items():
            r2 = [row.r2 or 0.0 for _o, row, _q in rows]
            ratios = [q for _o, _row, q in rows if np.isfinite(q)]
            span = f"{min(ratios):.2f}-{max(ratios):.2f}" if ratios else "none"
            print(f"{variant:16s} {dict(collections.Counter(o for o, _r, _q in rows))} "
                  f"detected {sum(row.detected for _o, row, _q in rows)} "
                  f"r2 {min(r2):.2f}-{max(r2):.2f} ratio/truth {span}", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
