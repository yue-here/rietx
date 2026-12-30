"""The result schemas and constants of ``profile_interval``, a verb of
``Refinement`` and ``JointRefinement`` (WP-1929, #1649).

A row on its bound keeps its value and its marginal esd and is flagged
(``RefinedParameter.at_bound``), but a Wald esd is not a confidence interval
there: the estimate has no symmetric sampling distribution on the boundary of
the parameter space (Self & Liang, 1987, J. Am. Statist. Assoc. 82, 605).  The
profile interval is the number such a row can carry (Venzon & Moolgavkar, 1988,
Appl. Statist. 37, 87): pin the parameter, refit the rest, and read where the
data's χ² has risen by a threshold.  It answers for an interior row too, where
it shows what the esd's symmetric ± hides.

Constants live beside the models they gate, as in ``schemas/fraction.py``, so
the serialized interval explains its own search.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from .common import Base

#: The confidence level a profile interval is drawn at unless the caller says
#: otherwise.  The level is the choice and the Δχ² follows from it: 3.84 for a
#: two-sided interval at 95 %, 2.71 for a one-sided one.
PARAMETER_INTERVAL_LEVEL = 0.95

#: How many refits one side of the interval may spend before it stops and says
#: so.  Measured, a side costs 6-10 refits on the synthetic fixture
#: (``tests/test_parameter_interval.py``) and 14-30 on the BT-1 neutron fit,
#: two refits a probe at least, since the second is what says the first had
#: settled.  The default is twice the most a side has measured.  It moves no
#: end: a side that runs out has none and reads ``"refits"``, a probe cut off
#: while its χ² was still falling included.
PARAMETER_INTERVAL_MAX_REFITS = 60

#: The most refits one pinned value may take to settle beside a moment that
#: shares its position (``strategy/cosited_support.py``).  A profile interval
#: (:mod:`rietx.strategy.parameter_interval`) has no such cap: it refits until
#: χ² stops falling, inside ``max_refits``.
PARAMETER_INTERVAL_SETTLE_RUNS = 4

#: The tolerance an interval's end is solved to, in units of the fit's esd for
#: the row, or as a fraction of the end's distance from the value where the
#: first probe already passed the threshold (WP-2060, ``_walk``).  An end is
#: quoted to two significant figures of the esd at most, so a thousandth of it
#: is below anything a reader can see, and it moves the Δχ² at the end by
#: about 0.1 % of the threshold.
PARAMETER_INTERVAL_XTOL = 1e-3

#: The factor each probe's distance from the fit grows by while one side looks
#: for a value past the Δχ² threshold, starting one esd out.  Doubling brackets
#: an end within log₂ of its distance in esds, then the end is solved inside
#: the bracket, so on a side with one crossing the factor sets the cost and
#: moves no end.  Where window recompiles give the profile several crossings,
#: the growth can decide which one the bracket holds.
PARAMETER_INTERVAL_BRACKET_GROWTH = 2.0

#: A χ² difference the interval treats as nothing, as a fraction of the Δχ²
#: threshold.  It decides two things: whether a probe has settled, its last
#: refit having lowered χ² by no more than this, and whether a probe that landed
#: below the fit's χ² says the fit was not at its minimum along the path.
#: A minimum lower by δ moves each end by about
#: δ/(2·threshold) of its distance from the fit, so 1 % of the threshold is
#: half a percent of the interval.  A refit converging to its own ftol lands a
#: few parts in 10⁹ of χ² from the fit, far inside it.
PARAMETER_INTERVAL_CHI2_TOL = 0.01

#: How far above its minimum a profile's refit may stop, as a fraction of the
#: Δχ² threshold (``optimize.lm.ProfileStop``).  A
#: tenth of :data:`PARAMETER_INTERVAL_CHI2_TOL`, so two refits' χ² differ by
#: what the search counts as nothing.  An end moves by about half this fraction
#: of its distance from the fit, a thousandth of an esd.  Until 1.15 a refit ran
#: to the solver's 1e-9 of χ², some thousandfold finer.
PARAMETER_INTERVAL_STOP_TOL = 0.1 * PARAMETER_INTERVAL_CHI2_TOL

#: Why one side of the interval stopped.  ``"threshold"``: the data's χ² rose
#: by the threshold, and the end is that root.  ``"bound"``: the side reached
#: the parameter's own limit first, or the one a tie's bounded dependent leaves
#: it, so the end is the limit; a one-sided interval's bounded end always reads
#: this.  ``"refits"``: the side spent its refit budget before it could say
#: either, and has no end.
#: ``"error"``: a refit raised, or the refits stepping back toward the fit
#: did not come back down to its χ² (WP-2060), and the side has no end; the
#: last point's ``error`` says which.  ``"period"``: a
#: moment angle's side reached half a turn from the value with the χ² still
#: under the threshold, and has no end: an angle repeats every 2π, so past
#: half a turn the side only revisits directions the other side covers
#: (WP-2002; a flat azimuth, or a moment the data no longer see).
IntervalStop = Literal["threshold", "bound", "refits", "error", "period"]


class ParameterIntervalPoint(Base):
    """One pinned value and the lowest data χ² its refits reached there.

    ``chi2`` is the data's own Σ w·Δ², never the reduced figure, and
    ``delta_chi2`` is measured from :attr:`ParameterInterval.chi2_fit`, so it
    is negative where a probe found a lower χ² than the fit.  ``runs`` is how
    many refits the value took to settle
    (its χ² stopped falling), and ``status`` and ``node_id``
    belong to the one that reached ``chi2``; ``node_id`` is ``None`` where the
    refits recorded no node: the caller disabled history, the fit is joint and
    keeps none, or the interval is one a fit computed unasked
    (``RefinedParameter.interval``, WP-2002).  A refit that raised records ``error``, and the
    numbers stay ``None`` when it was the first.

    Attributes
    ----------
    value
        The value the parameter was pinned at.
    runs
        How many refits it took for χ² to stop falling. 0 means the model refused
        the value.
    chi2
        The lowest χ² the refits reached, as a sum over the data that is not divided
        by the degrees of freedom. ``None`` where no refit finished.
    delta_chi2
        How far ``chi2`` is above the fit's. Below 0 means the refit found a better
        fit. ``None`` where ``chi2`` is.
    status
        How the refit that reached ``chi2`` ended: ``converged``, ``max_iter`` or
        ``diverged``. ``None`` where ``chi2`` is.
    error
        Why the search could not use this value: a refit failed, or the refits near
        the fit did not come back down to its χ². ``None`` where neither happened.
    node_id
        The history node of the refit that reached ``chi2``. ``None`` where the
        refits recorded none: history is off, the fit is joint, the fit computed the
        interval itself, or no refit finished.
    """

    value: float
    runs: int
    chi2: float | None = None
    delta_chi2: float | None = None
    status: str | None = None
    error: str | None = None
    node_id: str | None = None


class ParameterInterval(Base):
    """The profile interval for one refined parameter.

    ``value``, ``stderr`` and ``at_bound`` are the caller's last fit, copied so
    the interval reads on its own.  ``stderr`` is ``None`` for a moment angle
    the fit's covariance left out at a direction the pattern is even about
    (one the symmetry fixes, or one the powder average cannot tell from its
    mirror image)
    (``StageResult.moment_angle_tests``, WP-1929), whose profile steps from
    the half-width that record carries instead.  ``one_sided`` is ``True`` when
    ``at_bound`` is, bar a row an inequality row alone holds
    (``CONSTRAINT_ACTIVE``), which sits on no limit of its own and is
    two-sided, and for a moment's modulus on 0 whose sign the data
    cannot see (WP-2060): the bound is one end, and the other is where the
    data's χ² has risen by ``delta_chi2_cut``.  That threshold is ``quantile`` × χ²_red
    × f², f the fit's ``esd_inflation``, with ``quantile`` the χ²₁ point at
    ``level`` for a two-sided interval and at 2·``level`` − 1 for a one-sided
    one (3.84 and 2.71 at 95 %).

    ``lower`` and ``upper`` are the ends, and ``lower_stop`` and
    ``upper_stop`` say why each side stopped (:data:`IntervalStop`).  An end
    is ``None`` when its side stopped on ``"refits"``, ``"error"`` or ``"period"``.

    ``chi2_lowest`` is the lowest data χ² found, the fit's included.
    ``fit_is_minimum`` is ``False`` when a probe found χ² below the fit's by
    more than :data:`PARAMETER_INTERVAL_CHI2_TOL` of the threshold, which says
    the fit did not reach the minimum along this path and the ends, measured
    from the fit, are too wide.  ``points`` holds one row per pinned value in
    the order they ran, and ``n_refits`` is the refits they took, the sum of
    their ``runs``.

    Attributes
    ----------
    path
        The dot-path of the parameter. On an interval for the summed moment of two
        atoms on one site, it is the first atom's.
    value
        The fitted value.
    stderr
        Its esd. ``None`` where the fit gave none, as for a moment angle that
        symmetry fixes.
    at_bound
        Whether the fit left the parameter on its limit, copied from the result.
        ``None`` where that was not tested.
    level
        The confidence level, 0.95 for 95 %.
    one_sided
        ``True`` where one end is a limit the fit already sat on, so only the other
        end was searched for.
    quantile
        The rise in χ² that ``level`` stands for with ideal weights. At 95 % it is
        3.84 for two ends and 2.71 for one.
    delta_chi2_cut
        The rise in χ² that sets an end in this fit: ``quantile`` scaled as the
        fit's esds are.
    lower, upper
        The ends of the interval. ``None`` where that side found no end, and
        ``lower_stop`` or ``upper_stop`` says why.
    lower_stop, upper_stop
        Why the search on that side stopped. ``threshold`` means χ² rose enough, and
        ``bound`` means the parameter reached its limit. ``refits`` (none left),
        ``error`` (a refit failed, or the refits near the fit did not come back down
        to its χ²) and ``period`` (half a turn of a moment angle) give no end.
    chi2_fit
        The fit's χ², as a sum over the data that is not divided by the degrees of
        freedom.
    chi2_lowest
        The lowest χ² of the fit and its refits.
    fit_is_minimum
        ``False`` where a refit found a clearly lower χ² than the fit. The fit had
        not reached its minimum and the interval is too wide, so refit before
        quoting it.
    points
        One row per value tried, in the order they ran.
    n_refits
        How many refits the search took.
    """

    path: str
    value: float
    stderr: float | None
    at_bound: bool | None
    level: float
    one_sided: bool
    quantile: float
    delta_chi2_cut: float
    lower: float | None
    upper: float | None
    lower_stop: IntervalStop
    upper_stop: IntervalStop
    chi2_fit: float
    chi2_lowest: float
    fit_is_minimum: bool
    points: list[ParameterIntervalPoint] = Field(default_factory=list)
    n_refits: int
