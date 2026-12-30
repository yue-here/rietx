"""``Phase.modulation``: an incommensurate phase's modulation vector (WP-2420).

Profile only.  A phase that declares a modulation gains satellites at H + m·q
as reflection rows, and the free components of q refine with the cell.  Nothing
here describes *what* is modulated: no wave, amplitude or superspace group is
stored, and no structure factor reads this module.  A Pawley fit puts intensity
on the rows.

The stored form (ruled on yue-here/rietx#678, 2026-12-22)
---------------------------------------------------------
* :class:`Modulation` holds a **list** of :class:`ModulationVector`\\ s, as the
  msCIF ``_cell_wave_vector`` loop does.  **More than one is refused by name**
  (``MODULATION_MORE_THAN_ONE_VECTOR``): nothing in rietx computes the mixed
  satellites q1 ± q2.  Domains that each carry one vector of a star are one
  vector here, whose star the reflection list generates; one crystal carrying
  two has mixed satellites as well, and is what the refusal is about.
* A vector is a declared line and its three components ``qx``, ``qy``, ``qz``,
  each a :class:`~rietx.schemas.common.Parameter` holding the value itself in
  units of a*, b*, c* (the maintainer's ruling on the names, #2528,
  2026-12-24).  The line says which of them move: on ``"(1/2,0,γ)"`` ``qx`` is
  exactly ½, ``qy`` exactly 0 and ``qz`` free; on ``"(α,α,0)"`` ``qy`` is tied
  to ``qx``, as ``cell.b`` is to ``cell.a`` in a tetragonal cell.
  :func:`component_rules` reads that off the line in fractions, so no exact
  component is ever read from a stored float.
* ``satellite_orders`` declares which orders |m| get rows, both signs taken.
  It is a choice of *reflections*, as a 2θ range is, and says nothing about a
  wave.  It has **no default**: the cut in |m| is what makes a powder indexing
  unique, and it is chosen per pattern (Dušek, M., Petříček, V., Wunschel, M.,
  Dinnebier, R. E. & van Smaalen, S. (2001). *J. Appl. Cryst.* **34**, 398,
  p. 399).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache

import numpy as np
from pydantic import Field, field_validator, model_validator

from .common import Base, Mode, Parameter, phase_modes

#: The three components, in the order of a*, b*, c*.
COMPONENTS = ("qx", "qy", "qz")

#: The parameter-table family of a modulation vector's components: the stored
#: form's own dot-path, which the table, the forward model, the preset cell
#: stages and the help registry all read from here.
Q_GLOB = "phases.*.modulation.vectors.*.q*"

#: Furthest a stored component of q may be, in reciprocal lattice units, from
#: the value its line gives it, before the vector is refused.  The component is
#: built from the line and never read, so this decides which typed decimals are
#: the line's fraction: 0.33333 is 1/3 and 0.3333 is not.  Two components
#: rounded to five decimals can miss a tie of factor n by (n + 1) · 0.5e-5, so
#: 2e-5 passes every such pair up to a factor of 3.  The value is a hair above
#: it, because a miss can be exactly 2e-5 and round-off would then decide.  A
#: component given this far off moves its satellites by at most
#: λ·m·2e-5·a*/cos θ in 2θ, and two together by up to twice that.
#: *(Chosen: WP-2420, 2026-12-28 — five typed decimals are enough and four of a
#: third are not.)*
LINE_COMPONENT_TOL = 2.001e-5


@dataclass(frozen=True)
class ComponentRule:
    """How a line gives one component: const + Σ coeff · (another component).

    No ``terms`` is an exact component.  A free component has no rule.
    """

    const: Fraction
    terms: tuple[tuple[str, Fraction], ...] = ()

    def value(self, free: dict[str, float]) -> float:
        out = float(self.const)
        for name, coeff in self.terms:
            out += float(coeff) * free[name]
        return out

    def __str__(self) -> str:
        text = "" if self.const == 0 and self.terms else str(self.const)
        for name, coeff in self.terms:
            size = "" if abs(coeff) == 1 else f"{abs(coeff)}·"
            sign = "-" if coeff < 0 else "+" if text else ""
            text += (f" {sign} " if text else sign) + size + name
        return text


@lru_cache(maxsize=256)
def component_rules(line: str) -> dict[str, ComponentRule | None]:
    """Each component of ``line``: ``None`` where it is free, else its rule.

    With q = q_r + Σ_j λ_j f_j, component c is q_r[c] + Σ_j λ_j f_j[c].  A
    component no letter reaches is exact.  Taken in the order x, y, z, one
    whose column of f is independent of those before it is free, so there are
    as many free components as letters; any later one is an exact affine
    function of them.
    """
    vec = _line(line)
    columns = [tuple(Fraction(f[c]) for f in vec.free) for c in range(3)]
    rules: dict[str, ComponentRule | None] = {}
    free: list[int] = []
    for c, name in enumerate(COMPONENTS):
        if not any(columns[c]):
            rules[name] = ComponentRule(vec.rational[c])
            continue
        coeffs = _combination(columns[c], [columns[i] for i in free])
        if coeffs is None:
            rules[name] = None
            free.append(c)
            continue
        const = vec.rational[c] - sum(
            (a * vec.rational[i] for a, i in zip(coeffs, free, strict=True)), Fraction(0))
        rules[name] = ComponentRule(const, tuple(
            (COMPONENTS[i], a) for a, i in zip(coeffs, free, strict=True) if a))
    return rules


def _combination(target, columns) -> list[Fraction] | None:
    """The exact a_i with ``target`` = Σ a_i ``columns``[i] (independent
    columns), or ``None`` where there are none."""
    from ..crystallography.superspace.operators import _solve_exact

    if not columns:
        return None
    sol = _solve_exact([[col[j] for col in columns] + [target[j]]
                        for j in range(len(target))], len(columns))
    return None if sol is None else [Fraction(x) for x in sol]


def component_parameters(base: str, phase) -> list:
    """``(path, Parameter, rule)`` for qx, qy and qz of ``phase``'s modulation.

    ``path`` is under ``base`` (``"phases.0"``) and ``rule`` is ``None`` for a
    free component.  Its terms name paths, as the table's ties do.  Empty for a
    phase that declares no modulation.  A stored value that disagrees with the
    line is refused here, because an edit in place skips the schema's check.
    """
    mod = getattr(phase, "modulation", None)
    if mod is None:
        return []
    vec = mod.vector
    where = f"{base}.modulation.vectors.0"
    vec._check_components(where)
    out = []
    for name, rule in component_rules(vec.line).items():
        if rule is not None:
            rule = ComponentRule(rule.const, tuple(
                (f"{where}.{source}", coeff) for source, coeff in rule.terms))
        out.append((f"{where}.{name}", getattr(vec, name), rule))
    return out


def _refused(*, code: str, level: str, message: str) -> ValueError:
    """The ``ValueError`` a modulation refusal raises: ``"CODE: message"``.

    ``code`` and ``level`` are keywords so the tree's diagnostic walk reads
    them at every raise site (``docs/reference_pages.diagnostic_index``); a
    refusal is always ``level="error"``.
    """
    if level != "error":
        raise ValueError(f"a modulation refusal is an error, not {level!r}")
    return ValueError(f"{code}: {message}")


def _line(text):
    from ..crystallography.superspace.operators import ModulationLine

    return ModulationLine.parse(text)


class ModulationVector(Base):
    """One modulation vector: a declared line and the components of q on it.

    ``line`` is the line in the conventional reciprocal basis, spelled with a
    letter for what may move: ``"(0,0,γ)"``, ``"(1/2,0,γ)"``, ``"(α,α,0)"``.
    It is stored as :meth:`~rietx.crystallography.superspace.
    ModulationLine.label` spells it, so two spellings of one line store one
    document.

    ``qx``, ``qy`` and ``qz`` are the components of q in units of a*, b* and
    c*, each a :class:`~rietx.schemas.common.Parameter` holding the value
    itself.  Give the free ones: ``ModulationVector(line="(1/2,0,γ)",
    qz=Parameter(value=0.2496, vary=True))``.  The others follow from the line
    and may be left out: an exact one (``qx`` here is ½) cannot move, and a
    tied one (``qy`` = ``qx`` on ``"(α,α,0)"``) moves with its source.  A given
    value that disagrees with the line is refused.  On ``"(1-γ,0,0)"`` it is
    ``qx`` itself that is set and refined, not γ.

    A free component refines as a cell length does: a ``fit()`` that names no
    plan refines it where ``vary=True``; the cell stage of every preset plan
    refines it unless ``vary=False``; and :meth:`~rietx.Refinement.hold` keeps
    it fixed.  A tied or an exact one takes no setting of its own, as ``b`` of
    a tetragonal cell takes none.

    Attributes
    ----------
    line
        The line q lies on, in the conventional reciprocal basis: a letter for
        what may move and a fraction for what is exact, as in ``"(1/2,0,γ)"``.
    """

    line: str
    # None only until the validator below fills in what the line gives
    qx: Parameter = Field(default=None)
    qy: Parameter = Field(default=None)
    qz: Parameter = Field(default=None)

    @field_validator("line", mode="before")
    @classmethod
    def _canonical_line(cls, value):
        try:
            # twice, because the label of (β,α+β,α) reads its letters in a new
            # order, and only the label of that reading reads back as itself
            return _line(_line(value).label()).label()
        except (TypeError, ValueError) as exc:
            if "more than one modulation vector" in str(exc):
                raise _refused(
                    code="MODULATION_MORE_THAN_ONE_VECTOR", level="error", message=(
                        f"line={value!r} spells more than one modulation vector. "
                        "Give one vector on its own line. Modulation holds one "
                        "vector for now, because the mixed satellites q1 ± q2 of "
                        "a second one are not computed")) from None
            raise ValueError(
                f"{cls.__name__}: line={value!r} is not a modulation vector "
                f"with a free direction ({exc}). Spell it with a parameter letter "
                "per free direction, for example '(0,0,γ)' or '(1/2,0,γ)'; a fully "
                "commensurate k with no refinable part is "
                "Phase.propagation_vector") from None

    @model_validator(mode="before")
    @classmethod
    def _null_is_left_out(cls, data):
        """A document may write the schema's own default, ``"qy": null``."""
        if isinstance(data, dict):
            return {k: v for k, v in data.items()
                    if not (v is None and k in COMPONENTS)}
        return data

    @field_validator(*COMPONENTS, mode="before")
    @classmethod
    def _is_a_parameter(cls, value, info):
        if not isinstance(value, (Parameter, dict)):
            raise ValueError(
                f"{cls.__name__}: {info.field_name} = {value!r} is not a Parameter. "
                "Pass Parameter(value=..., vary=True) for a component that refines. "
                "An exact component goes into the line, as in '(1/2,0,γ)', and is left "
                "out here; a fully commensurate k is Phase.propagation_vector")
        return value

    @model_validator(mode="after")
    def _components_follow_the_line(self) -> ModulationVector:
        """Fill in what the line gives, and refuse a value it contradicts."""
        rules = component_rules(self.line)
        missing = [n for n, rule in rules.items()
                   if rule is None and self.__dict__.get(n) is None]
        if missing:
            raise ValueError(
                f"{type(self).__name__}: {_listed(missing)} "
                f"{'is' if len(missing) == 1 else 'are'} missing. The line "
                f"{self.line} leaves {_listed([n for n, r in rules.items() if r is None])} "
                f"free, and a free component has no default. Pass "
                f"{missing[0]}=Parameter(value=..., vary=True)")
        for name, rule in rules.items():
            if rule is None and not math.isfinite(getattr(self, name).value):
                raise ValueError(f"{type(self).__name__}: {name} is not finite")
        free = self._free_values()
        for name, rule in rules.items():
            if self.__dict__.get(name) is None:
                self.__dict__[name] = Parameter(value=rule.value(free))
        self._check_components()
        return self

    def _free_values(self) -> dict[str, float]:
        return {n: float(getattr(self, n).value)
                for n, rule in component_rules(self.line).items() if rule is None}

    def _check_components(self, where: str | None = None) -> None:
        """Refuse a stored component the line contradicts, naming both.

        The parameter table builds an exact component from the line and a tied
        one from its source, as it builds ``b`` from ``a`` on a cubic cell, so
        a stored value further off than :data:`LINE_COMPONENT_TOL` would be
        dropped in silence.  Asked where the vector is built and again by the
        table and the compile, because a value can be edited in between.
        ``where`` names the vector in the message.
        """
        free = self._free_values()
        for name, rule in component_rules(self.line).items():
            if rule is None:
                continue
            stored, target = float(getattr(self, name).value), rule.value(free)
            if abs(stored - target) <= LINE_COMPONENT_TOL:
                continue
            head = f"{where or type(self).__name__}: the line {self.line} "
            if rule.terms:
                given = ", ".join(f"{n} = {free[n]:.10g}" for n, _ in rule.terms)
                raise ValueError(
                    f"{head}makes {name} = {rule}, which is {target:.10g} at {given}, "
                    f"but {name} = {stored:.10g} is given. Leave {name} out of a new "
                    f"{type(self).__name__}, or give it its own letter in the line. "
                    "Refinement.set_values moves a tied component with its source")
            raise ValueError(
                f"{head}holds {name} at exactly {rule}, but {name} = {stored:.10g} is "
                f"given. Leave {name} out of a new {type(self).__name__}, or put its "
                "value in the line: a fraction to keep it exact, or a letter to refine it")

    def vector(self):
        """The line as a superspace :class:`~rietx.crystallography.superspace.
        ModulationLine` (q_r exact, the free directions integer)."""
        return _line(self.line)

    def values(self) -> tuple[float, ...]:
        """The value of each letter of the line, in its order: what
        :func:`~rietx.crystallography.satellites.satellite_rows` takes as
        ``lambdas``.  On ``"(1-γ,0,0)"`` with ``qx`` = 0.69 it is (0.31,)."""
        self._check_components()
        vec = self.vector()
        free = self._free_values()
        axes = [COMPONENTS.index(n) for n in free]
        columns = [tuple(Fraction(f[c]) for f in vec.free) for c in axes]
        moved = [free[COMPONENTS[c]] - float(vec.rational[c]) for c in axes]
        out = []
        for j in range(vec.dimension):
            unit = [Fraction(int(i == j)) for i in range(vec.dimension)]
            out.append(sum(float(a) * x for a, x in
                           zip(_combination(unit, columns), moved, strict=True)))
        return tuple(out)

    def q(self) -> np.ndarray:
        """(qx, qy, qz) as the line and the free components give them, (3,)
        float, in the conventional reciprocal basis."""
        self._check_components()
        free = self._free_values()
        return np.array([free[n] if rule is None else rule.value(free)
                         for n, rule in component_rules(self.line).items()],
                        dtype=np.float64)


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _refuse_a_second(vectors) -> None:
    if len(vectors) > 1:
        raise _refused(
            code="MODULATION_MORE_THAN_ONE_VECTOR", level="error", message=(
                f"{len(vectors)} modulation vectors, and one is supported. The "
                "mixed satellites q1 ± q2 that a second vector brings are not "
                "computed. If a symmetry operation of the phase relates the "
                "vectors and the pattern shows no satellite at q1 ± q2, as "
                "from domains that each carry one, declare one of them: the "
                "reflection list generates the satellites of every arm"))


class Modulation(Base):
    """A phase's modulation vector, and which of its satellites are reflections.

    ``vectors`` is a list holding one :class:`ModulationVector` (a second is
    refused by name, ``MODULATION_MORE_THAN_ONE_VECTOR``).
    ``satellite_orders`` declares the orders |m| whose satellites H ± m·q the
    phase carries as reflection rows, and has no default.  It selects
    reflections; it is not a term of a wave, and no amplitude belongs to it.

    The rows sit **beside** ``Phase.propagation_vector``, never in its place:
    that field stays the commensurate, non-refinable k hypothesis, and the
    two on one phase are refused (``MODULATION_WITH_PROPAGATION_VECTOR``).

    Attributes
    ----------
    vectors
        The modulation vectors, exactly one for now.
    satellite_orders
        The orders m, as positive whole numbers, whose satellites H ± m·q are
        reflections of the phase, such as ``(1,)`` or ``(1, 2)``.
    """

    vectors: list[ModulationVector]
    satellite_orders: tuple[int, ...]

    @model_validator(mode="before")
    @classmethod
    def _orders_are_declared(cls, data):
        # a misspelt key is left to the base's answer, which names the field meant
        if (isinstance(data, dict) and "satellite_orders" not in data
                and set(data) <= set(cls.model_fields)):
            raise ValueError(
                "Modulation: satellite_orders is required: the orders |m| whose "
                "satellites H ± m·q become reflections, such as (1,) or (1, 2). It "
                "has no default, because it is chosen per pattern")
        return data

    @field_validator("vectors", mode="before")
    @classmethod
    def _one_vector(cls, value):
        if isinstance(value, (ModulationVector, dict)):
            value = [value]
        value = list(value)
        if not value:
            raise ValueError("Modulation: vectors is empty; declare one vector")
        _refuse_a_second(value)
        return value

    @field_validator("satellite_orders", mode="before")
    @classmethod
    def _orders(cls, value):
        single = isinstance(value, (int, np.integer)) or not hasattr(value, "__iter__")
        orders = (value,) if single else tuple(value)
        if not orders or any(isinstance(m, bool) or not isinstance(m, (int, np.integer))
                             or m < 1 for m in orders):
            raise ValueError(
                f"Modulation: satellite_orders={value!r} must be a non-empty set of "
                "positive integers |m|, such as (1,) or (1, 2): the satellites "
                "H ± m·q of each become reflections")
        return tuple(sorted({int(m) for m in orders}))

    @property
    def vector(self) -> ModulationVector:
        """The one vector.  Every reader takes it here, so a second one added
        to the list in place is refused by the same name as a declared one."""
        _refuse_a_second(self.vectors)
        return self.vectors[0]


def has_modulation(structure) -> bool:
    """Whether a phase of ``structure`` has a modulation, as
    :meth:`~rietx.schemas.plan.PlanSpec.preset_name` takes it."""
    return any(ph.modulation is not None for ph in structure.phases)


def modulated_outside_pawley(structure, mode: Mode) -> list[str]:
    """The modulated phases whose intensities a fit of ``mode`` does not take by
    Pawley, the one way that fits their satellites.

    One list for every fit that refuses them and for the GUI's own refusal, as
    :func:`~rietx.schemas.structure.fitted_without_atoms` is.
    """
    return [ph.name for ph, how in zip(
                structure.phases, phase_modes(structure, mode), strict=True)
            if ph.modulation is not None and how != "pawley"]


def refuse_lattice_vector(phase, q=None) -> None:
    """Refuse a q whose every declared satellite is on the reciprocal lattice.

    Every satellite H ± m·q would then sit on a main reflection, so no profile
    separates the two: q on the lattice at any order, or q = ½ where order 2
    alone is declared.  Where one declared order is off the lattice, that order
    still carries q, and the fit reports the coinciding rows as overlapped.
    Asked where the phase is built, by ``Refinement.set_values`` before it
    records the edit (``q`` is then the edited one), and again where the rows
    are built, because a value can be edited in between.  The lattice
    is the centred one: on a C cell (1, 0, 0) is no lattice vector.
    """
    from fractions import Fraction

    from ..crystallography.satellites import equivalent_kvectors
    from ..crystallography.symmetry import resolve_group

    vec = phase.modulation.vector
    orders = phase.modulation.satellite_orders
    q = [float(x) for x in (vec.q() if q is None else q)]
    multiples = [[m * x for x in q] for m in orders]
    if not all(x.is_integer() for mq in multiples for x in mq):
        return
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    if all(equivalent_kvectors(group, tuple(Fraction(x) for x in mq), (0, 0, 0))
           for mq in multiples):
        raise ValueError(
            f"phase {phase.name!r}: the modulation on {vec.line} has "
            f"q = ({', '.join(f'{x:g}' for x in q)}), which puts every satellite of "
            f"satellite_orders={orders} on a main reflection, so no fit can separate "
            "them. Give the free component another value, such as 0.31 on (0,0,γ), or "
            "declare an order that falls between the main reflections")


def tie_owner(path: str) -> str:
    """What ties or locks the parameter at ``path`` where no user tie does: the
    declared line for a component of q, symmetry for every other row."""
    return ("the line of its modulation" if ".modulation.vectors." in path
            else "symmetry")


def check_phase_modulation(phase, *, stored: bool = False) -> None:
    """Refuse a modulation the phase cannot carry.

    * ``MODULATION_WITH_PROPAGATION_VECTOR``: beside
      ``Phase.propagation_vector``, the commensurate k hypothesis on the
      nuclear cell (WP-1326).  One order label m serves a row, so the
      satellites of k would be placed at H + m·q.
    * Beside a moment model (``magnetic_symmetry``): the satellites would need
      a magnetic structure factor for the modulation, which is not built.
    * A q on the reciprocal lattice (:func:`refuse_lattice_vector`), except
      in a ``stored`` document: a saved history opens, and the next compile
      refuses that q by the same name.
    """
    mod = getattr(phase, "modulation", None)
    if mod is None:
        return
    if getattr(phase, "propagation_vector", None) is not None:
        raise _refused(
            code="MODULATION_WITH_PROPAGATION_VECTOR", level="error", message=(
                f"phase {phase.name!r} declares "
                f"propagation_vector = ({', '.join(phase.propagation_vector)}) and a "
                f"modulation on {mod.vector.line}. One order label serves both, so the "
                "satellites of k would be drawn at the positions of q. Keep "
                "propagation_vector for a commensurate k with no refinable part, or "
                "the modulation for a q that refines. A phase that really has both "
                "cannot be fitted whole yet on this cell: one set of its satellites is "
                "left out. In the supercell of k the satellites of k are main "
                "reflections, so declare that cell with the modulation alone, its q in "
                "that cell's axes: on a doubled c, twice the qz of this cell"))
    if getattr(phase, "magnetic_symmetry", None) is not None:
        raise ValueError(
            f"phase {phase.name!r} declares a modulation and a magnetic space group "
            "with moments. A modulation is fitted by profile only: no magnetic "
            "structure factor reads its satellites. Drop magnetic_symmetry (and the "
            "moments) to fit the profile in Pawley mode")
    if not stored:
        refuse_lattice_vector(phase)
