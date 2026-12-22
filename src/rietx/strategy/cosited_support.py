"""The support verdict and the profile interval of a mixed-occupancy position (issue #1692).

Where magnetic atoms share one position the powder measures only their moment
per position, |M| = |Σ occ_j·c_j| (``report.magnetic.cosited_moments``), and
the review of #1725 (2026-12-09, ruled 2026-12-10) found its
linearised esd the wrong instrument for the support verdict: at a true moment
of zero the ratio |M|/esd passed 3 on 2.5-7 % of synthetic fits, and on 197 of
200 fits that stopped in a flat valley.  So the verdict is read on a
likelihood ratio instead, measured by refits rather than by curvature.

**The zero-moment refit** (:func:`attach_position_support`, card 1).  After
the fit, on a fresh copy of the fitted model (``Refinement._trial``, never a
residual closure kept from the solve: a closure reused across solves stopped
matching the answer it was captured from on 21 of 4 800 fits), the group's
second atom is tied to the first so that Σ occ·c = 0 exactly
(c₂ = −(occ₁/occ₂)·c₁: its modulus scaled by −occ₁/occ₂, its angles equal),
and everything else the fit freed is refitted from two starts, the first
atom's fitted moment and half of it, each refitted until its χ² stops falling
as a profile point is (:data:`~rietx.schemas.interval.PARAMETER_INTERVAL_SETTLE_RUNS`).
Δχ²(0) is the lowest data χ² reached less the fit's own, in units of the
fit's χ²_red·f² (the scale every esd and profile cut is read in), and the
verdict is :func:`~rietx.report.magnetic.position_supported`.  A refit that
lands a full profile cut below the fit says the fit stopped above its minimum
(D2 condition 2): the verdict is withheld with a pointer, and nothing here
re-minimises (card 5).  Every co-sited position is refitted, zeroed or not
(card 4).  A modulus tied to the other as a multiple of it, the usual model of
a mixed site, goes to zero with it (:func:`_tied_source`).
Only a group of two atoms with held occupancies can be pinned; any other says
so on its rows and is not tested.

**The position's profile interval** (:func:`attach_position_intervals`, card
2).  Where D2 flags the position (an angle of the group left out at a
symmetry-fixed direction, or the position not supported, D2 condition 1), a
profile interval on |M| goes on each co-sited modulus row's
``RefinedParameter.interval`` in place of D2's profiles on the moduli, which
are not separately determined.  |M| is pinned through named variables: the
position moment's length and direction and the first atom's moment are
variables, and the second atom's moment DOFs are formulas of them
(``Refinement.tie(expression=...)``).  Each probe is two fresh refits from the
fit (the landing direction and the frame axis nearest it), the lower kept, so
the profile is a function of |M| alone and not of the path the walk took.
The ends are bracketed by doubling steps from the fit and solved with Brent's
method, as :func:`~rietx.strategy.parameter_interval.profile_interval`'s are;
the lower end is 0, a bound, where the zero-moment refit sits under the cut.
D2 condition 2 withholds the interval, never the verdict.

The refits are the package's own: every one runs on a copy (``record=False``),
so the caller's history gains no node.  Source: the likelihood-ratio test of a
constraint (Hamilton, 1965, Acta Cryst. 18, 502) and the profile interval
(Venzon & Moolgavkar, 1988, Appl. Statist. 37, 87); on the boundary |M| = 0
its null is a χ̄² mixture (Self & Liang, 1987, J. Am. Statist. Assoc. 82, 605),
which is why the cut is not called an exact 3σ point
(:data:`~rietx.report.schemas.COSITED_SUPPORT_DELTA_CHI2`).
"""

from __future__ import annotations

import dataclasses

import numpy as np

from ..optimize.cancel import RefinementCancelled
from ..schemas.interval import (
    PARAMETER_INTERVAL_BRACKET_GROWTH,
    PARAMETER_INTERVAL_CHI2_TOL,
    PARAMETER_INTERVAL_LEVEL,
    PARAMETER_INTERVAL_MAX_REFITS,
    PARAMETER_INTERVAL_SETTLE_RUNS,
    PARAMETER_INTERVAL_XTOL,
    ParameterInterval,
    ParameterIntervalPoint,
)
from .fraction_profile import data_chi2
from .staged import Stage

#: The names the position profile's variables take in its private trials.
#: Never seen by a caller: they live on copies of the model only.
_V, _T, _P = "rxPosM", "rxPosTheta", "rxPosPhi"
_U = "rxPosU"


@dataclasses.dataclass(frozen=True)
class _Group:
    phase: int
    atoms: tuple[int, ...]
    n: int
    dof0: tuple[str, ...]


def _groups(model) -> list[_Group]:
    out = []
    for ip, cp in enumerate(model.phases if model is not None else ()):
        msites = getattr(cp, "magnetic", None)
        for group in getattr(msites, "cosited", ()) if msites is not None else ():
            n = msites.n_dofs(group[0])
            if n:
                out.append(_Group(ip, tuple(group), n, tuple(
                    f"phases.{ip}.atoms.{j}.moment.dof0" for j in group)))
    return out


def _site(g: _Group, k: int) -> str:
    return f"phases.{g.phase}.atoms.{g.atoms[k]}"


def _scale(result) -> float:
    stats = result.statistics
    inflation = stats.esd_inflation if stats.esd_inflation is not None else 1.0
    return stats.chi2 * inflation ** 2


def _cut_quantile() -> float:
    from .parameter_interval import interval_quantile

    return interval_quantile(PARAMETER_INTERVAL_LEVEL, False)


def _multiple(ties, of: str, path: str) -> float | None:
    """c where ``path``'s own tie is exactly c × ``of``, else ``None``."""
    spec = ties.get(path)
    if (spec is None or spec.expression is not None or spec.const
            or len(spec.terms) != 1 or spec.terms[0][0] != of):
        return None
    return float(spec.terms[0][1])


def _tied_source(refinement, g: _Group, free: set[str], moving: set[str],
                 values) -> str | None:
    """The pair's one refined modulus, where the other is a multiple of it.

    The usual model of a mixed site.  With the two directions held, or refined
    as one, the position's moment is that modulus times a constant, so it is
    zero exactly where the modulus is: holding the modulus at zero is the
    zero-moment refit, with the fitted model's own tie kept.  ``None`` for any
    other pair, and where another row follows either modulus, since holding it
    would then change more than this position.
    """
    if len(g.atoms) != 2:
        return None
    ties = refinement._ties
    for a, b in ((0, 1), (1, 0)):
        c = _multiple(ties, g.dof0[a], g.dof0[b])
        # a negative multiple of a modulus with angles is not a sign the chart
        # keeps: a modulus there is not below zero
        if c is None or c == 0.0 or (c < 0.0 and g.n > 1) or g.dof0[a] not in free:
            continue
        if any(p != g.dof0[b] and set(g.dof0) & set(spec.sources)
               for p, spec in ties.items()):
            return None
        angles = [(f"{_site(g, a)}.moment.dof{k}", f"{_site(g, b)}.moment.dof{k}")
                  for k in range(1, g.n)]
        if any(p in moving for pair in angles for p in pair) and not all(
                _multiple(ties, p, q) == 1.0 if {p, q} & moving
                else float(values[p]) == float(values[q]) for p, q in angles):
            return None
        return g.dof0[a]
    return None


def _not_pinnable(g: _Group, free: set[str], moving: set[str], values,
                  source: str | None = None) -> str | None:
    """Why the zero-moment refit cannot pin this group, or ``None``.

    ``free`` is the rows the fit freed, ``moving`` every row of the result: a
    row appears iff the fit could move it (``RefinedParameter``), so an
    occupancy that is tied to a free variable is in ``moving`` and not in
    ``free``, and the refit, which fixes it at the fitted value, would let it
    trade against the moment.  ``source`` is :func:`_tied_source`'s row.
    """
    if len(g.atoms) != 2:
        return (f"{len(g.atoms)} atoms share the position; the zero-moment refit "
                f"pins two")
    for k in range(2):
        site = _site(g, k)
        if f"{site}.occ" in moving:
            return (f"{site}.occ moves in the fit (refined or tied), and the "
                    f"refit pins the moment at the fitted occupancies only")
        if source is None and f"{site}.moment.dof0" not in free:
            if f"{site}.moment.dof0" in moving:
                return (f"{site}.moment.dof0 is tied, not refined on its own; "
                        f"the refit pins two free moduli, or one and a multiple "
                        f"of it that turn as one, with nothing else tied to them")
            return f"{site}.moment.dof0 was not refined"
        if not float(values[f"{site}.occ"]) > 0.0:
            return f"{site}.occ is not positive"
    return None


def _settle(trial, data, label: str, cancel, settled: float):
    """Refit ``trial`` until its data χ² stops falling; (χ², result, runs, error)."""
    best, last, runs, error = None, None, 0, None
    while runs < PARAMETER_INTERVAL_SETTLE_RUNS:
        runs += 1
        try:
            r = trial.run_stage(data, Stage(label, []), telemetry=False,
                                cancel=cancel,
                                **{**trial._plan_settings,
                                   "shift_over_esd_tol": None})
        except RefinementCancelled:
            raise
        except Exception as exc:  # an unmeasurable point: say so, keep the best
            error = str(exc)
            break
        chi2 = data_chi2(r.statistics)
        if best is None or chi2 < best[0]:
            best = (chi2, r)
        if last is not None and last - chi2 <= settled:
            break
        last = chi2
    if best is None:
        return None, None, runs, error
    return best[0], best[1], runs, error


def _zero_refit(refinement, data, g: _Group, values, frozen, chi2_fit, scale,
                cut, cancel, source: str | None = None):
    """The group's moment held at zero, the rest refitted from two starts, or
    from one where the pair follows ``source``: no modulus is left to start."""
    from ..report.magnetic import PositionNull

    a0, a1 = _site(g, 0), _site(g, 1)
    o0, o1 = float(values[f"{a0}.occ"]), float(values[f"{a1}.occ"])
    mu = float(values[f"{a0}.moment.dof0"])
    best, start, refits, errors = None, {}, 0, []
    for fraction in ((1.0, 0.5) if source is None else (0.0,)):
        try:
            trial = refinement._trial(record=False)
            if frozen:
                trial.set_vary(list(frozen), False)
            if source is not None:
                trial.set_values({source: 0.0})
                trial.set_vary(source, False)
            else:
                trial.set_values({f"{a0}.moment.dof0": fraction * mu})
                trial.tie(f"{a1}.moment.dof0", f"{a0}.moment.dof0",
                          scale=-o0 / o1)
                for k in range(1, g.n):
                    trial.tie(f"{a1}.moment.dof{k}", f"{a0}.moment.dof{k}")
        except (ValueError, KeyError) as exc:
            errors.append(f"the position could not be pinned at zero ({exc})")
            continue
        chi2, r, runs, error = _settle(trial, data, f"cosited_zero:{a0}", cancel,
                                       PARAMETER_INTERVAL_CHI2_TOL * cut * scale)
        refits += runs
        if error is not None and chi2 is None:
            errors.append(f"the zero-moment refit failed ({error})")
            continue
        if best is None or chi2 < best:
            best = chi2
            rows = {p.path: p.value for p in r.parameters}
            start = {f"{a0}.moment.dof{k}": float(rows[f"{a0}.moment.dof{k}"])
                     for k in range(g.n) if f"{a0}.moment.dof{k}" in rows}
    return PositionNull(paths=g.dof0, chi2_fit=chi2_fit, scale=scale, cut=cut,
                        chi2_zero=best, start=start, n_refits=refits,
                        reason=None if best is not None else "; ".join(errors))


def live_position_nulls(refinement, result) -> dict | None:
    """``refinement``'s zero-moment refits when they are ``result``'s, else ``None``."""
    kept = getattr(refinement, "_position_nulls", None)
    if kept is None or kept[0] is not result:
        return None
    return kept[1]


def attach_position_support(refinement, data, *, cancel=None) -> None:
    """Refit every co-sited position with its moment held at zero (card 1).

    Stores the :class:`~rietx.report.magnetic.PositionNull` of each group on
    the refinement, keyed to the result (``Refinement._position_nulls``, read
    by :func:`live_position_nulls`; like the answer covariance it is never
    serialized), and rebuilds ``MOMENT_UNSUPPORTED`` from them.  A group the
    refit cannot pin still gets a record, with ``reason``.  Silent on a model
    with no co-sited group, and nothing is refitted there.  ``cancel`` reaches
    every refit; a cancelled run keeps the records it finished.

    Measured (Linux, one core, the Fe/Cr P 1 fixture at ×1 counts): two refits
    of 0.2 s each beside a 0.5 s fit.
    """
    result = refinement.result_
    model = getattr(refinement, "_model", None)
    groups = _groups(model)
    if result is None or not groups or refinement._answer is None:
        return
    values = refinement._answer["values"]
    free = {p.path for p in result.parameters if p.vary}
    moving = {p.path for p in result.parameters}
    frozen = tuple(result.stages[-1].held) if result.stages else ()
    chi2_fit, scale, cut = data_chi2(result.statistics), _scale(result), _cut_quantile()
    from ..report.magnetic import PositionNull

    nulls: dict = {}
    for g in groups:
        source = _tied_source(refinement, g, free, moving, values)
        why = _not_pinnable(g, free, moving, values, source)
        if why is not None:
            nulls[g.dof0] = PositionNull(paths=g.dof0, chi2_fit=chi2_fit,
                                         scale=scale, cut=cut, reason=why)
            continue
        try:
            nulls[g.dof0] = _zero_refit(refinement, data, g, values, frozen,
                                        chi2_fit, scale, cut, cancel, source)
        except RefinementCancelled:
            break
    refinement._position_nulls = (result, nulls)
    _rebuild_unsupported(refinement, result, nulls)


def _cosited(refinement, result, nulls):
    from ..report.magnetic import cosited_moments

    return cosited_moments(
        refinement._model, refinement._answer["values"],
        {p.path: p.stderr for p in result.parameters if p.stderr is not None},
        refinement._answer_covariance
        if (refinement._answer_covariance is not None
            and refinement._answer_covariance[0] is result) else None,
        nulls=nulls)


def _rebuild_unsupported(refinement, result, nulls) -> None:
    """``MOMENT_UNSUPPORTED`` from the positions' own verdicts, in place."""
    from ..report.magnetic import moment_unsupported_diagnostics

    rebuilt = moment_unsupported_diagnostics(result.parameters,
                                             _cosited(refinement, result, nulls))
    diagnostics = list(result.diagnostics)
    at = next((i for i, d in enumerate(diagnostics)
               if d.code == "MOMENT_UNSUPPORTED"), None)
    if at is not None:
        diagnostics[at:at + 1] = rebuilt
    else:
        diagnostics.extend(rebuilt)
    result.diagnostics = diagnostics


def flagged_positions(result, cosited) -> list:
    """The co-sited positions D2 flags (card 2): an angle of the group left
    out at a symmetry-fixed direction, or the position not supported (D2
    condition 1).  ``cosited`` is :func:`~rietx.report.magnetic.cosited_moments`'
    list."""
    from ..report.magnetic import flagged_moduli

    stage = result.stages[-1] if result.stages else None
    tests = getattr(stage, "moment_angle_tests", None) or []
    passed = next((t for t in tests if t.zeroed), None)
    zeroed = set(flagged_moduli(passed.paths)) if passed is not None else set()
    return [c for c in cosited
            if c.supported is False or any(p in zeroed for p in c.paths)]


def attach_position_intervals(refinement, data, *, cancel=None) -> dict:
    """Each flagged co-sited position's profile interval on |M| (card 2).

    Run beside D2's automatic intervals (``attach_stationary_intervals``,
    which calls this first) and in place of its profiles on the co-sited
    moduli.  The interval goes on every co-sited modulus row of the group
    (``RefinedParameter.interval``, its ``value`` |M| and its ``stderr`` the
    position's esd, ``path`` the row's), and on the group's
    :class:`~rietx.report.magnetic.PositionNull`.  One whose profile found the
    data χ² a full cut below the fit is withheld (D2 condition 2,
    :func:`~rietx.report.magnetic.modulus_profile_withheld`): the rows keep
    ``None`` and the record keeps it as ``interval_withheld``, which the note
    quotes by its lowest point.  Returns the groups' cosited moments, keyed
    by each modulus path, for the stationary finding to quote.
    """
    from ..report.magnetic import modulus_profile_withheld

    result = refinement.result_
    if result is None or refinement._answer is None or not _groups(refinement._model):
        return {}
    nulls = live_position_nulls(refinement, result)
    if not nulls:
        # no refit ran (switched off): still the positions, so D2's moduli
        # profiles skip the co-sited moduli, which are not separately determined
        return {p: c for c in _cosited(refinement, result, None) for p in c.paths}
    rows = {r.path: r for r in result.parameters}
    for c in flagged_positions(result, _cosited(refinement, result, nulls)):
        null = c.null
        if null is None or null.delta is None:
            continue
        try:
            interval = _position_profile(refinement, data, c, cancel=cancel)
        except RefinementCancelled:
            break
        if interval is None:
            continue
        if modulus_profile_withheld(interval):
            nulls[c.paths] = dataclasses.replace(null, interval_withheld=interval)
            continue
        nulls[c.paths] = dataclasses.replace(null, interval=interval)
        for p in c.paths:
            if p in rows:
                rows[p].interval = interval.model_copy(update={"path": p})
    return {p: c for c in _cosited(refinement, result, nulls) for p in c.paths}


def _position_profile(refinement, data, c, *, cancel=None):
    """The 95 % profile interval of one position's |M|, or ``None``.

    The profile-likelihood interval of Venzon & Moolgavkar (1988, Appl.
    Statist. 37, 87), whose lower end is the bound |M| = 0 where the zero-moment
    refit sits under the cut (Hamilton, 1965, Acta Cryst. 18, 502; Self &
    Liang, 1987, J. Am. Statist. Assoc. 82, 605).
    """
    result = refinement.result_
    model = refinement._model
    g = next(x for x in _groups(model) if x.dof0 == c.paths)
    values = refinement._answer["values"]
    a0, a1 = _site(g, 0), _site(g, 1)
    o0, o1 = float(values[f"{a0}.occ"]), float(values[f"{a1}.occ"])
    from ..crystallography.magnetic.moments import (
        _coefficients,
    )

    d0 = np.array([float(values[f"{a0}.moment.dof{k}"]) for k in range(g.n)])
    d1 = np.array([float(values[f"{a1}.moment.dof{k}"]) for k in range(g.n)])
    total = o0 * _coefficients(d0) + o1 * _coefficients(d1)
    v0 = float(np.linalg.norm(total))
    if not v0 > 0.0:
        return None
    frozen = tuple(result.stages[-1].held) if result.stages else ()
    free = {p.path for p in result.parameters if p.vary}
    source = _tied_source(refinement, g, free,
                          {p.path for p in result.parameters}, values)
    if source is not None:
        # |M| is this row times a constant, so the row steps the profile
        base, starts = refinement._trial(record=False), [{}]
        pin, per = source, float(values[source]) / v0
    else:
        pin, per = f"vars.{_V}", 1.0
        try:
            base, starts = _profile_base(refinement, g, o0, o1, d0, total,
                                         free - set(frozen))
        except (ValueError, KeyError):
            return None
    null = c.null
    scale = null.scale
    cut = null.cut * scale
    chi2_fit = null.chi2_fit
    settled = PARAMETER_INTERVAL_CHI2_TOL * cut
    esd = c.esd
    step = esd if (esd is not None and 0.0 < esd <= v0) else 0.5 * v0
    points: list[ParameterIntervalPoint] = [ParameterIntervalPoint(
        value=0.0, runs=null.n_refits, chi2=null.chi2_zero,
        delta_chi2=null.chi2_zero - chi2_fit, status="converged")]
    measured = {v0: 0.0, 0.0: null.chi2_zero - chi2_fit}
    spent = {"n": 0}

    class _Stopped(Exception):
        pass

    def delta(v: float) -> float:
        if v in measured:
            return measured[v]
        if spent["n"] >= 2 * PARAMETER_INTERVAL_MAX_REFITS:
            raise _Stopped("refits")
        best, runs, status = None, 0, None
        for start in starts:
            trial = base._trial(record=False)
            trial.set_vary([pin, *frozen], False)
            trial.set_values({pin: v * per, **start})
            chi2, r, n, _error = _settle(trial, data, f"cosited_interval:{a0}",
                                         cancel, settled)
            runs += n
            spent["n"] += n
            if chi2 is not None and (best is None or chi2 < best):
                best, status = chi2, r.status
        if best is None:
            points.append(ParameterIntervalPoint(value=v, runs=runs,
                                                 error="every start failed"))
            raise _Stopped("error")
        points.append(ParameterIntervalPoint(
            value=v, runs=runs, chi2=best, delta_chi2=best - chi2_fit,
            status=status))
        measured[v] = best - chi2_fit
        return measured[v]

    from scipy.optimize import brentq

    def side(sign: int):
        inner, k = v0, 0
        try:
            while True:
                v = v0 + sign * PARAMETER_INTERVAL_BRACKET_GROWTH ** k * step
                if sign < 0 and v <= 0.0:
                    if measured[0.0] < cut:
                        return 0.0, "bound"
                    v = 0.0
                if delta(v) >= cut:
                    break
                inner, k = v, k + 1
            a, b = sorted((inner, v))
            root = float(brentq(lambda x: delta(x) - cut, a, b,
                                xtol=PARAMETER_INTERVAL_XTOL * step))
            delta(root)
            return root, "threshold"
        except _Stopped as stop:
            return None, str(stop)

    if measured[0.0] < cut:
        lower, lower_stop = 0.0, "bound"
    else:
        lower, lower_stop = side(-1)
    upper, upper_stop = side(1)
    lowest = min([chi2_fit, *(p.chi2 for p in points if p.chi2 is not None)])
    return ParameterInterval(
        path=c.paths[0], value=v0, stderr=esd, at_bound=None,
        level=PARAMETER_INTERVAL_LEVEL, one_sided=False, quantile=null.cut,
        delta_chi2_cut=cut, lower=lower, upper=upper,
        lower_stop=lower_stop, upper_stop=upper_stop,
        chi2_fit=chi2_fit, chi2_lowest=lowest,
        fit_is_minimum=chi2_fit - lowest <= settled,
        points=points, n_refits=sum(p.runs for p in points[1:]))


def _profile_base(refinement, g: _Group, o0, o1, d0, total, free):
    """A private copy of the fit with |M| a variable, and the probe starts.

    The variables: |M|, its direction (one or two angles), and the first
    atom's moment DOFs, which the first atom's DOFs follow.  The second atom's
    DOFs are formulas of them, so that Σ occ·c = |M|·û exactly.  One DOF
    (a signed modulus on a fixed axis) needs no formula: M is linear in it.
    A direction the fit held (``free`` lacks that DOF on both atoms) stays a
    held variable at its fitted value, so the interval belongs to the model
    that was fitted and not to a larger one.
    """
    from ..crystallography.magnetic.moments import _dofs_from_coefficients

    a0, a1 = _site(g, 0), _site(g, 1)
    base = refinement._trial(record=False)
    v0 = float(np.linalg.norm(total))
    if g.n == 1:
        sign = 1.0 if total[0] >= 0.0 else -1.0
        base.add_variable(_V, v0, vary=True)
        base.tie(f"{a1}.moment.dof0", {f"vars.{_V}": sign / o1,
                                       f"{a0}.moment.dof0": -o0 / o1})
        mu = float(d0[0])
        return base, [{f"{a0}.moment.dof0": mu}, {f"{a0}.moment.dof0": 0.5 * mu}]
    angles = _dofs_from_coefficients(total)
    base.add_variable(_V, v0, vary=True)
    names = [_P] if g.n == 2 else [_T, _P]
    moves = [True] + [any(f"{_site(g, j)}.moment.dof{k}" in free for j in range(2))
                      for k in range(1, g.n)]
    for k, (name, value) in enumerate(zip(names, angles[1:], strict=True), 1):
        base.add_variable(name, float(value), vary=moves[k])
    for k in range(g.n):
        base.add_variable(f"{_U}{k}", float(d0[k]), vary=moves[k])
        base.tie(f"{a0}.moment.dof{k}", f"vars.{_U}{k}")
    r0, r1 = repr(float(o0)), repr(float(o1))
    if g.n == 2:
        m = [f"{_V}*cos({_P})", f"{_V}*sin({_P})"]
        c = [f"{_U}0*cos({_U}1)", f"{_U}0*sin({_U}1)"]
    else:
        m = [f"{_V}*sin({_T})*cos({_P})", f"{_V}*sin({_T})*sin({_P})",
             f"{_V}*cos({_T})"]
        c = [f"{_U}0*sin({_U}1)*cos({_U}2)", f"{_U}0*sin({_U}1)*sin({_U}2)",
             f"{_U}0*cos({_U}1)"]
    x = [f"(({mm}) - {r0}*({cc}))/{r1}" for mm, cc in zip(m, c, strict=True)]
    norm = "sqrt(" + " + ".join(f"({xi})^2" for xi in x) + ")"
    azimuth = f"atan(({x[1]})/({x[0]})) + if(({x[0]}) < 0, pi, 0)"
    base.tie(f"{a1}.moment.dof0", expression=norm)
    if g.n == 2:
        base.tie(f"{a1}.moment.dof1", expression=azimuth)
    else:
        base.tie(f"{a1}.moment.dof1", expression=f"acos(({x[2]})/{norm})")
        base.tie(f"{a1}.moment.dof2", expression=azimuth)
    # the frame axis nearest the landing direction, the second start
    unit = total / v0
    axis = np.zeros(g.n)
    i = int(np.argmax(np.abs(unit)))
    axis[i] = 1.0 if unit[i] >= 0.0 else -1.0
    near = _dofs_from_coefficients(axis)
    starts = []
    for direction in (angles, near):
        start = {f"vars.{name}": float(value if moves[k] else angles[k])
                 for k, (name, value) in enumerate(
                     zip(names, direction[1:], strict=True), 1)}
        start.update({f"vars.{_U}{k}": float(d0[k]) for k in range(g.n)})
        starts.append(start)
    return base, starts
