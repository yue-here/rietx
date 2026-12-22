"""``Phase.modulation``: an incommensurate modulation's stored form (N-W4).

**Every stored-form decision of the modulation lives in this module**: the
field types, their validators and the one convention builder.  The stored
form itself is the maintainer's to rule (yue-here/rietx#678, ask 3 of
2026-12-17, unanswered when this was written); what is built is that ask's
proposal, so a change to the answer is an edit here and nowhere else.

The stored form
---------------
* :class:`Modulation` holds a **tuple** of :class:`ModulationVector`\\ s, as
  the msCIF ``_cell_wave_vector`` loop does (Petříček, V., Dušek, M. &
  Palatinus, L. (2014). *Z. Kristallogr.* **229**, 345, § 3; the IUCr msCIF
  dictionary).  **More than one is refused by name**
  (``MODULATION_MORE_THAN_ONE_VECTOR``): nothing in rietx yet computes the
  mixed satellites q¹ ± q², and two vectors a parent operation relates are
  one vector whose star the reflection list generates.
* A vector is a declared line, q = q_r + Σ_j λ_j f_j with q_r exact and the
  f_j integer directions (:class:`~rietx.crystallography.superspace.
  ModulationVector`), and **one entry per free direction**: a
  :class:`~rietx.schemas.common.Parameter` for a real λ, which may refine, or
  an exact fraction string (``"1/2"``) for a commensurate one, which may not.
  A bare float is refused, because it does not say which of the two it means
  (DESIGN-RULES rule 1: an input that leaves a choice open is surfaced).
* ``harmonics`` is the declared set of |m|, both signs taken: the satellites
  of those orders are reflection rows, and no other order is.  It has **no
  default**: the order cap m_max = max(harmonics) is the caller's (Dušek, M.,
  Petříček, V., Wunschel, M., Dinnebier, R. E. & van Smaalen, S. (2001).
  *J. Appl. Cryst.* **34**, 398, p. 399: the cut in |m| is what makes a
  powder indexing unique, and it is chosen per pattern).
* ``t0`` is the section's global phase, an exact rational.  It is **required
  when every λ is exact and refused otherwise**: at a rational q different
  sections are different structures (van Smaalen, S. (1987). *Acta Cryst.*
  A**43**, 202, § 3; Orlov, I. *et al.*), while at an irrational q the global
  phase is a gauge, fixed like an origin and never refined
  (``MODULATION_T0_MISSING``, ``MODULATION_T0_FORBIDDEN``).
* A :class:`Wave` sits on an :class:`~rietx.schemas.structure.Atom` and is
  keyed by its **integer coefficient vector** over the declared vectors, as
  magCIF's ``_atom_site_Fourier_wave_vector_q1_coeff`` keys it.  It names its
  ``kind`` in the words of the superspace constraint builder (``"magnetic"``,
  ``"displacive"``, ``"occupational"``) and its ``function``: ``"fourier"``;
  ``"crenel"`` and ``"sawtooth"`` are refused by name
  (``MODULATION_WAVE_FUNCTION_NOT_BUILT``) until the nuclear structure factor
  that integrates them lands, so an occupational modulation needs no format
  change when it does.

The convention (F6, ruled 2026-11-12 as D22)
--------------------------------------------
A wave is stored in **T form**: the argument is the atom's full basic
position, x̄₄ = q·(L + r) + t, and the stored real pair is the coefficients
of

    u(x̄₄) = Σ_m A_c cos(2π m x̄₄) + A_s sin(2π m x̄₄),

so the complex amplitude at +mq, the coefficient of e^{−2πi m x̄₄}, is
(A_c + iA_s)/2 and T^[−m] = T^[m]* (Petříček, V., Fuksa, J. & Dušek, M.
(2010). *Acta Cryst.* A**66**, 649, eqs (11)-(13); Perez-Mato, J. M.,
Ribeiro, J. L., Petříček, V. & Aroyo, M. I. (2012). *J. Phys.: Condens.
Matter* **24**, 163201, eqs (1)-(2)).  Only m > 0 is stored: the −m term is
the conjugate.  The **S form** measures the argument from the cell origin,
x₄ = q·L + t, as FullProf's Fourier description does; it is accepted through
:func:`wave_from_cell_origin` and written through
:func:`cell_origin_coefficients`, and those two are the only places a phase
factor e^{∓2πi m q·r} is applied (:func:`_origin_shift`).  A ±q choice
conjugates T (sin → −sin): :func:`minus_q`.
"""
from __future__ import annotations

import math
import numbers
from fractions import Fraction
from typing import Literal

import numpy as np
from pydantic import field_validator, model_validator

from .common import Base, Parameter

#: The wave kinds, in the words of the superspace constraint builder (WP-2381:
#: ``crystallography.superspace.constraints.WAVE_KINDS``): an axial time-odd
#: vector, a polar vector, a scalar.
WAVE_KINDS: tuple[str, ...] = ("magnetic", "displacive", "occupational")

#: The wave functions a structure factor can read today.
WAVE_FUNCTIONS: tuple[str, ...] = ("fourier",)

#: Wave functions with a name and no structure factor yet, each refused by
#: name with what it needs (``MODULATION_WAVE_FUNCTION_NOT_BUILT``).
WAVE_FUNCTIONS_NOT_BUILT: dict[str, str] = {
    "crenel": "a block (crenel) occupation, which only the nuclear structure "
              "factor's quadrature integrates (N-W6, not built)",
    "sawtooth": "a sawtooth displacement, which only the nuclear structure "
                "factor's quadrature integrates (N-W6, not built)",
}

#: The parameter-table family of a modulation's real λ: the stored form's own
#: dot-path, which the table, the forward model, the preset cell stages and
#: the help registry all read from here.
LAMBDA_GLOB = "phases.*.modulation.vectors.*.lambdas.*"


def lambda_parameters(base: str, phase) -> list:
    """``(j, path, Parameter)`` for each real λ of ``phase``'s modulation, its
    path under ``base`` (``"phases.0"``): one per free direction j of the
    line, in its order.  An exact λ (a fraction string) is not a parameter."""
    mod = getattr(phase, "modulation", None)
    if mod is None:
        return []
    return [(j, f"{base}.modulation.vectors.{iv}.lambdas.{j}", lam)
            for iv, vec in enumerate(mod.vectors)
            for j, lam in enumerate(vec.lambdas) if isinstance(lam, Parameter)]


#: The help codes of the refusals this module raises.
MODULATION_CODES: tuple[str, ...] = (
    "MODULATION_MORE_THAN_ONE_VECTOR",
    "MODULATION_WAVE_FUNCTION_NOT_BUILT",
    "MODULATION_T0_MISSING",
    "MODULATION_T0_FORBIDDEN",
    "MODULATION_WITH_PROPAGATION_VECTOR",
)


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


def _exact(value, where: str) -> Fraction:
    """An exact rational from a fraction string, an int or a ``Fraction``."""
    if isinstance(value, bool):
        raise ValueError(f"{where}: {value!r} is not a rational number")
    if isinstance(value, (Fraction, int, np.integer)):
        return Fraction(value)
    if isinstance(value, str):
        try:
            return Fraction(value.strip())
        except (ValueError, ZeroDivisionError):
            raise ValueError(
                f"{where}: {value!r} is not a fraction such as '1/2'") from None
    raise ValueError(f"{where}: {value!r} is not an exact rational")


def _fraction_text(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


class ModulationVector(Base):
    """One modulation vector: a declared line and one entry per free direction.

    ``line`` is the line in the conventional reciprocal basis, spelled with a
    parameter letter per free direction: ``"(0,0,γ)"``, ``"(1/2,0,γ)"``,
    ``"(α,α,0)"`` (one free direction (1, 1, 0)).  It is stored as
    :meth:`~rietx.crystallography.superspace.ModulationVector.label` spells it,
    so two spellings of one line store one document.  The exact components
    stay exact by type: on ``"(0,β,0)"`` nothing can move k_x or k_z.

    ``lambdas`` holds one entry per free direction, in the order of the line's
    free directions: a :class:`~rietx.schemas.common.Parameter` for a real
    value (``Parameter(value=0.2496, vary=True)`` refines it), or a fraction
    string for an exact commensurate value (``"1/2"``), which is fixed.  A
    bare number is refused: ``0.5`` could be either.
    """

    line: str
    lambdas: tuple[Parameter | str, ...]

    @field_validator("line", mode="before")
    @classmethod
    def _canonical_line(cls, value):
        try:
            return _line(value).label()
        except (TypeError, ValueError) as exc:
            if "more than one modulation vector" in str(exc):
                raise _refused(
                    code="MODULATION_MORE_THAN_ONE_VECTOR", level="error", message=(
                        f"line={value!r} spells more "
                        "than one modulation vector. One vector per ModulationVector; "
                        "and Modulation holds one vector for now: the mixed satellites "
                        "q1 ± q2 of a second vector are not computed")) from None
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
        out = []
        for j, v in enumerate(value):
            if isinstance(v, (Parameter, dict)):
                out.append(v)
                continue
            if isinstance(v, (str, Fraction)) or (
                    isinstance(v, (int, np.integer)) and not isinstance(v, bool)):
                out.append(_fraction_text(_exact(v, f"lambdas[{j}]")))
                continue
            if isinstance(v, numbers.Real) and not isinstance(v, bool):
                raise ValueError(
                    f"ModulationVector: lambdas[{j}] = {v!r} is a bare number, which "
                    "does not say whether the value is real or exact. Pass "
                    f"Parameter(value={float(v)!r}, vary=True) for a real value that "
                    "refines, or a fraction string such as '1/2' for an exact "
                    "commensurate one (which then needs Modulation.t0)")
            raise ValueError(
                f"ModulationVector: lambdas[{j}] = {v!r} is neither a Parameter nor "
                "a fraction string")
        return tuple(out)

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
            if isinstance(v, Parameter) and not math.isfinite(v.value):
                raise ValueError(f"ModulationVector: lambdas[{j}] is not finite")
        return self

    def vector(self):
        """The line as a superspace :class:`~rietx.crystallography.superspace.
        ModulationVector` (q_r exact, the free directions integer)."""
        return _line(self.line)

    @property
    def exact(self) -> bool:
        """Whether every λ is an exact rational (a commensurate q)."""
        return all(isinstance(v, str) for v in self.lambdas)

    def values(self) -> tuple:
        """One value per free direction: ``Fraction`` exact, float real, in the
        form :func:`~rietx.crystallography.satellites.satellite_rows` reads."""
        return tuple(Fraction(v) if isinstance(v, str) else float(v.value)
                     for v in self.lambdas)

    def q(self) -> np.ndarray:
        """q at the stored values, (3,) float, in the conventional reciprocal
        basis."""
        line = self.vector()
        out = np.array([float(c) for c in line.rational], dtype=np.float64)
        for v, f in zip(self.values(), line.free, strict=True):
            out = out + float(v) * np.asarray(f, dtype=np.float64)
        return out


class Wave(Base):
    """One Fourier wave of one atom, in T form (module docstring).

    ``coeff`` is the wave's integer coefficient vector over
    ``Modulation.vectors``: with one vector, ``(m,)``, the harmonic, m ≥ 1.
    ``cos`` and ``sin`` are the real coefficients A_c and A_s of
    u(x̄₄) = A_c cos 2πm x̄₄ + A_s sin 2πm x̄₄ with x̄₄ = q·(L + r) + t, the
    atom's full basic position: three crystal-axis components (in Å for a
    ``"displacive"`` wave as fractions are not, so in the units the atom's
    ``x``, ``y``, ``z`` use: fractions of the cell edges; in μB for a
    ``"magnetic"`` one, as ``Atom.moment``) or one for an ``"occupational"``
    wave (a change of occupancy).  A wave given in S form, measured from the
    cell origin, is built with :func:`wave_from_cell_origin`.
    """

    kind: Literal["magnetic", "displacive", "occupational"]
    function: str = "fourier"
    coeff: tuple[int, ...]
    cos: tuple[Parameter, ...]
    sin: tuple[Parameter, ...]

    @field_validator("function")
    @classmethod
    def _built(cls, value: str) -> str:
        if value in WAVE_FUNCTIONS:
            return value
        if value in WAVE_FUNCTIONS_NOT_BUILT:
            raise _refused(
                code="MODULATION_WAVE_FUNCTION_NOT_BUILT", level="error", message=(
                    f"function={value!r} is "
                    f"{WAVE_FUNCTIONS_NOT_BUILT[value]}. Describe the modulation by "
                    "Fourier waves (function='fourier') until it lands"))
        raise ValueError(
            f"Wave: function={value!r} is not a wave function; the built one is "
            f"'fourier', and {sorted(WAVE_FUNCTIONS_NOT_BUILT)} are named and not "
            "built")

    @model_validator(mode="after")
    def _shape(self) -> Wave:
        if not self.coeff or not all(
                isinstance(c, int) and not isinstance(c, bool) for c in self.coeff):
            raise ValueError("Wave: coeff must be a non-empty tuple of integers")
        lead = next((c for c in self.coeff if c), 0)
        if lead == 0:
            raise ValueError(
                f"Wave: coeff={self.coeff} is the zero vector, which is the average "
                "structure: state it on the atom itself, not as a wave")
        if lead < 0:
            raise ValueError(
                f"Wave: coeff={self.coeff} leads with a negative entry. Only the "
                "+m term is stored: the -m term is its complex conjugate "
                "(T^[-m] = T^[m]*), so store coeff="
                f"{tuple(-c for c in self.coeff)} with sin negated")
        c = 1 if self.kind == "occupational" else 3
        if len(self.cos) != c or len(self.sin) != c:
            raise ValueError(
                f"Wave: a {self.kind!r} wave has {c} component(s) in cos and in sin; "
                f"got {len(self.cos)} and {len(self.sin)}")
        return self

    @property
    def harmonic(self) -> int:
        """|m| of a one-vector wave (the only kind stored today)."""
        if len(self.coeff) != 1:
            raise ValueError("Wave.harmonic: a wave over more than one vector")
        return abs(self.coeff[0])

    def coefficients(self) -> tuple[np.ndarray, np.ndarray]:
        """(A_c, A_s) as two float arrays of length 3 (or 1)."""
        return (np.array([p.value for p in self.cos], dtype=np.float64),
                np.array([p.value for p in self.sin], dtype=np.float64))


class Modulation(Base):
    """A phase's modulation: its vectors, its declared harmonics and t₀.

    ``vectors`` holds one :class:`ModulationVector` (a second is refused by
    name, ``MODULATION_MORE_THAN_ONE_VECTOR``).  ``harmonics`` is the declared
    set of |m|, both signs taken, and has no default: the satellites of those
    orders are the phase's extra reflection rows, labelled by m, and m_max is
    its largest member.  ``t0`` is the section's global phase, an exact
    rational, required when every λ is exact and refused otherwise.

    The rows sit **beside** ``Phase.propagation_vector``, never in its place:
    that field stays the commensurate, non-refinable k hypothesis, and the
    two on one phase are refused (``MODULATION_WITH_PROPAGATION_VECTOR``).
    """

    vectors: tuple[ModulationVector, ...]
    harmonics: tuple[int, ...]
    t0: str | None = None

    @field_validator("vectors", mode="before")
    @classmethod
    def _one_vector(cls, value):
        if isinstance(value, (ModulationVector, dict)):
            value = (value,)
        value = tuple(value)
        if not value:
            raise ValueError("Modulation: vectors is empty; declare one vector")
        if len(value) > 1:
            raise _refused(
                code="MODULATION_MORE_THAN_ONE_VECTOR", level="error", message=(
                    f"{len(value)} modulation vectors. "
                    "One is built: the mixed satellites q1 ± q2 of a (3+2)D structure "
                    "are not computed, and two vectors a parent operation relates (the "
                    "arms of one star) are one vector, whose star the reflection list "
                    "generates. Declare the one vector whose arms carry the satellites"))
        return value

    @field_validator("harmonics", mode="before")
    @classmethod
    def _orders(cls, value):
        hs = (value,) if isinstance(value, (int, np.integer)) else tuple(value)
        bad = [h for h in hs if isinstance(h, bool)
               or not isinstance(h, (int, np.integer)) or int(h) < 1]
        if not hs or bad:
            raise ValueError(
                f"Modulation: harmonics={value!r} must be a non-empty set of "
                "positive integers |m|, such as (1,) or (1, 2); both signs of each "
                "are taken. There is no default: the order cap m_max is chosen per "
                "pattern (Dušek et al. 2001, J. Appl. Cryst. 34, 398)")
        return tuple(sorted({int(h) for h in hs}))

    @field_validator("t0", mode="before")
    @classmethod
    def _t0_exact(cls, value):
        if value is None:
            return None
        if isinstance(value, float):
            raise ValueError(
                f"Modulation: t0={value!r} is a bare float; t0 is exact. Pass a "
                "fraction string such as '1/8'")
        f = _exact(value, "Modulation.t0") % 1
        return _fraction_text(f)

    @model_validator(mode="after")
    def _t0_rule(self) -> Modulation:
        exact = all(v.exact for v in self.vectors)
        if exact and self.t0 is None:
            q = ", ".join(v.line for v in self.vectors)
            raise _refused(
                code="MODULATION_T0_MISSING", level="error", message=(
                    f"every λ of {q} is exact, so q is "
                    "commensurate and the modulated structure is one section of its "
                    "superspace group; different sections t0 are different structures "
                    "(van Smaalen 1987, Acta Cryst. A43, 202). State the section, "
                    "t0='0' or another exact value, or give λ as a Parameter for a real "
                    "(incommensurate) q"))
        if not exact and self.t0 is not None:
            raise _refused(
                code="MODULATION_T0_FORBIDDEN", level="error", message=(
                    f"t0={self.t0} with a real λ. At an "
                    "incommensurate q every section is the same structure: the global "
                    "phase is a gauge, fixed like an origin and never refined. Drop t0, "
                    "or give every λ as an exact fraction for a commensurate q"))
        return self

    @property
    def m_max(self) -> int:
        """The order cap: the largest declared |m|."""
        return max(self.harmonics)

    @property
    def vector(self) -> ModulationVector:
        """The one vector."""
        return self.vectors[0]


# ----------------------------------------------------------------------
# the phase's checks (called from Phase's validator)
# ----------------------------------------------------------------------

def check_phase_modulation(phase) -> None:
    """Refuse a modulation the phase cannot carry, and waves without one.

    * ``MODULATION_WITH_PROPAGATION_VECTOR``: a modulation beside
      ``Phase.propagation_vector``.  The second is the commensurate k
      hypothesis on the nuclear cell (WP-1326) and the first its real-q
      successor; both on one phase would put two satellite sets on one
      reflection list with nothing to reconcile them.
    * A modulation beside a moment model (``magnetic_symmetry``): a
      commensurate moment beside the wave is a declared second component, and
      the magnetic Fourier structure factor that reads both is not built.
    * A wave on an atom of a phase with no modulation, a wave whose
      coefficient vector does not have one entry per declared vector, and a
      wave of an order the phase does not declare (its satellites would have
      no row to land on).
    """
    mod = getattr(phase, "modulation", None)
    if mod is not None and getattr(phase, "propagation_vector", None) is not None:
        raise _refused(
            code="MODULATION_WITH_PROPAGATION_VECTOR", level="error", message=(
                f"phase {phase.name!r} declares "
                f"propagation_vector = ({', '.join(phase.propagation_vector)}) and a "
                f"modulation on {mod.vector.line}. The first is the commensurate k "
                "hypothesis on the nuclear cell, the second the real-q modulation: "
                "both would put satellites on one reflection list with nothing to "
                "reconcile them. Keep propagation_vector for a commensurate k with no "
                "refinable part, or the modulation for a q that refines"))
    if mod is not None and getattr(phase, "magnetic_symmetry", None) is not None:
        raise ValueError(
            f"phase {phase.name!r} declares a modulation and a magnetic space group "
            "with moments. A commensurate moment beside a wave is a declared second "
            "component, and the magnetic Fourier structure factor that would read "
            "both (N-W5) is not built. Drop magnetic_symmetry to fit the modulated "
            "phase's profile")
    for atom in phase.atoms:
        waves = getattr(atom, "waves", ())
        if not waves:
            continue
        if mod is None:
            raise ValueError(
                f"phase {phase.name!r}: atom {atom.label!r} carries waves and the "
                "phase declares no modulation; a wave's argument x4 = q·(L + r) + t "
                "needs q. Declare Phase.modulation")
        seen = set()
        for w in waves:
            if len(w.coeff) != len(mod.vectors):
                raise ValueError(
                    f"phase {phase.name!r}: atom {atom.label!r} has a wave with "
                    f"coeff={w.coeff} over {len(w.coeff)} vector(s); the modulation "
                    f"declares {len(mod.vectors)}")
            if abs(w.coeff[0]) not in mod.harmonics:
                raise ValueError(
                    f"phase {phase.name!r}: atom {atom.label!r} has a {w.kind} wave "
                    f"of order {abs(w.coeff[0])}, and the modulation declares the "
                    f"orders {mod.harmonics}: its satellites would have no row. Add "
                    "the order to Modulation.harmonics or drop the wave")
            key = (w.kind, w.coeff)
            if key in seen:
                raise ValueError(
                    f"phase {phase.name!r}: atom {atom.label!r} has two {w.kind} "
                    f"waves with coeff={w.coeff}")
            seen.add(key)


# ----------------------------------------------------------------------
# the convention builder: the one place a phase factor is applied
# ----------------------------------------------------------------------

def _origin_shift(cos, sin, angle: float) -> tuple[np.ndarray, np.ndarray]:
    """The real pair whose amplitude is (A_c + iA_s)·e^{−i·angle}.

    With c = (A_c + iA_s)/2 the coefficient of e^{−2πi m x̄₄} and
    x̄₄ = x₄ + q·r, the coefficient of e^{−2πi m x₄} is c·e^{−2πi m q·r}:
    ``angle`` = 2π m q·r takes T to S, −``angle`` takes S to T.  The one
    function that applies a phase factor to a wave (F6, D22 item 3).
    """
    c, s = np.cos(angle), np.sin(angle)
    a_c = np.asarray(cos, dtype=np.float64)
    a_s = np.asarray(sin, dtype=np.float64)
    return a_c * c + a_s * s, a_s * c - a_c * s


def _phase_angle(coeff, modulation: Modulation, position) -> float:
    """2π Σ_i n_i q_i·r: the argument of the origin shift for ``coeff``."""
    r = np.asarray(position, dtype=np.float64).reshape(3)
    qr = [float(v.q() @ r) for v in modulation.vectors]
    return 2.0 * math.pi * float(sum(n * x for n, x in zip(coeff, qr, strict=True)))


def cell_origin_coefficients(wave: Wave, *, modulation: Modulation,
                             position) -> tuple[np.ndarray, np.ndarray]:
    """A stored (T-form) wave's (A_c, A_s) in S form, measured from the cell
    origin: x₄ = q·L + t.

    S = T·e^{−2πi m q·r} on the complex amplitude at +mq (F6 Table 1, the
    convention-converter row; Gallego, S. V. *et al.* (2016). *J. Appl. Cryst.*
    **49**, 1750, App. A).  ``position`` is the atom's fractional basic
    position r, ``modulation`` supplies q at its stored values.  For writing
    a file whose convention is S; nothing in rietx reads S.
    """
    a_c, a_s = wave.coefficients()
    return _origin_shift(a_c, a_s, _phase_angle(wave.coeff, modulation, position))


def wave_from_cell_origin(*, kind: str, coeff, cos, sin, modulation: Modulation,
                          position, vary: bool = False,
                          function: str = "fourier") -> Wave:
    """A stored (T-form) :class:`Wave` from coefficients given in S form.

    ``cos`` and ``sin`` are the (A_c, A_s) of u(x₄) with x₄ = q·L + t measured
    from the cell origin (FullProf's Fourier description); the stored wave is
    T = S·e^{+2πi m q·r}, its argument the atom's full basic position.
    ``position`` is that atom's fractional r; ``vary`` frees every
    coefficient.  The inverse of :func:`cell_origin_coefficients`.
    """
    coeff = tuple(int(c) for c in coeff)
    angle = _phase_angle(coeff, modulation, position)
    a_c, a_s = _origin_shift(cos, sin, -angle)
    return Wave(kind=kind, function=function, coeff=coeff,
                cos=tuple(Parameter(value=float(x), vary=vary) for x in a_c),
                sin=tuple(Parameter(value=float(x), vary=vary) for x in a_s))


def minus_q(wave: Wave) -> Wave:
    """The same wave stored against −q: T conjugated, A_s → −A_s.

    Writing the structure with −q in place of q sends x̄₄ to −x̄₄, so the
    amplitude at +mq becomes the conjugate of the old one (F6 row j: "a ±q
    choice conjugates T").  The modulation's line is the caller's to restate.
    """
    return wave.model_copy(update={"sin": tuple(
        p.model_copy(update={"value": -p.value}) for p in wave.sin)})
