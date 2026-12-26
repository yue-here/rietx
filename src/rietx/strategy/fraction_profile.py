"""The width profile behind :meth:`rietx.refine.Refinement.profile_fraction`.

A weight fraction rides on its phase's scale, W_p = S_p·ZMV_p / Σ S_q·ZMV_q
(Hill & Howard, 1987, J. Appl. Cryst. 20, 467), and its esd is the curvature
of χ² at the converged point propagated through that ratio.  That curvature
describes one basin.  A trace phase's scale trades against its width: broaden
it far enough and its peaks become a hump the background shares, after which
the scale can grow at almost no χ² cost.  The surface along that ridge can
hold several basins at one χ², each with ordinary curvature and a tight esd,
and no converged-point quantity can see past the one the fit reached (issue
#203; ``tests/test_qpa_multimodal.py`` builds the synthetic twin).

**The axis is the phase's width, never its scale** (WP-1320's decision).
Profiling the scale directly is the textbook object, and #203's own design
proposed it, but a refit at a pinned scale reaches the hump basin only by
broadening the phase until it is no longer significant by
``PHASE_SUPPORT_SIGMA``, which is when WP-1301's collapse rule restores and
holds the phase's structure.  WP-1320 measured that under the pre-WP-1523
strongest-point test (the width held at 4× and 8× the fitted scale, and χ² ran
away); WP-2018 (C1) did not reproduce it under WP-1523's significance test.
Along the width profile of the two-basin fixture the hold keeps the cell
through the solve at 2 of the 12 grid refits, both in the barrier and outside
the cut, and moves W by at most 0.013 pp and χ² by at most 0.06; the profile's
range, excess and admissible flags are identical with ``phase_support_sigma``
set to ``None``.  At a pinned width the rest of
the problem is close to linear in the scale, the refit has one answer, and
the grid walks along the ridge.  So every free isotropic width term
of the phase is an axis, each pinned in turn on its own branch.

**Admissibility is the profile-likelihood cut, calibrated as the esds are**:
Δχ² ≤ :data:`~rietx.schemas.fraction.FRACTION_PROFILE_DCHI2` × χ²_red × f²
against the lowest χ² found, f the fit's Bérar-Lelann factor (Bérar &
Lelann, 1991, J. Appl. Cryst. 24, 1;
:func:`~rietx.optimize.statistics.berar_lelann_factor`).  A pinned refit is
the constrained hypothesis of Hamilton's test with one constraint (Hamilton,
1965, Acta Cryst. 18, 502), whose statistic is asymptotically χ²₁, and 3.84
is that distribution's 95 % point; the manual's eq. ``est-profile``.  Every admissible
point's fraction lies in the 95 % profile set for W, so the range is an inner
bound on it.  The χ² is the data's own Σ w·Δ², the quantity that calibration
is about; penalty rows (a P-spline's, restraints) are not in it.

**The default grid finds the basins; refits between its points measure them.**
A width the pattern fixes well is admissible over a few percent of itself, and
the grid steps by a factor of 2.3.  On nine synthetic fits of 3.4-58 wt% the
grid alone put the ends up to 1.4 esd inside the profile's own, and on four its
only admissible width was the fit's (WP-2017 group O).  So a width lower in χ²
than both its neighbours is followed to the bottom of its basin (Brent, 1973),
and wherever admissibility changes between two neighbours, the fit's own width
among them, :func:`_solve_end` refits until Δχ² sits on the cut.  Only what
could change the answer is refitted: a dip already admissible is followed while
it could lower the lowest χ², and an end is solved while it could widen the
range by 0.25 % of itself, which on a parabola is the same 1 % of the cut.  The
end reaching farthest goes first (WP-2017, 2026-12-25).  Every one of those
refits starts from an admissible refit beside it, or from the lowest
of its dip, never from a probe past the cut, so it stays in the basin it
measures.  A dip too shallow to reach the cut, judged from the slopes beside
it, is not followed (:func:`_dip_can_reach`), and its points stay on the
profile.  A caller's own ``fwhm`` grid is run as given.

**The refits are of the fit's own model** (WP-2017 Q30): what the fit held
stays held and nothing else is, as in ``parameter_interval`` since WP-2018 Q8.
Pinning one phase's strain otherwise released the instrument's Y, held as its
twin, and Y ran negative to cancel the pinned width: cpd-1a's fluorite read the
same χ² and fraction at every strain up to 57°.

**A refit stops when its χ² answers the question**
(:class:`~rietx.optimize.lm.ProfileStop`): once what is left to fall can move
no fraction by :data:`~rietx.schemas.fraction.FRACTION_PROFILE_STOP_ESD` of its
esd within its basin, or once the rest of its budget could not bring it under the cut.
A phase pinned tens of degrees wide leaves χ² thousands of cuts up and still
creeping, for 400 evaluations over windows as wide as the pattern.  A refit
that ended so is no start for the next width.  Where the pattern holds several
basins at one width, the stop can decide which of them a refit ends in, as any
change to the path can: cpd-1a's corundum has such widths.

**Read-only by construction**: every refit runs on a branch (or on a copy of
the models where the caller disabled history), with ``telemetry=False``
because the package discards these fits and a caller reads only the profile
(root CLAUDE.md, "an internal trial passes ``telemetry=False``").
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from contextlib import contextmanager, suppress

import numpy as np
from scipy.optimize import minimize_scalar

from .. import _writer
from ..optimize.lm import ProfileStop
from ..schemas.common import Diagnostic
from ..schemas.fraction import (
    FRACTION_PROFILE_DCHI2,
    FRACTION_PROFILE_FWHM_MAX_SPAN,
    FRACTION_PROFILE_FWHM_MIN,
    FRACTION_PROFILE_N_FWHM,
    FRACTION_PROFILE_STOP_ESD,
    FractionProfile,
    FractionProfilePoint,
)
from ..schemas.interval import (
    PARAMETER_INTERVAL_CHI2_TOL,
    PARAMETER_INTERVAL_XTOL,
)
from .pinned_start import pinned_start

#: The phase's isotropic width terms, in the order a default profile scans
#: them.  A Stephens block (``microstrain.dof.*``) is not an axis: it locks
#: ``lor_strain`` and has up to fifteen directions, so pinning one of them
#: pins no width.
WIDTH_TERMS = ("lor_strain", "lor_size", "gauss_strain", "gauss_size")


def width_value(term: str, fwhm: float, theta_deg: float) -> float:
    """The value of width term ``term`` contributing ``fwhm`` (deg 2θ) at θ.

    Inverts ``model.profiles.caglioti``: the Lorentzian terms add FWHM
    (``lor_size/cosθ``, ``lor_strain·tanθ``), the Gaussian ones add FWHM²
    (``gauss_size/cos²θ``, ``gauss_strain·tan²θ``).  ``theta_deg`` is θ, not
    2θ.  The laws are Scherrer size ∝ 1/cosθ and strain ∝ tanθ in the
    Thompson-Cox-Hastings split (Thompson, Cox & Hastings, 1987, J. Appl.
    Cryst. 20, 79), the Gaussian size term GSAS's ``P`` (Larson & Von Dreele,
    2004, GSAS manual).
    """
    th = math.radians(theta_deg)
    if term == "lor_strain":
        return fwhm / math.tan(th)
    if term == "lor_size":
        return fwhm * math.cos(th)
    if term == "gauss_strain":
        return (fwhm / math.tan(th)) ** 2
    if term == "gauss_size":
        return (fwhm * math.cos(th)) ** 2
    raise ValueError(f"{term!r} is not a width term; axes are {WIDTH_TERMS}")


def width_fwhm(term: str, value: float, theta_deg: float) -> float:
    """The FWHM (deg 2θ) that ``value`` of ``term`` contributes at θ, the
    inverse of :func:`width_value`."""
    ratio = max(value, 0.0) / width_value(term, 1.0, theta_deg)
    return ratio if term.startswith("lor_") else math.sqrt(ratio)


class _Unmeasured(Exception):
    """A refit gave no fraction, so the search it belongs to stops there."""


class _AtBottom(Exception):
    """The dip being followed has no more depth worth a refit."""


#: (FWHM, χ²) of one measured width
_Node = tuple[float, float]


def _dip_can_reach(a: _Node, b: _Node, c: _Node, level: float) -> bool:
    """Whether χ² looks able to come down to ``level`` between ``a`` and ``c``.

    ``b`` is lower than both.  Piyavskii and Shubert's bound (Shubert, 1972,
    SIAM J. Numer. Anal. 9, 379) says a curve no steeper than L cannot pass
    under (f₁ + f₂)/2 − L·(x₂ − x₁)/2 between two points.  L is not known
    here, so the steeper of the two measured slopes stands in for it and the
    answer is an estimate: a basin narrower than the grid's step, with gentle
    slopes either side, is missed, as the grid alone would miss it.
    """
    slope = max((a[1] - b[1]) / (b[0] - a[0]), (c[1] - b[1]) / (c[0] - b[0]))
    return any(0.5 * (p[1] + q[1]) - 0.5 * slope * (q[0] - p[0]) <= level
               for p, q in ((a, b), (b, c)))


def _depth_left(a: _Node, b: _Node, c: _Node) -> float:
    """How far below ``b`` the parabola through the three points goes."""
    left, right = b[0] - a[0], c[0] - b[0]
    down, up = (b[1] - a[1]) / left, (c[1] - b[1]) / right
    curvature = (up - down) / (left + right)
    slope = (down * right + up * left) / (left + right)
    return 0.25 * slope ** 2 / curvature if curvature > 0.0 else 0.0


def _solve_end(chi2: Callable[[float], float],
               inside: tuple[float, float], outside: tuple[float, float],
               best: float, cut: float,
               settled: Callable[[float, float], bool] = lambda x_in, x_out: False
               ) -> None:
    """Refit between an admissible width and an inadmissible one until Δχ² is
    on the cut.

    ``inside`` and ``outside`` are (FWHM, χ²) and ``chi2`` refits at one FWHM.
    It stops at an admissible width whose Δχ² is within
    :data:`~rietx.schemas.interval.PARAMETER_INTERVAL_CHI2_TOL` of the cut, so
    the range stays an inner bound.  The root is √Δχ²'s, linear in the width on
    a quadratic basin, by false position with the Illinois step (Dowell &
    Jarratt, 1971, BIT 11, 168).  Where χ² jumps across the cut, no width is on
    it, and the search ends with the jump pinned to
    :data:`~rietx.schemas.interval.PARAMETER_INTERVAL_XTOL` of the width.
    ``settled`` reads the bracket before each refit, and True ends the search.
    """
    goal = math.sqrt(1.0 - 0.5 * PARAMETER_INTERVAL_CHI2_TOL)

    def height(delta: float) -> float:
        return math.sqrt(max(delta, 0.0) / cut) - goal

    x_in, x_out = inside[0], outside[0]
    d_in = inside[1] - best
    h_in, h_out = height(d_in), height(outside[1] - best)
    side = 0
    while (d_in < (1.0 - PARAMETER_INTERVAL_CHI2_TOL) * cut
           and not math.isclose(
               x_in, x_out, rel_tol=PARAMETER_INTERVAL_XTOL,
               abs_tol=PARAMETER_INTERVAL_XTOL * FRACTION_PROFILE_FWHM_MIN)
           and not settled(x_in, x_out)):
        x = x_in - h_in * (x_out - x_in) / (h_out - h_in)
        delta = chi2(x) - best
        if delta <= cut:
            x_in, d_in, h_in = x, delta, height(delta)
            if side == 1:
                h_out *= 0.5
            side = 1
        else:
            x_out, h_out = x, height(delta)
            if side == -1:
                h_in *= 0.5
            side = -1


def default_fwhm_grid(span_deg: float) -> list[float]:
    """0, then log-spaced from the grid minimum to half the fitted span."""
    top = FRACTION_PROFILE_FWHM_MAX_SPAN * span_deg
    if top <= FRACTION_PROFILE_FWHM_MIN:
        raise ValueError(f"a fitted range of {span_deg:g}° leaves no room for a "
                         "width profile")
    return [0.0, *(float(v) for v in np.geomspace(
        FRACTION_PROFILE_FWHM_MIN, top, FRACTION_PROFILE_N_FWHM))]


def data_chi2(statistics) -> float:
    """Σ w·Δ² over the data rows — ``Statistics.chi2`` is reduced."""
    return statistics.chi2 * max(statistics.n_points - statistics.n_free_parameters, 1)


@contextmanager
def head_restored(refinement, *, writes: bool = True):
    """Put the history's HEAD back where the caller stood, however the block ends.

    A branch shares the caller's tree, and every node it commits advances the
    tree's HEAD, which a project reopens at as its working state.  Every
    pinned-refit probe runs inside this (``profile_fraction``, and
    ``parameter_interval.profile_interval``, WP-1929).

    A project is held from the first refit until HEAD is back (WP-2397).  Held
    by each refit alone, another program could take it between two, and the
    log would stay at a pinned refit.  ``writes=False`` is a block whose refits
    record nothing, which needs no hold.
    """
    if not writes:
        yield
        return
    tree = refinement.history
    head = tree.head if tree is not None else None
    claim = refinement._hold_project()
    try:
        yield
    finally:
        try:
            if tree is not None and head is not None and tree.head != head:
                tree.set_head(head)
        finally:
            if claim is not None:
                _writer.release(claim)


def _phase_index(structure, phase: int | str) -> int:
    names = [p.name for p in structure.phases]
    if isinstance(phase, str):
        if phase not in names:
            raise ValueError(f"no phase named {phase!r}; the phases are {names}")
        return names.index(phase)
    if not 0 <= phase < len(names):
        raise ValueError(f"phase index {phase} is out of range for {len(names)} "
                         "phases")
    return int(phase)


def _default_axes(refinement, index: int) -> list[str]:
    free = set(refinement._free_paths)
    axes = [f"phases.{index}.{t}" for t in WIDTH_TERMS
            if f"phases.{index}.{t}" in free]
    if not axes:
        name = refinement.structure.phases[index].name
        raise ValueError(
            f"no width term of {name!r} is free in the last fit, so there is no "
            "scale-width ridge for the fit to have wandered along; name one with "
            f"axes= (e.g. 'phases.{index}.lor_strain') to profile it anyway")
    return axes


def profile_fraction(refinement, data, phase: int | str, *,
                     axes: Sequence[str] | None = None,
                     fwhm: Sequence[float] | None = None) -> FractionProfile:
    """Pin each width axis of ``phase`` on a grid, refit warm, read W and χ².

    See :meth:`rietx.refine.Refinement.profile_fraction`, which is this.
    """
    result = refinement.result_
    if result is None:
        raise RuntimeError("run a fit before profiling a fraction")
    if result.mode != "rietveld":
        raise ValueError(f"a weight fraction needs refined scales, and a "
                         f"{result.mode!r} fit has none")
    if result.qpa is None or len(result.qpa.phases) < 2:
        raise ValueError("a fraction needs two phases: one phase is 100 % by "
                         "definition, and a result without QPA has none to profile")
    index = _phase_index(refinement.structure, phase)
    if result.qpa.phases[index].weight_fraction is None:
        from ..optimize.qpa import unmeasured_reason

        name = result.qpa.phases[index].name
        raise ValueError(f"phase {index} ({name}) has no weight fraction to "
                         f"profile: {unmeasured_reason(result.qpa, name)}")
    # the rows are the fit's moving paths, so a scale tied to a refined one is
    # here and passes: the fit moved it
    scale = f"phases.{index}.scale"
    if scale not in {p.path for p in result.parameters}:
        raise ValueError(
            f"the last fit did not refine {scale}, so there is no scale-width "
            "ridge to profile: each refit reads the fraction off that fixed "
            "scale, and the range would not test it.  Refine it and fit again (Refinement.unhold if you held "
            f"it, set_vary({scale!r}, True) if you fixed it, or a plan with a "
            "stage that frees 'phases.*.scale')")
    if axes is None:
        axes = _default_axes(refinement, index)
    else:
        axes = list(axes)
        prefix = f"phases.{index}."
        for axis in axes:
            if not axis.startswith(prefix) or axis[len(prefix):] not in WIDTH_TERMS:
                raise ValueError(f"{axis!r} is not a width term of phase {index}; "
                                 f"axes are {prefix}{{{', '.join(WIDTH_TERMS)}}}")
    # an axis the caller fixed is not scanned: the refits honour the settings
    # they copy (WP-2341, A9)
    refinement._refuse_fixed_scan(axes, "a fraction profile")
    # an axis ``set_values`` would refuse at every grid point is refused here:
    # caught per point, it left no point measured and the profile read as a
    # silent confirmation of the esd
    entries = {e.path: e for e in refinement._working_table().entries}
    for axis in axes:
        e = entries.get(axis)
        if e is not None and (e.locked or e.tie is not None):
            why = ("structurally fixed (a Stephens block owns lor_strain, or "
                   "symmetry)" if e.locked else "tied to another parameter")
            raise ValueError(f"{axis!r} is {why}, so it cannot be pinned on a "
                             "grid; profile a width term the phase owns")

    from ..schemas.results import require_two_theta_grid

    tt = require_two_theta_grid(result, "profile_fraction()")
    if not tt.size:
        raise ValueError("the last result carries no fitted 2θ grid, so there is "
                         "no range to place a width grid on")
    lo, hi = float(tt.min()), float(tt.max())
    theta_mid = 0.25 * (lo + hi)
    grid = default_fwhm_grid(hi - lo) if fwhm is None else [float(f) for f in fwhm]
    if not grid:
        raise ValueError("an empty FWHM grid measures nothing")
    if any(not (math.isfinite(f) and f >= 0.0) for f in grid):
        raise ValueError("a FWHM grid is finite and non-negative")
    grid = sorted(grid)      # ascending: each refit warm from a narrower width

    row = result.qpa.phases[index]
    stats = result.statistics
    inflation = stats.esd_inflation if stats.esd_inflation is not None else 1.0
    cut = FRACTION_PROFILE_DCHI2 * stats.chi2 * inflation ** 2
    chi2_fit = data_chi2(stats)
    # what the fit's answer stage held, which every refit holds too
    frozen = tuple(result.stages[-1].held) if result.stages else ()
    esd = {p.path: p.stderr for p in result.parameters}

    def lowest() -> float:
        return min([chi2_fit, *(p.chi2 for p in points
                                if p.weight_fraction is not None)])

    def refit(trial, axis: str, f: float) -> FractionProfilePoint:
        term = axis.rsplit(".", 1)[1]
        value = width_value(term, f, theta_mid)
        point = dict(axis=axis, value=value, fwhm=f, admissible=False)
        trial._profile_stop = ProfileStop(
            tol=FRACTION_PROFILE_STOP_ESD ** 2 * cut / FRACTION_PROFILE_DCHI2,
            ceiling=lowest() + cut)
        try:
            trial.set_values(pinned_start(trial, axis, value, esd))
            # under the settings the caller's fit ended on, stopped on χ²
            # as an interval refit is: a profile compares χ² between refits
            r = trial._run_refit(data, f"profile:{axis}", to_minimum=True)
            qpa = r.fractions()
        except _writer.ProjectInUseError:
            raise             # says nothing about this point
        except Exception as exc:  # an unmeasurable point, not a crash
            return FractionProfilePoint(**point, error=str(exc))
        w = qpa.phases[index].weight_fraction if qpa is not None else None
        return FractionProfilePoint(
            **point, weight_fraction=w, chi2=data_chi2(r.statistics),
            rwp=r.statistics.rwp,
            error=None if w is not None else "no QPA at this point: the "
            "refit left the scales unable to form fractions",
            status=(r.status if not r.stages else
                    # given up, where the stage's own status says max_iter
                    r.stages[-1].termination
                    if r.stages[-1].termination == "chi2_out_of_reach"
                    else r.stages[-1].status),
            node_id=r.node_id)

    def pinned(axis: str, parent=refinement):
        trial = parent._trial(statistics_only=True, fit_holds_only=True)
        # row by row, never by the setting (``Refinement._pin``)
        trial._pin([axis, *frozen])
        return trial

    points: list[FractionProfilePoint] = []
    #: (axis, FWHM) → a branch standing at that refit, or at the fit itself
    states: dict[tuple[str, float], object] = {}

    def fitted_fwhm(axis: str) -> float:
        return width_fwhm(axis.rsplit(".", 1)[1], entries[axis].value, theta_mid)

    def nodes(axis: str) -> list[tuple[float, float]]:
        """(FWHM, χ²) of every width measured on ``axis``, the fit's among them."""
        fitted = fitted_fwhm(axis)
        states.setdefault((axis, fitted), refinement)
        return sorted([(fitted, chi2_fit), *(
            (p.fwhm, p.chi2) for p in points
            if p.axis == axis and p.weight_fraction is not None)])

    def measure(axis: str, start: _Node, takes_over: Callable[[float, float], bool]
                ) -> Callable[[float], float]:
        """χ² at a width, refitted from ``start``, or from the last refit that
        ``takes_over(its χ², the start's)``.  Every other refit is only read."""
        def chi2(f: float) -> float:
            nonlocal start
            trial = pinned(axis, states[axis, start[0]])
            points.append(p := refit(trial, axis, float(f)))
            if p.weight_fraction is None:
                raise _Unmeasured
            states[axis, p.fwhm] = trial
            if takes_over(p.chi2, start[1]):
                start = (p.fwhm, p.chi2)
            return p.chi2
        return chi2

    def follow(axis: str, a: _Node, b: _Node, c: _Node, cut: float) -> None:
        """Refit down the dip at ``b`` to its bottom (Brent, 1973).

        It ends once the parabola through the lowest point and its neighbours
        promises no χ² under the lowest of the whole profile, to what the
        search reads χ² to, and no first admissible width.  That parabola is
        trusted only where both neighbours are within the cut of the lowest."""
        refitted = measure(axis, b, lambda new, old: new < old)
        seen = dict((a, b, c))

        def chi2(f: float) -> float:
            if f in seen:                # the bracket Brent starts by reading
                return seen[f]
            seen[f] = refitted(f)
            known = sorted(seen.items())
            k = min(range(len(known)), key=lambda i: known[i][1])
            if 0 < k < len(known) - 1:
                left, low, right = known[k - 1:k + 2]
                bottom, best = low[1] - _depth_left(left, low, right), lowest()
                if (max(left[1], right[1]) - low[1] <= cut
                        and bottom >= best - PARAMETER_INTERVAL_CHI2_TOL * cut
                        and not bottom <= best + cut < low[1]):
                    raise _AtBottom
            return seen[f]

        with suppress(_Unmeasured, _AtBottom):
            minimize_scalar(chi2, bracket=(a[0], b[0], c[0]), method="brent",
                            options={"xtol": PARAMETER_INTERVAL_CHI2_TOL})

    def ends_of(axis: str, best: float) -> list[tuple[_Node, _Node]]:
        """Every (admissible, inadmissible) pair of neighbouring widths."""
        known = nodes(axis)
        return [(a, b) if a[1] < b[1] else (b, a) for a, b in zip(known, known[1:])
                if (a[1] - best <= cut) != (b[1] - best <= cut)]

    def gain_left(axis: str, best: float, x_in: float, x_out: float) -> float:
        """How much the end between an admissible width and an inadmissible one
        could still widen the range, past what the search resolves.

        An end inside the range of the others cannot change the answer, and an
        end known to 1 % of the cut is known to 0.5 % of its distance from the
        fit, so half the range times that is what is worth a refit.  The
        fraction at the end is read off the line through the last two
        admissible widths, carried to ``x_out``.  Where that reaches farther
        than the two are apart, or there is one alone, two more readings count:
        the fraction refitted at ``x_out``, which another basin may hold, and
        what a hump of one height gains in area on the way there.
        """
        admitted = [p.weight_fraction for p in points
                    if p.weight_fraction is not None and p.chi2 - best <= cut]
        if chi2_fit - best <= cut:
            admitted.append(row.weight_fraction)
        low, high = min(admitted), max(admitted)
        known = nodes(axis)
        fraction = {p.fwhm: p.weight_fraction for p in points if p.axis == axis}
        fraction.setdefault(fitted_fwhm(axis), row.weight_fraction)
        w = fraction[x_in]
        k = [f for f, _ in known].index(x_in)
        back = k - 1 if x_out > x_in else k + 1
        step = x_out - x_in
        area = w * (1.0 - w) * step / max(x_in, FRACTION_PROFILE_FWHM_MIN)
        reached = [fraction[x_out], w + area]
        if 0 <= back < len(known) and known[back][1] - best <= cut:
            x_back = known[back][0]
            line = w + (w - fraction[x_back]) * step / (x_in - x_back)
            reached = ([line] if abs(step) <= abs(x_in - x_back)
                       else [line, *reached])
        return (max(max(reached) - high, low - min(reached))
                - 0.25 * PARAMETER_INTERVAL_CHI2_TOL * (high - low))

    def search(cut: float) -> None:
        """Follow every dip in χ² that could lower the lowest or come under the
        cut, and solve every end that could widen the range, until neither
        turns up a dip not yet followed."""
        followed: list[tuple[str, float, float]] = []   # (axis, low, high)
        solved: list[tuple[str, float, float]] = []     # the same, at ``best``
        best = math.inf

        def within(done, axis, f) -> bool:
            return any(axis == ax and lo <= f <= hi for ax, lo, hi in done)

        while True:
            count = len(points)
            for axis in axes:
                known = nodes(axis)
                for a, b, c in zip(known, known[1:], known[2:]):
                    # the fit is at its own basin's bottom where it refined the width
                    at_bottom = b[1] == chi2_fit and axis in refinement._free_paths
                    # a shallower dip is refits that stopped short of each other,
                    # on an axis the data do not see
                    dip = min(a[1], c[1]) - b[1] > PARAMETER_INTERVAL_CHI2_TOL * cut
                    # an admissible one matters only for a lower lowest
                    low = lowest()
                    level = (low + cut if b[1] > low + cut else
                             low - PARAMETER_INTERVAL_CHI2_TOL * cut)
                    if (dip and not at_bottom and not within(followed, axis, b[0])
                            and _dip_can_reach(a, b, c, level)):
                        followed.append((axis, a[0], c[0]))
                        follow(axis, a, b, c, cut)
            if (low := lowest()) < best:
                best = low
                solved.clear()
            while lowest() == best:
                ends = [(gain, axis, a, b) for axis in axes
                        for a, b in ends_of(axis, best)
                        if not (within(solved, axis, a[0])
                                and within(solved, axis, b[0]))
                        and (gain := gain_left(axis, best, a[0], b[0])) > 0.0]
                if not ends:
                    break
                # the farthest first: the range it leaves is what makes the
                # others not worth a refit
                _, axis, inside, outside = max(ends)
                solved.append((axis, *sorted((inside[0], outside[0]))))
                with suppress(_Unmeasured):
                    _solve_end(
                        measure(axis, inside, lambda new, old: new <= best + cut),
                        inside, outside, best, cut,
                        lambda x_in, x_out: gain_left(axis, best, x_in, x_out) <= 0.0)
            if len(points) == count:
                return

    with head_restored(refinement):
        for axis in axes:
            # each width starts from the last refit that finished or came under
            # the cut.  One stopped far above it can have walked anywhere:
            # cpd-1a's took S/L to 6, where one evaluation costs seconds, and
            # handed it to every wider one
            start = refinement
            for f in grid:
                trial = pinned(axis, start)
                points.append(p := refit(trial, axis, f))
                if p.weight_fraction is not None:
                    states[axis, f] = trial
                    if p.status == "converged" or p.chi2 <= lowest() + cut:
                        start = trial
        if fwhm is None:
            search(cut)
    order = {axis: k for k, axis in enumerate(axes)}
    points.sort(key=lambda p: (order[p.axis], p.fwhm))

    measured = [p for p in points if p.chi2 is not None and p.weight_fraction is not None]
    if not measured:
        # nothing measured is no evidence either way; a range of the fit alone
        # would read as a profile that confirmed the esd
        errors = sorted({p.error for p in points if p.error})
        raise RuntimeError("no grid point of the width profile could be "
                           f"measured: {'; '.join(errors) or 'no fraction at any point'}")
    best = lowest()
    for p in measured:
        p.delta_chi2 = p.chi2 - best
        p.admissible = p.delta_chi2 <= cut
    fit_admissible = chi2_fit - best <= cut
    fractions = [p.weight_fraction for p in measured if p.admissible]
    if fit_admissible:
        fractions.append(row.weight_fraction)
    sigma = row.weight_fraction_stderr
    excess = None
    if sigma:
        half = math.sqrt(FRACTION_PROFILE_DCHI2) * sigma
        excess = max(abs(w - row.weight_fraction) for w in fractions) / half

    profile = FractionProfile(
        phase=row.name, phase_index=index, axes=list(axes),
        weight_fraction=row.weight_fraction, weight_fraction_stderr=sigma,
        chi2_fit=chi2_fit, chi2_best=best, delta_chi2_cut=cut,
        fit_admissible=fit_admissible, points=points,
        range_low=min(fractions), range_high=max(fractions), excess=excess)
    profile.diagnostics = fraction_diagnostics(profile)
    return profile


def fraction_diagnostics(profile: FractionProfile) -> list[Diagnostic]:
    """``QPA_FRACTION_RANGE``: the admissible range and how far it reaches.

    An ``info`` record on every profile whose fit carries an esd, stating the
    range and ``excess``, the farthest admissible fraction in the esd's 95 %
    half-widths.  No threshold decides whether it exists, so it asserts no
    verdict (WP-2002, B12; ``docs/milestones/generality.md`` § Demotion): an
    excess under 1 is a profile that confirms the esd, and one far above it is
    a fraction the esd does not describe.  Until 1.10 this was
    ``QPA_FRACTION_UNDETERMINED``, a warning past an excess of 2.  That 2 was
    chosen, not measured: it sat between the synthetic controls (0.79 and
    under) and the one synthetic trace case (about 75).

    When ``fit_admissible`` is false the suggestion names the unmodelled-
    background reading before "quote the range" (the maintainer, 2026-11-17):
    a range computed on a fit that did not reach the lowest basin is not a
    range of the fraction.

    Silent when ``excess`` is ``None``: without an esd there is no statistic
    to state, and the range on the profile is the whole answer.
    """
    if profile.excess is None:
        return []
    widths = sorted({p.fwhm for p in profile.points if p.admissible})
    ends = (f"{widths[0]:.3g}°" if len(widths) == 1
            else f"{widths[0]:.3g}° to {widths[-1]:.3g}°") if widths else "none"
    fit = ("" if profile.fit_admissible else
           f" A pinned refit found χ² lower than the fit's by "
           f"{profile.chi2_fit - profile.chi2_best:.3g}, so the fit did not reach "
           "the lowest basin along this ridge.")
    return [Diagnostic(
        level="info", code="QPA_FRACTION_RANGE",
        where=[f"phases.{profile.phase_index}.scale", *profile.axes],
        value=profile.excess,
        message=(
            f"{profile.phase}'s weight fraction is "
            f"{100 * profile.weight_fraction:.3g} % ± "
            f"{100 * profile.weight_fraction_stderr:.2g} %. "
            f"Pinning {', '.join(profile.axes)} and refitting admits fractions "
            f"from {100 * profile.range_low:.3g} % to "
            f"{100 * profile.range_high:.3g} % within Δχ² "
            f"{profile.delta_chi2_cut:.3g} of the lowest χ² (95 %, scaled by "
            f"χ²_red and the Bérar-Lelann factor), at FWHM {ends}. The farthest "
            f"is {profile.excess:.3g} times the esd's 95 % half-width.{fit}"),
        suggestion=(
            "Quote the range and the widths that produced it beside the esd."
            if profile.fit_admissible else
            "The fit did not reach the lowest basin, so this is not a range of "
            "the fraction. Read the lower-χ² refit first as an unmodelled "
            "background or broad feature carrying intensity that this phase's "
            "scale and width took, and fix the model; quote the range and the "
            "widths that produced it only from a fit that is admissible."),
    )]
