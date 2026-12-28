"""The fits behind `docs/docs/guides/series.md`: a temperature series, chained.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: seven synthetic LaB6 patterns from `_lab6_ramp.py` beside this script,
made from a known cell at each temperature, and one standard pattern measured
on the same setup.
"""

# guide: calibrate start

from _lab6_ramp import TEMPERATURES, lab6, ramp, standard, starting_model

import rietx as rx

structure, instrument = starting_model()

calibration = rx.Refinement(lab6(), instrument)
calibration.hold("phases.0.cell.*")  # the standard's certified cell
calibration.fit(standard(), plan="instrument_calibrate")
calibrated = calibration.instrument
print(f"zero shift {calibrated.zero_shift.value:.5f}°, W {calibrated.profile.w.value:.3g} deg²")
# guide: calibrate end

# guide: start
patterns = ramp()  # seven patterns, 300 K to 900 K

series = rx.refine_sequential(patterns, structure, calibrated, plan="series_sample_refine",
                              x=TEMPERATURES, x_label="T (K)")
print(series)
# guide: end

# guide: trajectory start
a = series.trajectory("phases.0.cell.a")
print(a)
# guide: trajectory end

# guide: held start
held = rx.refine_sequential(patterns, structure, calibrated, plan="series_sample_refine",
                            declare=rx.Declaration(held=["instrument.zero_shift"]))
print([round(entry.held_shift_over_esd["instrument.zero_shift"], 2) for entry in held])
# guide: held end

# guide: rungs start
for entry in series:
    print(f"{entry.label}  {entry.rung:<5} {entry.n_iterations:3d} evaluations")
# guide: rungs end

from _lab6_ramp import oxide, ramp_with_oxide  # noqa: E402

in_air = ramp_with_oxide()  # the same ramp in air: CeO2 forms at 600 K

# guide: phases start
both = rx.Structure(phases=[structure.phases[0], oxide().phases[0]])


def oxide_from_600_k(index, data, structure, instrument):
    if TEMPERATURES[index] < 600:
        del structure.phases[1]  # CeO2


reacting = rx.refine_sequential(in_air, both, calibrated, plan="series_sample_refine",
                                x=TEMPERATURES, x_label="T (K)", prepare=oxide_from_600_k)
print(reacting.qpa_trajectory("CeO2"))
# guide: phases end

from _lab6_ramp import TRUE_A  # noqa: E402

# The instrument is the calibration's on every pattern: the preset frees none of it.
for entry in series:
    assert not [p.path for p in entry.parameters
                if p.path.startswith("instrument.") and ".background." not in p.path]
# Every fitted edge lies within 2 esd of the edge its pattern was made from.
assert max(abs(v - t) / e for v, t, e in zip(a.value, TRUE_A, a.stderr)) < 2
assert [f"{v:.7f}" for v in a.value] == [
    "4.1565980", "4.1586777", "4.1607580", "4.1628342", "4.1649112", "4.1669922", "4.1690720"]
assert [round(e * 1e7) for e in a.stderr] == [17, 17, 16, 16, 17, 17, 16]
assert series.diagnostics == []
assert [(c.code, c.path, c.count) for c in series.code_counts] == [
    ("CAPILLARY_OFFSET_UNAVAILABLE", "instrument.geometry.goniometer_radius_mm", 7),
    ("FLOOR_HIT", "phases.0.gauss_strain", 7),
    ("FLOOR_HIT", "phases.0.lor_size", 7),
    ("FLOOR_HIT", "phases.0.lor_strain", 7),
    ("PATTERN_UNDERSAMPLED", None, 7),
    ("FLOOR_HIT", "phases.0.gauss_size", 5)]
assert [f"{r:.4f}" for r in series.rwp] == [
    "0.0409", "0.0410", "0.0400", "0.0406", "0.0407", "0.0403", "0.0404"]
assert [e.rung for e in series] == ["cold"] + ["warm"] * 6
assert [e.n_iterations for e in series] == [17, 6, 6, 6, 5, 5, 5]
# Declaring the held zero shift changes no value, and adds its shift/esd.
assert held.trajectory("phases.0.cell.a").value == a.value
# The starting model fixes the wavelength, and no pattern can score one beside
# the cell it refines.
assert [e.held_shift_over_esd for e in series] == [
    {"instrument.source.lines.0.wavelength": None}] * 7
assert [round(e.held_shift_over_esd["instrument.zero_shift"], 2) for e in held] == [
    -1.2, -1.28, 1.1, 1.35, -0.18, -2.03, -1.74]
assert [round(v, 1) for v in reacting.qpa_trajectory("CeO2").value] == [22.9, 37.2, 47.0, 54.1]
assert [[p.name for p in e.qpa.phases] for e in reacting] == [["LaB6"]] * 3 + [["LaB6", "CeO2"]] * 4
