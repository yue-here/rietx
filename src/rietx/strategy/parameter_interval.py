"""The profile interval behind :meth:`rietx.refine.Refinement.profile_interval`
and :meth:`rietx.joint.JointRefinement.profile_interval`.

A refined parameter's esd is the curvature of χ² at the converged point, and
read as an interval it is symmetric by construction.  On a bound it is no
interval at all: the estimate has no symmetric sampling distribution on the
boundary of the parameter space, and the likelihood-ratio statistic there is
the mixture ½χ²₀ + ½χ²₁ (Self & Liang, 1987, J. Am. Statist. Assoc. 82,
605).  WP-1929 kept such a row's value and marginal esd and flagged
it (``RefinedParameter.at_bound``, ``FLOOR_HIT``); this is the number a caller
who needs one asks for.

**The profile interval** (Venzon & Moolgavkar, 1988, Appl. Statist. 37, 87):
pin the parameter at v, refit everything else, and read the data's χ² there.
The interval is every v whose Δχ² from the fit stays under a threshold.  Each
pinned refit is the constrained hypothesis of Hamilton's test with one
constraint (Hamilton, 1965, Acta Cryst. 18, 502), so the threshold is a χ²₁
quantile c, scaled by the fit's χ²_red and the square of its Bérar-Lelann
factor f (Bérar & Lelann, 1991, J. Appl. Cryst. 24, 1) exactly as
``fraction_profile`` scales it and as every reported esd is.  On a quadratic
profile the two-sided interval is then the fitted value ± √c esd.

- **Interior row**: two-sided, c = χ²₁ quantile at ``level`` (3.84 at 95 %),
  one end on each side.
- **Row in a tie with bounded dependents**: a side also ends where no values
  of the rows beside it keep every dependent inside its bounds, and each refit
  starts from values that do (:mod:`.pinned_start`, WP-2018).
- **Row on its bound**: one-sided.  The bound is one end.  The other is where
  Δχ² reaches c = χ²₁ quantile at 2·``level`` − 1 (2.71 at 95 %), because
  under Self & Liang's mixture P(T > c) = ½·P(χ²₁ > c).  A row that reads
  ``at_bound`` because an inequality row holds a combination of it and other
  columns (``CONSTRAINT_ACTIVE``, WP-2018 Q4) sits on no limit of its own,
  and is profiled two-sided like an interior row (:func:`_bounded_end`).

**The ends are found by bracketing and Brent's method on the profile itself**
(Brent, 1973, *Algorithms for Minimization without Derivatives*, ch. 4;
``scipy.optimize.brentq``) rather than by Venzon & Moolgavkar's Newton
iteration on the augmented system, which needs second derivatives of the
whole model.  Each side steps outward from the fitted value by 1, 2, 4, …
esd until Δχ² passes the threshold or the step reaches the parameter's own
limit, which is reported as that side's end.  A refit on the way out starts
where the previous one finished, and a refit inside the bracket starts from
the fit.  ``max_refits`` caps each side, and a side
that runs out, or whose refit raises, has no end and says why.  A first probe
already past the threshold steps back in instead (:func:`_walk`, WP-2060),
and every refit keeps the fit's own free set: what the fit held stays held,
and nothing the fit refined is held by a refit's own support hold (WP-2018
Q8), since a profile likelihood is over one model, the fit's.

**A moment's modulus keeps its sign where the data cannot see it**
(:func:`_sign_is_unseen`, WP-2060).  The intensity goes as m², so there the
profile is even about 0, and 0 is a bound: a modulus on it gets a one-sided
interval, like any bounded row.

**A pinned value is refitted until its χ² settles.**  A stage sizes its peak
windows at compile, from where it starts, and keeps them (root CLAUDE.md,
frozen-per-stage discreteness).  Pin BT-1's Lorentzian ``x`` one esd below
the fit and ``y`` leaves its floor of 0 inside the refit, on windows sized for
``y`` = 0: Δχ² 28.3 after one refit, 16.9 after a second at the same value,
against a threshold of 30.3 (WP-1929, macOS arm64).  So a probe refits again
while χ² falls by more than :data:`PARAMETER_INTERVAL_CHI2_TOL` of the
threshold, and keeps the lowest it reached.  Since #2648 a refit compiles on
the fit's own windows (``Refinement._on_fitted_windows``) until its peaks
outgrow them.  Sized at each refit's start they made the profile a function
with steps in it, and on six simulated patterns at 10⁴ counts the ends of a
Lorentzian width landed 0.36 esd (rms) from ±1.96, against 0.06 now and 0.06
with every window at 0.1 %.  The price is a small bias where the pinned value
adds a tail the fit's windows cut: 0.01 esd on a neutron pattern's Y at its floor.

**A joint fit is profiled by the same search** (#1649).  What differs is asked
of the fit: its tables (``_scan_tables``, one per pattern), a trial and its
refit (``_trial``, ``_run_refit``), and the statistics the threshold is scaled
from (``_profiled_statistics``).  The solve minimises S = Σ_h w_h·S_h over the
patterns h, so Δχ² is S's rise, and the threshold is c·S/(N − P)·f² with f read
on Δ/σ, as a single fit reads it: f measures how the residual runs along the
pattern, and it depends on the residual's size, so read on √w_h·Δ/σ it would
move with a common factor on the weights.  Those are the two factors a joint esd
carries (``least_squares.run_multi_least_squares``), so on a quadratic profile
the ends are the value ± √c esd here too.  With e² the covariance element of
the row before its scale, Δχ² at the truth t is (v − t)²/e², whose mean over
experiments is the row's own variance over e²: for J_h the rows of pattern h
and g_h² its true variance per unit of its stated one, that is
[A⁻¹BA⁻¹]/[A⁻¹], A = Σ w_h·J_hᵀJ_h and B = Σ w_h²·g_h²·J_hᵀJ_h (White, 1982,
Econometrica 50, 1; Kent, 1982, Biometrika 69, 19).  One scale serves every row
only where w_h·g_h² is the same in every pattern.  Elsewhere the esd and the
interval are off together, and the manual's interval guide gives the measured
coverage.

**Read-only by construction**, as ``fraction_profile`` is: every refit runs on
a branch (or on a copy of the models where the caller disabled history), with
``telemetry=False``, and the history's HEAD is put back.

**The modulus beside a moment angle the stationary-angle test left out gets
its interval unasked** (WP-2060; :func:`attach_stationary_intervals`).  That
run is the package's, never the caller's, so its refits go on a copy of the
models and leave the caller's history exactly as a plain fit leaves it.  The
angle itself has no esd, and no interval until the caller asks for one with
:meth:`~rietx.refine.Refinement.profile_interval` (WP-2354), unless a flat
rotation the caller left free put it there.
"""

from __future__ import annotations

import math
import re
from collections.abc import Collection, Sequence

from .._atom_paths import SEGMENT
from .._writer import ProjectInUseError
from ..crystallography.twins import carry_constraints
from ..optimize.cancel import RefinementCancelled
from ..optimize.lm import ProfileStop
from ..schemas.interval import (
    PARAMETER_INTERVAL_BRACKET_GROWTH,
    PARAMETER_INTERVAL_CHI2_TOL,
    PARAMETER_INTERVAL_LEVEL,
    PARAMETER_INTERVAL_MAX_REFITS,
    PARAMETER_INTERVAL_STOP_TOL,
    PARAMETER_INTERVAL_XTOL,
    IntervalStop,
    ParameterInterval,
    ParameterIntervalPoint,
)
from .fraction_profile import data_chi2, head_restored
from .pinned_start import ScanTable, pinned_start, rows_of, shares_a_bound, tied_reach
from .staged import BOUND_HIT_ESD_FRAC

#: A moment's two angle DOFs (polar, azimuth): the paths whose interval walk
#: stops at half a turn (:data:`~rietx.schemas.interval.IntervalStop`'s
#: ``"period"``).  The modulus, ``dof0``, is not periodic.
_MOMENT_ANGLE = re.compile(r"\.moment\.dof[12]$")

#: A moment's modulus, with its phase and its site (WP-2060).
_MOMENT_MODULUS = re.compile(rf"^(phases\.\d+)\.atoms\.{SEGMENT}\.moment\.dof0$")


def _sign_is_unseen(table, path: str, free: Collection[str]) -> bool:
    """Whether the data cannot tell this modulus from its negative (WP-2060).

    Two cases, each an identity of the model rather than a measurement.  A
    phase with one moment block flips every moment it has when the modulus
    changes sign, and an unpolarised pattern cannot see that: the magnetic
    intensity goes as |F_M⊥|², and it adds to the nuclear intensity with no
    cross term (Halpern & Johnson, 1939, Phys. Rev. 55, 898).  And a block
    with two or three DOFs reaches −μ by turning its angles, (−μ, φ) being
    (μ, φ + π) (``canonical_dofs``), so with its angles free the sign is a
    chart, not a structure.  Elsewhere the sign is a relative orientation the
    data can measure (a one-DOF modulus on one of two sites), and the profile
    keeps both signs.
    """
    match = _MOMENT_MODULUS.match(path)
    if match is None:
        return False
    phase, base = match.group(1) + ".", path[:-len(".dof0")]
    blocks = [e.path for e in table.entries
              if e.path.startswith(phase) and e.path.endswith(".moment.dof0")]
    if len(blocks) == 1:
        return True
    angles = [e.path for e in table.entries
              if e.path.startswith(base + ".dof") and e.path != path]
    return bool(angles) and all(a in free for a in angles)


def interval_quantile(level: float, one_sided: bool) -> float:
    """The χ²₁ quantile c a profile interval's Δχ² threshold is scaled from.

    Two-sided, c is χ²₁'s ``level`` point, the Δχ² a pinned refit is tested
    at (Hamilton, 1965, Acta Cryst. 18, 502).  One-sided, for an estimate on
    the boundary of the parameter space, the statistic is ½χ²₀ + ½χ²₁ (Self &
    Liang, 1987, J. Am. Statist. Assoc. 82, 605), so P(T > c) = 1 − level
    gives c at χ²₁'s 2·level − 1 point: 2.706 at 95 %, against 3.841.
    """
    from scipy.stats import chi2

    if not 0.0 < level < 1.0:
        raise ValueError(f"a confidence level lies strictly between 0 and 1, "
                         f"not {level!r}")
    q = 2.0 * level - 1.0 if one_sided else level
    if q <= 0.0:
        raise ValueError(
            f"a one-sided interval at level {level:g} is the bound alone: the "
            "statistic puts half its mass on the bound, so a level of 0.5 or "
            "below needs no refit at all")
    if one_sided:
        # the k = 1 member of the χ̄² family the stationary-angle test cuts at
        # (WP-1929), so the two cannot disagree about Self & Liang's mixture
        from ..optimize.statistics import chi_bar_squared_quantile

        return chi_bar_squared_quantile(level, 1)
    return float(chi2.ppf(q, 1))


def _stationary_half_width(result, path: str) -> float | None:
    """The step for a moment angle the answer stage's covariance left out.

    Such an angle sits at a direction the symmetry fixes, where its column
    vanishes, so it has no esd (WP-1929).  The pattern still determines it
    through curvature, and the passing round of
    ``StageResult.moment_angle_tests`` records the distance either side at
    which χ², everything else held, rises by χ²_red·f².  That distance is the
    profile's first step.  ``None`` where the path was not left out.
    """
    stage = result.stages[-1] if result.stages else None
    for test in (getattr(stage, "moment_angle_tests", None) or []):
        if test.zeroed and path in test.half_widths:
            width = float(test.half_widths[path])
            return width if math.isfinite(width) and width > 0.0 else None
    return None


def _pinned_turn(tables: Sequence[ScanTable], path: str,
                 held: tuple[str, ...]) -> str | None:
    """Why no refit of a pinned ``path`` can run, where the pin splits a turn.

    Pinning one rotation DOF of a body whose turn is free in all three
    directions leaves two, the shape every stage refuses at its start
    (``RIGID_BODY_PARTIAL_TURN``, the maintainer's answer (c) on #801).  That
    refusal's text is written for a caller choosing a free set, and its
    remedies (free all, hold all, tie to one axis) undo the pin the profile
    is made of, so a profile point carries this line instead (WP-2114).
    ``held`` is what every refit holds besides the pin.  ``None`` where the
    pin leaves every turn whole.
    """
    fixed = {path, *held}
    # a body every pattern shares is one line, whatever number of tables hold it
    split = list(dict.fromkeys(
        f"rigid body {name!r} free to turn in {free} of its {k} directions"
        for t in tables
        for name, free, k in t.table.free_turn_directions(
            without=[p for p in t.table.free_paths if t.name(p) in fixed]).values()
        if free not in (0, 1, k)))
    if not split:
        return None
    return (f"RIGID_BODY_PARTIAL_TURN: pinning {path} leaves "
            f"{' and '.join(split)}, which every refit refuses, so this "
            "direction has no profile interval")


class _SideStopped(Exception):
    """One side of the interval stopped without an end, and why."""

    def __init__(self, stop: IntervalStop):
        super().__init__(stop)
        self.stop = stop


def _refined_row(refinement, result, path: str):
    """The last fit's row for ``path``, refusing a path that was not free in it.

    The reason is the one :attr:`ParameterRow.held_because` gives, so a tied
    row names its sources the way ``set_values`` does.
    """
    row = next((p for p in result.parameters if p.path == path), None)
    if row is not None and row.vary:
        return row
    rows = refinement.parameters()
    current = next((r for r in rows if r.path == path), None)
    if current is None:
        from ..refine import _path_hint  # lazy: refine imports strategy
        hint = _path_hint(path, [r.path for r in rows])
        raise ValueError(f"unknown parameter path {path!r}" + (f"; {hint}" if hint else ""))
    why = current.held_because
    if why:
        raise ValueError(f"{path!r} cannot be pinned and profiled on its own "
                         f"({why})")
    raise ValueError(f"{path!r} was not free in the last fit, so the fit is no "
                     "minimum along it to profile from; free it and fit again")


def _named_here(refinement, result, path: str) -> tuple[str | None, list[str]]:
    """``path`` and the rows the answer stage held, as the refits name them.

    The result's rows keep the site DOF numbering the fit started with, and a
    refit's table is numbered from where the fit ended.  On a site that landed
    on a mirror the result's ``dof.1`` is y and the refit's is z (WP-2418).
    ``None`` for a direction the site no longer has on its own.  A held row is
    carried as a hold, so one the position couples with a free direction stays
    held in every refit.  A step returned to in the history has no stage record;
    what its fit held is on the answer drawn for it, under the refits' names.
    """
    moves = refinement._numbering_since_fit()
    if result.stages is None:
        held = list((refinement._answer or {}).get("held", ()))
    else:
        held = list(result.stages[-1].held) if result.stages else []
        held = carry_constraints(moves, holds=held)[0]
    return moves[path].path if path in moves else path, held


def _bounded_end(result, row, lo: float, hi: float) -> tuple[int, float] | None:
    """The side a flagged row's bound is on (−1 lower, +1 upper), and its end.

    Read off the finding that flagged the row, because the limit the stage
    solved against need not be the entry's declared one: a
    strain or size cap and a tie window are frozen onto the stage's table and
    never reach ``Entry.lo``/``hi``.  ``FLOOR_HIT`` is a lower limit, and a
    ``BOUND_HIT``'s value is the residual cosine, positive on a lower limit
    and negative on an upper one.  Its sign is the finding's own limit beside
    an inequality row too, since the row's share of the gradient is taken out
    of it (``LSQOutcome.residual_cosine``, issue #2507).  The end is the declared limit where the row
    sits on it, and the row's own value where the limit was the stage's.

    With no signed finding, the declared limit the row sits on is its side
    (a scale on its floor whose ``FLOOR_HIT`` ``PHASE_UNCONSTRAINED`` took in,
    WP-2018 Q3), and an unsigned ``BOUND_HIT`` takes the nearer limit.
    ``None`` is a row flagged by an inequality row alone (``CONSTRAINT_ACTIVE``,
    WP-2018 Q4): the row holds a combination of columns, none on a limit of
    its own, and the result records no side for it.  Pinning a width the
    Γ_G² row holds and refitting the others moves either way (C14's
    touching-truth LaB₆: one esd below U's value, Δχ² 0.95 against a cut of
    5.7; W's 0.29), so neither end is the value, and the nearer declared
    limit (±32400 for U) says nothing about which side the row is on.
    """
    side = None
    named = False
    for d in result.diagnostics:
        if row.path not in (d.where or ()):
            continue
        if d.code == "FLOOR_HIT":
            side = -1
        elif d.code == "BOUND_HIT":
            named = True
            if d.value:
                side = -1 if d.value > 0.0 else 1
        if side is not None:
            break
    tol = BOUND_HIT_ESD_FRAC * row.stderr if row.stderr is not None else 0.0
    on = [s for s, limit in ((-1, lo), (1, hi))
          if math.isfinite(limit) and abs(row.value - limit) <= tol]
    if side is None and on:
        side = on[0]
    elif side is None and named:        # an unsigned finding: the nearer limit
        side = 1 if hi - row.value < row.value - lo else -1
    elif side is None:
        return None
    declared = lo if side < 0 else hi
    on_it = (math.isfinite(declared)
             and abs(row.value - declared) <= tol)
    return side, (declared if on_it else row.value)


def _walk(refinement, data, path: str, start: float, sign: int, limit: float,
          step: float, cut: float, chi2_fit: float, budget: int,
          points: list[ParameterIntervalPoint], *, record: bool = True,
          cancel=None, limit_stop: IntervalStop = "bound",
          frozen: tuple[str, ...] = (), split_turn: str | None = None,
          displacement: bool = False,
          esd: dict[str, float | None] | None = None
          ) -> tuple[float | None, IntervalStop]:
    """One side: bracket the root by doubling steps, then solve it with Brent.

    ``record`` is :meth:`~rietx.refine.Refinement._trial`'s: ``False`` refits
    on a copy of the models, so the caller's history gains no node.
    ``cancel`` reaches every refit, and a cancelled one raises
    :class:`~rietx.optimize.cancel.RefinementCancelled` out of the walk
    rather than ending the side as an error.  ``limit_stop`` is what reaching
    ``limit`` means: ``"bound"``, the parameter's own limit and so the end, or
    ``"period"``, half a turn of a moment angle and so no end.  ``frozen`` is
    what the fit's answer stage held, kept fixed in every refit.
    ``split_turn`` is :func:`_pinned_turn`'s line, recorded in place of the
    stage's refusal when a refit is refused for the turn the pin splits.
    ``displacement`` says that ``path`` is a step from the stored coordinate
    (a site DOF or a rigid-body increment), which every table build rederives
    to zero.  A probe then writes the difference from where the trial stands:
    writing the value itself adds the fit's own step, and each earlier
    probe's, to the coordinate again (WP-2418).
    ``esd``, the fit's esd per path, is given where ``path`` shares a tie with a
    bounded dependent: a refit then starts with the rows beside it moved too,
    where the bound needs that (:func:`~.pinned_start.pinned_start`).

    **A first probe already past the threshold steps back in** (WP-2060).
    The step is the esd, and an esd measures the curvature at the fit, which
    can be orders too small: a moment's modulus at m = 0 has a dead column,
    since the intensity goes as m², so its esd read 1.5e4 μ_B against an end
    near 0.06.  Brent's tolerance is a thousandth of the step, so it returned
    the fit itself as the end, a zero-width interval.  So each probe past the
    threshold is replaced by one at the distance a quadratic through it puts
    the end, divided by the growth factor, until a probe lands inside.  On a
    quadratic profile that probe lands at half the end's distance.  On the
    quartic one of a dead column it lands further in, so the end is then
    solved in the logarithm of the distance, where any power law is a
    straight line and the tolerance is relative.  The bracket's inner end is
    then a measured probe and never the fit, so the end lies strictly away
    from the value.  A probe nearer the fit whose Δχ² did not fall is a
    profile that does not return to the fit's χ² at its value, and the side
    stops on ``"error"`` with that probe saying so.
    """
    from scipy.optimize import brentq

    if start == limit:
        return limit, "bound"            # already on this side's limit
    def fresh():
        # The fit's own free set, along the whole path.  Each refit is a
        # stage, and a stage re-decides WP-1301's hold from the values it
        # starts at: a weak phase's scale pinned above the support threshold
        # would free the cell the fit held, and the profile would then measure
        # a different model from the fit it is quoted for (#1075).  Nor does
        # a refit hold more (WP-2018 Q8): a lower pinned scale hid a phase the
        # fit saw, its stage held the cell and widths, and the upper end
        # landed 0.45 esd early on the step that hold made.  So no refit
        # takes a support hold of its own or collapses one at its answer
        # (``Refinement._fit_holds_only``).  Each refit returns its
        # statistics alone, since χ², the status and the node are all a
        # point reads (WP-2354, C1a).
        t = refinement._trial(record=record, statistics_only=True,
                              fit_holds_only=True, on_fit_windows=True)
        # Pinned row by row (``Refinement._pin``), never by the setting,
        # which a moment's modulus shares with its angles and one turn
        # direction of a rigid body with the other two (WP-2341, A9).
        t._pin([path, *frozen])
        t._profile_stop = ProfileStop(tol=PARAMETER_INTERVAL_STOP_TOL * cut)
        return t

    trial = fresh()
    at = start                          # where the trial's own value stands
    measured = {start: 0.0}             # the fit itself, by definition
    settled = PARAMETER_INTERVAL_CHI2_TOL * cut
    spent = 0

    def delta(v: float, restart: bool = False) -> float:
        nonlocal spent, trial, at
        if v in measured:
            return measured[v]
        if spent >= budget:
            raise _SideStopped("refits")
        if restart:
            # start the refit from the fit rather than from the previous
            # probe, which past the threshold can be a state no refit finds
            # its way back from.  A new trial and never a set_values of the
            # fitted rows: a coordinate DOF is a displacement rederived to
            # zero on every build, so writing its fitted value back would
            # leave the atom where the last probe moved it.
            trial, at = fresh(), start
        try:
            to = v - at if displacement else v
            trial.set_values({path: to} if esd is None
                             else pinned_start(trial, path, to, esd))
            at = v
        except ProjectInUseError:
            raise                     # says nothing about this value
        except Exception as exc:  # a value the model refuses ends the side too
            points.append(ParameterIntervalPoint(value=v, runs=0, error=str(exc)))
            raise _SideStopped("error") from exc
        best, last, runs, error = None, None, 0, None
        # refit until χ² stops falling: a refit ends on the peak windows its
        # start compiled (the module docstring has the measurement).  Each
        # repeat lowers χ² by more than ``settled`` or is the last, so the
        # loop ends of itself, and ``budget`` caps what it costs.
        unsettled = False
        while True:
            if spent >= budget:
                unsettled = True
                break
            spent += 1
            runs += 1
            try:
                # under the settings the caller's fit ended on, but stopped
                # on χ² itself rather than the shift test (WP-2317, WP-2017):
                # the settle test reads χ² to a hundredth of the threshold,
                # finer than a stop at a tenth of each esd promises
                r = trial._run_refit(data, f"interval:{path}",
                                     to_minimum=True, cancel=cancel)
            except (RefinementCancelled, ProjectInUseError):
                raise                 # the caller's stop, not this point's
            except Exception as exc:  # an unmeasurable point ends the side
                error = str(exc)
                if split_turn is not None and error.startswith(
                        "RIGID_BODY_PARTIAL_TURN:"):
                    error = split_turn
                break
            chi2 = data_chi2(r.statistics)
            if best is None or chi2 < best[0]:
                best = (chi2, r)
            if last is not None and last - chi2 <= settled:
                break
            last = chi2
        if best is None:
            points.append(ParameterIntervalPoint(value=v, runs=runs, error=error))
            raise _SideStopped("error")
        chi2, r = best
        points.append(ParameterIntervalPoint(
            value=v, runs=runs, chi2=chi2, delta_chi2=chi2 - chi2_fit,
            status=r.stages[-1].status if r.stages else r.status,
            error=error, node_id=r.node_id))
        if error is not None:
            raise _SideStopped("error")
        if unsettled:
            # χ² was still falling, so this is no measurement of the profile,
            # and an end read off it would depend on the budget
            raise _SideStopped("refits")
        measured[v] = chi2 - chi2_fit
        return measured[v]

    try:
        inner, k = start, 0
        while True:
            v = start + sign * PARAMETER_INTERVAL_BRACKET_GROWTH ** k * step
            reached = v <= limit if sign < 0 else v >= limit
            if reached:
                v = limit
            if delta(v) >= cut:
                break
            if reached:
                return (limit, "bound") if limit_stop == "bound" else (None, limit_stop)
            inner, k = v, k + 1
        if inner == start:
            # the first probe passed the threshold: step back in until one
            # does not, then solve in log distance (the docstring has why)
            outer = v
            while True:
                distance = (abs(outer - start) * math.sqrt(cut / measured[outer])
                            / PARAMETER_INTERVAL_BRACKET_GROWTH)
                v = start + sign * distance
                if v == start:
                    raise _SideStopped("error")   # no distance left to probe
                if delta(v, restart=True) < cut:
                    break
                if measured[v] > measured[outer] - settled:
                    # nearer the fit and no lower: the refits do not come back
                    # to the fit's χ² near its value, so there is no end to find
                    points[-1] = points[-1].model_copy(update={"error": (
                        f"the refits do not return to the fit's chi2 near its "
                        f"value: {measured[v]:.4g} above it at {abs(v - start):.3g} "
                        f"from the value, {measured[outer]:.4g} at "
                        f"{abs(outer - start):.3g}")})
                    raise _SideStopped("error")
                outer = v
            floor = PARAMETER_INTERVAL_CHI2_TOL * cut
            # the bracket's two ends are probes already measured, so they map
            # back to those values exactly rather than through exp(log(·))
            ends = {math.log(distance): v, math.log(abs(outer - start)): outer}

            def value_at(x: float) -> float:
                return ends.get(x, start + sign * math.exp(x))

            def log_excess(x: float) -> float:
                return math.log(max(delta(value_at(x), restart=True), floor) / cut)

            root = value_at(brentq(log_excess, *ends, xtol=PARAMETER_INTERVAL_XTOL))
            delta(root)
            return root, "threshold"
        a, b = sorted((inner, v))
        # every refit inside the bracket starts from the fit, as the step back
        # in does.  Started from the last probe, it starts past the threshold,
        # and from three half-widths out on the two-site Pnma fixture every
        # refit nearer in then stayed in a basin 0.5 half-widths short
        # (WP-2017 group O).
        root = float(brentq(lambda x: delta(x, restart=True) - cut, a, b,
                            xtol=PARAMETER_INTERVAL_XTOL * step))
        # brentq returns a point it evaluated, so this is a lookup: the end is
        # always one of ``points``, and its Δχ² can be read there
        delta(root)
        return root, "threshold"
    except _SideStopped as stopped:
        return None, stopped.stop


def profile_interval(refinement, data, path: str, *,
                     level: float = PARAMETER_INTERVAL_LEVEL,
                     max_refits: int = PARAMETER_INTERVAL_MAX_REFITS,
                     record: bool = True, cancel=None) -> ParameterInterval:
    """Pin ``path`` outward from the fit on each open side, refit, solve for the ends.

    See :meth:`rietx.refine.Refinement.profile_interval` and
    :meth:`rietx.joint.JointRefinement.profile_interval`, which are this.
    ``record=False`` is :func:`attach_stationary_intervals`' and a joint fit's,
    which keeps no history (:func:`_walk` says what it does).
    """
    result = refinement.result_
    if result is None:
        raise RuntimeError("run a fit before profiling a parameter")
    if isinstance(max_refits, bool) or not isinstance(max_refits, int) or max_refits < 1:
        raise ValueError(f"max_refits is a whole number of refits per side, at "
                         f"least 1, not {max_refits!r}")
    # a row the caller fixed is not scanned: the refits honour the settings
    # they copy, and the profile would describe a model the caller ruled out
    here, held = _named_here(refinement, result, path)
    refinement._refuse_fixed_scan([here or path], "a profile interval")
    row = _refined_row(refinement, result, path)
    if here is None:
        raise ValueError(
            f"{path!r} has no interval: the fit moved its site onto a special "
            "position, which fixes that direction or couples it with another; "
            "parameters() lists the directions the site has now")
    step = row.stderr
    if step is None or not (math.isfinite(step) and step > 0.0):
        # a moment angle the stationary test left out of the covariance has
        # no esd and is still determined, by curvature: its record carries
        # the scale to step in (WP-1929)
        step = _stationary_half_width(result, path)
    if step is None:
        raise ValueError(
            f"{path!r} has no esd from the last fit, so there is no scale to step "
            "the profile in: the residual does not move along it, and a "
            "direction the data does not see has no interval")
    tables = refinement._scan_tables()
    placed = rows_of(tables, here)
    if not placed:
        raise ValueError(f"{path!r} was in the last fit and is not in the model "
                         "now; fit again before profiling it")
    # a row several patterns share stops at the nearest of their limits
    lo = max(float(e.lo) / t.unit(e.path) for t, e in placed)
    hi = min(float(e.hi) / t.unit(e.path) for t, e in placed)
    # A moment angle repeats every 2π, so half a turn either side covers every
    # direction it can point in.  A side still under the threshold there has
    # no end, and walking on only doubles out to absurd angles (measured: a
    # moment the data no longer saw walked to ±1e12 rad, 120 refits an angle).
    half_turn: set[int] = set()
    if _MOMENT_ANGLE.search(path):
        if row.value - math.pi > lo:
            lo = row.value - math.pi
            half_turn.add(-1)
        if row.value + math.pi < hi:
            hi = row.value + math.pi
            half_turn.add(1)

    # A modulus whose sign the data cannot see keeps its sign (WP-2060).  The
    # profile is then even about 0, so it never crosses it: 0 is the bound
    # on the side toward it.  A modulus within a hundredth of an esd of 0 sits
    # on that bound, the test ``at_bound`` applies to a declared limit
    # (``BOUND_HIT_ESD_FRAC``), and its interval is one-sided like any bounded
    # row's: Self & Liang's mixture holds in m² ≥ 0, where the intensity is
    # linear, and a likelihood ratio does not depend on the parameterisation.
    # On a floor, the open side is m > 0, the principal chart's
    # (``canonical_dofs``).
    on_floor = False
    refined = {p.path for p in result.parameters if p.vary}
    first, entry = placed[0]
    if row.at_bound is not True and _sign_is_unseen(
            first.table, entry.path,
            {e.path for e in first.table.entries if first.name(e.path) in refined}):
        on_floor = abs(row.value) <= BOUND_HIT_ESD_FRAC * row.stderr
        if on_floor or row.value > 0.0:
            lo = max(lo, 0.0)
        else:
            hi = min(hi, 0.0)

    # a row an inequality row alone holds has no end of its own: two-sided
    bounded = (_bounded_end(result, row, lo, hi) if row.at_bound is True
               else None)
    one_sided = bounded is not None or on_floor
    quantile = interval_quantile(level, one_sided)
    stats = refinement._profiled_statistics()
    inflation = stats.esd_inflation if stats.esd_inflation is not None else 1.0
    cut = quantile * stats.chi2 * inflation ** 2
    chi2_fit = data_chi2(stats)

    points: list[ParameterIntervalPoint] = []
    ends: dict[int, tuple[float | None, IntervalStop]] = {}
    if on_floor:
        ends[-1] = (0.0, "bound")
    elif bounded is not None:
        side, end = bounded
        ends[side] = (end, "bound")
    # what the fit's answer stage held, kept held by every refit
    frozen = tuple(p for p in held if p != here)
    split_turn = _pinned_turn(tables, here, frozen)
    # the limit its ties leave the row, where that is nearer than its own.  The
    # solver stops a tied row a rounding inside its bound, so the fit can stand
    # that much past the limit read here, and is then on it
    limits = {-1: lo, 1: hi}
    shares = shares_a_bound(tables, here)
    for sign in (-1, 1):
        if sign in ends or not shares:
            continue
        move = max(sign * tied_reach(tables, here, sign, unit=step, held=frozen), 0.0)
        if move < sign * (limits[sign] - row.value):
            limits[sign] = row.value + sign * move
            half_turn.discard(sign)
    with head_restored(refinement, writes=record):
        for sign, limit in limits.items():
            if sign in ends:
                continue
            ends[sign] = _walk(refinement, data, here, row.value, sign, limit,
                               step, cut, chi2_fit, max_refits, points,
                               record=record, cancel=cancel,
                               limit_stop="period" if sign in half_turn else "bound",
                               frozen=frozen, split_turn=split_turn,
                               displacement=refinement._restarts_at_zero(here),
                               esd=({p.path: p.stderr for p in result.parameters}
                                    if shares else None))

    lowest = min([chi2_fit, *(p.chi2 for p in points if p.chi2 is not None)])
    (lower, lower_stop), (upper, upper_stop) = ends[-1], ends[1]
    return ParameterInterval(
        path=path, value=row.value, stderr=row.stderr, at_bound=row.at_bound,
        level=level, one_sided=one_sided, quantile=quantile,
        delta_chi2_cut=cut, lower=lower, upper=upper,
        lower_stop=lower_stop, upper_stop=upper_stop,
        chi2_fit=chi2_fit, chi2_lowest=lowest,
        fit_is_minimum=chi2_fit - lowest <= PARAMETER_INTERVAL_CHI2_TOL * cut,
        points=points, n_refits=sum(p.runs for p in points))


def attach_stationary_intervals(refinement, data, *, cancel=None,
                                profile: bool = True) -> None:
    """The modulus of each site with an angle the answer stage left out, its
    interval onto its row.

    The stationary-angle test (WP-1929) leaves an angle at a direction the
    symmetry fixes out of the answer stage's covariance.  The modulus's esd is
    then read with the angle columns out, so it holds only if the angles sit
    on the direction (WP-2060, ruled by Mike on #1075, 2026-11-04 and
    2026-11-05): a weak modulus beside them covered 0.82 at a nominal 0.95,
    and its profile 0.93-0.98.  The row keeps that esd (``stderr``), and the
    interval rides beside it.  A site whose modulus is unsupported (``MOMENT_UNSUPPORTED``)
    is one of these sites, and its profile keeps m ≥ 0 where the sign is
    unseen.  **A profile that found the data χ² a full cut or more below the
    fit is withheld** (:func:`~rietx.report.magnetic.modulus_profile_withheld`):
    the fit did not reach its minimum, so neither that interval nor the esd is
    the modulus's uncertainty, and the row keeps ``interval`` ``None`` while
    the finding gives the lowest point and says to refit.  A smaller drop is
    quoted, with the drop named.  These guards are the magnetic path's and
    never :func:`profile_interval`'s, which every fit shares.

    **An angle at such a direction is not profiled here** (WP-2354, ruled by
    Mike on #1075, 2026-12-10).  Its row reads no esd and no interval, a blank
    and not a wrong number, and the finding names :func:`profile_interval` as
    the call that computes one.  An angle that stopped on a flat rotation the
    caller left free is at no such direction, and keeps its automatic interval
    under his ruling on #1576
    (:func:`~rietx.report.magnetic.conditional_angles`), from its half-width.

    **A modulus on a mixed-occupancy position gets no profile of its own**
    (issue #1692, the #1725 build, card 2): it is not separately determined,
    so the position's profile interval on |Σ occ·m| goes on its row instead
    (:func:`~rietx.strategy.cosited_support.attach_position_intervals`, run
    first, on every position D2 flags, a stationary angle or an unsupported
    position).  An angle of such a position follows the rule above.

    The ``MOMENT_ANGLE_STATIONARY`` finding is then rebuilt from the rows in
    place, so it quotes the intervals.

    The refits are the package's own, so they run on a copy of the models
    (``record=False``): the caller's history gains no node and its HEAD does
    not move.  Only a fit whose test passed pays.  Measured on the two-site
    Pnma fixtures (``tests/test_stationary_moment_angle.py``, macOS arm64), a
    modulus costs 2.5-11.8 s on fits of 0.2-1.2 s (#1075, after WP-2068).
    ``cancel`` is the fit's token: a stop ends the run between refits, and a row it had
    not finished keeps ``None``.

    ``profile=False`` is a series fitted with ``moment_intervals=False``
    (#1075): no profile runs, every row keeps ``None``, and the finding is still
    rebuilt, since the one built with the result knows neither why no interval
    is there nor that two moduli share a position.
    """
    from ..report.magnetic import (
        conditional_angles,
        flagged_moduli,
        modulus_profile_withheld,
        moment_angle_stationary_diagnostics,
    )
    from .cosited_support import attach_position_intervals

    positions = attach_position_intervals(refinement, data, cancel=cancel,
                                          profile=profile)
    result = refinement.result_
    stage = result.stages[-1] if result is not None and result.stages else None
    tests = getattr(stage, "moment_angle_tests", None) or []
    passed = next((t for t in tests if t.zeroed), None)
    if passed is None:
        return
    rows = {r.path: r for r in result.parameters}
    # each flagged site's modulus, which steps from its esd, after the angles
    # a free flat rotation stopped, where one has a half-width to step from
    # (none means no curvature either, ``_half_widths``).  A co-sited modulus
    # already carries its position's interval
    cosited = {p for c in positions.values() for p in c.paths}
    moduli = [m for m in flagged_moduli(passed.paths)
              if m in rows and rows[m].vary and m not in cosited]
    paths = [p for p in conditional_angles(passed) if p in passed.half_widths] + moduli
    withheld = {}
    for path in paths if profile else ():
        row = rows.get(path)
        if row is None:
            continue
        try:
            interval = profile_interval(refinement, data, path,
                                        record=False, cancel=cancel)
        except RefinementCancelled:
            break
        except ValueError:
            # a precondition :func:`profile_interval` refuses (a row no longer
            # free, no step to walk in): the fit already returned its answer,
            # so this row keeps ``None`` and the finding says none was
            # computed, rather than the finished fit raising
            continue
        if path in moduli and modulus_profile_withheld(interval):
            withheld[path] = interval
        else:
            row.interval = interval
    (rebuilt,) = moment_angle_stationary_diagnostics(stage, result.parameters,
                                                     withheld=withheld,
                                                     positions=positions,
                                                     structure=refinement.fitted_structure,
                                                     declined=not profile)
    diagnostics = list(result.diagnostics)
    # the finding is MOMENT_ANGLE_FLAT_ROTATION where the round's own
    # flat-rotation guard fired (#1576 Q6), and either way one per stage
    at = next((i for i, d in enumerate(diagnostics)
               if d.code in ("MOMENT_ANGLE_STATIONARY",
                             "MOMENT_ANGLE_FLAT_ROTATION")), None)
    if at is None:
        diagnostics.append(rebuilt)
    else:
        diagnostics[at] = rebuilt
    result.diagnostics = diagnostics
