"""WP-2352 and #1552: a structure-free fit from a Lorentzian start, its background
starting low, reaches the minimum a Gaussian start reaches.

Pawley always did.  Le Bail stalled at 34 times that minimum, ``usable`` True,
while its partition dropped the counts below the background.  It divides the whole
patterns since #1552, and reaches it too.

The fixture is a synthetic LaB₆-like pattern in the regime an outside lab
reported (Cu Kα₁,₂ on a flat plate, 2θ 25-122° at a 0.095° step).  The peaks
are broad and Lorentzian-rich (U 0.01, W 0.03, Y 0.25), their tallest is seven
times the median background, and the background is a measured blank held at
1/6 plus a smooth pedestal that 10 Chebyshev terms refine.  The Chebyshev
constant starts at the 5th percentile of pattern - blank, as the reporter's
protocol has it.  Each fit is the reporter's plan: scale and background, then
W, then the other free widths, under ``lebail_passes = 8``.

Measured on Windows x86-64, ``[dev]``, 2027-01-01 (Rwp over the same mode's
Gaussian start's; ``usable`` True on every row):

==========================================================  ===============  =======  =======
start                                                       Le Bail, before  Le Bail  Pawley
==========================================================  ===============  =======  =======
U = V = 0, W = (0.6H)², X = 0.6H: SKILL.md §1, U-Y free     34×              0.94×    1.01×
the reference's own widths held from the first cycle        38×              1.00×    1.00×
==========================================================  ===============  =======  =======

(macOS read 34 and 7.2 for the first column on 2026-12-13.)  The Gaussian start's own
Le Bail fit still falls at the cap of 8 passes, which is why the skill's start
ends under it.  It ends 6 % over Pawley's.

**The mechanism of the stall** (WP-2352 handover, 2026-12-09).  The first partition
handed the reflections every count between the low seed and the truth, 1.9 times the
true Bragg counts, spread along the broad Lorentzian tails.  Each pass gave the
background a part of its gap back, and the passes ended before it closed.  The
whole patterns' ratio moves no more than the whole misfit: after one pass the
background is at 0.984 of the truth, where it was at 0.913.

The maintainer ruled on 2026-12-11 that the documentation steers a structure-free
fit to Pawley.  The stall was one reason.  Pawley's two tests here hold another: it
reaches its minimum from each start with no passes at all.
"""

from __future__ import annotations

import contextlib
import io
import warnings
from pathlib import Path

import numpy as np
import pytest

import rietx as rx

P = rx.Parameter
GRID = np.arange(25.0, 122.0, 0.095)
LIMITS = (25.0, 121.9)
LORENTZIAN = {"u": 0.01, "v": 0.0, "w": 0.03, "x": 0.0, "y": 0.25}
#: a Gaussian truth whose width at mid-range matches the Lorentzian one's
GAUSSIAN = {"u": 0.0, "v": 0.0, "w": 0.09, "x": 0.0, "y": 0.0}
N_CHEB = 10
BLANK_SCALE = 1.0 / 6.0
LEVEL, RATIO = 100.0, 7.0
OUT = Path(__file__).parent / "output"


def _phase() -> rx.Phase:
    cell = rx.Cell(a=P(value=4.1569), b=P(value=4.1569), c=P(value=4.1569),
                   alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=90.0))

    def atom(label, species, x, y, z, b):
        return rx.Atom(label=label, species=species, x=P(value=x), y=P(value=y),
                       z=P(value=z), biso=P(value=b))

    return rx.Phase(name="lab6", space_group="P m -3 m", cell=cell, scale=P(value=1.0),
                    atoms=[atom("La1", "La", 0.0, 0.0, 0.0, 0.3),
                           atom("B1", "B", 0.1975, 0.5, 0.5, 0.4)])


def _instrument(profile: dict) -> rx.Instrument:
    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    ins.source.dispersion = rx.Dispersion()       # declared: the default, on
    for name, value in profile.items():
        getattr(ins.profile, name).value = float(value)
    return ins


def _blank_curve(x):
    """Air scatter falling off at low angle and a broad holder bump."""
    return (400.0 * np.exp(-(x - 25.0) / 15.0)
            + 150.0 * np.exp(-0.5 * ((x - 70.0) / 12.0) ** 2) + 60.0)


def _pedestal(x):
    """The sample's own smooth scatter, which the Chebyshev terms must take."""
    return 250.0 + 120.0 * np.exp(-0.5 * ((x - 45.0) / 25.0) ** 2) - 0.8 * (x - 25.0)


def _pattern(profile: dict):
    truth = rx.Refinement(rx.Structure(phases=[_phase()]), _instrument(profile),
                          history=False)
    bragg = np.asarray(truth.predict(GRID))
    back = LEVEL * (_blank_curve(GRID) + _pedestal(GRID))
    bragg = bragg * (RATIO * np.median(back) / bragg.max())
    y = np.random.default_rng(0).poisson(bragg + back).astype(float)
    blank = np.random.default_rng(1).poisson(
        LEVEL * _blank_curve(GRID) / BLANK_SCALE).astype(float)
    return y, blank, bragg


def _data(values) -> rx.PatternData:
    return rx.PatternData(two_theta=GRID.tolist(), intensity=values.tolist(),
                          sigma=np.sqrt(np.maximum(values, 1.0)).tolist())


def _fit(y, blank, start: dict, *, free: str = "uvwy", held: bool = False,
         passes: int = 8, name: str | None = None, mode: str = "lebail"):
    """The reporter's protocol: one start, the plan scale and background, W,
    the rest; a held profile runs the first stage alone.  Returns the result
    and the fitted widths, held ones included."""
    ins = _instrument(start)
    background = rx.BackgroundFixedPlusChebyshev.from_pattern(
        _data(blank), n_terms=N_CHEB, vary_scale=False, scale=BLANK_SCALE)
    background.chebyshev.coefficients[0].value = float(
        max(np.percentile(y - BLANK_SCALE * blank, 5), 0.0))
    ins.background = background
    stages = [rx.Stage(name="scale_bkg",
                       turn_on=["phases.*.scale", "instrument.background.*"])]
    if not held:
        stages.append(rx.Stage(name="w", turn_on=["instrument.profile.w"]))
        stages.append(rx.Stage(name="profile", turn_on=[
            f"instrument.profile.{k}" for k in free if k != "w"]))
    plan = rx.RefinementPlan(stages=stages)
    plan.lebail_passes = passes
    ref = rx.Refinement(rx.Structure(phases=[_phase()]), ins, history=False)
    ref.hold(["instrument.source.lines.*", "instrument.zero_shift",
              "instrument.background.scale", "phases.*.cell.*", "instrument.geometry.*"]
             + (["instrument.profile.*"] if held else
                [f"instrument.profile.{k}" for k in "uvwxy" if k not in free]))
    with warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):
        warnings.simplefilter("ignore")
        result = ref.fit(_data(y), mode=mode, plan=plan, two_theta_limits=LIMITS,
                         telemetry=False)
    if name is not None:
        from rietx.viz.plots import plot_result
        OUT.mkdir(exist_ok=True)
        plot_result(result, path=str(OUT / f"lebail_false_minimum_{name}.png"))
        plot_result(result, path=str(OUT / f"lebail_false_minimum_{name}_zoom.png"),
                    two_theta_limits=(95.0, 121.9))
    profile = ref.fitted_instrument.profile
    return result, {k: getattr(profile, k).value for k in "uvwxy"}


def _half_max_width(y, profile: dict = LORENTZIAN) -> float:
    """H of the skill's seeding rule: the median FWHM of the 12 strongest peaks."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        peaks = rx.pick_peaks(_data(y), _instrument(profile)).peaks
    return float(np.median([p.fwhm for p in sorted(peaks, key=lambda p: -p.intensity)[:12]]))


@pytest.fixture(scope="module")
def lorentzian():
    return _pattern(LORENTZIAN)


def _gaussian_start(h: float) -> dict:
    return {"u": 0.0, "v": 0.0, "w": max((0.6 * h) ** 2, 0.02), "x": 0.0, "y": 0.0}


@pytest.fixture(scope="module")
def lebail_reference(lorentzian):
    """The minimum a Gaussian start reaches under Le Bail, U V W Y free."""
    y, blank, _ = lorentzian
    h = _half_max_width(y)
    return h, _fit(y, blank, _gaussian_start(h), name="lebail_reference")


@pytest.fixture(scope="module")
def pawley_reference(lorentzian):
    """The minimum a Gaussian start reaches under Pawley: W = max((0.6H)², 0.02),
    U V W Y free."""
    y, blank, _ = lorentzian
    h = _half_max_width(y)
    return h, _fit(y, blank, _gaussian_start(h), mode="pawley", name="pawley_reference")


@pytest.mark.xdist_group("lebail-false-minimum")
def test_the_first_extraction_leaves_the_background_near_the_truth(lorentzian):
    """One pass from the true widths, the background starting low: the reflections
    do not keep the counts the background lacked, under their peaks or along their tails."""
    y, blank, bragg = lorentzian
    result, _ = _fit(y, blank, LORENTZIAN, held=True, passes=1)
    tt = np.asarray(result.two_theta)
    inside = (GRID >= tt[0] - 1e-9) & (GRID <= tt[-1] + 1e-9)
    true_back = LEVEL * (_blank_curve(GRID) + _pedestal(GRID))[inside]
    fitted = np.asarray(result.y_calc) - np.asarray(result.y_background)
    # measured 0.984 and 1.020; 0.913 and 1.912 until #1552
    assert 0.97 < np.mean(np.asarray(result.y_background) / true_back) < 1.01
    assert 0.95 < fitted.sum() / bragg[inside].sum() < 1.05
    # far from every reflection the fitted Bragg curve is 0.75 of the true one, which
    # is 0.6 % of the background there; it was 1.83 of it
    far = bragg[inside] < 0.01 * np.median(true_back)
    assert np.mean(fitted[far]) / np.mean(bragg[inside][far]) < 1.1


@pytest.mark.xdist_group("lebail-false-minimum")
def test_a_gaussian_truth_reaches_its_minimum_with_the_profile_held():
    """The same fixture on a Gaussian truth of the same width: the held fit
    reaches its own Gaussian-start minimum (1.00×)."""
    y, blank, _ = _pattern(GAUSSIAN)
    h = _half_max_width(y, GAUSSIAN)
    start = {"u": 0.0, "v": 0.0, "w": max((0.6 * h) ** 2, 0.02), "x": 0.0, "y": 0.0}
    base, widths = _fit(y, blank, start)
    held, _ = _fit(y, blank, widths, held=True)
    assert held.statistics.rwp <= 1.05 * base.statistics.rwp


@pytest.mark.xdist_group("lebail-false-minimum")
def test_lebail_from_the_documented_starts_reaches_its_gaussian_minimum(
        lorentzian, lebail_reference, pawley_reference):
    """The table's Le Bail column (measured 0.942 and 0.996 times).  Until #1552
    both fits stalled, at 34 and 7 to 38 times."""
    y, blank, _ = lorentzian
    h, base = lebail_reference
    start = {"u": 0.0, "v": 0.0, "w": (0.6 * h) ** 2, "x": 0.6 * h, "y": 0.0}
    skill, _ = _fit(y, blank, start, free="uvwxy", name="lebail_skill_start")
    held, _ = _fit(y, blank, base[1], held=True, name="lebail_held")
    assert skill.statistics.rwp <= 1.05 * base[0].statistics.rwp and skill.usable
    assert held.statistics.rwp <= 1.05 * base[0].statistics.rwp and held.usable
    # 1.061 times Pawley's, at the cap of eight passes and still falling
    assert base[0].statistics.rwp <= 1.10 * pawley_reference[1][0].statistics.rwp


@pytest.mark.xdist_group("lebail-false-minimum")
def test_pawley_from_a_lorentzian_start_reaches_its_gaussian_minimum(
        lorentzian, pawley_reference):
    """SKILL.md §1's start (measured 0.993 on macOS, 1.010 on Windows)."""
    y, blank, _ = lorentzian
    h, base = pawley_reference
    start = {"u": 0.0, "v": 0.0, "w": (0.6 * h) ** 2, "x": 0.6 * h, "y": 0.0}
    result, _ = _fit(y, blank, start, free="uvwxy", mode="pawley", name="pawley_skill_start")
    assert result.statistics.rwp <= 1.10 * base[0].statistics.rwp


@pytest.mark.xdist_group("lebail-false-minimum")
def test_pawley_with_its_profile_held_from_the_first_cycle_reaches_it(
        lorentzian, pawley_reference):
    """The calibrated-profile route (measured 0.998 on macOS, 1.000 on Windows)."""
    y, blank, _ = lorentzian
    _, base = pawley_reference
    result, _ = _fit(y, blank, base[1], held=True, mode="pawley", name="pawley_held")
    assert result.statistics.rwp <= 1.05 * base[0].statistics.rwp
