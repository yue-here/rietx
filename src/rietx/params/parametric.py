"""Resolving a parametric declaration against its patterns (WP-1325).

:class:`~rietx.schemas.parametric.ParametricEquation` is the declaration;
:func:`resolve_parametric` is the **one authority** that turns it into numbers:
the subset, the design matrix Φ over it, the term labels, and the declaration
with its reference and scale filled in.  Every refusal that can be made from
the declaration and the coordinates alone is made here, before any table is
built or any solve runs; the ones that need a table (the target exists, is not
tied, locked or held) are made by
:class:`~rietx.params.multi.MultiParameterTable`, which owns the tables.

**Why linear, and why it costs no derivative branch.**  The tie machinery is
affine, p = C·θ + d with constant C (WP-0301, WP-1070).  p_k = Σ_j Φ_kj·c_j is
exactly one affine tie per pattern with C_k = Φ_k, so ``_column_extras`` reads
the reach off C and the whole-model FD column covers what a branch does not
claim.  A coefficient inside a power or an exponential is ``Parameter.expr``'s
fence (WP-1119).
"""

from __future__ import annotations

import fnmatch
import math
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from scipy import linalg

from .. import _atom_paths
from ..optimize import lapack
from ..optimize.blocked import added_columns_gain, held_projection
from ..optimize.statistics import PINV_RCOND
from ..schemas.interval import PARAMETER_INTERVAL_LEVEL
from ..schemas.parametric import (
    CoordinateTable,
    ParametricCoefficient,
    ParametricEquation,
    ParametricFormReading,
    ParametricFormTest,
    RefinedParametricEquation,
)

#: Below this, a pivoted-QR diagonal of the column-normalised Φ is a direction
#: the basis does not have (rank refusal).  **Derived from the covariance's own
#: cut, never tuned**: ``statistics.normal_factors`` hands an equilibrated
#: normal matrix to ``pinv`` with :data:`~rietx.optimize.statistics.PINV_RCOND`,
#: and an R diagonal r against a leading 1 is an eigenvalue r² of ΦᵀΦ, so a
#: basis direction under √rcond would be discarded by the covariance anyway —
#: a coefficient with no esd that the declaration asked to measure.  An exact
#: collinearity (a ternary's x_A + x_B + x_C = 1 beside an intercept) sits at
#: rounding, ~1e-16, eight decades below.
RANK_RTOL = math.sqrt(PINV_RCOND)

#: The confidence level of the form test (:func:`form_tests`): a declaration
#: is rejected when its statistic passes the χ² point at this level for its
#: degrees of freedom.  ``schemas.interval.PARAMETER_INTERVAL_LEVEL``'s value,
#: as the stationary-angle test's is (WP-1929).  Each declaration is tested on
#: its own, so a fit with several sees a false rejection more often than one
#: in twenty.
FORM_TEST_LEVEL = PARAMETER_INTERVAL_LEVEL


@dataclass
class ResolvedParametric:
    """A declaration resolved against its patterns: what the table wires.

    ``equation`` is the declaration with its reference and scale filled in (a
    ``polynomial``'s; the other bases use none), the form to pass back for a
    refit.  ``phi`` is Φ over ``patterns``, row k for ``patterns[k]``;
    ``divisors[j]`` the product of term j's coordinate scales, which turns a
    coefficient in table units into one per unit of the coordinates.
    ``unit`` is the target's, and ``span`` each polynomial coordinate's lowest
    and highest value across the subset.
    """

    equation: ParametricEquation
    patterns: list[int]
    phi: np.ndarray
    labels: list[str]
    divisors: np.ndarray
    units: list[str | None]
    unit: str | None = None
    span: dict[str, tuple[float, float]] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.equation.name

    @property
    def target(self) -> str:
        return self.equation.target

    @property
    def paths(self) -> list[str]:
        return self.equation.coefficient_paths()


def term_label(term: list[str]) -> str:
    """``"1"`` for the intercept, else the monomial: ``"T"``, ``"x*y"``, ``"T^2"``.

    A repeated coordinate is a power, and powers are collected in order of
    first appearance, so ``["x", "y", "x"]`` is ``"x^2*y"``.
    """
    if not term:
        return "1"
    counts = Counter(term)
    return "*".join(name if n == 1 else f"{name}^{n}"
                    for name, n in dict.fromkeys((t, counts[t]) for t in term))


def _term_unit(target_unit: str | None, term: list[str],
               coordinate_units: dict[str, str]) -> str | None:
    """The target's unit over the term's coordinate units.

    ``None`` unless every factor's unit is recorded: a target with no unit, or
    a coordinate the table gives none, would otherwise print a unit that
    claims a dimension nobody declared (``1/K`` for a slope in Å/K).
    """
    if target_unit is None:
        return None
    counts = Counter(term)
    below = []
    for t in dict.fromkeys(term):
        u = coordinate_units.get(t)
        if not u:
            return None
        below.append(u if counts[t] == 1 else f"{u}^{counts[t]}")
    if not below:
        return target_unit
    return (f"{target_unit}/{below[0]}" if len(below) == 1
            else f"{target_unit}/({'*'.join(below)})")


#: fnmatch's metacharacters, which make a target a glob
_GLOB_CHARS = frozenset("*?[")


def is_glob(target: str | None) -> bool:
    """Whether ``target`` is a glob, expanded at resolution (WP-1965)."""
    return target is not None and bool(_GLOB_CHARS & set(target))


def glob_member_name(name: str, glob: str, path: str) -> str:
    """The name of the declaration a glob ``name`` expands to on ``path``.

    ``{name}_{tail}``, ``tail`` being ``path`` past the glob's leading literal
    segments, its dots written ``_``: a declaration ``cell`` on
    ``phases.0.cell.*`` has the member ``cell_c`` on ``phases.0.cell.c``, and
    one ``s`` on ``phases.*.scale`` the member ``s_1_scale`` on
    ``phases.1.scale``.  Those segments match
    every path literally, so two matched paths differ in their tails.  A
    member's coefficients are then ``vars.{name}_{tail}_{j}``, which no other
    member's can be, since the trailing ``_{j}`` is all digits.
    """
    lead = 0
    for seg in glob.split("."):
        if _GLOB_CHARS & set(seg):
            break
        lead += 1
    return f"{name}_{'_'.join(path.split('.')[lead:])}"


@dataclass
class GlobExpansion:
    """What one glob target expanded to (WP-1965).

    ``members`` are the declarations' names, one per matched path an equation
    can drive, in table order; ``skipped`` the matched paths no equation can
    drive that the caller could not foresee skipping, each with the reason,
    ``_target_refusal``'s wording (a skip the space group forces is left out).
    """

    name: str
    glob: str
    members: list[str]
    skipped: list[tuple[str, str]] = field(default_factory=list)


def expand_glob(equation: ParametricEquation, paths: list[str],
                refusal: Callable[[str], str | None]
                ) -> tuple[list[ParametricEquation], GlobExpansion]:
    """One declaration per path of ``paths`` that ``equation``'s glob target matches.

    ``paths`` are a model's parameter paths in table order and
    ``refusal(path)`` the reason a path cannot be a target, or ``None``.  A
    matched path that is refused is **skipped**: ``phases.0.cell.*`` on a
    cubic phase drives ``a`` and skips ``b`` and ``c`` (tied to ``a``) and the
    three locked angles.  The record returned lists every skip with its
    reason; the joint table then keeps on :attr:`GlobExpansion.skipped` only
    the skips the caller could not foresee (the maintainer's ruling on #1619,
    2026-11-17), so a cubic cell reports nothing.  Each member is the declaration with
    its own name (:func:`glob_member_name`) and one bare target, so the
    declaration as resolved, and a result read back, holds bare targets only.

    Refused: a glob matching no path, or only paths no equation can drive
    (each named with why); and a member name that is not an identifier, or
    that two matched paths share.
    """
    glob = equation.target
    matched = [p for p in paths if fnmatch.fnmatchcase(p, glob)]
    if not matched:
        if _atom_paths.is_numbered(glob):
            raise ValueError(
                f"parametric equation {equation.name!r}: target glob {glob!r} names an "
                "atom by its place in the list; write its label")
        raise ValueError(
            f"parametric equation {equation.name!r}: target glob {glob!r} matches no "
            "parameter of the model")
    members: list[ParametricEquation] = []
    skipped: list[tuple[str, str]] = []
    seen: dict[str, str] = {}
    for path in matched:
        why = refusal(path)
        if why:
            skipped.append((path, why))
            continue
        member = glob_member_name(equation.name, glob, path)
        if not member.isidentifier():
            raise ValueError(
                f"parametric equation {equation.name!r}: target glob {glob!r} matches "
                f"{path}, whose member name {member!r} is not an identifier; narrow "
                "the glob, or declare that path on its own")
        if member in seen:
            raise ValueError(
                f"parametric equation {equation.name!r}: target glob {glob!r} matches "
                f"{seen[member]} and {path}, which would both be named {member!r}; "
                "declare them separately")
        seen[member] = path
        members.append(equation.model_copy(update={"name": member, "target": path}))
    if not members:
        reasons = "; ".join(f"{p} {why}" for p, why in skipped[:3])
        more = f"; and {len(skipped) - 3} more" if len(skipped) > 3 else ""
        raise ValueError(
            f"parametric equation {equation.name!r}: target glob {glob!r} matches only "
            f"parameters no equation can drive: {reasons}{more}")
    return members, GlobExpansion(name=equation.name, glob=glob,
                                  members=[m.name for m in members], skipped=skipped)


def subset_of(equation: ParametricEquation, coordinates: CoordinateTable | None,
              n_patterns: int) -> list[int]:
    """The patterns ``equation`` applies to, in the order passed (WP-1965).

    ``patterns`` as given, every pattern when it is ``None``, or the patterns
    at which ``where`` holds, evaluated over the coordinate columns **now**:
    the condition is what is stored, so membership follows the campaign while
    the reference and scale stay where the first resolution froze them.

    Refusals, each a ``ValueError`` naming its fix: an index out of range; a
    condition with no coordinate table, or a table of the wrong length; a
    condition naming a column the table lacks; a pattern with no value for a
    column the condition reads, or at which a comparison meets a value that is
    not finite (its membership would be undecided); and a condition that holds
    at no pattern.
    """
    name = equation.name
    if equation.where is None:
        patterns = (list(range(n_patterns)) if equation.patterns is None
                    else list(equation.patterns))
        bad = [k for k in patterns if k >= n_patterns]
        if bad:
            raise ValueError(
                f"parametric equation {name!r}: pattern index {bad[0]} is out of range for "
                f"{n_patterns} patterns (indices 0…{n_patterns - 1})")
        return patterns
    from .expression import Condition

    condition = Condition(equation.where)
    if coordinates is None:
        raise ValueError(
            f"parametric equation {name!r}: its subset is where={equation.where!r}, "
            "which needs a CoordinateTable (coordinates=…) giving each pattern's values")
    if coordinates.n_patterns != n_patterns:
        raise ValueError(
            f"the coordinate table has {coordinates.n_patterns} rows for "
            f"{n_patterns} patterns: one row per pattern, in the order passed")
    columns = coordinates.columns
    missing = [c for c in condition.names if c not in columns]
    if missing:
        from .._nearmiss import did_you_mean

        hint = did_you_mean(missing[0], columns)
        raise ValueError(
            f"parametric equation {name!r}: where={equation.where!r} names "
            f"{missing[0]!r}, which is not a coordinate column (the table has "
            f"{sorted(columns)})" + (f"; {hint}" if hint else ""))
    for c in condition.names:
        holes = [k for k, v in enumerate(columns[c]) if v is None]
        if holes:
            raise ValueError(
                f"parametric equation {name!r}: pattern {holes[0]} has no value for "
                f"coordinate {c!r}, which where={equation.where!r} reads, so whether "
                "it is in the subset is undecided; give it a value")
    env = {c: np.asarray(columns[c], dtype=np.float64) for c in condition.names}
    nan = np.flatnonzero(np.broadcast_to(condition.undecided(env), (n_patterns,)))
    if nan.size:
        raise ValueError(
            f"parametric equation {name!r}: where={equation.where!r} compares a value "
            f"that is not finite at pattern {int(nan[0])} (a NaN or an infinity from "
            "the coordinates there), so whether it is in the subset is undecided; "
            "rewrite the condition so every comparison is defined there")
    held = np.broadcast_to(condition.holds(env), (n_patterns,))
    patterns = [int(k) for k in np.flatnonzero(held)]
    if not patterns:
        raise ValueError(
            f"parametric equation {name!r}: where={equation.where!r} holds at no "
            f"pattern of the {n_patterns}, so the equation has nothing to drive")
    return patterns


def resolve_parametric(equation: ParametricEquation, coordinates: CoordinateTable | None,
                       n_patterns: int, *, target_unit: str | None = None
                       ) -> ResolvedParametric:
    """Resolve ``equation`` against ``n_patterns`` patterns and their ``coordinates``.

    The reference and scale a polynomial leaves out are filled **once**, from
    the subset's values (mid-range, half-range), and returned in the resolved
    declaration: a refit passing it back reproduces Φ exactly, and a pattern
    that joins later never redefines a coefficient.

    Refusals, each a ``ValueError`` naming its fix: every refusal of
    :func:`subset_of`; a polynomial with no coordinate table, a table of the wrong length,
    a term naming a column the table lacks, a subset pattern with no value
    for a coordinate it needs, a coordinate taking one value across the
    subset with no scale given; design rows not matching the subset; fewer
    patterns in the subset than coefficients; and a Φ whose rank is below its
    column count (pivoted QR on the centred, scaled columns, naming the
    collinear terms, and the Scheffé fix when the coordinates used sum to a
    constant).
    """
    name = equation.name
    if coordinates is not None and coordinates.n_patterns != n_patterns:
        raise ValueError(
            f"the coordinate table has {coordinates.n_patterns} rows for "
            f"{n_patterns} patterns: one row per pattern, in the order passed")
    patterns = subset_of(equation, coordinates, n_patterns)
    n_sub = len(patterns)
    resolved = equation
    divisors: list[float]
    units: list[str | None]
    if equation.basis == "constant":
        phi = np.ones((n_sub, 1), dtype=np.float64)
        labels = ["1"]
        divisors = [1.0]
        units = [target_unit]
        raw: dict[str, np.ndarray] = {}
    elif equation.basis == "design":
        phi = np.asarray(equation.design, dtype=np.float64)
        if phi.shape[0] != n_sub:
            raise ValueError(
                f"parametric equation {name!r}: {phi.shape[0]} design rows for a "
                f"subset of {n_sub} patterns: one row per pattern, in subset order")
        labels = [f"d{j}" for j in range(phi.shape[1])]
        divisors = [1.0] * phi.shape[1]
        # a design column is the caller's, in units only the caller knows
        units = [None] * phi.shape[1]
        raw = {}
    else:
        if coordinates is None:
            raise ValueError(
                f"parametric equation {name!r} is a polynomial over "
                f"{equation.coordinates_used()}, which needs a CoordinateTable "
                "(coordinates=…) giving each pattern's values")
        used = equation.coordinates_used()
        missing = [c for c in used if c not in coordinates.columns]
        if missing:
            raise ValueError(
                f"parametric equation {name!r} uses coordinate(s) {missing} the "
                f"table does not have (it has {sorted(coordinates.columns)})")
        raw = {}
        for c in used:
            column = coordinates.columns[c]
            holes = [k for k in patterns if column[k] is None]
            if holes:
                raise ValueError(
                    f"parametric equation {name!r}: pattern {holes[0]} has no value for "
                    f"coordinate {c!r}, which a term uses; give it one, or leave "
                    "the pattern out of the subset (patterns=…)")
            raw[c] = np.array([column[k] for k in patterns], dtype=np.float64)
        reference = dict(equation.reference or {})
        scale = dict(equation.scale or {})
        _refuse_centred_mixture(equation, used, raw, reference, scale)
        for c in used:
            lo, hi = float(raw[c].min()), float(raw[c].max())
            if c not in reference:
                reference[c] = 0.5 * (lo + hi)
            if c not in scale:
                half = 0.5 * (hi - lo)
                if not half > 0.0:
                    raise ValueError(
                        f"parametric equation {name!r}: coordinate {c!r} takes one value "
                        f"({lo:g}) across the subset, so a term in it is the "
                        "intercept again and it has no range to scale by; drop "
                        "the term, or give scale= if the subset will grow")
                scale[c] = half
        resolved = equation.model_copy(update={"reference": reference, "scale": scale})
        u = {c: (raw[c] - reference[c]) / scale[c] for c in used}
        phi = np.ones((n_sub, len(equation.terms or [])), dtype=np.float64)
        for j, term in enumerate(equation.terms or []):
            for c in term:
                phi[:, j] *= u[c]
        labels = [term_label(t) for t in equation.terms or []]
        divisors = [math.prod(scale[c] for c in t) for t in equation.terms or []]
        units = [_term_unit(target_unit, t, coordinates.units) for t in equation.terms or []]
    m = phi.shape[1]
    if n_sub < m:
        raise ValueError(
            f"parametric equation {name!r} has {m} coefficients ({', '.join(labels)}) "
            f"and its subset {n_sub} pattern{'' if n_sub == 1 else 's'}: a "
            "coefficient needs a pattern to measure it. Drop terms or widen the subset")
    _refuse_rank_deficient(name, phi, labels, raw, equation)
    return ResolvedParametric(equation=resolved, patterns=patterns, phi=phi, labels=labels,
                              divisors=np.asarray(divisors, dtype=np.float64),
                              units=units, unit=target_unit,
                              span={c: (float(v.min()), float(v.max()))
                                    for c, v in raw.items()})


def _refuse_centred_mixture(equation: ParametricEquation, used: list[str],
                            raw: dict[str, np.ndarray], reference: dict[str, float],
                            scale: dict[str, float]) -> None:
    """Refuse default centring of mixture fractions in a basis with no intercept.

    Fractions that sum to a constant span the intercept themselves, so a
    no-intercept basis over them is full rank either way. But centred at
    their own mid-ranges, the coefficients stop being the pure components'
    values (Scheffé's reading) and become combinations of them, with nothing
    to say so. Either reading is a choice, so the caller states the reference
    and scale; the default is never applied silently here.
    """
    if any(not t for t in equation.terms or []) or len(used) < 2:
        return
    total = sum(raw.values())
    if np.ptp(total) > 1e-9 * max(1.0, float(np.max(np.abs(total)))):
        return
    missing = [c for c in used if c not in reference or c not in scale]
    if not missing:
        return
    names = sorted(used)
    raise ValueError(
        f"parametric equation {equation.name!r}: the coordinates {names} sum to a constant "
        "across the subset (mixture fractions), and centring them at their "
        "mid-ranges would make each coefficient a combination of pure-component "
        "values. State the reading: reference="
        f"{{{', '.join(f'{c!r}: 0.0' for c in names)}}} and scale="
        f"{{{', '.join(f'{c!r}: 1.0' for c in names)}}} for the Scheffé form "
        "(each coefficient a pure component's value), or give the reference and "
        "scale you mean")


def _refuse_rank_deficient(name: str, phi: np.ndarray, labels: list[str],
                           raw: dict[str, np.ndarray], equation: ParametricEquation) -> None:
    """Refuse a Φ whose columns are collinear across the subset, naming them.

    Pivoted QR on the column-normalised Φ (a polynomial's columns are already
    centred and scaled; a design's are only normalised, centring being the
    caller's to choose).  The trailing pivots past the rank are the dependent
    terms; each is named with the leading terms it is a combination of.
    """
    norms = np.linalg.norm(phi, axis=0)
    zero = [labels[j] for j in np.flatnonzero(norms == 0.0)]
    if zero:
        raise ValueError(
            f"parametric equation {name!r}: term(s) {zero} are zero in every pattern of "
            "the subset, so no pattern can measure them; drop them")
    q = phi / norms
    _, r, piv = linalg.qr(q, mode="economic", pivoting=True)
    diag = np.abs(np.diag(r))
    rank = int(np.sum(diag > RANK_RTOL * diag[0]))
    if rank == phi.shape[1]:
        return
    keep, dep = list(piv[:rank]), list(piv[rank:])
    coef, *_ = lapack.lstsq(q[:, keep], q[:, dep], rcond=None)
    parts = []
    for i, j in enumerate(dep):
        with_ = [labels[keep[k]] for k in np.flatnonzero(np.abs(coef[:, i]) > 1e-8)]
        parts.append(f"{labels[j]} is a combination of {with_}")
    fix = "drop one of each collinear set, or widen the subset"
    if raw:
        # mixture fractions: with an intercept, the intercept is their sum;
        # without one, centring each at its own mid-range makes the centred
        # columns sum to a constant too, so the Scheffé form is uncentred
        total = sum(raw.values())
        if np.ptp(total) <= 1e-9 * max(1.0, float(np.max(np.abs(total)))):
            names = sorted(raw)
            uncentred = (f"reference={{{', '.join(f'{c!r}: 0.0' for c in names)}}} "
                         f"and scale={{{', '.join(f'{c!r}: 1.0' for c in names)}}}")
            fix = (f"the coordinates {names} sum to a constant across the subset, "
                   + ("so the intercept is their sum: use the Scheffé form — drop "
                      "the intercept and pass " if "1" in labels else
                      "so centred at their mid-ranges they are dependent: a "
                      "mixture (Scheffé) basis is uncentred — pass ")
                   + f"{uncentred}, so each coefficient is a pure component's value")
    raise ValueError(
        f"parametric equation {name!r}: its basis has rank {rank} for {phi.shape[1]} "
        f"terms over the subset ({'; '.join(parts)}), so the coefficients are "
        f"not separately measurable: {fix}")


def least_squares_start(resolved: ResolvedParametric, values: np.ndarray) -> np.ndarray:
    """The coefficients whose Φ·c is closest to the subset's starting values.

    A subset that starts at one value is represented **exactly** where the
    basis can: the intercept takes it and every other term zero, so a
    ``constant`` declaration starts from bit-for-bit the number a plain shared
    parameter would, which the equivalence with ``refine_joint`` rests on.
    """
    values = np.asarray(values, dtype=np.float64)
    m = resolved.phi.shape[1]
    if np.all(values == values[0]) and "1" in resolved.labels:
        c = np.zeros(m, dtype=np.float64)
        c[resolved.labels.index("1")] = values[0]
        return c
    c, *_ = lapack.lstsq(resolved.phi, values, rcond=None)
    return c


def coefficient_rows(resolved: ResolvedParametric, values: dict[str, float],
                     esds: dict[str, float], vary: dict[str, bool]
                     ) -> list[ParametricCoefficient]:
    """One :class:`ParametricCoefficient` per coefficient, in user units.

    ``values``/``esds``/``vary`` are keyed by the coefficients' paths, in the
    table's (centred, scaled) units; each is divided by its term's scale
    product, so the reported number is per unit of the coordinates at the
    reference.  A path absent from ``esds`` is reported ``None``: the
    covariance marked it unmeasured (``ParameterTable.stderr_physical`` omits a
    row drawing on a gradient-free column) or it was never free.
    """
    out = []
    ref = (dict(resolved.equation.reference)
           if resolved.equation.basis == "polynomial" and resolved.equation.reference else None)
    for j, path in enumerate(resolved.paths):
        d = float(resolved.divisors[j])
        esd = esds.get(path) if vary.get(path, False) else None
        out.append(ParametricCoefficient(
            equation=resolved.name, target=resolved.target, term=resolved.labels[j],
            path=path, value=float(values[path]) / d,
            esd=None if esd is None else float(esd) / d,
            vary=bool(vary.get(path, False)), unit=resolved.units[j], reference=ref))
    return out


def parametric_equation(resolved: ResolvedParametric, rows: list[ParametricCoefficient],
                        columns: list[int | None], correlation: np.ndarray | None
                        ) -> RefinedParametricEquation:
    """One declaration as resolved, with its coefficients' covariance.

    ``rows`` are the declaration's :func:`coefficient_rows`, ``columns`` each
    coefficient's index in the joint θ (``None`` where it was not free) and
    ``correlation`` the solve's correlation over θ, which the esds were read
    off with (``ParameterTable._cov_free``).  Each entry is esd_i·esd_j·ρ_ij
    with ρ_ii taken as 1, so the diagonal is each row's ``esd`` squared bit
    for bit, and the correlation carries no unit, so the block is in the
    rows' units already.  ``None`` when a coefficient has no esd, or when a
    equation of several coefficients has no correlation to pair them with.
    """
    return RefinedParametricEquation(
        equation=resolved.equation, unit=resolved.unit, span=dict(resolved.span),
        covariance=expression_covariance([r.esd for r in rows], columns, correlation),
        patterns=list(resolved.patterns))


def expression_covariance(esd: list[float | None], columns: list[int | None],
                          correlation: np.ndarray | None) -> list[list[float]] | None:
    """esd_i·esd_j·ρ_ij over a list of coefficients, ρ_ii taken as 1.

    :func:`parametric_equation`'s covariance, and an ``expression``
    equation's over its variables (WP-1964).  ``None`` when one has no esd
    or no column, or several have no correlation to pair them with.
    """
    if not all(e is not None for e in esd) or not all(c is not None for c in columns):
        return None
    m = len(esd)
    if m == 1:
        return [[esd[0] * esd[0]]]
    if correlation is None:
        return None
    # ρ read off one triangle: the solve's correlation can differ from its
    # transpose in the last bit (measured on Linux, Python 3.14), and a
    # covariance must be symmetric to the bit
    return [[esd[i] * esd[j] * (
        1.0 if i == j else
        float(correlation[columns[min(i, j)], columns[max(i, j)]]))
        for j in range(m)] for i in range(m)]


def target_columns(resolved: ResolvedParametric, bj, free_paths: list[str],
                   skip: frozenset[int] = frozenset()) -> list[np.ndarray | None] | None:
    """Each subset pattern's own column for the target, read off the tie's.

    In pattern k the coefficient columns are Φ_kj·∂r_k/∂p_k, the target's
    column times its row of Φ, so J_coef·Φ_kᵀ/‖Φ_k‖² is ∂r_k/∂p_k itself,
    up to a factor constant in k (a value scale).  No residual is evaluated.
    ``bj`` is the solve's :class:`~rietx.optimize.blocked.BlockJacobian`;
    the result is one entry per block, a column over that block's rows or
    ``None`` outside the subset, in ``skip``, and where Φ_k or the column is
    zero, so a gradient-free pattern is not counted as tested.  ``skip``
    is the patterns where an untied fit would hold the target, because the
    pattern cannot see it (WP-1301).  ``None`` altogether when a coefficient
    is not free, so its column is not in ``bj``.
    """
    index = {p: i for i, p in enumerate(free_paths)}
    cols = [index.get(p) for p in resolved.paths]
    if any(c is None for c in cols):
        return None
    out: list[np.ndarray | None] = [None] * bj.n_blocks
    for row, k in zip(resolved.phi, resolved.patterns, strict=True):
        norm = float(row @ row)
        if norm == 0.0 or k in skip:
            continue
        local = {int(c): i for i, c in enumerate(bj.col_maps[k])}
        col = bj.blocks[k][:, [local[c] for c in cols]] @ (row / norm)
        if np.any(col):
            out[k] = col[:, None]
    return out


def expression_target_columns(expressions, bj, free_paths: list[str],
                              values: dict[str, float], usable: list[bool],
                              skip: dict[str, frozenset[int]], scope=None
                              ) -> list[list[np.ndarray | None] | None]:
    """Each ``expression`` equation's own target column per pattern (WP-1964).

    :func:`target_columns` with the gradient in place of Φ.  In pattern h the
    free variables' columns are J_V = T·G, T the targets' columns and
    G[i, j] = ∂target_i/∂v_j at the answer (``values``) and the pattern's
    coordinates (:meth:`~rietx.params.expression.Expression.gradient`, exact).
    A variable may feed several targets (a θ shared by three cell edges), so
    the targets are recovered together, T = J_V·G⁺.  That needs one direction
    per target: a pattern where G has lower rank than the targets it carries
    gives none of them, as does one ``usable`` marks ``False`` (a variable
    there reaches a row no expression writes, so J_V ≠ T·G).  A target whose
    G row is zero (every variable it reads held) gets none either.  ``skip``
    is :func:`target_columns`'.  ``None`` for an equation with no free
    variable, whose target no column of θ moves.

    ``scope(h, path)`` names a variable's column in pattern h, and ``values``
    is keyed by that name: a per-pattern variable is a column per pattern,
    and its value there is that pattern's.  ``None`` names every variable by
    its own path, one shared column.
    """
    index = {p: i for i, p in enumerate(free_paths)}
    name = (lambda _h, p: p) if scope is None else scope
    cols = sorted({index[name(h, p)] for r in expressions for h in r.patterns
                   for p in r.paths if name(h, p) in index})
    out: list[list[np.ndarray | None] | None] = [
        [None] * bj.n_blocks
        if any(name(h, p) in index for h in r.patterns for p in r.paths) else None
        for r in expressions]
    where = {c: j for j, c in enumerate(cols)}
    for h in range(bj.n_blocks):
        if not usable[h]:
            continue
        rows, live = [], []
        for i, r in enumerate(expressions):
            if out[i] is None or h not in r.patterns:
                continue
            bindings = {n: values[name(h, p)]
                        for n, p in zip(r.variables, r.paths, strict=True)}
            bindings.update(r.constants[h])
            _, grad = r.expression.gradient(bindings, r.variables)
            g = np.zeros(len(cols))
            for p, d in zip(r.paths, grad, strict=True):
                if name(h, p) in index:
                    g[where[index[name(h, p)]]] += float(d)
            if np.any(g):
                rows.append(g)
                live.append(i)
        if not live:
            continue
        gmat = np.vstack(rows)
        if len(live) > len(cols):
            continue
        # Every target needs a direction of its own.  The cut is the linear
        # basis's (RANK_RTOL, √PINV_RCOND), on rows scaled to unit length so
        # two targets in different units (Å/K, °/K) are not read as one.  The
        # largest entry goes first, so a row of 1e-170s (an Einstein term at
        # θ/T ≈ 400) does not square to a zero norm.
        big = np.abs(gmat).max(axis=1)
        unit = gmat / big[:, None]
        length = np.linalg.norm(unit, axis=1)
        unit /= length[:, None]
        scale = big * length
        u, s, vt = lapack.svd(unit, full_matrices=False)
        if s[-1] <= RANK_RTOL * s[0]:
            continue
        local = {int(c): k for k, c in enumerate(bj.col_maps[h])}
        block = bj.blocks[h]
        jv = np.column_stack([block[:, local[c]] if c in local else np.zeros(block.shape[0])
                              for c in cols])
        # G = D·U with D the row scales, full row rank, so G⁺ = U⁺·D⁻¹; U⁺ is
        # read off the SVD the cut was made on, so the two cannot disagree
        targets = (jv @ ((vt.T / s) @ u.T)) / scale
        for a, i in enumerate(live):
            if h in skip.get(expressions[i].name, ()):
                continue
            if np.any(targets[:, a]):
                out[i][h] = targets[:, a][:, None]
    return out


def form_tests(resolved: list[ResolvedParametric], bj, resid: np.ndarray, n_data: int,
               free_paths: list[str], skip: dict[str, frozenset[int]], hold,
               expressions=(), values: dict[str, float] | None = None,
               usable: list[bool] | None = None, scope=None
               ) -> tuple[list[ParametricFormTest], ParametricFormReading | None]:
    """Each declaration's lack-of-fit test at the answer (WP-1325).

    A score test, read off the answer alone.  The alternative frees the
    target in each subset pattern (:func:`target_columns`, without ``skip``'s
    patterns) in place of the declaration's coefficients, and
    :func:`~rietx.optimize.blocked.added_columns_gain` says how much χ² one
    linear step toward it removes, every other column refitted.  Columns in
    ``hold`` (θ's indices) leave both sides, as a refit keeps a column on its
    bound.  The gain over χ²_red of the data rows of ``resid`` is ~χ²_k
    while the form holds, k the directions the alternative adds.  The
    denominator is the answer's own, the restricted estimate the textbook
    score test takes (Rao, C. R., 1948, *Proc. Camb. Phil. Soc.* **44**, 50).
    An earlier cut also divided by the Bérar-Lelann factor f², as an esd is
    inflated.  On equations that must hold any smooth truth, over three real
    ramps (f 1.2-3.6), none of 261 readings rejected with it and 12 of 242
    (5.0 %) without it (``docs/wp/1325-parametric-series.md`` § Measured: the
    form test out of sample).

    Measured on the ZrMo₂O₈ ramp (33 patterns), the gain was 0.98-1.04 of the
    χ² a full untied refit removed for the strong phase's equations and for all
    three equations together.  It was 0.89 and 1.36 for the weak phase's two, whose
    refits stop in different minima.  The verdict matched the refit's on all
    five equations.  It costs one Jacobian, 0.7-0.8 s against the refit's 41 s
    (``docs/wp/1325-measure/form_score.py``).  Its power is where, and as
    well as, a pattern measures the target: on synthetic ramps whose minor
    phase fades out or overlaps, a bent truth was rejected in 0 of 20 seeds,
    as by a full refit (``form_synthetic.py``).

    With two or more equations tested, each is read again with every other tested
    equation's targets freed (``ParametricFormTest.others_freed``), the gain with
    all swapped less the gain with the others swapped.  That reading is the
    equation's verdict, since it assumes nothing of the other equations' forms; the tied
    one assumes them right.  At the ZrMo₂O₈ ramp's three-equation answer the cubic
    line's freed gain was 575.3 against the 576.1 its own refit removed
    (``form_freed.py``).  Freed, two equations whose targets move the
    pattern alike can absorb each other's misfit and both pass.  So the gain
    with every equation swapped is read too, one joint reading for the fit, which
    names no equation because the data cannot say which is wrong.  A regression
    tests a term added last beside the overall test of the group the same way.

    ``expressions`` are the ``expression`` equations with a target (WP-1964),
    tested after the linear ones by the same readings: their target columns
    are :func:`expression_target_columns`' over ``values`` (each variable's
    value at the answer) and ``usable``, and the alternative drops the free
    variables no other expression reads, so a shared θ stays in it and keeps
    driving the other targets.  ``scope`` is
    :func:`expression_target_columns`', so a per-pattern variable counts as
    a column per pattern here too.

    Returns the tests in declaration order, the linear equations first, and
    the joint reading, ``None`` unless two or more equations were tested.
    """
    rd = resid[:n_data]
    scale = float(rd @ rd) / max(n_data - len(free_paths), 1)    # χ²_red
    index = {p: i for i, p in enumerate(free_paths)}
    expressions = list(expressions)
    declared = [*resolved, *expressions]
    tested = [target_columns(r, bj, free_paths, skip.get(r.name, frozenset()))
              for r in resolved]
    if expressions:
        tested += expression_target_columns(
            expressions, bj, free_paths, values or {},
            [True] * bj.n_blocks if usable is None else usable, skip, scope=scope)
    # an expression's alternative drops only the variables no other one reads
    name = (lambda _h, p: p) if scope is None else scope
    columns_of = [list(dict.fromkeys(name(h, p) for h in r.patterns for p in r.paths))
                  for r in expressions]
    readers = Counter(q for qs in columns_of for q in qs)
    # the held side is one projection for every alternative tested here
    null = None
    readings: list[ParametricFormReading | None] = []
    swaps: list[tuple[list[np.ndarray | None], list[int]] | None] = []
    gains: dict[int, tuple[float, int]] = {}
    counts = []
    for i, (r, cols) in enumerate(zip(declared, tested, strict=True)):
        counts.append(0 if cols is None else sum(c is not None for c in cols))
        if cols is None:
            readings.append(None)
            swaps.append(None)
            continue
        if null is None:
            null = held_projection(bj, resid, hold)
        drop = ([index[p] for p in r.paths] if i < len(resolved) else
                [index[q] for q in columns_of[i - len(resolved)]
                 if q in index and readers[q] == 1])
        swaps.append((cols, drop))
        gains[i] = added_columns_gain(bj, resid, cols, drop, hold, null=null)
        readings.append(_reading(*gains[i], scale))
    # each equation again with every other tested equation's targets freed: the gain
    # with all of them swapped, less the gain with only the others swapped
    freed: list[ParametricFormReading | None] = [None] * len(declared)
    joint = None
    live = [i for i, s in enumerate(swaps) if s is not None]
    if len(live) >= 2:
        every = added_columns_gain(bj, resid, *_stacked(swaps, live, bj.n_blocks),
                                   hold, null=null)
        joint = _reading(*every, scale)
        for i in live:
            others = [k for k in live if k != i]
            # one other equation swapped alone is that equation's tied alternative,
            # already projected above
            rest = (gains[others[0]] if len(others) == 1 else
                    added_columns_gain(bj, resid, *_stacked(swaps, others, bj.n_blocks),
                                       hold, null=null))
            freed[i] = _reading(every[0] - rest[0], every[1] - rest[1], scale)
    # the verdict assumes nothing of the other equations: freed where there are
    # others, and with none the two readings are one test
    verdicts = [None if v is None else v.rejected
                for v in (o if o is not None else t for t, o in zip(readings, freed,
                                                                    strict=True))]
    rejected = [r.name for r, v in zip(declared, verdicts, strict=True) if v]
    out = [ParametricFormTest(
        equation=r.name, target=r.target, n_patterns=n_patterns, n_subset=len(r.patterns),
        rejected=verdict, tied=tied, others_freed=other,
        # a rejected equation's misfit has moved the answer every reading steps from
        provisional_on=[] if tied is None else [n for n in rejected if n != r.name])
        for r, n_patterns, tied, other, verdict in zip(declared, counts, readings, freed,
                                                       verdicts, strict=True)]
    return out, joint


def _stacked(swaps, which: list[int], n_blocks: int
             ) -> tuple[list[np.ndarray | None], list[int]]:
    """The alternative that swaps every equation in ``which``: each block's target
    columns side by side, and every such equation's coefficients dropped."""
    extra: list[list[np.ndarray]] = [[] for _ in range(n_blocks)]
    drop: list[int] = []
    for i in which:
        cols, d = swaps[i]
        for h, c in enumerate(cols):
            if c is not None:
                extra[h].append(c)
        drop += d
    return [np.hstack(e) if e else None for e in extra], drop


def _reading(gain: float, dof: int, scale: float) -> ParametricFormReading:
    """One reading from an alternative's gain and directions.  Fewer directions
    than none is nothing to test, which the schema spells 0, and a gain a
    difference of projections puts a rounding below zero is none."""
    dof = max(int(dof), 0)
    statistic = cut = rejected = p_value = None
    if dof > 0 and np.isfinite(scale) and scale > 0.0:
        from scipy.stats import chi2

        statistic = max(float(gain), 0.0) / scale
        cut = float(chi2.ppf(FORM_TEST_LEVEL, dof))
        rejected = statistic > cut
        p_value = float(chi2.sf(statistic, dof))
    return ParametricFormReading(dof=dof, statistic=statistic, cut=cut,
                                 rejected=rejected, p_value=p_value)
