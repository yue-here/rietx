"""An equation fitted to one parameter's trajectory across a series (WP-2106).

After a sequential refinement a user often wants a(T), or a strain against a
load, as an equation with coefficients and esds.  GSAS-II works this way: its
equation is a python-syntax string fitted to the sequential results table
after the refinement, never inside a joint residual (``docs/practice.md``
§ A parameter set by an equation the user writes).  :func:`fit_trajectory` is
that fit, over an equation written in the grammar of
:mod:`rietx.params.expression`.

**It is a fit to a trajectory, and the result says so.**  Each point's esd is
conditional on the rest of its own pattern's fit, and a chain's values depend
on the direction it walked (root CLAUDE.md § Series), so the result names the
chain it read.  A joint fit, :func:`rietx.refine_joint` with a
``ParametricEquation``, fits the same equation to the patterns themselves and
is the stronger form (``guides/equation.md``).

**The arithmetic is weighted least squares over one equation.**  Each point
enters as (value − f)/esd, the grammar gives f and its exact derivative in
each variable, and scipy's trust-region solver honours the variables' own
``min`` and ``max``.  The covariance is the package's one normal-matrix solve
(:func:`~rietx.optimize.statistics.normal_factors`), so a direction the
trajectory does not move has no esd rather than a small one.  Two esds are
reported and neither is chosen for the caller: the package's convention,
scaled by χ²/ν, and the unscaled one a caller who trusts each pattern's esd
would quote (:class:`~rietx.schemas.sequential.TrajectoryVariable`).

**A point the fit cannot use is left out, and named.**  A pattern the chain
carried nothing on from (``schemas.sequential._passed_over``, the test that
keeps it out of the chain's median): a rejected fit, which was quarantined, or
one no better than its background alone, as a blank frame is.  A point with no
finite value, and one with no positive, finite esd, which has no weight.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Literal

import numpy as np

from ._nearmiss import check_choice, did_you_mean
from .params.expression import CONSTANTS, RESERVED, Expression
from .schemas.common import Parameter
from .schemas.parametric import CoordinateTable
from .schemas.sequential import (
    SeriesResult,
    TrajectoryFit,
    TrajectorySkip,
    TrajectoryVariable,
    _passed_over,
    _rejected,
    _unservable,
)

#: the name the series axis takes in an equation when no coordinate table is passed
SERIES_AXIS_NAME = "x"


#: The two chains of a ``direction="both"`` series, the values ``chain=`` takes.
CHAINS: tuple[str, ...] = ("forward", "backward")


def fit_trajectory(series: SeriesResult, path: str, expression: str,
                   variables: Mapping[str, Parameter], *,
                   coordinates: CoordinateTable | None = None,
                   chain: Literal["forward", "backward"] | None = None,
                   ) -> TrajectoryFit:
    """Fit ``expression`` to the trajectory of ``path``, weighted by its esds.

    Parameters
    ----------
    series
        The :class:`SeriesResult` that holds the trajectory.
    path
        Any dot-path :meth:`SeriesResult.resolve_trajectory` takes,
        ``qpa.<phase>`` included, which is in percent as
        :meth:`SeriesResult.qpa_trajectory` gives it.  Not a step path
        (:attr:`SeriesResult.relative_paths`), whose values are displacements
        from where each fit began, nor an angle path
        (:attr:`SeriesResult.angle_paths`, :attr:`SeriesResult.dihedral_paths`),
        whose values wrap at a turn.
    expression
        Text in the expression grammar (``reference/expressions.md``) for the
        value of ``path`` at each pattern.  Its free names are the
        ``variables`` and the columns of ``coordinates``.
    variables
        One :class:`~rietx.schemas.common.Parameter` per variable.  Its
        ``value`` is the start, ``vary=True`` fits it (``False`` or unset holds
        it, as in a fit with no plan), and ``min``/``max`` are its bounds.
    coordinates
        The table :func:`rietx.refine_joint` takes: one row per pattern of the
        series, in the order passed.  Without it the series axis is the one
        coordinate, named ``x`` (:attr:`SeriesResult.x`, the given coordinate
        or the pattern index).
    chain
        Which trajectory is fitted under ``direction="both"``, and required
        there: the two chains' gap is path dependence the package reports and
        never resolves (:attr:`SeriesResult.direction_gaps`), so which one to
        read is the caller's.  A one-way series has the one chain it ran, and
        asking for the other raises.

    Notes
    -----
    Raises ``ValueError`` naming the cause: an unknown name in the
    expression, a variable that shadows a column or is never used, no free
    variable, fewer usable points than free variables, a pattern with no
    value for a coordinate the expression uses, an equation that is not finite
    at its start, does not change with a free variable there, or whose
    derivative stops being finite on the way.  A misspelt parameter path raises
    :meth:`SeriesResult.resolve_trajectory`'s ``KeyError``, which names the
    nearest path where there is one.  A ``qpa.<phase>`` or ``magnetic.<site>``
    that names none, and a parameter no pattern refined, raise ``ValueError``.
    A malformed expression raises
    :class:`~rietx.params.expression.ExpressionError`.
    """
    if not isinstance(series, SeriesResult):
        raise TypeError(f"fit_trajectory takes a SeriesResult, got {type(series).__name__}")
    read, which = _chain(series, chain)
    for paths, why in ((read.relative_paths, "a step from where each fit began, not "
                        "a position (SeriesResult.relative_paths); fit the coordinate "
                        "rows it drives"),
                       (read.angle_paths, "an angle, whose values wrap at a turn "
                        "(SeriesResult.angle_paths)"),
                       (read.dihedral_paths, "an angle, whose values wrap at a turn "
                        "(SeriesResult.dihedral_paths)")):
        if path in (paths or ()):
            raise ValueError(f"{path!r} is {why}")
    expr = Expression(expression)
    columns = _columns(series, read, coordinates)
    variables = dict(variables)
    _check_names(expr, variables, columns)

    traj = read.resolve_trajectory(path)
    if not traj.value:
        # a near miss is a slip in one part of the path, never another quantity
        # (a held ``biso`` was answered with ``cell.b``)
        parent, _, leaf = path.rpartition(".")
        near = [p for p in read.paths() if p.rpartition(".")[0] == parent
                or p.rpartition(".")[2] == leaf]
        hint = None if read.is_derived_path(path) else did_you_mean(path, near)
        raise ValueError(_unservable(read, path) + (f"; {hint}" if hint else ""))
    points: list[tuple[int, float, float]] = []
    skipped: list[TrajectorySkip] = []
    # a fraction's basis, per point: the phases its pattern quoted none for
    unmeasured = getattr(traj, "unmeasured", None)
    bases: set[tuple[str, ...]] = set()
    for k, (value, esd, pos, label) in enumerate(zip(
            traj.value, traj.stderr, traj.positions, traj.labels, strict=True)):
        if _passed_over(read.entries[pos]):
            # a rejected fit failed; one no better than its background did not
            why = "quarantined" if _rejected(read.entries[pos]) else "background_only"
            skipped.append(TrajectorySkip(position=pos, label=label, reason=why))
        elif not math.isfinite(value):
            skipped.append(TrajectorySkip(position=pos, label=label, reason="no_value"))
        elif esd is None or not math.isfinite(esd) or esd <= 0.0:
            skipped.append(TrajectorySkip(position=pos, label=label, reason="no_esd"))
        else:
            points.append((pos, value, esd))
            if unmeasured is not None:
                bases.add(tuple(unmeasured[k]))

    varied = [name for name, p in variables.items() if p.vary]
    if not varied:
        raise ValueError(
            "no variable is free: set vary=True on the ones to fit, as in "
            "rx.Parameter(value=..., vary=True)")
    pinned = [n for n in varied if not variables[n].min < variables[n].max]
    if pinned:
        raise ValueError(f"variable {pinned[0]!r} is free but its min and max are equal; "
                         "hold it (vary=False) or widen its bounds")
    if not points:
        raise ValueError(
            f"no point of {path!r} can be fitted: all {len(skipped)} were left out "
            f"({', '.join(sorted({s.reason for s in skipped}))})")
    if len(points) < len(varied):
        raise ValueError(
            f"{len(points)} usable point(s) of {path!r} for {len(varied)} free "
            "variable(s)" + (f", {len(skipped)} left out "
                             f"({', '.join(sorted({s.reason for s in skipped}))})"
                             if skipped else "") + "; free fewer variables")

    positions = [pos for pos, _, _ in points]
    y = np.array([v for _, v, _ in points], dtype=np.float64)
    sig = np.array([s for _, _, s in points], dtype=np.float64)
    bindings: dict[str, object] = {}
    for name in expr.names:
        if name in columns:
            bindings[name] = _column_values(name, columns[name], positions, read)
        elif not variables[name].vary:
            bindings[name] = float(variables[name].value)

    x0 = np.array([float(variables[n].value) for n in varied])
    lo = np.array([float(variables[n].min) for n in varied])
    hi = np.array([float(variables[n].max) for n in varied])

    def evaluate(theta: np.ndarray) -> tuple[dict[str, object], np.ndarray]:
        env = {**bindings, **{n: float(t) for n, t in zip(varied, theta, strict=True)}}
        return env, np.broadcast_to(np.asarray(expr.evaluate(env), dtype=np.float64),
                                    y.shape)

    def at(row: int, theta: np.ndarray) -> str:
        """Which point ``row`` is, its coordinates and the variables there."""
        entry = read.entries[positions[row]]
        coords = ", ".join(f"{n} = {bindings[n][row]:g}" for n in expr.names if n in columns)
        values = ", ".join(f"{n} = {t:g}" for n, t in zip(varied, theta, strict=True))
        return (f"at pattern {entry.index} ({entry.label!r}), "
                + (f"where {coords}, " if coords else "") + f"with {values}")

    def residual(theta: np.ndarray) -> np.ndarray:
        return (evaluate(theta)[1] - y) / sig

    def jacobian(theta: np.ndarray) -> np.ndarray:
        env, _ = evaluate(theta)
        _, partials = expr.gradient(env, varied)
        jac = np.column_stack([np.broadcast_to(d, y.shape) for d in partials]) / sig[:, None]
        # the solver would stop on numpy's own message, which names nothing
        bad = np.argwhere(~np.isfinite(jac))
        if len(bad):
            row, col = (int(i) for i in bad[0])
            raise ValueError(
                f"{expression!r} has no finite derivative in {varied[col]!r} "
                f"{at(row, theta)}; start the variables elsewhere or bound them away "
                "from there (min, max), or, where the coordinate is the cause, as in "
                "x^n at x = 0, fit against another coordinate")
        return jac

    start = residual(x0)
    if not np.all(np.isfinite(start)):
        row = int(np.flatnonzero(~np.isfinite(start))[0])
        raise ValueError(
            f"{expression!r} is not finite at its start {at(row, x0)}; choose starts "
            "that make it finite, or, where the coordinate is the cause, as in 1/x at "
            "x = 0, fit against another coordinate")

    from scipy.optimize import least_squares

    from .optimize.least_squares import XTOL
    from .optimize.statistics import (
        column_norms,
        covariance_from_factors,
        discarded_directions,
        normal_factors,
    )

    # No gradient stop: scipy compares an absolute number, so a fit in Pa stopped
    # on its start where the same fit in GPa moved 10 esds.  The other two are
    # relative, χ² by nature and the step once each variable is in units of its
    # own esd at the start, where a large offset cannot hide a small slope.
    # *(Chosen: WP-2106, 2026-12-23 — both stops at the package's XTOL, far
    # under an esd, since a step of this fit costs microseconds.)*
    norms = column_norms(jacobian(x0))
    if not np.all(norms > 0.0):
        flat = varied[int(np.flatnonzero(~(norms > 0.0))[0])]
        raise ValueError(
            f"{expression!r} does not change with {flat!r} at its start ("
            + ", ".join(f"{n} = {t:g}" for n, t in zip(varied, x0, strict=True))
            + "), so the fit has no slope to follow there; start the variables elsewhere, such as "
            f"away from 0, or hold {flat!r} (vary=False)")
    scale = 1.0 / norms

    def own(u: np.ndarray) -> np.ndarray:
        """The variables in their own units, inside their bounds."""
        return np.clip(u * scale, lo, hi)

    solution = least_squares(lambda u: residual(own(u)), np.clip(x0 / scale, lo / scale, hi / scale),
                             jac=lambda u: jacobian(own(u)) * scale,
                             bounds=(lo / scale, hi / scale), method="trf", x_scale="jac",
                             ftol=XTOL, xtol=XTOL, gtol=None)
    theta = own(np.asarray(solution.x, dtype=np.float64))
    resid = residual(theta)
    jac = jacobian(theta)
    chi2 = float(resid @ resid)
    dof = len(points) - len(varied)
    reduced = chi2 / dof if dof > 0 else None

    # A residual whose χ²/ν is exactly 1, so the factor `normal_factors`
    # applies is 1 and its K is the unscaled inverse of the equilibrated
    # normal matrix; the scaled reading is that times the fit's own χ²/ν.
    unit = np.zeros(len(points))
    unit[0] = math.sqrt(max(dof, 1))
    k, inv_d, _ = normal_factors(jac, unit, len(varied),
                                 what="trajectory fit's covariance residual")
    # A direction the pseudo-inverse discards comes back at zero variance, so
    # a variable it touches has no esd rather than a small one (WP-1535's test).
    n_gone, touched = discarded_directions(jac)
    flat = set(int(i) for i in touched)
    raw = [float(d * math.sqrt(max(k[i, i], 0.0))) if d > 0.0 and i not in flat else None
           for i, d in enumerate(inv_d)]
    factor = math.sqrt(reduced) if reduced is not None else None
    covariance = (None if reduced is None or n_gone or None in raw else
                  (covariance_from_factors(k, inv_d) * reduced).tolist())

    # no bound test is made: scipy's active set is a proximity reading, and the
    # package's test asks whether the limit carried load (WP-1434), so the
    # honest empty state is None until one is built for this fit (#1489, 5)
    fitted: dict[str, TrajectoryVariable] = {}
    for i, name in enumerate(varied):
        fitted[name] = TrajectoryVariable(
            name=name, value=float(theta[i]), vary=True,
            esd=None if raw[i] is None or factor is None else raw[i] * factor,
            esd_unscaled=raw[i], at_bound=None)
    out = [fitted.get(name) or TrajectoryVariable(
        name=name, value=float(p.value), vary=False, at_bound=None)
        for name, p in variables.items()]

    return TrajectoryFit(
        path=path, expression=expression, chain=which,
        series_direction=series.direction, variables=out, covariance=covariance,
        chi2=chi2, dof=dof, reduced_chi2=reduced, positions=positions,
        fitted=[float(v) for v in evaluate(theta)[1]], skipped=skipped,
        status=[read.entries[pos].status for pos in positions],
        basis_changes=None if unmeasured is None else len(bases) > 1,
        converged=bool(solution.status > 0), message=str(solution.message))


def _chain(series: SeriesResult, chain: str | None) -> tuple[SeriesResult, str]:
    """The chain to read and its name, refusing one the series did not run."""
    if chain is not None:
        check_choice("chain", chain, CHAINS)
    direction = series.direction
    if chain is None:
        if direction == "both":
            raise ValueError(
                "this series ran both ways: pass chain='forward' or chain='backward' "
                "(series.direction_gaps says how far apart the two are), or fit each")
        return series, direction
    if direction == "both":
        if chain == "forward":
            return series, "forward"
        if series.backward is None:
            raise ValueError("this series ran both ways but carries no backward "
                             "chain (series.backward is None)")
        return series.backward, "backward"
    if chain != direction:
        raise ValueError(
            f"this series ran {direction} only, so it has no {chain} chain; "
            "refine_sequential(direction='both') runs both")
    return series, chain


def _columns(series: SeriesResult, read: SeriesResult, coordinates: CoordinateTable | None
             ) -> dict[str, list[float | None]]:
    """Each coordinate a name can bind, as one value per pattern of the series."""
    # the series as passed: an entry or a failure per pattern, though a
    # cancelled chain records neither for the patterns it never reached
    n = max(n for s in (series, read) for n in
            (len(s.entries) + len(s.failures), *(e.index + 1 for e in s.entries)))
    if coordinates is None:
        axis: list[float | None] = [None] * max(
            [n, *(e.index + 1 for e in read.entries)])
        for e, x in zip(read.entries, read.x, strict=True):
            axis[e.index] = x
        return {SERIES_AXIS_NAME: axis}
    if not isinstance(coordinates, CoordinateTable):
        raise TypeError(f"coordinates must be an rx.CoordinateTable, got "
                        f"{type(coordinates).__name__}")
    cancelled = any(d.code == "SEQUENTIAL_CANCELLED"
                    for d in (*series.diagnostics, *read.diagnostics))
    if coordinates.n_patterns < n or (coordinates.n_patterns > n and not cancelled):
        raise ValueError(
            f"the coordinate table has {coordinates.n_patterns} rows for a series of "
            + ("at least " if cancelled else "") + f"{n} patterns: one row per pattern, "
            "in the order passed to refine_sequential")
    return dict(coordinates.columns)


def _check_names(expr: Expression, variables: dict[str, Parameter],
                 columns: dict[str, list[float | None]]) -> None:
    """Refuse a name the expression cannot bind, or a variable it cannot use."""
    for name in columns:
        if name in CONSTANTS:
            raise ValueError(
                f"coordinate {name!r} has the name of a constant of the expression "
                "grammar, which reads the number and not the column; rename it")
    for name, param in variables.items():
        if not isinstance(param, Parameter):
            raise ValueError(f"variable {name!r} is a {type(param).__name__}: declare "
                             "it as rx.Parameter(value=..., vary=True)")
        if not name.isidentifier() or name in RESERVED:
            raise ValueError(f"variable name {name!r} is not an identifier the "
                             "expression grammar can name; rename it")
        if name in columns:
            raise ValueError(
                f"variable {name!r} is also a coordinate column, so an expression "
                "naming it would be ambiguous; rename one of the two")
    for name in expr.names:
        if name not in variables and name not in columns:
            hint = did_you_mean(name, [*variables, *columns])
            raise ValueError(
                f"the expression {expr.text!r} names {name!r}, which is neither a "
                f"variable (variables=...) nor a coordinate ({', '.join(columns)})"
                + (f"; {hint}" if hint else ""))
    unused = [v for v in variables if v not in expr.names]
    if unused:
        raise ValueError(
            f"variable {unused[0]!r} is declared but the expression does not name "
            "it, so nothing would fit it; leave it out of variables=")


def _column_values(name: str, column: list[float | None], positions: list[int],
                   read: SeriesResult) -> np.ndarray:
    """One coordinate at each fitted point, refusing a point with no value."""
    out = np.empty(len(positions))
    for k, pos in enumerate(positions):
        entry = read.entries[pos]
        v = column[entry.index] if entry.index < len(column) else None
        if v is None or not math.isfinite(v):
            has = "no value" if v is None else f"the value {v}"
            raise ValueError(
                f"pattern {entry.index} ({entry.label!r}) has {has} for "
                f"coordinate {name!r}, which the expression uses; give it one")
        out[k] = float(v)
    return out
