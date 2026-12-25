"""The fits behind `docs/docs/guides/interval.md`: a profile interval on a bound and off one.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: the GSAS-II `LabData` tutorial fluorapatite, shipped in `rietx.examples`,
and a synthetic corundum pair from `_corundum_pair.py` beside this script.
"""

# guide: start

import rietx as rx
from rietx.examples import examples_dir

data = rx.read_pattern(examples_dir() / "FAP.XRA")
structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
structure.phases[0].extinction = 0.0  # opt-in: declared, so the plan frees it
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.background = rx.BackgroundChebyshev.with_terms(6)
ref = rx.Refinement(structure, instrument)
result = ref.fit(data, plan="mccusker_structural", two_theta_limits=(15, 130))

row = result.parameter("phases.0.extinction")
print(f"{row.path}  {row.value:.3f} ± {row.stderr:.3f}  at_bound {row.at_bound}")
# guide: end

# guide: interval start
interval = ref.profile_interval(data, "phases.0.extinction")
print(f"one-sided {interval.one_sided}: {interval.lower:.3f} to {interval.upper:.3f}")
# guide: interval end

# guide: biso start
biso = ref.profile_interval(data, "phases.0.atoms.Ca1.biso")
print(f"{biso.value:.3f} ± {biso.stderr:.3f}  "
      f"one-sided {biso.one_sided}: {biso.lower:.3f} to {biso.upper:.3f}")
# guide: biso end

# guide: joint start
from _corundum_pair import LAM_N, LAM_X, corundum, neutron_pattern, xray_pattern  # noqa: E402

patterns = [xray_pattern(), neutron_pattern()]
joint = rx.JointRefinement(corundum(), [
    rx.Instrument.debye_scherrer(wavelength=LAM_X),
    rx.Instrument.constant_wavelength_neutron(LAM_N, fwhm_deg=0.3)])
plan = rx.RefinementPlan.mccusker_structural()
plan.stages.append(rx.Stage("wavelength", ["pattern.1.instrument.source.lines.0.wavelength"]))
joint.fit(patterns, plan=plan)
both = joint.refit(patterns)
oxygen = joint.profile_interval(patterns, "phases.0.atoms.O.biso")
print(f"{oxygen.value:.3f} ± {oxygen.stderr:.3f}  {oxygen.lower:.3f} to {oxygen.upper:.3f}  "
      f"{oxygen.n_refits} refits")
# guide: joint end

# The page quotes the row, both intervals, and compares each with the esd.
assert "FLOOR_HIT" in {d.code for d in result.diagnostics}
assert f"{row.value:.3f} ± {row.stderr:.3f}" == "0.000 ± 1.958"  # 1.946 before the chi2_red cap of WP-2317 R6 (2026-11-28)
assert interval.at_bound and interval.lower == 0.0
assert interval.lower_stop == "bound" and interval.upper_stop == "threshold"
assert f"{interval.upper:.3f}" == "0.736"  # 0.752 before the refits ran on the fit's own windows (#2648)
# the 1.645-esd reach a symmetric reading would give is 3.2, "more than four times as far"
assert f"{1.645 * row.stderr:.1f}" == "3.2"
assert 0.2 < interval.upper / (1.645 * row.stderr) < 0.25
assert structure.phases[0].atoms[0].label == "Ca1"
assert f"{biso.lower:.3f} to {biso.upper:.3f}" == "0.368 to 0.593"  # 0.367 to 0.594 before the refits ran on the fit's own windows (#2648)
# "1.8 esd below the value and 1.9 above it"; 1.855 and 1.918 before #2648
assert f"{(biso.value - biso.lower) / biso.stderr:.1f}" == "1.8"
assert f"{(biso.upper - biso.value) / biso.stderr:.1f}" == "1.9"
assert interval.fit_is_minimum and biso.fit_is_minimum
# The joint range is the esd's here, 1.96 esd a side.
assert all(abs(abs(end - oxygen.value) / oxygen.stderr - 1.96) < 0.05
           for end in (oxygen.lower, oxygen.upper))
# The working state is left where the fit put it.
assert ref.result_ is result and joint.result_ is both
# "blocks no larger than about 0.9 µm": the coefficient is a squared block size
assert f"{interval.upper ** 0.5:.1f}" == "0.9"
