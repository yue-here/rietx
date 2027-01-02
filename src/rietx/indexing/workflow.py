""":func:`index_pattern` — the public entry point — and the Pawley
validation it drives.

``index_pattern`` runs the engines, deduplicates their candidates as reduced
cells, enumerates geometrical ambiguities, validates the survivors by a
whole-pattern Pawley fit, and gates confidence on **agreement**.  Its API
cannot express a confident wrong singleton: it returns an
:class:`~rietx.schemas.indexing.IndexingResult`, which has no ``.cell``, and the
only route to one cell is ``best_or_none()``.

The rest of this module is that validation step, and it exists because the
figure-of-merit panel is computed on ≤20 lines and is structurally blind to three
things the whole pattern sees — the third being the one no figure of merit can be
patched to see:

1. **lines beyond the panel** — a cell can index the first twenty and fail from
   twenty-one;
2. **impurity content** — observed peaks with nothing calculated near them;
3. **reflections predicted where there is no intensity** — the classic
   doubled/oversized-cell false positive.  M₂₀ penalises it only through its
   ``N_poss`` denominator, which is Oishi-Tomiyasu's (2013) critique of the de
   Wolff figure, and both source papers on autoindexing (Bergmann *et al.* 2004;
   Altomare *et al.* 2019) close on whole-profile validation for exactly this
   reason.

So validation is **mandatory, not an option**: with no pattern every candidate
caps at ``"medium"`` and ``INDEX_NOT_VALIDATED`` fires — the *result* abstains
rather than one field being quietly downgraded.

**The plan's detector for (3) was measured wrong, and the replacement is
measured.**  WP-1024's plan named Layer 0's strong-negative-residual
count (``unmatched_calc`` in the fit report until WP-2004) as ``predicted_but_absent``.  It cannot serve,
and the reason is structural rather than a threshold: Le Bail extraction takes each
reflection's intensity from the counts under its profile, so a reflection predicted
where there is nothing is assigned ~nothing and produces **no negative residual
to detect**.  A Pawley intensity at such a position refines to the same nothing
(0-2 counts against 50-743 for real lines under magnetite's primitive rival,
WP-2011).  Measured on a synthetic LaB₆ pattern (Poisson noise, 15-145° 2θ
at 0.02°, the protocol ``tests/test_indexing_consensus.py`` pins), that count
finds **none of the certified cell's 28 reflections and 1 of a doubled cell's
151**, so it does not separate them.  (It fired on 19 of 28 and 84 of 153 while
the extraction dropped the counts below the background, #1552.)
:func:`absent_reflections` asks the question directly instead — is there net
intensity above the *fitted* background at this position? — and separates them
cleanly: 0 of 28 against 123 of 153.  Since C3 (#941) a candidate with a peak
list is counted by the line screen instead (``indexing/screen.py``), and this
detector serves only a call without one.

**The two detectors and the fit's Rwp catch different failures, which is why all
three are reported.**  Same synthetic pattern under the Pawley validation
(WP-2011, noise seed 11, no peak list), four cells:

| candidate | Rwp | predicted_but_absent | unmatched_observed |
|---|---|---|---|
| truth | 0.164 | 0/28 | 0 |
| doubled cell | 0.164 | **123/153** | 0 |
| a·√5 supercell | 0.233 | 167/204 | 4 |
| metric 1 % off | 0.503 | 14/30 | **23** |

Read the table by column.  Rwp is decisive on a *wrong metric* (0.50 against
0.16) and silent on an *oversized* one: the doubled cell predicts a line at every
position the truth does, so its converged fit is the truth's fit.  The oversized
cell is caught by column three.  A wrong metric is caught from the other side by
column four, where 23 observed peaks have no calculated reflection.  The a·√5
cell misses the truth's lines whose index sum times five is not a sum of three
squares, (111) among them, which is where its 4 unmatched peaks and its Rwp come
from.  Under the Le Bail validation this table read 0.379 for the doubled cell,
a gap the extraction of that day made rather than the lattice (WP-2011, #1552).

The fit's Rwp is the figure the literature names; it is **not** a member of the
ranking panel.  The panel ranks every candidate and this costs a refinement, so
it is computed for the shortlist only — and ranking on it would reintroduce the
blind spot validation exists to close, since a bigger cell with more free
intensities fits at least as well.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import replace

import numpy as np

from ..background.select import BackgroundSelection
from ..schemas.common import Diagnostic
from ..schemas.indexing import CellCandidate, PawleyValidation, PeakList, ValidationMode
from ..schemas.instrument import BackgroundChebyshev, Instrument
from ..schemas.pattern import PatternData, require_two_theta
from ..schemas.results import require_two_theta_grid
from ..schemas.structure import DUMMY_SPECIES, Structure, lebail_scaffold
from .fom import lattice_group

#: Multiples of the window's propagated σ the net intensity must reach for a
#: predicted reflection to count as **present**.  Three, the same 99.7 % window
#: :data:`~rietx.indexing.fom.MATCH_SIGMA` uses on positions, so one number
#: means one thing across the package.
#:
#: **Its failure mode is on a correct cell and is worth knowing before you read a
#: count.**  A genuinely weak reflection — a space-group extinction that is not
#: yet known to be one (the extinction screen runs after this and asks the same
#: question with a different null model), or a high-angle line the counting time
#: did not reach — is absent for reasons that have nothing to do with the lattice, and
#: this test cannot tell it from an oversized cell's phantom.  That is
#: ``predicted_seen_fraction``'s documented blind spot one level down, and it is
#: why the 2θ of every flagged reflection travels with the count: a caller can
#: look at the pattern, which no threshold can do for them.
ABSENT_SIGMA = 3.0
#: The metric wrongness, as |Δd|/d, whose displacement the validation
#: fit's windows must *capture* rather than lose (an assumed tolerance
#: stated as one, like :data:`~rietx.indexing.engines.DEFAULT_UNKNOWN_SHIFT_DEG`
#: one level down).  The candidate under test may be metrically wrong — that
#: is what the validation exists to measure — and a wrong metric must read as
#: *displaced* intensity (high Rwp, unmatched observed lines), never as
#: *absent*, which is the oversized-cell signal.  1 % is the canonical wrong
#: metric the separation table grades (``test_indexing_consensus``).
VALIDATION_METRIC_REL = 0.01
#: The decomposition the validation fit runs unless its caller asks for the
#: other, recorded on every :class:`~rietx.schemas.indexing.PawleyValidation`
#: it writes.  Pawley since WP-2011; :func:`validate_by_pawley` says why.
VALIDATION_MODE = "pawley"
#: The slack (°2θ) :func:`validation_plan` takes when its caller gives no upper
#: angle to derive one from.  It is the derived slack of a pattern ending at
#: 158° 2θ, so it captures a 1 % wrong metric on any shorter one.  No path in the
#: package leaves the angle out.
VALIDATION_SLACK_NO_RANGE_DEG = 6.0


def validation_window_slack_deg(two_theta_max: float) -> float:
    """The capture slack (°2θ) a validation fit compiles its windows with.

    Δ2θ = 2·tan θ·|Δd|/d is where a ±``VALIDATION_METRIC_REL`` metric error
    puts a line at the pattern's top angle — a lab pattern to 140° needs
    ≈ 3.2°, a synchrotron pattern to 24° 0.24° — so the slack is
    derived from the range rather than fixed: a constant wide enough for the
    lab case makes a synchrotron validation absurdly wide (and measurably
    flips marginal weak lines of a *correct* cell to "absent" by moving the
    fitted background).  The refinement default (``forward.WINDOW_MIN_DEG``)
    is sized for a fit whose start is roughly right and must NOT be widened
    to serve this case — WP-1112 split the window's tail-coverage and
    capture-range jobs apart, and ``Stage.window_slack_deg`` is the capture
    half's declaration.

    It has no floor and no cap since 2026-12-26 (#1059): five fits hold without
    the 0.3° and 6° it was clipped to (Mike's session).
    """
    return float(np.degrees(2.0 * np.tan(np.radians(two_theta_max / 2.0))
                            * VALIDATION_METRIC_REL))


#: Half-width of the integration window, in predicted FWHM.  Half a FWHM rather
#: than a whole one: the question is whether there is intensity *at the position*,
#: and a wider window on a dense supercell would collect a neighbour's tail and
#: report a phantom reflection as present.  :func:`_unmatched_observed` reads the
#: same half from the other side: an observed peak within half a width of a
#: predicted line is on it (ruled on #1059, 2026-12-25).
ABSENT_WINDOW_FWHM = 0.5
#: The wavelength, in Å, at which :func:`_unmatched_observed` uses the whole of
#: ``LAYER0_MATCH_TOL_DEG``.  Shorter ones scale it down in proportion.  Every
#: tabulated Cu Kα₁ is at or above 1.5405, so copper keeps the whole of it.
_UNMATCHED_REFERENCE_ANGSTROM = 1.5405


def structure_from_candidate(candidate: CellCandidate, *,
                             space_group: str | None = None,
                             name: str = "candidate") -> Structure:
    """A single-phase :class:`Structure` for the Pawley validation of a cell.

    The scaffold itself — the cell and the mandatory dummy atom — is
    :func:`~rietx.schemas.structure.lebail_scaffold`, shared with the cell a
    person types into the GUI's wizard (WP-1206).  What is here is the one thing
    a *candidate* adds, and it is a footgun:

    **``space_group`` defaults to the absence-free lattice group**, never to a
    plausible-looking space group.  The default is the highest-symmetry group of
    the lattice with **no extra absences** (``P m -3 m``, ``P 4/m m m``,
    ``P 6/m m m``, ``P -3 m 1``, ``P m m m``, ``P 1 2/m 1``, ``P -1``, plus the
    centring), so validation tests the **lattice** — which is the only thing that
    has been determined.  A group carrying reflection conditions would hide
    exactly the reflections whose absence is not yet established, and hiding them
    is how an oversized cell passes: every phantom it predicts would be excused as
    an extinction.

    The real conditions are determined afterwards by
    :func:`rietx.indexing.extinction.determine_extinction_symbol`, which passes
    a class's representative in here as ``space_group`` — but the *validation*
    call above it must keep using the default, or the gate loses the detector.

    The six numbers go in as the candidate refined them.  They are **not** put
    through ``symmetry.complete_cell``, which the typed route uses: a candidate's
    derived angles already sit within 1.4e-14° of exactly 90/120 (``refine_candidate``
    solves A..F inside the symmetry subspace), and rebuilding them from the free
    parameters would move every stored number in the indexing acceptance suite for
    nothing.
    """
    symbol = space_group or candidate.lattice_group or lattice_group(
        candidate.system, candidate.centring)
    return lebail_scaffold(symbol, candidate.cell, name=name)


def validation_size(candidate: CellCandidate, wavelength: float,
                    data: PatternData,
                    two_theta_limits: tuple[float, float] | None = None) -> int:
    """The reflections a candidate's validation fit will refine, before it runs.

    The count of its lattice group's reflections over the fitted range, which
    is what a Pawley fit's cost grows with (one intensity each): on 11-BM NAC
    837, 999 and 1241 reflections cost 5.1, 6.5 and 11.7 s.  ``index_pattern``
    orders the fits on it under a ceiling.
    """
    from ..crystallography.symmetry import generate_reflections

    tt = data.tt()
    lo, hi = float(np.min(tt)), float(np.max(tt))
    if two_theta_limits is not None:
        lo, hi = max(lo, float(two_theta_limits[0])), min(hi, float(two_theta_limits[1]))
    symbol = candidate.lattice_group or lattice_group(candidate.system,
                                                      candidate.centring)
    return len(generate_reflections(symbol, candidate.cell, wavelength, hi,
                                    lo).hkl)


def _unmatched_observed(result, instrument: Instrument) -> list[float]:
    """° 2θ of each observed peak with no calculated reflection nearby.

    A positive residual peak, asked for its height alone
    (``report.layer0.residual_peak_indices``).  This is the count's own rule:
    the fit report lists every residual peak and matches none (WP-2004), and its
    second condition, that a peak stand clear of the residual beside it, about
    halves this count on real patterns, for right cells and wrong.

    Nearby means no further from the nearest tick than

        min(T, max(T·λ/1.5405 Å, FWHM/2)),   T = ``LAYER0_MATCH_TOL_DEG``

    with FWHM the width ``instrument``, the fitted one, gives that line and the
    half :data:`ABSENT_WINDOW_FWHM` (settled on #1059, 2026-12-25).  A fixed T
    calls a wrong cell's peak matched at a short wavelength, where lines crowd:
    on 11-BM NAC (0.41 Å) the right cell counts 83 and one 0.5 % too large 82.
    λ alone undercuts a laboratory line's own width: on simulated Ag Kα lines
    0.1° wide with an undeclared axial tail, the right cell counts 101 and an
    unrelated cell 75 (WP-2007).
    """
    from ..report.layer0 import (
        LAYER0_MATCH_TOL_DEG,
        LAYER0_PEAK_SIGMA,
        residual_peak_indices,
    )
    from .peaks import predicted_fwhm

    tt = require_two_theta_grid(result, "validate_by_pawley()")
    resid = (np.asarray(result.y_obs) - np.asarray(result.y_calc)) / result.sig()
    at = tt[residual_peak_indices(resid, min_peak_sigma=LAYER0_PEAK_SIGMA)]
    ticks = np.concatenate([np.asarray(v, dtype=np.float64)
                            for v in result.ticks.values()] or [np.zeros(0)])
    if not len(ticks) or not len(at):
        return [float(t) for t in at]
    gap = np.abs(at[:, None] - ticks[None, :])
    nearest = np.argmin(gap, axis=1)
    lam = instrument.source.lines[0].wavelength.value
    tol = np.minimum(LAYER0_MATCH_TOL_DEG, np.maximum(
        LAYER0_MATCH_TOL_DEG * lam / _UNMATCHED_REFERENCE_ANGSTROM,
        ABSENT_WINDOW_FWHM * predicted_fwhm(ticks[nearest], instrument)))
    return [float(t) for t in at[gap[np.arange(len(at)), nearest] > tol]]


def absent_reflections(two_theta: np.ndarray, y_obs: np.ndarray,
                       y_background: np.ndarray, sigma: np.ndarray,
                       positions: np.ndarray, fwhm: np.ndarray, *,
                       k_sigma: float = ABSENT_SIGMA,
                       ) -> tuple[list[float], list[float]]:
    """Predicted positions with no net intensity above the **fitted** background.

    Returns ``(two_theta, net_over_sigma)`` for the reflections that failed.
    Integrates ``y_obs − y_background`` over ±:data:`ABSENT_WINDOW_FWHM` FWHM and
    compares the sum with the propagated σ of the same channels — so the test is
    "the pattern has nothing here", measured against the noise the pattern
    actually carries rather than against a fraction of the strongest peak.

    The *fitted* background is what makes this better than the same question
    asked of the peak list: the validation fit has co-refined it under the P-spline or
    Chebyshev model, so a sloping background is not mistaken for intensity.  The
    same fact is the test's limit — a badly-fitted background makes the count
    unreliable, which is why the module docstring reads the count beside Rwp
    rather than alone.  **Measured how bad that gets** (WP-1043, magnetite's P
    rival): the count's inputs are the *candidate's own fit's*, and a background
    a few counts under the data reads as intensity at every position.  Of the
    rival's 163 reflections 3 read absent here, under Pawley and Le Bail alike,
    where the line screen, whose inputs the candidate cannot change, finds 54 of
    92 lines absent.  The acceptance row regenerates both counts.  (WP-1043 read
    0 of 163 on a Le Bail background of mean −5.8 counts.  Most of that depth was
    the extraction dropping the counts below the background, #1552.)
    """
    pos = np.asarray(positions, dtype=np.float64)
    bad, ratio = absent_mask(two_theta, y_obs, y_background, sigma, pos, fwhm,
                             k_sigma=k_sigma)
    return ([float(v) for v in pos[bad]], [float(v) for v in ratio[bad]])


def absent_mask(two_theta: np.ndarray, y_obs: np.ndarray,
                y_background: np.ndarray, sigma: np.ndarray,
                positions: np.ndarray, fwhm: np.ndarray, *,
                k_sigma: float = ABSENT_SIGMA) -> tuple[np.ndarray, np.ndarray]:
    """:func:`absent_reflections` as ``(absent, net_over_sigma)``, one entry per
    position in the order given, so a caller pairs each verdict with its line
    by index rather than by its 2θ (a position is not a key).  A position with
    no channel inside its window is not absent and its ratio is NaN: outside
    the fitted range, or in a gap between scanned windows, is not evidence.
    """
    tt = np.asarray(two_theta, dtype=np.float64)
    net = np.asarray(y_obs, dtype=np.float64) - np.asarray(y_background,
                                                           dtype=np.float64)
    sig = np.asarray(sigma, dtype=np.float64)
    pos = np.asarray(positions, dtype=np.float64)
    bad = np.zeros(len(pos), dtype=bool)
    ratio = np.full(len(pos), np.nan)
    for i, (p, width) in enumerate(zip(pos, np.asarray(fwhm, dtype=np.float64))):
        inside = np.abs(tt - p) <= ABSENT_WINDOW_FWHM * max(float(width), 1e-6)
        if not np.any(inside):
            continue                     # outside the fitted range: not evidence
        total = float(net[inside].sum())
        noise = float(np.sqrt((sig[inside] ** 2).sum()))
        ratio[i] = total / max(noise, 1e-300)
        bad[i] = total < k_sigma * noise
    return bad, ratio


def _shift_path(candidate: CellCandidate, instrument: Instrument) -> str:
    """The one peak-position parameter the validation fit frees.

    **One, not three.**  The three templates are collinear over a limited 2θ
    range — that is what ``quality.fit_shift_model`` refuses to resolve and what
    Layer 1 measured one rank down (a joint fit of collinear templates reported a
    0.02° zero-point error as 1.8°) — so freeing more than one here would put two
    columns with ρ ≈ 1 into the same solve.

    Which one comes from the candidate's *own* declared template, translated
    through ``diagnostics.SHIFT_CAUSE``'s mapping: one physical cause, one name,
    package-wide.  A ``cos_theta`` candidate names the specimen displacement,
    which is live only in ``bragg_brentano`` geometry — on a capillary only
    ``zero_shift`` moves the peaks at all, so the request falls back to it rather
    than freeing a parameter with no gradient.
    """
    by_template = {
        "constant": "instrument.zero_shift",
        "cos_theta": "instrument.geometry.sample_displacement",
        "sin_2theta": "instrument.geometry.sample_transparency",
    }
    path = by_template.get(candidate.shift_template or "constant",
                           "instrument.zero_shift")
    if (path != "instrument.zero_shift"
            and instrument.geometry.kind != "bragg_brentano"):
        return "instrument.zero_shift"
    return path


def validation_plan(candidate: CellCandidate, instrument: Instrument,
                    two_theta_max: float | None = None, *,
                    freeze_profile: bool = False):
    """The staged plan the validation fit runs, and what it deliberately omits.

    ``freeze_profile`` (C3) drops the two width stages: the profile stays at
    the instrument's declared values, seeded from the peak list's measured
    width by :func:`seed_widths` where the declared one is inconsistent, so
    every candidate is fitted with one **shared** profile the way the
    extinction screen's ``_screen_plan`` fits every class with one.  The
    reason is the same: a per-candidate profile lets a wrong cell buy back an
    unmatched observed line by broadening its neighbour.  The absent count no
    longer reads this fit at all (the line screen does), so what the fit
    keeps is the forward question — is there a reflection under every
    observed peak — and an Rwp for a reader.  **Off by default, measured**:
    frozen at the *declared* profile, SRM 660c's own cell validates at Rwp
    0.46 against 0.09 with the widths free (0.57 against 0.10 under the Le
    Bail fit #941 measured), while nothing the fit reports gates any more.
    Frozen, the Pawley fit still leaves FAP's true cell 31 unmatched peaks
    against 5 free (WP-2011).  Across the acceptance corpus's real families
    and both PbSO₄ histograms (#941's follow-ups, re-measured under the
    Pawley fit on the same searches) freezing moves no candidate's rank or
    grade, raises the true cell's Rwp 1.1-4.9× (1.5-5.7× under Le Bail),
    narrows the best rival's Rwp over it on 8 of 13 runs and widens it on
    none, and changes a run's time by -9 to +9 s.  The shared pre-fit F1
    asked for needs a cell-free width law fitted to the peak list; until that
    lands, ``validate_by_pawley(freeze_profile=True)`` is the caller's choice.

    **The cell is held.**  ``profile_only`` — the ordinary structure-free plan — frees
    ``phases.*.cell.*``, and it must not here: the candidate *is* the hypothesis
    under test, and letting it walk means validating a different cell from the one
    the result reports.  A candidate whose metric is slightly wrong is supposed to
    validate badly; that is the measurement.

    What is freed: the background (a candidate cannot be judged against a
    background nobody fitted), exactly one peak-position parameter
    (:func:`_shift_path`), and then the widths in the ``profile_only`` order —
    ``w`` alone before ``u``/``v``/``x``/``y``, because ``w`` is the only width
    term that is non-zero at 2θ = 0 and freeing the four together from a
    mis-declared instrument is what the staged order exists to prevent.

    **The convergence schedule is the package's** (``intermediate_ftol``,
    WP-1123), named here because a verdict is where inheriting a default is
    worth a second look.  It survives one: the stage that produces the number
    a candidate is judged on is the last, which converges at the solver's own
    tolerance whatever the schedule says, and the earlier three are cumulative
    — the background and the shift keep refining inside it.  The ranking is
    what checks this, not the argument: ``tests/test_acceptance_indexing.py``
    is unchanged across the flip.
    """
    from ..strategy.staged import RefinementPlan, Stage

    # capture slack derived from the fitted range (see the function); a
    # caller without a range gets a wide one
    slack = (validation_window_slack_deg(two_theta_max)
             if two_theta_max is not None else VALIDATION_SLACK_NO_RANGE_DEG)
    stages = [
        Stage("bkg", ["instrument.background.*"], window_slack_deg=slack),
        Stage("shift", [_shift_path(candidate, instrument)],
              window_slack_deg=slack),
    ]
    if not freeze_profile:
        stages += [
            Stage("profile_w", ["instrument.profile.w"], window_slack_deg=slack),
            Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                              "instrument.profile.x", "instrument.profile.y"],
                  window_slack_deg=slack),
        ]
    # a validation verdict compares candidates fitted alike, and pays for no
    # closing stage (WP-2002, the sixth round's Q1 and Q2)
    return RefinementPlan(stages=stages, closing_window_tol=None)


def seed_widths(instrument: Instrument, peaks: PeakList) -> tuple[Instrument, bool]:
    """Put the instrument's Gaussian ``w`` on the peak list's measured width.

    Returns ``(instrument, seeded)``; the input is never mutated.

    Only when the declared instrument is *inconsistent* with the data, judged by
    the same ``WIDTH_MISMATCH_RATIO`` the ``PEAK_WIDTH_LAW_MISMATCH`` diagnostic
    uses — so a calibrated instrument is left exactly as declared and the
    ``ProfileTCHZ`` default (``W = 1e-3 deg²``, FWHM ≈ 0.03°, a *synchrotron*
    line, which lands near a factor 13 on lab data) does not make every candidate
    validate badly for a reason that has nothing to do with its cell.

    The width :meth:`Instrument.constant_wavelength_neutron` starts at when
    none is given is no declaration, so the measured width replaces it whatever
    the ratio: 0.5° is within the ratio of a neutron line from 0.17° to 1.5°,
    and a validation that freezes the profile would keep it.

    ``w`` is a Gaussian *variance* in deg²(2θ), so the seed is the measured FWHM
    squared: with ``u = v = 0`` the Caglioti law gives Γ_G = √w.  It is a seed and
    the plan's first width stage refines it.
    """
    from .diagnostics import WIDTH_MISMATCH_RATIO
    from .peaks import predicted_fwhm

    usable = peaks.usable()
    if not usable:
        return instrument, False
    measured = float(np.median([p.fwhm for p in usable]))
    tt = np.array([p.two_theta for p in usable], dtype=np.float64)
    predicted = float(np.median(predicted_fwhm(tt, instrument)))
    if predicted <= 0.0:
        return instrument, False
    ratio = measured / predicted
    declared = True
    if instrument.source.kind == "neutron_cw":
        bare = Instrument.constant_wavelength_neutron(1.0).profile
        declared = any(getattr(instrument.profile, k).value != getattr(bare, k).value
                       for k in "uvwxy")
    if declared and 1.0 / WIDTH_MISMATCH_RATIO < ratio < WIDTH_MISMATCH_RATIO:
        return instrument, False
    out = instrument.model_copy(deep=True)
    out.profile.w.value = float(measured ** 2)
    return out, True


def _refuse_unsizable(instrument: Instrument, call: str) -> None:
    """Refuse ``size_background=True`` where there is no Chebyshev order to choose:
    a background of another kind, or one whose every term the caller held."""
    if not isinstance(instrument.background, BackgroundChebyshev):
        raise ValueError(
            f"{call}: size_background=True chooses the number of terms of a "
            f"Chebyshev background, and the instrument declares a "
            f"{type(instrument.background).__name__}. Declare a "
            f"BackgroundChebyshev, or leave size_background out to fit the "
            f"background as declared")
    terms = instrument.background.coefficients
    if terms and all(p.vary is False for p in terms):
        raise ValueError(
            f"{call}: size_background=True chooses the number of refined "
            f"background terms, and every declared term is held (vary=False). "
            f"Release them, or leave size_background out to keep the background "
            f"held")


def _with_chebyshev_terms(instrument: Instrument, terms: int) -> Instrument:
    """``instrument`` with its Chebyshev background raised to ``terms``: the
    declared coefficients kept, zeros appended.  The appended ones are left to
    the plan (``vary=None``, as ``BackgroundChebyshev.with_terms`` writes them),
    so a term the caller held does not hold them.  Never fewer than declared,
    and the input is not changed."""
    extra = terms - len(instrument.background.coefficients)
    if extra <= 0:
        return instrument
    out = instrument.model_copy(deep=True)
    out.background.coefficients += (
        BackgroundChebyshev.with_terms(extra).coefficients)
    return out


def _size_validation_background(instrument: Instrument, data: PatternData,
                               two_theta_limits: tuple[float, float] | None = None
                               ) -> tuple[Instrument, int | None, list[Diagnostic],
                                          BackgroundSelection | None]:
    """Give the validation fit a Chebyshev background as flexible as the data ask.

    What ``size_background=True`` runs (WP-2113, issue #1382).  Returns
    ``(instrument, terms, notes, selection)``.  The instrument is a copy whose Chebyshev
    background carries the number of terms
    :func:`~rietx.background.select.select_chebyshev_order` selects over
    ``two_theta_limits``, and never fewer than it declared: the declared
    coefficients are kept as starts and zeros appended.  ``terms`` is the count
    the fit will carry, recorded as ``PawleyValidation.background_terms``.
    ``notes`` says when the scan stopped at its cap
    (``BACKGROUND_ORDER_AT_CAP``).  ``selection`` is the scan itself, every
    order with its BIC and Durbin-Watson d, so the ranking travels with the
    pick (design rule 1).  When the scan raises, the declared background is
    kept, ``terms`` and ``selection`` are ``None`` and ``notes`` carries
    ``INDEX_VALIDATION_BACKGROUND_UNSIZED``.

    **What it helps with.**  Layer 0 reads every local maximum of Δ/σ ≥ 5 with
    no tick within 0.08° as an observed peak the cell does not own, so a smooth
    band of *background* misfit becomes dozens of ``unmatched_observed`` lines.
    The forward-modelled silicon under a background falling from ~2300 to ~800
    counts over 11-22° left 72 such lines on the true cell under the
    instrument's default four terms (Rwp 0.098, GoF 3.42), 56 of them below the
    first silicon line at 28.4°.  Sized, the order is 16, and the count is 0 at
    Rwp 0.029 and GoF 1.01; with six impurity lines planted (two on the band)
    all six stay counted.  With the band gone, the true cell also stands apart
    from a wrong one.

    **What it can hide, and why it is the caller's choice** (ruled on PR
    #1472).  A polynomial with that many terms also follows a broad hump, such as an
    amorphous fraction or a container, and the hump then leaves no line in
    ``unmatched_observed``.  Nothing else in the record names it.  So the
    default fits the background as declared.

    The scan reads the data only, so :func:`index_pattern` pays it once per
    call, never once per candidate.  It is called directly rather than through
    :func:`~rietx.background.auto_background`: the P-spline diagnostics computed
    there are unused here, and that function *warns* at the cap where the scan
    returns its note.
    """
    from ..background.select import select_chebyshev_order

    declared = len(instrument.background.coefficients)
    try:
        scanned = data if two_theta_limits is None else data.crop(
            float(two_theta_limits[0]), float(two_theta_limits[1]))
        selection = select_chebyshev_order(scanned)
    except Exception as exc:                        # noqa: BLE001
        return instrument, None, [Diagnostic(
            level="info", code="INDEX_VALIDATION_BACKGROUND_UNSIZED",
            message=(f"The indexing validation fitted the declared {declared}-term "
                     f"Chebyshev background, because the scan that sizes it "
                     f"raised {type(exc).__name__}: {str(exc).rstrip('.')}."),
            suggestion=("Declare the number of Chebyshev terms the validation "
                        "should fit on the instrument's background, or widen "
                        "two_theta_limits if the range is short."))], None
    terms = max(int(selection.selected), declared)
    # with as many terms declared as the scan would give, the run without
    # size_background is the same fit, so comparing the two shows nothing; fewer
    # declared with it still on are the scan's order again, so both must change
    kept = terms == declared
    notes = [d.model_copy(update=dict(
                 message=("The scan that sizes the indexing validation's "
                          "background stopped at its cap"
                          + (f", and the declared {declared} terms were fitted"
                             if kept else "") + ": " + d.message),
                 suggestion=(
                     "To see whether these terms follow a broad hump, declare "
                     "fewer and leave size_background out, then compare "
                     "unmatched_observed." if kept else
                     "Run again without size_background and compare "
                     "unmatched_observed: a broad hump these terms followed may "
                     "be counted there.")))
             for d in selection.diagnostics if d.code == "BACKGROUND_ORDER_AT_CAP"]
    return _with_chebyshev_terms(instrument, terms), terms, notes, selection


def validate_by_pawley(candidate: CellCandidate, data: PatternData,
                       instrument: Instrument, *,
                       peaks: PeakList | None = None,
                       space_group: str | None = None,
                       two_theta_limits: tuple[float, float] | None = None,
                       k_sigma: float = ABSENT_SIGMA,
                       with_result: bool = False,
                       cancel=None, screen=None,
                       pattern_screen=None,
                       freeze_profile: bool = False,
                       size_background: bool = False,
                       mode: ValidationMode = VALIDATION_MODE) -> PawleyValidation:
    """Fit ``candidate`` to the whole pattern by Pawley and report the three
    detectors.  ``validate_by_lebail`` until WP-2062.

    ``mode="lebail"`` runs the same plan as a Le Bail fit instead, for a caller
    who wants the method the check used before WP-2011 (WP-2062 kept the
    option).  Any other mode is refused before any work,
    ``"rietveld"`` included, since a candidate has no structure to fit.
    ``PawleyValidation.mode`` records which fit ran.  ``index_pattern`` always
    runs Pawley.

    **Since C3 the absent count is the line screen's, not this fit's.**  With
    a ``peaks`` list the candidate is screened against the picker's envelope
    and the peak list's widths and shapes (``indexing/screen.py``), inputs it
    cannot buy, and ``predicted_but_absent`` is that count with the
    uncancellable and windowed-uncancellable counts beside it
    (``absent_source="line_screen"``); the fit keeps the forward question and
    an Rwp for a reader, with the widths free unless ``freeze_profile``
    (:func:`validation_plan` says why the default is free).  ``screen`` is a ready
    :class:`~rietx.indexing.screen.LineScreen` for this candidate and
    ``pattern_screen`` the run's :class:`~rietx.indexing.screen.PatternScreen`,
    both optional; ``index_pattern`` passes the second so the pattern is
    enveloped once.  With no peak list the count is the fitted-background
    detector's (``"fitted_background"``), whose measured failure is in
    :func:`absent_reflections`.

    ``size_background=True`` (off by default) gives a Chebyshev background the
    number of terms the data ask for, recorded as ``background_terms``, with
    the scan that chose it in ``background_selection``.  It keeps a band the declared terms cannot follow from being counted as
    ``unmatched_observed`` lines, and it can hide a broad hump, such as an
    amorphous fraction, which then leaves no line there either
    (:func:`_size_validation_background`).  A background of another kind is
    refused.

    ``with_result=True`` additionally returns the
    :class:`~rietx.schemas.results.RefinementResult` the fit produced, as
    ``(validation, result)`` — ``result`` is ``None`` when the fit raised, which
    is the state ``status="failed"`` describes.  It is **opt-in and not a field
    on** :class:`~rietx.schemas.indexing.PawleyValidation` for the reason
    history nodes store state rather than curves: the validation object is a
    JSON-round-tripped schema of a few hundred bytes, and a result carries
    y_obs/y_calc/y_background over every channel.  So the caller who wants a
    picture asks for one, and every caller who wants a verdict is unaffected —
    ``index_pattern`` among them, which stores the verdict on the candidate.

    **What the validation asks is discrete, and it is not this fit's Rwp.**  A
    cell is a hypothesis about *where lines can be* and about nothing else, so
    the question is a counting one: is there a reflection under every observed
    peak, and is there intensity under every predicted reflection.  Those are the
    two counts returned here (``unmatched_observed``, ``predicted_but_absent``).
    The fit exists to place the reflections over the whole profile and to give
    those counts a fitted background and width law to be counted against — a
    candidate that makes sense fits many peaks at once, and one that does not
    leaves the mismatch somewhere the counts can see it.

    **Structure-free because at indexing time there is no structure**, so the
    per-hkl intensities have to be free: a Rietveld validation would test the
    lattice and a structure hypothesis at once and could refute a right cell for
    a wrong structure.  That freedom is the point *and* the limit — free
    intensities carry no information about the cell, so ``rwp`` is reported for a
    reader and is **not evidence on its own**.  WP-1020 said the same thing when
    it kept the fit's Rwp out of the FoM panel: the statistic *rewards
    flexibility*, and a cell predicting more reflections has more of it.  Reading
    a fit statistic as the evidence for a correction is the habit CLAUDE.md's
    "never an Rwp comparison as its evidence" rule exists to break.

    **Pawley rather than Le Bail, because one Le Bail pass does not converge**
    (WP-2011).  Both leave one free intensity per reflection.  Le Bail
    re-extracts them only between least-squares runs, so a single pass refines
    the widths against intensities partitioned at the starting profile.  On the
    true cells of nine real patterns (re-measured 2027-01-01, after #1552) one pass
    leaves ``w`` on its floor for corundum, zircon, fluorapatite and magnetite,
    and 28 and 40 observed peaks unmatched on the first two.  Pawley refines
    the intensities in the same solve, hits no floor, and leaves 19 and 11.  The
    default's up to ten passes come within 0.003 of Pawley's Rwp on seven of the
    nine, and stay above it on corundum (0.184 against 0.154) and fluorapatite
    (0.098 against 0.085).  They cost more than one Pawley fit (WP-2011).  A wrong
    cell's Le Bail background sinks far less than WP-2011 read, since most of that
    was the extraction dropping the counts below the background: under LaB6's
    a·√5 cell it is 28.5 counts, as Pawley's is, where it was 19, and under
    magnetite's primitive rival 7.8 against Pawley's 13.1, where it was −7.  Pawley's
    cost is its :class:`~rietx.model.forward.PawleyBlock`: about equal below
    ~450 reflections, several times more on 11-BM NAC's 837
    (:data:`~rietx.indexing.engines.MEASURED_VALIDATION_SECONDS`).

    **So ``rwp`` cannot separate a cell from a supercell or decentred
    description of it.**  A
    converged decomposition of a supercell or a decentred cell has a free
    intensity at every position the parent has, so it fits at least as well:
    magnetite's primitive rival reads 0.174 against the true F cell's 0.180.
    Le Bail read 0.65 against 0.21, a gap the old acceptance rows pinned and that
    the extraction made: since #1552 it reads 0.186 against 0.182.  The line screen's counts and
    the supercell check separate such cells; ``rwp`` separates a wrong *metric*.
    (A still older revision argued Le Bail was the *constrained* fit and therefore
    the discriminating one; WP-1043 carries that retraction.)

    Single-phase by construction, since a candidate is one lattice.

    A fit that *raises* comes back as ``status="failed"`` with an infinite Rwp
    rather than as an exception, since a traceback would abandon every other
    candidate with it.  Nothing was measured, so the gate caps the candidate
    under ``validation_raised`` and does not refute it; a fit that ran and
    diverged is ``validation_failed``, which refutes.

    **Except a cancellation, which is not a fault of the fit** (WP-1037).
    ``cancel`` may be the caller's token or ``index_pattern``'s whole-run
    :class:`~rietx.indexing.engines.Deadline`; either way the fit it stops is
    a fit that *ran out of time*, and letting ``RefinementCancelled`` fall into
    the generic handler would report an error for a cell the run merely could
    not afford to check.
    So it re-raises, the caller stops the loop, and the candidate keeps
    ``pawley = None``, which reads as ``not_validated`` (capping): the honest
    state, and the same one an unreached candidate was always in.
    """
    from typing import get_args

    from .._nearmiss import check_choice

    # the modes the record can name, the alias its own field is typed with
    check_choice("mode", mode, get_args(ValidationMode))
    require_two_theta(data, "validate_by_pawley()", instrument=instrument)
    if size_background:
        _refuse_unsizable(instrument, "validate_by_pawley")
    not_screened = False
    from ..optimize.cancel import RefinementCancelled
    from ..refine import Refinement
    from .peaks import predicted_fwhm

    structure = structure_from_candidate(candidate, space_group=space_group)
    symbol = structure.phases[0].space_group
    ins = instrument
    if peaks is not None:
        ins, _seeded = seed_widths(ins, peaks)
        if screen is None and not peaks.usable():
            # no usable line: nothing is testable, so a screen would count
            # "0 absent" for every cell and the fitted-background detector
            # reads every line absent.  Neither is a measurement (#1612)
            not_screened = True
        elif screen is None:
            from .screen import PatternScreen, screen_for

            if pattern_screen is None or not pattern_screen.has_pattern:
                # the search's matching window and this call's fitted range,
                # as index_pattern's run-wide screen has them: the per-line
                # σ is the measurement, not the tolerance a search matched
                # with, and lines the fit never covered are not absent
                from .engines import DEFAULT_UNKNOWN_SHIFT_DEG, absence_window
                from .screen import MATCH_SIGMA

                pattern_screen = PatternScreen.from_peaks(
                    peaks, q_match=absence_window(peaks), data=data,
                    instrument=instrument, two_theta_limits=two_theta_limits,
                    p0_floor_deg=MATCH_SIGMA * DEFAULT_UNKNOWN_SHIFT_DEG)
            screen = screen_for(pattern_screen, candidate, peaks)
    sized_terms: int | None = None
    sizing_notes: list[Diagnostic] = []
    selection = None
    if size_background:
        ins, sized_terms, sizing_notes, selection = _size_validation_background(
            ins, data, two_theta_limits)
    tt_max = float(np.max(data.tt()))
    if two_theta_limits is not None:
        tt_max = min(tt_max, float(two_theta_limits[1]))
    plan = validation_plan(candidate, ins, two_theta_max=tt_max,
                           freeze_profile=freeze_profile)

    ref = Refinement(structure, ins, history=False)
    try:
        result = ref.fit(data, mode=mode, plan=plan,
                         two_theta_limits=two_theta_limits, cancel=cancel,
                         # one validation fit per candidate: a run directory
                         # each would bury the search that asked for them
                         telemetry=False)
    except RefinementCancelled:
        raise                       # before the generic handler — see docstring
    except Exception as exc:                        # noqa: BLE001
        failed = PawleyValidation(
            rwp=float("inf"), gof=float("inf"), space_group=symbol,
            n_reflections=0, status="failed", mode=mode,
            background_terms=sized_terms, background_selection=selection,
            diagnostics=[Diagnostic(
                level="warning", code="INDEX_VALIDATION_FAILED",
                message=(f"The Pawley validation of {candidate.system} "
                         f"{symbol} raised {type(exc).__name__}: "
                         f"{str(exc).rstrip('.')}."),
                where=[f"cell {candidate.cell}"],
                suggestion=("Read the error first. If every candidate fails "
                            "alike, check what the fits share: the "
                            "pattern, two_theta_limits and the "
                            "instrument."))])
        return (failed, None) if with_result else failed

    rows = [r for r in ref.reflection_table() if r.line == 0]
    extra: dict = {}
    if not_screened:
        # the honest empty state is None, never a count (WP-1076): the
        # absence count, its two lists and the four counts beside it stay
        # None (``[]`` is a check that ran and found none absent),
        # absent_source names the detector that was asked, and
        # consensus.caveats_for reads that pair as capping
        extra = dict(absent_source="line_screen")
        absent_tt = absent_hkl = None
    elif screen is not None and screen.absent is not None:
        absent_tt = screen.absent_two_theta
        # each absent line's reflection, built where its position is: the
        # screen's merged line carries its first member's hkl (WP-2329)
        absent_hkl = [tuple(int(v) for v in h) for h in screen.hkl[screen.absent]]
        extra = dict(
            predicted_but_absent_uncancellable=screen.n_absent_uncancellable,
            predicted_but_absent_uncancellable_in_window=(
                screen.n_absent_uncancellable_in_window),
            absent_source="line_screen", n_lines_screened=screen.n_lines,
            n_lines_screened_in_window=screen.n_lines_in_window,
            predicted_but_absent_density_in_window=(
                screen.n_absent_uncancellable_in_window / screen.n_lines_in_window
                if screen.n_lines_in_window else None))
    else:
        positions = np.array([r.two_theta for r in rows], dtype=np.float64)
        # the mask, so each verdict keeps its row and the row its hkl
        bad, _ratio = absent_mask(
            require_two_theta_grid(result, "validate_by_pawley()"),
            np.asarray(result.y_obs),
            np.asarray(result.y_background), np.asarray(result.sigma),
            positions, predicted_fwhm(positions, ref.fitted_instrument),
            k_sigma=k_sigma) if len(positions) else (np.zeros(0, dtype=bool), None)
        absent_tt = [float(v) for v in positions[bad]]
        absent_hkl = [(int(r.h), int(r.k), int(r.l))
                      for r, b in zip(rows, bad, strict=True) if b]

    unmatched = _unmatched_observed(result, ref.fitted_instrument)
    validation = PawleyValidation(
        rwp=float(result.statistics.rwp), gof=float(result.statistics.gof),
        space_group=symbol, n_reflections=len(rows),
        predicted_but_absent=None if not_screened else len(absent_tt),
        unmatched_observed=len(unmatched),
        predicted_but_absent_two_theta=(
            None if absent_tt is None else [round(v, 4) for v in absent_tt]),
        predicted_but_absent_hkl=absent_hkl,
        unmatched_observed_two_theta=[round(float(v), 4) for v in unmatched],
        status=result.status, n_stages=len(result.stages),
        mode=mode, background_terms=sized_terms, background_selection=selection,
        diagnostics=list(sizing_notes), **extra)
    return (validation, result) if with_result else validation


# ----------------------------------------------------------------------
# the entry point
# ----------------------------------------------------------------------
def _pair_shift_diagnostics(quality) -> list[Diagnostic]:
    """``INDEX_SHIFT_FROM_PAIRS``, when the pair screen actually measured one."""
    from .engines import shift_from_pairs_diagnostic

    shift = getattr(quality, "shift", None)
    if shift is None or shift.source != "reflection_pairs" or shift.pairs is None:
        return []
    return [shift_from_pairs_diagnostic(shift)]


def _adopt_measured_shift(spec, quality):
    """Adopt a pair-measured shift *template* into the spec, when it is safe to name.

    Measuring the shift's **magnitude** and naming its **cause** are separate
    permissions, and this function is where the second one is refused.  The
    magnitude reaches the search through ``effective_shift_allowance`` and needs no
    template; adopting a template additionally tells ``refine_with_shift`` which
    *shape* to fit once a candidate survives, and fitting the wrong shape biases
    the cell it corrects.

    So adoption requires the cause to be safe to name — ``separable``, or the
    competitive templates disagreeing, over the angles actually sampled, by less
    than the list's own median σ.  **Measured (WP-1038), that is rare and the
    refusal is the common case**: on corundum the two collinear templates predict
    corrections differing by 0.0505° against a median σ of 0.0056°, because cos θ
    runs from ~1 to ~0.26 across 5-150° while a constant does not.  A caller who
    knows the cause declares ``spec.shift_template`` and is never overridden here.

    **Clearing the caveat without adopting a template would be the trap.**  A cell
    found inside a widened window has absorbed the shift — +1400 ppm, measured on
    corundum — so when nothing is adopted the run keeps saying so.
    """
    from ..schemas.indexing import TRUSTED_SHIFT_SOURCES

    shift = getattr(quality, "shift", None)
    if (spec.shift_template is not None or shift is None
            or shift.source not in TRUSTED_SHIFT_SOURCES or shift.best is None):
        return spec
    median_sigma = float(getattr(quality, "sigma_two_theta_median", 0.0) or 0.0)
    nameable = bool(shift.separable
                    or (shift.prediction_spread_deg <= median_sigma
                        and median_sigma > 0.0))
    if not nameable:
        return spec
    return replace(spec, shift_template=shift.best)


def _restrict_to_supported(spec, quality):
    """Below the scoring bar, search only the systems the line count supports.

    WP-1043's split, the search half: a list short of the twenty the classical
    figures are defined on is still searched, but over
    ``quality.systems_supported`` — the per-system :data:`MIN_LINES_PER_DOF`
    authority — rather than the full request, because a system with fewer lines
    per metric DOF than that is not over-determined and any cell found there
    would be fitting noise.  No second searchability criterion: this reuses the
    computation ``assess_peak_list`` already makes.

    At or above the bar nothing changes — a caller's declared systems are
    honored exactly as before.  And a caller whose declared systems share
    *nothing* with the supported set is honored too, the same never-overridden
    rule as :func:`_adopt_measured_shift`: the quality diagnostics still say
    those systems are under-determined, but an explicit request is not silently
    replaced by an empty search.

    **A list of** :data:`~rietx.schemas.indexing.MIN_LINES_CUBIC` **lines is the
    exception to both** (Mike, #1059 answer 4): it is searched in cubic alone,
    and a cell must index every line, whatever count the caller declared.  A
    request without cubic then searches nothing.
    """
    from .quality import all_lines_must_fit

    if not getattr(quality, "fom_undefined", None):
        return spec
    if all_lines_must_fit(quality):
        return replace(spec, n_unindexed=0,
                       n_search_lines=max(spec.n_search_lines, quality.n_usable),
                       systems=tuple(s for s in spec.systems if s == "cubic"))
    supported = set(getattr(quality, "systems_supported", ()) or ())
    allowed = tuple(s for s in spec.systems if s in supported)
    if not allowed or allowed == tuple(spec.systems):
        return spec
    return replace(spec, systems=allowed)


def _stream_system_snapshot(progress, system: str, units: dict, names,
                            peaks, spec, quality, top: int,
                            screen=None) -> None:
    """Rank what every completed system holds so far, and stream it (WP-1042).

    Runs as its **own ladder unit** (``consensus:<system>``, ``add``-ed like the
    probe and validation units, on the existing kinds — no
    ``EVENT_SCHEMA_VERSION`` move), because it is real work the run does, and
    only when a stream is listening: an event-less run pays nothing.

    What it emits is the cumulative ranked list over every system completed so
    far, each candidate in the WP-1043 evidence shape
    (:func:`~rietx.schemas.indexing.candidate_evidence` — shared, never
    forked) **with its caveats and without its grade**.  Two questions are
    deliberately still open: nothing is validated yet and no ambiguity has
    been enumerated (``consensus(..., ambiguity=False)`` — the enumeration is
    the measured long pole, 45 s of a 105 s corundum run).  Both cap
    (``not_validated``, ``ambiguity_unchecked``), so a grade written now could
    fall when they are answered, and the row carries no ``confidence`` key
    until then.  Raw candidates from units of a
    system still in progress are different: they have been through no
    consensus at all, and ride the search units' ``provisional`` field with no
    confidence at all (``engines.provisional_payload``).
    """
    from ..schemas.indexing import candidate_evidence
    from .consensus import apply_gate, consensus
    from .engines import merge_engine_units

    results = [merge_engine_units(units[name]) for name in names
               if units[name]]
    outcome = consensus(results, peaks, spec=spec, quality=quality, top=top,
                        ambiguity=False, screen=screen)
    apply_gate(outcome.candidates, engines_run=outcome.engines_run,
               panel_disagrees=outcome.fom_panel_disagrees, validated=False,
               search_complete=outcome.search_complete,
               shift_allowance_assumed=outcome.shift_allowance_assumed,
               checked=outcome.ambiguity_checked, quality=quality)
    m20 = [c.fom_value("m20") for c in outcome.candidates]
    m20 = [v for v in m20 if v is not None]
    label = f"consensus:{system}"
    progress.add(1)
    progress.start(label, system=system, consensus=True)
    progress.end(label, system=system, consensus=True,
                 n_candidates=len(outcome.candidates),
                 best_m20=round(max(m20), 2) if m20 else None,
                 candidates=[candidate_evidence(i, c).model_dump(
                                 mode="json", exclude={"confidence"})
                             for i, c in enumerate(outcome.candidates)])


def index_pattern(peaks: PeakList | None = None, *,
                  data: PatternData | None = None,
                  instrument: Instrument | None = None,
                  spec=None,
                  preset: str | None = None,
                  engines: Sequence[str] | None = None,
                  quality=None,
                  shift_from_pairs: bool = True,
                  validate: bool = True,
                  check_top: int | None = None,
                  two_theta_limits: tuple[float, float] | None = None,
                  flag_contamination: bool = True,
                  size_background: bool = False,
                  formula: str | None = None, temperature: float = 298.0,
                  events=None, cancel=None):
    """Find the unit cell, or say in the shape of the answer that it cannot be found.

    Parameters
    ----------
    peaks
        The peak list to index, from :func:`pick_peaks` or
        :meth:`PeakList.from_positions`. ``None`` picks the peaks from ``data``.
    data
        The pattern the peaks come from. With it and ``instrument``, the best candidates
        are checked by a fit of the whole pattern.
    instrument
        The instrument the pattern was measured with. It is needed to pick the peaks and
        to fit the pattern.
    spec
        A ``rietx.indexing.SearchSpec``, the limits of the search ([search
        settings](settings.md#indexing-search-settings)). ``None`` uses its defaults.
    preset
        The search setting of that name ([search
        settings](settings.md#indexing-search-settings)). ``None`` is
        ``"quick"``.
    engines
        The search setting of that name, as a list ([search
        settings](settings.md#indexing-search-settings)). ``None`` runs every engine.
    quality
        A ``DataQualityReport`` already made for this peak list. ``None`` makes one.
    shift_from_pairs
        ``True`` measures the systematic 2θ error of the peak list from pairs of
        reflections of one family of planes, and the search allows for it. ``False``
        allows for an assumed one. Where ``quality`` is given, the first search reads
        that report instead, and this setting acts only on the repeat search without
        the weak lines (``INDEX_WEAK_LINE_RETRY``).
    validate
        The search setting ``validate_candidates`` ([search
        settings](settings.md#indexing-search-settings)). Without ``data`` and
        ``instrument`` there is nothing to fit, and the effect is that of ``False``.
    check_top
        The search setting of that name ([search
        settings](settings.md#indexing-search-settings)).
    two_theta_limits
        The ``(low, high)`` range in degrees 2θ of the whole-pattern fits alone. It does
        not limit the peaks picked here: for that, pass
        ``pick_peaks(data, instrument, two_theta_limits=...)`` as ``peaks``. ``None`` is
        the whole pattern.
    flag_contamination
        Handed to :func:`~rietx.indexing.pick_peaks` when the peaks are picked
        here: ``True`` leaves Kβ and tungsten Lα copies of the strongest lines
        out of the search, and ``PEAK_CONTAMINATION_LINE`` on the result names
        each one and its evidence. Pass ``False`` when the beam cannot carry
        those lines or a named line is real. With ``peaks=`` the choice was
        made when the list was picked, so ``False`` is refused.
    size_background
        ``True`` (off by default, WP-2113) gives the validation fits' Chebyshev
        background the number of terms the data ask for, scanned once per call.
        A true cell under a background its declared terms cannot follow then
        stops reporting the misfit as ``unmatched_observed`` lines, which sets
        it apart from a wrong cell. The cost is that a broad hump, such as an
        amorphous fraction, can be followed too, and then nothing in the record
        names it. Each candidate's ``pawley.background_terms`` records the
        count, the run's ``background_selection`` every order the scan scored,
        and ``BACKGROUND_ORDER_AT_CAP`` on the run says the scan stopped at its
        cap. It is refused where there is no validation fit or no
        Chebyshev background to size.
    formula
        The search setting of that name ([search
        settings](settings.md#indexing-search-settings)). A formula that cannot be read
        raises before the search.
    temperature
        The search setting of that name, in K ([search
        settings](settings.md#indexing-search-settings)). It acts only with
        ``formula``.
    events
        Progress of the search: a path (appended as JSON lines), a callable given each
        event as a dict, or an ``EventStream``. ``None`` sends none.
    cancel
        A ``CancelToken`` another thread can set. The search stops and returns the
        candidates it has. ``None``: no token.

    Notes
    -----
    Give it a :class:`~rietx.schemas.indexing.PeakList`, or a ``data`` +
    ``instrument`` pair it will pick peaks from.  Supplying ``data`` is what turns
    Pawley validation on: without a pattern every candidate caps at
    ``"medium"`` and ``INDEX_NOT_VALIDATED`` fires, because the figure-of-merit
    panel is blind to three things only the profile shows
    (:func:`validate_by_pawley`).

    ``engines`` names which searches to run, from the **live registry**
    (``engines.engine_names()``); the default is all of them, and that default is
    the one to keep — ``high`` confidence *means* every engine that ran found the
    same lattice, so restricting the list narrows what the answer can say.

    ``cancel`` is WP-1006's :class:`~rietx.optimize.cancel.CancelToken` and works
    here unchanged: the check is cooperative, read between units of search work, so
    it needs no stages, no Rwp and no history node.  A cancelled search returns
    what it has rather than raising — an indexing run has nothing to abandon,
    unlike a seeding refinement stage.

    ``spec.total_budget_seconds`` (WP-1037) is the whole-run ceiling — search,
    probe *and* validation, where ``budget_seconds`` is one (engine × system)
    slice.  It is enforced as a :class:`~rietx.indexing.engines.Deadline`,
    a clock shaped as a cancel token, so it nests under every cooperative
    check above with no engine changes and the run still returns a complete
    :class:`~rietx.schemas.indexing.IndexingResult` over what was reached.
    ``systems_searched`` then distinguishes three states — a system searched to
    completion (``search_complete`` true), one truncated mid-search (false),
    and one never reached (absent) — and ``INDEX_BUDGET_EXHAUSTED`` names them.
    ``estimate_ceiling`` is the pre-run arithmetic for choosing the value.

    ``preset`` names a row of ``engines.SEARCH_PRESETS`` and defaults to
    ``"quick"`` (WP-1042): all engines, all requested systems, and a whole-run
    ceiling of ``QUICK_TOTAL_BUDGET_SECONDS`` filled into
    ``spec.total_budget_seconds`` **only when the caller left it None** — a
    declared spec field is never overridden, the same rule as
    :func:`_adopt_measured_shift`.  ``preset="full"`` is the pre-1.0
    behaviour: no ceiling beyond ``budget_seconds`` per (engine × system).
    The result records which preset governed (``IndexingResult.preset`` —
    ``"custom"`` when the caller's own ceiling did), and under a declared
    ceiling the validation fits run cheapest first, by the reflections each
    refines (:func:`validation_size`), each on whatever the run's clock holds:
    by a common deadline that order finishes the most fits.  A heavy candidate
    then waits behind every lighter one rather than starving them, which the
    equal slice of WP-1042 was for (measured then: unbudgeted fits were 74 of
    fap's 84 s); WP-2011 replaced the slice because, sliced in rank order,
    none of 11-BM NAC's Pawley fits finished.

    **The (engine × system) units run system-major** (WP-1042): every engine
    finishes one system before any engine starts the next, in ``SYSTEM_ORDER``
    (cheapest metric first).  A binding deadline therefore sacrifices trailing
    systems for every engine *equally* — a completed system holds all engines'
    answers, which is what the agreement gate needs — where the engine-major
    loop this replaced truncated whole engines, so which candidates kept their
    finders depended on which engine the clock happened to catch.

    **Abstention is checked before any budget is spent, and it is about
    searchability, not scorability** (WP-1043).  A peak list that cannot support
    a search *in any system* (fewer than ``MIN_LINES_CUBIC`` usable lines) comes back with the
    candidates empty and ``INDEX_DATA_INSUFFICIENT`` from the quality gate,
    never as an exception and never as a ranked list with nothing behind it.  A
    list that is merely short of the twenty lines the classical figures of
    merit are defined on is **searched anyway**, over the supported systems
    only (:func:`_restrict_to_supported`), ranked by the reduced panel, and
    capped by the ``fom_panel_reduced`` caveat — each absent figure named with
    its reason on ``quality.fom_undefined``.

    ``formula`` records, on each candidate, the number of formula units its
    volume holds by Hofmann's (2002) volumes at ``temperature`` in K
    (:attr:`~rietx.schemas.indexing.CellCandidate.formula_units`).  It reports
    and never narrows, and since WP-2030 no diagnostic judges the number: a
    correct ionic or inorganic cell holds far fewer units by that table than it
    does (Hofmann's § 3 (iii)), so a test for a whole number fires on true
    cells.  The search window a formula implies is
    :meth:`~rietx.indexing.engines.SearchSpec.from_formula`, declared by the
    caller, because narrowing is the caller's own act.  A formula the table
    cannot read raises before peaks are picked.  The result records the formula
    and temperature read (:attr:`~rietx.schemas.indexing.IndexingResult.formula`).
    """
    from .._nearmiss import check_choice
    from ..history.events import as_event_stream
    from ..optimize.cancel import RefinementCancelled
    from ..refine import _VERSION, _utcnow
    from ..report.schemas import THRESHOLDS_VERSION
    from ..schemas.common import Provenance
    from ..schemas.indexing import IndexingResult
    from .consensus import CONSENSUS_CHECK_TOP, apply_gate, checked_indices, consensus
    from .diagnostics import (
        assumed_sigma_diagnostics,
        candidate_diagnostics,
        contamination_diagnostics,
        index_diagnostics,
    )
    from .engines import (
        DEFAULT_SEARCH_PRESET,
        INLIERS,
        SEARCH_PRESETS,
        SYSTEM_ORDER,
        Deadline,
        Progress,
        SearchSpec,
        budget_exhausted_diagnostic,
        engine_names,
        get_engine,
        inlier_retry_diagnostic,
        merge_engine_units,
        search_anchors,
        search_line_order,
        shared_unit_advice,
        single_engine_diagnostic,
        unit_share_seconds,
        weak_line_floor,
        weak_line_retry_diagnostic,
    )
    from .pick import pick_peaks
    from .quality import all_lines_must_fit, assess_peak_list

    # the choices first, before a peak is picked (WP-2302)
    if preset is not None:
        check_choice("preset", preset, SEARCH_PRESETS)
    if isinstance(engines, str):
        # a bare name would be read letter by letter
        raise ValueError(f"engines takes a list of names, as in "
                         f"engines=[{engines!r}]; got the string {engines!r}")
    for name in engines or ():
        check_choice("engines", name, engine_names())
    if formula is not None:
        from ..crystallography.atomic_volume import formula_unit_volume

        v_fu, _ = formula_unit_volume(formula, temperature)   # a bad formula raises here
    # what the result records the formula read at: nothing, with no formula
    checked_at = None if formula is None else float(temperature)
    if data is not None:
        # Checked whether or not the peaks are picked here: ``data`` also drives
        # Pawley validation below, so a TOF pattern handed in beside a
        # ready-made PeakList would still reach a whole-pattern fit.
        require_two_theta(data, "index_pattern()", instrument=instrument)
    if peaks is not None and not flag_contamination:
        raise ValueError(
            "index_pattern: flag_contamination=False changes how peaks are "
            "picked, and peaks= is already picked. Pass "
            "pick_peaks(data, instrument, flag_contamination=False) as peaks=, "
            "or leave peaks= out")
    if size_background:
        if not validate or data is None or instrument is None:
            raise ValueError(
                "index_pattern: size_background=True sizes the background of the "
                "Pawley validation fits, and this call runs none. Pass data= and "
                "instrument= with validate left on, or leave size_background out")
        _refuse_unsizable(instrument, "index_pattern")
    if peaks is None:
        if data is None or instrument is None:
            raise ValueError(
                "index_pattern needs a PeakList, or a data= + instrument= pair to "
                "pick one from; it cannot index a pattern whose wavelength and "
                "profile it does not know")
        peaks = pick_peaks(data, instrument,
                           flag_contamination=flag_contamination)
    # which lines the search will not read, said on the result too: with the
    # peaks picked here the list itself is never handed back (WP-2007)
    left_out = contamination_diagnostics(peaks)
    assumed_sigma = assumed_sigma_diagnostics(peaks)
    spec = spec or SearchSpec()
    preset_name = DEFAULT_SEARCH_PRESET if preset is None else preset
    ran_preset = preset_name
    if spec.total_budget_seconds is None:
        ceiling = SEARCH_PRESETS[preset_name]
        if ceiling is not None:
            spec = replace(spec, total_budget_seconds=float(ceiling))
    else:
        # the caller's own ceiling governed, not the preset's — a declared
        # spec field is never overridden, and the record must not name a
        # preset that decided nothing
        ran_preset = "custom"
    if quality is None:
        quality = assess_peak_list(peaks, shift_from_pairs=shift_from_pairs,
                                   pair_seed=spec.seed, instrument=instrument)
    # the caller's spec with the ceiling filled in: what the weak-line retry
    # adopts its own shift and systems from, as a fresh call would
    spec_caller = spec
    spec = _adopt_measured_shift(spec, quality)
    spec = _restrict_to_supported(spec, quality)
    names = tuple(engines) if engines is not None else engine_names()
    top = CONSENSUS_CHECK_TOP if check_top is None else check_top
    # the line screen's candidate-independent facts, once per run (C3): the
    # envelope and the peak-list model with a pattern, the resolution windows
    # and the chance rate without one
    from .engines import absence_window, effective_shift_allowance
    from .screen import PatternScreen

    # the screen's indexed set feeds the containment refuter, an absence
    # test, so it reads the assumed bound and never the widths' window (#951)
    pattern_screen = PatternScreen.from_peaks(
        peaks, q_match=absence_window(peaks, spec, quality), k_sigma=spec.k_sigma,
        data=data if validate else None, instrument=instrument,
        p0_floor_deg=spec.k_sigma * effective_shift_allowance(spec, quality)[0])

    # analogue priors steer the queue (WP-1045): the systems they name run
    # first, everything else keeps SYSTEM_ORDER — reordered, never narrowed
    jumped: list[str] = []
    if spec.prior_cells or spec.prior_spacegroups:
        from .priors import prior_systems

        jumped = prior_systems(spec)

    # the whole-run clock, if one was declared: a Deadline both *is* the token
    # every cooperative check reads (so it binds the engines, the probe and the
    # validation fits alike) and *carries* the caller's own token, so either
    # stops the run and cancelled_by_user() says which did.  When validation
    # is going to run, the *search* gets a nested deadline ending a reserve
    # early (WP-1045): measured on three heavy patterns, the search consumed
    # the whole ceiling and validation got zero fits, while a fit costs
    # 0.3-1.9 s against 11-60 s for a trailing system — scheduling within the
    # ceiling, which itself never moves
    deadline = None
    run_cancel = cancel
    search_cancel = cancel
    search_seconds = None
    if spec.total_budget_seconds is not None:
        from .engines import VALIDATION_RESERVE_FRACTION

        deadline = Deadline(spec.total_budget_seconds, cancel=cancel)
        run_cancel = deadline
        search_cancel = deadline
        search_seconds = float(spec.total_budget_seconds)
        if validate and data is not None and instrument is not None:
            reserve = VALIDATION_RESERVE_FRACTION * spec.total_budget_seconds
            search_seconds = spec.total_budget_seconds - reserve
            search_cancel = Deadline(search_seconds, cancel=deadline)
    # each (engine × system) unit's share of the search's time (#1374): under
    # a ceiling no unit runs past min(budget_seconds, search / n_engines), so
    # one unit that does not finish leaves the other engines their time on
    # the same system.  ``None`` with no ceiling, and a share at or above the
    # caller's budget_seconds changes nothing (the quick default: 34 s > 30 s)
    unit_share = unit_share_seconds(search_seconds, len(names))
    if unit_share is not None and unit_share >= spec.budget_seconds:
        unit_share = None

    provenance = Provenance(
        package_version=_VERSION, created_utc=_utcnow(),
        report_thresholds_version=THRESHOLDS_VERSION,
        notes=_spec_notes(spec, names, quality, ran_preset)
        | ({"size_background": "True"} if size_background else {}))
    stream = as_event_stream(events)
    if stream is not None:
        extra = ({"total_budget_seconds": float(spec.total_budget_seconds)}
                 if spec.total_budget_seconds is not None else {})
        stream.emit("index_start", engines=list(names),
                    systems=[s for s in spec.systems],
                    n_usable_lines=len(peaks.usable()),
                    wavelength=peaks.wavelength,
                    supports_indexing=quality.supports_indexing, **extra)
    # one flat ladder over everything the run does (WP-1037): a search unit per
    # (engine × system), plus probe and validation units add()-ed when their
    # counts become known — never a second per-engine ladder beside it, which
    # is what made a progress bar jump (two writers, one ``n_stages``)
    ordered_systems = [s for s in SYSTEM_ORDER if s in spec.systems]
    if jumped:
        ordered_systems = (jumped
                           + [s for s in ordered_systems if s not in jumped])
    progress = Progress(stream, total=len(names) * len(ordered_systems),
                        deadline=deadline)

    if not quality.supports_indexing:
        # abstention *is* the result: the gate has already decided the data cannot
        # support a search, and running one anyway returns a rank order with
        # nothing behind it
        result = IndexingResult(
            engines_run=[], systems_searched=[], quality=quality,
            wavelength=peaks.wavelength, n_usable_lines=len(peaks.usable()),
            validated=False, provenance=provenance, preset=ran_preset,
            formula=formula, temperature=checked_at,
            diagnostics=assumed_sigma + left_out + list(quality.diagnostics))
        out = result.model_copy(update={
            "diagnostics": list(result.diagnostics)
            + index_diagnostics(result)})
        _emit_end(stream, out)
        return out

    # ------------------------------------------------------------------
    # the scheduler (WP-1042): (engine × system) units, system-major
    # ------------------------------------------------------------------
    # Every engine finishes one system before any engine starts the next, so a
    # binding deadline sacrifices trailing *systems* for every engine equally
    # rather than whole engines — under the engine-major loop this replaces,
    # which candidates kept their finders depended on which engine the clock
    # happened to catch, and a candidate found only by the engine that ran
    # first graded ``low`` structurally.  ``SYSTEM_ORDER`` stays the one
    # authority for the order (cheapest metric first); per-(engine × system)
    # progress is still emitted by the engines themselves through ``progress``
    # (the per-engine stage pair was *replaced*, not nested — WP-1037's trap 2).
    unit_kwargs: dict[str, dict] = {name: {} for name in names}
    if "trial_error" in unit_kwargs:
        # its dominant-zone probe explains a *whole-run* silence, which a
        # per-system unit cannot know — deferred below, asked once
        unit_kwargs["trial_error"]["probe"] = False
    def run_units(spec, peaks, quality, screen, systems):
        units: dict[str, list] = {name: [] for name in names}
        for system in systems:
            if search_cancel is not None and bool(search_cancel):
                break
            for name in names:
                if search_cancel is not None and bool(search_cancel):
                    break
                unit_spec = replace(spec, systems=(system,))
                if unit_share is not None:
                    unit_spec = replace(unit_spec, budget_seconds=unit_share)
                unit = get_engine(name)(
                    peaks, spec=unit_spec, quality=quality,
                    cancel=search_cancel, progress=progress,
                    **unit_kwargs[name])
                if unit_share is not None:
                    unit.diagnostics[:] = [
                        shared_unit_advice(d, unit_share, len(names))
                        for d in unit.diagnostics]
                units[name].append(unit)
            if stream is not None \
                    and not (search_cancel is not None and bool(search_cancel)):
                # a *completed* system has been through consensus and streams
                # ranked, with caveats (WP-1042); a system the token
                # interrupted has not, and its candidates stay provisional in
                # the log
                _stream_system_snapshot(progress, system, units, names, peaks,
                                        spec, quality, top, screen=screen)
        return [merge_engine_units(units[name]) for name in names
                if units[name]]

    def search(spec, peaks, quality, screen, systems):
        """The first pass and, where it found no agreement, the inlier retry:
        the results and the spec they ran under."""
        results = run_units(spec, peaks, quality, screen, systems)
        retry_spec = replace(spec, n_unindexed=INLIERS)
        if (spec.n_unindexed is None and _no_agreement(results)
                and not (search_cancel is not None and bool(search_cancel))
                # a list of one intensity has no anchor, so its inlier rule
                # *is* the count of two and a retry would repeat the first pass
                and len(search_anchors(peaks, search_line_order(peaks, spec),
                                       retry_spec))):
            # the inlier retry (indexing C4): the absolute count of two is
            # what a list with more foreign lines than that cannot pass, so a
            # run that ends with no lattice two engines agree on is searched
            # again under the inlier rule — and only such a run, because the
            # rule changes the pool the panel ranks (``engines.INLIER_FRACTION``)
            first = sum(len(r.candidates) for r in results)
            first_pass = {r.engine: r for r in results}
            spec = retry_spec
            # the retry repeats every unit, so the ladder grows by the same count
            progress.add(len(names) * len(systems))
            retried = run_units(spec, peaks, quality, screen, systems)
            # the retry adds and never removes (#951): a first-pass candidate
            # indexes all but two driven lines, which is what a single-engine
            # truth (a lab pattern's dichotomy-only cell, replaced by its a/2
            # subcell) needs to stay in the list even where the retry's
            # anchors would have refused it.  First, so a lattice both passes
            # found keeps the stricter fit.  An engine the retry never reached
            # (deadline, cancel) keeps its first-pass result whole, and one it
            # reached only in part keeps the first pass's systems
            results = []
            for name in names:
                prev = first_pass.get(name)
                now = next((r for r in retried if r.engine == name), None)
                if now is None:
                    if prev is not None:
                        results.append(prev)
                    continue
                if prev is not None:
                    now.candidates[:0] = prev.candidates
                    now.n_first_pass = len(prev.candidates)
                    now.systems_searched += tuple(
                        s for s in prev.systems_searched
                        if s not in now.systems_searched)
                    now.search_complete = {**prev.search_complete,
                                           **now.search_complete}
                results.append(now)
            if results:
                results[0].diagnostics.append(inlier_retry_diagnostic(first))
        return results, spec

    results, spec = search(spec, peaks, quality, pattern_screen, ordered_systems)
    trial = next((r for r in results if r.engine == "trial_error"), None)
    if (trial is not None and not trial.candidates and trial.systems_searched
            and not (search_cancel is not None and bool(search_cancel))):
        # the deferred probe: once, over the systems the engine entered, and
        # on the full list, before the weak-line retry can spend the clock
        # it runs on (an adopted retry discards this result with its list);
        # only when the whole harvest is empty — a cancelled run's silence is
        # explained by the token, not by an index table.  Search phase, so it
        # runs against the search's own deadline, not the reserve
        from .trial_error import dominant_zone_probe

        t0 = time.monotonic()
        hit = dominant_zone_probe(peaks, systems=trial.systems_searched,
                                  spec=spec, quality=quality,
                                  cancel=search_cancel, progress=progress,
                                  stats=trial.stats)
        trial.stats["probe.seconds"] = round(time.monotonic() - t0, 3)
        if hit is not None:
            trial.diagnostics.append(hit)

    retry_diagnostics: list = []
    retry_unadopted = False
    if (spec_caller.n_unindexed is None and _no_agreement(results)
            and not (search_cancel is not None and bool(search_cancel))):
        # the weak-line retry (WP-2078, ruled 2026-11-13): a run that still
        # ends with no lattice two engines agree on is searched once more on
        # the lines at or above ``WEAK_LINE_RETRY_FLOOR`` of the strongest, as
        # a fresh call on that list would search it, and is scored on those
        # lines alone, because scoring the second search's cells on the full
        # list left a trace phase's truth 2nd-9th (WP-2078 task 4).  The full
        # list's answer stands unless that search finds agreement.  Never
        # before every search: no floor separates a trace phase's lines from
        # a superlattice's own, and the floor regrades SRM 660c
        kept = weak_line_floor(peaks)
        kept_ids = {id(p) for p in kept.usable()}
        set_aside = [p.two_theta for p in peaks.usable() if id(p) not in kept_ids]
        kept_quality = (assess_peak_list(kept, shift_from_pairs=shift_from_pairs,
                                         pair_seed=spec_caller.seed,
                                         instrument=instrument)
                        if set_aside else None)
        # never on a list short enough that every line must fit: that rule is
        # for what the pattern shows, and a floor that leaves four lines of a
        # longer list would let them replace the answer to all of it
        if kept_quality is not None and kept_quality.supports_indexing \
                and not all_lines_must_fit(kept_quality):
            kept_spec = _restrict_to_supported(
                _adopt_measured_shift(spec_caller, kept_quality), kept_quality)
            kept_systems = [s for s in ordered_systems if s in kept_spec.systems]
            kept_screen = PatternScreen.from_peaks(
                kept, q_match=absence_window(kept, kept_spec, kept_quality),
                k_sigma=kept_spec.k_sigma, data=data if validate else None,
                instrument=instrument,
                p0_floor_deg=kept_spec.k_sigma * effective_shift_allowance(
                    kept_spec, kept_quality)[0])
            progress.add(len(names) * len(kept_systems))
            kept_results, kept_spec = search(kept_spec, kept, kept_quality,
                                             kept_screen, kept_systems)
            adopted = bool(kept_results) and not _no_agreement(kept_results)
            retry_unadopted = not adopted
            if adopted:
                results, spec, peaks, quality = (kept_results, kept_spec, kept,
                                                 kept_quality)
                pattern_screen, ordered_systems = kept_screen, kept_systems
            retry_diagnostics.append(weak_line_retry_diagnostic(
                set_aside, len(kept.usable()), adopted,
                stopped=search_cancel is not None and bool(search_cancel)))
    prior_cands, prior_reports = [], []
    if spec.prior_cells or spec.prior_spacegroups:
        # the stated cells, checked the engines' own way — what survives
        # joins consensus as finder "prior", never as an engine
        from .priors import build_prior_candidates

        prior_cands, prior_reports = build_prior_candidates(
            peaks, spec, quality)
    # ambiguity is deferred to *after* validation (WP-1045): the enumeration
    # is the other unbudgeted per-candidate tail (measured, 45 s of a
    # ceiling-bound corundum run, one candidate's sweep uninterruptible), and
    # run first it consumed the whole validation reserve — while validation
    # is the mandatory check.  Ordering two independent per-candidate
    # computations changes no answer, only which one a stopped clock leaves
    # unasked
    outcome = consensus(results, peaks, spec=spec, quality=quality, top=top,
                        cancel=run_cancel, priors=prior_cands,
                        ambiguity=False, screen=pattern_screen,
                        requested=names)
    if len(names) == 1:
        outcome.diagnostics.append(single_engine_diagnostic(names[0]))
    if prior_reports:
        from .priors import prior_used_diagnostic

        outcome.diagnostics.append(prior_used_diagnostic(
            prior_reports, jumped, outcome.candidates))
    checked = checked_indices(outcome.candidates, outcome.engines_run, top=top)
    validating = validate and data is not None and instrument is not None
    selection = None
    if validating:
        progress.add(len(checked))
        # sizing reads the data, which every candidate shares, so the order
        # scan runs once per call (WP-2113), its notes go on the run rather
        # than on each fit, and it is skipped when no fit will run
        validation_instrument, sized_terms = instrument, None
        sizing_notes: list[Diagnostic] = []
        if size_background and checked and not (
                run_cancel is not None and bool(run_cancel)):
            validation_instrument, sized_terms, sizing_notes, selection = (
                _size_validation_background(instrument, data, two_theta_limits))
        # under a declared ceiling the fits run cheapest first, by the
        # reflections each will refine, and each runs on whatever the clock
        # holds (WP-2011): for a common deadline that order maximises the fits
        # finished.  Equal slices in rank order (WP-1042) finished none of
        # 11-BM NAC's two or three under Pawley, whose true cell needs 5 s of
        # a share under 5 s.  Unbudgeted, the order changes no fit
        order = list(checked)
        if deadline is not None and len(order) > 1 and not bool(run_cancel):
            def size(i: int) -> float:
                # outside validate_by_pawley's net: a candidate whose list
                # cannot be counted goes last (unknown cost) and its own fit
                # still reports what failed, rather than aborting the run
                try:
                    return validation_size(outcome.candidates[i],
                                           peaks.wavelength, data,
                                           two_theta_limits)
                except Exception:                   # noqa: BLE001
                    return float("inf")

            order.sort(key=size)    # stable: ties keep rank order
        for i in order:
            if run_cancel is not None and bool(run_cancel):
                break
            cand = outcome.candidates[i]
            label = f"validate:{cand.system} {cand.centring}"
            progress.start(label, system=cand.system, validation=True)
            try:
                cand.pawley = validate_by_pawley(
                    cand, data, validation_instrument, peaks=peaks,
                    two_theta_limits=two_theta_limits, cancel=run_cancel,
                    pattern_screen=pattern_screen)
                cand.pawley.background_terms = sized_terms
            except RefinementCancelled:
                # a truncated fit is not evidence about the candidate: leave
                # ``pawley = None``, which reads ``not_validated`` (capping)
                progress.end(label, validation=True, status="cancelled")
                break
            progress.end(label, validation=True, status=cand.pawley.status)
        # a note about the fitted background needs a fit that ran to be about;
        # the scan stays with the counts it gave, on a failed fit too
        checks = [outcome.candidates[i].pawley for i in checked]
        if any(p is not None and p.status != "failed" for p in checks):
            outcome.diagnostics.extend(sizing_notes)
        if all(p is None for p in checks):
            selection = None
    # a fit that raised measured nothing, so a run whose every fit raised was
    # not validated
    fitted = [outcome.candidates[i].pawley.status for i in checked
              if outcome.candidates[i].pawley is not None]
    validated = validating and not (
        fitted and all(status == "failed" for status in fitted))

    # the deferred ambiguity pass, on whatever clock validation left — read
    # between candidates and between one candidate's derivative cells (#895),
    # so a fired token leaves the question unasked rather than half-answered
    # (the gate then writes ``ambiguity_unchecked``, a capping caveat)
    from .consensus import absence_excess, enumerate_ambiguity

    absence_excess(outcome.candidates)
    enumerate_ambiguity(outcome, peaks, top=top, cancel=run_cancel)

    # the reserve boundary is part of the ceiling's scheduling: a search it
    # stopped is a budget statement exactly as the ceiling itself is
    # (a weak-line retry the run did not adopt reached the search's stop on
    # its own list: the search it reports had finished, and the retry's
    # diagnostic says the retry was stopped)
    search_expired = (search_cancel is not None
                      and search_cancel is not run_cancel
                      and bool(search_cancel) and not retry_unadopted)
    if deadline is not None and not deadline.cancelled_by_user() \
            and (deadline.expired() or search_expired):
        requested = ordered_systems
        outcome.diagnostics.append(budget_exhausted_diagnostic(
            float(spec.total_budget_seconds),
            engines_not_run=[n for n in names if n not in outcome.engines_run],
            systems_truncated=[s for s, ok in outcome.search_complete.items()
                               if not ok],
            systems_not_reached=[s for s in requested
                                 if s not in outcome.systems_searched],
            candidates_not_validated=sum(
                1 for i in checked if outcome.candidates[i].pawley is None)
            if validating else 0,
            candidates_ambiguity_cut=len(outcome.ambiguity_cut),
            unit_share=unit_share, n_engines=len(names)))

    # the gate's ``checked`` is what the enumeration actually covered, not what
    # was scheduled: under a fired token the two differ, and a candidate whose
    # ambiguity question was never asked must not read as answered (WP-1037)
    apply_gate(outcome.candidates, engines_run=outcome.engines_run,
               panel_disagrees=outcome.fom_panel_disagrees, validated=validated,
               search_complete=outcome.search_complete,
               shift_allowance_assumed=outcome.shift_allowance_assumed,
               checked=outcome.ambiguity_checked, quality=quality)
    for cand in outcome.candidates:
        cand.diagnostics = list(cand.diagnostics) + candidate_diagnostics(cand)
        if formula is not None:
            cand.formula_units = cand.volume / v_fu

    result = IndexingResult(
        candidates=outcome.candidates, engines_run=outcome.engines_run,
        systems_searched=outcome.systems_searched,
        search_complete=outcome.search_complete,
        engine_stats=outcome.engine_stats,
        fom_panel_disagrees=outcome.fom_panel_disagrees, quality=quality,
        validated=validated, wavelength=peaks.wavelength,
        n_usable_lines=len(peaks.usable()), provenance=provenance,
        preset=ran_preset, formula=formula, temperature=checked_at,
        background_selection=selection,
        diagnostics=assumed_sigma + left_out + list(quality.diagnostics)
        + outcome.diagnostics
        + retry_diagnostics + _pair_shift_diagnostics(quality))
    out = result.model_copy(update={
        "diagnostics": list(result.diagnostics)
        + index_diagnostics(result)})
    _emit_end(stream, out)
    return out


def _emit_end(stream, result) -> None:
    if stream is None:
        return
    stream.emit("index_end", n_candidates=len(result.candidates),
                confidence=[c.confidence for c in result.candidates],
                validated=result.validated)


def _no_agreement(results) -> bool:
    """No lattice that :data:`~rietx.indexing.engines.MIN_AGREEMENT` engines
    stand behind — or, with fewer engines than that, no candidate at all.  The
    inlier retry's trigger: what the absolute count leaves when it is the cap
    that bound (no cell, or only single-engine cells that explain the foreign
    lines by having a line everywhere)."""
    from .consensus import merge_engine_candidates
    from .engines import MIN_AGREEMENT, corroborated

    if len(results) < MIN_AGREEMENT:
        return not any(r.candidates for r in results)
    return not any(corroborated(c) for c in merge_engine_candidates(results))


def _spec_notes(spec, names: Sequence[str], quality,
                preset: str) -> dict[str, str]:
    """The search's own settings, recorded so a run is reproducible from what it
    reports — including ``seed``, which is the only field a stochastic engine
    would need and which is therefore recorded whether one ran or not.
    ``preset`` is the name that governed the ceiling (WP-1042), so the two keys
    read together: ``full`` writes no ``total_budget_seconds`` because it sets
    none.  Since WP-1045 **every** ``SearchSpec`` field is here — the optional
    narrowings (``centrings``, ``max_volume``, ``shift_template``) only when
    declared, because for those the absence *is* the record (the envelope came
    from the quality report beside this, and no template was adopted) — so two
    chairs handing identical controls to this run produce identical notes,
    which is what the WP's acceptance asserts.
    """
    from .ambiguity import MAX_AMBIGUITY_INDEX
    from .engines import (
        ANCHOR_LINES,
        DEFAULT_N_UNINDEXED,
        INLIER_FRACTION,
        WEAK_LINE_RETRY_FLOOR,
    )

    optional = {
        "max_volume": None if spec.max_volume is None else (
            f"{spec.max_volume:g}" if not isinstance(spec.max_volume, dict)
            else ", ".join(f"{s}:{v:g}"
                           for s, v in sorted(spec.max_volume.items()))),
        "centrings": None if spec.centrings is None else (
            "; ".join(f"{s}:{''.join(spec.centrings_for(s))}"
                      for s in sorted(spec.centrings))),
        "shift_template": spec.shift_template,
        "total_budget_seconds": (
            None if spec.total_budget_seconds is None
            else f"{spec.total_budget_seconds:g}"),
        "prior_cells": None if not spec.prior_cells else "; ".join(
            "(" + ", ".join(f"{v:g}" for v in c) + ")"
            for c in spec.prior_cells),
        "prior_spacegroups": (None if not spec.prior_spacegroups
                              else "; ".join(spec.prior_spacegroups)),
    }
    return {
        "preset": preset,
        "engines": ", ".join(names),
        "systems": ", ".join(spec.systems),
        "d_axis_range_A": f"{spec.min_d_axis:g}-{spec.max_d_axis:g}",
        "min_volume": f"{spec.min_volume:g}",
        "n_unindexed": (
            f"{DEFAULT_N_UNINDEXED}, then inliers if no two engines agree, "
            f"then the lines >= {WEAK_LINE_RETRY_FLOOR:g}·I_max if still none"
            if spec.n_unindexed is None
            else f"inliers >= {INLIER_FRACTION:g}·N and the {ANCHOR_LINES} "
                 f"strongest ({DEFAULT_N_UNINDEXED} on a list of one "
                 "intensity)" if spec.inliers else str(spec.n_unindexed)),
        "n_search_lines": str(spec.n_search_lines),
        "k_sigma": f"{spec.k_sigma:g}",
        "shift_allowance_deg": f"{spec.shift_allowance_deg:g}",
        "budget_seconds": f"{spec.budget_seconds:g}",
        "max_candidates": str(spec.max_candidates),
        # the ambiguity walk's own end: an empty partner list is silent about
        # every sublattice past this index (Mike on #1059, 2026-12-26)
        "max_ambiguity_index": str(MAX_AMBIGUITY_INDEX),
        **{k: v for k, v in optional.items() if v is not None},
        "seed": str(spec.seed),
        "indexing_thresholds_version": quality.thresholds_version,
    }


__all__ = ["ABSENT_SIGMA", "ABSENT_WINDOW_FWHM", "DUMMY_SPECIES",
           "absent_reflections", "index_pattern", "seed_widths",
           "structure_from_candidate", "validate_by_pawley", "validation_plan"]
