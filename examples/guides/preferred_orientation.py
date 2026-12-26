"""The fits behind `docs/docs/guides/preferred_orientation.md`: finding and correcting texture.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: brucite and sample 2 of the IUCr quantitative phase analysis round robin,
from `_round_robin.py` beside this script.
"""

# guide: start

from _round_robin import QARR, WEIGHED, brucite, sample2, zincite, zircon

import rietx as rx

LIMITS = (15, 150)
scan = rx.read_pattern(QARR / "brucite.prn")


def lab_instrument():  # flat plate, graphite monochromator after the sample
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa", monochromator_two_theta=26.6)
    instrument.background = rx.BackgroundChebyshev.with_terms(8)
    return instrument


plain = rx.Refinement(rx.Structure(phases=[brucite()]), lab_instrument())
result = plain.fit(scan, plan="mccusker_default", two_theta_limits=LIMITS)
texture = plain.report().texture[0]
print(f"Rwp {result.statistics.rwp:.3f}  detected {texture.detected}  axis {texture.best_axis}")
for c in texture.candidates:
    print(f"{c.axis}  r {c.march_coefficient:.2f}  explains {c.r2:.2f}  trails by {c.delta_bic:.1f}")
# guide: end

# guide: wrong start
wrong = zincite()
wrong.atoms[0].species = "Mg"  # the pattern is ZnO
swapped = rx.Refinement(rx.Structure(phases=[wrong]), lab_instrument())
swapped.fit(rx.read_pattern(QARR / "zincite.prn"), plan="mccusker_default", two_theta_limits=LIMITS)
misfit = swapped.report().texture[0]
print(f"detected {misfit.detected}  the best axis explains {misfit.r2:.2f}")
# guide: wrong end


# guide: axes start
def texture_first():
    plan = rx.RefinementPlan.mccusker_structural()
    names = [stage.name for stage in plan.stages]
    texture_stage = plan.stages.pop(names.index("preferred_orientation"))
    plan.stages.insert(names.index("coordinates"), texture_stage)
    return plan


def refine(axis=None, order=None):
    phase = brucite()
    if axis:
        phase.preferred_orientation = rx.PreferredOrientation(axis=axis)
    if order:
        phase.texture = rx.SphericalHarmonicTexture(order=order)
    ref = rx.Refinement(rx.Structure(phases=[phase]), lab_instrument())
    ref.hold("phases.0.atoms.H.biso")  # X-rays barely see hydrogen
    return ref.fit(scan, plan=texture_first(), two_theta_limits=LIMITS)


def esd(result, path):
    p = result.parameter(path)
    return rx.format_su(p.value, p.stderr)


fits = {axis: refine(axis) for axis in [(0, 0, 1), (2, 1, 0), (1, 0, 0), None]}
for axis, fit in fits.items():
    r = esd(fit, "phases.0.preferred_orientation.r") if axis else "none"
    print(f"{str(axis):<10} r {r:<10} Rwp {fit.statistics.rwp:.3f}  "
          f"Biso(Mg) {esd(fit, 'phases.0.atoms.Mg.biso')}")
# guide: axes end

# guide: harmonics start
harmonic = {order: refine(order=order) for order in (2, 4, 6, 8)}
for order, fit in harmonic.items():
    terms = {p.path.rsplit(".", 1)[1]: p for p in fit.parameters if ".texture.c" in p.path}
    print(f"order {order}  Rwp {fit.statistics.rwp:.4f}")
    print("   ", "  ".join(f"{name} {rx.format_su(p.value, p.stderr)}" for name, p in terms.items()))
# guide: harmonics end

# guide: fractions start
mixture = rx.read_pattern(QARR / "cpd-2.prn")


def quantify(axis=None, order=None):
    phases = sample2()
    if axis:
        phases[3].preferred_orientation = rx.PreferredOrientation(axis=axis)
    if order:
        phases[3].texture = rx.SphericalHarmonicTexture(order=order)
    ref = rx.Refinement(rx.Structure(phases=phases), lab_instrument())
    ref.hold("phases.3.atoms.H.biso")
    fit = ref.fit(mixture, plan=texture_first(), two_theta_limits=LIMITS)
    row = {q.name: q for q in fit.qpa.phases}["brucite"]
    return fit, 100 * row.weight_fraction, 100 * row.weight_fraction_stderr


choices = {"no correction": {}, "March-Dollase (0 0 1)": {"axis": (0, 0, 1)},
           "March-Dollase (2 1 0)": {"axis": (2, 1, 0)}, "March-Dollase (1 0 0)": {"axis": (1, 0, 0)},
           "harmonics, order 2": {"order": 2}, "harmonics, order 6": {"order": 6}}
mixtures = {label: quantify(**choice) for label, choice in choices.items()}
for label, (fit, wt, wt_esd) in mixtures.items():
    print(f"{label:<22} brucite {rx.format_su(wt, wt_esd):>9} wt %  Rwp {fit.statistics.rwp:.3f}")
print(f"{'weighed':<22} brucite {WEIGHED['brucite']:>9} wt %")
# guide: fractions end

# 2026-12-26, win32/x86-64.
CORUNDUM = QARR.parent / "srm1976a_corundum_xpert.xy"


def screen(phase, instrument, data, limits, plan="mccusker_default"):
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument)
    ref.fit(data, plan=plan, two_theta_limits=limits)
    return ref.report().texture[0]


def near(p, value, tol):
    assert abs(p - value) <= tol, (p, value)


assert texture.detected and texture.best_axis is None
assert [c.axis for c in texture.candidates[:3]] == [(0, 0, 1), (2, 1, 0), (1, 0, 0)]
assert texture.candidates[2].delta_bic < 10 < texture.candidates[4].delta_bic
assert not misfit.detected and misfit.r2 < 0.5
# The page: a high-order texture lowers a wrong structure's Rwp too.
flexible = zincite()
flexible.atoms[0].species = "Mg"
for order, rwp in ((None, 0.163), (8, 0.123)):
    if order:
        flexible.texture = rx.SphericalHarmonicTexture(order=order)
    ref = rx.Refinement(rx.Structure(phases=[flexible.model_copy(deep=True)]), lab_instrument())
    near(ref.fit(rx.read_pattern(QARR / "zincite.prn"), plan=texture_first(),
                 two_theta_limits=LIMITS).statistics.rwp, rwp, 0.003)
# The page: once the Biso values have been refined against the texture, the screen misses it.
assert not screen(brucite(), lab_instrument(), scan, LIMITS, "mccusker_structural").detected
# The page: with the preset's own stage order the texture is taken up by the Biso.
preset_order = brucite()
preset_order.preferred_orientation = rx.PreferredOrientation(axis=(0, 0, 1))
late = rx.Refinement(rx.Structure(phases=[preset_order]), lab_instrument())
late.hold("phases.0.atoms.H.biso")
late_fit = late.fit(scan, plan="mccusker_structural", two_theta_limits=LIMITS)
near(late_fit.parameter("phases.0.preferred_orientation.r").value, 0.959, 0.03)
near(late_fit.parameter("phases.0.atoms.Mg.biso").value, 19.7, 1.5)
near(late_fit.statistics.rwp, 0.268, 0.005)
for axis, r, rwp, biso in [((0, 0, 1), 0.706, 0.169, 1.00), ((2, 1, 0), 2.041, 0.175, 0.69),
                           ((1, 0, 0), 1.676, 0.218, 1.29), (None, None, 0.272, 19.6)]:
    near(fits[axis].statistics.rwp, rwp, 0.002)
    near(fits[axis].parameter("phases.0.atoms.Mg.biso").value, biso, 0.1 if axis else 1.0)
    if axis:
        near(fits[axis].parameter("phases.0.preferred_orientation.r").value, r, 0.02)
eighth = [p for p in harmonic[8].parameters if ".texture.c8_" in p.path]
assert all(abs(p.value) < 2 * p.stderr for p in eighth)
for order in (4, 6):
    # Terms with n = 0 are texture about c alone; the others are within two esds of zero.
    for p in harmonic[order].parameters:
        if ".texture.c" in p.path:
            assert (abs(p.value) > 2 * p.stderr) == p.path.endswith("_0"), p.path
for label, wt in [("no correction", 46.5), ("March-Dollase (0 0 1)", 35.67),
                  ("March-Dollase (2 1 0)", 32.57), ("March-Dollase (1 0 0)", 37.97),
                  ("harmonics, order 2", 37.15), ("harmonics, order 6", 33.75)]:
    near(mixtures[label][1], wt, 0.3)
# The page: on zircon, several axes fit about as well.
alike = screen(zircon(), lab_instrument(), rx.read_pattern(QARR / "zircon.prn"), LIMITS)
assert alike.detected and alike.best_axis is None
assert sum(c.delta_bic < 5 for c in alike.candidates) == 6, alike.candidates
# The page's second specimen: a sintered corundum plate, whose axis the report names.
plate = rx.Instrument.bragg_brentano(radiation="CuKa")
plate.background = rx.BackgroundChebyshev.with_terms(12)
sintered = screen(sample2()[0], plate, rx.read_pattern(CORUNDUM), (20, 118))
assert sintered.detected and sintered.best_axis == (0, 0, 1)
near(sintered.march_coefficient, 0.49, 0.02)
near(sintered.candidates[1].delta_bic, 16.2, 1.0)
# Its order 8 texture still holds a term over three esds; its order 2 gives negative Biso.
for order in (2, 8):
    phase = sample2()[0]
    phase.texture = rx.SphericalHarmonicTexture(order=order)
    fit = rx.Refinement(rx.Structure(phases=[phase]), plate.model_copy(deep=True)).fit(
        rx.read_pattern(CORUNDUM), plan=texture_first(), two_theta_limits=(20, 118))
    if order == 2:
        assert all(fit.parameter(f"phases.0.atoms.{a}.biso").value < 0 for a in ("Al", "O"))
    else:
        c8 = fit.parameter("phases.0.texture.c8_0")
        near(c8.value / c8.stderr, 3.5, 0.4)
