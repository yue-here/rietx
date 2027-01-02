"""Refinement result schemas."""

from __future__ import annotations

import functools
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, Literal

import numpy as np
from pydantic import Field, PrivateAttr, model_validator

from .._about import DIST_NAME
from .._nearmiss import did_you_mean
from .._norow import no_row
from ..purposes import PURPOSES
from .common import Base, Diagnostic, Mode, Provenance, refuse_retired_scope
from .interval import ParameterInterval
from .parametric import (
    ParametricCoefficient,
    ParametricFormReading,
    ParametricFormTest,
    ParametricValue,
    RefinedParametricEquation,
)
from .pattern import (
    AXIS_UNITS,
    POISSON_FLOOR_COUNTS,
    AxisKind,
    SigmaRule,
    _poisson_where_nonpositive,
)
from .structure import Phase


# ----------------------------------------------------------------------
# The abscissa, written once for the two carriers.
#
# :class:`RefinementResult` and :class:`PatternResult` hold the same pair of
# fields for the reason :class:`~rietx.schemas.pattern.PatternData` holds it:
# a constant-wavelength fit reports degrees and a time-of-flight fit reports
# microseconds, and the two are related by a per-bank DIFC/DIFA/TZERO/DIFB
# calibration a *result* does not carry.  So the discriminator is read off
# which field is set, exactly as ``PatternData`` reads it, and every consumer
# asks rather than assuming.
#
# Three module functions rather than a shared base class, because the derived
# public surface (``tests/api_surface.py``) attributes a member to the class
# that **defines** it: a mixin would put ``axis`` and ``x`` on a private name
# no caller can write, and the manual would document a class nobody has.  The
# reasoning lives here, once; each class declares four short members that call
# these.
# ----------------------------------------------------------------------
def _refuse_two_abscissae(result):
    """Refuse a result carrying both abscissae, and return it otherwise.

    **The one thing refused is "both".**  A pattern must have an abscissa; a
    result need not — a hand-built one, a summary read back without its
    curves, and every construction reporting only parameters and statistics
    carry neither, which is what makes ``None`` the third answer of
    :func:`_axis_of` rather than an impossible state.  Both set is the other
    end, and it is a claim that somebody converted between them.
    """
    if result.two_theta is not None and result.tof is not None:
        raise ValueError(
            "a result carries at most one abscissa, and this one carries both "
            "two_theta (an angle in degrees) and tof (a flight time in "
            "microseconds). The two are related by a per-bank "
            "DIFC/DIFA/TZERO/DIFB calibration this container does not hold, so "
            "a result claiming both would be claiming a conversion nobody "
            "checked. Set the one the fit ran on and leave the other None.")
    return result


def _axis_of(result) -> AxisKind | None:
    """Which abscissa a result carries, or ``None`` for one with no curve.

    Read off which field is set, so it cannot drift from the data — and
    ``None`` is the WP-1076 honest empty state, not a defaulted
    ``"two_theta"`` that would have every curve-less result assert an abscissa
    nobody measured.
    """
    if result.two_theta is not None:
        return "two_theta"
    return "tof" if result.tof is not None else None


def require_two_theta_grid(result, where: str) -> np.ndarray:
    """A result's 2θ grid as float64, refusing a bank's by name.

    For a reader that does arithmetic in degrees: Scherrer widths, a
    wavelength, a satellite radius, a pattern loop.  Empty where the result
    carries no curve, so a ``size`` guard fires as it did when the field's
    default was ``[]`` (``np.asarray(None)`` is a one-element NaN array, and
    #1548's review item 13 found readers running on it).  A time-of-flight
    result raises, naming ``where``: the entry point is constant-wavelength
    only, and an axis-blind reader takes :meth:`RefinementResult.x` instead.
    """
    # ``getattr``: a stand-in carrying only ``two_theta`` (a test's
    # namespace, a hand-built record) is read as the 2θ result it is
    if getattr(result, "tof", None) is not None:
        raise ValueError(
            f"{where} reads a fit's abscissa as 2θ in degrees, and this result "
            f"is a time-of-flight bank's: its abscissa is result.tof, a flight "
            f"time in microseconds. {where} is constant-wavelength only (the "
            f"time-of-flight track, yue-here/rietx issue #193); read result.x() "
            f"for the bank's own axis.")
    return np.asarray([] if result.two_theta is None else result.two_theta,
                      dtype=np.float64)


def one_pattern(result: RefinementResult, where: str, *,
                also: str = "") -> RefinementResult:
    """``result`` as a reader of one pattern's curves and statistics takes it.

    A joint result's own curves mirror pattern 0 and its statistics pool every
    pattern, so read as they stand they put one pattern's curve under another
    number.  Several patterns are refused, naming the view to pass; a joint
    result of one pattern is that pattern's view, and a single fit is itself.
    ``where`` names the entry point, and ``also`` what else the caller must
    pass for that pattern.
    """
    n = len(getattr(result, "patterns", ()))
    if n > 1:
        raise ValueError(
            f"{where} takes one pattern, and this result is a joint fit of {n}: "
            "its own curves are pattern 0's and its Rwp is pooled over all of "
            f"them. Pass result.for_pattern(h){also}, h from 0 to {n - 1}, once "
            "per pattern.")
    return result.for_pattern(0) if n else result


def _x_of(result) -> np.ndarray:
    """Whichever abscissa is set, as float64 — empty where neither is.

    For code that windows, masks, plots or counts channels, where the quantity
    does not matter.  Anything doing *arithmetic* on the axis branches on
    :func:`_axis_of` first, so the wrong one is refused rather than returning
    plausible nonsense — the reason
    :meth:`~rietx.schemas.pattern.PatternData.tt` raises.
    """
    arr = result.two_theta if result.two_theta is not None else result.tof
    return np.asarray([] if arr is None else arr, dtype=np.float64)


class RefinedParameter(Base):
    """One row of :attr:`RefinementResult.parameters`.

    Attributes
    ----------
    path
        The parameter's name, such as ``phases.0.cell.a``.
    value
        The value the fit ended at, in the parameter's own unit.
    stderr
        The esd, widened for neighbouring residuals that rise and fall together.
        ``None`` where the data could not measure one.
    stderr_uncorrected
        The same esd without that widening, as GSAS-II and FullProf print it.
        Compare this one with theirs. ``None`` where ``stderr`` is, and on a result
        from before 1.10.
    vary
        ``False`` marks a row that followed another through a tie. A parameter the
        fit held has no row at all.
    at_bound
        ``True`` where a limit stopped the value and the data still pushed against
        it. ``False`` where none did. ``None`` where that is not known, as on a tied
        row, unless the fit held the tied value on a limit of its own.
    equations
        The names of the equations across patterns that set the value ([Parametric
        refinement](parametric.md)). Empty where none did, and ``None`` on a result
        from before 1.10.
    interval
        The 95 % interval found by refitting at fixed values, given for a magnetic
        moment whose esd leaves out an angle of its direction. ``None`` on other
        rows.

    Notes
    -----
    The membership filter **is the contract** (WP-1003, ratifying 1053): a row
    appears iff the fit could move it — a fixed parameter is *absent*, not
    present with ``vary=False``.  "Could move" is
    ``ParameterTable.moving_paths`` (WP-1999): the free entries, and every
    tied or derived row a free one reaches.  So a tied row whose every source
    is fixed, or held for the stage (WP-1301), is absent with its sources; a
    ``vary=False`` row is always a follower of a free one.  The full table,
    held rows and their reasons included, is
    :meth:`rietx.Refinement.parameters`, which also merges these esds back in.

    **``at_bound`` has three states, and one of them is "nobody looked"**
    (WP-1076).  ``True``/``False`` are answers about a *measured* row;
    ``None`` says this row has no answer, which happens four
    ways: the result was assembled without a guard report (``refine.replay``,
    which is evaluate-only, and any hand-built result); a history step the GUI
    draws again reads its own recorded findings, and where none names a width an
    inequality held (as Γ_G² ≥ 0 holds U, V and W; WP-1990), it does not know; and a **tied** row,
    which is not in the free vector — its value follows its sources, and it reads
    ``True`` only where the fit held it on its own declared bound (WP-1325,
    ``staged.tied_bound_findings``), never ``False``; and a row at a corner where more limits meet than the
    gradient can tell apart, so that the load has no single split between this
    limit and the others (``staged.undetermined_bounds``, issue #2507).  A free scale or width on its floor of 0 is tested
    like any other bound (WP-1938), so an absent phase's scale reads ``True``
    when the data push it onto that floor.  Before WP-1076 the field was
    ``bool = False`` and nothing wrote it, so every row of every result
    asserted "not at a bound" about a parameter no code had looked at.

    **``True`` says the limit carried load, not that the value is near one**
    (WP-1434).  Under the default ``lm`` driver the row is in the driver's
    exact active set: it sits on the limit and the gradient there points out
    of the allowed range (WP-1929).  Under ``trf``, or a system too large for
    an exact step, it must sit within a hundredth of its own esd of the limit
    *and* the residual must still push it outward.  Either way a value resting
    on a limit the fit is not pressing reads ``False`` and there is nothing
    there to widen.  The diagnostic's ``Diagnostic.value`` carries the
    evidence, signed; this flag is the bit.

    **The source is the guard, never a local recomputation.**  The one place
    the bound test happens is :func:`rietx.strategy.staged.bound_findings`,
    whose findings become the ``BOUND_HIT`` and ``FLOOR_HIT`` diagnostics
    (``FLOOR_HIT`` on a floor no wider bound can lower, WP-1929); this flag is
    a projection of that same list onto the rows, so it is ``True`` under
    either code and the two can never disagree.  The diagnostics stay the
    reported channel — the flag exists so that an agent iterating
    ``parameters`` does not have to cross-reference ``diagnostics`` by path.

    **``equations`` names the parametric declarations that set the row** (WP-1325),
    in declaration order, and is empty where none does.  A row is set by an equation
    when one of its coefficients moves it, read off **C** as every hold reads
    it (WP-1342), so a held coefficient still counts.  Three kinds of row are:
    the target in each pattern of the subset, what follows the target there (a
    cubic cell's b and c), and the coefficient's own ``vars.<name>_<j>`` row.
    On a target row the value and esd are the equation's at that pattern's
    coordinates, which can be far tighter than the pattern measures alone, and
    where the pattern cannot see the target they are the equation's alone
    (``PARAMETRIC_TARGET_UNSEEN``).  On a coefficient row they are in the
    table's units, per unit of the *scaled* coordinate, and
    :attr:`RefinementResult.parametric` holds the same coefficient in the
    caller's units.  Two writers: ``JointRefinement._parameters``,
    and ``refine._build_result``, which writes it empty because a single fit
    declares no equation (a chain's rows are its fits').  ``None`` says nobody
    recorded it: a hand-built row, or a result written before schema 0.57,
    when 1.9.0's parametric fits already carried equation-set rows that an empty
    list would have called measured.

    **``interval`` is the profile interval of a moment's modulus beside an
    angle the fit left out of its covariance** (WP-2060).  The stationary-angle
    test (``StageResult.moment_angle_tests``, WP-1929) takes such an angle's
    column out.  The modulus's ``stderr``, kept on the row, then assumes the
    angles sit on the direction, so the fit computes its 95 % profile interval
    (:class:`~rietx.schemas.interval.ParameterInterval`, the answer
    ``Refinement.profile_interval`` returns) and stores it here (ruled by Mike
    on #1075, 2026-11-04).  One writer:
    ``parameter_interval.attach_stationary_intervals``, which ``fit`` and
    ``run_stage`` call after the answer-producing stage.  ``None`` says no
    interval was computed or none is quoted, never that the row needs none:
    the angle itself, whose ``stderr`` is ``None`` too and whose interval
    ``Refinement.profile_interval`` computes on request (WP-2354, ruled by
    Mike on #1075, 2026-12-10; a result 1.10 to 1.14 wrote carries it here, and
    so does an angle under ``MOMENT_ANGLE_FLAT_ROTATION``),
    any other row, a joint fit (which has no profile verb), a package-internal
    trial, a fit cancelled while its intervals ran, a result stored before the
    field, and a modulus whose profile found the data χ² a whole cut below the fit, which
    ``MOMENT_ANGLE_STATIONARY`` reports with the lowest point instead.

    **``stderr_uncorrected`` is the esd other programs print** (WP-2002, B4).
    ``stderr`` carries the Bérar-Lelann factor f for serially correlated
    residuals (``optimize.statistics.berar_lelann_factor``); this is the same
    esd without it, √(χ²_red·(JᵀJ)⁻¹) carried to the row, which is what
    GSAS-II and FullProf report.  It is ``stderr`` divided by the f the solve
    multiplied it by (``LSQOutcome.esd_inflation``), so one fit's rows share
    one ratio and the identity is exact to rounding.  That f is measured on
    the solve's own last residual, and :attr:`Statistics.esd_inflation`
    re-measures it at the result's compile: on 11-BM NAC the two differ by
    0.07 % (Rietveld) and 0.75 % (Le Bail).  So ``stderr / Statistics.esd_inflation`` is close to this
    and not equal to it.  Two writers, each beside ``stderr``:
    ``refine._build_result`` and ``JointRefinement._parameters``; a
    series copies its fits' rows.  ``None`` wherever ``stderr`` is, and on a
    result stored before the field.
    """

    path: str
    value: float
    stderr: float | None = None
    stderr_uncorrected: float | None = None
    vary: bool = True
    at_bound: bool | None = None
    equations: list[str] | None = None
    interval: ParameterInterval | None = None

    def __str__(self) -> str:
        """``path  value(esd)  state`` on one line, so a list of rows reads as
        a table (WP-1545)."""
        from .._display import refined_parameter_text
        return refined_parameter_text(self)


class Statistics(Base):
    """Agreement indices, defined per Toby (2006), Powder Diffraction 21, 67.

    Attributes
    ----------
    rwp
        The weighted profile R factor, the misfit the refinement makes small. It is
        a fraction, so 0.09 is 9 %.
    rp
        The profile R factor without weights, as a fraction. Strong peaks decide it.
    rexp
        The Rwp that counting noise alone would leave, as a fraction. It depends on
        the esds of the data.
    chi2
        The reduced χ², the square of ``gof``. A value of 1 means the misfit is the
        size the esds predict.
    gof
        The goodness of fit, ``rwp`` divided by ``rexp``.
    rwp_background_subtracted
        Rwp with the fitted background taken off the measured and calculated
        patterns. Read it where the background is high, which makes ``rwp`` look
        small.
    rwp_without_phases
        The Rwp of the background fitted alone. A ``rwp`` close to it means the
        phases explain almost nothing. ``None`` where it was not computed, as on a
        joint fit's combined statistics.
    durbin_watson
        About 2 where neighbouring residuals are independent. Well below 2, they run
        together, a sign of misfit that Rwp does not show.
    esd_inflation
        The factor by which each ``stderr`` was widened for neighbouring residuals
        that run together (Bérar and Lelann). Noise alone gives about 1.13.
    n_points
        The number of measured points fitted.
    n_free_parameters
        The number of parameters refined, a Pawley fit's intensities included. Tied
        rows are not counted.
    max_shift_over_esd
        The largest last step of any parameter, as a fraction of its esd. A fit has
        converged at 0.1 or below. ``None`` where no step was measured.

    Notes
    -----
    Per-fit only: ``n_iterations`` is on :class:`~rietx.schemas.sequential.SeriesEntry`
    (a series has one count per pattern, not one pooled figure here), and an
    residual-peak count is the report's — ``FitReport.residual_peaks`` (rows) or
    ``StageReport.n_positive_residual_peaks`` (a count), never here.

    ``rwp_background_subtracted`` re-evaluates Rwp with the background removed
    from both y_obs and y_calc, which Toby recommends as the more meaningful
    number when the background is a large fraction of the signal.

    ``rwp_without_phases`` is the Rwp the declared background reaches with
    no phase in the model (WP-2005): the reference a fit's own ``rwp`` is read
    against, since a background-only fit "can give relatively small χ² or Rwp
    values" (Toby 2006).  A ``rwp`` no lower says the phases explain nothing
    of the pattern.  The two are over the same channels and σ, so
    ``1 - (rwp/rwp_without_phases)**2`` is the share of the background-only
    χ² the phases removed.  The background is refitted from scratch, a
    coefficient the fit held staying held and a bounded one inside its limits;
    declared humps and sharp peaks (``Instrument.extra_components``) stay at
    the fit's values and count with the background.  It is a number
    with no threshold and no finding, printed beside every Rwp a result prints.  Two writers, ``refine._build_result``
    and ``JointRefinement`` per pattern, both through
    ``refine._rwp_without_phases``.  ``None`` where it was not computed: a
    joint fit's pooled statistics (each :class:`PatternResult` has its own), a
    history node, a preview, and a result stored before the field.

    ``esd_inflation`` is the Bérar-Lelann serial-correlation factor, their
    homogeneous correction (Bérar & Lelann, 1991, J. Appl. Cryst. 24, 1,
    § IV) — reported parameter esds have already been multiplied by it.
    Perfectly white residuals still land at ≈1.13, from chance same-sign
    neighbours (``optimize.statistics.berar_lelann_factor``), so a value near
    that is no evidence of correlation; lab data with unmodelled profile
    detail lands near 2-3 (1.93 on the FAP tutorial fit, 2.82 on SRM 660c).
    It is measured on the residual at the values this result reports, while
    the esds carry the factor the solve measured on its own last residual,
    so the two can differ slightly (WP-2002, B4, measured on 11-BM NAC:
    0.07 % on a Rietveld fit, 0.75 % on a Le Bail fit).  The raw χ²·(JᵀJ)⁻¹ esd of a row is
    :attr:`RefinedParameter.stderr_uncorrected`.

    ``max_shift_over_esd`` is McCusker et al. (1999) §7's convergence
    quantity: the largest |Δθᵢ|/esd(θᵢ) over the final accepted step of the
    answer-producing solve, both sides in external parameter units.  Where
    the shift test (``RefinementPlan.shift_over_esd_tol``) ended that solve,
    it is the undamped step the test read there, the next cycle the
    convergence rests on (WP-2317 R6).
    The paper's band — converged when ≤ 0.1
    (``optimize.statistics.MAX_SHIFT_CONVERGED``) — is quoted, never tuned,
    and gates nothing; a TRF solve at ftol 1e-9 satisfies it a fortiori, so
    the information is on the other branch: a stage that stopped on
    ``STAGE_MAX_ITER`` reports how far it was still moving, in esd units.
    ``run_least_squares`` computes it, ``refine`` copies it, nothing else
    derives it (WP-1076).  ``None`` wherever it cannot be measured: no
    accepted step, no esds, or an evaluate-only ``replay``.  A
    joint fit has it too (WP-1341): one shift per column of the
    joint θ against the esd the joint covariance gives that column, so the
    pattern weights change the number and leave its meaning alone
    (``run_multi_least_squares`` computes it).  It is whole-fit, so a
    :class:`PatternResult`'s own statistics leave it ``None`` and
    :meth:`RefinementResult.for_pattern` carries the joint figure onto
    its view, beside the joint stages it prints.
    """

    rwp: float
    rp: float
    rexp: float
    chi2: float
    gof: float
    rwp_background_subtracted: float | None = None
    rwp_without_phases: float | None = None
    durbin_watson: float | None = None
    esd_inflation: float | None = None
    n_points: int
    n_free_parameters: int
    max_shift_over_esd: float | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_identifiability_clause(cls, value: Any) -> Any:
        """Open a document stored while the exchange sentence had a field here
        (WP-1108 to WP-2004).

        The report no longer writes that sentence.  Its numbers are on
        ``FitReport.identifiability.exchanges``, and rebuilding the report
        gives them, so the stored copy is dropped rather than refused under
        ``extra="forbid"``.
        """
        if isinstance(value, dict) and "identifiability_clause" in value:
            value = {k: v for k, v in value.items() if k != "identifiability_clause"}
        return value


class DataSupportShell(Base):
    """One shell of :attr:`DataSupport.shells`: the measured reflections
    between two d limits, and their share of the overlap-corrected count
    (WP-2344).

    ``d_res_low`` and ``d_res_high`` are the largest and smallest d of the
    reflections in the shell, in Å, named as the IUCr core dictionary's
    ``_reflns_shell`` category names them.  ``n_unique_reflections`` counts
    them, as :attr:`DataSupport.n_unique_reflections` counts the whole
    pattern.  ``n_effective_observations`` sums their Altomare et al. (1995)
    fractions, so the shells' values add to
    :attr:`DataSupport.n_effective_observations`, and the ratio of the two
    counts is the shell's mean fraction: 1 where every reflection stands
    alone, falling as overlap sets in.

    Attributes
    ----------
    d_res_low, d_res_high
        The largest and the smallest d of the reflections in the shell, in Å.
    n_unique_reflections
        The number of measured reflections in the shell.
    n_effective_observations
        What those reflections are worth as separate observations once overlap is
        counted. It equals ``n_unique_reflections`` where every one of them stands
        alone.
    """

    d_res_low: float
    d_res_high: float
    n_unique_reflections: int
    n_effective_observations: float


class DataSupport(Base):
    """How many observations the pattern actually holds (WP-1071).

    ``n_points`` on :class:`Statistics` is what the least-squares algorithm
    calls N, and it is not what the data can support.  McCusker, Von Dreele,
    Cox, Louër & Scardi (1999), *J. Appl. Cryst.* **32**, 36-50, §9 is blunt
    about the consequence: "the Rietveld algorithm will allow many more
    parameters to be refined than the data can actually support (because
    mathematically the number of observations is the number of steps in the
    profile), so the user has to intervene with common sense."  Only the
    integrated intensities of individual reflections are unique observations,
    and the paper's band on the ratio is "at least three and preferably five".

    **Evidence, gating nothing.**  Both counts are reported and neither
    refuses anything: this is the coarse number a reader checks first, and
    the sharp per-parameter question is
    :class:`Identifiability`'s — the Gram-condition soft modes and the
    exchangeability scan answer *which* parameter is unsupported, where this
    answers *how many* the pattern can carry at all.  Neither claims the
    other's job.

    ``n_unique_reflections`` counts orbit representatives (so a Laue orbit is
    one reflection, and the Kα2 companion of a line is not a second one),
    summed over every phase, restricted to those actually measured — a fitted
    channel within half the reflection's own FWHM of its position, on **any**
    emission line.  Half a FWHM rather than the range ends because that is the
    criterion the excluded regions and the two edges both answer at once: a
    reflection whose top falls in an excluded gap was not observed, however
    far inside ``two_theta`` it sits (WP-1033's fitted-mask rule one rank
    down), and a reflection just past the top edge whose peak is half measured
    was.  It is the **raw** count, and it over-counts by construction: two
    reflections at one 2θ are one observation.

    ``n_structural_parameters`` counts the free parameters §9 is about — the
    ones that move an atom (coordinate DOFs, occupancies, Biso, ADP DOFs).
    A free parameter counts when it is an atom entry (``phases.*.atoms.*``)
    or reaches one: a mode amplitude, a named variable ``vars.X`` tied to an
    atom entry, a rigid body's origin, rotation and twists (WP-2067,
    :func:`~rietx.optimize.statistics.structural_free_paths`).  Cell, zero,
    profile, background, scale, preferred orientation and extinction are
    excluded: they are determined by peak positions and shape rather than by
    the integrated intensities being counted here, and the cell stays out
    when a rigid body reads it to place its atoms.  The complement is
    ``Statistics.n_free_parameters − n_structural_parameters`` — not repeated
    as a field, because that count already has an authority.

    ``n_effective_observations`` is that count corrected for overlap —
    Altomare, Cascarano, Giacovazzo, Guagliardi, Moliterni, Burla & Polidori
    (1995), *J. Appl. Cryst.* **28**, 738-744, which McCusker §9 names as the
    way to make the estimate.  Each reflection contributes the fraction of its
    own area on which no overlapping reflection stands higher, so an isolated
    line counts 1 and an exactly coincident pair counts 1 between them.  The
    method and its three caveats — including the paper's own "may not have a
    rigorous basis", which McCusker quotes — are in
    :func:`~rietx.optimize.statistics.effective_observations`.  It is a
    **float**, because a partly resolved pair is worth more than one
    observation and less than two, and that is the whole content of the number.

    ``observations_per_parameter`` and
    ``effective_observations_per_parameter`` are the two ratios, both
    ``None`` when no structural parameter is free (a Le Bail or Pawley fit,
    or a profile-only stage), where the ratio is not undefined so much as not
    about anything.  **The effective ratio is the one the paper's band is
    about**; the raw one is its upper bound, and the two are reported together
    because their *gap* is the pattern's overlap.

    ``shells`` says where in d that gap opens (WP-2344).  The measured
    reflections, sorted by d, are cut into
    :data:`~rietx.optimize.statistics._DATA_SUPPORT_SHELLS` shells of equal
    count, largest d first, each a :class:`DataSupportShell` carrying both
    counts.  A shell whose two counts agree holds reflections that stand
    alone; the effective count falls behind as overlap sets in.  The fraction
    compares intensities, so a weak reflection beside a much stronger one
    lowers its shell too, and an exact coincidence (a cubic cell's
    (300)/(221)) lowers it however sharp the peaks are.  It names no single
    d and cuts no data: which shells a solve or an extraction should trust is
    the reader's call.  ``None`` where ``n_effective_observations`` is.

    Attributes
    ----------
    n_unique_reflections
        The number of reflections measured, over all phases. A reflection counts
        once, whichever emission lines show it. It counts where a fitted channel
        holds the top of its peak.
    n_effective_observations
        The same count, with overlapping reflections worth less than one each.
        ``None`` where no reflection was measured.
    n_structural_parameters
        The number of free parameters that set an atom's position, occupancy,
        displacement or moment. Cell, scale, profile and background parameters are
        not counted.
    observations_per_parameter
        ``n_unique_reflections`` over ``n_structural_parameters``. ``None`` where no
        structural parameter was free.
    effective_observations_per_parameter
        ``n_effective_observations`` over ``n_structural_parameters``. McCusker et
        al. (1999) ask for at least 3, and prefer 5. ``None`` where no structural
        parameter was free or no reflection was measured.
    shells
        The two counts by range of d, the largest d first. Each shell holds about
        the same number of reflections. ``None`` where ``n_effective_observations``
        is.
    """

    n_unique_reflections: int
    n_effective_observations: float | None = None
    n_structural_parameters: int
    observations_per_parameter: float | None = None
    effective_observations_per_parameter: float | None = None
    shells: list[DataSupportShell] | None = None


class CorrelationPair(Base):
    """One entry of the worst-|ρ| list (WP-1056).

    ``rho`` is the signed correlation from the solver's final undamped
    Jacobian, with any direction the Jacobian cannot resolve projected out
    (WP-2050, :func:`~rietx.optimize.statistics.resolved_correlation`).  It is
    the matrix the ``HIGH_CORRELATION`` guard read, less the pairs of
    a parameter with no esd (:class:`CorrelationMatrix`); the list is ordered worst first.

    Attributes
    ----------
    path_a, path_b
        The dot-paths of the two parameters.
    rho
        The correlation between them, from -1 to 1.
    """

    path_a: str
    path_b: str
    rho: float


class CorrelationMatrix(Base):
    """The full parameter correlation matrix at the answer (WP-1990).

    ``paths`` are the free parameters in table order; ``lower`` is the
    matrix's lower triangle, diagonal included, packed row by row:
    ρ(0,0), ρ(1,0), ρ(1,1), ρ(2,0), … — P(P+1)/2 entries for P paths.  It is
    the solver's final matrix, with any direction the Jacobian cannot resolve
    projected out (WP-2050,
    :func:`~rietx.optimize.statistics.resolved_correlation`), and the one the
    ``HIGH_CORRELATION`` guard thresholds at the answer.  A pair in
    ``top_correlations`` is its entry bit for bit.  A staged fit's
    ``HIGH_CORRELATION`` row keeps the worst |ρ| of any stage that flagged the same
    parameters, so its value can be above the entry.  A row over three or more parameters names the group and
    its range of |ρ| (WP-1460), and each pair's own ρ is read here.

    ``None`` is a pair the data does not determine: one parameter lies on a
    direction the data does not resolve, or moves no channel, and the other
    does not.  A parameter with no esd has ``None`` against every other one.
    That is one on a direction the covariance discarded, which
    ``FLAT_DIRECTION`` (with the solver's ρ) or
    ``COVARIANCE_DIRECTION_DISCARDED`` names; a cell parameter that the last
    stage put back after its final solve (``StageResult.cell_reset``); and a
    Stephens coefficient whose esd a floor sets
    (``STEPHENS_ESD_UNAVAILABLE``).  A cell parameter put back and held for a
    second solve has no row.

    Three cases keep a number that is no measurement.  Two parameters of one
    unresolved direction the covariance kept have the solver's ρ, near ±1.  A
    pair with a magnetic moment in it keeps the solver's ρ whatever its esds.
    An exact direction whose columns are less accurate than the cut assumes
    reads as resolved (zincite's width triple, ``statistics.resolved_correlation``).
    A Pawley fit's matrix is read against the whole solve, its intensities
    included.

    ρ rather than the covariance, because it is unitless and χ²_red and the
    Bérar-Lelann factor cancel in it.  It is carried on the result only,
    never on a history node: at P = 300 the triangle is 45 150 numbers,
    about 120 history nodes' worth (WP-1990's storage measurement).

    On a joint fit's :meth:`RefinementResult.for_pattern` view the matrix
    covers that pattern's own rows and the shared ones, spelled as the view's
    ``parameters`` are.  A pair with another pattern's own row, and the
    ``where`` of any diagnostic that keeps the ``pattern.<h>.`` spelling, is
    looked up on the joint result's matrix, not the view's.

    Attributes
    ----------
    paths
        The dot-paths of the free parameters, in the order of the matrix's rows.
    lower
        The correlations from -1 to 1, as the matrix's lower triangle with its
        diagonal, one row after another. ``rho()`` reads one pair and ``matrix()``
        gives the whole array. ``None`` marks a pair that the data does not
        determine, such as a parameter with no esd beside any other.
    """

    paths: list[str]
    lower: list[float | None]

    @model_validator(mode="after")
    def _triangle_fits(self) -> CorrelationMatrix:
        n = len(self.paths)
        if len(self.lower) != n * (n + 1) // 2:
            raise ValueError(
                f"a packed lower triangle over {n} paths holds {n * (n + 1) // 2} "
                f"entries, not {len(self.lower)}")
        return self

    @classmethod
    def from_square(cls, paths: list[str], matrix) -> CorrelationMatrix:
        """Pack a P×P matrix over ``paths``; ``nan`` becomes ``None``.

        Each entry ρ(i, j), i ≥ j, is read from ``matrix[j, i]``, the upper
        half: a correlation formed in floating point is symmetric only to an
        ulp or so, and the upper half is the one the guard and
        :func:`~rietx.optimize.identifiability.top_correlations` read, so a
        pair quoted there is this entry bit for bit."""
        m = np.asarray(matrix, dtype=float)
        n = len(paths)
        if m.shape != (n, n):
            raise ValueError(f"a {m.shape} matrix over {n} paths")
        rows, cols = np.tril_indices(n)
        return cls(paths=list(paths),
                   lower=[float(v) if np.isfinite(v) else None
                          for v in m[cols, rows]])

    def matrix(self) -> np.ndarray:
        """The symmetric P×P array, ``nan`` where a pair is not determined."""
        n = len(self.paths)
        out = np.empty((n, n))
        rows, cols = np.tril_indices(n)
        vals = np.array([np.nan if v is None else v for v in self.lower], dtype=float)
        out[rows, cols] = vals
        out[cols, rows] = vals
        return out

    def rho(self, path_a: str, path_b: str) -> float | None:
        """ρ between two free paths, ``None`` where the data does not
        determine it.  Raises ``KeyError`` naming a path that is not one of this
        matrix's paths."""
        try:
            i, j = self.paths.index(path_a), self.paths.index(path_b)
        except ValueError:
            missing = path_a if path_a not in self.paths else path_b
            raise KeyError(f"{missing!r} is not one of this matrix's paths") from None
        if i < j:
            i, j = j, i
        return self.lower[i * (i + 1) // 2 + j]


class SoftMode(Base):
    """One near-null direction of the scale-normalised normal matrix.

    WP-1056.  Watkin, 2008, J. Appl. Cryst. 41, 491 §3.8 — the informative
    object is the *combination*, not the pair; Prince, *Mathematical
    Techniques* 3rd ed. ch. 8 — remedies are "linear combinations of
    parameters that are approximately eigenvectors of the Hessian matrix".

    ``eigenvalue`` is of ĴᵀĴ with every column normalised to unit length, so
    it is dimensionless and transform-independent: for a single pair with
    correlation ρ it equals 1 − |ρ| (Prince's "worthwhile at |ρ| > 0.95" is
    eigenvalue < 0.05), and 0 is exact degeneracy.  ``loadings`` are the
    components of the unit eigenvector with |v| ≥ 0.1, keyed by path, sign
    canonicalised so the largest component is positive; 1 − Σ loading² is the
    share the listing leaves out.  The three softest modes are carried
    whatever their eigenvalues, softest first, so every mode left out is
    stiffer than the last one here.  Near 0 the named parameters trade freely,
    and their separate esds are not independent.

    Attributes
    ----------
    eigenvalue
        How firmly the data holds this combination of parameters. It has no unit. 0
        means the data does not hold it at all. For two parameters alone it is 1
        less the size of their correlation.
    loadings
        The parameters in the combination and the weight of each, by dot-path. The
        signs say which move together and which move against each other. A weight
        below 0.1 in size is left out.
    """

    eigenvalue: float
    loadings: dict[str, float] = Field(default_factory=dict)


class ExchangeRow(Base):
    """How well the fitted parameters can imitate one held parameter.

    WP-1056.  ``r2`` is the block projection R² of the held parameter's Jacobian
    column — evaluated at the converged values with the candidate freed on a
    copy of the vary set, never refined — onto the span of the free columns:
    R² → 1 means the data cannot distinguish freeing it from what was
    fitted (Prince ch. 8: dropping a correlated variable leaves the fit
    unchanged and the survivors' apparent precision illusory).  **R² alone
    is a design-matrix property of the sampled range and fires on clean fits
    too** (measured 0.999945 on the E2 fixture *and* its clean reference);
    the discriminating half — is anything significant riding the exchange —
    is the report's, from the fitted partners' values and esds.

    ``partners`` are the scale-free loadings of the held column's
    least-squares reconstruction in the free span (|loading| ≥ 0.05 kept,
    signed): the paths whose fitted values absorb the held parameter's
    signature, magnitudes in units of the held column's norm.  Correlated
    partners cancel, so one can pass 1.

    Attributes
    ----------
    held
        The dot-path of the parameter that was held.
    r2
        How much of its effect on the pattern the free parameters can imitate, from
        0 to 1. Near 1, freeing it would hardly improve the fit.
    partners
        The free parameters that would imitate it, by dot-path, and how much of its
        effect each supplies. A value can be larger than 1 where two partners work
        against each other. A value below 0.05 in size is left out.
    """

    held: str
    r2: float
    partners: dict[str, float] = Field(default_factory=dict)


class Identifiability(Base):
    """Degeneracy evidence measured on the **final Jacobian** (WP-1055/-1056).

    This carrier exists because these statistics cannot be recovered from a
    stored result.  J is an N×P array that is never serialized (a history node
    stores state, not curves), so a result read back from a file has only what
    was screened when it was made — unlike Rwp or a residual, which any
    consumer can recompute from the arrays already here.  A window that moves
    to a history step has the step's state and the pattern, so it takes the
    Jacobian again and screens that (WP-1990).

    It arrived **additive and defaulted**, which under the rule of the day left
    ``SCHEMA_VERSION`` where it was — the events rule of WP-1043 one rank over,
    a new field on an existing shape not being a new shape.  **That is no
    longer the rule.**  Since WP-1117 the only question is whether a consumer
    could *notice*, and a new field on a result is noticeable, so an addition
    of this shape now bumps the version like any other: the notes for
    :data:`~rietx.schemas.common.SCHEMA_VERSION` in ``docs/contracts/schema.md``
    are the changelog, and three of them are additive defaulted fields.  Corrected here rather than
    deleted because this is the sentence that talked a later reader out of a
    bump it owed.

    ``background_absorption`` maps each screened structural path to the block
    projection R² of its Jacobian column onto the background column span
    (:func:`~rietx.optimize.statistics.background_absorption`).  **Every**
    screened pair is here and no threshold reads one (WP-2005); the report's
    background section quotes these numbers.

    ``top_correlations``, ``soft_modes`` and ``exchangeability`` (WP-1056) are
    the parameter-space evidence measured at the same point, by
    :mod:`~rietx.optimize.identifiability`: the worst pairwise correlations
    with their paths, the softest modes of the scale-normalised normal matrix
    as named combinations, and the held-parameter exchangeability scan.  All
    three are carried as evidence on the same terms as the absorption table —
    numbers, not verdicts; thresholds live in the report.

    This answers **which** parameter the data cannot support;
    :class:`DataSupport` answers **how many** the pattern can carry at all,
    from the reflection count rather than from the Jacobian.  Neither claims
    the other's job, and the coarse number is the one a reader checks first.

    Empty ⇔ nothing was measurable: fewer than two free parameters, no
    Jacobian retained by the solver, or no pair/candidate to project.  Absent
    (``None`` on the result) ⇔ nothing measured it — a ``replay`` of a
    history node (evaluate-only, no solve), or a step whose recorded esds its
    Jacobian does not reproduce.  Where only some of them come back, the three
    absorption tables keep the rows that rest on those, and the other three
    are empty.  Read ``None`` as "not measured here", never as "no
    degeneracy".

    A joint fit (WP-1341) screens each pattern's own rows, so its
    ``background_absorption``, ``extra_peak_absorption`` and
    ``roughness_absorption`` keys are
    ``pattern.<h>.``-scoped, shared paths included, and
    :meth:`RefinementResult.for_pattern` hands one pattern's view its own
    rows, unscoped: a declared peak is one instrument's (WP-2028).
    ``top_correlations`` and ``soft_modes`` are measured on the joint matrix,
    the one that was solved, and named by the joint paths (shared bare, a
    pattern's own ``pattern.<h>.``); a view keeps each entry that touches its
    own rows or a shared one, whole, its own rows unscoped, and drops one made
    only of other patterns' own rows.  ``correlation`` is the joint solve's
    whole matrix (WP-1990), and a view carries its block over its own and the
    shared rows.  ``exchangeability`` stays empty on a joint fit: not measured,
    the same reading as ``None``.

    Attributes
    ----------
    background_absorption
        For each free scale, occupancy and displacement parameter, how much of its
        effect the free background could imitate, from 0 to 1, by dot-path. A
        declared broad hump counts as background. Empty where the background or all
        of those parameters were held.
    extra_peak_absorption
        The same share for the declared sharp peaks. Empty where no parameter of
        such a peak was free, or where every scale, occupancy and displacement
        parameter was held.
    roughness_absorption
        How much of each surface roughness parameter the displacement parameters
        could imitate, and the other way round, from 0 to 1. The part that the scale
        and the background take is removed first. Empty where either kind was not
        free.
    top_correlations
        The five pairs of parameters with the largest correlations, the largest
        first. Empty where fewer than two parameters were free or the fit gave no
        covariance, and for a history step whose esds could not all be worked out
        again.
    soft_modes
        The three combinations of parameters that the data holds least firmly, the
        softest first. A fit that gave no covariance can still have them. Empty where
        fewer than two free parameters change the pattern, and for a history step
        whose esds could not all be worked out again.
    exchangeability
        One row for each zero, sample offset, cell, scale, Biso or profile width
        parameter that was held, saying what could stand in for it. Empty where none
        was held, where fewer than two parameters were free, for a joint fit, and
        for a history step whose esds could not all be worked out again.
    correlation
        The whole matrix that ``top_correlations`` is taken from. ``None`` where
        fewer than two parameters were free or the fit gave no covariance, and for a
        history step whose esds could not all be worked out again.
    """

    background_absorption: dict[str, float] = Field(default_factory=dict)
    #: The same statistic asked of the component seam's *other* member
    #: (WP-1103): R² of each screened structural column on the span of the
    #: **declared sharp peaks**.  Evidence only: no threshold fires on it.
    #:
    #: The two tables **partition** the declared components: a component is in
    #: one block or the other, never both, by its declared aggregate.  Empty
    #: when no peak component is declared or freed.
    extra_peak_absorption: dict[str, float] = Field(default_factory=dict)
    #: R² between surface roughness and the displacement parameters
    #: (:func:`~rietx.optimize.statistics.roughness_absorption`, WP-2005),
    #: once the scale and the background have taken what they can: each
    #: roughness parameter on the displacement block's span, and each
    #: displacement parameter on the roughness block's.  Evidence only, with
    #: no threshold; the esd of either already carries the overlap.  Empty
    #: when no roughness parameter, or no displacement parameter, is free.
    roughness_absorption: dict[str, float] = Field(default_factory=dict)
    top_correlations: list[CorrelationPair] = Field(default_factory=list)
    soft_modes: list[SoftMode] = Field(default_factory=list)
    exchangeability: list[ExchangeRow] = Field(default_factory=list)
    #: The whole matrix ``top_correlations`` is cut from (WP-1990).  ``None``
    #: where it was not measured: fewer than two free parameters, a covariance
    #: that could not be computed, or a history step whose esds could not be
    #: computed again.  A joint multi-pattern fit carries the joint
    #: solve's matrix, over the joint free paths, resolved as a single fit's
    #: is; :meth:`RefinementResult.for_pattern` hands each view its own
    #: block, unscoped.  Export it with
    #: :func:`rietx.io.exporters.write_correlation_table`.
    correlation: CorrelationMatrix | None = None


class PhaseQuantity(Base):
    """One phase's quantitative-analysis row (Hill & Howard, 1987).

    ``cell_mass`` (= Z·M) and ``cell_volume`` are the unambiguous quantities;
    ``z`` and ``molar_mass`` are the best-effort integer-formula-unit split
    (``z = 1``, ``molar_mass = cell_mass`` when the composition does not reduce
    to integers under refined occupancies).  ``weight_fraction`` never depends
    on that split.

    The microabsorption fields are filled only when the Brindley correction
    ran (every phase carried a ``particle_radius_um``).  ``weight_fraction``
    always stays the *uncorrected* Hill-Howard number — the correction is
    reported alongside, never silently substituted.  ``weight_fraction_stderr``
    belongs to the uncorrected fraction; the corrected one inherits the
    systematic uncertainty of the user-supplied radii, which dominates and is
    not statistical.  ``mu_r`` is the phase's µ·R (dimensionless, R = particle
    radius): Brindley's spherical-particle treatment is derived for the
    fine/medium powder regime µ·D ≤ 0.1 (D = 2R), i.e. µ·R ≤ 0.05 — beyond
    that the number travels with the answer so the fence diagnostic can point
    at it.

    ``weight_fraction`` is ``None`` for a phase with no reflection in the
    fitted range (WP-1958): its scale is the value handed in, so a number read
    off it would be the caller's start.  Absent rather than zero, the rule its
    esd already followed; :attr:`QuantitativePhaseAnalysis.unmeasured_phases`
    names it.  So is a phase fitted by Pawley (WP-2321), whose scale is fixed
    and whose Z·M·V no structure gives.

    ``element_counts`` is the cell's composition at the refined occupancies:
    atoms per unit cell (occupancy × site multiplicity, summed by element
    symbol), the counts ``cell_mass`` was weighed from.  It is the refined
    model's composition, never a declared or nominal one.  ``None`` on a row
    no QPA pass wrote (an older document).

    A phase that states a cell and no atoms has no composition: it has no
    fraction, and ``cell_mass``, ``zmv``, ``z``, ``z_source``, ``molar_mass``
    and ``element_counts`` are ``None``.

    **Mole fractions** (WP-1340), on two bases that each say which in their
    name.  ``mole_fraction`` is per **unit cell**, from S·V renormalised over
    the measured phases, so it needs no formula unit and is reported wherever
    ``weight_fraction`` is, except on every row where a calibrated phase is
    measured beside another phase (the last sentence below).  ``mole_fraction_formula_unit`` is per **formula
    unit**, from Z·S·V, and is reported only when every measured phase's Z is
    established: otherwise it is ``None`` on every row, since one phase on the
    per-cell basis spoils the comparison for all of them, and
    :attr:`QuantitativePhaseAnalysis.formula_unit_withheld` says which phase.
    ``z_source`` is where this row's ``z`` came from: ``"composition"`` (every
    site full or empty and the occupancy-weighted counts reduce to integers),
    ``"declared"`` (``Phase.formula_units``, the caller's claim, which
    ``molar_mass`` then follows), or ``"unresolved"`` (a mixed or partly
    occupied site, or counts that do not reduce: ``z`` is then 1, the whole
    cell, or the GCD of counts that happen to be whole, and in neither case a
    formula unit).  ``mole_fraction`` counts cells, so it is the mol % of
    formula units only where every phase's cell holds the same number of them.  ``None`` on a result stored before the field and on a calibrated
    phase (below).  Both
    esds go through the correlated scale block as σ(W) does, and are ``None``
    wherever σ(W) is, and also where the molar basis is absent (a massless
    phase, or Σ S·V ≤ 0).  The number divides weight by the cell mass, so it
    has W's scope: the modelled crystalline content.  Both are on the
    uncorrected basis: no Brindley-corrected mole fraction is reported beside
    ``weight_fraction_corrected``.  A phase whose cell has
    no mass (every site empty) has W = 0 but no mole fraction on either
    basis: its cell count rides a scale the data cannot move.  Its basis
    withholds nothing, being out of both sums.  ``z`` from the composition is
    the GCD of the integer counts, the reduced formula (benzene's Z = 4 cell
    reads z = 24, CH), so the per-formula-unit column counts reduced formula
    units unless a ``Phase.formula_units`` says otherwise.  A phase holding a
    calibrated cell mass (PONKCS, WP-2321) has ``z``, ``z_source`` and
    ``molar_mass`` ``None`` and counts no cells, so a fit holding one reports
    no mole fraction on either basis, for any phase, and
    :attr:`QuantitativePhaseAnalysis.formula_unit_withheld` names it.  A
    calibrated phase measured alone is 100 % of the phases seen, as an
    ordinary one is, and reads 1.0 on both bases with nothing withheld.

    Attributes
    ----------
    name
        The name of the phase.
    weight_fraction
        Its weight fraction, from 0 to 1, of the phases that have one. ``None``
        where the pattern does not measure it: no reflection in the fitted range, a
        scale that the last stage held, or no known cell mass.
        ``QuantitativePhaseAnalysis.unmeasured_phases`` lists such phases.
    weight_fraction_stderr
        That fraction's esd. A scale that the last stage did not refine adds nothing
        to it, and ``conditional_on`` lists that scale on its own phase's row.
        ``None`` where the fraction is, where the fit refined no scale or gave no
        esds, where the data did not measure a refined scale, and where only this
        phase of several has a fraction. It is 0 for the only phase of a model,
        whose fraction is always 1.
    mole_fraction, mole_fraction_stderr
        The phase's mole fraction counted in unit cells, from 0 to 1, and its esd.
        ``None`` where the weight fraction is, where the cell has no mass, where a
        phase with a calibrated cell mass is measured beside another, and where a
        negative scale leaves no positive total. The esd is also ``None`` where
        ``weight_fraction_stderr`` is.
    mole_fraction_formula_unit, mole_fraction_formula_unit_stderr
        The same counted in formula units. ``None`` also where some phase's number
        of formula units in the cell is not known.
        ``QuantitativePhaseAnalysis.formula_unit_withheld`` names it.
    weight_fraction_calibration_stderr
        The part of the fraction's esd that comes from calibrated cell masses, which
        ``weight_fraction_stderr`` leaves out. ``None`` where the weight fraction
        is, where no measured phase has a calibrated mass, where a calibration gave
        no esd, and where only this phase of several has a fraction.
    scale
        The scale of the phase that the fraction was formed from.
    z
        The number of formula units in the cell. ``None`` for a phase with a
        calibrated cell mass or no atoms.
    z_source
        Where ``z`` came from. ``composition`` means the atoms in the cell, and
        ``declared`` means ``Phase.formula_units``. ``unresolved`` means a site is
        mixed or partly occupied, or the atoms do not add up to whole formula units.
        Do not read ``z`` as a formula unit then. ``None`` where ``z`` is.
    molar_mass
        The mass of one formula unit, ``cell_mass`` over ``z``, in g/mol. ``None``
        where ``z`` is.
    cell_mass
        The mass of the atoms in the unit cell, in g/mol, or the calibrated value.
        ``None`` for a phase with no atoms.
    cell_volume
        The volume of the unit cell, in Å³.
    zmv
        ``cell_mass`` times ``cell_volume``, in g·Å³/mol. The weight fraction is
        proportional to ``scale`` times this. ``None`` where ``cell_mass`` is.
    element_counts
        The number of atoms of each element in the unit cell, at the refined
        occupancies. Empty for a calibrated phase. ``None`` for a phase with no
        atoms, and in a file from a release that did not record it.
    cell_mass_calibration
        The record of the calibration that gave ``cell_mass``. ``None`` where the
        mass comes from the atoms.
    weight_fraction_corrected
        The weight fraction after the Brindley correction for microabsorption, from
        0 to 1. ``None``, as are the four fields below, where the correction did not
        run.
    brindley_tau
        The phase's particle absorption factor τ, which divides its weight fraction.
    mu_cm
        The phase's linear attenuation coefficient µ at the first wavelength, in
        cm⁻¹.
    mu_r
        µ times the particle radius. The correction holds up to 0.05.
    particle_radius_um
        The particle radius you gave, in µm.
    support_sigma
        How many esds from zero the phase's scale is. Near zero, the pattern cannot
        tell whether the phase is there. Where ``conditional_on`` lists the scale,
        this reads the scale the data would give and says nothing about the value
        used. ``None`` where no fit measured it, as from ``Refinement.qpa``.
    conditional_on
        The phase's dot-paths that the last stage held or left on a limit, and its
        scale where that stage did not refine it. The fraction depends on their
        values, and no esd covers an error in them. An empty list means there were
        none. ``None`` means nobody looked, as in ``Refinement.qpa``.
    """

    name: str                                       # matches Phase.name / ticks key
    weight_fraction: float | None                   # W over the measured phases; None: unmeasured (WP-1958)
    weight_fraction_stderr: float | None = None     # σ(W); None if scale esds absent
    # -- mole fractions (WP-1340); None where weight_fraction is, or withheld --
    mole_fraction: float | None = None              # per unit cell: S·V renormalised
    mole_fraction_stderr: float | None = None       # its σ, through Cov(S)
    mole_fraction_formula_unit: float | None = None  # per formula unit: Z·S·V; None unless every Z is established
    mole_fraction_formula_unit_stderr: float | None = None
    #: the esd W takes from calibrated cell masses (PONKCS, WP-2321), which
    #: ``weight_fraction_stderr`` leaves out: σ(c)/c propagated through
    #: ZMV = c·V (``optimize.qpa.calibration_shares``).  Every measured phase of
    #: a fit holding a calibrated phase carries one, since the constant reaches
    #: each fraction through the sum; ``None`` where no calibrated phase is
    #: measured or its calibration recorded no esd.
    weight_fraction_calibration_stderr: float | None = None
    scale: float                                    # S (refined phases.{i}.scale)
    z: int | None = None                            # formula units per cell (display)
    z_source: Literal["composition", "declared", "unresolved"] | None = None
    molar_mass: float | None = None                 # M, g/mol per formula unit
    cell_mass: float | None                         # Z·M, g/mol per unit cell; None: no atoms
    cell_volume: float                              # V, Å³
    zmv: float | None                                # cell_mass · V
    #: atoms per unit cell by element symbol at the refined occupancies;
    #: written by ``optimize.qpa.compute_qpa`` from the Z·M·V pass, None on a
    #: row it did not write
    element_counts: dict[str, float] | None = None
    #: how a phase holding extracted intensities got its cell mass (PONKCS,
    #: WP-2321): the calibration's own record, copied from
    #: ``ExtractedIntensities.calibration`` by ``optimize.qpa.compute_qpa``.
    #: ``None`` where the cell mass is summed from the atoms.
    cell_mass_calibration: str | None = None

    # -- Brindley microabsorption (WP-0305); None unless the correction ran --
    weight_fraction_corrected: float | None = None  # W/τ, renormalised
    brindley_tau: float | None = None               # τ((µ_p − µ̄)·R_p)
    mu_cm: float | None = None                      # µ_p at the primary λ, 1/cm
    mu_r: float | None = None                       # µ_p·R_p (fence: ≤ 0.05)
    particle_radius_um: float | None = None         # R_p as supplied, µm

    # -- what the fraction rests on (WP-2073); None where unmeasured --
    #: How many esds from zero the phase's scale is, the one number the support
    #: hold and ``PHASE_UNCONSTRAINED`` decide on (the scale over its esd
    #: against counting noise, or the screen ``‖y_p/σ‖₂`` where that is already
    #: lower: at most that many σ either way).  Beside a phase fitted by Pawley
    #: the esd lets the Pawley intensities move too, so a phase wholly under
    #: their lines reads low, in the specimen or not.  Written for every phase of a
    #: Rietveld fit, whether or not the finding fired, so a reader of
    #: ``result.qpa`` alone sees it.  A projection of that test, never a second
    #: one, pinned equal to it as ``RefinedParameter.at_bound`` is pinned to
    #: ``bound_findings``.  On a joint fit a ``PatternResult.qpa`` row carries
    #: its own histogram's reading, the scale that row's fraction is formed
    #: from; the joint ``PHASE_UNCONSTRAINED`` decides on the largest of them
    #: over the histograms, so one row may read low while no finding fires.
    #: A history step drawn again gives the threshold itself for a phase its fit
    #: held as unseen on a reading no node keeps, since it was under that.
    #: Where the answer did not refine the scale (``conditional_on`` names it),
    #: this reads the scale the data would give, never the value the fraction
    #: is formed from (WP-2320), so a high reading says nothing for that value.
    #: ``None`` where no fit measured it (``Refinement.qpa``).
    support_sigma: float | None = None
    #: The phase's paths its fraction is conditional on at the answer: held at a
    #: handed-in value by the answer stage (``StageResult.held``, including the
    #: scale–B hold's columns) or on a bound (``BOUND_HIT``; not
    #: ``FLOOR_HIT``, a width on its zero floor being the correction off).
    #: The phase's own ``scale`` is listed wherever the answer did not refine
    #: it: a user's hold, ``vary=False``, or a plan that never freed it or turned
    #: it off again.  A scale tied to a refined one is not listed, since the fit
    #: moved it; the ratio is the tie's own.  An unrefined scale enters
    #: every phase's fraction, since they sum to one, and no fraction's esd
    #: carries an error for it; it is named on its own phase's row alone.  No
    #: scale is listed on a row with no fraction, nor for the only phase
    #: quoted one, which is 100 % whatever its scale.  Another path the caller
    #: held (a cell, an occupancy) is not listed: it is on the parameter table.
    #: ``[]`` is a measurement: the stage held none of the phase's paths, none
    #: was on a bound, and no scale is one to list.  ``None`` is none made
    #: (``Refinement.qpa``, a replay with neither a guard nor a stage record, or
    #: a history step drawn again where a free column has no esd and nothing says
    #: why, WP-1990).
    conditional_on: list[str] | None = None


class MicroabsorptionCorrection(Base):
    """Mixture-level record of the Brindley correction (Brindley, 1945).

    ``mu_mean_cm`` is the volume-weighted mean attenuation of the *solid*
    crystalline mixture at the correction's fixed point (porosity is not
    modelled; the solid average is the conservative choice).  ``wavelength``
    is the primary emission line the attenuation was evaluated at — µ ∝ λ³
    makes the Kα₂ difference sub-percent in µ and smaller still in τ.

    Attributes
    ----------
    method
        The expression used, Brindley's for spherical particles.
    wavelength
        The wavelength the attenuation was looked up at, the primary emission
        line's, in Å.
    mu_mean_cm
        The mean linear attenuation coefficient of the solid mixture, weighted by
        volume, in 1/cm. Pores between the particles are not counted.
    """

    method: Literal["brindley_sphere"] = "brindley_sphere"
    wavelength: float                               # Å, primary emission line
    mu_mean_cm: float                               # µ̄ of the solid mixture, 1/cm


class AbsorptionCorrection(Base):
    """Record of the specimen absorption applied (cylinder or flat plate).

    WP-0501 added the cylinder and WP-0508 the flat plate.  Present only for Rietveld fits that actually carried a specimen dimension.
    ``method`` says which geometry's expression ran; ``mu_r`` carries the
    dimensionless µ·(length) in every case — the capillary radius for
    ``rouse_cylinder``, the specimen thickness for the two flat-plate cases —
    and ``mu_r_source`` says whether it was given or estimated from
    composition × packing × that length.

    ``equivalent_delta_biso`` is the point of the whole correction, and for the
    cylinder it is the *only* point: the Rouse transmission factor is exactly a
    constant times exp(c·sin²θ), so applying it is an exact reparameterisation
    of the phase scale and the displacement parameters and Rwp does not change.
    What changes is that a Biso refined *without* it comes back low by this
    much (Å²) — positive means "add this to recover the unbiased value".

    The flat-plate cases are **not** exactly reparameterisable, and that makes
    their ``equivalent_delta_biso`` a **lower bound** rather than the answer: the
    projection behind it is unweighted while a refinement finds a weighted
    compromise, and measured against synthetic refits the bias a fit really
    absorbs runs 1.06-1.5x the predicted one, tracking ``unabsorbed_fraction``.
    Two more fields carry what the cylinder does not need:
    ``unabsorbed_fraction`` is the share of ln A that a free scale and a free
    Biso cannot reproduce (0 for the cylinder to rounding, a few per cent to
    tens of per cent for a flat plate) — and hence how far to trust the ΔBiso
    above.  ``identifiable_fraction`` is the same measure applied to ∂lnA/∂µt,
    the number behind the decision not to make the thickness refinable.  Both
    are measured at the *reflection* positions rather than on the fitted grid
    (WP-0502's lesson).

    ``intensity_fraction_of_optimal`` is filled only for a plate in
    transmission whose µt is known and not zero.  The
    intensity-maximising plate has µt = 1 exactly, so µt *is* the thickness in
    units of the optimum and this is µt·exp(1 − µt) — the counts this specimen
    delivered as a fraction of the best it could have.  A specimen-preparation
    number no fit statistic can express, since a badly chosen thickness costs
    counting statistics and not accuracy.

    Attributes
    ----------
    method
        The expression used. ``rouse_cylinder`` is a capillary, and the other two
        are a flat plate in reflection and in transmission.
    mu_r
        µ times a length, with no unit. The length is the radius of a capillary or
        the thickness of a flat plate. 0 where the value could not be estimated, and
        for a plate in transmission given no thickness or a ``Geometry.mu_t`` of 0,
        which is a plate that absorbs nothing.
    mu_r_source
        ``estimated`` where rietx worked ``mu_r`` out from the composition, the
        packing and the length, or tried to. ``given`` everywhere else, a plate in
        transmission with no thickness included. Also ``given`` where you pass on an
        instrument on which an earlier fit stored its estimate, since you gave that
        number. A history step stores the number and not its source, so there it is
        ``estimated`` wherever the number equals rietx's own estimate, typed or not.
    wavelength
        The wavelength of the primary emission line, in Å.
    equivalent_delta_biso
        How much a Biso refined without the correction is off, in Å². Add it to that
        Biso. It can be negative for a flat plate, and there the true size of the
        error is at least this much. 0 where nothing was applied, and for a flat
        plate with fewer than two reflections in range.
    skipped
        Why ``mu_r`` could not be estimated. The fit then took no account of µ,
        though a plate in transmission keeps the factor for its tilt. ``None`` where
        nothing was skipped.
    out_of_range
        ``True`` where a capillary's µR is past the range the expression was fitted
        for. The correction is applied all the same. Always ``False`` for a flat
        plate.
    unabsorbed_fraction
        The part of a flat plate's correction that a free scale and a free Biso
        cannot imitate, from 0 to 1. The larger it is, the less
        ``equivalent_delta_biso`` says. ``None`` for a capillary, where a scale and
        a Biso imitate all of it. Also ``None`` for a plate in reflection whose
        thickness could not be estimated, and where no reflection is in range.
    identifiable_fraction
        The same share for a small change in µ times the thickness. A small value
        means the pattern could not refine the thickness. ``None`` where
        ``unabsorbed_fraction`` is.
    intensity_fraction_of_optimal
        The intensity a plate in transmission gives, as a fraction of what the best
        thickness gives. The best is ``mu_r`` = 1. ``None`` for the other two
        methods, and where ``mu_r`` is 0: the thickness is not known, or the plate
        was declared to absorb nothing and has no best thickness.
    """

    method: Literal["rouse_cylinder", "flat_plate_reflection",
                    "flat_plate_transmission"] = "rouse_cylinder"
    mu_r: float
    mu_r_source: Literal["given", "estimated"]
    wavelength: float                    # Å, primary emission line
    equivalent_delta_biso: float         # Å², bias incurred by omitting this
    #: set when the dimensionless product was requested but could not be
    #: estimated (absorption edge in the tabulation interval, element outside
    #: the compilation, energy outside 2-120 keV) — µ was then not applied, and
    #: a plate in transmission keeps its sec θ factor
    skipped: str | None = None
    #: set when µR exceeds the Rouse fit's stated range; the value was still
    #: used, since refusing outright would silently drop real absorption.
    #: Never set for the flat-plate cases, which are exact integrals with no
    #: fitted range to leave
    out_of_range: bool = False
    #: flat plate only — the share of ln A not reproducible by {scale, Biso}
    unabsorbed_fraction: float | None = None
    #: flat plate only — the share of ∂lnA/∂(µt) not reproducible by them
    identifiable_fraction: float | None = None
    #: transmission only — counts delivered as a fraction of the µt = 1 optimum,
    #: ``None`` where no µt is known or it is zero (WP-2425)
    intensity_fraction_of_optimal: float | None = None


class QuantitativePhaseAnalysis(Base):
    """Per-phase weight fractions from the refined Rietveld scales.

    Hill & Howard (1987), J. Appl. Cryst. 20, 467: W_p ∝ S_p·(Z·M·V)_p,
    renormalised across phases.  ``weight_fraction_stderr`` is propagated from
    the *correlated* scale block of the covariance (not σ(S) treated as
    independent), carrying the same conditioning as every other reported esd.

    Scope (``crystalline_only``): these are fractions of the modelled
    **crystalline** content.  An unmodelled amorphous fraction or a missing
    phase still makes them sum to 1.  Internal-standard / amorphous
    quantification is fenced to v2.

    ``formula_unit_withheld`` (WP-1340): why every row's
    ``mole_fraction_formula_unit`` is ``None``, naming the measured phase
    whose formula unit is not established; ``None`` when the column is
    reported (or there was nothing to withhold).  The ``microabsorption_skipped``
    pattern: the reason travels with the result, in the field and
    in no diagnostic (an info code would fire on every solid solution and tell
    one fit from another on nothing).

    ``unmeasured_phases`` (WP-1958): the phases with no reflection in the
    fitted range, with a scale the last stage held, or with no Z·M·V
    (``structure_free_phases``).  Each has no fraction, and the others sum to 1 over the
    phases seen in range, so they are relative to those, not to the modelled
    content; a specimen known to hold the unmeasured phase has no absolute
    fractions from this range.  Empty when every phase was seen.
    ``unmeasured_held`` says which of them a stage held with a line now in range.

    ``weight_fraction_covariance`` is the full correlated covariance of the
    uncorrected fractions, a square matrix in ``phases`` order whose diagonal
    is each ``weight_fraction_stderr`` squared; its rows sum to zero because
    the fractions sum to one.  An unmeasured phase's row and column hold
    ``None``, never zero.  The whole matrix is ``None`` whenever the esds are:
    no scale esds, a scale the data could not see, or the lone phase seen
    beside unmeasured ones (100 % by definition).

    Attributes
    ----------
    phases
        One row per phase, in the structure's order.
    method
        How the fractions are formed. ``zmv`` is the only one: scale times cell mass
        times cell volume (Hill & Howard, 1987).
    crystalline_only
        Always ``True``. The fractions leave out amorphous material and any phase
        that the model lacks.
    unmeasured_phases
        The names of the phases with no fraction. The other fractions sum to 1
        without them.
    unmeasured_held
        Those of them that have a reflection in the fitted range and whose scale the
        last stage held. A wider range does not help them.
    weight_fraction_covariance
        The covariance of the weight fractions, before any Brindley correction, as a
        square matrix in the order of ``phases``. The row and column of a phase with
        no fraction hold ``None``. The whole matrix is ``None`` where the fractions
        have no esds.
    structure_free_phases
        Those of ``unmeasured_phases`` with no known cell mass. A Pawley fit gave
        their intensities, or they hold extracted intensities with no calibrated
        cell mass, or they have no atoms.
    microabsorption
        The Brindley correction that was made. ``None`` where none was.
    microabsorption_skipped
        Why a correction you asked for was not made. ``None`` where it was made, or
        where no phase has a ``particle_radius_um``.
    formula_unit_withheld
        Why no row has a ``mole_fraction_formula_unit``, naming the phase. Where
        that phase has a calibrated cell mass, no row has a ``mole_fraction``
        either. ``None`` where nothing was withheld.
    esd_basis
        What to know about the esds where they are not simply the fit's own: they
        came from the covariance you gave ``Refinement.qpa``, or some are lost at
        this step of the history. ``None`` otherwise.
    scale_cov
        The covariance of the scales that the fractions were formed from, in the
        order of ``scale_cov_paths``. ``Refinement.qpa`` takes it as ``scale_cov=``.
        The row and column of a scale that was not refined are 0. ``None`` where
        there was none, or where the data did not measure a refined scale.
    scale_cov_paths
        The dot-path of each scale in ``scale_cov``. ``None`` where that is.
    """

    phases: list[PhaseQuantity]
    method: Literal["zmv"] = "zmv"
    crystalline_only: bool = True
    unmeasured_phases: list[str] = Field(default_factory=list)
    #: the subset of ``unmeasured_phases`` left out because a stage **held**
    #: the scale (a refined zero shift can bring a line into range after the
    #: stage's compile), not because the answer has no line; the rest have
    #: none.  The two read differently to a caller: widening the range helps
    #: only the second (#1103).
    unmeasured_held: list[str] = Field(default_factory=list)
    #: Cov(W) in ``phases`` order, of the uncorrected Hill-Howard fractions;
    #: written by ``optimize.qpa.compute_qpa`` through ``weight_fractions``,
    #: None wherever ``weight_fraction_stderr`` is None
    weight_fraction_covariance: list[list[float | None]] | None = None
    #: the subset of ``unmeasured_phases`` left out because the phase is fitted
    #: by Pawley (``Phase.intensities``, WP-2321): its intensities are refined
    #: per reflection, so it has no Z·M·V from a structure, and the other
    #: fractions are relative among the phases fitted from one.
    structure_free_phases: list[str] = Field(default_factory=list)

    # Brindley microabsorption: the mixture-level record when the correction
    # ran, or the reason it was skipped when radii were supplied but the
    # correction could not run (partial radii, µ unavailable at this λ, …).
    # Both None ⇔ no phase asked for a correction.
    microabsorption: MicroabsorptionCorrection | None = None
    microabsorption_skipped: str | None = None
    formula_unit_withheld: str | None = None
    #: Where the fractions' esds came from, when it was not a fit's own
    #: covariance (WP-2073): ``Refinement.qpa(data, scale_cov=...)`` writes the
    #: sentence, a fit's QPA leaves it ``None``.  It says the esds are
    #: propagated from a scale covariance the caller supplied, and that a block
    #: taken with the background and every other parameter held drops the
    #: scales' correlations with them, which moves an esd by ×0.71 to ×1.15 in
    #: both directions (WP-1072).  ``None`` is not "measured": a fraction with
    #: no esd carries ``weight_fraction_stderr`` ``None`` either way.  At a
    #: step drawn from the history it says when an esd the fit had is not known
    #: there (WP-1990).
    esd_basis: str | None = None
    #: The physical covariance of the scales the fractions were formed from
    #: (WP-2073, the follow-up on #1477), rows and columns in
    #: :attr:`scale_cov_paths` order.  On a fit's QPA it is the block of the
    #: fit's full covariance, which marginalises the background and every other
    #: free parameter, the one the esds were propagated through; from
    #: ``Refinement.qpa(data, scale_cov=...)`` it is the one given.  It has the
    #: shape ``Refinement.qpa`` takes, so ``ref.qpa(data,
    #: scale_cov=result.qpa.scale_cov)`` at the fit's values reproduces the
    #: fit's esds.  ``None`` where no covariance reached the fractions: no esd
    #: was measured, or a scale's own row was not (``QPA_ESD_UNAVAILABLE``).
    scale_cov: list[list[float]] | None = None
    #: the scale path of each row of :attr:`scale_cov`, in phase order: the
    #: phases whose fraction is formed from a scale (none of
    #: :attr:`unmeasured_phases`).  ``None`` with it.
    scale_cov_paths: list[str] | None = None


class PhaseAgreement(Base):
    """One phase's structure-sensitive agreement indices (WP-1069).

    R_Bragg and R_F, McCusker et al. (1999) eqs (14) and (13), from the
    observed-intensity partition described in
    :func:`~rietx.optimize.statistics.structure_r_factors` — which also carries
    the definitions, the CIF tags and the bias warning.  Every published
    Rietveld refinement is expected to quote at least one of them (Young,
    Prince & Sparks, 1982, *J. Appl. Cryst.* **15**, 357).

    **Per phase, and beside the QPA rather than inside it.**  Other codes quote
    R_B per phase and readers of a multi-phase fit compare them, so a single
    whole-fit number would be the wrong shape.  It is not a field of
    :class:`PhaseQuantity` because QPA needs Z and a molar mass and is absent
    without them, while a structure R exists for any Rietveld fit — a
    single-phase refinement with no QPA at all still has one.

    **Absent for cause outside Rietveld mode.**  In Le Bail mode the partition
    *is* the fit and in Pawley mode the intensities are refined parameters, so
    I(obs) would be compared against itself: circular, not merely
    uninformative.  ``refine`` leaves ``RefinementResult.phase_agreement``
    empty there — the ``lebail_gap`` precedent, one rank down.

    ``r_bragg`` and ``r_f`` are ``None`` only for a phase with no partitionable
    scattering power at all (see the function above) or no reflection that enters; ``n_reflections`` is how
    many reflections entered the sums.  A reflection enters where a fitted
    channel lies within half its FWHM of the centre of its primary line
    (:func:`~rietx.optimize.statistics.primary_line_measured`), so one centred
    past the end of the range or inside an excluded region is left out.

    Attributes
    ----------
    name
        The name of the phase.
    r_bragg
        R_Bragg, on the integrated intensities, as a fraction. 0.05 is 5 %. ``None``
        where no reflection entered or the observed intensities add up to zero.
    r_f
        R_F, the same for the structure factor amplitudes, as a fraction. ``None``
        where ``r_bragg`` is.
    n_reflections
        How many reflections entered both sums. A reflection enters where a fitted
        channel holds the top of its peak on the primary line, also where the atoms
        cancel in it.
    """

    name: str                          # matches Phase.name / the ticks key
    r_bragg: float | None = None       # eq (14), _refine_ls_R_I_factor
    r_f: float | None = None           # eq (13), _refine_ls_R_factor_all
    n_reflections: int = 0


class PhaseTexture(Base):
    """One phase's spherical-harmonics texture at the answer (WP-1960).

    These are the correction's evidence, because Rwp is not (root CLAUDE.md).
    ``texture_index`` is J = 1 + Σ C²/(2l+1), 1 for a random powder, a lower
    bound on the specimen's because the odd orders and those past the
    declared order are not measured.  ``min_p_reflections`` is the lowest
    multiplier over the phase's fitted reflections, and ``min_p_sphere`` the
    lowest over directions sampled on the whole sphere, the reflections
    included.  A negative ``min_p_sphere`` is what ``TEXTURE_NOT_POSITIVE``
    reports.

    Written by ``refine._phase_texture``, one row per phase that carries a
    texture block in Rietveld mode.  Empty otherwise, and empty for a joint
    fit, which does not compute the indices per pattern.

    Attributes
    ----------
    name
        The name of the phase.
    texture_index
        The texture index J. 1 is a powder with no preferred orientation, and a
        larger value is a stronger texture. The specimen's own J is at least this.
    min_p_reflections
        The smallest intensity factor that the texture gives any of the phase's
        reflections. 1 leaves an intensity as it is.
    min_p_sphere
        The smallest such factor over all directions, the reflections included. A
        negative value is not physical, and ``TEXTURE_NOT_POSITIVE`` reports it.
    """

    name: str                         # matches Phase.name
    texture_index: float
    min_p_reflections: float
    min_p_sphere: float


class RestraintRow(Base):
    """One soft restraint's computed-vs-target deviation.

    WP-0406.

    ``deviation_over_sigma`` is the headline: a restraint fighting the data
    shows up as |deviation/σ| ≫ 1, read off the row with no threshold of
    rietx's own (WP-2005 removed the 3σ ``RESTRAINT_TENSION`` warning).
    ``atoms`` (the geometric kinds, by site label) or ``path`` (value) names
    the target; exactly one is set.  A result saved before schema 0.64
    numbers its ``atoms`` instead, as places in the phase's list, and reads
    back as it was written (WP-2140).  A ``linear`` row (WP-1942) is a structure-level
    ``LinearRestraint``: ``path`` is ``restraints.<index>``, its place in
    ``Structure.restraints``, ``phase_index`` is ``None`` and ``computed`` is
    Σ c·p.  An ``expression`` row (WP-1995) is a structure-level
    ``ExpressionRestraint``, keyed the same way, and ``computed`` is its
    formula's value.  A planarity restraint gives one row per atom: its
    signed distance to the plane (target 0), ``atoms`` listing that atom first
    and then the rest of the plane in restraint order.

    Attributes
    ----------
    phase_index
        The phase's place in ``Structure.phases``, counted from 0. ``None`` for
        ``linear`` and ``expression``, which belong to no single phase.
    kind
        The kind of restraint. ``tether`` is an upper limit on a distance and
        ``anti_bump`` a lower one.
    atoms
        The labels of the atoms, in the restraint's order. In a ``planarity`` row
        the atom that the row is about comes first. A result saved before schema
        0.64 gives places in the phase's atom list. ``None`` for ``value``,
        ``linear`` and ``expression``.
    path
        The restrained parameter's dot-path for ``value``. For ``linear`` and
        ``expression`` it is ``restraints.<index>``, the place in
        ``Structure.restraints``. ``None`` for the other kinds.
    computed
        What the model gives at the end of the fit. It is in Å for a distance or a
        distance from a plane, and in degrees for an angle or a torsion. The other
        kinds have the unit of the parameter or formula.
    target
        What the restraint asks for, in the same unit. It is the limit for
        ``tether`` and ``anti_bump``, and 0 for ``planarity``.
    sigma
        The restraint's own σ, in the same unit.
    weight
        The restraint's own weight.
    deviation
        ``computed`` less ``target``. It is 0 for a ``tether`` or an ``anti_bump``
        inside its limit. For a torsion it is taken the short way round, from -180
        to 180.
    deviation_over_sigma
        ``deviation`` over ``sigma``. ``weight`` does not enter.
    """

    phase_index: int | None = None
    kind: Literal["bond", "angle", "value", "tether", "anti_bump", "planarity",
                  "torsion", "linear", "expression"]
    #: site labels: bond (2), angle (3, the vertex second), torsion (4)
    atoms: list[str] | list[int] | None = None
    path: str | None = None                         # value-restraint dot-path
    computed: float                                 # Å (bond), deg (angle), or value
    target: float
    sigma: float
    weight: float = 1.0
    deviation: float                                # computed − target
    deviation_over_sigma: float


class RestraintReport(Base):
    """Per-restraint deviations and the pooled restraint χ² (WP-0406).

    ``restraint_chi2`` = Σ weight·(deviation/σ)² is S_G of McCusker eq (7) —
    the sum of the squared restraint rows at unit c_w.  It is *not* part of the
    data-row Rwp/χ²/GoF (those see data rows only), by design: restraints are
    soft observations, not measured intensities.

    ``weight_scale`` is the c_w the stage that produced this ran at (WP-1074),
    so the penalty actually added to the minimised S is
    ``weight_scale · restraint_chi2``.  The deviations themselves are reported
    unscaled because "is this restraint satisfied?" is a question about the
    geometry, and c_w is a choice about how hard to insist on the answer.

    Attributes
    ----------
    rows
        One row per restraint. A planarity restraint gives one row for each of its
        atoms.
    restraint_chi2
        The sum of ``weight`` times the square of ``deviation_over_sigma`` over the
        rows. It is not part of the fit's χ² or Rwp.
    n_restraints
        The number of rows, so a planarity restraint counts once for each of its
        atoms.
    weight_scale
        The factor that the last stage put on all the restraints. The fit minimised
        ``restraint_chi2`` times this, added to the pattern's own sum.
    """

    rows: list[RestraintRow]
    restraint_chi2: float
    n_restraints: int
    weight_scale: float = 1.0


#: An atom named in a :class:`GeometryRequest` entry: its label, or its label
#: and the CIF ``n_klm`` code of the image wanted (WP-1815).
AtomRef = str | tuple[str, str]


class GeometryDistance(Base):
    """One interatomic distance, bonding or nonbonding (WP-1072).

    ``atom_1`` sits at its published coordinates (``symmetry_1`` is ``"."``,
    unless a :class:`GeometryRequest` gave it a code); ``atom_2`` is the image reached by ``symmetry_2``, a CIF
    ``n_klm`` code against the operation order
    :func:`~rietx.model.geometry.symmetry_operations` lists and the exported
    CIF carries.  ``None`` there means the image needs a lattice shift outside
    the one-digit code, which changes nothing about the distance.

    The rows are **every** asymmetric-unit atom's whole environment, so a bond
    between two sites appears once from each end and the count of rows naming
    an atom is its coordination number (see :mod:`rietx.model.geometry` for
    why that beats the CIF's one-direction convention here, and where the
    convention is restored).  ``atom_index_*`` index
    ``structure.phases[phase_index].atoms``, so a consumer never has to
    match on a label.

    ``stderr`` is McCusker §10's number — J·Cov·Jᵀ through the **whole**
    covariance, ties and cell included.  ``stderr_diagonal`` is the same
    propagation with the off-diagonal covariance zeroed, i.e. what a reader
    combining the printed parameter esds in quadrature would get.  It is
    carried so the difference §10 warns about is visible rather than asserted
    (the ``qpa.weight_fractions`` precedent), and it is never the answer.
    Both are ``None`` when no covariance was estimated, and also when nothing
    the row depends on was refined — an all-zero block is absence of
    information, not σ = 0.  The two causes deliberately share one ``None``
    (WP-1003): a consumer never needs σ's *reason* to use the number, and if
    one ever does, a per-row cause field is the additive fix — never a
    reinterpreted zero.  ``stderr_diagonal`` alone is ``None`` when the row
    draws on a parameter a discarded direction touched while the data still
    determine the row (WP-2230): that parameter's own variance is not
    measured, so a diagonal sum would quote it.

    Attributes
    ----------
    phase_index
        The phase's position in the structure's list of phases, from 0.
    atom_1, atom_2
        The labels of the two atoms.
    atom_index_1, atom_index_2
        Their positions in the phase's list of atoms, from 0.
    distance
        The distance, in Å.
    stderr
        Its esd, in Å, from the fit's whole covariance. ``None`` where the fit gave
        no covariance, where nothing the distance depends on was refined, where
        symmetry or a rigid body fixes it, and where the data did not measure a
        parameter it depends on.
    stderr_diagonal
        The esd with the correlations between refined parameters left out, for
        comparison. Quote ``stderr``. ``None`` where that is, and where the data
        measure the distance but not each parameter behind it.
    symmetry_1, symmetry_2
        Where each atom sits, as a CIF symmetry code such as ``2_655``. ``.`` is the
        position in the structure. ``None`` where the atom is more than 4 cells
        away, which the code cannot say.
    bonded
        ``True`` where the distance is at most the sum of the two covalent radii
        plus ``GeometryTable.bond_slack``. Two metal atoms are never counted as
        bonded.
    """

    phase_index: int
    atom_1: str                       # _atom_site_label of the reference atom
    atom_2: str
    atom_index_1: int
    atom_index_2: int
    distance: float                   # Å
    stderr: float | None = None       # full covariance
    stderr_diagonal: float | None = None
    symmetry_1: str = "."
    symmetry_2: str | None = "."
    bonded: bool = True               # covalent-radius criterion (BOND_SLACK_ANG)

    def __str__(self) -> str:
        """The pair, the distance with its esd, and the image's symmetry code
        on one line, so a list of bonds reads as a table (WP-1545)."""
        from .._display import distance_text
        return distance_text(self)


class GeometryAngle(Base):
    """One interatomic angle at ``atom_2``, in degrees (WP-1072).

    The vertex is at its published coordinates; the two arms carry their own
    symmetry codes.  Only bonded arms are used, so a listed angle is one
    between two members of the vertex's coordination sphere.  esd conventions
    are :class:`GeometryDistance`'s exactly.

    Attributes
    ----------
    phase_index
        The phase's position in the structure's list of phases, from 0.
    atom_1, atom_2, atom_3
        The labels of the three atoms. The angle is at ``atom_2``.
    atom_index_1, atom_index_2, atom_index_3
        Their positions in the phase's list of atoms, from 0.
    angle
        The angle, in degrees.
    stderr, stderr_diagonal
        Its esd, in degrees, with and without the correlations, as for
        ``GeometryDistance``. Both are also ``None`` at 0° and 180°, where the angle
        has no esd of this kind.
    symmetry_1, symmetry_2, symmetry_3
        Where each atom sits, as a CIF symmetry code, as for ``GeometryDistance``.
    """

    phase_index: int
    atom_1: str
    atom_2: str                       # the vertex
    atom_3: str
    atom_index_1: int
    atom_index_2: int
    atom_index_3: int
    angle: float                      # degrees
    stderr: float | None = None
    stderr_diagonal: float | None = None
    symmetry_1: str | None = "."
    symmetry_2: str = "."
    symmetry_3: str | None = "."


class GeometryTorsion(Base):
    """One torsion angle A–B–C–D, in degrees (WP-1815).

    Klyne and Prelog's sign (1960, *Experientia* 16, 521), as cif_core's
    ``_geom_torsion.angle`` states it: looking along B → C, the angle is
    positive when the bond B–A turns clockwise, by less than 180°, to eclipse
    C–D.  The range is (−180°, 180°], so an anti chain reads 180, never −180.
    Each atom carries the CIF ``n_klm`` code of its image (``None`` past
    ``rietx._symcode.SYMMETRY_CODE_MAX_SHIFT``), and indices into
    ``structure.phases[phase_index].atoms`` as :class:`GeometryDistance`
    does.

    esd conventions are :class:`GeometryDistance`'s exactly: ``stderr`` is
    J·Cov·Jᵀ through the whole covariance with ∂φ/∂p analytic through atan2,
    exact at 0° and 180°; ``stderr_diagonal`` drops the refined parameters'
    correlations; both are ``None`` where nothing the angle depends on was
    refined, where symmetry or a rigid body's template holds it fixed (its
    variance cancels to roundoff), where a source measured nothing, or where
    no covariance was estimated.

    Attributes
    ----------
    phase_index
        The phase's position in the structure's list of phases, from 0.
    atom_1, atom_2, atom_3, atom_4
        The labels of the four atoms, in the order of the chain.
    atom_index_1, atom_index_2, atom_index_3, atom_index_4
        Their positions in the phase's list of atoms, from 0.
    angle
        The torsion angle, in degrees, above −180 and up to 180. Seen along the
        middle bond, it is positive where the near bond turns clockwise to cover the
        far one.
    stderr, stderr_diagonal
        Its esd, in degrees, with and without the correlations, as for
        ``GeometryDistance``.
    symmetry_1, symmetry_2, symmetry_3, symmetry_4
        Where each atom sits, as a CIF symmetry code, as for ``GeometryDistance``.
    """

    phase_index: int
    atom_1: str
    atom_2: str
    atom_3: str
    atom_4: str
    atom_index_1: int
    atom_index_2: int
    atom_index_3: int
    atom_index_4: int
    angle: float                      # degrees, (−180, 180]
    stderr: float | None = None
    stderr_diagonal: float | None = None
    symmetry_1: str | None = "."
    symmetry_2: str | None = "."
    symmetry_3: str | None = "."
    symmetry_4: str | None = "."


class GeometryRequest(Base):
    """Particular distances, angles and torsions to measure (WP-1815).

    The input of :meth:`~rietx.Refinement.geometry`.  Each entry names its
    atoms in chain order, by label (``"C1"``) or by label and CIF symmetry
    code (``("C1", "2_655")``, an operation of the space group's listed order
    and a lattice shift, as :class:`GeometryDistance` codes its images).  An
    atom given by label alone sits at the image nearest the atom it is
    measured from, which is the chain's previous atom for a distance or a
    torsion and the vertex for an angle's two arms.  The first atom of a
    distance or a torsion and the vertex of an angle sit where they are
    stored unless a code is given.  ``phase_index`` says which phase the
    labels belong to.

    Attributes
    ----------
    phase_index
        Which phase the labels belong to, as its position in the structure's list of
        phases, from 0.
    distances
        Pairs of atoms. Name each atom by its label, or by its label and a CIF
        symmetry code, as in ``("C1", "2_655")``. With no code, the first atom is
        where the structure stores it, and the second is at the image nearest to it.
    angles
        Triples of atoms with the vertex in the middle, named in the same way. With
        no code, the vertex is where the structure stores it, and each end is at the
        image nearest to it.
    torsions
        Chains of four atoms, named in the same way. With no code, the first atom is
        where the structure stores it, and each of the others is at the image
        nearest to the atom before it.
    """

    phase_index: int = 0
    distances: list[tuple[AtomRef, AtomRef]] = Field(default_factory=list)
    angles: list[tuple[AtomRef, AtomRef, AtomRef]] = Field(default_factory=list)
    torsions: list[tuple[AtomRef, AtomRef, AtomRef, AtomRef]] = Field(
        default_factory=list)


class CellVolume(Base):
    """One phase's unit-cell volume in Å³, with its esd (WP-1933).

    The esd goes through the whole covariance of the six cell entries
    (:func:`~rietx.model.geometry.cell_volumes`), so a crystal-system tie and
    the correlation between, say, a and c in a hexagonal cell both reach it.
    esd conventions are :class:`GeometryDistance`'s exactly: ``None`` where
    nothing the volume depends on was refined, or where a source measured
    nothing, and ``stderr_diagonal`` the number with the refined parameters'
    correlations dropped.

    Attributes
    ----------
    phase_index
        The phase's place in ``Structure.phases``, counted from 0.
    volume
        The volume of the unit cell, in Å³.
    stderr
        Its esd, in Å³, with the correlations between the cell parameters taken into
        account. ``None`` where the fit gave no covariance, where no cell parameter
        of the phase was refined, and where the data do not determine the volume.
    stderr_diagonal
        The esd with those correlations left out, in Å³. ``None`` where ``stderr``
        is. Also ``None`` where only a combination of the cell parameters was
        measured.
    """

    phase_index: int
    volume: float                     # Å³
    stderr: float | None = None
    stderr_diagonal: float | None = None


class CellMassCalibration(Base):
    """A PONKCS calibration of an hkl phase's cell mass (WP-2321).

    Returned by :meth:`rietx.Refinement.calibrate_cell_mass` from a fit of a
    mixture holding the unknown phase (``phase``, its intensities held
    extracted) and a standard of known structure (``standard``) at weighed
    fractions whose ratio is ``weight_ratio`` = W_α/W_s.  ``cell_mass`` is
    Scarlett & Madsen's (2006) eq. 9, (ZM)_α = (W_α/W_s)·(S_s/S_α)·(ZMV)_s/V_α,
    from the fit's ``scale`` (S_α), ``scale_standard`` (S_s), ``zmv_standard``
    ((ZMV)_s, the standard's cell mass from its atoms times its refined cell
    volume) and ``cell_volume`` (V_α).

    ``stderr`` goes through the whole covariance of the fit (J·Cov·Jᵀ over the
    two scales, both cells and the standard's occupancies), so the scales'
    correlation with each other and with the cells reaches it.  It is the
    fit's precision alone: the weighing is an input, and its error is not in
    it.  ``None`` when the fit estimated no covariance or a source of the
    constant measured nothing.

    ``calibrated_phase`` is the unknown phase with the constant written into
    its table, ready to fit beside other phases in a mixture of unknown
    composition, where its weight fraction is then measured.  The constant
    has no physical meaning and belongs to that table.

    Attributes
    ----------
    phase
        The name of the phase that was calibrated.
    standard
        The name of the phase of known structure it was weighed against.
    weight_ratio
        The weighed amount of ``phase`` over the weighed amount of ``standard``.
    cell_mass
        The calibrated mass of the phase's unit cell, in g/mol. It makes weight
        fractions come out right with this table of intensities. It is not the mass
        of the atoms.
    stderr
        The esd of ``cell_mass`` from the fit, in g/mol. It leaves out the error of
        the weighing. ``None`` where the fit gave no covariance, and where the data
        did not measure a refined quantity it depends on. A held one, such as an
        occupancy of the standard, counts as exact.
    scale, scale_standard
        The refined scales of ``phase`` and of ``standard``.
    zmv_standard
        The standard's cell mass times its cell volume, in g/mol·Å³.
    cell_volume
        The volume of the unit cell of ``phase``, in Å³.
    calibrated_phase
        A copy of the phase that carries the calibrated mass. Use it in a fit of
        another mixture to get the phase's weight fraction.
    """

    phase: str
    standard: str
    weight_ratio: float
    cell_mass: float
    stderr: float | None = None
    scale: float
    scale_standard: float
    zmv_standard: float
    cell_volume: float
    calibrated_phase: Phase


class DistortionTotal(Base):
    """One irrep block of a child refined on its mode amplitudes, at fit close (WP-1419).

    A block is every mode of ``Phase.distortion_modes`` sharing one ``(irrep,
    k, isotropy_group)``, over all parent sites: fixed by symmetry before the
    fit, never found from the data (#286, 2026-09-16).  ``a_tau`` is √(Σ A_ν²)
    in the AMPLIMODES unit the record is normalised in, so
    it does not depend on the basis inside the block (Perez-Mato, Orobengoa &
    Aroyo 2010, *Acta Cryst.* A**66**, 558, eqs. 5–7).

    ``esd`` comes from the block's own covariance, √(c·Cov·cᵀ) with
    c = A/a_tau, through the same covariance every reported esd comes from
    (Bérar–Lelann factor included, applied once).  A linearised esd of a norm is
    undefined at a_tau = 0 and biased up (the Rice distribution's) below about
    2 esd, whatever the block's size.  ``t2`` is Aᵀ·Cov⁻¹·A, with no p: χ² is
    even in a symmetry-breaking amplitude, so
    where the block's truth may be zero T² ≈ 4 × the likelihood ratio and a
    χ² p at ``n_modes`` is wrong exactly there (``rietx.help``).

    ``primary`` says the block's isotropy group is the child's
    own (Perez-Mato, Orobengoa & Aroyo 2010, p. 561, primary and secondary).
    It is primary from the symmetry viewpoint (Perez-Mato et al. 2010, § 2),
    not § 4's energetic sense, which this flag cannot decide.  All ``False``
    on Pnma means the primaries are coupled (Campbell, Stokes, Tanner & Hatch
    2006, *J. Appl. Cryst.* **39**, 607, § 4.6); the amplitudes show which.
    LaMnO₃'s Pnma is that case, its R4+ and M3+ being needed together.  The
    field was ``driving`` until #2020: ``IrrepModes.primary`` asks the same
    question, so it carries the same word.  A stored result's ``driving``
    key reads as ``primary``, and the attribute ``driving`` names it.
    ``largest_displacement`` is ISODISPLACE's figure, in the record's
    reference metric.

    ``reference_strain`` is the Γ1 strain ε_i = a_i/a_ref,i − 1
    (``distortion.reference_strain``) and its esd σ(a_i)/a_ref,i, the
    same on every block of a phase.  A
    parent cell stated off the crystal's rescales ``a_tau`` (by 1/(1 + ε) for a
    cubic parent).  A parent stated by an operator list has no ``parent_cell``.

    The strain is read off the parent cell, so the lattice-shift reading below
    never changes it.  Every other field is read off the fitted structure.
    Where the amplitudes carry an atom a lattice translation, or onto another image of its element, from
    the structure they describe (the same crystal, pattern and χ²), the block
    is that structure's, decomposed as ``mode_amplitudes`` decomposes a child,
    and its esd and T² go through the same linear map; one
    ``DISTORTION_LATTICE_SHIFTED`` info names the translations.  Where that
    reading is tied or does not rebuild the crystal the block is the
    parameters' own and a ``DISTORTION_READING_UNDECIDED`` warning says what
    was open.  The parameters keep the values the fit left.

    No verdict, threshold or correlation field: the block's comparison is
    ``Refinement.distortion_block_tests``.

    Attributes
    ----------
    phase
        The phase's place in ``Structure.phases``, counted from 0.
    irrep
        rietx's own label for the irrep the block's modes share. A published table
        or another program can use a different label for the same irrep.
    k
        The wavevector of that irrep, as three fractions of the parent's reciprocal
        axes.
    isotropy_group
        The space group a general displacement along this irrep's modes leaves.
    modes
        The block's modes, as places in ``Phase.distortion_modes.modes`` counted
        from 0.
    n_modes
        How many modes the block has.
    a_tau
        The block's amplitude in Å: the square root of the sum of its squared mode
        amplitudes. Each mode is normalised over a primitive cell of the child, in
        the reference cell.
    esd
        The esd of ``a_tau``, in Å. ``None`` where the fit gave no covariance, the
        data does not determine ``a_tau``, an amplitude behind it was held, or
        ``a_tau`` is 0.
    esd_label
        A fixed sentence on what ``esd`` is and where it fails, to print beside it.
    t2
        Hotelling's T² of the block's amplitudes against zero. Do not read a p value
        for it from the χ² distribution of ``n_modes``. Near zero amplitude it is
        about four times the likelihood ratio. ``None`` where the fit gave no
        covariance, or an amplitude behind it was held or is not measured.
    primary
        Whether a general displacement along this block alone already gives the
        child's symmetry. Where every block says no, the child needs several of them
        together. ``None`` where it could not be worked out, since the recorded
        parent symmetry does not carry the reference structure onto itself.
    sign_convention
        A fixed sentence on which signs the amplitudes carry. Only relative signs
        are measured.
    largest_displacement
        The farthest this block's modes move any atom of the child, in Å.
    reference_strain
        How far the refined parent cell is from the reference cell: for a, b and c,
        the refined length over the reference length, minus 1. ``a_tau`` is measured
        in the reference cell, so this says how far that cell is off. ``None`` for a
        phase with no ``parent_cell``.
    reference_strain_esd
        The esd of each of the three. An entry is ``None`` where that edge was held
        or not measured, or the fit gave no covariance. ``None`` as a whole where
        ``reference_strain`` is.
    """

    phase: int
    irrep: str
    k: tuple[str, str, str]
    isotropy_group: str
    modes: list[int]
    n_modes: int
    a_tau: float
    esd: float | None = None
    esd_label: str
    t2: float | None = None
    primary: bool | None
    sign_convention: str
    largest_displacement: float
    reference_strain: tuple[float, float, float] | None = None
    reference_strain_esd: tuple[float | None, float | None, float | None] | None = None

    @model_validator(mode="before")
    @classmethod
    def _read_driving_as_primary(cls, value: Any) -> Any:
        """Open a result stored while this field was ``driving`` (#2020)."""
        return _fold_renamed(value, "driving", "primary")


class GeometryTable(Base):
    """Bonding geometry of the converged model, with propagated esds (WP-1072).

    The second of McCusker §11's two "most important criteria" — the chemical
    sense of the structure — as evidence rather than as a verdict: this module
    computes distances and angles and says nothing about whether they are
    reasonable.  It is a **carrier** for the same reason
    :class:`Identifiability` is: the covariance the esds come from is read off
    the final Jacobian and never serialized, so a stored result carries what
    was measured at fit close or ``None``.

    Present for Rietveld fits with atoms; ``None`` in Le Bail and Pawley mode,
    where the dummy atom the mode requires is not a structure.  ``notes``
    records every place coverage was bounded — a per-atom contact cap, a phase
    too large to search, a torsion cap, a chain with a straight bond angle
    and so no torsion, a listing too long to make — because a table that
    silently stopped early reads exactly like one that found nothing more.

    ``torsions`` (WP-1815) lists every torsion A–B–C–D over bonded chains
    (A–B, B–C and C–D each a bond of this table), once per chain and not
    again reversed, up to :data:`~rietx.model.geometry.MAX_TORSIONS_PER_ATOM`
    about each asymmetric-unit atom.  The central bond's first atom B sits at its published
    position.  ``None`` means the listing never ran (an older document carries
    no ``torsions`` key); ``[]`` means it ran and found no torsion, as for a
    structure with no chain of three bonds, or that ``notes`` names the phase
    it left out.

    Attributes
    ----------
    distances
        One row per neighbour of each atom, bonded or not. A bond between two sites
        is listed from each end, so the bonded rows that start at an atom count its
        neighbours. Two atoms that share one site each have a row, so count that
        site once. A table asked for with a ``GeometryRequest`` holds only the rows
        it names, here and in ``angles`` and ``torsions``.
    angles
        One row per pair of bonds at each atom, without the pairs that end on one
        shared site.
    torsions
        One row per chain of three bonds. Empty where the structure has none, or
        where ``notes`` says they were left out. ``None`` in a file from a release
        that did not list them.
    bond_slack
        What was added to the sum of two covalent radii to decide which atoms are
        bonded, in Å.
    contact_max
        How far the list of atoms that are not bonded reaches, in Å.
    notes
        What the lists leave out and why, such as contacts past the number kept for
        one atom. ``geometry_table`` also notes an atom that it moved onto a special
        position. Empty where there is nothing to say.
    """

    distances: list[GeometryDistance] = Field(default_factory=list)
    angles: list[GeometryAngle] = Field(default_factory=list)
    torsions: list[GeometryTorsion] | None = None
    #: the listing criteria actually used, so a row can be read without
    #: knowing which version of the module produced it
    bond_slack: float = 0.0           # Å, added to the covalent-radius sum
    contact_max: float = 0.0          # Å, the nonbonding listing radius; bonds are not bounded by it
    notes: list[str] = Field(default_factory=list)

    @property
    def bonds(self) -> list[GeometryDistance]:
        """The bonded subset of :attr:`distances`."""
        return [d for d in self.distances if d.bonded]

    @property
    def contacts(self) -> list[GeometryDistance]:
        """The nonbonded subset of :attr:`distances`."""
        return [d for d in self.distances if not d.bonded]


class MicrostructureTerm(Base):
    """One profile coefficient read as the physical quantity behind it.

    ``kind`` is ``"size"`` — a **coherent domain size** in Å, the length over
    which the lattice diffracts in phase — or ``"strain"``, the dimensionless
    Δd/d.

    **A coherent domain size is not a particle size** and must never be
    reported as one: ``Phase.particle_radius_um`` is Brindley's absorption
    path, a *particle*, and profile broadening measures the domain inside it,
    which is smaller than the particle and unrelated to it.  Nor is it a
    two-figure number: the Scherrer constant moves 10-20 % with crystallite
    shape (:data:`~rietx.model.profiles.caglioti.SCHERRER_K`), so this is an
    order-of-magnitude statement about the specimen.

    ``value`` and ``esd`` are ``None`` **for cause**, and ``unavailable`` says
    which cause (WP-1072's rule: a quantity that cannot be measured is absent
    rather than zero):

    * ``"at_zero"`` — the coefficient is at its off state, where a size is
      infinite and a strain is a perfect lattice.  True, and not a number.
      Stored as zero, or on its floor of zero by the bound test
      (``FLOOR_HIT``), so ``coefficient`` may be a tiny positive number where
      ``solver="trf"`` stopped just above it (WP-1914);
    * ``"no_wavelength"`` — a size needs a λ and the source declares none
      (never reaches a strain, which has no λ in it);
    * ``"not_measured"`` — the coefficient carries no esd, so ``value`` stands
      and ``esd`` does not.  Three ways that happens and they are one answer
      here: the parameter was never freed, its column measured nothing
      (``ParameterTable.unmeasured_rows``), or the result came from ``replay``.

    ``lower`` and ``upper`` are a **one-sided 95 % bound** on the reading,
    set where the data cannot tell the width from zero: the coefficient c
    lies under 1.645 esds σ_c of it (WP-2232).  A size then reads as
    ``lower``, L ≥ Kλ/(c + 1.645·σ_c), with no upper end; a strain as
    ``upper``, Δd/d ≤ (π/360)·(c + 1.645·σ_c).  ``value`` and ``esd`` stay
    as they are and the display prints the bound in their place, since a
    symmetric ± there reaches sizes the data exclude.  A coefficient on its
    floor (``at_zero``) carries the bound too where it has an esd.  Both are
    ``None`` where no bound applies: the width is measured, or there is no
    esd to read one from.  Read off the esd alone, so no refit runs.

    The propagation is exact and needs no covariance beyond one variance,
    because each reading is a function of exactly **one** parameter:
    ``L = (180/π)·K·λ/x`` gives ``σ_L = L·σ_x/x``, and ``Δd/d = (π/360)·y``
    is linear, so ``σ`` scales by the same constant.  A *combined*
    Gaussian-plus-Lorentzian size would need the cross-term and is not
    reported.  Each reading takes its own term as the whole broadening, so
    where both terms of a mechanism are non-zero the size is smaller than
    both readings and the strain larger than both (WP-2306).

    Attributes
    ----------
    path
        The parameter the reading was made from, such as ``phases.0.lor_size``.
    kind
        ``size`` for a domain size, ``strain`` for a strain.
    coefficient
        That parameter's value at the end of the fit. In degrees 2θ for ``lor_size``
        and ``lor_strain``, and in degrees squared for ``gauss_size`` and
        ``gauss_strain``. On a time-of-flight bank the two sizes are in Å⁻¹ and Å⁻².
    value
        The reading: a domain size in Å, or a strain Δd/d with no unit. It takes
        this one coefficient as the whole of the broadening. ``None`` where
        ``unavailable`` is ``at_zero`` or ``no_wavelength``.
    esd
        The esd of ``value``, in the same unit. ``None`` where ``value`` is, and
        where the fit gave the coefficient no esd.
    unavailable
        Why ``value`` or ``esd`` is missing. ``at_zero`` means the coefficient is zero
        or on its floor of zero, so there is no broadening to read. ``no_wavelength``
        means the source declares no wavelength to read a size by. ``not_measured``
        means only the esd is missing: the parameter was not refined, the data do not
        measure it, or the result came from ``rietx.replay``. ``None`` where both are
        there.
    lower
        The smallest size the data allow at 95 % confidence, in Å. Filled where the
        coefficient is under 1.645 of its esds from zero, and then quoted in place
        of ``value``. ``None`` for a strain, for a coefficient further from zero,
        and for one with no esd.
    upper
        The largest strain Δd/d the data allow at 95 % confidence, filled and quoted
        under the same condition. ``None`` for a size, for a coefficient further
        from zero, and for one with no esd.
    """

    path: str
    kind: Literal["size", "strain"]
    coefficient: float
    value: float | None = None
    esd: float | None = None
    unavailable: str | None = None
    lower: float | None = None
    upper: float | None = None


class PhaseMicrostructure(Base):
    """A phase's size and strain as physical numbers, with esds (WP-1131).

    Four coefficients, four readings: ``lor_size`` and ``gauss_size`` each
    imply a coherent domain size, ``lor_strain`` and ``gauss_strain`` each a
    Δd/d.  They are four *independent* columns in this package — unlike
    GSAS-II, which refines one magnitude per mechanism plus a Gaussian/Lorentzian
    mixing coefficient — so nothing makes them agree and
    :attr:`size_agreement` / :attr:`strain_agreement` report their ratio.

    Over a narrow 2θ range 1/cosθ and tanθ are nearly collinear (the
    Williamson-Hall problem).  What says whether the data settle a size *and* a
    strain is each term's esd with **both** free, since it is marginal over the
    other, and their pair in ``identifiability.top_correlations``.

    The width misfit the fit **left over** is another question, and the width
    ``TrendAnalysis`` in ``FitReport.trends`` answers it.

    Attributes
    ----------
    phase_index
        The phase's position in the structure's list of phases, from 0.
    phase_name
        The phase's name.
    wavelength
        The wavelength the sizes were read at, in Å: that of the source's strongest
        line, which is Kα1 for a Kα doublet. In a joint fit, that of the first
        pattern. ``None`` on a time-of-flight bank, whose sizes need no wavelength.
    scherrer_k
        The Scherrer constant K the sizes were read with. A size is proportional to
        it, so multiply by your K over this one to change convention.
    terms
        One reading for each of ``lor_size``, ``gauss_size``, ``lor_strain`` and
        ``gauss_strain``, refined or not. ``lor_strain`` is left out where the phase
        has a ``microstrain``, which replaces it.
    size_agreement
        The size from ``gauss_size`` over the size from ``lor_size``. It is the
        ratio of the Lorentzian width to the Gaussian one, so it says how the
        broadening divides between the two shapes and checks neither size. ``None``
        where either is missing, is read as a bound, or was refined and has no esd.
    strain_agreement
        The strain from ``gauss_strain`` over the strain from ``lor_strain``: the
        ratio of the Gaussian width to the Lorentzian one. ``None`` under the same
        conditions, and where the phase has a ``microstrain``.
    """

    phase_index: int
    phase_name: str = ""
    #: ``_main_line_wavelength``'s, the selector every size surface shares
    wavelength: float | None = None
    #: **Required, not defaulted** (WP-1076, and
    #: WP-1305's ``delta_bic`` precedent): a 0.0 here would read as an *answer*
    #: about a constant nothing set, and a size scales linearly in it, so a
    #: document written without one must fail to load rather than load with a
    #: K nobody chose
    scherrer_k: float
    terms: list[MicrostructureTerm] = Field(default_factory=list)
    #: It checks neither reading: at 1 the two terms are
    #: equal and the size is 0.61 of either one (WP-2306)
    size_agreement: float | None = None
    strain_agreement: float | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_leftover_verdict(cls, value: Any) -> Any:
        """Open a result or a report stored while the width trend's verdict had
        two fields here (1.14 and earlier).  It is on the trend itself, in
        ``FitReport.trends``."""
        gone = {"separable", "size_strain_collinearity"}
        if isinstance(value, dict) and gone & value.keys():
            value = {k: v for k, v in value.items() if k not in gone}
        return value

    def term(self, name: str) -> MicrostructureTerm | None:
        """The term for a coefficient name (``"lor_size"``, …), or None."""
        for t in self.terms:
            if t.path.rsplit(".", 1)[-1] == name:
                return t
        return None

    def __str__(self) -> str:
        """One row a term, each reading with its esd or its reason, then the
        agreement fields (WP-1545). The generic tree spent
        five lines on a term and printed a size as an unrounded float."""
        from .._display import MICROSTRUCTURE_HEADER, microstructure_sections, table_text
        head, rows, tail = microstructure_sections(self)
        body = table_text(MICROSTRUCTURE_HEADER, rows, "  ") if rows else []
        return "\n".join([head, *body, *("  " + line for line in tail)])


class MomentAngleTest(Base):
    """One round of the stationary-angle test on a stage's covariance (WP-1929).

    A moment's polar angle and azimuth have Jacobian columns that vanish at a
    direction the symmetry fixes, or one the powder average cannot tell from
    its mirror image (90° to a uniaxial structure's axis), because the pattern
    is even in the angle there.  The covariance equilibrates every column to unit norm, so near such
    a direction a column's direction is set by where the solver stopped, and
    so were the other esds.  The test moves ``paths`` together,
    everything else fixed, until every column is below
    ``MOMENT_DIRECTION_SUPPORT`` of the largest of its sites' modulus columns.
    The test then refits the other columns by one linear step at the stop and
    at that point.  ``statistic`` is the difference in data χ² over
    χ²_red·f², and ``cut`` the 95 % point of
    the χ̄² mixture for ``len(paths)`` one-sided directions (Self & Liang,
    1987; Shapiro, 1985).  The columns of a set that passes leave the
    covariance.  On a single fit
    ``Refinement.profile_interval`` computes such an angle's interval on
    request (WP-2354).

    The angles a caller's ``vars.X`` drives share its verdict.

    A set that fails and has more than one angle drops one and is tested
    again.  The dropped angle contributes most to the second-order change, or
    has the largest column where the Newton step did not reach the floor.

    ``half_widths`` is where the data χ² has risen by χ²_red·f², the
    step ``Refinement.profile_interval`` starts from for such an angle.

    Attributes
    ----------
    paths
        The free parameters tested together, by dot-path. Each is a moment angle, or
        a variable that drives only moment angles.
    reached
        Whether the test found a point where the pattern stops changing with these
        angles.
    statistic
        How far χ² rises from the fitted angles to that point, with the other
        parameters refitted by one linear step. It is in units of the reduced χ²
        times the square of the Bérar-Lelann factor. ``None`` where ``reached`` is
        false or the value is not finite.
    cut
        The largest ``statistic`` that passes, for this many angles at the 95 %
        level.
    zeroed
        Whether the angles passed. They then have no esd, and every other esd is
        worked out without them. Their values stay as fitted.
    stationary_at
        Where that point is: the value of each of ``paths`` there, in radians for an
        angle. Empty where ``reached`` is false.
    half_widths
        How far each of ``paths`` can move from ``stationary_at`` before χ² rises by
        one of those units, with every other parameter fixed. It is no esd. Empty on
        a round that failed. A path is missing where χ² does not curve with it.
    flat_rotation
        For a round that passed, one check per site that the pattern leaves free to
        turn about some axis. Empty where no site is. ``None`` where nothing was
        checked: the round failed, the fit was a joint fit, or the result is older
        than the field.
    """

    paths: list[str]
    reached: bool
    statistic: float | None = None
    cut: float
    zeroed: bool
    stationary_at: dict[str, float] = Field(default_factory=dict)
    half_widths: dict[str, float] = Field(default_factory=dict)
    #: the check of #1576 Q6, on each three-DOF site the round's angles move
    flat_rotation: list[FlatRotationCheck] | None = None


class FlatRotationCheck(Base):
    """Whether a passing stationary-angle round reached its point along a
    rotation the pattern cannot see (#1576 Q6).

    A uniaxial powder cannot see a rotation of the moment about its unique
    axis (Shirane, G., 1959, *Acta Cryst.* **12**, 282).  The flat-moment hold turns the moment onto that
    axis's meridian and holds the azimuth, so the polar angle then measures
    the angle to the axis.  Where the caller leaves the rotation free
    instead (the azimuth held or turned off by the caller, absent from the
    plan, or driven by a variable), a free angle can slide along it.  Its
    column then vanishes where the slide is tangent to the cone about the
    axis, and the test reads that point as a direction the pattern is even
    about, which it is not.

    Read at the round's stationary point, the other parameters at the fit's
    values.  ``axis`` is the hold's own probe of the site
    (``refine._flat_rotation_axis``).
    ``sin_psi`` is |u × s| for the moment's unit direction
    s.  ``overlap`` is the length of the rotation's unit tangent projected on
    the span of the free columns' own tangents, each read off the column's
    coefficients on the site's two angles (``ParameterTable.local_jacobian``),
    so a variable counts and one driving both angles counts once.  The hold's
    turn makes the free angles orthogonal to it.  ``fired`` is ``sin_psi`` above
    ``refine.FLAT_ROTATION_MOVE_FLOOR`` with ``overlap`` within
    ``refine.FLAT_ROTATION_SPAN_TOL`` of 1.

    Attributes
    ----------
    site
        The dot-path of the atom that carries the moment.
    axis
        The axis that the pattern cannot see the moment turn about. Its components
        are along unit vectors on a, b and c, as a moment's are.
    sin_psi
        The sine of the angle between the moment and that axis, at the point the
        test found. At 0 the moment lies on the axis, and turning about it changes
        nothing.
    overlap
        How much of that turn the free angles can follow, from 0 to 1. At 1 they can
        make the whole turn. It is also 0 where ``sin_psi`` is 0.
    angles
        What moves the site's two moment angles: the free parameter behind each, by
        the angle's dot-path. ``None`` for an angle that nothing free moves.
    fired
        Whether the moment is off the axis and the free angles can make the whole
        turn. The round then passed for that reason, and not because symmetry fixes
        the direction.
    """

    site: str
    axis: list[float]
    sin_psi: float
    overlap: float
    angles: dict[str, str | None] = Field(default_factory=dict)
    fired: bool


MomentAngleTest.model_rebuild()


def _fold_renamed(value: Any, old: str, new: str) -> Any:
    """A stored result's field read under the name a rename gave it.

    WP-2305 renamed the joint fit's "histogram" fields to "pattern"
    (``RefinementResult.histograms``, ``StageResult.unreached_histograms``),
    and #2020 ``DistortionTotal.driving`` to ``primary``.
    A result JSON written before then still opens, as every renamed field's
    does (``_migrate_v1_2_n_background_peaks``); an explicit new-name value
    wins.  A caller's keyword is folded too, since a validator cannot tell the
    two apart, and the attribute read names the new field (``_nearmiss``).
    """
    if isinstance(value, dict) and old in value:
        value = dict(value)
        legacy = value.pop(old)
        value.setdefault(new, legacy)
    return value


#: A joint path's ``hist.<h>.`` scope, or a constraint label's ``hist.<h> ``,
#: as a result written before WP-2305 spells it.
_LEGACY_SCOPE = re.compile(r"\bhist\.(?=\d+[. ])")


def _rescope_legacy_paths(value: dict) -> dict:
    """A stored joint result's ``hist.<h>.`` paths in the ``pattern.<h>.`` spelling.

    The fields fold by name (:func:`_fold_renamed`), but a joint result also
    carries the old scope in its *values*: every per-pattern row of
    ``parameters``, each finding's ``where``, the background screen's keys.
    Left alone, :meth:`RefinementResult.for_pattern` keeps every pattern's
    rows in each view and routes no scoped finding to it.  The repair is on
    the document's text, as :mod:`rietx.schemas.migrate` repairs a renamed
    dot-path, since a path is not confined to one field.  Only a document that
    still carries ``histograms`` is touched, so a current result never is; a
    document holding live models rather than JSON values is left as it is.
    """
    try:
        text = json.dumps(value)
    except (TypeError, ValueError):
        return value
    return json.loads(_LEGACY_SCOPE.sub("pattern.", text))


class StageResult(Base):
    """One stage's outcome.

    ``status`` is the solver's, and the vocabulary is **exactly the three
    terminations the solver produces** — ``optimize/least_squares.py`` builds
    its outcome three ways and there is no fourth.  It admitted a
    ``"skipped"`` until WP-1076; nothing anywhere set it, so a consumer writing
    an exhaustive match handled a branch that could not occur and a reader of
    the type inferred a skip mechanism the package does not have.  A stage a
    plan does not run produces no ``StageResult`` at all, which is the honest
    way to say the same thing.  A solve stopped on a model that is not finite
    is one more way to reach ``"diverged"``, never a fourth word: its stage
    ends at its start and ``STAGE_NOT_FINITE`` says so (WP-2048).
    """

    name: str
    status: Literal["converged", "max_iter", "diverged"]
    #: residual evaluations the solve made, the start included: scipy's
    #: ``nfev`` on both drivers, and the unit ``Stage.max_iter`` × 4 caps
    #: (``NFEV_PER_ITERATION``, WP-1937)
    n_iterations: int
    #: ½·Σ of the squared weighted residuals, restraint and penalty rows
    #: included (scipy's convention), so χ² is twice it
    cost_initial: float
    cost_final: float
    freed: list[str] = Field(default_factory=list)
    #: the relative cost-decrease tolerance this stage actually stopped at, or
    #: ``None`` for the solver default (1e-9) — which is what the last
    #: declared stage and the closing stage take, and what every stage of every fit before
    #: WP-1123 took.  Recorded because it is otherwise unrecoverable from a
    #: result: the plan's schedule (``RefinementPlan.intermediate_ftol``) and a
    #: stage's own ``Stage.ftol`` both land here, and a consumer comparing two
    #: fits' parameter shifts needs to know whether they were converged the
    #: same way.
    ftol: float | None = None
    #: the shift test this stage stopped on, in esd: the solve ended at the
    #: first point where no free parameter's undamped Gauss-Newton shift
    #: reached this fraction of its esd, ftol still the backstop (WP-2317 R6;
    #: ``RefinementPlan.shift_over_esd_tol``, which a plan's last declared and
    #: closing stages take).  ``None`` for a stage that stopped on its ftol
    #: alone: every intermediate stage, a stage declaring its own ftol, a
    #: stage under ``solver="trf"``'s plan where the test was asked but the
    #: driver has none, and every stage of every fit before WP-2317.
    #: Recorded for ``ftol``'s reason.  ``termination`` reads
    #: ``shift_over_esd`` where the test, not the ftol, ended the solve.
    shift_over_esd_tol: float | None = None
    #: the shift test's reading at the last point it read, in esd (WP-2317
    #: R6): the largest shift over its esd in the undamped Gauss-Newton step,
    #: the number the stop compared with :attr:`shift_over_esd_tol`.  Its esd
    #: reads χ²_red at no more than 1 and leaves out the Bérar-Lelann factor
    #: (``optimize.lm._max_shift_over_esd``).  ``Statistics.max_shift_over_esd``
    #: reads the same step where the test ended the solve, and the last
    #: accepted step otherwise, against the reported esd, which carries
    #: χ²_red above 1 and that factor; so this reading can be the larger.
    #: Under the test's value where ``termination`` is ``shift_over_esd``.
    #: Where the ftol or the budget ended the solve it is the last reading,
    #: usually over the value: a reading under it that a turned curvature
    #: sent back to the solve stays recorded if the budget ends first.  Past
    #: ``optimize.lm.BVLS_MAX_COLUMNS`` columns it is the test's upper bound
    #: on that shift.  ``None`` where no test ran (``shift_over_esd_tol`` is
    #: ``None``, or the stage took no iteration) and in a result stored
    #: before the field.  Writers: the three runners that build a
    #: ``StageResult``, copied from ``LSQOutcome.shift_over_esd``.
    shift_over_esd: float | None = None
    #: how far the undamped step :attr:`shift_over_esd` was read on is
    #: predicted to lower χ², as a fraction of it (#2721,
    #: ``optimize.lm._predicted_fall``).  The shift test does not stop a stage
    #: while this is over ``schemas.plan.PREDICTED_CHI2_REDUCTION_TOL``, 1 %: on
    #: correlated parameters every single shift can be small against its esd
    #: while the step they make together still lowers χ² a lot.  The χ² is
    #: every row the solver minimises, restraint and penalty rows included,
    #: and the fall is the linear model's.  What a fall left behind does to an
    #: esd is measured at that constant.  Read at the point the
    #: stage ended on where ``termination`` is ``shift_over_esd``; a stage the
    #: ftol or the budget ended may have stepped once more since, and then the
    #: reading is of the point before.  ``cost_initial`` and ``cost_final`` say
    #: what the stage gained.  ``None`` wherever ``shift_over_esd`` is, and in
    #: a result stored before the field.  Writers: that field's, copied from
    #: ``LSQOutcome.predicted_chi2_reduction``.
    predicted_chi2_reduction: float | None = None
    #: the fraction of each peak's area this stage's windows dropped, or
    #: ``None`` for ``forward.WINDOW_AREA_TOL`` — what every declared stage
    #: takes.  A plan's closing stage runs at ``closing_window_tol`` (WP-2002,
    #: the sixth round's Q1 and Q2), a stage run by hand at the fraction it
    #: ran at, and the result's curves and statistics are measured at the last
    #: stage's.  So a reader rebuilding the model from
    #: ``RefinementResult.parameters`` passes
    #: ``forward.recorded_window_tol(this)`` to ``compile_model`` to reproduce
    #: them, ``compile_model``'s own default being the closing stage's
    #: fraction: the 2 % and 0.1 % windows of one answer differ by up to 0.6 %
    #: in χ².  ``None`` on a time-of-flight bank's stages whatever the plan's
    #: closing fraction: its windows are sized by ``lorentz_window_tol`` below,
    #: and no run read this one.
    window_area_tol: float | None = None
    #: the per-side area fraction of each peak's **Lorentzian component** this
    #: stage's frozen windows were sized to leave outside on a time-of-flight
    #: bank (issue #193), read off the model the stage ran on — ``1e-2`` for an
    #: intermediate stage under the default schedule
    #: (``RefinementPlan.intermediate_lorentz_window_tol``), ``1e-4``
    #: (``forward_tof.TOF_WINDOW_AREA_TOL``) for the last declared stage and
    #: the closing stage.  ``None`` where no Lorentzian window was sized at
    #: all: a constant-wavelength stage, a Gaussian-branch bank, and a stage
    #: recorded by a runner that does not write it (``joint.py``, which
    #: refuses a bank).  Recorded for ``ftol``'s reason: a coarse stage's
    #: numbers are never the reported ones, and a reader comparing two fits'
    #: stage trajectories must be able to see which stages were coarse.
    lorentz_window_tol: float | None = None
    #: the share of the Bragg intensity this stage's frozen windows dropped at
    #: its answer, against windows sized there (``forward.window_loss``,
    #: WP-2047).  Windows are sized when a stage compiles, so a peak that moves
    #: or broadens during the solve spills past them, and the stage may have
    #: fitted that loss rather than the data.  Negative where the peaks
    #: narrowed.  Past ``recorded_window_tol(window_area_tol)`` the frozen
    #: windows drop more than the compile allows each peak, and
    #: ``STAGE_WINDOWS_STALE`` reports the stage when its answer reaches the
    #: result (the last stage, and the one before a closing stage); an
    #: earlier stage is refitted by every later one.  At most 1.73 % at the 2 %
    #: tolerance on the four acceptance protocols, and 73 % on the QPA
    #: round-robin chain's runaway before WP-2045.
    #:
    #: ``None`` means nobody looked: a result stored before the field, or a
    #: stage with no Bragg intensity to compare.  Writers: the three runners
    #: that build a ``StageResult``.
    window_loss: float | None = None
    #: the ``window_loss`` this stage's first solve ended on, where it passed
    #: ``recorded_window_tol(window_area_tol)`` and the stage was solved once
    #: more (WP-2317 R7): compiled again at that answer and solved from it, or,
    #: in a Rietveld fit where that answer fitted no better than the stage's
    #: start on windows sized from what it frees, solved from its start on the
    #: uniform slack.
    #: The history node tells the two apart: ``NodeAction.movement_slack`` is
    #: ``False`` after a restart of a stage a later one refits.  The
    #: stage sizes its windows' movement slack from the position parameters it
    #: can move, and this refit is what bounds a movement past them; the
    #: record's ``window_loss``, cost and iterations are then the second
    #: solve's answer, the starting cost of the first solve (of the second
    #: after a restart) and both solves' iterations.  ``None`` where no window refit ran (a Pawley regroup
    #: alone re-solves with this ``None`` and ``pawley_regrouped`` set): the
    #: first loss was within the tolerance (``window_loss`` says by how much), the stage declared its own
    #: ``window_slack_deg``, it stopped on a non-finite model, or it ran in a
    #: joint fit, whose runner does not refit.  Writers: ``Refinement``'s two
    #: stage runners.
    window_refit_loss: float | None = None
    #: the Pawley intensities (one per reflection, or per set of reflections the
    #: lattice forces to coincide) whose overlap group or on-data flag this
    #: stage's first solve changed, where the stage was compiled again at that
    #: answer and solved once more from it (WP-2317).  The equal-split
    #: restraint is grouped by the peaks where the stage compiles, and a stage
    #: that moves or reshapes the peaks otherwise ends under groups for peaks it
    #: no longer draws.  The record then reads as ``window_refit_loss``'s does,
    #: and one re-solve serves both, so both can be set.
    #: ``None`` where no such refit ran: another mode, no column moved, a
    #: stage a later one follows (the next compile regroups), a non-finite
    #: stop, or a joint fit.  Writers: ``Refinement``'s two stage runners.
    pawley_regrouped: int | None = None
    #: the Le Bail cycles this stage's partitions ran, in order: before the
    #: solve, then after it, a Newton iteration of a settled partition counting
    #: as one (WP-2316).  A stage the
    #: solve stopped has only the partition before it.  Empty where none ran:
    #: a Rietveld or a Pawley stage.
    lebail_cycles_run: list[int] = Field(default_factory=list)
    #: did every partition of this Le Bail stage meet ``lebail_tol`` under its
    #: cap?  ``None`` where nothing was asked: another mode, or a fixed count.
    lebail_settled: bool | None = None
    #: the stage's Rwp at the values it ended on, measured on its own frozen
    #: compile: the number the ``stage_end`` event carries, so a caller keeping
    #: the best stage reads it here rather than from the event log (WP-1334).
    #: A joint fit's is pooled over its patterns; the event carries each
    #: pattern's beside it.  The result's own ``statistics.rwp`` is measured
    #: on a compile at the answer, so the last stage's differs from it by the
    #: frozen windows alone.  Not comparable across stages that fit different
    #: ranges or modes.
    #:
    #: ``None`` means a result stored before the field.  Writers: the three
    #: runners that build a ``StageResult``, on every stage.
    rwp: float | None = None
    #: *which* test ended the solve, where :attr:`status` says only whether it
    #: converged: the ``stage_end`` event's ``termination``, copied from the
    #: driver's outcome (``LSQOutcome.termination``, WP-1334).  The default LM
    #: driver writes ``ftol_runs`` (three small relative decreases),
    #: ``no_descent`` or ``exhausted_fp64`` (nothing downhill the cost can
    #: resolve), ``slow_descent`` (``optimize.lm.SLOW_DESCENT_ESD``: at its
    #: last rate another 300 evaluations would have lowered χ² by less than
    #: one esd's worth), ``shift_over_esd`` (no free parameter's undamped
    #: shift reached :attr:`shift_over_esd_tol` of its esd, and
    #: :attr:`predicted_chi2_reduction` was within its limit, WP-2317) and
    #: ``max_nfev`` (the budget ran out).  A profile's refit also writes
    #: ``chi2_fall`` and ``chi2_out_of_reach`` (``optimize.lm.ProfileStop``);
    #: no fit does, and ``FractionProfilePoint.status`` shows the second.
    #: ``solver="trf"`` writes scipy's ``ftol``, ``xtol``, ``ftol+xtol`` and ``max_nfev``, and
    #: until 1.15 ``gtol``.  A model that stopped being finite writes
    #: ``non_finite_residual`` or ``non_finite_jacobian`` (WP-2048).  The
    #: status follows from it: ``max_nfev`` and ``chi2_out_of_reach`` are
    #: ``"max_iter"``, a non-finite
    #: stop ``"diverged"``, the rest ``"converged"``, ``slow_descent`` included
    #: (Yue's ruling of 2026-11-03; ``STAGE_SLOW_DESCENT`` names such a stage).
    #: An open vocabulary, like a guard's ``code``.
    #:
    #: ``None`` means a result stored before the field, or a stage with no
    #: free parameter, where no test was consulted.  Writers: the three
    #: runners that build a ``StageResult``.
    termination: str | None = None
    #: steps the bounded-LM driver held on a linear-inequality constraint (the
    #: Stephens strain cone, the Γ_G² floor of WP-1938 D7, the Γ_L floor of
    #: WP-2002, or a tied parameter's own bounds of WP-1325) during this
    #: stage, in a joint fit too: the step for the box alone crossed a row, and the step solved
    #: over the box and the rows replaced it (WP-1938 D8; the name is from
    #: before D8, when such a step was truncated).  A cone row counts when
    #: the step for the box alone crosses its face, and not where the step
    #: is only stopped short of it (WP-2317).  Always 0 under
    #: TRF, which has no such vocabulary.  It counts the search, never the
    #: answer: a rejected trial counts, and so does a crossing the fit later
    #: left.  Where the *final* stage's answer still sits on such a face, a
    #: ``CONSTRAINT_ACTIVE`` diagnostic says so — the only signal that a
    #: declared constraint was active rather than merely present (WP-0601).
    n_constraint_truncations: int = 0
    #: trial cells this stage's residual refused as degenerate (zero or
    #: negative volume, ``crystallography.lattice.DegenerateCellError``)
    #: rather than warning about and returning NaN — issue #283.  ``Cell``'s
    #: six parameters declare no bounds of their own (deliberately; see
    #: ``schemas.structure.Cell``'s docstring), so an underdetermined cell
    #: stage can reach a degenerate metric often, not rarely — this is the
    #: count of every trial pushed back out rather than crashing the stage,
    #: and 0 only means this particular stage never reached one.
    #: Additive field, defaulted to 0 (the honest "never happened" state);
    #: bumped with this change, ``SCHEMA_VERSION`` 0.19 → 0.20 (see the
    #: note in ``docs/contracts/schema.md``).
    n_degenerate_cell_probes: int = 0
    #: decompositions this stage's solve and esds repeated with LAPACK's
    #: QR-iteration driver because the divide-and-conquer driver stopped
    #: without converging (``optimize.lapack``): the same decomposition by
    #: another route, so the answer is the one a converging build computes.
    #: Met on macOS's system LAPACK, whose ``gesdd`` failed on a TRF step on
    #: CPD brucite that OpenBLAS's decomposed (WP-2002).  0 means no
    #: decomposition needed it.
    n_lapack_fallbacks: int = 0
    #: paths this stage **held** although the plan had freed them: the
    #: structural parameters of a phase the data could not see at stage start
    #: (the screen ``CompiledModel.phase_support`` below
    #: ``PHASE_SUPPORT_SIGMA``), or whose scale was not that significant
    #: against the counting noise at the stage's answer (WP-1523), which
    #: reach the pattern only through ``scale × |F|² × profile`` and are
    #: therefore a flat direction the solver would spend its budget walking
    #: (WP-1301).  Disjoint from :attr:`freed` by construction — a held path is
    #: dropped from it — so the two together say exactly what refined.  Empty
    #: on every fit with no unsupported phase, which is every fit that is
    #: working; the phase's own ``scale`` is never held on its significance,
    #: because that is how a phase legitimately climbs out of the noise — except
    #: a phase with no reflection in the fitted range, whose scale column is
    #: zero at every value and is held too (WP-1958), at any
    #: ``phase_support_sigma``.
    #: Since WP-1342 these are **columns**, not names: a caller's ``vars.X``
    #: driving that cell is what stopped moving, and a path under
    #: ``phases.{ip}.`` need not appear here at all.  What each held column
    #: also stopped is :attr:`held_reach`.
    held: list[str] = Field(default_factory=list)
    #: per held column, the tied entries it also stopped — the other half of
    #: :attr:`held`, and what lets a reader of this record find the *phase*
    #: a held ``vars.X`` was about (WP-1342).  Carried beside ``held`` rather
    #: than folded into it because the two are asked for by different
    #: consumers: ``held`` is the set the verb passed to ``set_vary`` and the
    #: set :attr:`freed` is made disjoint from, while this is the account
    #: ``PHASE_UNCONSTRAINED`` is built from.
    #:
    #: **Only the columns that drove something else**, and every tie counts,
    #: not only a caller's: holding a cubic ``a`` stops ``b`` and ``c`` with
    #: it, and a reader should not have to know the crystal system to learn
    #: that.  A column that moved nothing else is absent rather than mapped to
    #: an empty list, so ``held`` and the values here together are every value
    #: the stage froze.
    held_reach: dict[str, list[str]] = Field(default_factory=dict)
    #: per phase whose displacement parameters this stage **held** because the
    #: fitted range cannot separate them from the phase's scale (WP-1534), the
    #: separation measured at stage start (or, for a phase the support hold
    #: released inside the stage, before its second solve): the sine of the
    #: angle between the
    #: phase's scale column and its uniform-B column
    #: (``refine._scale_b_separation``), under
    #: ``refine.SCALE_B_SEPARATION_FLOOR``.  Keyed by phase index.  The held
    #: columns themselves are in :attr:`held`, beside WP-1301's and WP-1327's;
    #: this is what says which of them were held on this test and why.
    #:
    #: A hold on the frozen reflection list, so — unlike WP-1301's — never
    #: released inside the stage: a phase with one d-spacing in range keeps it
    #: whatever the solve does.  It feeds ``SCALE_B_INSEPARABLE``.
    #:
    #: **``None`` means nobody looked**: a result stored before this field, and
    #: every stage of a joint fit, whose runner does not ask the question.
    #: Both single-pattern runners write a mapping on every stage, so an
    #: empty one is a stage that looked and held nothing on this test.
    scale_b_held: dict[int, float] | None = None
    #: per instrument width column this stage **held** because free specimen
    #: widths have its angular dependence (WP-2002), the specimen columns it
    #: pairs with: U with ``gauss_strain`` and ``gauss_size`` (tan²θ in Γ_G²;
    #: the size's 1/cos²θ is 1 + tan²θ, so it is flat with U and W together,
    #: and W, the constant width, is never held), X with ``lor_size`` (1/cosθ in
    #: Γ_L), Y with ``lor_strain`` (tanθ in Γ_L).  The data see each
    #: angular term only as a total, so with both sides free it walks along a
    #: flat direction.  The instrument side is held at the value the stage
    #: started from, which is how every program that separates the two does
    #: it, by fixing the instrument from a standard (``docs/practice.md``), and
    #: the specimen value is then the width the instrument does not account
    #: for.  Where the instrument value was fitted on this specimen instead,
    #: it carries that stage's split.  The held columns are in :attr:`held` too.
    #:
    #: Held where the null space of the totals is not empty
    #: (``refine._width_twin_flats``): one seen phase whose specimen width is
    #: held pins the instrument term for every phase, and nothing is held.
    #: One pair is held by rule instead: a free Stephens block locks
    #: ``lor_strain`` and takes its place as Y's twin, flat exactly at its
    #: isotropic seed and near it after, so Y is listed here with the block's
    #: columns; a held block pins Y like a held ``lor_strain``.  The test reads
    #: no bound, so a specimen width that ends on its floor of 0 stays paired
    #: with a held instrument term.  Asked at stage start and again before a
    #: second solve, never released inside the stage.
    #:
    #: ``None`` means a result stored before the field.  Every runner writes a
    #: mapping, and an empty one is a stage that held nothing on this test.
    width_twins_held: dict[str, list[str]] | None = None
    #: paths held at stage start and **released within the same stage**: the
    #: phase rose above support while the stage solved, so the hold was lifted
    #: and the stage solved a second time (once — never a third) with them
    #: free.  They refined in this stage, which is why they are not in
    #: :attr:`held`; the cost of both solves is in :attr:`n_iterations`, and
    #: :attr:`cost_initial` is still the cost the stage started at.
    released: list[str] = Field(default_factory=list)
    #: per three-DOF moment site whose azimuth this stage held as part of a
    #: flat **combination** of its two angles (issue #599) — a uniaxial powder
    #: on axes whose frame pole is not the unique axis, R-3m:R about [111] —
    #: the flat rotation axis, as crystal-axis components of a unit vector in
    #: the magCIF unit-vector metric.  Keyed by site (``phases.i.atoms.j``).
    #: A site whose azimuth is flat on its own (the P4/mmm case) is not here.
    #: Empty on every fit where no such site was held.
    moment_flat_axes: dict[str, list[float]] = Field(default_factory=dict)
    #: the sites of :attr:`moment_flat_axes` whose moment the stage **turned**
    #: about that axis, onto the meridian through it, before holding the
    #: azimuth — a move the data cannot see, checked against the
    #: flat-direction floor before it was written, and the one correction
    #: here that changes the direction a fit reports.  A site in
    #: :attr:`moment_flat_axes` and not here was held where it was, because
    #: the turned moment did not reproduce the pattern to that floor.
    moment_turned: list[str] = Field(default_factory=list)
    #: paths this stage's ``turn_on`` matched and did **not** free, because
    #: the caller had declared a hold on them (WP-1435,
    #: ``Refinement.hold``).  The record of which declaration won: a plan's
    #: glob loses to a hold, and before this the glob won in silence while
    #: the model still read ``vary=False``.
    #:
    #: Disjoint from :attr:`freed` (a blocked path never entered it) and from
    #: :attr:`held`, which is WP-1301's separate thing — a *stage's* reading
    #: of what the data can see, decided per stage and lifted at the next.
    #: This one is the caller's, and it persists until ``unhold``.
    #:
    #: Empty on every fit where no hold was declared, which is every fit that
    #: predates this field.  It feeds ``HOLD_BLOCKED_PLAN``.  A path the
    #: same stage's ``turn_off`` matches is left out: the stage did not want
    #: it free (WP-2208).
    blocked_by_hold: list[str] = Field(default_factory=list)
    #: paths this stage's ``turn_off`` fixed after its frees (WP-2208), in
    #: table order: the free paths it took, never a row that was already
    #: fixed or held; a joint fit names them as :attr:`freed` does.  Disjoint
    #: from :attr:`freed`.  Empty for a stage that declares no ``turn_off``,
    #: which is every stage before the field, and the empty list is then the
    #: truth: no stage could fix anything.  Writers: the three runners that
    #: build a ``StageResult``.
    fixed: list[str] = Field(default_factory=list)
    #: paths this stage's ``turn_off`` matched and left free, because the
    #: caller set them to refine (``Parameter.vary`` is ``True``, WP-2341):
    #: a row set to refine is refined in every fit, and a plan's fix loses to
    #: the setting as its free loses to a fixed one.  Disjoint from
    #: :attr:`fixed`.  Empty for a stage that declares no ``turn_off``, and on
    #: a fit where nothing is set to refine.  Writers: the two single-pattern
    #: runners (``Refinement.fit``, ``Refinement.run_stage``); a joint fit
    #: reads no setting yet (WP-2341 task B5), so it keeps nothing and writes
    #: the empty list truthfully.
    kept_by_setting: list[str] = Field(default_factory=list)
    #: paths set to refine (``Parameter.vary`` is ``True``, WP-2341) that this
    #: stage's intensity mode fixed: Le Bail and Pawley fix every atom row,
    #: and the mode is ``fit``'s argument, unknown when the setting was
    #: written, so the mode outranks the setting and the stage says so
    #: (clause 9).  Empty under Rietveld and on a fit where nothing is set to
    #: refine.  Writers: the two single-pattern runners; empty on a joint fit,
    #: for :attr:`kept_by_setting`'s reason.
    fixed_by_mode: list[str] = Field(default_factory=list)
    #: the **literal** paths, and the retired spellings, in this stage's
    #: ``turn_on`` that name no parameter of the model, in plan order
    #: (WP-1414, issue #265).  A literal is a ``turn_on`` entry with no
    #: ``*``, ``?`` or ``[``: it names one parameter,
    #: so missing it is a typo or a renamed path, and whatever the stage was
    #: meant to refine was not.  A *pattern* that matched nothing is not here,
    #: because that is how the shipped plans reach components a model may not
    #: declare, unless it is written under a spelling a release retired
    #: (``instrument.background_peaks.*``, WP-1102), which can only be a
    #: rename the plan missed, or names one atom its phase lacks
    #: (``phases.0.atoms.O5.dof.*``, WP-2140); nor is a row that exists and was declined (locked, tied or
    #: held), which :attr:`freed` omits and ``ParameterRow.held_because``
    #: explains.  On a joint fit, known means a bare path of some pattern or
    #: a scoped ``pattern.h.…`` one.  It feeds ``STAGE_PATH_UNKNOWN``.
    #:
    #: **``None`` means nobody looked**, and every runner writes a list, so an
    #: empty one is a stage that was checked and named nothing missing.  The
    #: default is for a result stored before this field: a typo'd literal
    #: freed nothing in silence then too, so ``[]`` there would claim a check
    #: that never ran (WP-1076's rule; ``RefinedParameter.at_bound`` is the
    #: precedent).  Writers: the three runners that build a ``StageResult``.
    unknown_paths: list[str] | None = None
    #: joint fits only: per pattern this stage's globs **reached elsewhere
    #: and not there**, the globs that did (WP-1414, issue #265's comment).
    #: Keyed by pattern index.  Pattern ``h`` is here when no glob
    #: addressing it matched any of its rows while one of those globs matched
    #: another pattern's — ``instrument.profile.*`` freeing the
    #: constant-wavelength pattern and nothing on a bank.  A glob scoped to
    #: another pattern (``pattern.0.…``) does not address ``h``, and a row that
    #: exists but is locked, tied or held counts as reached, so a deliberate
    #: plan stays out of it.  Written ``{}`` by a single-pattern fit, where
    #: there is no elsewhere to have reached, and ``None`` — nobody looked —
    #: only on a result stored before the field, for :attr:`unknown_paths`'
    #: reason.  It feeds ``STAGE_FREED_NOTHING``.
    unreached_patterns: dict[int, list[str]] | None = None
    #: each row this stage lifted before solving, and the value it started at
    #: in column units (WP-1930).  Three writers put a row here.  The runner
    #: itself starts an FCJ axial ratio the stage newly frees on zero at
    #: :data:`~rietx.model.forward.AXIAL_SL_START` (S/L) or
    #: :data:`~rietx.model.forward.AXIAL_HL_START` (H/L), never at its
    #: partner's value, and a tied pair at the mean of the two
    #: (:func:`~rietx.model.forward.apertures_to_lift`, WP-1955), both less
    #: where the pattern's peaks are too narrow or too low for that tail
    #: (:func:`~rietx.model.forward.axial_start_scale`, WP-2012), on every
    #: stage and in both runners.  The stage's own
    #: :attr:`~rietx.strategy.staged.Stage.seed`, through
    #: :meth:`~rietx.params.vector.ParameterTable.seed_floored`, starts a
    #: freed row sitting exactly on a floor of 0 or above at the seed.  Its
    #: :attr:`~rietx.strategy.staged.Stage.strain_seed`, through
    #: :meth:`~rietx.params.vector.ParameterTable.seed_stephens`, puts a freed
    #: all-zero Stephens block on the isotropic ray, and every DOF of that block
    #: is here at the value the seed wrote, a zero coefficient of the ray
    #: included (WP-2002, B14).  Those rows sit at zero rather than on a floor,
    #: since a Stephens DOF is unbounded below.  The same strain seed is where
    #: a block that started the stage outside its cone is moved under LM: its
    #: DOFs are here at the value written, and :attr:`strain_start_moved` holds
    #: what they held before (WP-2018 C12).  The joint fit's runner writes
    #: both seeds through :class:`~rietx.params.multi.MultiParameterTable`'s
    #: twins, keyed by the joint column (WP-2239): a shared block's DOFs under
    #: their bare paths, a per-pattern one's under ``pattern.N.``.
    #: WP-1930's floor seed sized by unit went with WP-1938: it existed because
    #: a softplus column at its floor was twelve orders below its neighbours,
    #: and a row refined in its own units has its physical column there.
    #: ``None`` means a result stored before the field; all three runners write
    #: a mapping, and an empty one is a stage that lifted nothing.  A result
    #: stored before B14 lacks the Stephens rows of a stage that seeded them.
    seeded: dict[str, float] | None = None
    #: each parameter this stage **tied** to another before solving, and the
    #: one it follows (WP-2012).  One writer: a stage at
    #: :attr:`~rietx.strategy.staged.Stage.tie_axial_ratios` ``"auto"`` makes the
    #: axial ratio H/L follow S/L where no slit height is declared.  The tie
    #: stands after the stage, among the refinement's own
    #: (``Refinement.untie`` releases it), so a later stage or a second fit
    #: that finds it standing records nothing here.  A joint fit names the
    #: pattern, ``pattern.N.``.  ``None`` means a result stored before the
    #: field; every runner writes a mapping, and an empty one is a stage that
    #: tied nothing.
    tied: dict[str, str] | None = None
    #: each DOF of a Stephens block this stage **moved onto the isotropic
    #: ray** before solving, at the value the block held when the stage first
    #: moved it (WP-2018 C12, ruled by the maintainer 2026-11-17).  That is
    #: the caller's value on a stage that starts from the caller's model, and a
    #: fitted one on a later stage, which starts from the previous stage's
    #: answer, or on a block only the stage's refit pass moves, which starts
    #: from the first solve's answer.  Under the
    #: default LM driver σ²(M) ≥ 0 is held only from a start inside the cone,
    #: so a freed block that starts outside it on the stage's reflections
    #: (the drop test of
    #: :func:`~rietx.optimize.least_squares.strain_cone_outside`) is put on
    #: the ray at the stage's :attr:`~rietx.strategy.staged.Stage.strain_seed`,
    #: or at :data:`~rietx.strategy.staged.STRAIN_SEED_PPM` where the stage
    #: names none; the value written is in :attr:`seeded`.  Without the move
    #: the driver fitted such a block with no cone for the whole plan, and
    #: brucite ended with 19 of 43 reflections at negative variance.
    #: ``solver="trf"`` holds no cone and moves nothing.  ``None`` means a
    #: result stored before the field; every runner writes a mapping, and an
    #: empty one is a stage that moved nothing, which is every stage whose
    #: Stephens block starts inside the cone or is all zero.
    strain_start_moved: dict[str, float] | None = None
    #: the stationary-angle test the stage's covariance ran (WP-1929), one
    #: :class:`MomentAngleTest` per round in the order they ran.  A round with
    #: ``zeroed`` set names the angles whose columns left the covariance: they
    #: stayed free, kept their values and carry no esd.  Its writer is the
    #: solve (``LSQOutcome.moment_angle_tests``), copied here unchanged by all
    #: three runners.  ``None`` means no test ran: no moment angle was free
    #: beside its free modulus, the stage computed no covariance, or the result
    #: was stored before the field.  It feeds ``MOMENT_ANGLE_STATIONARY``.
    moment_angle_tests: list[MomentAngleTest] | None = None
    #: the free cell parameters this stage **put back** at the values it
    #: started from, because a cell parameter of their phase left the safety
    #: window while the stage solved (±15 % on a length, ±6° on an angle:
    #: ``params.vector.CELL_SAFETY_FRACTION``; WP-2002, B8).  The phase's whole
    #: free cell goes back, a parameter that stayed inside the window included.
    #: Found after the stage's first solve, the cell is held and the stage
    #: solves once more without it, the collapse's path (WP-1301), and the next
    #: stage frees it again.  Found after that second solve, there is no third:
    #: the value goes back, the column stays free in the answer, and its esd is
    #: withheld.  ``CELL_RUNAWAY`` names the paths and says which happened.
    #:
    #: Disjoint from :attr:`freed` and from :attr:`held`: a path the collapse
    #: also holds is in ``held``.  Writers: the three runners that build a
    #: ``StageResult``, ``Refinement.fit`` and ``Refinement.run_stage`` from
    #: ``Refinement._run_stage``'s record, and ``JointRefinement.fit``
    #: from its own stage loop.  ``None`` means a result stored before the
    #: field; every runner writes a list, and an empty one is a stage that put
    #: nothing back, which is every stage of an ordinary fit.
    cell_reset: list[str] | None = None
    #: the free parameters this stage **restored** to the values it started
    #: from and held, because the answer of its first solve found them flat
    #: (WP-1301, B1; recorded since WP-2002, B14).  Two readings of the answer
    #: put a column here, and both take the same restore, hold and one second
    #: solve.  A column moving only phases whose scale is under the plan's
    #: ``phase_support_sigma`` there collapsed with its phase.  A moment
    #: direction whose turn no longer moves the pattern went flat while the
    #: stage ran.  The first solve's values for them were the walk, not a
    #: measurement, and are gone.  A held column of a phase an earlier stage
    #: walked is here too, on the stage that holds it back where the fit began.
    #:
    #: A subset of :attr:`held`, which also carries the columns held at stage
    #: start, so a column in ``held`` and not here was held before anything
    #: solved.  Disjoint from :attr:`released`, from :attr:`freed` and from
    #: :attr:`cell_reset`: a cell the runaway reset and the collapse both reach
    #: is here.  Writers: the three runners that build a ``StageResult``,
    #: ``Refinement.fit`` and ``Refinement.run_stage`` from
    #: ``Refinement._run_stage``'s record, and ``JointRefinement.fit``
    #: from its own stage loop.  ``None`` means a result stored before the
    #: field; every runner writes a list, and an empty one is a stage whose
    #: answer restored nothing, which is every stage of an ordinary fit.
    collapsed: list[str] | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_floor_unseeded(cls, value: Any) -> Any:
        """Open a result stored while the floor seed existed (WP-1930 to 1938).

        ``floor_unseeded`` named the freed softplus rows that seed could not
        size, and fed ``SOFTPLUS_FREED_AT_FLOOR``.  Both went with the seed
        (WP-1938), so nothing writes the field and nothing could read it.  A
        stored value is dropped rather than refused under ``extra="forbid"``,
        because old documents open.
        """
        if isinstance(value, dict) and "floor_unseeded" in value:
            value = dict(value)
            value.pop("floor_unseeded")
        return _fold_renamed(value, "unreached_histograms", "unreached_patterns")


class Radiation(Base):
    """The radiation a pattern was fitted with, as the compiled model held it
    at the answer.

    WP-2042.  Recorded so a figure of the result can name its source the way a figure
    of the pattern does: ``result.plot()`` labels its 2θ axis ``2θ (degrees),
    Cu Kα, λ = 1.54059 Å`` through the rule ``PatternData.plot()`` uses.  The
    record is the source's facts and never the label, so the rule stays one
    piece of code and decides at read time.

    ``wavelengths`` are the refined values when a wavelength was freed, which
    is why a calibrated λ names no anode: only lines equal to a radiation
    table entry to the last digit do.

    Attributes
    ----------
    kind
        ``xray_cw`` and ``neutron_cw`` are X-rays and neutrons of fixed wavelength.
        ``neutron_tof`` is a time-of-flight bank.
    wavelengths
        The wavelength of each emission line at the end of the fit, in Å, the
        primary line first. Empty for a time-of-flight bank.
    dispersion
        The f′ and f″ used, in electrons. There is one list per phase, holding one
        entry per emission line, and an entry gives ``(f′, f″)`` by species. A
        phase's list is empty where no anomalous scattering was used, and the whole
        field is empty for a time-of-flight bank. ``None`` in a result saved before
        the field existed.
    """

    #: ``Source.kind`` of the pattern: ``"xray_cw"``, ``"neutron_cw"`` or
    #: ``"neutron_tof"``.
    kind: str
    #: Each emission line's wavelength in Å, in line order, primary first;
    #: empty on a time-of-flight bank, whose white beam has no line.
    wavelengths: list[float]
    #: The f′ and f″ (electrons) each phase was computed with, in phase order:
    #: one entry per emission line, in line order, holding species → ``(f′,
    #: f″)`` (WP-2416).  A line whose f′ or f″ lies close to line 0's shares line
    #: 0's |F|², and then carries line 0's pairs here
    #: (``crystallography.dispersion.LINE_SHARE_TOL``); a line whose pairs
    #: differ had a structure factor of its own.  A phase's entry is
    #: empty where no dispersion entered: a neutron source,
    #: ``Source.dispersion = None``, and every phase whose intensities are not
    #: computed from atoms.  ``None`` is "not recorded", a result written
    #: before the field.
    dispersion: list[list[dict[str, tuple[float, float]]]] | None = None


class LowAngleResidual(Base):
    """The residual of a fit below its first reflection (WP-2005, issue #1219).

    No reflection of any phase, emission line or declared peak reaches these
    channels, so what is left there is the background's, or signal the model
    does not hold.  A high ratio has several causes: air scatter, a beam-stop
    tail, a real diffuse component.  Nothing here says which.

    Attributes
    ----------
    first_reflection
        The 2θ of the lowest reflection that the data can see, in degrees.
    below
        The upper end of the region read, in degrees 2θ. It is ``first_reflection``
        less two FWHM of the instrument's peak there.
    n_channels
        The number of fitted channels below it. With only a few, the ratio is noisy.
    chi2_ratio
        The mean of (Δ/σ)² over those channels, divided by the reduced χ² of the
        whole fit. Near 1, this region fits about as well as the rest.
    """

    #: 2θ in degrees of the lowest reflection the data can see
    first_reflection: float
    #: the channels read lie below this 2θ in degrees: ``first_reflection``
    #: less two of its instrumental FWHM
    below: float
    #: how many fitted channels lie there; a mean over a few is noisy
    n_channels: int
    #: the mean squared weighted residual over those channels, over the whole
    #: pattern's reduced χ² (``Statistics.chi2``)
    chi2_ratio: float


class SolvedLines(Base):
    """The lines a time-of-flight fit listed from past its bank's margin.

    A line past the end of the data is listed when its width and tail reach
    them (#2531), and the widths move in the solve.  So near the edge of its
    reach the list a solve ran on cannot be recovered from the answer alone:
    judged again there, the line can drop out and the curve is not the fit's.
    Like a Le Bail intensity it is state, and it is stored.

    Attributes
    ----------
    tof_range
        The first and last flight time fitted, in µs. The list holds for this
        range only, and a fit of another range makes its own.
    hkl
        One list per phase, in the phases' order: the ``[h, k, l]`` of each line
        past the margin. An empty list is a phase with none.
    """

    tof_range: tuple[float, float]
    hkl: list[list[list[int]]]


class OverlapGroup(Base):
    """Reflections of a Pawley fit too close together to be measured apart.

    One group of :meth:`rietx.model.forward.PawleyBlock.overlap_groups`:
    neighbours whose centres are within
    :data:`~rietx.model.forward.PAWLEY_OVERLAP_FWHM_FRAC` of their mean FWHM,
    of one phase or of several.  ``intensity`` is their summed intensity, in
    ``ReflectionState.intensity``'s units, and ``stderr`` its esd through the
    members' covariance (#1852).  The members are negatively correlated, so
    their own esds added in quadrature overstate it.  ``None`` where the data
    do not determine the sum, and on every row where no covariance was
    computed.

    ``hkl`` and ``phase_index`` pair by index, one entry a reflection.  A
    satellite's row is ``[h, k, l, m]``, :attr:`RefinementResult.tick_hkl`'s
    spelling.  A group of two phases has a sum that belongs to neither alone.

    Attributes
    ----------
    hkl
        The indices of each reflection in the group. A satellite of a propagation
        vector has its order as a fourth number.
    phase_index
        The phase of each reflection, in the same order, as a place in
        ``Structure.phases``.
    intensity
        The summed intensity of the group, on the scale of the fit's other Pawley
        intensities.
    stderr
        The esd of that sum. The esds of the separate reflections say less, because
        the split between them is not measured. ``None`` where the data does not
        determine the sum, where the fit gave no covariance, and for a history step
        whose esds were not worked out again, as from ``rietx.replay``.
    """

    hkl: list[list[int]]
    phase_index: list[int]
    intensity: float
    stderr: float | None = None


class PatternResult(Base):
    """One pattern's slice of a joint refinement.

    A joint fit stacks several patterns into one residual (Von Dreele, 1997,
    J. Appl. Cryst. 30, 517), so a *single* pooled Rwp would hide a
    badly-fitting pattern — the failure mode this package's reporting exists
    to prevent.  Each pattern therefore reports its **own** agreement indices
    and curves here; ``RefinementResult.statistics`` stays the pooled number,
    never quoted alone.  Empty ``RefinementResult.patterns`` ⇒ an ordinary
    single-pattern fit (backward compatible).

    ``weight`` is the inter-pattern relative weight applied to this
    pattern's residual block (1.0 = unit weight, each point's own esd
    governs); it is also recorded in ``Provenance.notes`` so a non-unit
    weighting is never silent.

    Attributes
    ----------
    solved_lines
        On a time-of-flight bank, the lines past the margin of its data that the
        fit was solved with. ``JointRefinement.refit(result=)`` solves with them.
        ``None`` on an angle scan and on a result written before the field.
    """

    label: str = ""
    weight: float = 1.0
    statistics: Statistics
    #: This pattern's abscissa — the axis rules are :class:`PatternData`'s.  Exactly one of
    #: the two is set on a pattern that carries a curve at all.
    two_theta: list[float] | None = None
    tof: list[float] | None = None
    y_obs: list[float] = Field(default_factory=list)
    y_calc: list[float] = Field(default_factory=list)
    y_background: list[float] = Field(default_factory=list)
    sigma: list[float] = Field(default_factory=list)
    #: Reflection tick positions per phase, **on this pattern's own axis** —
    #: deg 2θ where :attr:`two_theta` is set, µs where :attr:`tof` is.
    ticks: dict[str, list[float]] = Field(default_factory=dict)
    #: Which reflection each of those ticks is, index for index, as the orbit
    #: representative ``h k l`` (WP-1438).  A **companion**, not a change of
    #: shape: :attr:`ticks` has four readers that want a list of positions and
    #: none of them wants this, so the pairing is by index, one entry per
    #: position for each phase.
    #:
    #: Absent for a phase's key rather than empty when there is nothing to
    #: say, which is the case the reserved declared-peaks key is in: a peak
    #: somebody declared by centre has no Miller index, and ``[]`` there would
    #: claim it had none *of its own*.
    #:
    #: Every emission line's tick is here, so one representative appears once
    #: per line — the same reflection, imaged twice, which is what the reader
    #: hovering a Kα2 tick wants to be told.
    #:
    #: A satellite (WP-1326) is ``[h, k, l, m]`` — its parent H and its order —
    #: because H alone does not identify it; a nuclear row keeps three.
    tick_hkl: dict[str, list[list[int]]] = Field(default_factory=dict)
    solved_lines: SolvedLines | None = None
    #: This pattern's own radiation, which a joint fit's other patterns
    #: need not share (WP-2042); :meth:`RefinementResult.for_pattern` swaps
    #: it in.  ``None`` on a result written before schema 0.60.
    radiation: Radiation | None = None
    qpa: "QuantitativePhaseAnalysis | None" = None
    #: this pattern's own absorption record, which its wavelength and geometry
    #: set (WP-2005); :meth:`RefinementResult.for_pattern` swaps it in.
    #: ``None`` where the pattern's model declares no correction, on a
    #: time-of-flight bank (its µR follows λ, so one number would describe
    #: one channel), and on a result written before the field existed.  A
    #: correction that was skipped has a record, with ``skipped`` set.
    absorption: "AbsorptionCorrection | None" = None
    #: this pattern's own :attr:`RefinementResult.air_scatter_chi2_share`, on
    #: its own background and counts (WP-2005); ``for_pattern`` swaps it in.
    air_scatter_chi2_share: float | None = None
    #: this pattern's own :attr:`RefinementResult.roughness_intensity_decrease`
    roughness_intensity_decrease: float | None = None
    #: this pattern's own :attr:`RefinementResult.hump_width_ratios`, against
    #: its own instrument (WP-2004); ``for_pattern`` swaps it in.
    hump_width_ratios: dict[str, float | None] | None = None
    #: this pattern's own :attr:`RefinementResult.low_angle_residual`
    #: (WP-2005); ``for_pattern`` swaps it in.
    low_angle_residual: "LowAngleResidual | None" = None
    #: this pattern's own :attr:`RefinementResult.overlap_groups`, since each
    #: pattern has its own Pawley intensities; ``for_pattern`` swaps it in.
    overlap_groups: list[OverlapGroup] | None = None
    restraints: "RestraintReport | None" = None
    #: this pattern's own R_Bragg/R_F — the partition is of *these* counts
    phase_agreement: list[PhaseAgreement] = Field(default_factory=list)
    #: which σ rule weighted this pattern's channels, counted (WP-1952);
    #: :meth:`RefinementResult.for_pattern` swaps it in.  ``None`` on a
    #: result written before the field existed.
    sigma_rule: SigmaRule | None = None
    #: which part of its own file this pattern fitted, as
    #: :attr:`RefinementResult.fit_range` says it of a single fit (#1481): each
    #: pattern has its own file, limits and excluded regions.
    #: :meth:`RefinementResult.for_pattern` swaps it in.  ``None`` on a
    #: time-of-flight bank, and on a result written before the field existed.
    fit_range: "FitRange | None" = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def _at_most_one_abscissa(self) -> "PatternResult":
        return _refuse_two_abscissae(self)

    @property
    def axis(self) -> AxisKind | None:
        """``"two_theta"``, ``"tof"``, or ``None`` — see :func:`_axis_of`."""
        return _axis_of(self)

    @property
    def axis_unit(self) -> str | None:
        """The unit :attr:`axis` is measured in, for a label or a message."""
        a = _axis_of(self)
        return None if a is None else AXIS_UNITS[a]

    def x(self) -> np.ndarray:
        """This pattern's abscissa, whichever it is — see :func:`_x_of`."""
        return _x_of(self)


# ----------------------------------------------------------------------
# The termination view (WP-1302) — shared projections, never a re-derivation.
# ``Refinement.summary()`` (refine.py) reuses these three for the rows a bare
# result already carries, and adds the rows that need the compiled model
# (Layer 1, suggest, a deliverable) around them.
# ----------------------------------------------------------------------
def _stage_lines(stages: list[StageResult] | None, max_shift_over_esd: float | None) -> list[str]:
    """Section 1: per-stage status, and the last stage's convergence number.

    ``max_shift_over_esd`` (McCusker et al. 1999 §7) is the answer-producing
    solve's own number, not one per stage — ``Statistics`` carries it exactly
    once, on the fit as a whole.
    """
    if stages is None:
        shift = ("" if max_shift_over_esd is None else
                 f"; the last one's max|Δθ|/esd={max_shift_over_esd:.3f}")
        return [f"  stages: not recorded at a step of the history{shift}"]
    lines = []
    for i, s in enumerate(stages):
        ftol = f"{s.ftol:.0e}" if s.ftol is not None else "solver default"
        line = f"  stage {s.name}: {s.status} ({s.n_iterations} evals, ftol={ftol})"
        if i == len(stages) - 1 and max_shift_over_esd is not None:
            line += f", max|Δθ|/esd={max_shift_over_esd:.3f}"
        lines.append(line)
    return lines


#: Above this many *distinct* pairs and groups, a printed diagnostics list stops growing
#: and names the rest as one count instead (WP-1302). Display-only: it caps
#: what `_diagnostic_lines` renders, never `RefinementResult.diagnostics`
#: itself — `sequential._code_counts` counts `HIGH_CORRELATION`
#: occurrences across a whole series from that stored list, and a pair
#: ranked just outside the top ten in every pattern must still be countable
#: as "N of M" there even though no single pattern's *printed* view shows it.
#: 10 is not tuned: it is "more than a reader scans, fewer than a reader
#: ignores".
HIGH_CORRELATION_MAX = 10


#: The codes :func:`_cap_pairs` bounds, a row of each naming a pair or a group
#: of parameters (WP-1460).
#:
#: **Each gets its own budget of** :data:`HIGH_CORRELATION_MAX`, never a shared
#: one.  A flat direction emits a ``FLAT_DIRECTION`` *and* the
#: ``HIGH_CORRELATION`` it sharpens (WP-1311), and both carry |ρ| ≈ 1, so one
#: budget would make them compete for the same ten slots on a key that cannot
#: separate them — which of the two survives would then be decided by sort
#: stability rather than by anything about the fit.
_CAPPED_PAIR_CODES = ("HIGH_CORRELATION", "FLAT_DIRECTION")


def _cap_pairs(rows: list["DiagnosticRow"]) -> list["DiagnosticRow | str"]:
    """Each pair-keyed code's rows bounded at :data:`HIGH_CORRELATION_MAX`,
    worst |ρ| first, for **rendering only**: see that constant's docstring for
    why this must never be applied to a stored list.

    Every other row passes through untouched and in place.  A bounded code's
    rows stand where its last one did, closed by one line of text counting the
    rows left out.  The line is about the printout and not about the fit, so
    it is no diagnostic: until WP-2004 it was two codes of its own.
    """
    out: list[DiagnosticRow | str] = list(rows)
    for code in _CAPPED_PAIR_CODES:
        is_hit = [not isinstance(r, str) and r.diagnostic.code == code for r in out]
        n = sum(is_hit) - HIGH_CORRELATION_MAX
        if n <= 0:
            continue
        kept = sorted((r for r, hit in zip(out, is_hit, strict=True) if hit),
                      key=lambda r: abs(r.diagnostic.value or 0.0),
                      reverse=True)[:HIGH_CORRELATION_MAX]
        last = max(i for i, hit in enumerate(is_hit) if hit)
        at = last - sum(is_hit[:last])
        out = [r for r, hit in zip(out, is_hit, strict=True) if not hit]
        out[at:at] = [*kept, f"{n} more {code} row{'' if n == 1 else 's'}, none stronger; "
                             "result.diagnostics holds every row"]
    return out


#: What ``summary(deliverable=…)`` accepts, on a result and on a series alike
#: (the agent skill §4b's purposes).  Derived, never listed: the purpose table
#: :data:`rietx.purposes.PURPOSES` is the one authority for which purposes
#: exist (WP-2037), so a purpose added there is a deliverable here.
#: :meth:`rietx.refine.Refinement.summary` implements every one but
#: ``series`` and :meth:`rietx.schemas.sequential.SeriesResult.summary` that
#: one, and each refuses the other's by naming where it lives — a vocabulary
#: neither owns.
DELIVERABLES = tuple(PURPOSES)

#: The first segment of a parameter dot-path, a joint fit's ``pattern.{h}.``
#: scope included.  A ``where`` entry starting with none of them names
#: something other than a parameter, and :func:`level_under` reads it as no
#: path at all.
_PATH_ROOTS = ("phases.", "instrument.", "vars.", "pattern.")


def _bears_on(path: str, globs: tuple[str, ...]) -> bool:
    """Whether a ``where`` path names a parameter one of ``globs`` matches, or
    an object holding one: ``phases.0.atoms.O1`` is the whole site, so a glob
    over its coordinates matches it once cut to the path's own depth.  A
    ``vars.`` name bears on every purpose, because which paths it drives is
    a fact of the table, not of the record (WP-1342's blind spot).  So does a
    peak equation's parameter: it can drive a width, a position, an intensity
    or a tail, and its path does not say which (WP-2004).  A bare
    ``pattern.{h}`` names one pattern of a joint fit as a whole (a bank
    whose misfit or σ is suspect), and every shared number is fitted to its
    points, so it bears on every purpose too: read as no path at all, it
    read ``info`` under each (#2018).  A space group or a species is a field
    and no parameter, so no glob names it: it is read as the phase or the
    site it belongs to, and a phase bears on every purpose."""
    from fnmatch import fnmatchcase

    if re.fullmatch(r"pattern\.\d+", path):
        return True
    if path.startswith("pattern."):
        path = path.split(".", 2)[2] if path.count(".") >= 2 else path
    if path.startswith("vars.") or "peak_equations" in path.split("."):
        return True
    path = path.removesuffix(".space_group").removesuffix(".species")
    depth = path.count(".") + 1
    return any(fnmatchcase(path, g) or fnmatchcase(path, ".".join(g.split(".")[:depth]))
               for g in globs)


@functools.cache
def _code_scopes() -> dict[str, tuple[str, ...]]:
    """Each code with a declared ``response`` in the audit table, mapped to its
    ``scope`` (``()`` where it declares none), read once a process (importing
    the table costs about 25 ms).  A code absent here has not had its
    pairings checked."""
    from .. import _audit

    return {row.name: row.scope for row in _audit.ROWS
            if row.kind == "code" and row.response is not None}


def level_under(diagnostic: Diagnostic, purpose: str) -> str:
    """The level ``diagnostic`` carries for a caller whose purpose is ``purpose``
    (WP-2037, clause 2 of ``docs/milestones/generality.md`` § The rule).

    A level is the response a reader owes, and whether it is owed depends on
    what the reader will quote.  So it is **derived**, never authored per code
    per purpose: the diagnostic's own level where any of its ``where`` paths
    is one the purpose's result numbers depend on
    (:data:`rietx.purposes.PURPOSES`), ``info`` elsewhere.  A code that knows
    its own reach declares it as ``scope`` in the audit table (the purposes it
    bears on, or ``("all",)``), which counts beside the paths: a ``where``
    can name no parameter, or a path the model does not hold, or a setting
    that moves other numbers (WP-2004).  With neither it keeps
    its own level under every purpose: a pairing nobody checked must not read
    as "not your concern" (WP-1076).  Nor has any pairing of a code still on
    ``rietx._audit.RESPONSE_BASELINE`` been checked, so such a code keeps
    its level everywhere too, and the view grows quieter as the audits give
    each code its response.  An ``error`` is an error for every
    purpose, since an unusable fit is unusable for all of them, and an
    ``info`` stays one.
    """
    if purpose not in PURPOSES:
        raise ValueError(f"unknown purpose {purpose!r}; one of "
                         f"{', '.join(repr(p) for p in PURPOSES)}")
    if diagnostic.level != "warning":
        return diagnostic.level
    scope = _code_scopes().get(diagnostic.code)
    globs = PURPOSES[purpose].depends
    # a code still on the audit's response baseline has had no pairing
    # checked, and a purpose following every path ("series") reads every
    # code: both keep the warning
    if scope is None or globs == ("*",):
        return "warning"
    if scope == ("all",) or purpose in scope:
        return "warning"
    paths = [w for w in diagnostic.where if w.startswith(_PATH_ROOTS)]
    if any(_bears_on(w, globs) for w in paths) or not (paths or scope):
        return "warning"
    return "info"


def _check_deliverable(deliverable: str) -> None:
    """Refuse a deliverable outside :data:`DELIVERABLES`, naming every one."""
    if deliverable not in DELIVERABLES:
        raise ValueError(f"unknown deliverable {deliverable!r}; one of "
                         f"{', '.join(repr(d) for d in DELIVERABLES)}")


@dataclass(frozen=True)
class DiagnosticRow:
    """One diagnostic as a renderer shows it (WP-2037, clause 3): a view of a
    stored record, never stored itself.

    ``level`` is the diagnostic's level under the deliverable the view was
    asked for (:func:`level_under`), or its own level with none.  ``full``
    says whether it prints in full (message, paths, suggestion) or as one
    line (code and paths).  ``warning_under`` names the purposes it is a
    warning under, in the purpose table's order and never ``series``: that
    purpose follows every path (``"*"``), so on a single result it would be
    listed wherever any other is and says nothing a reader can act on.
    ``override`` is the word of the caller's ``levels=`` map that set
    ``level`` (clause 4), or ``None`` where the audited level stands.
    ``refused`` is the map's word where it would have lowered a diagnostic
    raised at ``error`` (``"allow"`` or ``"warn"``), which the view refuses
    and the header counts (ruled 2026-10-24); ``None`` where no word was
    refused.  :func:`diagnostic_view` writes both.
    """

    diagnostic: Diagnostic
    level: str
    full: bool
    warning_under: tuple[str, ...]
    override: str | None = None
    refused: str | None = None


#: The words a caller's ``levels=`` map takes (WP-2037, clause 4), in the
#: compiler's allow-warn-deny form (Clang's ``-W``/``-Wno-``/``-Werror=``,
#: Rust's lint levels), and the level each sets: ``allow`` quiets a code to
#: ``info``, ``warn`` makes it a warning under every purpose, ``deny`` an
#: error.
LEVEL_OVERRIDES: dict[str, str] = {"allow": "info", "warn": "warning", "deny": "error"}


def _check_levels(levels: dict[str, str] | None) -> dict[str, str]:
    """A caller's ``levels=`` map, refused where a code or a word is unknown:
    a misspelt code would otherwise override nothing and say nothing
    (WP-1076).  The codes are :data:`rietx.help.DIAGNOSTIC_HELP`'s, which its
    test holds equal to the raise sites."""
    if not levels:
        return {}
    from ..help import DIAGNOSTIC_HELP

    unknown = sorted(code for code in levels if code not in DIAGNOSTIC_HELP)
    if unknown:
        raise ValueError(f"levels=: unknown diagnostic code(s) {', '.join(unknown)}; "
                         "the codes are rietx.help.DIAGNOSTIC_HELP's")
    words = sorted({w for w in levels.values() if w not in LEVEL_OVERRIDES})
    if words:
        raise ValueError(f"levels=: unknown level(s) {', '.join(map(repr, words))}; one of "
                         f"{', '.join(repr(w) for w in LEVEL_OVERRIDES)}")
    return dict(levels)


#: The purposes a row's ``warning_under`` can name: every one but ``series``
#: (:class:`DiagnosticRow` says why).
_NAMED_PURPOSES = tuple(p for p in PURPOSES if p != "series")

#: The order a view lists its rows in: errors, then warnings, then the rest.
_VIEW_RANK = {"error": 0, "warning": 1}


def diagnostic_view(diagnostics: list[Diagnostic],
                    deliverable: str | None = None,
                    levels: dict[str, str] | None = None) -> list[DiagnosticRow]:
    """The rows every renderer of a diagnostics list prints (WP-2037, clause 3):
    the text summary, ``str(result)``, the notebook HTML and the GUI panel.

    Under a deliverable, a row at ``error`` and one at ``warning`` *for that
    purpose* (:func:`level_under`) print in full and the rest as one line
    each.  With none, only the errors print in full: every other row is one
    line naming the purposes it is a warning under, since which of them
    decides the caller's numbers is the caller's to say, and the summary does
    not infer it.  Rows come errors first, then warnings, then the rest, each
    in stored order.  An unknown deliverable is refused, naming every one.

    ``levels`` maps a code to ``"allow"``, ``"warn"`` or ``"deny"``
    (:data:`LEVEL_OVERRIDES`; clause 4): the caller's word replaces the
    audited level under every purpose, so the expert who disagrees with a
    response and the pipeline that treats a code as blocking get what they
    want without touching the default.  It never lowers a diagnostic raised
    at ``error``, since an unusable fit is unusable for every purpose
    (clause 1).  Such a word is reported, never dropped: the row carries it
    as ``refused``, and the header counts it.  An unknown code or word is
    refused.

    Every row of ``diagnostics`` comes back, uncapped: a renderer that prints
    bounds the pair-keyed codes first (:func:`_cap_pairs`), and
    the stored list stays the one its counts are taken from.
    """
    if deliverable is not None:
        _check_deliverable(deliverable)
    levels = _check_levels(levels)
    rows = []
    for d in diagnostics:
        word = levels.get(d.code)
        override = word if d.level != "error" else None
        # an error stays an error; a word that would lower it is kept, so the
        # header can say it was refused (ruled 2026-10-24, clause 4)
        refused = word if d.level == "error" and word in ("allow", "warn") else None
        if override is not None:
            level = LEVEL_OVERRIDES[override]
            under = _NAMED_PURPOSES if level == "warning" else ()
        else:
            under = (tuple(p for p in _NAMED_PURPOSES if level_under(d, p) == "warning")
                     if d.level == "warning" else ())
            level = d.level if deliverable is None else level_under(d, deliverable)
        full = level == "error" or (deliverable is not None and level == "warning")
        rows.append(DiagnosticRow(d, level, full, under, override, refused))
    return sorted(rows, key=lambda r: _VIEW_RANK.get(r.level, 2))


#: The reading rule, closing a summary that was given no deliverable: the
#: output says how to see more, so the skill need only name the field
#: (WP-2037 clause 3; WP-1338's cheapest place, the package's own output).
#: It names ``summary()`` because every object that prints it has one taking
#: ``deliverable=``: :meth:`rietx.refine.Refinement.summary`,
#: :meth:`RefinementResult.summary` and
#: :meth:`rietx.schemas.sequential.SeriesResult.summary`.
DIAGNOSTICS_READING_RULE = ("pass deliverable= to summary() for the rows that decide "
                            "your purpose; every row is in result.diagnostics")

#: Closing a bare result's view under a deliverable: the rows that decide the
#: purpose need the compiled model, so they are named rather than left out
#: in silence.
RESULT_DELIVERABLE_NOTE = ("the deliverable's deciding rows need the compiled model: "
                           "Refinement.summary(deliverable=...)")


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def _compress_paths(paths: list[str]) -> str:
    """``where`` as one line: a sibling of the last path printed in full (the
    same prefix up to its last dot) prints as its ``.leaf``, so
    ``instrument.profile.u, .v, .w``.  Only a parameter path is a stem: a
    ``where`` naming a region (``12.300-12.550``) or a peak (``12.3400°``)
    has decimal points, not path segments, and always prints whole."""
    out: list[str] = []
    stem = ""
    for path in paths:
        leaf = path[len(stem):]
        if stem and path.startswith(stem) and leaf and "." not in leaf:
            out.append(f".{leaf}")
        else:
            out.append(path)
            stem = path[:path.rfind(".") + 1] if path.startswith(_PATH_ROOTS) else ""
    return ", ".join(out)


def _warning_under_text(names: tuple[str, ...]) -> str:
    if not names:
        # level_under puts a warning with a path under ``series`` always, so a
        # warning no named purpose reads is one only a trajectory does
        return "warning under series only"
    if names == _NAMED_PURPOSES:
        return "warning under every purpose"
    return f"warning under {', '.join(names)}"


def _one_line(row: DiagnosticRow, deliverable: str | None) -> str:
    """A row printed short: its code and paths, and what it is a warning under."""
    d = row.diagnostic
    head = d.code + (f" at {_compress_paths(d.where)}" if d.where else "")
    if deliverable is None:
        return f"{head}: {_warning_under_text(row.warning_under)}" \
            if row.level == "warning" else f"{head}: {row.level}"
    # under a deliverable a short row is one at ``info`` for it
    if d.level == "warning" and row.override is None:
        return f"info: {head} ({_warning_under_text(row.warning_under)})"
    return f"info: {head}"


def _refused_text(words: list[str | None]) -> str:
    """The header's clause counting the ``levels=`` words refused on an error,
    or nothing.  :class:`rietx.DiagnosticsSummary` prints it too."""
    counts = [(words.count(w), w) for w in ("allow", "warn")]
    said = " and ".join(f"{n} {w}" for n, w in counts if n)
    return f"; {said} refused: an error stays an error" if said else ""


def _diagnostic_header(rows: list[DiagnosticRow], deliverable: str | None) -> str:
    n_errors = sum(r.level == "error" for r in rows)
    n_set = sum(r.override is not None for r in rows)
    # the rows whose level the caller's map set, so a level the package did
    # not raise is never read as the package's
    by_caller = f"; {n_set} set by levels=" if n_set else ""
    # a word the view refused, so an `allow` on an error is never ignored in
    # silence (ruled 2026-10-24, clause 4)
    by_caller += _refused_text([r.refused for r in rows])
    if deliverable is None:
        shown = ("none is printed in full" if not n_errors else
                 "only the error is printed in full" if n_errors == 1 else
                 "only the errors are printed in full")
        return (f"  diagnostics: {_count(len(rows), 'row')}, {_count(n_errors, 'error')}"
                f"{by_caller}; no deliverable given, so {shown}")
    n_warnings = sum(r.level == "warning" for r in rows)
    n_info = len(rows) - n_errors - n_warnings
    return (f"  diagnostics under {deliverable}: {_count(n_warnings, 'warning')}, "
            f"{_count(n_errors, 'error')}, {n_info} info{by_caller}")


def _diagnostic_parts(diagnostics: list[Diagnostic], deliverable: str | None = None,
                      levels: dict[str, str] | None = None
                      ) -> tuple[str, list[tuple[DiagnosticRow | None, str | None]],
                                 str | None]:
    """The diagnostics section as its header, its printed rows each with its
    one-line form (``None`` for a row printed in full; no row for a line that
    counts the rows left out), and the reading rule
    that closes it (``None`` under a deliverable, or with nothing to print).

    The counts in the header are the *stored* list's, accurate and uncapped;
    only the rows printed are bounded (:func:`_cap_pairs`), so a
    header counting 23 rows can be followed by fewer lines without lying.
    The rows printed in full and the rows printed short are bounded apart, so
    a pair that is a warning under the deliverable is never cut to make room
    for stronger pairs that are ``info`` for it.
    """
    stored = diagnostic_view(diagnostics, deliverable, levels)
    if not stored:
        return "  diagnostics: none", [], None
    rows = [r for full in (True, False)
            for r in _cap_pairs([r for r in stored if r.full is full])]
    printed = [(None, r) if isinstance(r, str) else
               (r, None if r.full else _one_line(r, deliverable)) for r in rows]
    return (_diagnostic_header(stored, deliverable), printed,
            DIAGNOSTICS_READING_RULE if deliverable is None else None)


def _diagnostic_lines(diagnostics: list[Diagnostic], deliverable: str | None = None,
                      *, notebook: bool = False,
                      levels: dict[str, str] | None = None,
                      label: str = "diagnostics") -> list[str]:
    """Section 2a: the first stop condition, as :func:`diagnostic_view` prints it.

    Present even at zero (WP-1302's acceptance: the stop-condition lines are
    on *every* fit, including one with nothing to report), so a caller never
    has to distinguish "no diagnostics" from "this section did not run".
    ``notebook`` wraps every row at the notebook's width and adds each code's
    explanation as ``means:``, under ``help:`` on a full row and under the one
    line on a short one (:mod:`rietx._display`), so a notebook still says what
    each row means while ``print`` stays one line a row (WP-2039, WP-2037).
    ``label`` names whose findings these are, where another block holds more:
    a series' own list says nothing of its patterns' (WP-2003).
    """
    from .._display import diagnostic_lines, short_lines, wrapped_note
    header, printed, rule = _diagnostic_parts(diagnostics, deliverable, levels)
    lines = [f"  {label}" + header.removeprefix("  diagnostics")]
    for row, short in printed:
        if row is None:
            lines += wrapped_note(short, "    ", notebook=notebook)
            continue
        # a full row prints the level the view gave it, which the caller's
        # map can have moved off the one the package raised
        d = (row.diagnostic if row.level == row.diagnostic.level
             else row.diagnostic.model_copy(update={"level": row.level}))
        lines += (diagnostic_lines(d, "    ", notebook=notebook)
                  if short is None else
                  short_lines(row.diagnostic, short, "    ", notebook=notebook))
    if rule:
        lines += wrapped_note(rule, "    ", notebook=notebook)
    return lines


def _parametric_lines(coefficients: list[ParametricCoefficient] | None,
                      form: list[ParametricFormTest] | None = None,
                      joint: ParametricFormReading | None = None) -> list[str]:
    """The coefficients of a joint fit's parametric declarations (WP-1325).

    Nothing for ``None``, which is "no declaration": the block is the answer
    of a parametric fit, so it is absent where none was asked for rather than
    printed empty.  One line per declaration names its target and reference,
    then one line per term in the caller's units, so the intercept reads as
    the target *at the reference* and never as an extrapolation to zero.  A
    term with no esd says which of the two reasons holds.  The declaration's
    form test closes it, when ``form`` has one, and the joint reading of
    every tested declaration closes the block.
    """
    if coefficients is None:
        return []
    from .._display import _number

    tests = {t.equation: t for t in form or []}
    lines = ["  parametric coefficients (user units, at each reference):"]
    names = list(dict.fromkeys(c.equation for c in coefficients))
    for equation in names:
        terms = [c for c in coefficients if c.equation == equation]
        ref = ("" if not terms[0].reference else " at " + ", ".join(
            f"{k}={v:g}" for k, v in terms[0].reference.items()))
        lines.append(f"    {equation}: {terms[0].target}{ref}")
        for c in terms:
            if not c.vary:
                value = f"{_number(c.value)} (not free at the answer)"
            elif c.esd is None:
                value = f"{_number(c.value)} (no esd: unmeasured)"
            else:
                value = _number(c.value, c.esd)
            unit = f" {c.unit}" if c.unit else ""
            lines.append(f"      [{c.term}] {value}{unit}")
        if equation in tests:
            lines.append(_form_line(tests[equation]))
    if joint is not None:
        n = sum(t.others_freed is not None for t in form or [])
        lines.append(f"    the {n} tested equations together: form {_verdict(joint)}")
    return lines


def _form_line(t: ParametricFormTest) -> str:
    """One declaration's form test, as :func:`_parametric_lines` closes it."""
    over = f"over {t.n_patterns} of {t.n_subset} patterns"
    tied, freed = t.tied, t.others_freed
    if tied is None:
        return "      form not tested: a coefficient was not free at the answer"
    if freed is None:
        if tied.statistic is None and tied.dof == 0:
            return (f"      form not tested: the {t.n_patterns} of its {t.n_subset} "
                    "patterns that see the target add no direction beyond the "
                    "coefficients")
        if tied.statistic is None:
            return ("      form not tested: the answer's χ²_red is not a "
                    "positive finite number")
        return f"      form {_verdict(tied)} {over}"
    # the freed reading is the verdict, so it reads first
    verdict = {True: "REJECTED", False: "not rejected", None: "not tested"}[t.rejected]
    line = (f"      form {verdict} {over}:"
            f"\n        with the other equations freed, {_verdict(freed)}"
            f"\n        with the other equations tied, {_verdict(tied)}")
    if t.provisional_on:
        names = ", ".join(repr(n) for n in t.provisional_on)
        line += (f"\n        provisional: {names} rejected too, and moved the answer this "
                 "reading steps from; read it again after fixing and refitting")
    return line


def _verdict(r: ParametricFormReading) -> str:
    """One reading's verdict, statistic, cut, p-value and directions."""
    if r.statistic is None:
        # the schema's two reasons, as the one-reading line above tells them
        return ("not tested: no direction to test" if r.dof == 0 else
                "not tested: the answer's χ²_red is not a positive finite number")
    verdict = "REJECTED" if r.rejected else "not rejected"
    side = "past" if r.rejected else "within"
    # a tail under 1e-300 is 0.0 in a double, and "p = 0" claims certainty
    p = "p < 0.001" if r.p_value < 1e-3 else f"p = {r.p_value:.2g}"
    return (f"{verdict}: {r.statistic:.1f} {side} the cut {r.cut:.1f} ({p}) "
            f"for {r.dof} directions")


def _provenance_line(provenance: Provenance) -> str:
    """The provenance clause of section 4 — the only part of it a bare
    result can answer (the rest needs the compiled model: held paths, the
    plan, N reflections)."""
    return (f"  provenance: rietx {provenance.package_version}, "
            f"backend={provenance.backend}, solver={provenance.solver}")


def _background_alone(stats: Statistics) -> str:
    """``rwp_without_phases`` as the words that follow a printed Rwp, empty
    where it was not computed.  It prints beside every Rwp a result prints by
    default (WP-2005): two equal numbers on one line are how a
    reader learns that the phases explain nothing."""
    alone = stats.rwp_without_phases
    return "" if alone is None else f" (background alone {alone:.4f})"


def _agreement_line(stats: Statistics) -> str:
    """Section 5: agreement indices last, Rwp beside the background's own and
    Rexp — Rwp/Rexp is GoF."""
    line = (f"  Rwp {stats.rwp:.4f}{_background_alone(stats)} / Rexp {stats.rexp:.4f} (GoF {stats.gof:.2f}), "
            f"Rp {stats.rp:.4f}, χ² {stats.chi2:.1f}")
    if stats.durbin_watson is not None:
        line += f", DW {stats.durbin_watson:.2f}"
    return line


def _pattern_codes(diagnostics: list[Diagnostic], deliverable: str | None,
                   levels: dict[str, str] | None) -> list[tuple[str, str]]:
    """``(code, level)`` of each row, in :func:`diagnostic_view`'s order."""
    return [(row.diagnostic.code, row.level)
            for row in diagnostic_view(diagnostics, deliverable, levels)]


def _pattern_lines(patterns: list[PatternResult], deliverable: str | None = None,
                   levels: dict[str, str] | None = None, *,
                   max_entries: int = 5) -> list[str]:
    """A joint result's patterns under its pooled agreement line: each one's
    own Rwp and diagnostic codes, in a series' entry form and with its elision
    (:meth:`~rietx.schemas.sequential.SeriesResult.summary`'s ``max_entries``).

    The bracketed number is the ``h`` of ``for_pattern(h)``.  A pattern the
    elision leaves out still has its codes in the tally above the rows.
    """
    n = len(patterns)
    codes = [_pattern_codes(p.diagnostics, deliverable, levels) for p in patterns]
    lines = []
    shown: list[int | None] = list(range(n))
    if n > 2 * max_entries:
        shown = [*range(max_entries), None, *range(n - max_entries, n)]
        order = ("error", "warning", "info")
        fired = Counter(key for own in codes for key in dict.fromkeys(own))
        tally = sorted(fired.items(), key=lambda t: (order.index(t[0][1]), -t[1]))
        if tally:
            lines.append("    codes, worst level first: " + ", ".join(
                f"{code} ({level}) {count} of {n}" for (code, level), count in tally))
    for h in shown:
        if h is None:
            lines.append(f"    … {n - 2 * max_entries} more …")
            continue
        p = patterns[h]
        own = ", ".join(f"{code} ({level}){f' ×{k}' if k > 1 else ''}"
                        for (code, level), k in Counter(codes[h]).items())
        lines.append(f"    [{h}] {p.label} Rwp={p.statistics.rwp:.4f}"
                     f"{_background_alone(p.statistics)}, "
                     f"diagnostics: {own or 'none'}")
    lines.append("    result.for_pattern(h).summary() prints pattern h in full")
    return lines


#: What :attr:`RefinementResult.n_extra_components` was called in v1.2, kept as
#: the one spelling of the legacy name the way
#: ``schemas.instrument._LEGACY_COMPONENT_FIELD`` is for the field it renames.
_LEGACY_COUNT_FIELD = "n_background_peaks"


#: The joint result's top-level codes every pattern view carries
#: (WP-2028): fit-wide statements about the shared model or the plan that a
#: reader of any one pattern must see.  ``for_pattern`` copies each once.
FINDINGS_IN_EVERY_VIEW = frozenset({
    "SCALE_B_INSEPARABLE", "PARAMETRIC_OUT_OF_RANGE",
    "PARAMETRIC_FORM_REJECTED", "STAGE_PATH_UNKNOWN", "VARIABLE_NOT_FREED",
    # the patterns share one set of sites, and a pattern's CIF reads the count here
    "SITE_MULTIPLICITY_KEPT"})


def _past_limit_rows(result: RefinementResult) -> list[RefinedParameter]:
    """The rows ``PARAMETRIC_OUT_OF_RANGE`` names: values a tie or a formula put
    past a limit of their own, which the model holds at that limit, and values
    the package places, which the model holds as they are (WP-2156).
    The rows keep the fitted value, and its esd.
    """
    named = {w for d in result.diagnostics
             if d.code == "PARAMETRIC_OUT_OF_RANGE" for w in d.where}
    return [p for p in result.parameters if p.path in named]


class ReflectionOutside(Base):
    """One reflection the fitted model put at or past a cut (WP-2075).

    ``line`` is the emission line's index (0 the primary), ``fwhm`` the
    reflection's combined FWHM at the answer (° 2θ) and ``fraction_outside``
    the share of its profile area that lies in the unfitted span.  The
    fraction is read off the peak's **symmetric** TCH pseudo-Voigt (Γ, η) at
    the answer, :meth:`~rietx.model.forward.CompiledModel.peak_gamma_eta`'s
    reading: an axial-divergence asymmetry is not in it, so a low-angle
    reflection's tail on its low side is understated.

    Attributes
    ----------
    phase
        The name of the phase the reflection belongs to.
    hkl
        The reflection's indices ``[h, k, l]``. A satellite of a propagation vector
        has its order as a fourth number.
    line
        Which emission line draws it, counted from 0. 0 is the primary line.
    two_theta
        Where the fitted model draws its centre, in degrees 2θ.
    fwhm
        Its fitted FWHM, instrument and sample together, in degrees 2θ.
    fraction_outside
        The share of its area that falls in the cut stretch, from 0 to 1. It is read
        from the symmetric peak shape, so the low-angle tail of an asymmetric peak
        is counted short.
    """

    phase: str
    hkl: list[int]
    line: int = 0
    two_theta: float
    fwhm: float
    fraction_outside: float


class OutsideSpan(Base):
    """One contiguous stretch of the file's channels that the fit's 2θ limits
    or excluded regions cut (WP-2075), and what lies in it.  A channel left out
    only for a σ of zero or below (WP-1952's default) is in no span; the
    result's ``sigma_rule.n_nonpositive_excluded`` counts it.

    A range end and an excluded region that touch are one span, because the
    channels they leave out are one stretch.

    Past ``count_share`` the fields are facts about the data and the cut, with
    no null and no threshold; nothing reads them to decide anything.  "Beside
    the cut" is within :data:`~rietx.report.fit_range.CUT_WINDOW_DEG` of it.

    The peak facts are a location, not a detection.  They are read from the
    data less its envelope, a rolling low quantile
    (:func:`~rietx.background.diagnostics.background_envelope`).  The envelope
    sits under the background, and the largest of N channels exceeds any one,
    so a featureless span still reads several σ here.

    ``reflections`` ignores intensity, and a declared sharp peak
    (``PeakComponent``) is not in it.  ``reflections_searched`` is approximate,
    since the generation window is a Bragg angle at the shortest line: it is
    every interior band, but past a range end only the model's generation
    margin, about half a degree.  So past a range end the list says which
    reflections the cut touches, and its length is no count of the reflections
    the cut left out.  On a Rietveld fit
    ``Refinement.reflection_table(two_theta_limits=(lo, hi))`` lists every
    reflection of any range.

    Attributes
    ----------
    kind
        ``below`` runs from the file's first channel to the fitted range, and
        ``above`` from the fitted range to the file's last channel. ``excluded`` has
        fitted channels on both sides.
    lo, hi
        The 2θ of its first and last channel, in degrees.
    n_points
        The number of channels in it.
    count_share
        The share of the file's summed intensity that it holds, from 0 to 1.
    level_ratio
        The median intensity in the span, over the median of the fitted channels.
        ``None`` where the median of the fitted channels is not above zero.
    level_ratio_at_cut
        The same for the channels beside the cut. ``None`` where ``level_ratio`` is,
        and for an ``excluded`` span, which has a cut at each end.
    level_ratio_far
        The same for the channels at the far end of the span. ``None`` where
        ``level_ratio_at_cut`` is.
    slope_at_cut
        How fast the intensity changes beside the cut, per degree 2θ, as a fraction
        of its mean there. Positive rises away from the fitted range. ``None`` for
        an ``excluded`` span, where fewer than two channels lie there, and where
        their mean is not above zero.
    background_slope_at_cut
        The slope of the fitted background just inside the fitted range, in the same
        unit and with the same sign. It says whether the background was heading
        where the data outside go. ``None`` for the same reasons, read for the
        background there.
    peak_two_theta
        The 2θ of the channel that stands the most σ above the low envelope of the
        data, in degrees. The envelope lies a little under the background.
    peak_sigma
        How far that channel stands above the envelope, in σ. An empty span still reads
        several σ, so compare it with another span rather than with a fixed limit.
    reflections
        The reflections the fitted model puts in the span or near its cut, in order
        of 2θ. Empty where it puts none. ``None`` where no list of reflections was
        at hand.
    reflections_searched
        The part of the span, from low to high 2θ in degrees, where the model looked
        for reflections. Past the end of the fitted range it covers only about half
        a degree. ``None`` where it looked at none of the span.
    """

    kind: Literal["below", "above", "excluded"]
    lo: float
    hi: float
    n_points: int
    count_share: float
    level_ratio: float | None = None
    level_ratio_at_cut: float | None = None
    level_ratio_far: float | None = None
    slope_at_cut: float | None = None
    background_slope_at_cut: float | None = None
    peak_two_theta: float | None = None
    peak_sigma: float | None = None
    reflections: list[ReflectionOutside] | None = None
    reflections_searched: tuple[float, float] | None = None


class FitRange(Base):
    """Which part of its file a fit fitted (WP-2075, issue #1219).

    The caller's own act, restated: the file's range and point count
    (``file_range``, ``n_file``), the 2θ limits asked for
    (``limits_requested``, the ``two_theta_limits`` handed to ``fit``, or the
    degrees its ``d_limits`` became) and the
    span they left after clipping to the file (``limits_applied``), the
    excluded regions on the pattern (``excluded_declared``) and those that
    removed a channel the limits kept (``excluded_applied``, each clipped to
    the limits), the first and last fitted channel (``fitted_range``) with the
    count of fitted channels (``n_fitted``, equal to ``len(result.two_theta)``),
    and the summed observed intensity in the file and in the fitted channels.

    ``cut_window_deg`` and ``straddle_fwhm`` are the two reporting widths
    the spans' facts were read with (``None`` where nothing was cut, or no
    reflection list was at hand), so a stored result says what "at the cut"
    meant when it was written.

    ``outside`` holds one :class:`OutsideSpan` per stretch the limits and the
    excluded regions cut: empty when nothing was cut.  Channels the σ ≤ 0 rule
    left out (``nonpositive_sigma="exclude"``, the default, WP-1952) are no
    caller's cut and are in no span, so ``n_fitted`` plus the spans'
    ``n_points`` plus ``RefinementResult.sigma_rule.n_nonpositive_excluded``
    is ``n_file``; such a channel at a file end moves ``fitted_range`` off
    ``file_range`` with ``outside`` empty.  Before WP-2075 a result
    said none of this: the fitted ends could be read off ``two_theta``, but
    not that a cut happened or what it removed.

    Every angle is in degrees 2θ, so a time-of-flight bank's fit has none.  A
    joint fit has one per pattern, on ``PatternResult.fit_range``, and
    ``None`` on its top level.  A replayed step has the record of the channels
    its fit counted (:func:`rietx.replay`).  ``None`` on any other result not
    built by a fit, and on one written before schema 0.63.

    Attributes
    ----------
    file_range
        The 2θ of the file's first and last channel, in degrees.
    n_file
        The number of channels in the file.
    limits_requested
        The 2θ limits the fit was given, in degrees, as given. Limits given in d are
        here as the angles they became. ``None`` where no limits were set.
    limits_applied
        The same limits, cut back to the file's own range. ``None`` where no limits
        were set.
    excluded_declared
        The excluded regions on the pattern, as (low, high) pairs in degrees 2θ.
        Empty where there are none.
    excluded_applied
        The excluded regions that removed a channel the limits had kept, each cut
        back to the limits. Empty where none did.
    fitted_range
        The 2θ of the first and last fitted channel, in degrees. Channels between
        them can be missing from the fit.
    n_fitted
        The number of fitted channels, the length of ``RefinementResult.two_theta``.
    counts_file, counts_fitted
        The observed intensity summed over the file's channels and over the fitted
        ones, in the file's own units.
    outside
        One row for each stretch of channels that the limits or an excluded region
        cut, in order of 2θ. Empty where nothing was cut. A channel left out only
        for its σ is in no row.
    cut_window_deg
        The width beside a cut over which the levels and slopes in ``outside`` were
        read, in degrees 2θ. ``None`` where nothing was cut.
    straddle_fwhm
        How near a cut a reflection was listed in ``outside``, as a multiple of its
        own FWHM. ``None`` where nothing was cut.
    """

    file_range: tuple[float, float]
    n_file: int
    limits_requested: tuple[float, float] | None = None
    limits_applied: tuple[float, float] | None = None
    excluded_declared: list[tuple[float, float]] = Field(default_factory=list)
    excluded_applied: list[tuple[float, float]] = Field(default_factory=list)
    fitted_range: tuple[float, float]
    n_fitted: int
    counts_file: float
    counts_fitted: float
    outside: list[OutsideSpan] = Field(default_factory=list)
    cut_window_deg: float | None = None
    straddle_fwhm: float | None = None

    @property
    def count_share_outside(self) -> float:
        """The share of the file's summed intensity the limits and excluded
        regions cut."""
        return float(sum(s.count_share for s in self.outside))

    def line(self) -> str:
        """The one protocol line ``Refinement.summary()`` prints, where the
        limits or an excluded region cut channels (``outside`` non-empty)."""
        lo, hi = self.fitted_range
        flo, fhi = self.file_range
        text = (f"fit range: {lo:.2f}-{hi:.2f}° of the file's {flo:.2f}-{fhi:.2f}° "
                f"({self.n_fitted} of {self.n_file} points)")
        if self.outside:
            text += (f"; {100.0 * self.count_share_outside:.1f} % of the file's "
                     f"counts outside, in {len(self.outside)} span"
                     f"{'s' if len(self.outside) > 1 else ''}")
        return text


def _names_pattern(d: Diagnostic, h: int) -> bool:
    """Whether a joint result's top-level finding belongs in pattern
    ``h``'s view (:meth:`RefinementResult.for_pattern`, WP-2028)."""
    if d.code == "STAGE_FREED_NOTHING":
        return d.value is not None and int(d.value) == h
    if d.code in FINDINGS_IN_EVERY_VIEW:
        return True
    prefix = f"pattern.{h}."
    return any(p.startswith(prefix) for p in d.where)


class MagneticWidthRungs(Base):
    """One moment fitted with the magnetic widths held, and again with them free.

    A plan that refines a moment while every magnetic width
    (``Phase.magnetic_lor_size``, ``magnetic_lor_strain``) is held, and in a
    later stage frees a width, has fitted that moment twice.  This is both
    fits, side by side, for one moment path (the modulus row,
    ``….moment.dof0``), and **no verdict**: which number to quote is the
    reader's call (the maintainer's ruling on #1075, 2026-11-25).  In the
    linear regime the shift, in the held fit's esds, is ρ/√(1−ρ²) times the
    width's own value/esd, so a large shift measures how strongly the width
    correlates with the moment, not whether the width is real.

    A width held in ``held_stage`` stays at the value it had.  A width or a
    moment tied to a free row, a variable's included, moves with it.  Moments
    that one column drives are one measurement.
    ``freed_between`` leaves out what was already free in the held stage.  A
    variable that drives only magnetic widths is left
    out with them; a path that moves a width and something else is listed.

    Attributes
    ----------
    path
        The dot-path of the moment's modulus, ending ``moment.dof0``. Moments that
        one parameter drives share a row under one of their paths.
    held_stage
        The first stage that refined the moment with every magnetic width fixed.
    held_moment
        The size of the moment at the end of that stage, in μB.
    held_esd
        Its esd in that stage, in μB. ``None`` where the stage measured none.
    free_stage
        The last stage that refined the moment together with a magnetic width.
    free_moment
        The size of the moment at the end of that stage, in μB.
    free_esd
        Its esd in that stage, in μB. ``None`` where the stage measured none.
    delta_moment
        ``free_moment`` minus ``held_moment``, in μB. A large shift says the width
        and the moment are strongly correlated. It does not say the width is real.
    widths
        The magnetic widths refined in ``free_stage``, in degrees, by dot-path.
    width_esds
        Their esds in degrees, by the same paths. ``None`` for a width that stage
        did not measure.
    freed_between
        The other parameters freed after ``held_stage`` and by the end of
        ``free_stage``. They too can have moved the moment.
    """

    path: str
    held_stage: str
    held_moment: float
    held_esd: float | None = None
    free_stage: str
    free_moment: float
    free_esd: float | None = None
    delta_moment: float
    widths: dict[str, float] = Field(default_factory=dict)
    width_esds: dict[str, float | None] = Field(default_factory=dict)
    freed_between: list[str] = Field(default_factory=list)


class RefinementResult(Base):
    """What a fit returns: the answer, its statistics, and what the engine
    found wrong with it.

    **``status`` is the optimiser's exit and nothing else.**  ``"converged"``
    says the solver met its stopping test; it makes **no claim that the fit is
    any good**, and a model that matches nothing can converge — driving a
    phase scale to zero *is* a minimum (issue #243: ``converged`` at Rwp
    84–235 %).  ``Statistics.rwp_without_phases`` is the number that says so:
    it reads the Rwp with no phase at all.  The vocabulary is
    :class:`StageResult`'s three solver terminations, for the reason its
    docstring gives, which is why a fourth member such as
    ``"converged_with_findings"`` is not how this is said.

    **Quality is** :attr:`diagnostics`' **channel.**  Branch on the codes; a
    ``"warning"`` is a finding to answer before quoting what it names, and an
    ``"error"`` means the parameter values and esds are not to be read.
    :attr:`usable` reads both channels: ``status == "converged"`` and no
    diagnostic at level ``"error"``.  Since WP-2005 a refinement raises no
    diagnostic at that level, so on a fit made today it equals
    ``status == "converged"`` and says nothing about the match to the data.
    """

    #: ``result.rwp`` is the single most expensive miss in WP-1110's evidence,
    #: because of *when* it fires: the ``AttributeError`` arrived after a
    #: 105 s refinement had completed, and took it with it — see
    #: ``Base.__getattr__``. This is the class calls it commonly bind to.
    _attr_hint_name: ClassVar[str | None] = "result"

    status: Literal["converged", "max_iter", "diverged"]
    mode: Mode
    parameters: list[RefinedParameter]
    statistics: Statistics
    #: one record per stage the fit ran.  ``None`` on a history step drawn again
    #: (WP-1990): a node keeps no stage record, and an empty list would say no
    #: stage ran.  ``refine.replay`` runs none and returns ``[]``.
    stages: list[StageResult] | None = Field(default_factory=list)
    diagnostics: list[Diagnostic] = Field(default_factory=list)
    provenance: Provenance

    # Where this result sits in the refinement history DAG (None when the
    # refinement was run with history disabled).
    node_id: str | None = None
    tree_id: str | None = None

    # Arrays for plotting/export (kept as lists for JSON round-trip; use
    # the exporters for column files).
    # The abscissa the fit ran on — the axis rules are :class:`PatternData`'s.  ``two_theta``
    # in degrees for a constant-wavelength fit, ``tof`` in microseconds for a
    # time-of-flight bank, never both, and neither on a result that carries no
    # curve.  ``result.axis`` is the discriminator and ``result.x()`` the
    # axis-blind view; both are ``PatternData``'s, one rank up.
    two_theta: list[float] | None = None
    tof: list[float] | None = None
    y_obs: list[float] = Field(default_factory=list)
    y_calc: list[float] = Field(default_factory=list)
    y_background: list[float] = Field(default_factory=list)
    #: How firmly the data fix :attr:`y_background`: its esd at each channel,
    #: in counts, from the data rows of the answer's Jacobian alone, marginal
    #: over every other free column, the Pawley intensities included (WP-2368;
    #: the formula is :mod:`rietx.optimize.background_band`'s).  A smoothness
    #: penalty's rows are left out, since kept they make a fallen P-spline
    #: read as confident.  Read it against :attr:`y_obs` over the last tenth
    #: of the range: on 75 simulated crowded patterns whose background fell it
    #: is at least 11 % of the observed intensity with a Chebyshev background
    #: and 160 % with a P-spline, against at most 4.9 % and 17 % on seven
    #: healthy standards.  No threshold separates the two: three real
    #: overlapped patterns read up to 19 % and 65 %.
    #:
    #: **A precision, never a check that the curve is right.**  A background
    #: the data fix in the wrong place reads small, and so does one too stiff
    #: to follow the data (the manual's ``pawley-background`` section names
    #: both).  An element is ``None`` where a direction the data do not fix
    #: reaches that channel: undetermined, never small.  The whole field is
    #: ``None`` outside a Pawley fit, on a joint fit (which does not compute
    #: it), where no free column reaches the background, where no covariance
    #: was computed, and on a result written before the field.  One writer:
    #: ``refine._build_result``, from the answer stage's solve.
    y_background_esd: list[float | None] | None = None
    # per-point σ actually used in the fit (file esds when present, Poisson
    # fallback otherwise) — the FitReport weights with these, never re-derives
    sigma: list[float] = Field(default_factory=list)
    # Per-phase reflection tick positions, **on the fit's own abscissa**, where
    # the model draws each peak: deg 2θ where ``two_theta`` is set (Bragg angle
    # plus zero and the geometry's shift, WP-1908), µs where ``tof`` is.  A
    # tick list is a set of positions on the curve beside it, so it follows
    # that curve's axis and is never a second quantity a reader has to convert.
    ticks: dict[str, list[float]] = Field(default_factory=dict)
    #: Which reflection each of those ticks is, index for index, as the orbit
    #: representative ``h k l`` (WP-1438).  A **companion**, not a change of
    #: shape: :attr:`ticks` has four readers that want a list of positions and
    #: none of them wants this, so the pairing is by index, one entry per
    #: position for each phase.
    #:
    #: Absent for a phase's key rather than empty when there is nothing to
    #: say, which is the case the reserved declared-peaks key is in: a peak
    #: somebody declared by centre has no Miller index, and ``[]`` there would
    #: claim it had none *of its own*.
    #:
    #: Every emission line's tick is here, so one representative appears once
    #: per line — the same reflection, imaged twice, which is what the reader
    #: hovering a Kα2 tick wants to be told.
    #:
    #: A satellite (WP-1326) is ``[h, k, l, m]`` — its parent H and its order —
    #: because H alone does not identify it; a nuclear row keeps three.
    tick_hkl: dict[str, list[list[int]]] = Field(default_factory=dict)

    #: The source the curves above were fitted with (WP-2042), which
    #: :meth:`plot` names on its 2θ axis.  Two writers: ``refine``'s result
    #: builder, from the compiled model, for every single fit and ``replay``;
    #: and the joint fit's, which mirrors pattern 0 as the curves do.
    #: ``None`` means not recorded, a result written before schema 0.60, and
    #: never "no radiation".
    radiation: Radiation | None = None

    # Quantitative phase analysis (weight fractions); computed for Rietveld
    # fits, None for Le Bail (its scales are degenerate).
    qpa: QuantitativePhaseAnalysis | None = None

    # A step of the history keeps each parameter's esd and not their
    # correlations.  True where those could not all be computed again, so an
    # ``stderr`` of ``None`` on a volume, a distance or a fraction may be one
    # the fit had: a file states it as not known (WP-1990).  Private, since it
    # is a fact of the drawing and no document stores a drawn result.
    _derived_esds_lost: bool = PrivateAttr(default=False)

    # Structure-sensitive agreement indices, one row per phase (WP-1069) —
    # see :class:`PhaseAgreement`.  Empty outside Rietveld mode, where the
    # partition would be circular, and empty for a result not built by a fit.
    phase_agreement: list[PhaseAgreement] = Field(default_factory=list)

    # The spherical-harmonics texture's evidence, one row per textured phase
    # (WP-1960) — see :class:`PhaseTexture`.
    texture: list[PhaseTexture] = Field(default_factory=list)

    # Observation/parameter evidence (WP-1071) — see :class:`DataSupport`.
    # Present for anything with a compiled model behind it, ``replay``
    # included.  None for a joint fit, which would need one
    # count per pattern, and for a result recorded before v1.0 — the
    # ``identifiability`` convention: read None as "not measured here".
    data_support: DataSupport | None = None

    # Cylindrical absorption (WP-0501); None unless a capillary µR was given or
    # estimable.  Carries the equivalent Biso bias, because that — not Rwp — is
    # what the correction buys.
    absorption: AbsorptionCorrection | None = None

    #: The instrument values this fit held at a value equal to a package
    #: default (WP-2015, the B9 ruling; named by the maintainer's ruling of
    #: 2026-12-09): dot-path → the value.  Four can appear.
    #: ``instrument.geometry.kind`` when it is ``"unstated"``;
    #: ``instrument.polarization`` when held at 0.5 (the unpolarised beam
    #: every preset but the capillary one seeds) or at 0.99
    #: (``DEBYE_SCHERRER_POLARIZATION``, APS 11-BM's); each
    #: ``instrument.source.lines.k.weight`` (k ≥ 1) held at ``KA2_RATIO``; and
    #: ``instrument.geometry.goniometer_radius_mm`` at
    #: ``BRAGG_BRENTANO_RADIUS_MM`` where the fit has a specimen displacement,
    #: whose millimetres scale with the radius while the cell does not.
    #: Only the values are checked, not who supplied them: a caller who
    #: typed the same number is listed too.  A refined value is measured
    #: and never listed.  An empty dict is "no held value equals a
    #: default"; ``None`` is "not recorded", a result stored before the
    #: field.  A joint fit lists every pattern's, a pattern's own value
    #: keyed ``pattern.<h>.`` as ``parameters`` keys its rows, and
    #: :meth:`for_pattern` hands pattern ``h`` its own keys unscoped
    #: (WP-2369).  Written by ``refine._build_result`` and
    #: ``joint.JointRefinement._build_result``.
    instrument_at_defaults: dict[str, float | str] | None = None

    #: The fraction of this fit's χ² a 1/(2θ) air-scatter column would remove
    #: in one Gauss-Newton step on the final residual, the Bragg model held
    #: (``0.0`` where the step removes nothing, or where the bounded term could
    #: only take a negative coefficient).  No threshold reads it and
    #: it asserts no verdict: it replaces the removed ``AIR_SCATTER_UNDECLARED``
    #: code's number (WP-2005, DESIGN-RULES Rule 1).  ``None`` is "not measured
    #: here": a background that is not a P-spline, one with no smoothing
    #: penalty, one that already declares the term, a time-of-flight bank, a joint fit (each pattern has its own,
    #: :attr:`PatternResult.air_scatter_chi2_share`), or a result recorded
    #: before the field.  One writer: ``refine._build_result``.
    air_scatter_chi2_share: float | None = None
    #: the largest fraction of intensity the refined surface roughness removes
    #: at any reflection (``refine._roughness_intensity_decrease``), whatever its size:
    #: near zero, the data had nothing to say about it (WP-2005).  ``None``
    #: where no roughness model is declared
    roughness_intensity_decrease: float | None = None

    #: Each declared hump's FWHM over the instrument's FWHM at its position,
    #: keyed by the hump's ``fwhm`` path (``refine._hump_width_ratios``).  Near
    #: 1 the hump is as sharp as a reflection.  No threshold reads it: it
    #: replaces what ``HUMP_TOO_NARROW`` said of an angle-scanned pattern
    #: (WP-2004, DESIGN-RULES Rule 1).  An entry is ``None`` where the
    #: instrument's width is not evaluable at that angle, and ``{}`` is no hump
    #: declared.  ``None`` is "not asked here": a time-of-flight bank, which
    #: keeps that code, a joint fit (each pattern has its own,
    #: :attr:`PatternResult.hump_width_ratios`), or a result recorded before
    #: the field.  One writer: ``refine._build_result``.
    hump_width_ratios: dict[str, float | None] | None = None

    #: The fit's residual over the channels below its first reflection
    #: (:class:`LowAngleResidual`).  No threshold reads it and it asserts no
    #: verdict: it replaces the removed ``LOW_ANGLE_UNMODELLED`` code's number
    #: (WP-2005, DESIGN-RULES Rule 1).  ``None`` is "not measured here": no
    #: channel lies below the boundary, no reflection carries intensity, a
    #: time-of-flight bank, a joint fit (each pattern has its own,
    #: :attr:`PatternResult.low_angle_residual`), or a result recorded before
    #: the field.  One writer: ``refine._build_result``.
    low_angle_residual: LowAngleResidual | None = None

    #: Every group of overlapping reflections of a Pawley fit
    #: (:class:`OverlapGroup`), with its summed intensity and the sum's esd.
    #: No limit chooses among them and none is called unresolved: it replaces
    #: the removed ``PAWLEY_OVERLAP_UNRESOLVED`` code (WP-2004, DESIGN-RULES
    #: Rule 1).  Reflections whose d-spacings agree in *every* cell of the
    #: space group are refined as one intensity and are
    #: ``ReflectionState.merged_groups``; one is here only beside a neighbour.
    #: ``[]`` is a Pawley fit whose reflections all stand apart.  ``None`` is
    #: "not asked here": another mode, a joint fit (each pattern has its own,
    #: :attr:`PatternResult.overlap_groups`), or a result recorded before the
    #: field.  One writer: ``refine._build_result``.
    overlap_groups: list[OverlapGroup] | None = None

    # Soft-restraint summary (bond/angle/value deviations, pooled restraint χ²);
    # present only when a phase declared restraints (Rietveld-only), None
    # otherwise.  Deviations in units of σ surface an over-tight restraint
    # fighting the data even while Rwp looks good.
    restraints: RestraintReport | None = None


    # Bonding geometry with esds propagated through the full covariance
    # (WP-1072) — see :class:`GeometryTable`.  Rietveld-only, and None when the
    # result did not come from a fit that had a compiled model to search.
    geometry: GeometryTable | None = None
    # One row per irrep block of every phase stated on mode amplitudes
    # (WP-1419), its A_τ, esd and T² read off the final covariance, which is
    # never serialized: the ``geometry`` carrier argument.  ``None`` when no
    # phase carries ``distortion_modes``.
    distortion_totals: list[DistortionTotal] | None = None

    #: Both rungs of a plan that fitted each moment with the magnetic widths
    #: held, then with them free: one :class:`MagneticWidthRungs` per moment
    #: (tied moments share one), with no verdict (the maintainer's ruling on #1075, 2026-11-25).
    #: ``None`` when the plan never fitted the moment with the widths held, or
    #: never freed a width after it.  One writer: ``Refinement.fit``; a joint
    #: fit and ``run_stage`` write none.
    magnetic_width_rungs: list[MagneticWidthRungs] | None = None

    # Each phase's cell volume with its esd through the cell covariance
    # (WP-1933), in every mode, since a Le Bail cell is a measurement too —
    # see :class:`CellVolume`.  None when the result did not come from a fit.
    cell_volumes: list[CellVolume] | None = None

    # Coherent domain size and microstrain as physical numbers (WP-1131) — see
    # :class:`PhaseMicrostructure`.  A carrier for the same reason ``geometry``
    # is: the esds come from the covariance read off the final Jacobian, which
    # is never serialized.  Empty when the fit had no compiled model to read a
    # wavelength and phase names from.
    microstructure: list[PhaseMicrostructure] = Field(default_factory=list)

    # Degeneracy evidence measured on the final Jacobian, which is never
    # serialized — see :class:`Identifiability`.  None when the result did not
    # come from a fit that ran the guards.  It follows that a *stored* result
    # can carry this but never recompute it (WP-1003, recording 1055): a
    # report built from a deserialized result quotes what fit time measured
    # or shows the section absent, and nothing re-derives it from the curves.
    identifiability: Identifiability | None = None

    #: The coefficients of every parametric declaration a joint fit refined
    #: (WP-1325, :class:`~rietx.schemas.parametric.ParametricEquation`), each in the
    #: caller's units at the declaration's reference, with its esd from the
    #: joint covariance or ``None`` where that gives it none.  ``None`` means
    #: no parametric equation was declared — never "declared, and nothing to say",
    #: which a declaration cannot be.  One writer:
    #: ``JointRefinement._build_result``.
    parametric: list[ParametricCoefficient] | None = None

    #: Whether each parametric declaration's form survives the data, one
    #: :class:`~rietx.schemas.parametric.ParametricFormTest` per declaration,
    #: in declaration order (WP-1325).  ``None`` exactly when
    #: :attr:`parametric` is.  One writer:
    #: ``JointRefinement._build_result``.
    parametric_form: list[ParametricFormTest] | None = None

    #: The form test of every tested parametric declaration at once
    #: (WP-1325): the χ² freeing each tested equation's target in every pattern
    #: would remove, as one
    #: :class:`~rietx.schemas.parametric.ParametricFormReading`.  Two equations
    #: whose targets move the pattern alike can each pass with the other freed
    #: while both are wrong; this reading sees that, and names no equation.
    #: ``None`` unless two or more declarations were tested.  One writer:
    #: ``JointRefinement._build_result``.
    parametric_form_joint: ParametricFormReading | None = None

    #: Each parametric declaration as the fit resolved it, with its
    #: coefficients' covariance in the caller's units, one
    #: :class:`~rietx.schemas.parametric.RefinedParametricEquation` per declaration in
    #: declaration order (WP-1325).  :meth:`parametric_value` evaluates one at
    #: any coordinate.  ``None`` exactly when :attr:`parametric` is, and on a
    #: result written before schema 0.57.  One writer:
    #: ``JointRefinement._build_result``.
    parametric_equations: list[RefinedParametricEquation] | None = None

    # How many explicit :class:`~rietx.schemas.instrument.HumpComponent` terms
    # this fit declared — the other half of "how flexible was the background":
    # :class:`Identifiability`'s absorption table says what the background could
    # imitate, this says with how many free peaks it was allowed to do it (N
    # peaks are 3N parameters with unconstrained positions), and a reader
    # comparing two Rwp values has to be able to see them.
    #
    # It sits **here and not on** :class:`Identifiability`, whose members are
    # read off the final Jacobian and therefore exist only where a solve
    # measured them.  This is not a measurement: it is
    # ``len(CompiledModel.component_paths)``, a count of what the instrument
    # *declared*, available wherever a compiled model is.  Behind that carrier's
    # guard it read 0 — "none declared" — on every ``replay``, which is a
    # different claim from the true one and the reason it moved.  Read off the
    # frozen compile state rather than counted from ``parameters``: a peak
    # declared and never freed is still freedom the caller granted, and it would
    # not appear there.
    #
    # ``0`` therefore means none was declared, exactly off; ``None`` means
    # nothing here counted — the ``data_support`` convention, and for the same
    # reason, a joint fit (one count per pattern, reported
    # through each pattern) or a result recorded before the feature existed.
    n_extra_components: int | None = None
    #: How many of those are **background-landing** — humps, in v1.4's
    #: vocabulary (WP-1103).  Equal to :attr:`n_extra_components` until the seam
    #: gained a second member, and a separate number now because the two answer
    #: different questions: that one is "what did I declare", this one is "how
    #: much *background* flexibility was granted", which is what a reader
    #: comparing two Rwp values needs and what
    #: :attr:`Identifiability.background_absorption` screens.  A declared sharp
    #: peak is in the first and not the second.
    #:
    #: Written from ``len(CompiledModel.component_paths)``, the frozen compile
    #: state, on the same terms as the count above — declared, not measured, so
    #: a ``replay`` carries it.  ``None`` means nothing counted, never "none
    #: declared", which is ``0``.
    n_background_components: int | None = None
    #: Which σ rule weighted the fitted channels, counted (WP-1952; WP-2002
    #: B14): the file's esd, the Poisson fallback √max(y, 1), and the channels
    #: inside the range whose σ ≤ 0 left the fit.  Written from
    #: ``CompiledModel.sigma_rule``, which :meth:`PatternData.sigma_rule` built
    #: at compile with the fit's own window, so a ``replay`` carries it too.
    #: ``None`` means nothing here counted: a joint fit (each pattern has its
    #: own), or a result recorded before the field existed.
    sigma_rule: SigmaRule | None = None

    @model_validator(mode="before")
    @classmethod
    def _migrate_v1_2_n_background_peaks(cls, value: Any) -> Any:
        """Read a 1.2-era ``n_background_peaks`` count under its new name.

        The second half of WP-1102's rename, and the half the textual repair in
        :mod:`rietx.schemas.migrate` cannot reach: ``n_background_peaks`` has no
        word boundary before ``background_peaks``, and a saved result is read at
        a fourth point (``rietx html <result.json>``) that is not one of that
        module's :data:`~rietx.schemas.migrate.READ_POINTS`.  Without this, a
        result JSON written by v1.2 raises ``extra_forbidden`` on open, which is
        the direction the repo does **not** break in: old documents open.

        A count, not a path, so it is repaired at the schema exactly the way
        ``Instrument._migrate_v1_2_background_peaks`` repairs the field: an
        explicit new-name value wins, the legacy key being a leftover then.
        """
        if isinstance(value, dict) and _LEGACY_COUNT_FIELD in value:
            value = dict(value)
            legacy = value.pop(_LEGACY_COUNT_FIELD)
            value.setdefault("n_extra_components", legacy)
        # ``n_background_components`` landed in v1.4 beside a second union
        # member.  Before it, every declared component *was* background, so a
        # document that counted one and not the other is telling us both — and
        # without this the count silently disappears from
        # ``report.background.n_peaks`` the moment an older result is reopened,
        # which is the ``None``-means-nothing-counted lie one field over.  A
        # v1.4 writer always states both (0 included), so this never overrides
        # a real answer.
        if (isinstance(value, dict)
                and value.get("n_extra_components") is not None
                and value.get("n_background_components") is None):
            value = dict(value)
            value["n_background_components"] = value["n_extra_components"]
        if isinstance(value, dict) and "histograms" in value:
            value = _rescope_legacy_paths(value)
        return _fold_renamed(value, "histograms", "patterns")

    #: Which part of its file the fit fitted, and what lies outside each cut
    #: (WP-2075) — see :class:`FitRange`.  Written by ``Refinement.fit`` and
    #: ``run_stage``, the places the whole
    #: :class:`~rietx.schemas.pattern.PatternData` is at hand; ``None`` for
    #: a joint fit (each pattern's is on ``PatternResult.fit_range``), for a
    #: time-of-flight bank's (its cuts are in
    #: microseconds, and the record is in 2θ degrees), and for one written before
    #: 0.63.  A history step replayed, or drawn again in the GUI, has it where
    #: the step's R_exp shows the same channels are fitted now (WP-1990).
    fit_range: FitRange | None = None

    # Per-pattern slices of a joint refinement (WP-0308);
    # empty for an ordinary single-pattern fit.  ``statistics`` above is then
    # the pooled combined number and ``two_theta``/``y_*`` mirror pattern 0.
    patterns: list[PatternResult] = Field(default_factory=list)

    @property
    def usable(self) -> bool:
        """Whether this fit can be read at all (WP-1336): the solver converged
        **and** no diagnostic carries level ``"error"``.

        An expression over :attr:`Diagnostic.level`, never a list of codes
        (WP-1037's rule for a derived flag): an error-level code added later is
        counted the day it is written, with nothing here to edit.  ``False``
        means do not read the values.

        **A refinement raises no diagnostic at ``"error"`` today** (WP-2005),
        so on a new fit this equals ``status == "converged"``.  A fit whose
        phases explain nothing of the pattern converges and reads ``True``.
        To check for that, compare ``statistics.rwp`` with
        ``statistics.rwp_without_phases``: equal means the phases explain
        nothing.  The warnings still name what each number may not be quoted
        as (class docstring).

        It reads nothing but the result, so a stored result answers the same
        on every machine, and the package's own readers (the structure
        solver's trial cost) never depend on a caller's preferences.  A caller
        who treats a code as blocking asks :meth:`usable_under` instead.
        """
        return (self.status == "converged"
                and not any(d.level == "error" for d in self._every_diagnostic()))

    def usable_under(self, levels: dict[str, str]) -> bool:
        """:attr:`usable` with the caller's per-code override applied
        (WP-2037 clause 4): ``levels`` maps a code to ``"allow"``, ``"warn"``
        or ``"deny"``, as ``summary(levels=…)`` takes it, and a code the
        caller denies makes the fit unusable to them.  The override never
        lowers an error, so ``usable_under`` is never ``True`` where
        :attr:`usable` is ``False``.  An ``allow`` or ``warn`` on a code
        raised at ``error`` is refused, and ``summary(levels=…)`` prints the
        refusal in its diagnostics header ("1 allow refused: an error stays
        an error"), so a pipeline that reads only this boolean can see why
        its map did not hold.  An unknown code or word is refused.

        A method rather than a setting the property reads (ruled 2026-10-24):
        :attr:`usable` stays a function of the stored result alone, and the
        map is the caller's to keep, beside the code that applies it.
        """
        return (self.status == "converged"
                and not any(row.level == "error"
                            for row in diagnostic_view(self._every_diagnostic(),
                                                       None, levels)))

    def _every_diagnostic(self) -> list[Diagnostic]:
        """The result's own rows, then each pattern's on a joint fit, whose
        findings about one pattern are on that pattern alone."""
        return [*self.diagnostics, *(d for p in self.patterns for d in p.diagnostics)]

    # -- the abscissa ------------------------------------------------------
    @model_validator(mode="after")
    def _at_most_one_abscissa(self) -> "RefinementResult":
        return _refuse_two_abscissae(self)

    @property
    def axis(self) -> AxisKind | None:
        """Which abscissa this result carries — the discriminator.

        ``"two_theta"`` for a constant-wavelength fit, ``"tof"`` for a
        time-of-flight bank, ``None`` for a result that carries no curve at
        all.  Read off which field is set, never off the values: a range of
        1000-10000 is a plausible 2θ scan and a plausible flight-time window,
        and which one it is was settled by the fit.  See :func:`_axis_of`.
        """
        return _axis_of(self)

    @property
    def axis_unit(self) -> str | None:
        """The unit :attr:`axis` is measured in, for a label or a message."""
        a = _axis_of(self)
        return None if a is None else AXIS_UNITS[a]

    def x(self) -> np.ndarray:
        """The fitted abscissa as float64, whichever quantity it is.

        The peer of :meth:`~rietx.schemas.pattern.PatternData.x` one rank up,
        and the view every axis-blind consumer wants: it is the same array as
        ``two_theta`` on a constant-wavelength fit and as ``tof`` on a
        time-of-flight one.  Empty where the result carries no curve.  See
        :func:`_x_of`.
        """
        return _x_of(self)

    # -- numpy views -------------------------------------------------------
    def sig(self) -> np.ndarray:
        """Per-point σ for this result — **the one authority** (WP-1029 (s)).

        Every weighted residual in the package divides by this: the matplotlib
        panel, the ``write_html`` page, the VLM montage, Layer 0 and the GUI's
        curves routes.  They each open-coded it once, with three
        different policies, and agreed only because the disagreement lived in
        branches a modern result never takes.

        Normally this is a plain lookup rather than a computation, and that is
        the point: ``CompiledModel.sigma`` is what the stage weighted by, and
        ``refine`` stores it here verbatim, so the esd-column/Poisson choice was
        already made once at stage compile.  That is :meth:`PatternData.sig` for
        every model but one — a background holding a measured curve with
        ``fixed_sigma`` adds the curve's own counting statistics at compile
        (σ² = σ_y² + s²·σ_f², WP-1309), so σ here is wider than the pattern's
        own and is still the one a caller must divide by.  Two conditioning
        steps remain, both for callers that are about to divide:

        * results recorded before v0.2 carry no σ at all, and get the same
          Poisson ``√max(y,1)`` fallback the fit itself would have used
          (CLAUDE.md, Weights);
        * non-positive entries take :meth:`PatternData.sig`'s own rule,
          √max(y, 1), so a zero esd is a finite σ rather than an ``inf`` that
          loses the whole trace.  A fit never stores one (WP-1952 leaves such a
          channel out, or weights it so), so only a hand-built result has any.

        Note this says nothing about *where* σ came from: by the time a result
        exists, a file esd column and a Poisson estimate are the same array of
        floats.  ``DataRef.has_sigma`` is the fact that survives, and it is what
        the GUI and the text document both label the residual from.
        """
        y = np.asarray(self.y_obs, dtype=np.float64)
        if self.sigma:
            return _poisson_where_nonpositive(
                np.asarray(self.sigma, dtype=np.float64), y)
        return np.sqrt(np.maximum(y, POISSON_FLOOR_COUNTS))

    def for_pattern(self, h: int) -> "RefinementResult":
        """A single-pattern-shaped view of pattern ``h`` for reporting/plots.

        Swaps the top-level curves and statistics for pattern ``h``'s own and
        clears ``patterns``, so ``build_report(result.for_pattern(h))`` and
        ``result.for_pattern(h).plot()`` operate per pattern (reports are
        per-pattern — see :class:`PatternResult`).

        Paths are spelled as a single fit spells them (WP-1341).  The joint
        result scopes a per-pattern row ``pattern.<h>.``; the view keeps
        pattern ``h``'s rows, unscoped, and drops every other pattern's,
        in ``parameters``, ``instrument_at_defaults``, the background screen
        and the correlation matrix alike: the view's matrix is the joint
        one's block over the rows its ``parameters`` keep, so
        ``correlation.rho`` takes the view's own paths.  A shared row
        keeps the joint result's value, which for a WP-1131 size term is the
        shared column: a bank's K/L in Å⁻¹ when a bank is listed, otherwise
        the coefficient at pattern 0's wavelength.  A negative ``h`` counts from
        the end, as list indexing does.

        The view's ``diagnostics`` are pattern ``h``'s own, then the
        joint result's top-level findings that a reader of this pattern must
        see, each once (WP-2028): a finding whose ``where`` names a
        ``pattern.<h>.`` row, ``STAGE_FREED_NOTHING`` whose ``value`` is ``h``,
        and the fit-wide :data:`FINDINGS_IN_EVERY_VIEW`.  Their ``where``
        keeps the joint spelling.  The rest stay on the joint result.
        """
        if not self.patterns:
            if h == 0:
                return self
            raise IndexError("this result has no per-pattern slices")
        n = len(self.patterns)
        if not -n <= h < n:
            raise IndexError(f"pattern {h} of a {n}-pattern result")
        h %= n
        hr = self.patterns[h]
        prefix = f"pattern.{h}."
        # the joint matrix is P² numbers and the view takes a block of it, so
        # it is cut from ``self`` below and never copied whole per view
        view = self.model_copy(update={"identifiability": None}).model_copy(deep=True)
        view.parameters = [
            p.model_copy(update={"path": p.path[len(prefix):]})
            if p.path.startswith(prefix) else p
            for p in view.parameters
            if p.path.startswith(prefix) or not p.path.startswith("pattern.")]
        view.statistics = hr.statistics.model_copy(deep=True)
        # the joint solve's convergence figure belongs to the stages the view
        # keeps, so it travels with them (WP-1341)
        view.statistics.max_shift_over_esd = self.statistics.max_shift_over_esd
        # The slice's own abscissa — both fields, so a joint fit over banks of
        # different kinds cannot hand pattern h the previous one's axis.
        # Cleared before either is written, because this model validates on
        # assignment and refuses both at once: writing the new axis over a view
        # still holding the old one would raise on exactly the mixed case.
        view.two_theta = None
        view.tof = None
        if hr.two_theta is not None:
            view.two_theta = list(hr.two_theta)
        if hr.tof is not None:
            view.tof = list(hr.tof)
        view.y_obs = list(hr.y_obs)
        view.y_calc = list(hr.y_calc)
        view.y_background = list(hr.y_background)
        view.sigma = list(hr.sigma)
        view.sigma_rule = (hr.sigma_rule.model_copy()
                           if hr.sigma_rule is not None else None)
        view.fit_range = (hr.fit_range.model_copy(deep=True)
                          if hr.fit_range is not None else None)
        view.ticks = dict(hr.ticks)
        view.radiation = (hr.radiation.model_copy(deep=True)
                          if hr.radiation is not None else None)
        # the reflections the ticks label and this pattern's structure
        # R-factors, which the view used to drop (WP-1986, WP-2028)
        view.tick_hkl = {k: [list(r) for r in v] for k, v in hr.tick_hkl.items()}
        view.phase_agreement = [a.model_copy(deep=True)
                                for a in hr.phase_agreement]
        view.qpa = hr.qpa.model_copy(deep=True) if hr.qpa is not None else None
        view.air_scatter_chi2_share = hr.air_scatter_chi2_share
        view.roughness_intensity_decrease = hr.roughness_intensity_decrease
        view.hump_width_ratios = (None if hr.hump_width_ratios is None else
                                  dict(hr.hump_width_ratios))
        view.low_angle_residual = (hr.low_angle_residual.model_copy()
                                   if hr.low_angle_residual is not None else None)
        view.overlap_groups = (None if hr.overlap_groups is None else
                               [g.model_copy(deep=True) for g in hr.overlap_groups])
        view.absorption = (hr.absorption.model_copy(deep=True)
                           if hr.absorption is not None else None)
        view.restraints = (hr.restraints.model_copy(deep=True)
                           if hr.restraints is not None else None)
        # this pattern's held package defaults, kept and unscoped by the
        # rule ``parameters`` follows above (WP-2369)
        if self.instrument_at_defaults is not None:
            view.instrument_at_defaults = {
                k[len(prefix):] if k.startswith(prefix) else k: v
                for k, v in self.instrument_at_defaults.items()
                if k.startswith(prefix) or not k.startswith("pattern.")}
        # this pattern's own findings, then the fit-level ones a reader of
        # this pattern must see (WP-2028): those naming it, and the FIT ones
        # every pattern shares, each once
        view.diagnostics = list(hr.diagnostics)
        for d in self.diagnostics:
            if _names_pattern(d, h) and d not in view.diagnostics:
                view.diagnostics.append(d.model_copy(deep=True))
        if self.identifiability is not None:
            ident = self.identifiability

            def mine(screen: dict[str, float]) -> dict[str, float]:
                return {k[len(prefix):]: v for k, v in screen.items()
                        if k.startswith(prefix)}

            def spelt(path: str) -> str:
                return path[len(prefix):] if path.startswith(prefix) else path

            def seen(paths) -> bool:
                # a row of the parameter-space tables belongs to this view
                # unless it is another pattern's own: a mode or pair that
                # touches this pattern's rows or a shared one is its to quote,
                # one whose every loading is another pattern's own row is not
                return any(path.startswith(prefix) or not path.startswith("pattern.")
                           for path in paths)

            # this pattern's background, declared-peak and roughness screens,
            # as a single fit spells them (WP-1341, WP-2028): the joint result
            # scopes every row pattern.<h>..  The joint matrix's tables are
            # the fit's, one measurement of what was solved, so a view keeps
            # each entry that touches its own rows or a shared one, whole, its
            # own rows losing their scope as in parameters and another
            # pattern's keeping theirs.  An entry made only of other
            # patterns' own rows is theirs and is dropped (a Caglioti trade-
            # off in pattern 0's instrument is no part of pattern 1's report).
            update: dict = {
                "exchangeability": [e.model_copy(deep=True)
                                    for e in ident.exchangeability],
                "background_absorption": mine(ident.background_absorption),
                "extra_peak_absorption": mine(ident.extra_peak_absorption),
                "roughness_absorption": mine(ident.roughness_absorption),
                "top_correlations": [
                    c.model_copy(update={"path_a": spelt(c.path_a),
                                         "path_b": spelt(c.path_b)})
                    for c in ident.top_correlations
                    if seen((c.path_a, c.path_b))],
                "soft_modes": [
                    m.model_copy(update={"loadings": {
                        spelt(k): v for k, v in m.loadings.items()}})
                    for m in ident.soft_modes if seen(m.loadings)]}
            joint = ident.correlation
            if joint is not None:
                # and its block of the joint matrix, over the rows
                # ``parameters`` keeps, spelled as they are (WP-1990): a
                # pair with another pattern's own row stays on the joint
                # result, since a view's matrix must match its parameters
                keep = [i for i, p in enumerate(joint.paths)
                        if p.startswith(prefix) or not p.startswith("pattern.")]
                # ``keep`` ascends, so i ≥ j and ρ(i, j) is at i(i+1)/2 + j
                update["correlation"] = (CorrelationMatrix(
                    paths=[spelt(joint.paths[i]) for i in keep],
                    lower=[joint.lower[i * (i + 1) // 2 + j]
                           for a, i in enumerate(keep) for j in keep[:a + 1]])
                    if len(keep) > 1 else None)
            view.identifiability = ident.model_copy(update=update)
        view.patterns = []
        return view

    def plot(self, path: str | Path | None = None, **kw):
        """Draw this result, writing it to the file ``path`` when given:
        :func:`rietx.viz.plots.plot_result`, forwarding ``**kw``."""
        from ..viz.plots import plot_result

        return plot_result(self, path=path, **kw)

    def parameter(self, path: str) -> RefinedParameter:
        """The refined row at the parameter dot-path ``path``.

        A held or fixed parameter has no row (:class:`RefinedParameter`), and
        the ``KeyError`` says which it was, or names the nearest rows (WP-2422)."""
        for p in self.parameters:
            if p.path == path:
                return p
        refuse_retired_scope([path], "RefinementResult.parameter()", KeyError)
        raise KeyError(no_row(path, self))

    def parametric_value(self, equation: str, coordinates: dict[str, float] | None = None,
                         *, row: list[float] | None = None) -> ParametricValue:
        """A parametric equation's target at any coordinate, with its esd (WP-1325).

        ``equation`` names the declaration.  ``coordinates`` is a dict from each
        coordinate the equation reads, a polynomial's or a formula's, to its value
        in the coordinate table's units:
        ``result.parametric_value("a", {"T": 300.0})``.  A ``"constant"`` equation
        takes none, and a ``"design"`` equation takes a ``row`` instead.  Reads the
        stored coefficients (:attr:`parametric`), their covariance and the resolved
        reference (:attr:`parametric_equations`), and the form test (:attr:`parametric_form`
        and :attr:`parametric_form_joint`), whose verdicts ride beside the value
        because the esd assumes the form.  At a pattern's own coordinates this is that pattern's
        ``pattern.<h>.`` target row, value and esd.
        """
        if self.parametric_equations is None:
            raise ValueError(
                "this result carries no parametric equation to evaluate: it declared "
                f"none, or was written before {DIST_NAME} 1.10")
        declared = {r.equation.name: r for r in self.parametric_equations}
        if equation not in declared:
            hint = did_you_mean(equation, declared)
            raise KeyError(f"no parametric equation named {equation!r}; this result has "
                           f"{sorted(declared)}" + (f"; {hint}" if hint else ""))
        coefficients = [c for c in self.parametric or [] if c.equation == equation]
        form = next((t for t in self.parametric_form or [] if t.equation == equation), None)
        return declared[equation].evaluate(coefficients, form, coordinates, row,
                                           joint=self.parametric_form_joint,
                                           definitions=self.parametric_equations)

    def _repr_html_(self) -> str:
        """The notebook form, in one ``<pre>`` (WP-1544, WP-2039): the
        termination view ``print`` gives, with each diagnostic's explanation
        under its ``help:`` line, then the refined parameters as a table of
        the same numbers as ``parameters``."""
        from .._display import _number, pre_html, table_text
        lines = self._text_lines(notebook=True)
        rows = [(p.path, _number(p.value, p.stderr),
                 "" if p.at_bound is None else str(p.at_bound).lower())
                for p in self.parameters]
        header = ("path", "value", "at_bound")
        # an equation's column only where an equation set a row (WP-1325), so a fit that
        # declared none keeps its three columns
        if any(p.equations for p in self.parameters):
            header += ("equations",)
            rows = [(*row, ", ".join(p.equations or ()))
                    for row, p in zip(rows, self.parameters, strict=True)]
        if rows:
            lines += [f"  parameters: {len(rows)}", *table_text(header, rows, "    ")]
        return pre_html("\n".join(lines))

    def __str__(self) -> str:
        """The termination view a bare result can answer (WP-1302): per-stage
        status, every diagnostic, provenance, agreement indices last, each
        pattern's own beneath the pooled ones on a joint fit.  It takes
        no deliverable, so the diagnostics print as :func:`diagnostic_view`
        gives them without one: the errors in full, every other row on one
        line (WP-2037).

        Not the full view — ``Refinement.summary()`` adds the rows that need
        the compiled model (Layer 1's summary sentence, a deliverable's rows,
        the plan and held paths) around this one, in
        the order the agent skill §10's stop conditions declare.  This
        is what a caller holding only the result — the return value of
        ``fit()``, or one read back from a project — can print without it.
        """
        return self.summary()

    def summary(self, *, deliverable: str | None = None,
                levels: dict[str, str] | None = None) -> str:
        """``str(result)`` with its diagnostics read under ``deliverable``
        (WP-2037): the errors and the warnings for that purpose in full, the
        rest one line each, as :func:`diagnostic_view` gives them.  So the
        reading rule ``str(result)`` closes on can be followed by a caller
        holding only the result.  ``levels`` is the caller's per-code
        override, ``{code: "allow" | "warn" | "deny"}``
        (:func:`diagnostic_view`); a word that would lower an error is
        refused, and the diagnostics header counts it.

        It filters the diagnostics and adds nothing else: the rows that decide
        a purpose need the compiled model, and a closing line names
        :meth:`rietx.refine.Refinement.summary`, which prints them.  An
        unknown deliverable, code or level is refused.
        """
        if deliverable is not None:
            _check_deliverable(deliverable)
        _check_levels(levels)
        return "\n".join(self._text_lines(deliverable=deliverable, levels=levels))

    def _text_lines(self, notebook: bool = False, deliverable: str | None = None,
                    levels: dict[str, str] | None = None) -> list[str]:
        """The termination view's lines; ``notebook`` adds each diagnostic's
        explanation (:func:`_diagnostic_lines`)."""
        lines = [f"RefinementResult: {self.status} ({self.mode})"]
        lines += _stage_lines(self.stages, self.statistics.max_shift_over_esd)
        own = _diagnostic_lines(self.diagnostics, deliverable, notebook=notebook,
                                levels=levels, label="fit diagnostics"
                                if self.patterns else "diagnostics")
        if self.patterns:
            # "none" here says nothing of the patterns' own findings
            own[0] += "; each pattern's own are listed below"
        lines += own
        if deliverable is not None:
            lines.append(f"    {RESULT_DELIVERABLE_NOTE}")
        lines += _parametric_lines(self.parametric, self.parametric_form,
                                   self.parametric_form_joint)
        lines.append(_provenance_line(self.provenance))
        lines.append(_agreement_line(self.statistics))
        if self.patterns:
            lines[-1] += f"; pooled over {len(self.patterns)} pattern(s):"
            lines += _pattern_lines(self.patterns, deliverable, levels)
        return lines
