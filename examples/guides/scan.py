"""The fits behind `docs/docs/guides/scan.md`: a scan of one parameter of a joint fit.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: a synthetic corundum pair from `_corundum_pair.py` beside this script.
"""

# guide: start
from _corundum_pair import LAM_N, LAM_X, corundum, neutron_pattern, xray_pattern

import rietx as rx

instruments = [rx.Instrument.debye_scherrer(wavelength=LAM_X),
               rx.Instrument.constant_wavelength_neutron(LAM_N, fwhm_deg=0.3)]
patterns = [xray_pattern(), neutron_pattern()]
plan = rx.RefinementPlan.mccusker_structural()
plan.stages.append(rx.Stage("wavelength", ["pattern.1.instrument.source.lines.0.wavelength"]))

joint = rx.JointRefinement(corundum(), instruments)
first = joint.fit(patterns, plan=plan)
best = joint.refit(patterns)
row = best.parameter("phases.0.atoms.1.biso")
print(f"B(O) = {rx.format_su(row.value, row.stderr)} Å²")
# guide: end

# guide: interval start
interval = joint.profile_interval(patterns, row.path)
print(f"{interval.lower:.3f} to {interval.upper:.3f} Å², {interval.n_refits} refits")
# guide: interval end

# guide: scan start
joint.set_vary(row.path, False)                     # no fit below moves it
points = []
for step in (-2, -1, 0, 1, 2):
    joint.set_values({row.path: row.value + step * row.stderr})
    points.append(joint.refit(patterns, result=best))   # the rest restarts from best
# guide: scan end


# guide: read start
def chi2(fit):
    """The whole χ²: `Statistics.chi2` is the reduced one."""
    return fit.statistics.chi2 * (fit.statistics.n_points - fit.statistics.n_free_parameters)


one_esd = best.statistics.chi2 * best.statistics.esd_inflation**2
lowest = min(chi2(fit) for fit in points)
for step, fit in zip((-2, -1, 0, 1, 2), points):
    value = row.value + step * row.stderr
    print(f"B(O) = {value:.4f} Å²  rise {(chi2(fit) - lowest) / one_esd:.2f}")
# guide: read end

# guide: back start
joint.set_vary(row.path, None)
result = joint.refit(patterns, result=best)
# guide: back end

# The page: the lowest point is the fitted value, and the rise is close to 1 at
# one esd and 4 at two.
rise = [(chi2(fit) - lowest) / one_esd for fit in points]
assert rise[2] == 0.0
assert all(abs(r - want) < 0.04 * want for r, want in zip(rise, (4, 1, 0, 1, 4)) if want)
assert all(row.path not in {p.path for p in fit.parameters if p.vary} for fit in points)
# The page: the first refit moved one row by 0.28 esd, the most any moved.
moved = {p.path: abs(p.value - first.parameter(p.path).value) / p.stderr
         for p in best.parameters if p.stderr}
most = max(moved, key=moved.get)
assert most == "pattern.1.instrument.profile.y" and abs(moved[most] - 0.28) < 0.02
# The page: the way back frees the row again and lands on the answer.
again = result.parameter(row.path)
assert again.vary and abs(again.value - row.value) < 0.01 * row.stderr
# The interval guide: the same row's range, 1.96 esd a side, the fit left alone.
assert f"{interval.lower:.3f} to {interval.upper:.3f}" == "0.299 to 0.367"
assert all(abs(abs(end - row.value) / row.stderr - 1.96) < 0.05
           for end in (interval.lower, interval.upper))
