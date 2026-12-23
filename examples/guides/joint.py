"""The fits behind `docs/docs/guides/joint.md`: one structure against an X-ray and a neutron pattern.

The `scan` lines are shown by `docs/docs/reference/joint.md` § Profile scan instead.
The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: a synthetic corundum pair from `_corundum_pair.py` beside this script.
"""

# guide: start

from _corundum_pair import LAM_N, LAM_X, corundum, neutron_pattern, xray_pattern

import rietx as rx

xray = rx.Instrument.debye_scherrer(wavelength=LAM_X)
neutron = rx.Instrument.constant_wavelength_neutron(LAM_N, fwhm_deg=0.3)
patterns = [xray_pattern(), neutron_pattern()]

alone = [rx.Refinement(corundum(), instrument).fit(data, plan="mccusker_structural")
         for instrument, data in zip([xray, neutron], patterns)]
for name, result in zip(["X-ray", "neutron"], alone):
    a = result.parameter("phases.0.cell.a")
    print(f"{name:<8} a = {rx.format_su(a.value, a.stderr)} Å")
# guide: end

# guide: joint start
plan = rx.RefinementPlan.mccusker_structural()
plan.stages.append(rx.Stage("wavelength", ["pattern.1.instrument.source.lines.0.wavelength"]))

joint = rx.JointRefinement(corundum(), [xray, neutron])
result = joint.fit(patterns, plan=plan)
for d in result.patterns[1].diagnostics:
    if d.code == "WAVELENGTH_CALIBRATION":
        print(d)
# guide: joint end

# guide: esd start
for path in ("phases.0.atoms.0.z", "phases.0.atoms.1.x"):
    x, n, j = (r.parameter(path) for r in (*alone, result))
    print(f"{path}  X-ray {rx.format_su(x.value, x.stderr)}  "
          f"neutron {rx.format_su(n.value, n.stderr)}  joint {rx.format_su(j.value, j.stderr)}")
# guide: esd end

# guide: scan start
path = "phases.0.atoms.1.biso"                      # the oxygen site's B
best = joint.refit(patterns)                        # solved as every scan point will be
row, stats = best.parameter(path), best.statistics
sigma_rise = stats.chi2 * stats.esd_inflation**2    # the rise in χ² that is one esd


def chi2(fit):
    """The whole χ²: `Statistics.chi2` is the reduced one."""
    return fit.statistics.chi2 * (fit.statistics.n_points - fit.statistics.n_free_parameters)


joint.set_vary(path, False)                         # no fit below moves it
curve = {}
for step in (-2, -1, 0, 1, 2):
    value = row.value + step * row.stderr
    joint.set_values({path: value})
    curve[value] = chi2(joint.refit(patterns, result=best))   # all else restarts from best
lowest = min(curve.values())
for value, total in curve.items():
    print(f"B(O) = {value:.4f} Å²  rise / σ rise = {(total - lowest) / sigma_rise:.2f}")
# guide: scan end

from _corundum_pair import CELL, NEUTRON_TRUE, TRUTH  # noqa: E402

# 2026-11-04, darwin/arm64 (extinction undeclared since WP-1944).
cells = [r.parameter("phases.0.cell.a") for r in alone]
assert [rx.format_su(p.value, p.stderr) for p in cells] == ["4.7588824(41)", "4.757487(31)"]
assert round((cells[1].value / cells[0].value - 1) * 1e6) == -293  # "293 ppm short"
lam = result.parameter("pattern.1.instrument.source.lines.0.wavelength")
# The page: within an esd of the 300 ppm the pattern was made with, 5.1 ppm a esd.
assert abs(lam.value - NEUTRON_TRUE) < lam.stderr
assert round(lam.stderr / LAM_N * 1e6, 1) == 5.1
# "and the shared cell 1.4 esd from the true one"
a = result.parameter("phases.0.cell.a")
assert f"{abs(a.value - CELL[0]) / a.stderr:.1f}" == "1.4"
assert [d.code for d in result.patterns[1].diagnostics if d.code == "WAVELENGTH_CALIBRATION"] == [
    "WAVELENGTH_CALIBRATION"]
# The reference page: the scan's lowest point is the fitted value, and the rise
# is 1 at one esd and 4 at two, within 4 %.  Each fit is one stage.
rise = [(total - lowest) / sigma_rise for total in curve.values()]
assert rise[2] == 0.0
assert all(abs(r - want) < 0.04 * want for r, want in zip(rise, (4, 1, 0, 1, 4)) if want)
assert rx.format_su(row.value, row.stderr) == "0.333(17)"
# The page: every coordinate within 2 esd of the truth, and the esd ratios.
for path in ("phases.0.atoms.0.z", "phases.0.atoms.1.x"):
    p = result.parameter(path)
    assert abs(p.value - TRUTH[path]) < 2 * p.stderr, path
esd = {path: [r.parameter(path).stderr for r in (*alone, result)]
       for path in ("phases.0.atoms.0.z", "phases.0.atoms.1.x")}
(x_al, n_al, j_al), (x_o, n_o, j_o) = esd.values()
assert round(n_al / x_al, 1) == 3.4 and round(n_o / x_o, 2) == 0.89
assert round(j_al / x_al, 2) == 0.96 and round(j_o / x_o, 2) == 0.66
# The page: with the neutron wavelength held, a ends 2.6 esd off and both
# coordinates' esds are worse than the X-ray pattern's alone, with nothing said.
held = rx.JointRefinement(corundum(), [xray, neutron]).fit(patterns, plan="mccusker_structural")
held_a = held.parameter("phases.0.cell.a")
assert round(abs(held_a.value - CELL[0]) / held_a.stderr, 1) == 2.6
assert round(held.parameter("phases.0.atoms.1.x").stderr / x_o, 1) == 1.2
assert round(held.parameter("phases.0.atoms.0.z").stderr / x_al, 1) == 1.7
assert "WAVELENGTH_CALIBRATION" not in {d.code for h in held.patterns for d in h.diagnostics}
# The page: freeing both wavelengths is refused.
both = rx.RefinementPlan.mccusker_structural()
both.stages.append(rx.Stage("wavelength", ["pattern.*.instrument.source.lines.0.wavelength"]))
try:
    rx.JointRefinement(corundum(), [xray, neutron]).fit(patterns, plan=both)
except ValueError as refusal:
    assert str(refusal).startswith("2 of 2 wavelengths are free; hold one.")
else:
    raise AssertionError("both wavelengths free was not refused")
