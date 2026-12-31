"""Magnetic space-group operators: magCIF strings, the 1651 groups, moments.

A magnetic (Shubnikov) space group is an ordinary space group whose operations
each carry a **time-reversal sign** ε = ±1.  There are 1651 of them; the modern
statement of what they are and of the two settings they are tabulated in — the
Belov-Neronova-Smirnova (BNS) and the Opechowski-Guccione (OG) — is
Perez-Mato, Gallego, Tasci, Elcoro, de la Flor & Aroyo (2015), *Annu. Rev.
Mater. Res.* **45**, 217.  The sequential number this module speaks in (1 to
1651, called the UNI number here) is the row order of the published tables, in
BNS order, which spglib's database is keyed by.  Campbell, Stokes, Perez-Mato &
Rodríguez-Carvajal (2022), *Acta Cryst.* A**78**, 99, define the unified
symbol; they define no number and leave the BNS and OG numbering as it was.

**The operator list is the stored form.**  A magnetic structure reaches this
package as a list of magCIF strings — ``_space_group_symop_magn_operation.xyz``
and ``_space_group_symop_magn_centering.xyz`` (COMCIFS ``magnetic_dic``) — and
never as a symbol, because no dependency here parses Shubnikov symbols and
every tool a user has (MAGNDATA, ISODISTORT, k-SUBGROUPSMAG, the GSAS-II
tutorials) already emits the list.  A UNI/BNS/OG *number* is accepted as an
alternative input and resolved through spglib's database
(Shinohara, Togo & Tanaka, 2023, *Acta Cryst.* A**79**, 390; Togo, Shinohara &
Tanaka, 2024, *Sci. Technol. Adv. Mater.: Methods* **4**, 2384822), whose
tabulated source is Litvin (2013), *Magnetic Group Tables*, IUCr.

Conventions, stated by physics rather than by letter
----------------------------------------------------
* **A moment is an axial vector, so its action is ε·det(R)·R** — the rotation
  **untransposed**, times the determinant, times the time-reversal sign.  The
  root ``CLAUDE.md`` rule ("reciprocal-space symmetry action is Rᵀ") is about
  *hkl*; a moment is a real-space axial vector and takes R.  The transposed set
  is a group too, so the allowed-moment subspace has the **same dimension**
  under the wrong action in every crystal system: only asserting that a known
  moment lies in the *span* can catch it (see ``adp_basis`` for the rank-2 twin
  of the same trap).  Measured over all 1651 groups against a 14-site grid: R
  and Rᵀ give a different span for 543 of those (group, site) pairs, and
  **every one is in a trigonal or hexagonal family** (space groups 149-194).
  Outside those families the wrong action is invisible on this grid, so a
  rutile-, perovskite- or spinel-shaped fixture set cannot be the control.
* **Moment components are on the crystal axes, in μ_B**, the magCIF
  ``_atom_site_moment.crystalaxis_*`` convention: "a right-handed basis of unit
  vectors parallel to the unit-cell basis vectors", so |m| = √(mᵀ·G·m) with G
  the *unit-vector* metric (ones on the diagonal, cosines off it).  That basis
  is oblique whenever the cell is, so the magnitude is **not** √(Σmᵢ²) — see
  :func:`moment_magnitude`.  :func:`moment_to_cartesian` is the conversion the
  structure factor needs (decision D-3).
* **The integer action is exact on fractional components in any cell, and on
  crystal-axis components only where no operation mixes two axes of unequal
  length.**  The two bases differ by D = diag(a, b, c), so the crystal-axis
  action is D·R·D⁻¹, which is R exactly when every nonzero off-diagonal R_ij
  joins two axes the group forces to be equal in length (a 4-fold's a and b, a
  hexagonal 3-fold's a and b).  That holds in every tabulated setting —
  measured: all 1651 of spglib's BNS-setting groups — so the constraint algebra
  runs on integer matrices without ever seeing a cell.  It fails in a sheared
  cell of the same lattice, such as MnF₂'s 136.499 restated in (a, b, a+c),
  where the 4-fold sends c' to c' − a + b and the moment allowed at Mn comes out
  as (1, 0, −1) against the true (−1.471, 0, 1.779).  A group carries no cell,
  so it cannot build D: :meth:`MagneticGroup.allowed_moment_basis` and
  :meth:`MagneticGroup.site_orbit` with a moment **refuse** such a setting by
  name (:meth:`MagneticGroup.axis_mixing` finds the operation), and the
  module-level :func:`allowed_moment_basis` and
  :meth:`MagneticOperator.act_on_moment`, which take no group, stay the
  fractional action that :mod:`.isotropy` uses in its magnetic cells, some of
  which are sheared (P 2 2 2 at k = (½, ½, ½), for one).

``docs/docs/theory/parameterisation.md``'s "Magnetic moment constraints" section
carries these three equations — the axial-vector action, the crystal-axis
magnitude and the Cartesian conversion — each with its *Source:* line back to
this module, beside the Wyckoff coordinate/ADP derivation and the Stephens
subspace they are built the same way as.

What this module does not do
----------------------------
* It does not resolve a Shubnikov **symbol** (``P4_2'/mnm'``).  spglib exposes
  UNI, BNS and OG *numbers* and no symbol table, so a symbol is refused by name
  rather than guessed at.
* It cannot emit operators in the **OG setting**.  spglib's database is BNS
  only; an OG number resolves to the same group, but the operators come out in
  the BNS setting and :attr:`MagneticGroup.setting` says so.  OG-setting
  operator lists would need Litvin's or the ISO-MAG tables directly.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from fractions import Fraction
from math import lcm

import numpy as np
import spglib
import spglib.error

from ..adp import cartesian_basis
from ..lattice import direct_metric_tensor
from ..symmetry import SITE_TOL
from ..wyckoff import _nullspace_int, adp_basis

#: Number of magnetic space groups (Litvin 2013; UNI numbering 1-1651).
N_MAGNETIC_SPACE_GROUPS = 1651

_AXES = ("x", "y", "z")
_ABC = ("a", "b", "c")

# One signed term of a Jones-faithful component.  The denominator is allowed on
# either side of the axis letter because both spellings are in use: an operation
# writes ``x+1/2`` and a basis transform writes ``-a/3`` for the same rational.
_TERM = re.compile(r"(?P<sign>[+-])?(?P<num>\d+)?(?:/(?P<den1>\d+))?"
                   r"(?P<axis>[a-zA-Z])?(?:/(?P<den2>\d+))?")


def _parse_component(text: str, letters: tuple[str, ...]
                     ) -> tuple[list[Fraction], Fraction]:
    """One ``-x+1/2``-style component into (coefficients, constant), exactly."""
    coeff = [Fraction(0), Fraction(0), Fraction(0)]
    const = Fraction(0)
    s = text.replace(" ", "")
    if not s:
        raise ValueError(f"empty component in symmetry operation {text!r}")
    pos = 0
    while pos < len(s):
        m = _TERM.match(s, pos)
        if m is None or m.end() == pos:
            raise ValueError(f"cannot parse {text!r} at offset {pos}")
        pos = m.end()
        sign = -1 if m.group("sign") == "-" else 1
        num = int(m.group("num")) if m.group("num") else None
        d1, d2 = m.group("den1"), m.group("den2")
        if d1 and d2:
            raise ValueError(f"cannot parse {text!r}: two denominators in one term")
        den = int(d1 or d2 or 1)
        axis = m.group("axis")
        if axis is None:
            if num is None:
                raise ValueError(f"cannot parse {text!r}: a term with neither "
                                 f"a number nor an axis")
            const += sign * Fraction(num, den)
        else:
            letter = axis.lower()
            if letter not in letters:
                raise ValueError(f"cannot parse {text!r}: {axis!r} is not one "
                                 f"of {', '.join(letters)}")
            coeff[letters.index(letter)] += sign * Fraction(
                num if num is not None else 1, den)
    return coeff, const


def _format_rational(value: Fraction, letter: str | None) -> str:
    """``2b/3``, ``a``, ``1/2`` — the magnitude of one term, unsigned."""
    mag = abs(Fraction(value))
    if letter is None:
        return (f"{mag.numerator}" if mag.denominator == 1
                else f"{mag.numerator}/{mag.denominator}")
    head = letter if mag.numerator == 1 else f"{mag.numerator}{letter}"
    return head if mag.denominator == 1 else f"{head}/{mag.denominator}"


def _format_component(coeff, const: Fraction, letters: tuple[str, ...]) -> str:
    """The canonical printed form of one component; the inverse of the parser."""
    out = ""
    for value, letter in zip(coeff, letters):
        f = Fraction(value)
        if f == 0:
            continue
        sign = "-" if f < 0 else ("+" if out else "")
        out += f"{sign}{_format_rational(f, letter)}"
    c = Fraction(const)
    if c != 0 or not out:
        sign = "-" if c < 0 else ("+" if out else "")
        out += f"{sign}{_format_rational(c, None)}"
    return out


@dataclass(frozen=True)
class MagneticOperator:
    """One magnetic symmetry operation: (R, t, ε).

    ``rotation`` is an integer 3×3 acting on fractional coordinates,
    ``translation`` an exact rational 3-vector, ``time_reversal`` ε = ±1 with
    −1 marking an *antiunitary* (primed) operation.  The magCIF string form is
    ``-x,y+1/2,-z,-1`` (COMCIFS ``magnetic_dic``,
    ``_space_group_symop_magn_operation.xyz``, whose own examples are
    ``x+1/2,y+1/2,z,-1`` and ``-y,x,z+1/2,+1``).

    The coordinate action is x → R·x + t.  The **moment** action is
    ε·det(R)·R with R untransposed (:meth:`moment_matrix`), because a moment is
    an axial vector; see the module docstring for why a dimension count cannot
    check that.
    """

    rotation: tuple[tuple[int, int, int], ...]
    translation: tuple[Fraction, Fraction, Fraction]
    time_reversal: int

    def __post_init__(self) -> None:
        if self.time_reversal not in (1, -1):
            raise ValueError(
                f"time reversal is +1 or -1, not {self.time_reversal!r}; "
                f"magCIF writes it as the fourth field of the xyz string")

    # -- construction ----------------------------------------------------
    @classmethod
    def build(cls, rotation, translation, time_reversal: int
              ) -> MagneticOperator:
        """From anything array-like, with the translation reduced mod 1."""
        r = np.asarray(rotation)
        rot = tuple(tuple(int(round(float(r[i][j]))) for j in range(3))
                    for i in range(3))
        if not np.allclose(np.asarray(rot, dtype=float), r.astype(float),
                           atol=1e-9):
            raise ValueError(f"rotation part is not integral:\n{r}")
        tran = tuple(_as_fraction(v) % 1 for v in np.asarray(translation).ravel())
        return cls(rot, tran, int(time_reversal))

    @classmethod
    def from_xyz(cls, text: str) -> MagneticOperator:
        """Parse a magCIF ``x,y,z,±1`` operation string.

        The time-reversal field is **required**: a three-field string is an
        ordinary space-group operation and saying so is the caller's job, not
        this parser's guess.
        """
        parts = [p.strip() for p in str(text).split(",")]
        if len(parts) != 4:
            raise ValueError(
                f"magnetic operation {text!r} has {len(parts)} comma-separated "
                f"fields; magCIF gives four — three coordinates and the "
                f"time-reversal sign, e.g. '-x,y+1/2,-z,-1'")
        rows, tran = [], []
        for part in parts[:3]:
            coeff, const = _parse_component(part, _AXES)
            if any(c.denominator != 1 for c in coeff):
                raise ValueError(f"non-integral rotation coefficient in {text!r}")
            rows.append(tuple(int(c) for c in coeff))
            tran.append(const % 1)
        eps = parts[3]
        if eps not in ("+1", "1", "-1"):
            raise ValueError(
                f"time-reversal field of {text!r} is {eps!r}; magCIF writes "
                f"'+1' for an ordinary operation and '-1' for a time-reversed one")
        return cls(tuple(rows), tuple(tran), -1 if eps == "-1" else 1)

    # -- rendering -------------------------------------------------------
    def xyz(self) -> str:
        """The canonical magCIF string.  ``from_xyz(op.xyz()) == op``."""
        body = ",".join(_format_component(self.rotation[i], self.translation[i],
                                          _AXES) for i in range(3))
        return f"{body},{'+1' if self.time_reversal > 0 else '-1'}"

    def __str__(self) -> str:  # pragma: no cover - convenience
        return self.xyz()

    # -- algebra ---------------------------------------------------------
    @property
    def matrix(self) -> np.ndarray:
        """The rotation part as an ``(3, 3)`` int64 array."""
        return np.asarray(self.rotation, dtype=np.int64)

    @property
    def determinant(self) -> int:
        """det(R) — +1 for a proper rotation, −1 for an improper one.

        Expanded in integer arithmetic rather than through ``numpy.linalg.det``:
        the value decides a *sign* in :meth:`moment_matrix`, and a float
        determinant of an integer matrix is a rounding question nobody should
        have to ask.
        """
        r = self.rotation
        return (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
                - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
                + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))

    @property
    def is_translation(self) -> bool:
        """True for a (anti)centring: the rotation part is the identity."""
        return self.rotation == ((1, 0, 0), (0, 1, 0), (0, 0, 1))

    def __mul__(self, other: MagneticOperator) -> MagneticOperator:
        """Composition: ``(self * other)`` applies ``other`` first.

        Integer/``Fraction`` arithmetic throughout and no ``build`` call: the
        closure check runs |G|² of these over all 1651 groups, and going
        through numpy for a 3×3 integer product costs more than the whole rest
        of the check.
        """
        a, b, u, v = self.rotation, other.rotation, self.translation, \
            other.translation
        rot = tuple(tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j]
                          + a[i][2] * b[2][j] for j in range(3))
                    for i in range(3))
        tran = tuple((a[i][0] * v[0] + a[i][1] * v[1] + a[i][2] * v[2] + u[i]) % 1
                     for i in range(3))
        return MagneticOperator(rot, tran,
                                self.time_reversal * other.time_reversal)

    def moment_matrix(self) -> np.ndarray:
        """ε·det(R)·R — the action on a moment, an **axial** vector.

        The law is stated as M(R**r** + **t**) = θ·det(R)·R·M(**r**) by
        Gallego, Tasci, de la Flor, Perez-Mato & Aroyo (2012), *J. Appl.
        Cryst.* **45**, 1236 (MAGNEXT), eq. (3), p. 1239, and in prose
        by Perez-Mato et al. (2015), *Annu. Rev. Mater. Res.* **45**, 217,
        p. 220 — which is also where the ε (their θ) comes from.  **Not**
        Halpern & Johnson (1939): that paper gives the interaction vector and
        the powder average and states no transformation law at all (read page
        by page 2026-09-22; the words *axial*, *pseudovector* and *inversion*
        do not occur in it).  R is **not** transposed: see the module
        docstring.
        """
        return self.time_reversal * self.determinant * self.matrix

    def act_on_moment(self, moment) -> np.ndarray:
        """Image of a crystal-axis moment under this operation, in μ_B."""
        return self.moment_matrix() @ np.asarray(moment, dtype=np.float64)

    def act_on_site(self, xyz) -> np.ndarray:
        """Image of a fractional position, wrapped into [0, 1)."""
        t = np.array([float(v) for v in self.translation])
        return (self.matrix @ np.asarray(xyz, dtype=np.float64) + t) % 1.0

    def fixes_site(self, xyz, *, tol: float = SITE_TOL) -> bool:
        """Whether this operation maps the site onto itself modulo a lattice."""
        x = np.asarray(xyz, dtype=np.float64)
        t = np.array([float(v) for v in self.translation])
        d = self.matrix @ x + t - x
        return bool(np.all(np.abs(d - np.round(d)) <= tol))


IDENTITY = MagneticOperator(((1, 0, 0), (0, 1, 0), (0, 0, 1)),
                            (Fraction(0), Fraction(0), Fraction(0)), 1)
#: The pure time reversal 1'.  Its presence makes a group **grey** (type II),
#: which forbids every ordered moment.
TIME_REVERSAL = MagneticOperator(((1, 0, 0), (0, 1, 0), (0, 0, 1)),
                                 (Fraction(0), Fraction(0), Fraction(0)), -1)


def _as_fraction(value) -> Fraction:
    """Exact Fraction from an int, a Fraction, or a float that is one."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, (int, np.integer)):
        return Fraction(int(value))
    f = Fraction(float(value)).limit_denominator(24)
    if abs(float(f) - float(value)) > 1e-8:
        raise ValueError(
            f"translation component {value!r} is not a rational with a "
            f"denominator dividing 24; crystallographic translations are")
    return f


@dataclass(frozen=True)
class MagneticSpaceGroupId:
    """What spglib recognised an operator list as.

    ``uni_number`` is the 1-1651 sequential number, the row order of the
    published tables in BNS order (module docstring); ``bns_number`` and
    ``og_number`` the two settings' tabulated numbers; ``msg_type`` is 1-4
    in the usual sense (I colourless, II grey, III equi-class, IV
    black-and-white lattice).
    """

    uni_number: int
    bns_number: str
    og_number: str
    litvin_number: int
    number: int
    msg_type: int


@functools.lru_cache(maxsize=1)
def _number_index() -> tuple[dict[str, int], dict[str, int]]:
    """BNS-number → UNI and OG-number → UNI, built from spglib's own table."""
    bns: dict[str, int] = {}
    og: dict[str, int] = {}
    for uni in range(1, N_MAGNETIC_SPACE_GROUPS + 1):
        t = spglib.get_magnetic_spacegroup_type(uni)
        bns[t.bns_number] = uni
        og[t.og_number] = uni
    return bns, og


class LatticeNotPreserved(ValueError):
    """``MagneticGroup.transformed``: a conjugated rotation is not integral.

    The new cell's lattice is not invariant under the group's point group.  A
    marker for callers that must tell this from the other ``ValueError`` the
    method raises (the operation count disagreeing with |det P|, which says the
    target basis vectors are not lattice vectors); the text is unchanged.
    """


@dataclass(frozen=True)
class MagneticGroup:
    """A magnetic space group as the two magCIF loops that state it.

    ``operations`` are coset representatives — the
    ``_space_group_symop_magn_operation.xyz`` loop — and ``centerings`` the
    (anti)centring translations of the
    ``_space_group_symop_magn_centering.xyz`` loop, identity included.  The
    group is the set of products, :meth:`all_operations`.

    ``setting`` records where the operators are expressed; ``uni_number`` and
    the two tabulated numbers are metadata, carried when the group came from
    the database and ``None`` when it came from a user's strings.
    """

    operations: tuple[MagneticOperator, ...]
    centerings: tuple[MagneticOperator, ...] = (IDENTITY,)
    setting: str = "as given"
    uni_number: int | None = None
    bns_number: str | None = None
    og_number: str | None = None
    _cache: dict = field(default_factory=dict, repr=False, compare=False)

    # -- construction ----------------------------------------------------
    @classmethod
    def from_operations(cls, operations, **meta) -> MagneticGroup:
        """Canonicalise a flat operation list into (centerings, cosets).

        Splits off the pure-translation subgroup — which is what magCIF's
        centring loop is — and keeps, of each coset, the operation that
        sorts first under ``(rotation, translation, time_reversal)`` — a
        total order on ``MagneticOperator`` that depends only on the
        operation's own identity, never on the position it happened to
        occupy in ``operations``.  Raises ``ValueError`` naming the
        offending product when the list is not closed, when the identity is
        missing, or when the split does not reproduce the input set: those
        are the three ways a hand-written or transformed list stops being a
        group.

        **Order-independence (small-fixes-20260917, item 1).** Two callers
        that build the same group from the same *set* of operations, in a
        different order (``_candidate_group``'s seed dict walks
        ``stabilizer x cell.translations`` in whatever order those come in,
        and ``_close_operations`` can discover the same closure products in
        a different sequence for a differently-ordered seed), used to get
        back a ``MagneticGroup`` whose ``.operations`` picked a different
        coset representative — "the first one met" — for each caller.
        The consumer that made this matter is a later WP-1327 module, not in
        this tree: the site compiler there reads ``group.all_operations()``
        and keeps the *first* operation whose image matches a nuclear site,
        with no check that a later match would agree, so picking a different
        representative can silently pick a different, sign-disagreeing
        operation for that image (Q23 measured exactly this with an unordered
        ``set()`` in ``_close_operations``).  Sorting here, once, before
        the coset split, makes ``.operations``/``.centerings`` (and therefore
        ``.all_operations()``) bit-identical for any input order of the same
        set — the representative is now a property of the group, not of the
        caller's enumeration order — so no caller has to get its own
        enumeration order right for this to hold.

        **What guards that claim on this tree** is
        ``test_magnetic_operators.py``'s sort-stability test: the same set of
        operations, shuffled, gives a bit-identical
        ``operations``/``centerings``/``all_operations()``.  The second,
        belt-and-braces consistency check at the point of consumption lives in
        that later module and guards nothing here (Yue's review of #389,
        follow-ups: the claim had been stated against an absent module).
        """
        ops = tuple(sorted(dict.fromkeys(operations),
                           key=lambda op: (op.rotation, op.translation,
                                          op.time_reversal)))
        if IDENTITY not in ops:
            raise ValueError(
                "the operation list has no identity 'x,y,z,+1'; a magnetic "
                "space group is a group and every magCIF list states it")
        gap = _closure_gap(ops)
        if gap is not None:
            a, b = gap
            raise ValueError(
                f"the operation list is not closed: {a.xyz()!r} * {b.xyz()!r} "
                f"= {(a * b).xyz()!r}, which is not in it. A magnetic space "
                f"group must contain every product; check for a missing centring")
        seen = set(ops)
        centerings = tuple(op for op in ops if op.is_translation)
        reps: list[MagneticOperator] = []
        covered: set[MagneticOperator] = set()
        for op in ops:
            if op in covered:
                continue
            reps.append(op)
            covered.update(op * c for c in centerings)
        if covered != seen:
            raise ValueError(
                "the operation list does not split into centrings times coset "
                "representatives; it is not a union of cosets of its own "
                "translation subgroup")
        return cls(tuple(reps), centerings, **meta)

    @classmethod
    def from_xyz(cls, operations, centerings=None, **meta) -> MagneticGroup:
        """From magCIF strings: the operation loop and the centring loop.

        ``centerings`` may be omitted, in which case the operation list is
        taken to be the whole group (which is how a magCIF without a centring
        loop states one).
        """
        ops = [MagneticOperator.from_xyz(s) for s in operations]
        cent = ([MagneticOperator.from_xyz(s) for s in centerings]
                if centerings is not None else [IDENTITY])
        for c in cent:
            if not c.is_translation:
                raise ValueError(
                    f"{c.xyz()!r} is in the centring loop but its rotation part "
                    f"is not the identity; magCIF requires that of "
                    f"_space_group_symop_magn_centering.xyz")
        return cls.from_operations([c * o for o in ops for c in cent], **meta)

    # -- the group itself ------------------------------------------------
    def all_operations(self) -> tuple[MagneticOperator, ...]:
        """Every operation of the group: centrings times coset representatives."""
        if "all" not in self._cache:
            self._cache["all"] = tuple(dict.fromkeys(
                c * o for o in self.operations for c in self.centerings))
        return self._cache["all"]

    @property
    def order(self) -> int:
        """|G| in the cell the operators are expressed in."""
        return len(self.all_operations())

    @property
    def is_grey(self) -> bool:
        """Whether 1' is in the group (a type II, paramagnetic, group)."""
        return TIME_REVERSAL in self.all_operations()

    def xyz_strings(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The two magCIF loops, ``(operation.xyz, centering.xyz)``."""
        return (tuple(op.xyz() for op in self.operations),
                tuple(op.xyz() for op in self.centerings))

    # -- settings --------------------------------------------------------
    def transformed(self, transform, origin_shift=None) -> MagneticGroup:
        """This group re-expressed in another setting.

        ``transform`` is (P, p) in the sense of magCIF's
        ``_space_group_magn.transform_BNS_Pp_abc``: the basis vectors and
        origin of the **current** setting carried to those of the BNS setting,
        (a', b', c') = (a, b, c)·P with the shift p in the current setting's
        lattice coordinates.  This method goes the way a caller needs — it
        takes a group given in the *BNS* setting and returns it in the setting
        that tag describes — so it is the inverse map: W → P·W·P⁻¹,
        w → P·w + (I − P·W·P⁻¹)·p.

        The lattice is completed as well as conjugated.  When |det P| ≠ 1 the
        two cells hold different numbers of lattice points, so the images of
        the new basis vectors are added to the centring group and the coset
        representatives are re-derived; without that step the result is a
        *subgroup* wearing the right symbol, and its site multiplicities are
        wrong.  Raises ``ValueError`` if any conjugated rotation is not
        integral (the transform does not map this group's lattice to a
        lattice) or if the current cell is not a cell of the group.

        A target cell may be sheared — (a, b, a+c), say — and the result is
        still the right group, whose integer action is right on fractional
        components.  It is not the crystal-axis action there, so the moment
        methods of the result refuse it by name (:meth:`axis_mixing`).
        """
        p_matrix, shift = (parse_transform(transform)
                           if isinstance(transform, str)
                           else (_rational_matrix(transform),
                                 _rational_vector(origin_shift
                                                  if origin_shift is not None
                                                  else (0, 0, 0))))
        inv = _rational_inverse(p_matrix)
        moved: list[MagneticOperator] = []
        for op in self.all_operations():
            w = [[Fraction(int(v)) for v in row] for row in op.rotation]
            conj = _matmul(_matmul(p_matrix, w), inv)
            if any(v.denominator != 1 for row in conj for v in row):
                raise LatticeNotPreserved(
                    f"transform {format_transform(p_matrix, shift)!r} sends "
                    f"{op.xyz()!r} to a non-integral rotation; it does not map "
                    f"this group's lattice onto a lattice")
            tran = _matvec(p_matrix, list(op.translation))
            back = _matvec([[c - (i == j) for j, c in enumerate(row)]
                            for i, row in enumerate(conj)], list(shift))
            moved.append(MagneticOperator.build(
                [[int(v) for v in row] for row in conj],
                [tran[i] - back[i] for i in range(3)], op.time_reversal))
        # the new cell may hold lattice points the old one did not: the images
        # of the *old* basis vectors are translations of the group, and modulo
        # the new cell they are the extra centrings
        extra = [MagneticOperator.build(np.eye(3, dtype=int),
                                        [p_matrix[i][j] for i in range(3)], 1)
                 for j in range(3)]
        out = MagneticGroup.from_operations(
            _close(moved + extra),
            setting=f"transformed by {format_transform(p_matrix, shift)}",
            uni_number=self.uni_number, bns_number=self.bns_number,
            og_number=self.og_number)
        # |G| scales with the cell volume, so the two orders pin each other:
        # too few means the lattice was conjugated but not completed, too many
        # means the new cell is not a cell of this group at all (its basis
        # vectors are not lattice vectors), and both are silent otherwise
        det = abs(_rational_determinant(p_matrix))
        if out.order * det != self.order:
            raise ValueError(
                f"transform {format_transform(p_matrix, shift)!r} gives "
                f"{out.order} operations where |det P| = {det} demands "
                f"{Fraction(self.order) / det}; the target cell is not a cell "
                f"of this group")
        return out

    # -- sites and moments ------------------------------------------------
    def axis_mixing(self) -> tuple[MagneticOperator, int, int] | None:
        """An operation no cell of this setting can give a crystal-axis action of R, or ``None``.

        On crystal-axis components an operation acts by D·R·D⁻¹, D = diag(a, b,
        c), which is the integer R exactly when every nonzero off-diagonal R_ij
        joins two axes of equal length.  A hexagonal 3-fold mixes a and b, and a
        hexagonal cell has a = b, so it is fine; so is a monoclinic group stated
        on its hexagonal parent's axes, as MAGNDATA states many.  A **sheared**
        cell is not: in MnF₂'s 136.499 restated in (a, b, a+c), |a+c| = |a| would
        need c = 0.  This asks the question exactly that way — is there a
        positive-definite metric the group admits (RᵀGR = G over its rotations)
        in which every pair of axes some operation mixes has equal length — and
        returns ``(operation, i, j)`` for the first operation whose mixed pair
        (i, j) makes the answer no, ``None`` when there is such a cell.

        ``None`` is a statement about the setting, not about a particular cell: a
        cell that breaks one of those equalities still gets the wrong action, and
        it is the cell's constraints (``symmetry.cell_constraints`` on the
        nuclear group) that hold it to them.  Every tabulated setting returns
        ``None`` (module docstring).
        """
        if "axis_mixing" not in self._cache:
            ops = sorted(self.all_operations(),
                         key=lambda o: (o.rotation, o.translation, o.time_reversal))
            metrics = adp_basis([np.array(r, dtype=int).T
                                 for r in sorted({op.rotation for op in ops})])
            found = None
            pairs: list[tuple[int, int]] = []
            for op in ops:
                mixed = [(i, j) for i in range(3) for j in range(i + 1, 3)
                         if (op.rotation[i][j] or op.rotation[j][i]) and (i, j) not in pairs]
                if not mixed:
                    continue
                pairs.extend(mixed)
                if not _admits_equal_lengths(metrics, pairs):
                    found = (op, *mixed[-1])
                    break
            self._cache["axis_mixing"] = found
        return self._cache["axis_mixing"]

    def _refuse_crystal_axis_action(self, what: str) -> None:
        """Raise when the integer action is not the crystal-axis one (:meth:`axis_mixing`)."""
        mixing = self.axis_mixing()
        if mixing is None:
            return
        op, i, j = mixing
        raise ValueError(
            f"{what} works on crystal-axis moment components, and in this setting "
            f"({self.setting}) the operation {op.xyz()!r} mixes the {_ABC[i]} and "
            f"{_ABC[j]} axes, and no cell of this setting has them equal in length. Its "
            f"crystal-axis action is D·R·D⁻¹ with D = diag(a, b, c), not the integer "
            f"R, and a MagneticGroup carries no cell to build D from, so the answer "
            f"would be wrong. Restate the structure in a cell where no operation "
            f"mixes axes of unequal length (every tabulated setting is one), or work "
            f"in fractional components with the module-level "
            f"allowed_moment_basis(group.site_stabilizer(xyz))")

    def site_stabilizer(self, xyz, *, tol: float = SITE_TOL
                        ) -> tuple[MagneticOperator, ...]:
        """Every operation of the group that maps this site onto itself.

        The site-symmetry group of x, with the time-reversal signs kept — those
        are what turns the ordinary stabiliser into the magnetic one, and what
        makes a grey group forbid a moment everywhere.

        This is a **geometric** test in whatever cell ``self`` is expressed in
        — it says nothing about a k-driven return-vector phase (Q22).  For an
        ordinary, already-resolved magnetic space group there is no such phase
        to miss: every translation of the group is an exact lattice vector of
        that group's own cell, full stop.  A group built from a k-driven
        isotropy subgroup in its own magnetic cell (:mod:`.isotropy`'s
        ``_candidate_group``) is different: an atom's own return-vector phase
        lives in the *parent*-cell little group the magnetic cell was folded
        from, not in this cell (where, by the magnetic cell's own defining
        property `{t : k·t ∈ ℤ}`, every integer lattice vector dots to an
        integer with k and the phase this method could recover here is
        always +1 — recomputing it needs the parent-cell rotation,
        translation and k directly, which is what
        ``isotropy.MagneticCandidate.in_allowed_span`` does, feeding the
        result to :func:`allowed_moment_basis`/:func:`allowed_displacement_
        basis`'s ``phases`` argument instead of asking this method for it).
        """
        return tuple(op for op in self.all_operations()
                     if op.fixes_site(xyz, tol=tol))

    def site_orbit(self, xyz, moment=None, *, tol: float = SITE_TOL):
        """Distinct images of a site, and of a moment carried on it.

        Returns ``(positions, moments)`` with ``moments`` ``None`` when no
        moment was given.  Raises ``ValueError`` naming the site when two
        operations reach the same image with **different** moments — which is
        exactly what a moment outside the allowed subspace does, and is the
        cheapest test that a stated structure is consistent with its own
        symmetry.

        The moment is in crystal-axis components, so with a moment this refuses
        a setting whose integer action is not the crystal-axis one
        (:meth:`axis_mixing`); the positions alone are cell-free.
        """
        if moment is not None:
            self._refuse_crystal_axis_action("site_orbit with a moment")
        positions: list[np.ndarray] = []
        moments: list[np.ndarray] = []
        m = None if moment is None else np.asarray(moment, dtype=np.float64)
        for op in self.all_operations():
            p = op.act_on_site(xyz)
            mm = None if m is None else op.act_on_moment(m)
            for q, w in zip(positions, moments if m is not None
                            else [None] * len(positions)):
                d = np.abs(p - q)
                if np.all(np.minimum(d, 1.0 - d) <= tol):
                    if mm is not None and not np.allclose(w, mm, atol=1e-8):
                        raise ValueError(
                            f"moment {np.array2string(m, precision=4)} on site "
                            f"{np.array2string(np.asarray(xyz, dtype=float), precision=4)} "
                            f"is not consistent with this group: {op.xyz()!r} "
                            f"sends it to {np.array2string(mm, precision=4)} on "
                            f"an image that already carries "
                            f"{np.array2string(w, precision=4)}. The moment is "
                            f"outside the allowed subspace of the site")
                    break
            else:
                positions.append(p)
                if mm is not None:
                    moments.append(mm)
        return (np.asarray(positions),
                None if m is None else np.asarray(moments))

    def allowed_moment_basis(self, xyz, *, tol: float = SITE_TOL) -> np.ndarray:
        """Integer basis of the moments this group allows on a site, ``(k, 3)``.

        Rows are crystal-axis directions: m(θ) = Σₖ θₖ·rowₖ, in μ_B.  An empty
        ``(0, 3)`` array means the site carries no moment — which is what a grey
        group gives everywhere, and what a site on a 1'-type special position
        gives in any group.

        Same construction as :func:`~rietx.crystallography.wyckoff.adp_basis`
        one tensor rank down: the allowed patterns span ∩ ker(A(op) − I) over
        the site's stabiliser, with A the **axial** action ε·det(R)·R.

        Refuses, naming the operation, a setting in which that integer action is
        not the crystal-axis action (:meth:`axis_mixing`): a sheared cell such as
        (a, b, a+c), which :meth:`transformed` can produce.
        """
        self._refuse_crystal_axis_action("allowed_moment_basis")
        return allowed_moment_basis(self.site_stabilizer(xyz, tol=tol))

    # -- identification ---------------------------------------------------
    def identify(self, lattice=None, *, symprec: float = 1e-5
                 ) -> MagneticSpaceGroupId:
        """Which of the 1651 groups this is (spglib); raises when unnamed."""
        return identify(self, lattice=lattice, symprec=symprec)

    def identification(self, lattice=None, *, symprec: float = 1e-5
                       ) -> MagneticIdentification:
        """What this group is, named or not — see :func:`identification`."""
        return identification(self, lattice=lattice, symprec=symprec)


def allowed_moment_basis(operations, *, phases=None, transpose: bool = False,
                         use_determinant: bool = True,
                         use_time_reversal: bool = True) -> np.ndarray:
    """Integer basis of the moments invariant under a set of operations.

    ``operations`` is the site's magnetic stabiliser.  A moment is an axial
    vector, so an operation acts on it as ε·det(R)·R (Gallego et al., 2012,
    *J. Appl. Cryst.* **45**, 1236, eq. (3), p. 1239, for the law; Perez-Mato et
    al., 2015, *Annu. Rev. Mater. Res.* **45**, 217, p. 220, for it in prose and
    for ε), and the allowed directions are
    the simultaneous fixed points, ∩ ker(ε·det(R)·R − I).  The algebra is exact
    over ``Fraction`` and the basis is the deterministic smallest-integer one
    ``wyckoff._nullspace_int`` returns, so a test may compare arrays exactly.

    ``phases`` (Q22) is an optional sequence, one exact ±1 per operation,
    multiplying the required eigenvalue on top of ε·det(R): an atom's own
    return-vector phase, for a stabiliser built from a k-driven isotropy
    subgroup where one atom-independent ε per operator is not the whole
    story (see :meth:`MagneticGroup.site_stabilizer`'s docstring).  Defaults
    to all +1, which is the ordinary, already-resolved magnetic-space-group
    case this function has always served — passing it changes nothing for
    every caller but ``isotropy.MagneticCandidate.in_allowed_span``, which
    computes each phase from :mod:`~rietx.crystallography.representation.modes`'s
    ``SiteRepresentation.permutation.phases``.

    The three other keyword flags exist **only** so a test can build the wrong
    action on purpose and show that the span test catches it; nothing in the
    package calls them, and each defaults to the physics.  ``transpose=True``
    is the Rᵀ trap, and it is invisible outside a trigonal or hexagonal
    setting.

    ``operations`` is materialised first, so a generator is accepted: it is
    read twice below (``len`` and the ``zip``), and this is a public export
    whose old body took one (Yue's review of #389, follow-ups).
    """
    operations = list(operations)
    if phases is None:
        phases = [1] * len(operations)
    elif len(phases) != len(operations):
        raise ValueError(
            f"phases has {len(phases)} entries for {len(operations)} operations; "
            f"one phase per operation is required")
    rows: list[list[Fraction]] = []
    for op, phase in zip(operations, phases):
        r = op.matrix
        a = (r.T if transpose else r)
        factor = int(phase)
        if use_determinant:
            factor *= op.determinant
        if use_time_reversal:
            factor *= op.time_reversal
        a = factor * a
        for i in range(3):
            rows.append([Fraction(int(a[i][j]) - (i == j)) for j in range(3)])
    if not rows:
        return np.eye(3, dtype=np.int64)
    return _nullspace_int(rows, 3)


def allowed_displacement_basis(operations, *, phases=None) -> np.ndarray:
    """Integer basis of the displacements invariant under a set of operations.

    ``operations`` is the site's magnetic stabiliser.  A displacement is a
    **polar** vector, so its action under {R|t} is plain R — no determinant,
    no time-reversal sign, because time reversal does not move an atom — and
    the allowed directions are the simultaneous fixed points, ∩ ker(R − I),
    same construction as :func:`~rietx.crystallography.wyckoff.coordinate_basis`
    one rank down from the tensor algebra here.  This is what
    :meth:`MagneticCandidate.in_allowed_span` must check for
    ``kind="displacive"``: using the axial action (:func:`allowed_moment_basis`)
    on a displacement is the same physics error the module docstring of
    :mod:`~rietx.crystallography.magnetic.isotropy` warns about, and it is
    invisible to a dimension count.

    ``phases`` (Q22) is an optional sequence, one exact ±1 per operation: an
    atom's own return-vector phase, which a displacement needs exactly as
    much as a moment does — it is a fact about how the *site* returns under
    {R|t} at this k, not about time reversal, so it does not appear or
    disappear with ``kind`` (see :meth:`MagneticGroup.site_stabilizer`'s
    docstring).  Defaults to all +1 (every other caller, and every
    ``kind="displacive"`` call before Q22, which is the bug this brief fixes:
    the polar action alone, with no return-vector phase, can only ever demand
    the +1 eigenspace of R).

    **The convention, and where it is stated.**  *Polar* is defined by the
    transformation law itself, v′ = R·v, against the axial v′ = ε·det(R)·R·v
    that :func:`allowed_moment_basis` cites Gallego et al. (2012) eq. (3) for;
    that
    a *displacement* is the polar one is stated by the authors of the displacive
    half of this construction — Campbell, Stokes, Tanner & Hatch, 2006,
    *J. Appl. Cryst.* **39**, 607–614, § 4.5 "Order-parameter types and
    tensors", p. 611: atomic displacement modes have order parameters that
    transform "like polar first-rank tensors under the matrix operations of the
    irrep" (read from the paper, 2026-09-22).  That paper says nothing about
    moments; the axial law above rests on Gallego et al. (2012) eq. (3), p. 1239,
    and Perez-Mato et al. (2015) p. 220.

    ``operations`` is materialised first, so a generator is accepted — it is
    read twice below — the same sibling defect as in
    :func:`allowed_moment_basis`.
    """
    operations = list(operations)
    if phases is None:
        phases = [1] * len(operations)
    elif len(phases) != len(operations):
        raise ValueError(
            f"phases has {len(phases)} entries for {len(operations)} operations; "
            f"one phase per operation is required")
    rows: list[list[Fraction]] = []
    for op, phase in zip(operations, phases):
        r = int(phase) * op.matrix
        for i in range(3):
            rows.append([Fraction(int(r[i][j]) - (i == j)) for j in range(3)])
    if not rows:
        return np.eye(3, dtype=np.int64)
    return _nullspace_int(rows, 3)


def in_span(basis: np.ndarray, vector, *, atol: float = 1e-6) -> bool:
    """Whether a moment lies in the span of a constraint basis.

    **The test to write, in place of a dimension count.**  A wrong symmetry
    action keeps the dimension of the allowed subspace right in every crystal
    system (root ``CLAUDE.md``, the Rᵀ trap; ``wyckoff.adp_basis`` and
    ``indexing.qspace.metric_basis`` carry the same warning), so only asking
    whether a *known* moment lies in the span can fail.
    """
    v = np.asarray(vector, dtype=np.float64).reshape(3)
    b = np.asarray(basis, dtype=np.float64).reshape(-1, 3)
    if len(b) == 0:
        return bool(np.all(np.abs(v) <= atol))
    coeff, *_ = np.linalg.lstsq(b.T, v, rcond=None)
    return bool(np.allclose(b.T @ coeff, v, atol=atol))


# ---------------------------------------------------------------------------
# the database
# ---------------------------------------------------------------------------
def magnetic_group(spec, *, hall_number: int = 0) -> MagneticGroup:
    """The magnetic space group named by a UNI, BNS or OG number.

    ``spec`` is a UNI number as an ``int`` (1-1651), or a number *string*: a
    BNS number ``"136.499"``, an OG number ``"136.5.1156"``, or a UNI number
    ``"1159"``.  A Shubnikov **symbol** is refused by name — spglib publishes
    no symbol table and guessing one is how a fit ends up under the wrong
    group.

    The operators come back in spglib's database setting, in the **BNS**
    description: an OG number resolves to the same group but *not* to
    OG-setting operators.  For the default ``hall_number`` that setting is the
    reference setting of the published tables for 1424 of the 1651 groups and
    is **not** for 227, measured against the generators of Campbell, Stokes,
    Perez-Mato & Rodríguez-Carvajal (2022), *Acta Cryst.* A**78**, 99,
    supporting information Table S3, closed into groups.  The 218 groups built
    on a space group with two origin choices come back in origin choice 1
    where that table has choice 2; :func:`database_settings` lists the
    settings on offer with the ``hall_number`` of each.  Nine orthorhombic
    groups (BNS 16.3, 27.80, 32.137, 34.158, 35.167, 37.182, 42.221, 43.226,
    44.231) come back as that table's generators with two axes exchanged (b
    and c for 16.3, a and b for the rest), and no ``hall_number`` on offer
    changes that, so a moment typed on the crystal axes is a different
    structure in the two.  ``MagneticSymmetry`` refuses those nine by number
    for that reason (:func:`_number_with_two_settings`); here they come back as
    the database has them, and ``.transformed('b,a,c;0,0,0')``
    (``'a,c,b;0,0,0'`` for 16.3) is the published setting.  The BNS-setting
    machine-readable
    tables spglib carries are **Stokes & Campbell's** (Perez-Mato et al. 2015
    p. 220; Gallego et al. 2016a p. 1753); Litvin (2013), *Magnetic Group
    Tables*, numbers and organises its groups on the **Opechowski–Guccione**
    description and prints BNS symbols only as a comparison column, so it is
    the source of the group *tabulation*, not of this setting.
    :attr:`MagneticGroup.setting` records which it was.  Carry a file's own
    ``_space_group_magn.transform_BNS_Pp_abc`` through
    :meth:`MagneticGroup.transformed` to reach the setting a magCIF is written
    in.
    """
    uni = _resolve_uni(spec)
    # ``hall_number`` is **caller input**, and a value outside spglib's table is
    # the one way this call declines.  It declines two ways depending on
    # ``spglib.error.OLD_ERROR_HANDLING``: ``None`` in the legacy mode, a
    # ``SpglibError`` when the flag is off.  The flag is process-global (the
    # ``SPGLIB_OLD_ERROR_HANDLING`` environment variable outranks it), and
    # spgrep 0.7-0.8 flipped it at import, which made the authored message
    # below unreachable (Yue's round-3 review of #389:
    # ``magnetic_group(1, hall_number=9999)`` gave this ``ValueError`` in the
    # legacy mode and ``SpglibCppError: spacegroup search failed`` in the raise
    # mode).  Both modes must reach the same sentence.
    try:
        data = spglib.get_magnetic_symmetry_from_database(uni, hall_number)
    except spglib.error.SpglibError:  # the same refusal, the other error mode
        data = None
    if data is None:
        raise ValueError(f"spglib has no magnetic space group for UNI {uni}"
                         f" in Hall setting {hall_number}")
    t = spglib.get_magnetic_spacegroup_type(uni)
    ops = [MagneticOperator.build(r, [Fraction(int(round(v * 24)), 24)
                                      for v in tr], -1 if e else 1)
           for r, tr, e in zip(data["rotations"], data["translations"],
                               data["time_reversals"])]
    setting = ("BNS standard setting (spglib magnetic database, "
               "Stokes & Campbell tables)" if hall_number == 0
               else f"spglib magnetic database, Hall number {hall_number}")
    return MagneticGroup.from_operations(
        ops, setting=setting, uni_number=uni, bns_number=t.bns_number,
        og_number=t.og_number)


@functools.lru_cache(maxsize=1)
def _halls_by_number() -> dict[int, tuple[tuple[int, str, str], ...]]:
    """Space-group number → the Hall settings spglib's tables hold for it."""
    out: dict[int, list[tuple[int, str, str]]] = {}
    for hall in range(1, 531):
        t = spglib.get_spacegroup_type(hall)
        out.setdefault(int(t.number), []).append(
            (hall, str(t.international_short), str(t.choice)))
    return {k: tuple(v) for k, v in out.items()}


@dataclass(frozen=True)
class DatabaseSetting:
    """One setting spglib's magnetic database can serve a group in."""

    hall_number: int
    symbol: str
    choice: str
    is_default: bool


def database_settings(spec) -> tuple[DatabaseSetting, ...]:
    """Which settings :func:`magnetic_group` can produce this group in.

    The magnetic twin of :func:`~rietx.crystallography.symmetry.setting_alternatives`,
    and it exists for the same reason: **the default is a choice, and a
    published structure is often in the other one**.  Measured on
    Cd₂Os₂O₇ (BNS 227.131, Fd-3m'): spglib's default is origin choice 1, the
    published structure is origin choice 2, and the Os moment along [111] is
    *allowed* at (0,0,0) in choice 2 and **forbidden** there in choice 1 — the
    site symmetry is -3m in one and -43m in the other.  Nothing in the round
    trip catches that (spglib identifies its own output either way).  The
    moment catches it only where, as there, the two settings give the site
    different symmetry: :meth:`MagneticGroup.site_orbit` and the ``Phase``
    span test then refuse a moment that does not fit.  Where the moment is
    allowed in both, it is not caught by the moment at all — it propagates
    over the wrong operations (254 of 1767 cases over the 24 two-origin
    families, issue #597; ``P n n n:2`` with ``48.259`` compiles to a structure
    spglib names 13.69).  That case is refused where a statement enters (the readers and
    ``Refinement``) by the magnetic-symmetry check
    (:func:`~rietx.crystallography.magnetic.scattering.check_group_is_structure_symmetry`),
    because the default setting's operations do not map the stated structure
    onto itself; the remedy is the matching ``hall_number`` from here.

    ``is_default`` marks the setting ``hall_number=0`` gives.

    The skip below is the sibling of :func:`magnetic_group`'s refusal and is
    written the same way, but **no caller can make it fire**: this function
    takes its Hall numbers from spglib's own table (:func:`_halls_by_number`
    walks 1-530), so the argument is never out of range and the only reachable
    ``None`` would be a database entry spglib itself declines to serve.  It is
    caught rather than left bare because the two error modes must agree even on
    a branch nothing reaches — under ``OLD_ERROR_HANDLING = False`` an
    uncaught refusal would *raise* out of this function where it used to skip.
    """
    uni = _resolve_uni(spec)
    number = int(spglib.get_magnetic_spacegroup_type(uni).number)
    default = magnetic_group(uni).all_operations()
    out: list[DatabaseSetting] = []
    for hall, symbol, choice in _halls_by_number().get(number, ()):
        try:
            data = spglib.get_magnetic_symmetry_from_database(uni, hall)
        except spglib.error.SpglibError:  # the same refusal, the other mode
            data = None
        if data is None:
            continue
        same = set(magnetic_group(uni, hall_number=hall).all_operations()) == \
            set(default)
        out.append(DatabaseSetting(hall, symbol, choice, same))
    return tuple(out)


#: BNS numbers whose default database setting is the published generators with
#: two axes exchanged, each with its symbol and the magCIF transform
#: (P,p) that exchanges them, so no origin shift carries one setting to the
#: other.  Measured: the default setting of each of the 1651 groups against the
#: generators of Campbell, Stokes, Perez-Mato & Rodríguez-Carvajal (2022),
#: *Acta Cryst.* A**78**, 99, supporting information Table S3, closed into
#: groups; the symbols are that table's.  These nine are in none of the
#: settings :func:`database_settings` offers.
_AXES_EXCHANGED_BNS = {
    "16.3": ("P2'2'2", "a,c,b;0,0,0"),
    "27.80": ("Pc'c2'", "b,a,c;0,0,0"),
    "32.137": ("Pb'a2'", "b,a,c;0,0,0"),
    "34.158": ("Pn'n2'", "b,a,c;0,0,0"),
    "35.167": ("Cm'm2'", "b,a,c;0,0,0"),
    "37.182": ("Cc'c2'", "b,a,c;0,0,0"),
    "42.221": ("Fm'm2'", "b,a,c;0,0,0"),
    "43.226": ("Fd'd2'", "b,a,c;0,0,0"),
    "44.231": ("Im'm2'", "b,a,c;0,0,0"),
}


def _two_settings(group: MagneticGroup):
    """For one of the nine of :data:`_AXES_EXCHANGED_BNS`: its symbol, the
    transform from the database's setting to the published one, the two axes
    it exchanges (``"a and b"``), and the operations of the published and of
    the database setting as xyz strings with time reversal.  ``None`` for any
    other group.  Every text that names both settings takes them from here,
    so the lists agree wherever they are printed."""
    row = _AXES_EXCHANGED_BNS.get(group.bns_number)
    if row is None:
        return None
    symbol, transform = row
    pair = "b and c" if transform.startswith("a,c,b") else "a and b"
    database, _ = group.xyz_strings()
    published, _ = group.transformed(transform).xyz_strings()
    return symbol, transform, pair, list(published), list(database)


def _number_with_two_settings(group: MagneticGroup, spec) -> str | None:
    """Why the number ``spec`` cannot stand for ``group`` alone, or ``None``.

    Nine orthorhombic groups (:data:`_AXES_EXCHANGED_BNS`) are served by
    spglib's database with two axes exchanged against the published reference
    setting, the one the BNS symbol reads in: ``Pc'c2'`` (27.80) primes the
    glide normal to **a**, and the database's operators prime the one normal
    to **b**.  A moment typed on the crystal axes is a different magnetic
    structure in the two, and a number says nothing about which is meant, so
    :class:`~rietx.schemas.structure.MagneticSymmetry` refuses the number and
    this is the text: both settings by their operators, and the operator list
    that states each.  :func:`magnetic_group` itself still returns the
    database's setting, as its docstring says; it is what both lists are
    built from.
    """
    lists = _two_settings(group)
    if lists is None:
        return None
    symbol, transform, pair, published, database = lists
    return (
        f"magnetic_symmetry={spec!r} names BNS {group.bns_number} ({symbol}; "
        f"OG {group.og_number}, UNI {group.uni_number}), one of nine "
        f"orthorhombic groups whose number alone does not say which of two "
        f"settings is meant. The published reference setting, the one the "
        f"symbol reads in (Campbell, Stokes, Perez-Mato & Rodríguez-Carvajal "
        f"2022, Acta Cryst. A78, 99, supporting information Table S3), has "
        f"the operations {'; '.join(published)}. spglib's database setting, "
        f"which a number resolved to in rietx 1.14.0 and earlier, is that "
        f"with {pair} exchanged: {'; '.join(database)}. The centring "
        f"translations are the same in both. A moment given on the crystal "
        f"axes is a different magnetic structure in the two, so state the "
        f"setting the structure is in by its operator list: with g = "
        f"rietx.crystallography.magnetic.operators.magnetic_group("
        f"{group.bns_number!r}), the published setting is "
        f"g.transformed({transform!r}) and the database setting is g itself; "
        f"take operations, centerings = <that group>.xyz_strings() and pass "
        f"MagneticSymmetry(operations=list(operations), centerings="
        f"list(centerings), bns_number={group.bns_number!r}). A magCIF is "
        f"read by its own operator loops and a saved structure keeps its "
        f"operator list, so neither is affected")


def _transform_to_reference_setting(uni: int) -> str | None:
    """magCIF's ``transform_BNS_Pp_abc`` for the default database setting of a
    group, where it is known: the identity, or ``None``.

    ``_space_group_magn.transform_BNS_Pp_abc`` is the (P,p) from the setting
    the operators are in to the BNS reference setting, so the identity is a
    claim that the two are one.  It holds for 1424 of the 1651 groups and
    fails for 227 (same measurement as :data:`_AXES_EXCHANGED_BNS`):

    * the 218 groups whose BNS number is built on a space group with two
      origin choices in spglib's Hall table (24 space groups).  The database
      serves origin choice 1 and the published generators are in choice 2, so
      the true transform is an origin shift.  Nothing here computes it;
    * the nine of :data:`_AXES_EXCHANGED_BNS`, whose true transform exchanges
      two axes.  A number that names one of them is refused before this is
      asked (:func:`_number_with_two_settings`).

    For those the answer is ``None``, "not known", which
    ``MagneticSymmetry.setting`` already means and which the magCIF writer
    renders by leaving the item out.  A transform nobody computed is not
    written as the identity.
    """
    kind = spglib.get_magnetic_spacegroup_type(uni)
    choices = {choice for _, _, choice
               in _halls_by_number().get(int(kind.number), ())}
    if {"1", "2"} <= choices or kind.bns_number in _AXES_EXCHANGED_BNS:
        return None
    return "a,b,c;0,0,0"


def _resolve_uni(spec) -> int:
    """UNI number from a UNI int, or a UNI/BNS/OG number string."""
    if isinstance(spec, (int, np.integer)) and not isinstance(spec, bool):
        uni = int(spec)
        if not 1 <= uni <= N_MAGNETIC_SPACE_GROUPS:
            raise ValueError(
                f"UNI number {uni} is outside 1-{N_MAGNETIC_SPACE_GROUPS}; "
                f"there are {N_MAGNETIC_SPACE_GROUPS} magnetic space groups")
        return uni
    text = str(spec).strip()
    if not re.fullmatch(r"\d+(\.\d+)*", text):
        raise ValueError(
            f"{text!r} is not a magnetic space-group number. This package takes "
            f"a UNI number (1-{N_MAGNETIC_SPACE_GROUPS}), a BNS number "
            f"('136.499') or an OG number ('136.5.1156'), never a Shubnikov "
            f"symbol: spglib publishes no symbol table, so a symbol cannot be "
            f"resolved here. Give the number, or give the operator list")
    bns, og = _number_index()
    dots = text.count(".")
    if dots == 1 and text in bns:
        return bns[text]
    if dots == 2 and text in og:
        return og[text]
    if dots == 0:
        return _resolve_uni(int(text))
    kind = {1: "BNS", 2: "OG"}.get(dots, "magnetic space-group")
    raise ValueError(f"{text!r} is not a {kind} number in spglib's table")


@dataclass(frozen=True)
class MagneticIdentification:
    """What an operator list *is*, whether or not it has a name.

    **Why a result object rather than a refusal.**  A magnetic space group in a
    cell no tabulated setting looks like is a perfectly good group — the
    refinable object of decision D-4 is the operator list, and every orbit,
    every allowed-moment subspace and every structure factor is computed from
    that list and never from a symbol.  Being unnamed costs a *label* and
    nothing else.  Before this class the only channel was
    :func:`identify`'s ``ValueError``, so a caller had two options: drop the
    case, or store ``None`` and lose the reason with it.  On spglib 2.7.0 the
    all-group k-sweep (2744 rows, all 230 settings, k ∈ {0,½}³) reached 29
    such cases.  spglib 2.8.0 names every one of them.  Its only magnetic
    change is the corrected time-reversal flags of UNI 282-284, though some
    of the 29 now resolve outside that family (UNI 133 and 275 among them).
    The channel stays for any list spglib cannot match.

    ``named`` is the one thing a caller must branch on.  ``group_id`` is
    :class:`MagneticSpaceGroupId` when named and ``None`` when not;
    ``operations`` is always the magCIF ``x,y,z,±1`` list, which is the stored
    form either way; ``closest_type`` is the Hermann-Mauguin symbol of the
    *nuclear* type this list's point group and lattice belong to, so a report
    can say "a monoclinic subgroup of type P2/m, unnamed in this cell" rather
    than "unidentified"; ``reason`` is empty when named and spglib's refusal
    when not.
    """

    named: bool
    group_id: MagneticSpaceGroupId | None
    operations: tuple[str, ...]
    closest_type: str
    reason: str

    @property
    def bns_number(self) -> str:
        """The BNS number, or ``"unnamed"`` — what a label prints."""
        return "unnamed" if self.group_id is None else self.group_id.bns_number

    @property
    def msg_type(self) -> int | None:
        return None if self.group_id is None else self.group_id.msg_type


def _closest_nuclear_type(ops) -> str:
    """The H-M symbol of the nuclear type these magnetic operations belong to.

    ε is dropped and the translations are kept, then
    ``symmetry._closest_type`` answers with the tabulated group having this
    list's point group and lattice — which is what "the closest standard type"
    can honestly mean for a list no symbol reproduces.  Empty when even that
    does not resolve.
    """
    from ..symmetry import _closest_type

    triplets = tuple(op.xyz().rsplit(",", 1)[0] for op in ops)
    try:
        found = _closest_type(triplets)
    except ValueError:                   # pragma: no cover - unparsable list
        return ""
    return "" if found is None else str(found.xhm())


def identification(group, lattice=None, *, symprec: float = 1e-5
                   ) -> MagneticIdentification:
    """What this operator list is — **never a refusal**.

    The non-raising authority :func:`identify` is the strict wrapper over.  Use
    this wherever an unnamed group is still usable, which is everywhere the
    operator list is the object: :func:`~rietx.crystallography.magnetic.isotropy.candidates`
    here, and the supercell builder and the report of a later WP-1327 module,
    all read the result and treat ``named=False`` as "unnamed in this cell"
    rather than as a failure.

    See :class:`MagneticIdentification` for what comes back and why.
    """
    ops = (group.all_operations() if isinstance(group, MagneticGroup)
           else tuple(group))
    rotations = np.array([op.rotation for op in ops], dtype="intc")
    translations = np.array([[float(v) for v in op.translation] for op in ops],
                            dtype="double")
    time_reversals = np.array([op.time_reversal < 0 for op in ops], dtype="intc")
    # spglib signals "no match" two ways depending on ``spglib.error.
    # OLD_ERROR_HANDLING``: ``None`` in the legacy mode, a ``SpglibError`` when
    # the flag is off.  The flag is process-global, so both must become the
    # same authored answer, or whatever else set the mode changes what this
    # function does (measured 2026-09-06 on the merged tree, when spgrep 0.7
    # flipped it at import: three tests failing on one xdist worker).
    try:
        t = spglib.get_magnetic_spacegroup_type_from_symmetry(
            rotations, translations, time_reversals,
            lattice=None if lattice is None else np.asarray(lattice, dtype="double"),
            symprec=symprec)
    except spglib.error.SpglibError:
        t = None
    listed = tuple(op.xyz() for op in ops)
    if t is None:
        return MagneticIdentification(
            named=False, group_id=None, operations=listed,
            closest_type=_closest_nuclear_type(ops),
            reason=(
                f"spglib did not match this list of {len(ops)} operations to "
                f"any of the {N_MAGNETIC_SPACE_GROUPS} magnetic space groups. "
                f"Either the list is not a group (check that it is closed "
                f"under composition), or it is a magnetic space group in a "
                f"setting spglib does not recognise"))
    return MagneticIdentification(
        named=True,
        group_id=MagneticSpaceGroupId(
            uni_number=int(t.uni_number), bns_number=str(t.bns_number),
            og_number=str(t.og_number), litvin_number=int(t.litvin_number),
            number=int(t.number), msg_type=int(t.type)),
        operations=listed, closest_type="", reason="")


def identify(group, lattice=None, *, symprec: float = 1e-5
             ) -> MagneticSpaceGroupId:
    """Identify an operator list as one of the 1651 groups (spglib).

    ``group`` is a :class:`MagneticGroup` or any iterable of
    :class:`MagneticOperator`.  ``lattice`` (row vectors, Å) is the metric
    spglib measures ``symprec`` against; the default unit cell is fine for an
    exact operator list, which is what this module produces.

    Uses ``spglib.get_magnetic_spacegroup_type_from_symmetry``
    (Shinohara, Togo & Tanaka, 2023, *Acta Cryst.* A**79**, 390), so it needs no
    atomic configuration — the operators alone decide.  Raises ``ValueError``
    naming the group order when spglib does not match.  Every one of the 1651
    database entries matches itself from spglib 2.8.0, which corrected the
    time-reversal flags of UNI 282-284.

    **The strict form, and it stays strict.**  This is the function to call
    when a name is what is wanted and its absence is an error — a magCIF that
    claims a BNS number, a round-trip assertion, a database check.  Where an
    unnamed group is still usable — which is everywhere the operator list is
    the refinable object — call :func:`identification` instead and branch on
    its ``named``.
    """
    result = identification(group, lattice, symprec=symprec)
    if result.group_id is None:
        raise ValueError(result.reason)
    return result.group_id


# ---------------------------------------------------------------------------
# the (P, p) transform string
# ---------------------------------------------------------------------------
def parse_transform(text: str):
    """``"-a/3-2b/3-2c/3,-a,a/3+2b/3-c/3;0,1/2,0"`` → (P, p), exactly.

    The magCIF ``_space_group_magn.transform_BNS_Pp_abc`` form (COMCIFS
    ``magnetic_dic``; the Jones-faithful notation of coreCIF's
    ``_space_group.transform_Pp_abc`` with the point and translation parts
    separated by a semicolon).  The three comma-separated expressions before
    the semicolon are the **new** basis vectors as combinations of the current
    ones, so they are the *columns* of P; the three after it are the origin
    shift in the current setting's lattice coordinates.
    """
    raw = str(text).strip()
    if ";" not in raw:
        raise ValueError(
            f"transform {text!r} has no ';'; magCIF's transform_BNS_Pp_abc "
            f"separates the basis part from the origin shift with one, as in "
            f"'a,b,c;0,0,0'")
    basis, shift = raw.split(";", 1)
    cols = [p.strip() for p in basis.split(",")]
    offs = [p.strip() for p in shift.split(",")]
    if len(cols) != 3 or len(offs) != 3:
        raise ValueError(
            f"transform {text!r} needs three basis expressions and three "
            f"origin components, got {len(cols)} and {len(offs)}")
    p_matrix = [[Fraction(0)] * 3 for _ in range(3)]
    for j, col in enumerate(cols):
        coeff, const = _parse_component(col, _ABC)
        if const != 0:
            raise ValueError(
                f"basis expression {col!r} in {text!r} carries a constant; a "
                f"basis vector is a combination of a, b and c only")
        for i in range(3):
            p_matrix[i][j] = coeff[i]
    origin: list[Fraction] = []
    for o in offs:
        coeff, const = _parse_component(o, _ABC)
        if any(c != 0 for c in coeff):
            raise ValueError(
                f"origin component {o!r} in {text!r} mentions a basis vector; "
                f"an origin shift is three numbers")
        origin.append(const)
    if _rational_determinant(p_matrix) == 0:
        raise ValueError(f"transform {text!r} is singular: |P| = 0")
    return p_matrix, tuple(origin)


def format_transform(p_matrix, origin) -> str:
    """The inverse of :func:`parse_transform`; ``parse(format(P, p))`` is (P, p)."""
    cols = [_format_component([p_matrix[i][j] for i in range(3)], Fraction(0),
                              _ABC) for j in range(3)]
    offs = [_format_component([Fraction(0)] * 3, Fraction(v), _ABC)
            for v in origin]
    return f"{','.join(cols)};{','.join(offs)}"


# ---------------------------------------------------------------------------
# moments: crystal axes ⇄ Cartesian
# ---------------------------------------------------------------------------
def _crystalaxis_to_cartesian_matrix(cell) -> np.ndarray:
    """M·N, the matrix taking crystal-axis moment components to Cartesian Å-free."""
    a, b, c = float(cell[0]), float(cell[1]), float(cell[2])
    return cartesian_basis(*cell) @ np.diag([1.0 / a, 1.0 / b, 1.0 / c])


def moment_to_cartesian(moment, cell) -> np.ndarray:
    """Crystal-axis moment components (μ_B) → Cartesian components (μ_B).

    The magCIF ``_atom_site_moment.crystalaxis_*`` basis is "a right-handed
    basis of **unit vectors** parallel to the unit-cell basis vectors"
    (COMCIFS ``magnetic_dic``), so the conversion is the direct-lattice matrix
    with each column normalised: m_cart = (a/|a|, b/|b|, c/|c|)·m.  The
    Cartesian frame is ``adp.cartesian_basis``'s, the same Cholesky convention
    the ADP code uses, and the orientation cancels in every reported quantity.

    This is the conversion the magnetic structure factor needs (decision D-3:
    crystal axes stored, Cartesian for the physics).
    """
    return _crystalaxis_to_cartesian_matrix(cell) @ np.asarray(
        moment, dtype=np.float64)


def moment_from_cartesian(moment, cell) -> np.ndarray:
    """Cartesian moment components (μ_B) → crystal-axis components (μ_B)."""
    return np.linalg.solve(_crystalaxis_to_cartesian_matrix(cell),
                           np.asarray(moment, dtype=np.float64))


def moment_magnitude(moment, cell) -> float:
    """|m| in μ_B from crystal-axis components — **not** √(Σmᵢ²).

    The crystal-axis basis is oblique whenever the cell is, so the magnitude is
    √(mᵀ·G·m) with G the *unit-vector* metric — ones on the diagonal, cos γ,
    cos β, cos α off it — exactly as the COMCIFS ``magnetic_dic`` definition of
    ``_atom_site_moment.crystalaxis`` states it.  On a hexagonal cell a moment
    (1, 1, 0) is 1 μ_B, not √2.
    """
    a, b, c = float(cell[0]), float(cell[1]), float(cell[2])
    g = direct_metric_tensor(*cell) / np.outer([a, b, c], [a, b, c])
    m = np.asarray(moment, dtype=np.float64)
    return float(np.sqrt(m @ g @ m))


# ---------------------------------------------------------------------------
# exact rational helpers (kept local; the package's only other exact-linear-
# algebra kernel is wyckoff._nullspace_int, which this module reuses)
# ---------------------------------------------------------------------------
def _admits_equal_lengths(metrics: np.ndarray, pairs) -> bool:
    """Whether some positive-definite metric in the span of ``metrics`` has
    G_ii = G_jj for every (i, j) in ``pairs``.

    ``metrics`` are Voigt rows (G11, G22, G33, G12, G13, G23), the
    :func:`~rietx.crystallography.wyckoff.adp_basis` order.  The equalities cut
    a subspace, and the question is whether it meets the positive-definite
    cone: λ_min of a linear matrix function is concave, so its maximum over the
    unit ball is climbed by projected subgradient ascent from the projection of
    the identity, stopping at the first metric whose λ_min is clearly positive.
    A sheared cell sits on the cone's boundary (the best metric is singular,
    λ_min = 0), a legitimate one well inside it.
    """
    rows = np.asarray(metrics, dtype=np.float64).reshape(-1, 6)
    if rows.shape[0] == 0:
        return False
    cut = np.array([rows[:, i] - rows[:, j] for i, j in pairs]).reshape(len(pairs), -1)
    _, sv, vt = np.linalg.svd(cut)
    kernel = vt[int(np.sum(sv > 1e-12 * max(1.0, float(sv.max())))):]   # coefficient space
    if kernel.shape[0] == 0:
        return False
    basis = kernel @ rows                                             # Voigt rows of the subspace
    mats = np.array([[[b[0], b[3], b[4]], [b[3], b[1], b[5]], [b[4], b[5], b[2]]]
                     for b in basis])
    q, _ = np.linalg.qr(mats.reshape(len(mats), 9).T)
    mats = q.T.reshape(-1, 3, 3)                                      # orthonormal, Frobenius
    theta = np.einsum("kab,ab->k", mats, np.eye(3))
    best = -np.inf
    for step in range(1, 2001):
        norm = float(np.linalg.norm(theta))
        if norm > 1.0:
            theta = theta / norm
        values, vectors = np.linalg.eigh(np.einsum("k,kab->ab", theta, mats))
        best = max(best, float(values[0]))
        if best > 1e-6:
            return True
        v = vectors[:, 0]
        theta = theta + (0.5 / np.sqrt(step)) * np.einsum("a,kab,b->k", v, mats, v)
    return False


def _rational_matrix(values) -> list[list[Fraction]]:
    rows = [[Fraction(v) if not isinstance(v, float) else _as_fraction(v)
             for v in row] for row in values]
    if len(rows) != 3 or any(len(r) != 3 for r in rows):
        raise ValueError("a basis transform is a 3×3 matrix")
    return rows


def _rational_vector(values) -> tuple[Fraction, Fraction, Fraction]:
    v = tuple(Fraction(x) if not isinstance(x, float) else _as_fraction(x)
              for x in values)
    if len(v) != 3:
        raise ValueError("an origin shift is three components")
    return v


def _matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)]
            for i in range(3)]


def _matvec(a, v):
    return [sum(a[i][k] * v[k] for k in range(3)) for i in range(3)]


def _rational_determinant(m) -> Fraction:
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def _rational_inverse(m):
    det = _rational_determinant(m)
    if det == 0:
        raise ValueError("singular basis transform")
    cof = [[Fraction(0)] * 3 for _ in range(3)]
    for i in range(3):
        for j in range(3):
            minor = [[m[r][c] for c in range(3) if c != j]
                     for r in range(3) if r != i]
            sign = -1 if (i + j) % 2 else 1
            cof[j][i] = sign * (minor[0][0] * minor[1][1]
                                - minor[0][1] * minor[1][0]) / det
    return cof


#: Largest code an int64 mixed-radix key may reach before :func:`_closure_gap`
#: gives up on the vectorised form.  2⁶² leaves a factor of two of headroom
#: under int64, and every crystallographic case is ~10⁹.
_MAX_CODE = 1 << 62


def _closure_gap(ops):
    """The first pair whose product is missing from ``ops``, or ``None``.

    The whole |G|² product table at once, as int64 mixed-radix codes.  The
    obvious ``for a in ops: for b in ops:`` form is the same check and costs
    34 s over the 1651-group database against 1.4 s for this one — the
    closure guard runs on every group this module builds, so it has to be the
    cheap kind of guard.
    """
    n = len(ops)
    rot = np.array([op.rotation for op in ops], dtype=np.int64)
    den = 1
    for op in ops:
        for t in op.translation:
            den = lcm(den, t.denominator)
    tran = np.array([[int(t * den) for t in op.translation] for op in ops],
                    dtype=np.int64)
    eps = np.array([op.time_reversal for op in ops], dtype=np.int64)

    prod_rot = np.einsum("aik,bkj->abij", rot, rot).reshape(n * n, 9)
    prod_tran = ((np.einsum("aik,bk->abi", rot, tran) + tran[:, None, :])
                 % den).reshape(n * n, 3)
    prod_eps = (eps[:, None] * eps[None, :]).ravel()

    base = int(max(np.abs(prod_rot).max(initial=1), np.abs(rot).max(initial=1)))
    if (2 * base + 1) ** 9 * den ** 3 * 2 >= _MAX_CODE:  # pragma: no cover
        have = {(op.rotation, op.translation, op.time_reversal) for op in ops}
        for i, a in enumerate(ops):
            for b in ops:
                p = a * b
                if (p.rotation, p.translation, p.time_reversal) not in have:
                    return a, b
        return None

    def code(r9, t3, e):
        out = np.zeros(len(r9), dtype=np.int64)
        for j in range(9):
            out = out * (2 * base + 1) + (r9[:, j] + base)
        for j in range(3):
            out = out * den + t3[:, j]
        return out * 2 + (e > 0)

    have = code(rot.reshape(n, 9), tran, eps)
    missing = ~np.isin(code(prod_rot, prod_tran, prod_eps), have)
    if not missing.any():
        return None
    k = int(np.argmax(missing))
    return ops[k // n], ops[k % n]


def _close(operations, *, limit: int = 4096) -> list[MagneticOperator]:
    """Close a set of operations under composition, modulo lattice translations.

    Each operation the group so far lacks joins the generators, and the group is
    then closed under multiplication by the generators alone.  Modulo the
    lattice the group is finite, so every inverse is a power and those products
    reach all of it.  A new generator at least doubles the group, so n
    operations take at most n·log₂n products, where multiplying every pair took
    2n² (minutes on NiO's 1536 operations in the 2a, 2b, 2c cell, #2282).
    """
    found = {IDENTITY: None}
    generators: list[MagneticOperator] = []
    for op in operations:
        if op in found:
            continue
        generators.append(op)
        # the group so far is closed under the older generators, so its
        # elements meet the new one only and a new element meets them all
        frontier, by = list(found), [op]
        while frontier:
            new = []
            for a in frontier:
                for g in by:
                    product = a * g
                    if product not in found:
                        found[product] = None
                        new.append(product)
            if len(found) > limit:
                raise ValueError(
                    f"closing this operation set passed {limit} operations; the "
                    f"input is not a magnetic space group in this cell")
            frontier, by = new, generators
    return list(found)


# --------------------------------------------------------------------------
# which reflections the group forbids: exact integer arithmetic
# --------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def _cyclotomic(n: int) -> tuple[int, ...]:
    """Φₙ's integer coefficients, constant term first.

    Φₙ = (xⁿ − 1) / ∏_{d | n, d < n} Φ_d, each division exact over the
    integers because every Φ_d is monic.
    """
    poly = [-1] + [0] * (n - 1) + [1]
    for d in range(1, n):
        if n % d:
            continue
        div = _cyclotomic(d)
        quotient = [0] * (len(poly) - len(div) + 1)
        for i in range(len(quotient) - 1, -1, -1):
            c = poly[i + len(div) - 1]
            quotient[i] = c
            for j, b in enumerate(div):
                poly[i + j] -= c * b
        if any(poly[:len(div) - 1]):  # pragma: no cover - Φ_d always divides
            raise ArithmeticError(f"Φ_{d} does not divide x^{n} − 1")
        poly = quotient
    return tuple(poly)


@functools.lru_cache(maxsize=None)
def _power_residues(n: int) -> np.ndarray:
    """``(n, φ(n))`` int — row a holds xᵃ mod Φₙ, constant term first.

    Φₙ is the minimal polynomial of ζₙ = e^{2πi/n} over the rationals, so an
    integer combination Σ cₐ ζₙᵃ is zero **iff** Σ cₐ·(row a) is the zero
    vector.  That is the whole of the exactness: no root of unity is ever
    evaluated.
    """
    phi = _cyclotomic(n)
    deg = len(phi) - 1
    rows = np.zeros((n, deg), dtype=np.int64)
    current = [1] + [0] * (deg - 1) if deg else []
    for a in range(n):
        if deg:
            rows[a] = current
            # multiply by x, then fold the overflowing xᵈᵉᵍ back with Φₙ (monic)
            top = current[-1]
            current = [0] + current[:-1]
            current = [c - top * p for c, p in zip(current, phi[:deg])]
    # the cache hands this one array to every caller: a write would change every later answer
    rows.flags.writeable = False
    return rows


def magnetically_allowed(group: "MagneticGroup", hkl) -> np.ndarray:
    """``(N,)`` bool: whether the group lets M(h) be non-zero, in exact arithmetic.

    For an operation (R, t, ε) the magnetic structure factor obeys
    M(h) = ε·det(R)·R·e^{2πi h·t}·M(Rᵀh) (Gallego, Tasci, de la Flor,
    Perez-Mato & Aroyo, 2012, *J. Appl. Cryst.* **45**, 1236, the MAGNEXT
    computation).  The operations with Rᵀh = h form a group H_h (modulo
    lattice translations), and g ↦ ε_g·det(R_g)·e^{2πi h·t_g}·R_g is a
    representation of it, since h·(t₁ + R₁t₂) = h·t₁ + (R₁ᵀh)·t₂.  M(h) can
    be non-zero iff that representation fixes a vector, and the dimension of
    its fixed space is the character average (Serre, 1977, *Linear
    Representations of Finite Groups*, Springer, § 2.3):

        dim = (1/|H_h|)·Σ_{g ∈ H_h} ε_g·det(R_g)·tr(R_g)·ζ_D^{a_g},

    with D the common denominator of the translations and a_g = D·(h·t_g)
    mod D.  The sum is an integer combination of powers of ζ_D, reduced
    modulo the cyclotomic polynomial Φ_D in integers (:func:`_power_residues`):
    the reflection is forbidden iff the remainder is zero.  No floating-point
    number and no threshold enter the decision.

    ``hkl`` are integer indices in the group's own cell.
    """
    ops = group.all_operations()
    h = np.asarray(hkl, dtype=np.int64).reshape(-1, 3)
    if len(h) == 0:
        return np.zeros(0, dtype=bool)
    rot = np.array([op.rotation for op in ops], dtype=np.int64)            # (G, 3, 3)
    den = lcm(*(Fraction(v).denominator for op in ops for v in op.translation))
    shift = np.array([[int(Fraction(v) * den) for v in op.translation] for op in ops],
                     dtype=np.int64)                                       # (G, 3), exact
    weight = np.array([op.time_reversal * op.determinant * int(np.trace(r))
                       for op, r in zip(ops, rot)], dtype=np.int64)        # (G,)
    # Rᵀh, the reciprocal-space action (root CLAUDE.md), for every pair
    fixed = np.all(np.einsum("gji,nj->ngi", rot, h) == h[:, None, :], axis=2)   # (N, G)
    power = (h @ shift.T) % den                                            # (N, G)
    coeff = np.zeros((len(h), den), dtype=np.int64)
    rows, cols = np.nonzero(fixed)
    np.add.at(coeff, (rows, power[rows, cols]), weight[cols])
    if den == 1:
        residue = coeff                                                   # ζ₁ = 1
    else:
        residue = coeff @ _power_residues(den)
    # the theorem's own check: the character average is a whole number, so a
    # remainder that is not a constant multiple of |H_h| means the operation
    # list is not a group modulo lattice translations
    order = fixed.sum(axis=1)
    if np.any(residue[:, 1:]) or np.any(residue[:, 0] % order):
        raise ArithmeticError(
            "the character sum of a reflection's stabiliser is not a whole "
            "multiple of its order; the operation list is not a magnetic "
            "space group modulo lattice translations")
    return residue[:, 0] != 0
