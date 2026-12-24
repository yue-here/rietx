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
* A vector is a declared line, q = q_r + Σ_j λ_j f_j, with q_r exact and the
  f_j integer directions (:class:`~rietx.crystallography.superspace.
  ModulationVector`), and one :class:`~rietx.schemas.common.Parameter` λ_j per
  free direction.  A component that is exact is written into the line, as the
  ½ of ``"(1/2,0,γ)"``, and cannot move.
* ``satellite_orders`` declares which orders |m| get rows, both signs taken.
  It is a choice of *reflections*, as a 2θ range is, and says nothing about a
  wave.  It has **no default**: the cut in |m| is what makes a powder indexing
  unique, and it is chosen per pattern (Dušek, M., Petříček, V., Wunschel, M.,
  Dinnebier, R. E. & van Smaalen, S. (2001). *J. Appl. Cryst.* **34**, 398,
  p. 399).
"""
from __future__ import annotations

import math

import numpy as np
from pydantic import field_validator, model_validator

from .common import Base, Parameter

#: The parameter-table family of a modulation's λ: the stored form's own
#: dot-path, which the table, the forward model, the preset cell stages and
#: the help registry all read from here.
LAMBDA_GLOB = "phases.*.modulation.vectors.*.lambdas.*"


def lambda_parameters(base: str, phase) -> list:
    """``(j, path, Parameter)`` for each λ of ``phase``'s modulation, its path
    under ``base`` (``"phases.0"``): one per free direction j of the line, in
    its order.  Empty for a phase that declares no modulation."""
    mod = getattr(phase, "modulation", None)
    if mod is None:
        return []
    return [(j, f"{base}.modulation.vectors.0.lambdas.{j}", lam)
            for j, lam in enumerate(mod.vector.lambdas)]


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
    from ..crystallography.superspace.operators import ModulationVector as Line

    return Line.parse(text)


class ModulationVector(Base):
    """One modulation vector: a declared line and one λ per free direction.

    ``line`` is the line in the conventional reciprocal basis, spelled with a
    parameter letter per free direction: ``"(0,0,γ)"``, ``"(1/2,0,γ)"``,
    ``"(α,α,0)"`` (one free direction (1, 1, 0)).  It is stored as
    :meth:`~rietx.crystallography.superspace.ModulationVector.label` spells it,
    so two spellings of one line store one document.  The exact components
    stay exact by type: on ``"(0,β,0)"`` nothing can move q_x or q_z.

    ``lambdas`` holds one :class:`~rietx.schemas.common.Parameter` per free
    direction, in the order of the line's free directions:
    ``Parameter(value=0.2496, vary=True)``.  It refines as a cell length does:
    a ``fit()`` that names no plan refines it where ``vary=True``; the cell
    stage of every preset plan refines it unless ``vary=False``; and
    :meth:`~rietx.Refinement.hold` keeps it fixed.
    """

    line: str
    lambdas: tuple[Parameter, ...]

    @field_validator("line", mode="before")
    @classmethod
    def _canonical_line(cls, value):
        try:
            return _line(value).label()
        except (TypeError, ValueError) as exc:
            if "more than one modulation vector" in str(exc):
                raise _refused(
                    code="MODULATION_MORE_THAN_ONE_VECTOR", level="error", message=(
                        f"line={value!r} spells more than one modulation vector. "
                        "Give one vector on its own line. Modulation holds one "
                        "vector for now, because the mixed satellites q1 ± q2 of "
                        "a second one are not computed")) from None
            raise ValueError(
                f"ModulationVector: line={value!r} is not a modulation vector "
                f"with a free direction ({exc}). Spell it with a parameter letter "
                "per free direction, for example '(0,0,γ)' or '(1/2,0,γ)'; a fully "
                "commensurate k with no refinable part is "
                "Phase.propagation_vector") from None

    @field_validator("lambdas", mode="before")
    @classmethod
    def _entries(cls, value):
        if isinstance(value, (str, Parameter, dict)) or not hasattr(value, "__iter__"):
            value = (value,)
        value = tuple(value)
        for j, v in enumerate(value):
            if not isinstance(v, (Parameter, dict)):
                raise ValueError(
                    f"ModulationVector: lambdas[{j}] = {v!r} is not a Parameter. Pass "
                    "Parameter(value=..., vary=True) for a component that refines. "
                    "An exact component goes into the line, as in '(1/2,0,γ)', and a "
                    "fully commensurate k is Phase.propagation_vector")
        return value

    @model_validator(mode="after")
    def _one_entry_per_direction(self) -> ModulationVector:
        n = _line(self.line).dimension
        if len(self.lambdas) != n:
            raise ValueError(
                f"ModulationVector: the line {self.line} has {n} free direction(s) "
                f"and lambdas gives {len(self.lambdas)} entr"
                f"{'y' if len(self.lambdas) == 1 else 'ies'}; give one per free "
                "direction, in the line's order")
        for j, v in enumerate(self.lambdas):
            if not math.isfinite(v.value):
                raise ValueError(f"ModulationVector: lambdas[{j}] is not finite")
        return self

    def vector(self):
        """The line as a superspace :class:`~rietx.crystallography.superspace.
        ModulationVector` (q_r exact, the free directions integer)."""
        return _line(self.line)

    def values(self) -> tuple[float, ...]:
        """The λ values, one per free direction, in the form
        :func:`~rietx.crystallography.satellites.satellite_rows` reads."""
        return tuple(float(v.value) for v in self.lambdas)

    def q(self) -> np.ndarray:
        """q at the stored values, (3,) float, in the conventional reciprocal
        basis."""
        line = self.vector()
        out = np.array([float(c) for c in line.rational], dtype=np.float64)
        for v, f in zip(self.values(), line.free, strict=True):
            out = out + v * np.asarray(f, dtype=np.float64)
        return out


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


def refuse_lattice_vector(phase) -> None:
    """Refuse a q whose every declared satellite is on the reciprocal lattice.

    Every satellite H ± m·q would then sit on a main reflection, so no profile
    separates the two: q on the lattice at any order, or q = ½ where order 2
    alone is declared.  Where one declared order is off the lattice, that order
    still carries q, and the fit reports the coinciding rows as overlapped.
    Asked where the phase is built and again
    where its rows are, because a value can be edited in between.  The lattice
    is the centred one: on a C cell (1, 0, 0) is no lattice vector.
    """
    from fractions import Fraction

    from ..crystallography.satellites import equivalent_kvectors
    from ..crystallography.symmetry import resolve_group

    vec = phase.modulation.vector
    orders = phase.modulation.satellite_orders
    q = [float(x) for x in vec.q()]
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


def check_phase_modulation(phase) -> None:
    """Refuse a modulation the phase cannot carry.

    * ``MODULATION_WITH_PROPAGATION_VECTOR``: beside
      ``Phase.propagation_vector``, the commensurate k hypothesis on the
      nuclear cell (WP-1326).  One order label m serves a row, so the
      satellites of k would be placed at H + m·q.
    * Beside a moment model (``magnetic_symmetry``): the satellites would need
      a magnetic structure factor for the modulation, which is not built.
    * A q on the reciprocal lattice (:func:`refuse_lattice_vector`).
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
                "the modulation for a q that refines"))
    if getattr(phase, "magnetic_symmetry", None) is not None:
        raise ValueError(
            f"phase {phase.name!r} declares a modulation and a magnetic space group "
            "with moments. A modulation is fitted by profile only: no magnetic "
            "structure factor reads its satellites. Drop magnetic_symmetry (and the "
            "moments) to fit the profile in Pawley mode")
    refuse_lattice_vector(phase)
