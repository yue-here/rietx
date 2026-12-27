"""The fits behind `docs/docs/guides/calibrate.md`: a profile from a standard, reused on a sample.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: synthetic LaB6 standards and CeO2 samples on two lab setups, from
`_calibration_pair.py` beside this script, and an 11-BM scan of SRM 640c silicon
from the repository's `tests/data/` (provenance in its `README.md`), which is
not in the wheel.
"""

# guide: start

import tempfile
from pathlib import Path

from _calibration_pair import lab6, sample, standard

import rietx as rx
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.schemas.structure import lebail_scaffold

work = Path(tempfile.mkdtemp())

instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.background = rx.BackgroundChebyshev.with_terms(4)
instrument.geometry.axial_hl.value = (6 / 2) / 200  # half the slit's height / goniometer radius, in mm
calibration = rx.Refinement(lab6(), instrument)
calibration.hold("phases.0.cell.*")
calibrated = calibration.fit(standard("first"), plan="instrument_calibrate")

for name in "uvwxy":
    p = calibrated.parameter(f"instrument.profile.{name}")
    print(f"{name} {rx.format_su(p.value, p.stderr)}")
# guide: end

# guide: check start
for d in calibrated.diagnostics:
    print(d)
# guide: check end

# guide: reuse start
rx.save_instrument_profile(calibration.instrument, work / "first.json")

from _calibration_pair import ceo2  # noqa: E402


def refine_sample(profile, data):
    instrument = rx.load_instrument_profile(profile)
    instrument.background = rx.BackgroundChebyshev.with_terms(4)
    # A size and strain to quote: end with the closing stage, as instrument_calibrate does.
    plan = rx.RefinementPlan.sample_refine()
    plan.closing_window_tol = CLOSING_WINDOW_TOL
    plan.shift_over_esd_tol = None
    return rx.Refinement(ceo2(), instrument).fit(data, plan=plan)


def show(label, result):
    terms = {t.path: t for t in result.microstructure[0].terms}
    size, strain = terms["phases.0.lor_size"], terms["phases.0.lor_strain"]
    print(f"{label:<28} size {rx.format_su(size.value, size.esd)} Å  "
          f"strain {rx.format_su(strain.value, strain.esd)}  Rwp {result.statistics.rwp:.4f}")


matched = refine_sample(work / "first.json", sample("first"))
show("first profile, first sample", matched)
# guide: reuse end

# guide: mismatch start
second = rx.Refinement(lab6(), instrument)
second.hold("phases.0.cell.*")
second.fit(standard("second"), plan="instrument_calibrate")
rx.save_instrument_profile(second.instrument, work / "second.json")

crossed = {"second profile, first sample": refine_sample(work / "second.json", sample("first")),
           "first profile, second sample": refine_sample(work / "first.json", sample("second"))}
for label, result in crossed.items():
    show(label, result)
# guide: mismatch end

SCAN = Path(__file__).resolve().parents[2] / "tests" / "data" / "11BM_Si640c.xy"

# guide: wavelength start
DECLARED = 0.412359  # Å, from the scan's header
LAM = "instrument.source.lines.0.wavelength"
scan = rx.read_pattern(SCAN)


def beamline():
    instrument = rx.Instrument.debye_scherrer(DECLARED)
    instrument.background = rx.BackgroundChebyshev.with_terms(12)
    return instrument


def show_wavelength(label, result):
    p = result.parameter(LAM)
    print(f"{label:<17} {1e6 * (p.value / DECLARED - 1):+.1f} ppm, "
          f"esd {1e6 * p.stderr / DECLARED:.1f}  Rwp {result.statistics.rwp:.4f}")


silicon = rx.Structure.from_standard("SRM 640c")
beam = rx.Refinement(silicon, beamline())
at_beamline = beam.fit(scan, plan="instrument_calibrate", two_theta_limits=(5, 50))
show_wavelength("library standard", at_beamline)
# guide: wavelength end

# guide: own start
mine = lebail_scaffold("F d -3 m:2", (5.4311946, 5.4311946, 5.4311946, 90, 90, 90))
for edge in (mine.phases[0].cell.a, mine.phases[0].cell.b, mine.phases[0].cell.c):
    edge.vary = False
by_pawley = rx.Refinement(mine, beamline()).fit(
    scan, plan="instrument_calibrate", mode="pawley", two_theta_limits=(5, 50))
show_wavelength("own cell, Pawley", by_pawley)
# guide: own end

from _calibration_pair import AXIAL_HL, AXIAL_SL, SETUPS, TRUE_SIZE, TRUE_STRAIN  # noqa: E402

# 2026-10-21, darwin/arm64, identical on RIETX_COMPILED=0.
assert AXIAL_HL == (6 / 2) / 200
# The page: swapping the two axial ratios gives the same pattern to the bit, so
# refined together the data cannot choose their order, and nothing is said.
swapped_setup = rx.Instrument.bragg_brentano(radiation="CuKa")
pair = [swapped_setup.model_copy(deep=True) for _ in range(2)]
for inst, (sl, hl) in zip(pair, [(AXIAL_SL, AXIAL_HL), (AXIAL_HL, AXIAL_SL)]):
    inst.geometry.axial_sl.value, inst.geometry.axial_hl.value = sl, hl
first_standard = standard("first")
patterns = [rx.Refinement(lab6(), inst).predict(first_standard.two_theta) for inst in pair]
assert (patterns[0] == patterns[1]).all()
# instrument_calibrate refines S/L alone where H/L is declared (WP-2012); this
# plan frees H/L beside it.
both_plan = rx.RefinementPlan.instrument_calibrate()
axial = next(i for i, s in enumerate(both_plan.stages) if s.name == "lines_axial")
both_plan.stages[axial] = rx.Stage(
    "lines_axial", [*both_plan.stages[axial].turn_on, "instrument.geometry.axial_hl"])
both = rx.Refinement(lab6(), instrument)
both.hold("phases.0.cell.*")
both_result = both.fit(first_standard, plan=both_plan)
ratios = [both_result.parameter(f"instrument.geometry.axial_{n}") for n in ("sl", "hl")]
# 2026-11-03: since WP-1955 lifts S/L off zero to 0.02, the fit lands on the
# exchanged pair; on 2026-10-21 it came back in the made order.
assert [rx.format_su(p.value, p.stderr) for p in ratios] == ["0.01542(87)", "0.02476(78)"]
pairs = [d for d in both_result.diagnostics if d.code == "HIGH_CORRELATION"]
assert len(pairs) == 1 and "axial" not in str(pairs[0].where)
# The page: with no slit height set, the plan ties the pair (WP-2012).
undeclared = rx.Instrument.bragg_brentano(radiation="CuKa")
undeclared.background = rx.BackgroundChebyshev.with_terms(4)
one = rx.Refinement(lab6(), undeclared)
one.hold("phases.0.cell.*")
one_result = one.fit(first_standard, plan="instrument_calibrate")
tied = [one_result.parameter(f"instrument.geometry.axial_{n}") for n in ("sl", "hl")]
assert [s.name for s in one_result.stages if s.tied] == ["lines_axial"]
assert [rx.format_su(p.value, p.stderr) for p in tied] == ["0.020223(99)"] * 2
assert abs(tied[0].value - (AXIAL_SL + AXIAL_HL) / 2) < 3 * tied[0].stderr
# The page: the full slit height puts the zero shift about 12 esd off, unsaid.
instrument.geometry.axial_hl.value = 6 / 200
doubled = rx.Refinement(lab6(), instrument)
doubled.hold("phases.0.cell.*")
doubled_result = doubled.fit(first_standard, plan="instrument_calibrate")
instrument.geometry.axial_hl.value = AXIAL_HL
off_zero = doubled_result.parameter("instrument.zero_shift")
assert rx.format_su(off_zero.value, off_zero.stderr) == "0.01346(53)"
assert [d.code for d in doubled_result.diagnostics] == ["HIGH_CORRELATION"]
widths = [calibrated.parameter(f"instrument.profile.{n}") for n in "uvwxy"]
assert [rx.format_su(p.value, p.stderr) for p in widths] == [
    "0.00399(17)", "-0.00293(25)", "0.002957(83)", "0.01483(37)", "0.02018(88)"]
# The page: each lies within one esd of the instrument that made the data.
assert all(abs(p.value - true) < p.stderr for p, true in zip(widths, SETUPS["first"]))
assert [d.code for d in calibrated.diagnostics] == ["HIGH_CORRELATION"]
# The page: H/L is where the script set it, because the plan never frees it.
assert calibration.instrument.geometry.axial_hl.value == AXIAL_HL
zero = calibrated.parameter("instrument.zero_shift")
displacement = calibrated.parameter("instrument.geometry.sample_displacement")
assert rx.format_su(zero.value, zero.stderr) == "0.01976(61)"
assert rx.format_su(displacement.value, displacement.stderr) == "-0.0006(14)"


def reading(result, path):
    return next(t for t in result.microstructure[0].terms if t.path == path)


size, strain = reading(matched, "phases.0.lor_size"), reading(matched, "phases.0.lor_strain")
assert (rx.format_su(size.value, size.esd), rx.format_su(strain.value, strain.esd)) == (
    "300.0(23)", "0.001016(44)")
assert abs(size.value - TRUE_SIZE) < size.esd and abs(strain.value - TRUE_STRAIN) < strain.esd
# The page: the second calibration finds the second setup's wider W and X.
assert [round(getattr(second.instrument.profile, n).value, 4) for n in "wx"] == [0.0059, 0.0305]
# The page: a crossed profile moves the size by eight to ten esd (9.2 and 9.0),
# and Rwp stays within 0.001 of the matched fit.
for result in crossed.values():
    off = reading(result, "phases.0.lor_size")
    assert 8 < abs(off.value - TRUE_SIZE) / off.esd < 10.5
    assert abs(result.statistics.rwp - matched.statistics.rwp) < 0.001
wide_on_first, first_on_wide = crossed.values()
# The page: the same two FLOOR_HIT findings as the matched fit, on the Gaussian
# size and strain the sample does not have.
assert [d.code for d in matched.diagnostics] == ["FLOOR_HIT", "FLOOR_HIT"]
assert sorted(p for d in matched.diagnostics for p in d.where) == [
    "phases.0.gauss_size", "phases.0.gauss_strain"]
assert [d.code for d in wide_on_first.diagnostics] == [d.code for d in matched.diagnostics]
gauss = reading(first_on_wide, "phases.0.gauss_size")
assert rx.format_su(gauss.value, gauss.esd) == "1440(190)"
assert reading(first_on_wide, "phases.0.gauss_strain").value > 0
assert first_on_wide.diagnostics == []
# The page: both wavelengths move the same way by about 31 ppm, some 25 esd.
for fit in (at_beamline, by_pawley):
    [said] = [d for d in fit.diagnostics if d.code == "WAVELENGTH_CALIBRATION"]
    assert 29 < said.value < 33
    assert 1.0 < 1e6 * fit.parameter(LAM).stderr / DECLARED < 1.5

import shutil  # noqa: E402

shutil.rmtree(work)  # the two saved profiles
