"""The fits behind `docs/docs/guides/cell_without_structure.md`: a cell from Pawley fits.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: NIST's SRM 660c LaB6 scan, from the repository's `tests/data/` (provenance
in its `README.md`), which is not in the wheel; fluorapatite from the GSAS-II
tutorials, shipped in `rietx.examples`; and a calculated mixture of ZnO and LaB6.
"""

# guide: start

from pathlib import Path

import rietx as rx
from rietx.examples import examples_dir
from rietx.schemas.structure import lebail_scaffold

DATA = Path(__file__).resolve().parents[2] / "tests" / "data"
ZERO, DISPLACEMENT = "instrument.zero_shift", "instrument.geometry.sample_displacement"
scan = rx.read_pattern(DATA / "nist_srm660c_100a.cif")


def lab(terms):
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa", monochromator_two_theta=26.6)
    instrument.background = rx.BackgroundChebyshev.with_terms(terms)
    return instrument


def position_plan(*paths):
    plan = rx.RefinementPlan.pawley_default()
    next(s for s in plan.stages if s.name == "zero").turn_on = list(paths)
    plan.stages.append(rx.Stage("axial", ["instrument.geometry.axial_sl"], tie_axial_ratios="auto"))
    return plan


def esd(result, path):
    p = result.parameter(path)
    return rx.format_su(p.value, p.stderr)


lab6 = lebail_scaffold("P m -3 m", (4.16, 4.16, 4.16, 90, 90, 90), name="LaB6")
fit = rx.Refinement(lab6, lab(8)).fit(scan, plan=position_plan(DISPLACEMENT), mode="pawley")
print(f"a {esd(fit, 'phases.0.cell.a')} Å  displacement {esd(fit, DISPLACEMENT)} mm  "
      f"Rwp {fit.statistics.rwp:.4f}")
# guide: end

# guide: positions start
CERTIFIED = 4.156826  # Å at 22.5 °C, the SRM 660c certificate


def against(result, phase, truth):
    a = result.parameter(f"phases.{phase}.cell.a")
    return f"{1e6 * (a.value / truth - 1):+5.0f} ppm, {(a.value - truth) / a.stderr:+5.1f} esd"


models = {"displacement": [DISPLACEMENT], "zero": [ZERO], "both": [ZERO, DISPLACEMENT]}
fits = {name: rx.Refinement(lab6, lab(8)).fit(scan, plan=position_plan(*paths), mode="pawley")
        for name, paths in models.items()}
for name, result in fits.items():
    print(f"{name:<13} a {esd(result, 'phases.0.cell.a'):<13} {against(result, 0, CERTIFIED)}  "
          f"Rwp {result.statistics.rwp:.4f}")
# guide: positions end

# guide: compare start
tutorial = rx.read_pattern(examples_dir() / "FAP.XRA")
fap = lebail_scaffold("P 63/m", (9.37, 9.37, 6.89, 90, 90, 120), name="fluorapatite")
apatite = {}
for name, paths in models.items():
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
    instrument.background = rx.BackgroundChebyshev.with_terms(6)
    apatite[name] = rx.Refinement(fap, instrument).fit(
        tutorial, plan=position_plan(*paths), mode="pawley", two_theta_limits=(15, 130))
    print(f"{name:<13} a {esd(apatite[name], 'phases.0.cell.a'):<12} "
          f"c {esd(apatite[name], 'phases.0.cell.c'):<12} Rwp {apatite[name].statistics.rwp:.4f}")
print({d.code for d in apatite["both"].diagnostics} & {"FLAT_DIRECTION"})
# guide: compare end

# guide: spread start
magnetite = rx.read_pattern(DATA / "qarr" / "magnetit.prn")
spinel = lebail_scaffold("F d -3 m:2", (8.40, 8.40, 8.40, 90, 90, 90), name="magnetite")


def spinel_fit(label, *paths, limits=(15, 150), axial=True):
    plan = position_plan(*paths)
    if not axial:
        plan.stages.pop()
    result = rx.Refinement(spinel, lab(8)).fit(
        magnetite, plan=plan, mode="pawley", two_theta_limits=limits)
    print(f"{label:<24} a {esd(result, 'phases.0.cell.a')}")
    return result.parameter("phases.0.cell.a").value


spread = [spinel_fit("displacement, 15-150°", DISPLACEMENT),
          spinel_fit("zero shift", ZERO),
          spinel_fit("from 30° up", DISPLACEMENT, limits=(30, 150)),
          spinel_fit("no axial divergence", DISPLACEMENT, axial=False)]
print(f"spread {1e6 * (max(spread) / min(spread) - 1):.0f} ppm")
# guide: spread end

# guide: standard start
from _zno_with_lab6 import TRUE_A, mixture_scan  # noqa: E402

mixture = mixture_scan()


def zno_and_lab6(standard_fixed):
    structure = lebail_scaffold("P 63 m c", (3.25, 3.25, 5.21, 90, 90, 120), name="ZnO")
    structure.phases += lebail_scaffold("P m -3 m", (CERTIFIED,) * 3 + (90, 90, 90),
                                        name="LaB6").phases
    structure.phases[1].cell.a.vary = not standard_fixed
    return structure


mixed = {}
for fixed in (False, True):
    for name, paths in models.items():
        result = rx.Refinement(zno_and_lab6(fixed), lab(4)).fit(
            mixture, plan=position_plan(*paths), mode="pawley")
        mixed[fixed, name] = result
        print(f"LaB6 cell {'fixed' if fixed else 'free '}  {name:<13}"
              f"ZnO a {esd(result, 'phases.0.cell.a'):<12} {against(result, 0, TRUE_A)}")
# guide: standard end


def near(value, expected, tol):
    assert abs(value - expected) <= tol, (value, expected)


def ppm(result, truth, phase=0):
    return 1e6 * (result.parameter(f"phases.{phase}.cell.a").value / truth - 1)


# 2026-12-26, win32/x86-64.
for name, shift in (("displacement", 5), ("zero", 92), ("both", -34)):
    near(ppm(fits[name], CERTIFIED), shift, 4)
near(ppm(fits["displacement"], 4.156780), 16, 4)  # NIST's cell for this scan, at 20.85 °C
near(fits["displacement"].parameter(DISPLACEMENT).value, -0.0763, 0.002)  # NIST's CIF: -0.0788
# The page: without the axial stage the displacement fit is 96 ppm low.
symmetric = position_plan(DISPLACEMENT)
symmetric.stages.pop()
near(ppm(rx.Refinement(lab6, lab(8)).fit(scan, plan=symmetric, mode="pawley"), CERTIFIED), -96, 5)
# The page: Le Bail ends 5 ppm higher here, at its fixed point; its first pass ends level.
by_lebail = rx.Refinement(lab6, lab(8)).fit(scan, plan=position_plan(DISPLACEMENT), mode="lebail")
near(ppm(by_lebail, fits["displacement"].parameter("phases.0.cell.a").value), 5, 2)
a = {name: result.parameter("phases.0.cell.a") for name, result in apatite.items()}
near(1e6 * (a["displacement"].value / a["zero"].value - 1), 99, 8)
near(1e6 * (a["both"].value / a["displacement"].value - 1), -490, 60)
assert a["both"].stderr > 8 * a["displacement"].stderr
for key, shift in {(False, "displacement"): -46, (False, "zero"): 161, (False, "both"): 51,
                   (True, "displacement"): 2, (True, "zero"): 36, (True, "both"): 4}.items():
    near(ppm(mixed[key], TRUE_A), shift, 5)
near(1e6 * (max(spread) / min(spread) - 1), 370, 40)
near(1e6 * (spread[1] / spread[0] - 1), 24, 15)
# The page: on SRM 660c the lower limit of the fit moves a by under 10 ppm.
higher = rx.Refinement(lab6, lab(8)).fit(
    scan, plan=position_plan(DISPLACEMENT), mode="pawley", two_theta_limits=(35, 150))
near(ppm(higher, fits["displacement"].parameter("phases.0.cell.a").value), 0, 10)
# The page: the setting of the space group moves no peak.
other = lebail_scaffold("F d -3 m:1", (8.40, 8.40, 8.40, 90, 90, 90))
other_a = rx.Refinement(other, lab(8)).fit(
    magnetite, plan=position_plan(DISPLACEMENT), mode="pawley", two_theta_limits=(15, 150)
).parameter("phases.0.cell.a").value
near(1e6 * (other_a / spread[0] - 1), 0, 1)
free, fixed = (mixed[key, "both"].parameter("phases.0.cell.a").stderr for key in (False, True))
assert free > 10 * fixed
