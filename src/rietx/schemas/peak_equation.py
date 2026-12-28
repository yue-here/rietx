"""A peak equation: a term on each reflection's width or position, or a factor on
its intensity, written in the reflection's indices and angle (WP-2107).

``Phase.peak_equations`` and ``Instrument.peak_equations`` hold them.  A phase's
equation may read the reflection (``h``, ``k``, ``l``, ``m``, ``d``) and its
angle (``theta``, ``two_theta``); the instrument's reads the angle alone and
moves every phase's peaks.  The expression is written in the grammar of
:mod:`rietx.params.expression`, and its coefficients are ordinary parameters at
``phases.<i>.peak_equations.<j>.<name>`` and ``instrument.peak_equations.<j>.
<name>``, so they take bounds, holds, ties and esds like any other entry.

The first five targets add where the built-in terms add (root ``CLAUDE.md``,
Instrument ⊕ sample profile split): a Lorentzian FWHM adds, a Gaussian FWHM adds
in quadrature, a Gaussian FWHM² adds beside Caglioti's U, V and W, a shift adds
to the position, and an intensity factor multiplies.  The sixth, the
instrument's ``tail_extent``, is the signed length m of a one-sided exponential
the line is convolved with (WP-2351, ``model/profiles/tail.py``).  Every value
is per reflection, so a reflection is the unit the equation is single-valued
on: the compile evaluates it on every image of the reflection's Laue orbit and
refuses a disagreement (``model.peak_equations``).

A peak equation may also call a table of one variable by its name, as in
``G(two_theta)`` (WP-2155).  The table is a :class:`Table1D` held in the
``tables`` mapping of the same instrument or phase, so two equations on one
phase can read one table, and it is stored, saved and hashed with its holder.
"""

from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import Field, model_validator

from .._nearmiss import did_you_mean
from .common import Base, Parameter

#: target → the unit its value carries.  ``gauss_fwhm`` adds in quadrature,
#: ``gauss_fwhm_squared`` is a signed term of Γ_G², ``intensity_factor`` is
#: a pure number multiplying the reflection's intensity, and ``tail_extent``
#: is the signed extent m of a one-sided exponential tail (m < 0 tails to low
#: angle; WP-2351).
PEAK_TARGETS: dict[str, str] = {
    "lor_fwhm": "deg",
    "gauss_fwhm": "deg",
    "gauss_fwhm_squared": "deg^2",
    "shift": "deg",
    "intensity_factor": "1",
    "tail_extent": "deg",
}
PeakTarget = Literal["lor_fwhm", "gauss_fwhm", "gauss_fwhm_squared", "shift",
                     "intensity_factor", "tail_extent"]

#: the targets an instrument-level equation may take: it acts on every
#: phase's peaks and reads no reflection, so a position and the line's
#: one-sided tail are the instrument's (WP-2351, ruled 2026-12-15: the tail's
#: extent is an equation target, not a profile field)
INSTRUMENT_TARGETS = frozenset({"shift", "tail_extent"})
#: the targets only an instrument-level equation may take: a tail is drawn by
#: the instrument's optics and specimen geometry, one law for every phase
INSTRUMENT_ONLY_TARGETS = frozenset({"tail_extent"})

#: the names a peak equation binds to the reflection it is evaluated on:
#: Miller indices, multiplicity, d (Å), the Bragg angle θ in radians, 2θ in
#: degrees where the peak sits before the phase's equations act, and the
#: emission line's λ in Å (WP-2152), so each line's image reads its own
REFLECTION_NAMES = ("h", "k", "l", "m", "d", "theta", "two_theta", "wavelength")
#: the names an instrument-level equation may read.  ``wavelength`` is not one:
#: the instrument's shift is also evaluated at angles no emission line owns
#: (the window the reflections are generated over), so λ has no value there
INSTRUMENT_NAMES = frozenset({"theta", "two_theta"})
#: the names a condition may read: integers frozen for the stage, so the
#: branch a reflection takes cannot change during a solve
CONDITION_NAMES = frozenset({"h", "k", "l", "m"})
#: the grammar's functions that read a reflection's orbit or direction
REFLECTION_FUNCTIONS = frozenset({"orbit_mean", "harmonic"})

_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _walk(node):
    """Every node of an expression tree, root first."""
    from ..params import expression as ex
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, ex.Neg | ex.Not):
            stack.append(n.arg)
        elif isinstance(n, ex.BinOp | ex.Compare | ex.BoolOp):
            stack.extend((n.right, n.left))
        elif isinstance(n, ex.Call):
            stack.extend(reversed(n.args))


def harmonic_args(call) -> tuple[int, int]:
    """``(l, n)`` of a ``harmonic(l, n)`` call, or raise.

    Both are integer literals, ``n`` may carry a sign, ``l`` is even and at
    least 2, and |n| ≤ l.  An odd degree is odd under inversion, so no powder
    pattern measures it, and degree 0 is a constant.
    """
    from ..params import expression as ex

    degree, n = (ex._int_literal(a) for a in call.args)
    if degree is None or n is None:
        raise ValueError("harmonic(l, n) takes two integer literals, as in "
                         "harmonic(4, 0) or harmonic(4, -4)")
    if degree < 2 or degree % 2 or abs(n) > degree:
        raise ValueError(
            f"harmonic({degree}, {n}): l is even and at least 2, and |n| is at "
            "most l. A powder pattern obeys Friedel's law, so an odd degree "
            "cannot be measured, and degree 0 is a constant")
    return degree, n


class Table1D(Base):
    """A table of one variable a peak equation calls by its name (WP-2155).

    ``nodes`` are the argument's values, strictly increasing, and ``values``
    the table's value at each, at least two of each and as many of one as of
    the other.  Between two nodes the table is the straight line through
    them, and outside the nodes it holds the end value.  Its derivative is
    the slope of the segment the argument is in, 0 outside, so a coefficient
    inside the argument has an exact derivative.

    The units are the caller's: a table read as ``G(two_theta)`` has its
    nodes in degrees 2θ, and its values in whatever unit the equation
    multiplies them by.  The table is held in ``Instrument.tables`` or
    ``Phase.tables`` under the name an equation calls it by, and is fixed
    data: nothing in it refines.

    Attributes
    ----------
    nodes
        The points where the table is given, strictly increasing. Their unit is that
        of the quantity the equation looks up, such as degrees 2θ.
    values
        The table's value at each node. Between nodes it follows a straight line,
        and outside them it keeps the end value.
    """

    nodes: list[float]
    values: list[float]

    @model_validator(mode="after")
    def _a_table_is_well_formed(self) -> "Table1D":
        n, m = len(self.nodes), len(self.values)
        if n != m:
            raise ValueError(
                f"table: {n} nodes and {m} values; give one value per node")
        if n < 2:
            raise ValueError(
                f"table: {n} node{'s' if n != 1 else ''}; a table needs at least "
                "two, since it is interpolated between them")
        for what, xs in (("node", self.nodes), ("value", self.values)):
            bad = next((i for i, x in enumerate(xs) if not math.isfinite(x)), None)
            if bad is not None:
                raise ValueError(
                    f"table: {what} {bad} is {xs[bad]!r}; every node and value is "
                    "a finite number")
        bad = next((i for i in range(1, n) if not self.nodes[i] > self.nodes[i - 1]),
                   None)
        if bad is not None:
            raise ValueError(
                f"table: the nodes do not increase at {bad} ({self.nodes[bad - 1]!r} "
                f"then {self.nodes[bad]!r}); the nodes are strictly increasing")
        return self


class PeakEquation(Base):
    """A term on each reflection's peak, written as an equation.

    ``target`` names what the value is added to, or multiplies:

    * ``lor_fwhm`` (° 2θ) adds to the Lorentzian FWHM, as ``lor_size`` does;
    * ``gauss_fwhm`` (° 2θ) adds to the Gaussian FWHM in quadrature;
    * ``gauss_fwhm_squared`` (deg²) is a signed term added to Γ_G² where
      Caglioti's U, V and W add;
    * ``shift`` (° 2θ) adds to the peak position;
    * ``intensity_factor`` (1) multiplies the reflection's intensity;
    * ``tail_extent`` (° 2θ, signed, instrument only) is the extent m of a
      one-sided exponential truncated at 0.001 that the line is convolved
      with, read at the reflection's drawn 2θ; m < 0 puts the tail on the
      low-angle side, where transparency and a footprint put it, and m = 0 is
      no tail (WP-2351, ``model/profiles/tail.py``).

    ``expression`` reads the coefficients by name and the reflection through
    ``h``, ``k``, ``l``, ``m`` (multiplicity), ``d`` (Å), ``theta`` (the Bragg
    angle, radians, so ``tan(theta)`` works), ``two_theta`` (degrees, where
    the peak sits before the phase's equations act) and ``wavelength`` (Å, the
    emission line the peak is drawn at).  ``wavelength`` writes a size term
    once, as ``y*wavelength/cos(theta)``, for patterns at several wavelengths.
    ``orbit_mean(x)``
    averages ``x`` over the reflection's Laue orbit, and ``harmonic(l, n)`` is
    the symmetrised spherical harmonic K_l^n of the reflection's direction.  A
    condition inside ``if(...)`` may read only ``h``, ``k``, ``l`` and ``m``,
    which cannot change during a solve.

    ``coefficients`` maps each name the expression reads beyond the reflection
    to its :class:`Parameter`.  A coefficient the expression does not read is
    refused, since it would be a parameter that moves nothing.

    A name called with one argument that is not one of the grammar's
    functions, as in ``G(two_theta)``, reads the :class:`Table1D` of that name
    in the ``tables`` of the instrument or phase holding the equation.  The
    holder refuses a name it holds no table for.

    Attributes
    ----------
    target
        What the equation changes on each peak. ``lor_fwhm`` and ``gauss_fwhm`` add
        to its width and ``shift`` moves it, in degrees 2θ. ``gauss_fwhm_squared``
        adds to the square of its Gaussian width, in degrees squared, and may be
        negative. ``intensity_factor`` multiplies its intensity. ``tail_extent``
        gives it a one-sided tail in degrees 2θ, on an instrument only.
    expression
        The formula, as text. It can use the reflection's ``h``, ``k``, ``l``, ``m``
        (multiplicity), ``d`` (Å), ``theta`` (radians), ``two_theta`` (degrees) and
        ``wavelength`` (Å), the names in ``coefficients``, and a table, as
        ``G(two_theta)``.
    coefficients
        The parameter behind each other name in the formula. Each can be refined.
        Empty where the formula has none.
    """

    target: PeakTarget
    expression: str
    coefficients: dict[str, Parameter] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _expression_reads_its_coefficients(self) -> "PeakEquation":
        from ..params import expression as ex

        for name in self.coefficients:
            if not _IDENT.fullmatch(name):
                raise ValueError(
                    f"peak equation coefficient {name!r}: a name is letters, "
                    "digits and underscores, starting with a letter")
            if name in REFLECTION_NAMES:
                raise ValueError(
                    f"peak equation coefficient {name!r}: that name is the "
                    f"reflection's ({', '.join(REFLECTION_NAMES)}); call the "
                    "coefficient something else")
            if name == "scale":
                raise ValueError(
                    "peak equation coefficient 'scale': a path ending in "
                    "'.scale' is a phase scale to a joint fit's sharing rule; "
                    "call the coefficient something else")
            if name in ex.RESERVED:
                raise ValueError(
                    f"peak equation coefficient {name!r}: that name is the "
                    "grammar's own; call the coefficient something else")
        try:
            with ex.reading(lambda path, name: (
                    "a peak equation reads its own coefficients and the "
                    f"reflection's names; declare {name!r} in `coefficients` and "
                    "write that")):
                tree = ex.parse(self.expression, tables=ex.ANY_TABLE)
        except ex.ExpressionError as exc:
            raise ValueError(f"peak equation {self.target}: {exc}") from None
        used = ex.names_in(tree)
        known = set(self.coefficients) | set(REFLECTION_NAMES)
        for name in used:
            if name not in known:
                hint = did_you_mean(name, known)
                raise ValueError(
                    f"peak equation {self.target}: {name!r} is neither a "
                    f"coefficient nor a reflection name"
                    + (f"; {hint}" if hint else "")
                    + f". The reflection names are {', '.join(REFLECTION_NAMES)}, "
                    "and a coefficient is declared in `coefficients`")
        unused = [c for c in self.coefficients if c not in used]
        called = {n.func for n in _walk(tree) if isinstance(n, ex.TableCall)}
        both = [c for c in unused if c in called]
        if both:
            raise ValueError(
                f"peak equation {self.target}: {both[0]!r} names both a "
                f"coefficient and a table, and {both[0]}(...) calls the table; "
                "call one of them something else")
        if unused:
            raise ValueError(
                f"peak equation {self.target}: the coefficient"
                f"{'s' if len(unused) > 1 else ''} {', '.join(map(repr, unused))} "
                "is not read by the expression, so it would move nothing")
        for node in _walk(tree):
            if isinstance(node, ex.Compare):
                moving = [n for n in ex.names_in(node) if n not in CONDITION_NAMES]
                calls = [c.func for c in _walk(node) if isinstance(c, ex.Call)
                         and c.func in REFLECTION_FUNCTIONS]
                if moving or calls:
                    what = ", ".join(map(repr, moving + [f"{c}()" for c in calls]))
                    raise ValueError(
                        f"peak equation {self.target}: the condition "
                        f"{ex.to_text(node)!r} reads {what}, which can change "
                        "during a solve and would switch a reflection's branch "
                        "with a jump in the residual. A condition may read only "
                        "h, k, l and m, which are frozen for the stage")
            if isinstance(node, ex.Call) and node.func == "harmonic":
                harmonic_args(node)
            if isinstance(node, ex.Call) and node.func == "orbit_mean":
                inner = [c for c in _walk(node.args[0]) if isinstance(c, ex.Call)
                         and c.func == "orbit_mean"]
                if inner:
                    raise ValueError(
                        f"peak equation {self.target}: orbit_mean() inside "
                        "orbit_mean() averages a value that is already the same "
                        "on every image; write it once")
        return self

    def reads(self) -> tuple[str, ...]:
        """The reflection names the expression reads, in first-use order."""
        from ..params import expression as ex
        return tuple(n for n in ex.names_in(ex.parse(self.expression,
                                                     tables=ex.ANY_TABLE))
                     if n in REFLECTION_NAMES)

    def functions(self) -> frozenset[str]:
        """The reflection functions the expression calls."""
        from ..params import expression as ex
        return frozenset(n.func for n in _walk(ex.parse(self.expression,
                                                        tables=ex.ANY_TABLE))
                         if isinstance(n, ex.Call) and n.func in REFLECTION_FUNCTIONS)

    def table_names(self) -> tuple[str, ...]:
        """The tables the expression calls, in first-call order (WP-2155)."""
        from ..params import expression as ex
        out: dict[str, None] = {}
        for n in _walk(ex.parse(self.expression, tables=ex.ANY_TABLE)):
            if isinstance(n, ex.TableCall):
                out[n.func] = None
        return tuple(out)


def check_tables(equations: list[PeakEquation], tables: dict, level: str) -> None:
    """Refuse a table name a level cannot carry, or a call to one it lacks.

    A table's name is a name the grammar can call: letters, digits and
    underscores, and none of the grammar's own words or the reflection's
    names.  It may not also be a coefficient's name on the level, since
    ``G`` and ``G(x)`` would then read two things.  Every table an equation
    calls is held by the level (WP-2155).
    """
    from ..params import expression as ex

    for name in tables:
        if not _IDENT.fullmatch(name):
            raise ValueError(
                f"{level} table {name!r}: a name is letters, digits and "
                "underscores, starting with a letter")
        if name in ex.RESERVED or name in REFLECTION_NAMES:
            raise ValueError(
                f"{level} table {name!r}: that name is the grammar's or the "
                "reflection's own; call the table something else")
    for i, eq in enumerate(equations):
        clash = sorted(set(eq.coefficients) & set(tables))
        if clash:
            raise ValueError(
                f"{level} peak_equations.{i}: {clash[0]!r} names both a "
                "coefficient and a table; call one of them something else")
        for name in eq.table_names():
            if name not in tables:
                hint = did_you_mean(name, list(tables) + list(ex.FUNCTIONS))
                held = ", ".join(map(repr, tables)) if tables else "none"
                raise ValueError(
                    f"{level} peak_equations.{i} ({eq.target}): {name}() is "
                    f"neither a function nor a table this {level} holds"
                    + (f"; {hint}" if hint else "")
                    + f". The {level}'s tables are {held}; a table is declared "
                    f"in the {level}'s `tables`, before an equation that calls it")


def check_level(equations: list[PeakEquation], level: str,
                field_names=()) -> None:
    """Refuse a list a level cannot carry.

    ``level`` is ``"phase"`` or ``"instrument"``.  Each level holds at most
    one equation per target, since a sum goes in one expression.  The
    instrument's takes ``shift`` and ``tail_extent`` and reads only the
    angle, because it acts on every phase's peaks and a reflection's indices
    belong to a phase.  A phase's refuses ``tail_extent``: the tail is the
    instrument's, one law for every phase (WP-2351).

    ``field_names`` are the level's own fields.  A coefficient named after one
    is refused, because fnmatch's ``*`` crosses dots: a plan's
    ``phases.*.lor_size`` would match ``phases.0.peak_equations.0.lor_size``
    and free the coefficient unasked.  ``scale`` is the case the joint fit's
    sharing rule adds (:class:`PeakEquation`).
    """
    seen: set[str] = set()
    for i, eq in enumerate(equations):
        clash = sorted(set(eq.coefficients) & set(field_names))
        if clash:
            raise ValueError(
                f"{level} peak_equations.{i}: the coefficient {clash[0]!r} is "
                f"named after a {level} field, so a plan's glob for that field "
                f"(as in '{'phases.*' if level == 'phase' else 'instrument'}."
                f"{clash[0]}') would free it too; call it something else")
        if eq.target in seen:
            raise ValueError(
                f"{level} peak_equations: two equations on {eq.target!r}. Each "
                "target takes one equation per level; write a sum as one "
                "expression")
        seen.add(eq.target)
        if level != "instrument":
            if eq.target in INSTRUMENT_ONLY_TARGETS:
                raise ValueError(
                    f"{level} peak_equations.{i}: target {eq.target!r} belongs "
                    "to the instrument. A tail is drawn by the optics and the "
                    "specimen's geometry, one law for every phase; put it on "
                    "Instrument.peak_equations")
            continue
        if eq.target not in INSTRUMENT_TARGETS:
            raise ValueError(
                f"instrument peak_equations.{i}: target {eq.target!r} belongs to "
                "a phase. The instrument's equation takes 'shift' or "
                "'tail_extent' only, and a width or intensity term goes on "
                "Phase.peak_equations")
        hkl = [n for n in eq.reads() if n not in INSTRUMENT_NAMES]
        calls = sorted(eq.functions())
        if hkl or calls:
            what = ", ".join([*map(repr, hkl), *(f"{c}()" for c in calls)])
            raise ValueError(
                f"instrument peak_equations.{i}: the expression reads {what}, "
                "which belong to a phase's reflections. The instrument's "
                "equation reads theta and two_theta only; an equation in hkl "
                "or wavelength goes on Phase.peak_equations")
