"""WP-2352: a Le Bail fit from a Lorentzian start stalls far above the minimum a
Gaussian start reaches, and says nothing that sets ``usable`` False.  Pawley,
from the same starts, reaches its own minimum.

The fixture is a synthetic LaB₆-like pattern in the regime an outside lab
reported (Cu Kα₁,₂ on a flat plate, 2θ 25-122° at a 0.095° step).  The peaks
are broad and Lorentzian-rich (U 0.01, W 0.03, Y 0.25), their tallest is seven
times the median background, and the background is a measured blank held at
1/6 plus a smooth pedestal that 10 Chebyshev terms refine.  The Chebyshev
constant starts at the 5th percentile of pattern - blank, as the reporter's
protocol has it.  Each fit is the reporter's plan: scale and background, then
W, then the other free widths, under ``lebail_passes = 8``.

Measured on macOS arm64, ``[dev]``, 2026-12-13 (Rwp over the same mode's
Gaussian start's; ``usable`` True on every row):

==========================================================  =======  =======
start                                                       Le Bail  Pawley
==========================================================  =======  =======
U = V = 0, W = (0.6H)², X = 0.6H: SKILL.md §1, U-Y free     34×      0.99×
the reference's own widths held from the first cycle        7.2×     1.00×
the same, on a Gaussian truth of the same width             1.00×    —
==========================================================  =======  =======

The manual's § Le Bail passes (``docs/docs/reference/refinement.md``) quotes
this table.

**The mechanism** (WP-2352 handover, 2026-12-09).  The first partition hands
the reflections every count between the low seed and the truth: after pass 1
of the held fit they carry 1.9 times the true Bragg counts.  The excess is
spread in proportion along the tails: far from every reflection the fitted
Bragg curve carries 1.8 times the true one, 1.0 % of the background against
the truth's 0.5 % and the reference fit's 0.4 %.  The background then closes
a third to a half of its gap per pass, so the true answer arrives after about
32 passes, long after the cap of 8.  The broad Lorentzian tails are what let
the reflections take the pedestal: on a Gaussian truth of the same width the
held fit reaches the reference within its eight passes.  On the reporter's
pattern the held fit does not arrive at all: at 100 passes it stops at a fixed
point a few times the reference.

The maintainer ruled on 2026-12-11 that Le Bail keeps the established
programs' alternation and the documentation steers to Pawley.  The steer rests
on two claims, the stall and Pawley's escape from it, and each has a test.
The stall's bars (10 and 3 times) sit well under the measured 34 and 7.2.  The
mechanism tests' bars (0.95 on a measured 0.913, 1.05 on a measured 1.00) sit
on fits of fixed Poisson draws, so only the solver's stopping point can move
them.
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
def test_the_first_extraction_hands_the_low_background_to_the_reflections(lorentzian):
    """One pass from the true widths: the background is low and the reflections
    hold the difference, along their tails as much as under their peaks."""
    y, blank, bragg = lorentzian
    result, _ = _fit(y, blank, LORENTZIAN, held=True, passes=1)
    tt = np.asarray(result.two_theta)
    inside = (GRID >= tt[0] - 1e-9) & (GRID <= tt[-1] + 1e-9)
    true_back = LEVEL * (_blank_curve(GRID) + _pedestal(GRID))[inside]
    fitted = np.asarray(result.y_calc) - np.asarray(result.y_background)
    # measured 0.913 and 1.912
    assert np.mean(np.asarray(result.y_background) / true_back) < 0.95
    assert fitted.sum() / bragg[inside].sum() > 1.5
    # far from every reflection the fitted Bragg curve carries the excess too:
    # 1.83 times the true one there, 0.010 of the background against 0.005
    far = bragg[inside] < 0.01 * np.median(true_back)
    assert np.mean(fitted[far]) / np.mean(bragg[inside][far]) > 1.5


@pytest.mark.xdist_group("lebail-false-minimum")
def test_the_stall_needs_the_lorentzian_tails():
    """The same fixture on a Gaussian truth of the same width: the held fit
    reaches its own Gaussian-start minimum (1.00×)."""
    y, blank, _ = _pattern(GAUSSIAN)
    h = _half_max_width(y, GAUSSIAN)
    start = {"u": 0.0, "v": 0.0, "w": max((0.6 * h) ** 2, 0.02), "x": 0.0, "y": 0.0}
    base, widths = _fit(y, blank, start)
    held, _ = _fit(y, blank, widths, held=True)
    assert held.statistics.rwp <= 1.05 * base.statistics.rwp


@pytest.mark.xdist_group("lebail-false-minimum")
def test_lebail_from_the_documented_starts_stalls_and_stays_usable(
        lorentzian, lebail_reference):
    """The table's Le Bail column, the stall the steer to Pawley rests on
    (measured 34 and 7.2 times).  A Le Bail change that reaches the minimum
    fails this test, and the manual's § Le Bail passes changes with it."""
    y, blank, _ = lorentzian
    h, base = lebail_reference
    start = {"u": 0.0, "v": 0.0, "w": (0.6 * h) ** 2, "x": 0.6 * h, "y": 0.0}
    skill, _ = _fit(y, blank, start, free="uvwxy", name="lebail_skill_start")
    held, _ = _fit(y, blank, base[1], held=True, name="lebail_held")
    assert skill.statistics.rwp > 10.0 * base[0].statistics.rwp and skill.usable
    assert held.statistics.rwp > 3.0 * base[0].statistics.rwp and held.usable


@pytest.mark.xdist_group("lebail-false-minimum")
def test_pawley_from_a_lorentzian_start_reaches_its_gaussian_minimum(
        lorentzian, pawley_reference):
    """SKILL.md §1's start, where Le Bail stalls at 34 times (measured 0.993)."""
    y, blank, _ = lorentzian
    h, base = pawley_reference
    start = {"u": 0.0, "v": 0.0, "w": (0.6 * h) ** 2, "x": 0.6 * h, "y": 0.0}
    result, _ = _fit(y, blank, start, free="uvwxy", mode="pawley", name="pawley_skill_start")
    assert result.statistics.rwp <= 1.10 * base[0].statistics.rwp


@pytest.mark.xdist_group("lebail-false-minimum")
def test_pawley_with_its_profile_held_from_the_first_cycle_reaches_it(
        lorentzian, pawley_reference):
    """The calibrated-profile route, where Le Bail stalls at 7.2 times (measured
    0.998)."""
    y, blank, _ = lorentzian
    _, base = pawley_reference
    result, _ = _fit(y, blank, base[1], held=True, mode="pawley", name="pawley_held")
    assert result.statistics.rwp <= 1.05 * base[0].statistics.rwp
