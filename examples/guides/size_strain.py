"""The fits behind `docs/docs/guides/size_strain.md`: crystallite size and microstrain.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: three synchrotron samples and a standard from `_width_samples.py` beside
this script.
"""

# guide: start

import tempfile
from pathlib import Path

from _width_samples import DATA, RAMP, beamline_pair, cucr2o4, lab6_in_bn

import rietx as rx
from rietx.schemas.plan import CLOSING_WINDOW_TOL

LIMITS = (1, 15)
standard_scan, scan, structure = beamline_pair()


def background(instrument, terms):
    instrument.background = rx.BackgroundChebyshev.with_terms(terms)
    return instrument


calibration = rx.Refinement(rx.Structure.from_standard("SRM 660c"),
                            background(rx.Instrument.debye_scherrer(0.1665), 6))
calibration.fit(standard_scan, plan="instrument_calibrate", two_theta_limits=LIMITS)
profile = Path(tempfile.mkdtemp()) / "beamline.json"
rx.save_instrument_profile(calibration.instrument, profile)
# guide: end


# guide: sample start
def width_plan():
    plan = rx.RefinementPlan.sample_refine()
    plan.closing_window_tol = CLOSING_WINDOW_TOL  # the closing stage: these numbers are quoted
    plan.shift_over_esd_tol = None
    return plan


def fit_sample(hold=()):
    ref = rx.Refinement(structure.model_copy(deep=True),
                        background(rx.load_instrument_profile(profile), 6))
    ref.hold(["phases.*.atoms.*.biso", *hold])
    return ref, ref.fit(scan, plan=width_plan(), two_theta_limits=LIMITS)


def show(phase):
    for term in phase.terms:
        unit = " Å" if term.kind == "size" else ""
        if term.lower is not None:
            text = f"over {term.lower:.0f}{unit}"
        elif term.upper is not None:
            text = f"under {term.upper:.1e}{unit}"
        elif term.esd is None:
            text = f"no reading: {term.unavailable}"
        else:
            text = f"{term.value:.3g} ± {term.esd:.2g}{unit}"
        print(f"{phase.phase_name:<14} {term.path.split('.')[-1]:<13} {text}")


ref, result = fit_sample()
report = ref.report()
oxide = report.microstructure[0]
show(oxide)
pair = next(c for c in result.identifiability.top_correlations
            if {c.path_a, c.path_b} == {"phases.0.lor_size", "phases.0.lor_strain"})
print(f"K {oxide.scherrer_k}  size against strain {pair.rho:.2f}  "
      f"Rwp {result.statistics.rwp:.4f}")
# guide: sample end

# guide: alone start
TERMS = ("lor_size", "gauss_size", "lor_strain", "gauss_strain")
alone = {}
for term in ("lor_size", "lor_strain"):
    held = [f"phases.0.{t}" for t in TERMS if t != term]
    _, alone[term] = fit_sample(hold=held)
    row = alone[term].microstructure[0].term(term)
    print(f"only {term:<11} {row.value:.3g} ± {row.esd:.2g}  Rwp {alone[term].statistics.rwp:.4f}")
# guide: alone end

# guide: direction start
tungstate = report.strain[1]
print(f"broadest {tungstate.broadest_hkl}  narrowest {tungstate.narrowest_hkl}  "
      f"ratio {tungstate.anisotropy:.1f}  delta_bic {tungstate.delta_bic:.0f}")

phase = structure.phases[1]
phase.microstrain = rx.StephensStrain.isotropic(2000, phase.cell)
_, directional = fit_sample()
phase.microstrain = None
print(f"Rwp {result.statistics.rwp:.4f} to {directional.statistics.rwp:.4f}")
for p in directional.parameters:
    if ".microstrain.s" in p.path:
        print(p.path.split(".")[-1], rx.format_su(p.value, p.stderr))
# guide: direction end


# guide: check start
def fit_11bm(structure, file, prm, limits):
    ref = rx.Refinement(structure, background(rx.read_gsas_prm(prm), 12))
    return ref, ref.fit(rx.read_pattern(file), plan=width_plan(), two_theta_limits=limits)


spinel, spinel_fit = fit_11bm(rx.Structure(phases=[cucr2o4()]),
                              RAMP / "OH_53.fxye", RAMP / "OH_00.prm", (4, 26))
show(spinel_fit.microstructure[0])

mixture = lab6_in_bn()
mixture.phases[0].cell.a.vary = False
stem = DATA / "11BM_LaB6_cBN_mg2044"
_, mixed = fit_11bm(mixture, stem.with_suffix(".xye"), stem.with_suffix(".prm"), (5.1, 49.9))
for phase in mixed.microstructure:
    show(phase)
# guide: check end


def near(value, expected, rel):
    assert abs(value - expected) <= rel * abs(expected), (value, expected)


# 2026-12-26, win32/x86-64.
assert all("SRM 660a (LaB6) fit (Feb 2009)" in f.read_text(encoding="utf-8")
           for f in (RAMP / "OH_00.prm", stem.with_suffix(".prm")))
near(oxide.term("lor_size").lower, 100, 0.05)
near(oxide.term("gauss_size").lower, 131, 0.05)
near(oxide.term("lor_strain").upper, 1.9e-2, 0.05)
near(oxide.term("gauss_strain").upper, 1.4e-2, 0.05)
near(pair.rho, -0.91, 0.02)
assert oxide.scherrer_k == 0.9
near(alone["lor_size"].microstructure[0].term("lor_size").value, 362, 0.03)
near(alone["lor_strain"].microstructure[0].term("lor_strain").value, 4.6e-3, 0.03)
near(result.statistics.rwp, 0.0718, 0.01)
near(alone["lor_size"].statistics.rwp, 0.0734, 0.01)
near(alone["lor_strain"].statistics.rwp, 0.0720, 0.01)
assert tungstate.broadest_hkl == (2, 0, -1) and tungstate.delta_bic > 100
near(directional.statistics.rwp, 0.0687, 0.01)
coefficients = [p for p in directional.parameters if ".microstrain.s" in p.path]
assert len(coefficients) == 9 and all(abs(p.value) < 2 * p.stderr for p in coefficients)
spinel_strain = spinel_fit.microstructure[0].term("lor_strain")
lab6_strain = mixed.microstructure[0].term("lor_strain")
bn_strain = mixed.microstructure[1].term("lor_strain")
near(spinel_strain.value, 1.97e-4, 0.05)
near(lab6_strain.value, 2.25e-4, 0.05)
near(bn_strain.value, 6.5e-4, 0.05)
assert abs(spinel_strain.value - lab6_strain.value) < 1.5 * spinel_strain.esd
near(spinel_fit.microstructure[0].term("lor_size").value, 3.36e4, 0.1)
near(mixed.microstructure[0].term("lor_size").value, 3.21e4, 0.05)
assert 0 < spinel.report().strain[0].delta_bic < 10
