"""``Refinement.profile_fraction()`` result schemas and gates (WP-1320).

A weight fraction's esd is the curvature of χ² where the fit stopped, so it
describes one basin.  A trace phase's scale trades against its width until its
peaks are background, and that ridge can hold several basins at one χ² (issue
#203: 1.41 ± 0.65 wt% on a pattern admitting 0 %, ~1.5 % and 98.7 % within
0.011 pp of Rwp).  The profile pins the phase's width on a grid, refits the
rest, and reports every fraction the data admits: a *range*, beside the answer
rather than inside it, with the grid carried so the range can be checked.

Constants live beside the models they gate, as in ``schemas/suggest.py``, so the
serialized profile explains its own gate.
"""

from __future__ import annotations

from pydantic import Field

from .common import Base, Diagnostic

#: The Δχ² for one parameter at 95 % (χ²₁'s 0.95 quantile, 1.96²).  The
#: confidence level is the choice; the number follows from it.  It is scaled by
#: the fit's χ²_red and the square of its Bérar-Lelann factor, the calibration
#: every reported esd already carries, so on a single quadratic basin the
#: admissible set reproduces W ± 1.96 esd (measured 2026-11-02: the control
#: pattern in ``tests/test_qpa_multimodal.py`` lands at 0.72 of that
#: half-width; the two-basin fixture, which is not one basin, at 118).
FRACTION_PROFILE_DCHI2 = 3.84

#: The default grid, as the phase's own FWHM contribution in degrees 2θ at the
#: middle of the fitted range: 0 (instrument only), then this many values
#: spaced logarithmically from :data:`FRACTION_PROFILE_FWHM_MIN` to half the
#: fitted span, ~2.3× per step on an 85° range.  The grid only finds the
#: basins; refits between its points follow each to its bottom and solve where
#: it ends, so 7, 16 or 33 values give the same range (WP-2017 group O).
FRACTION_PROFILE_N_FWHM = 11

#: How far a profile's refit may leave the weight fraction from the minimum it
#: is falling to, in the esd that refit would give it (``optimize.lm.ProfileStop``).
#: A χ² still t above its minimum moves no linear function of the parameters by
#: more than √(t/(χ²_red·f²)) of its esd (Cauchy-Schwarz), so the refit stops at
#: t = this² · χ²_red · f².  It says nothing about which minimum that is.
FRACTION_PROFILE_STOP_ESD = 0.01

#: The smallest nonzero FWHM on the default grid, degrees 2θ — below a lab
#: instrument's own width and near a synchrotron's.
FRACTION_PROFILE_FWHM_MIN = 0.01

#: The largest FWHM on the default grid, as a fraction of the fitted span in
#: degrees 2θ.  Half, because on the whole span a pinned width outruns the peak
#: windows frozen at stage compile (WP-1320: the two compiles' χ² were over 1 %
#: apart at 85° on the fixture's 85° range and not at 60°).  A basin broader
#: than this goes unseen.
FRACTION_PROFILE_FWHM_MAX_SPAN = 0.5


class FractionProfilePoint(Base):
    """One pinned width and what the refit made of the fraction there.

    ``value`` is the pinned parameter in its own units; ``fwhm`` is the same
    value read as the phase's FWHM contribution at the middle of the fitted
    range, degrees 2θ, which is what makes axes of different units comparable.
    ``chi2`` is the data's own Σ w·Δ², never the reduced figure, and
    ``delta_chi2`` is measured from :attr:`FractionProfile.chi2_best`.  A refit
    that raised records ``error`` and leaves the numbers ``None``, and one whose
    scales could form no fraction records ``error`` beside its χ²: a point that
    could not be measured is absent, never admissible.

    ``status`` is how the refit's stage ended.  ``"max_iter"`` used all its
    evaluations, and ``"chi2_out_of_reach"`` was given up because the rest of
    them could not have brought χ² under the cut.  Either way ``chi2`` is an
    upper bound.

    Attributes
    ----------
    axis
        The dot-path of the width parameter that was pinned.
    value
        The value it was pinned at, in the parameter's own unit.
    fwhm
        The same width as a peak FWHM at the middle of the fitted range, in degrees
        2θ. It is on one scale for every axis.
    admissible
        ``True`` where χ² here is low enough that the data allow this fraction.
    weight_fraction
        The phase's weight fraction with the width pinned here, from 0 to 1.
        ``None`` where the refit failed or left no fraction to read.
    chi2
        The χ² the refit reached, as a sum over the data that is not divided by the
        degrees of freedom. ``None`` where the refit failed.
    delta_chi2
        How far ``chi2`` is above the profile's ``chi2_best``. ``None`` where
        ``weight_fraction`` is.
    rwp
        The refit's weighted profile R factor, as a fraction. ``None`` where the
        refit failed.
    status
        How the refit ended. ``max_iter`` means it used all its evaluations.
        ``chi2_out_of_reach`` means it was stopped because it could not become
        admissible. After either, ``chi2`` is an upper bound. ``None`` where the
        refit failed.
    error
        Why there is no weight fraction. ``None`` where there is one.
    node_id
        The history node the refit recorded. ``None`` where the refit failed, or
        where history is off.
    """

    axis: str
    value: float
    fwhm: float
    admissible: bool
    weight_fraction: float | None = None
    chi2: float | None = None
    delta_chi2: float | None = None
    rwp: float | None = None
    status: str | None = None
    error: str | None = None
    node_id: str | None = None


class FractionProfile(Base):
    """Every fraction of one phase the pattern admits along its width.

    ``weight_fraction`` and ``weight_fraction_stderr`` are the caller's fit,
    copied so the profile reads on its own.  A point is **admissible** when its
    ``delta_chi2`` is at most ``delta_chi2_cut`` (:data:`FRACTION_PROFILE_DCHI2`
    × χ²_red × f², f the fit's ``esd_inflation``).  ``range_low`` and
    ``range_high`` span the admissible points and the fit itself when it is
    admissible, so they are an **inner** bound on the 95 % profile set.
    The default grid solves the two ends of the range, each to 1 % of the cut
    or to 0.25 % of the range, whichever comes first.  An end of a stretch
    whose fractions lie inside the range is left where the grid put it.  A grid
    of the caller's is run as given, and a coarser one can only narrow the range.

    A dip in χ² above the cut is followed only where the slopes beside it say
    it could come under the cut.  That is an estimate, and nothing here names
    the dips it left.  They can be read off ``points``: a point with χ² under
    both its neighbours' and above the cut.  A ``fwhm=`` grid around one
    measures it.

    ``fit_admissible`` is ``False`` when a pinned refit found χ² lower than the
    fit's by more than the cut, which says the fit did not reach the lowest
    basin along this ridge.  ``excess`` is the farthest admissible fraction
    from the fit's, in units of the esd's 95 % half-width (1.96 esd), ``None``
    where the fit carries no esd.  ``diagnostics`` holds one
    ``QPA_FRACTION_RANGE`` info record stating the range and ``excess``
    wherever ``excess`` is defined, and nothing otherwise.  Until 1.10 it held
    ``QPA_FRACTION_UNDETERMINED``, a warning only past an excess of 2, a
    number chosen rather than measured (WP-2002, B12).

    Attributes
    ----------
    phase
        The name of the phase.
    phase_index
        Its position in the structure's list of phases, from 0.
    axes
        The dot-paths of the width parameters that were scanned.
    weight_fraction
        The weight fraction of the fit that was profiled, from 0 to 1.
    weight_fraction_stderr
        That fraction's esd. ``None`` where the fit gave none.
    chi2_fit
        The fit's χ², as a sum over the data that is not divided by the degrees of
        freedom.
    chi2_best
        The lowest χ² of the fit and its refits.
    delta_chi2_cut
        How far above ``chi2_best`` a point's χ² may be and still be admissible. It
        is the 95 % limit for one parameter, scaled as the fit's esds are.
    fit_admissible
        ``False`` where a refit found a χ² so much lower that the fit itself is not
        admissible. Do not quote the range then. Check first whether the phase's
        width took up background or a broad feature that the model lacks. Correct
        the model, or refine the width if it was fixed, and fit again.
    points
        One row per refit, in order of axis and then of width.
    range_low, range_high
        The lowest and highest admissible weight fractions. The true range can be
        wider, because only the widths in ``points`` were tried.
    excess
        How far the range reaches from the fit's fraction, in units of 1.96 esd. Up
        to about 1, the esd describes the range. Well above 1, quote the range
        instead. ``None`` where the fit gave no esd.
    diagnostics
        A ``QPA_FRACTION_RANGE`` message that states the range. Empty where
        ``excess`` is ``None``.
    """

    phase: str
    phase_index: int
    axes: list[str]
    weight_fraction: float
    weight_fraction_stderr: float | None = None
    chi2_fit: float
    chi2_best: float
    delta_chi2_cut: float
    fit_admissible: bool
    points: list[FractionProfilePoint] = Field(default_factory=list)
    range_low: float
    range_high: float
    excess: float | None = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)
