"""Acceptance: ``instrument_calibrate`` on two synchrotron standards (WP-2358).

Each row runs the preset as a user would, with the calibrant from
``Structure.from_standard``, and reports how far the refined wavelength lands
from the one the beamline states.  **Neither row has a pass bar against that
value.**  Its own uncertainty is not published with the scan, and the two
programs that have refined the silicon scan disagree by more than either esd:
XND finds +41.4 ppm with its own asymmetry function
(``test_acceptance_si640c.py``).  What is asserted is that rietx's own answer
has not moved, and that the fit says what it did to the wavelength.

The asymmetry model is Finger-Cox-Jephcoat with H/L tied to S/L, the preset's
where no slit height is declared (WP-2012).  With H/L held at 0 the two scans
give +18.5 and -10.0 ppm at Rwp 0.0896 and 0.0808, and with S/L held at its
start the silicon scan gives +58, so the model moves the answer by several esd
(2026-12-23 and 24, win32/x86-64).

Declared, not inherited: dispersion is off, as in the two suites whose patterns
these are; ``intermediate_ftol`` and ``closing_window_tol`` are the preset's
own, so the numbers are what a user's run gives.
"""

from pathlib import Path

import pytest

import rietx as rx
from rietx.schemas.instrument import BackgroundPSpline
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.strategy.staged import PRIMARY_WAVELENGTH

HERE = Path(__file__).parent
OUTPUT = HERE / "output"

pytestmark = [pytest.mark.slow, pytest.mark.xdist_group("instrument-calibrate")]


def _calibrate(name, scan, stated, background, limits):
    instrument = rx.Instrument.debye_scherrer(stated)
    instrument.source.dispersion = None
    instrument.profile.w.value = 2e-5
    instrument.profile.x.value = 2e-3
    instrument.background = background
    plan = rx.RefinementPlan.instrument_calibrate()
    assert (plan.intermediate_ftol, plan.closing_window_tol) == (1e-6, CLOSING_WINDOW_TOL)
    result = rx.Refinement(rx.Structure.from_standard(name), instrument, history=False).fit(
        rx.read_pattern(HERE / "data" / scan), plan="instrument_calibrate",
        two_theta_limits=limits)
    OUTPUT.mkdir(exist_ok=True)
    result.plot(path=str(OUTPUT / f"calibrate_{Path(scan).stem}.png"))
    row = result.parameter(PRIMARY_WAVELENGTH)
    ppm, esd = 1e6 * (row.value / stated - 1), 1e6 * row.stderr / stated
    print(f"{name}: {ppm:+.2f} ppm from the stated {stated} A, esd {esd:.2f} ppm, "
          f"FCJ asymmetry with S/L = H/L refined; Rwp {result.statistics.rwp:.4f}")
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_CALIBRATION"]
    assert said.value == pytest.approx(ppm, rel=1e-9)
    assert result.status == "converged"
    assert "WAVELENGTH_HELD" not in {d.code for d in result.diagnostics}
    return ppm, esd, result


def test_the_wavelength_from_silicon():
    """SRM 640c, run 4918; the scan's header states 0.412359 A."""
    limits = (1.997, 49.996)
    ppm, esd, result = _calibrate(
        "SRM 640c", "11BM_Si640c.xy", 0.412359,
        BackgroundPSpline.for_range(*limits, knot_step_deg=4.0), limits)
    # a drift pin on rietx's own value, 0.3 esd wide
    assert ppm == pytest.approx(30.3, abs=2.0)
    assert esd == pytest.approx(7.3, abs=1.0)
    assert result.statistics.rwp == pytest.approx(0.0905, abs=0.001)


def test_the_wavelength_from_lanthanum_hexaboride():
    """SRM 660a; the scan's ``.prm`` states 0.4131280 A, itself from SRM 660a."""
    ppm, esd, result = _calibrate(
        "SRM 660a", "11BM_LaB6_660a.fxye", 0.4131280,
        rx.BackgroundChebyshev.with_terms(8), (3.0, 60.0))
    # a drift pin on rietx's own value, 0.5 esd wide
    assert ppm == pytest.approx(-7.1, abs=0.5)
    assert esd == pytest.approx(1.05, abs=0.15)
    assert result.statistics.rwp == pytest.approx(0.0810, abs=0.001)
