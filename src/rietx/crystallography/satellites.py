"""Satellites at G ± k: where a commensurate propagation vector puts intensity.

A phase that orders with a propagation vector **k** scatters at Q = H ± k for
every vector H of its nuclear *reciprocal lattice*.  This module builds that
reflection list and the small enumerated set of candidate k the report arm
ranks.  It knows nothing about moments, form factors or magnetic symmetry: a
satellite is a **position**, which is the whole content of WP-1326, and what
makes the magnetic hypothesis testable before a single moment is stated.

Two rules from the FullProf manual (Rodríguez-Carvajal, J. (1993). *Physica B*
**192**, 55; *FullProf manual* § Propagation vectors, eqs 3.47-3.54) that a
naive generator gets wrong, and both are enforced here by construction:

1. **k and −k are one vector exactly when 2k is a reciprocal-lattice vector,
   and that test respects centring.**  On a C lattice (½, 0, 0) and (−½, 0, 0)
   are distinct, because (1, 0, 0) violates h + k = 2n; (0, 0, ½) is single
   because (0, 0, 1) is a reciprocal-lattice point.  The test is
   :func:`~rietx.crystallography.representation.irreps.equivalent_kvectors`, which
   reduces modulo the **true** reciprocal lattice through the primitive basis
   rather than componentwise modulo 1 — that is where the centring enters.
2. **H runs over the reciprocal lattice, not over the allowed reflections.**
   Centring conditions say which H exist and are kept; a glide or a screw axis
   is a condition on the *nuclear structure factor* and says nothing about
   where a satellite may sit, so those absences are **not** applied.  A
   generator that applies them drops real satellites — see
   :func:`satellite_reflections` and the negative control in
   ``tests/test_satellites.py``.

**Multiplicity is enumerated, never computed from a formula.**  The satellite
multiplicity is the number of distinct Q in the orbit of H + m·k under the
Laue group (Friedel mates merged, reciprocal-space action Rᵀ — root
``CLAUDE.md``).  The tempting formula |Laue orbit of H| × |star of k| is an
upper bound and is wrong whenever two operations land on the same Q: the pair
(RᵀH, Rᵀk) is *correlated*, both being images under the same R.  Root
``CLAUDE.md``'s rule for a neighbour search applies for the same reason —
enumerate and check by orbit counting.

**Exactness.**  k is carried as exact ``Fraction``s and every orbit is merged
on integer codes: with q the least common denominator of k, q·Q is an integer
vector, Rᵀ is integral, so the whole dedup is exact integer arithmetic and
cannot depend on a tolerance.  Only the d-spacings are floating point.

**The candidate set is enumerated, not searched, and the enumeration is a
pluggable generator** (issue #257 A1).  :func:`zone_boundary_candidates` is
the default WP-1326 fixes — the points where k ≡ −k on the phase's own
lattice ({0, ½}³ minus the origin on a P lattice, the classes of L*/2L* on a
centred one), plus the two third-order points on a hexagonal P lattice
— reduced to one representative per **star**, since every arm of a star generates the identical
satellite list.  A successor that scans the special points and lines of the
Brillouin zone (Wills, A. S. (2009). *Z. Kristallogr. Suppl.* **30**, 39;
Hinuma, Y., Pizzi, G., Kumagai, Y., Oba, F. & Tanaka, I. (2017). *Comput.
Mater. Sci.* **128**, 140) drops in as another
:data:`CandidateGenerator` without touching the arm.

**Labels are positional and by the plain vector** (issue #257 A2).  The CDML
k-label (Aroyo, M. I., Orobengoa, D., de la Flor, G., Tasci, E. S.,
Perez-Mato, J. M. & Wondratschek, H. (2014). *Acta Cryst.* A**70**, 126) is
what MAGNDATA, ISODISTORT and k-SUBGROUPSMAG speak, and it needs the
per-Bravais-lattice k-label tables — a data source of its own, deferred here
exactly as ``representation/irreps.py`` deferred the irrep labels rather than
inventing a scheme that would look like CDML and disagree with it.
:func:`cdml_label` is the hook, and it returns ``None`` until those tables
land.

Non-goals, refused by name rather than approximated: an incommensurate k as
a phase's propagation vector (a superspace problem, ``as_propagation_vector``),
a refinable k, more than one k on a phase, and k = 0
(:func:`check_propagation_vector` — the satellites then coincide with the
nuclear lines, which is a degeneracy and not a model).  The *positions* of a
modulation vector q that may be incommensurate, declared on its line, are
:func:`satellite_positions` (WP-1993, N-W3a); its (h k l m) rows are not yet.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction

import gemmi
import numpy as np

from .lattice import d_spacings
from .representation.irreps import (
    K_MAX_DENOMINATOR,
    KVector,
    as_kvector,
    equivalent_kvectors,
    star,
)
from .symmetry import (
    D_RANGE_SLACK,
    MAX_HKL_GRID_POINTS,
    OperatorGroup,
    ReflectionSet,
    _laue_rotations,
    _order_by_d,
    get_spacegroup,
)

__all__ = [
    "KCandidate",
    "CandidateGenerator",
    "as_propagation_vector",
    "check_propagation_vector",
    "minus_k_is_k",
    "reciprocal_lattice_mask",
    "satellite_reflections",
    "satellite_d_spacings",
    "satellite_positions",
    "satellite_orbit",
    "merge_satellites",
    "zone_boundary_candidates",
    "cdml_label",
    "format_kvector",
]


# --------------------------------------------------------------------------
# the propagation vector itself
# --------------------------------------------------------------------------

def _resolve(space_group):
    """A group object from a symbol, a number-as-string, or a group itself.

    Passes an :class:`~rietx.crystallography.symmetry.OperatorGroup` through
    unchanged.  That is what lets the report arm score candidate k on an
    operation-list phase (it passes ``reflections.operations``); it does
    **not** make a *declared* k on such a phase supported.  A bracketed label
    with a k is refused at the schema, and three places would need the list
    before it could be served: ``_k_is_usable`` in ``schemas/structure.py``,
    ``compile_model``'s ``satellite_reflections(phase.space_group, …)``, and
    :func:`merge_satellites`, which rebuilds the set without ``operations``
    (review follow-up on #468).
    """
    if isinstance(space_group, (gemmi.SpaceGroup, OperatorGroup)):
        return space_group
    return get_spacegroup(str(space_group))


def as_propagation_vector(k) -> KVector:
    """Three exact rationals from any accepted spelling of k.

    Thin wrapper over
    :func:`~rietx.crystallography.representation.irreps.as_kvector`, kept as its own
    name because *this* is the door a phase's declared vector comes through
    and the refusal it raises is the WP's non-goal: a component that is not a
    rational of denominator ≤ ``K_MAX_DENOMINATOR`` is an incommensurate k,
    which is a superspace problem this rung fences rather than approximates.
    """
    return as_kvector(k)


def format_kvector(k) -> str:
    """``"(0, 0, 1/2)"`` — the plain-vector label (issue #257 A2)."""
    return "(" + ", ".join(str(c) for c in as_propagation_vector(k)) + ")"


def check_propagation_vector(space_group, k) -> KVector:
    """Validate a phase's k and return it as exact rationals.

    Raises ``ValueError`` for an incommensurate component (through
    :func:`as_propagation_vector`) and for **k ≡ 0 modulo the reciprocal
    lattice**, which is not a modelling choice this rung can serve: every
    satellite would sit exactly on a nuclear line, so a Le Bail extraction
    absorbs the whole of the magnetic intensity into the nuclear intensities
    and the hypothesis is untestable by this route.  The report arm says the
    same thing about a *residual* that sits on nuclear lines
    (:mod:`rietx.report.satellites`); this refusal is about a *declaration*,
    where the duplicate reflection list would be an exact degeneracy in the
    parameter vector.
    """
    sg = _resolve(space_group)
    kk = as_propagation_vector(k)
    if equivalent_kvectors(sg, kk, (0, 0, 0)):
        raise ValueError(
            f"propagation vector {format_kvector(kk)} is a reciprocal-lattice "
            f"vector of {sg.xhm()!r}, "
            "i.e. k = 0: every satellite would coincide with a nuclear "
            "reflection, so the two intensities are not separable by a powder "
            "measurement and the reflection list would be exactly duplicated. "
            "A k = 0 magnetic structure is tested by comparing this pattern "
            "with one of the same specimen above its ordering temperature, "
            "not by declaring a propagation vector")
    return kk


def minus_k_is_k(space_group, k) -> bool:
    """True when −k ≡ k, i.e. when 2k is a vector of the reciprocal lattice.

    The FullProf manual's ±k rule (*FullProf manual* § Propagation vectors,
    eqs 3.47-3.54), and it is **centring-aware** because
    the reciprocal lattice is: on a C lattice (½, 0, 0) has 2k = (1, 0, 0),
    which violates h + k = 2n and is therefore *not* a reciprocal-lattice
    vector, so +k and −k are two vectors; (0, 0, ½) has 2k = (0, 0, 1), which
    is one, so they are the same vector.
    """
    kk = as_propagation_vector(k)
    return equivalent_kvectors(space_group, tuple(-c for c in kk), kk)


def _centring_rows(sg: gemmi.SpaceGroup) -> np.ndarray:
    """Centring translations of the lattice as exact 24ths, shape (c, 3) int."""
    return np.array([[int(x) for x in t] for t in sg.operations().cen_ops],
                    dtype=np.int64)


def reciprocal_lattice_mask(space_group, hkl: np.ndarray) -> np.ndarray:
    """Which integer *hkl* are vectors of the group's **reciprocal lattice**.

    The reciprocal lattice of a centred direct lattice is the sublattice of
    the integer grid obeying the centring condition — h + k = 2n on C, all
    indices of one parity on F, −h + k + l = 3n on R (hexagonal axes).  This
    is the *whole* of what is applied to a satellite: a glide or screw absence
    is a condition on the nuclear structure factor, and a satellite has no
    nuclear structure factor to be absent from (module docstring).

    Exact: the test is (24·h)·c ≡ 0 mod 24 with gemmi's centring translations
    in 24ths, so it is integer arithmetic with no tolerance anywhere.
    """
    sg = _resolve(space_group)
    h = np.asarray(hkl, dtype=np.int64)
    cen = _centring_rows(sg)
    den = gemmi.Op.DEN
    return np.all((h @ cen.T) % den == 0, axis=1)


# --------------------------------------------------------------------------
# generating the satellites
# --------------------------------------------------------------------------

def _laue_images(sg: gemmi.SpaceGroup) -> np.ndarray:
    """(k, 3, 3) integer Rᵀ and −Rᵀ — the Laue action on a reciprocal index.

    A real-space x' = Rx + t sends h to Rᵀh (root ``CLAUDE.md``), and a powder
    merges Friedel mates because d(Q) = d(−Q); {Rᵀ} is a group but is not the
    same *set* as {R} outside orthogonal settings, so the transpose is
    load-bearing and not cosmetic.  Each distinct member once, as the nuclear
    list takes them (``symmetry._laue_rotations``, WP-2349): every reader here
    takes the set of images, so a repeated rotation bought only work.
    """
    return _laue_rotations(sg)


def satellite_orbit(space_group, hkl, m: int, k) -> np.ndarray:
    """The distinct Q of one satellite's Laue orbit, as exact q·Q integers.

    ``hkl`` is the parent reciprocal-lattice vector H, ``m`` the order (±1),
    ``k`` the propagation vector.  Returned rows are **q·Q** with q the least
    common denominator of k, so the caller divides by ``q`` to read physical
    indices; the integer form is what makes the dedup exact.  ``len`` of the
    result is the satellite multiplicity, by enumeration (module docstring).
    """
    sg = _resolve(space_group)
    kk = as_propagation_vector(k)
    q = _common_denominator(kk)
    base = (q * np.asarray(hkl, dtype=np.int64)
            + int(m) * np.array([int(c * q) for c in kk], dtype=np.int64))
    images = np.einsum("mij,j->mi", _laue_images(sg), base)
    uniq = sorted({tuple(int(v) for v in im) for im in images})
    return np.array(uniq, dtype=np.int64)


def _common_denominator(k: KVector) -> int:
    q = 1
    for c in k:
        q = q * c.denominator // math.gcd(q, c.denominator)
    return int(q)


def lattice_two_theta(space_group,
                      cell: tuple[float, float, float, float, float, float],
                      wavelength: float, two_theta_max: float,
                      two_theta_min: float = 0.0) -> np.ndarray:
    """Sorted 2θ of every **reciprocal-lattice point** in range.

    The k = 0 case of :func:`satellite_reflections`, and it exists because k = 0
    is the one hypothesis a propagation vector cannot express (it is refused —
    :func:`check_propagation_vector`) and the one the report arm must still be
    able to see.  Centring conditions are applied; glide and screw absences are
    **not**, for the reason they are not applied to a satellite either.

    That distinction is what makes this diagnostic rather than decorative.  A
    k = 0 magnetic structure has its magnetic intensity at Q = H, so it lands
    on the nuclear lines — where a nuclear misfit also lands, and the two look
    alike.  But its magnetic structure factor is an axial vector, and its
    absence rule for a glide or screw can be the complement of the nuclear one
    (Gallego, S. V., Tasci, E. S., de la Flor, G., Perez-Mato, J. M. & Aroyo,
    M. I. (2012). *J. Appl. Cryst.* **45**, 1236, §§ 4.1.1, 4.3.2), so it can
    put intensity at reciprocal-lattice points where the assumed group's
    nuclear structure factor is identically zero.  So can a nuclear group
    lower than the one assumed, λ/2 contamination and an impurity line; the
    report arm names all four (:mod:`rietx.report.satellites`).  Measured on
    the GSAS-II
    ``Magnetic-II`` Cr₂WO₆ data (P 4₂/mnm, 4 K against a converged 150 K
    nuclear model): the two strongest residual peaks are (0 0 1) at 15.62° and
    (1 0 2) at 44.45°, both systematically absent and both reciprocal-lattice
    points.
    """
    sg = _resolve(space_group)
    d_min = wavelength / (2.0 * np.sin(np.radians(two_theta_max / 2.0)))
    bounds = [int(np.floor(cell[i] / d_min)) + 1 for i in range(3)]
    n_grid = np.prod([2 * b + 1 for b in bounds])
    if n_grid > MAX_HKL_GRID_POINTS:
        raise ValueError(
            f"refusing to enumerate the reciprocal lattice for cell "
            f"a={cell[0]:g}, b={cell[1]:g}, c={cell[2]:g} Å at "
            f"d_min={d_min:.4g} Å: {n_grid:.2e} grid points "
            f"(limit {MAX_HKL_GRID_POINTS:.0e}).")
    grids = np.meshgrid(*[np.arange(-b, b + 1) for b in bounds], indexing="ij")
    hkl = np.column_stack([g.ravel() for g in grids]).astype(np.int64)
    hkl = hkl[~np.all(hkl == 0, axis=1)]
    hkl = hkl[reciprocal_lattice_mask(sg, hkl)]
    d = d_spacings(hkl, *cell)
    keep = d >= d_min * (1.0 - D_RANGE_SLACK)
    if two_theta_min > 0.0:
        d_max = wavelength / (2.0 * np.sin(
            np.radians(max(two_theta_min, 1e-3) / 2.0)))
        keep &= d <= d_max * (1.0 + D_RANGE_SLACK)
    d = d[keep]
    if len(d) == 0:
        return np.zeros(0)
    s = wavelength / (2.0 * d)
    tt = np.degrees(2.0 * np.arcsin(np.clip(s, -1.0, 1.0)))
    return np.unique(np.round(tt, 9))


def _d_min(wavelength: float, two_theta_max: float) -> float:
    return wavelength / (2.0 * np.sin(np.radians(two_theta_max / 2.0)))


def _parent_grid(sg, cell, wavelength: float, two_theta_max: float, *,
                 apply_structure_absences: bool = False, margin: int = 2) -> np.ndarray:
    """Every parent H a satellite in range can have, as an (n, 3) int array.

    **Independent of k**: |Q_i| <= |a_i| / d_min bounds the satellite index,
    and H = Q − m·k adds at most one to each component since |k_i| < 1 after
    canonicalisation (a non-canonical k is caught by the d filter, which runs
    on Q).  So one grid serves every candidate k of a phase, which is what
    :func:`satellite_d_spacings` shares and why the report arm's cost does not
    grow with the number of candidates it scores (review item 4 on #468).
    ``margin`` is how far past ⌊a_i / d_min⌋ each index range reaches: the
    default 2 covers |m·k_i| < 1, and :func:`satellite_positions` passes more
    for a higher harmonic or a q outside the first cell.
    """
    d_min = _d_min(wavelength, two_theta_max)
    a, b, c = cell[0], cell[1], cell[2]
    hmax = int(np.floor(a / d_min)) + margin
    kmax = int(np.floor(b / d_min)) + margin
    lmax = int(np.floor(c / d_min)) + margin
    n_grid = (2 * hmax + 1) * (2 * kmax + 1) * (2 * lmax + 1)
    if n_grid > MAX_HKL_GRID_POINTS:
        raise ValueError(
            f"refusing to enumerate satellites for cell a={a:g}, b={b:g}, "
            f"c={c:g} Å at d_min={d_min:.4g} Å (λ={wavelength:g} Å, "
            f"2θ_max={two_theta_max:g}°): index ranges ±{hmax}, ±{kmax}, "
            f"±{lmax} span {n_grid:.2e} grid points "
            f"(limit {MAX_HKL_GRID_POINTS:.0e}).")

    rng = [np.arange(-n, n + 1) for n in (hmax, kmax, lmax)]
    H, K, L = np.meshgrid(*rng, indexing="ij")
    parents = np.column_stack([H.ravel(), K.ravel(), L.ravel()]).astype(np.int64)
    keep = reciprocal_lattice_mask(sg, parents)
    if apply_structure_absences:
        ops = sg.operations()
        try:
            absent = np.asarray(ops.systematic_absences(parents), dtype=bool)
        except (AttributeError, TypeError):  # pragma: no cover - old gemmi
            absent = np.array([ops.is_systematically_absent(list(map(int, h)))
                               for h in parents])
        keep &= ~absent
    return parents[keep]


#: the two satellite orders this rung enumerates, in the order they are tried
#: when a representative is split back into (H, m)
_ORDERS = (1, -1)


def _satellite_orbits(sg, cell, parents: np.ndarray, kk: KVector,
                      wavelength: float, two_theta_max: float,
                      two_theta_min: float):
    """One representative per Laue orbit of the satellites H ± k in range.

    Returns ``(reps_q, mult, d_reps, q, k_int)`` with ``reps_q`` the q·Q rows,
    in the order the orbits were first met; ``None`` when nothing is in range.
    The orbit merge is exact integer arithmetic (module docstring).  Two
    things make it cheap without changing a bit of it: the Laue images are
    taken **once each** — a Laue group always contains −1, so the Friedel
    half of ``_laue_images`` repeats the first and the max over images and the
    count of distinct images are the same over the set — and an image's code
    is one integer product per operation, ``q_rows @ (Rᵀᵀ·w)``, rather than a
    materialised (ops, rows, 3) array.  Integer products are exact, so the
    codes are the same integers either way.
    """
    q = _common_denominator(kk)
    k_int = np.array([int(c * q) for c in kk], dtype=np.int64)
    d_min = _d_min(wavelength, two_theta_max)
    q_rows = np.concatenate([q * parents + m * k_int for m in _ORDERS], axis=0)
    # (0, 0, 0) can never be reached — k is not a reciprocal-lattice vector
    # (check_propagation_vector) — so no row needs dropping the way the
    # nuclear enumeration drops the origin.
    d = d_spacings(q_rows.astype(np.float64) / q, *cell)
    in_range = d >= d_min * (1.0 - D_RANGE_SLACK)
    if two_theta_min > 0.0:
        d_max = wavelength / (2.0 * np.sin(np.radians(max(two_theta_min, 1e-3) / 2.0)))
        in_range &= d <= d_max * (1.0 + D_RANGE_SLACK)
    q_rows, d = q_rows[in_range], d[in_range]
    if len(q_rows) == 0:
        return None

    images_op = _laue_images(sg)
    base = (int(np.abs(images_op).sum(axis=2).max())
            * int(np.abs(q_rows).max()) + 1)
    radix = 2 * base + 1
    ops = np.unique(images_op.reshape(len(images_op), 9), axis=0).reshape(-1, 3, 3)
    # code(x) = ((x0 + base)·radix + (x1 + base))·radix + x2 + base, linear in
    # x, so code(R·q) = q·(Rᵀ·w) + const with w = (radix², radix, 1)
    w = np.array([radix * radix, radix, 1], dtype=np.int64)
    offset = base * (radix * radix + radix + 1)
    code = (np.transpose(ops, (0, 2, 1)) @ w) @ q_rows.T + offset
    rep_code = code.max(axis=0)
    ordered = np.sort(code, axis=0)
    n_distinct = 1 + (np.diff(ordered, axis=0) != 0).sum(axis=0)

    # One row per orbit.  The representative is the largest **enumerated** row
    # of the orbit, not the largest image: unlike the nuclear case, only the
    # enumerated rows are in H ± k form.  Rᵀ mixes the components, so the
    # largest image of (2h, 2k, 2l+1) can be (2h', 2k'+1, 2l'), a satellite of
    # a different parent along a different axis, which cannot be split back
    # into (H, m) against the declared k.  Restricting the choice to the
    # enumerated rows keeps it well defined and lexicographically canonical.
    own_code = q_rows @ w + offset
    by_own = np.argsort(-own_code, kind="stable")
    first = np.sort(np.unique(rep_code[by_own], return_index=True)[1])
    sel_idx = by_own[first]
    # orbit-stabiliser, the invariant ``site_orbit`` asserts one rank over: an
    # orbit under a group of order |G| has |G|/|stabiliser| members, so the
    # count must divide |G|.  Unreachable by construction — these *are* the
    # distinct images of one point — which is exactly why it is worth
    # asserting: it is the invariant, not a defensive check.
    bad = np.flatnonzero(len(ops) % n_distinct[sel_idx] != 0)
    if len(bad):
        raise ValueError(
            f"ORBIT_NOT_A_MULTIPLICITY: satellite orbit of size "
            f"{int(n_distinct[sel_idx][bad[0]])} under a Laue group of order "
            f"{len(ops)} (Friedel included) in {sg.xhm()!r}; a "
            "multiplicity is |G|/|stabiliser| and must divide |G|")
    return (q_rows[sel_idx], n_distinct[sel_idx].astype(np.int64), d[sel_idx],
            q, k_int)


def satellite_reflections(sg_symbol,
                          cell: tuple[float, float, float, float, float, float],
                          wavelength: float,
                          two_theta_max: float,
                          k,
                          two_theta_min: float = 0.0,
                          *,
                          apply_structure_absences: bool = False) -> ReflectionSet:
    """The symmetry-unique satellites Q = H ± k in range, one row per orbit.

    Mirrors :func:`~rietx.crystallography.symmetry.generate_reflections` step
    for step — enumerate, keep what is in range, merge Laue orbits with
    Friedel mates, one representative each with its orbit size — with two
    deliberate differences, which are the WP's two rules:

    * the enumeration runs over H of the **reciprocal lattice**
      (:func:`reciprocal_lattice_mask`), so glide and screw absences are not
      applied.  ``apply_structure_absences=True`` applies them and is the
      **negative control**, never a mode: it reproduces the naive generator so
      a test can measure what the naive generator loses;
    * both orders m = ±1 are enumerated and merged by orbit, which is what
      makes the ±k rule fall out rather than be asserted.  When 2k is a
      reciprocal-lattice vector the two sets coincide exactly and the merge
      returns one of each; when it is not, they do not and it returns both.

    ``hkl`` on the returned set is the **parent** H and ``satellite_order``
    the m, so a satellite is an integer object in the record while its peak
    sits at the rational index ``ReflectionSet.index`` = H + m·k.  A
    representative that can be written with m = +1 is, so the sign is
    canonical rather than an artefact of enumeration order.
    """
    sg = _resolve(sg_symbol)
    kk = check_propagation_vector(sg, k)
    parents = _parent_grid(sg, cell, wavelength, two_theta_max,
                           apply_structure_absences=apply_structure_absences)
    orbits = _satellite_orbits(sg, cell, parents, kk, wavelength,
                               two_theta_max, two_theta_min)
    if orbits is None:
        return ReflectionSet(
            hkl=np.zeros((0, 3), dtype=np.int64),
            multiplicity=np.zeros(0, dtype=np.int64),
            d=np.zeros(0, dtype=np.float64), spacegroup=sg.xhm(),
            satellite_order=np.zeros(0, dtype=np.int64),
            propagation_vector=tuple(float(x) for x in kk))
    reps_q, mult, d_reps, q, k_int = orbits

    # split each representative q·Q back into (H, m): prefer m = +1, so the
    # stored sign does not depend on which image won the max above
    hkl = np.zeros_like(reps_q)
    order = np.zeros(len(reps_q), dtype=np.int64)
    todo = np.ones(len(reps_q), dtype=bool)
    for m in _ORDERS:
        rest = reps_q - m * k_int
        fits = todo & np.all(rest % q == 0, axis=1)
        hkl[fits] = rest[fits] // q
        order[fits] = m
        todo &= ~fits
    if todo.any():  # pragma: no cover - unreachable: every row was built as H ± k
        row = reps_q[np.flatnonzero(todo)[0]]
        raise RuntimeError(
            f"satellite representative {row.tolist()} (in {q}ths) is not "
            f"H ± k for the declared k {format_kvector(kk)}")

    sort = _order_by_d(d_reps)
    return ReflectionSet(hkl=hkl[sort], multiplicity=mult[sort], d=d_reps[sort],
                         spacegroup=sg.xhm(), satellite_order=order[sort],
                         propagation_vector=tuple(float(x) for x in kk))


def satellite_d_spacings(space_group,
                         cell: tuple[float, float, float, float, float, float],
                         wavelength: float, two_theta_max: float,
                         ks: Sequence, two_theta_min: float = 0.0
                         ) -> list[np.ndarray]:
    """``satellite_reflections(…, k).d`` for every k in ``ks``, sharing one grid.

    The report arm scores positions, so it needs each candidate's orbit
    d-spacings and nothing of the (H, m) split; and the parent grid is
    independent of k (:func:`_parent_grid`), so it is built **once**.  Each
    array is bit-identical to what :func:`satellite_reflections` returns for
    that k — same grid, same orbit merge, same representative, same order —
    which ``tests/test_satellites.py`` asserts.
    """
    sg = _resolve(space_group)
    parents = _parent_grid(sg, cell, wavelength, two_theta_max)
    out: list[np.ndarray] = []
    for k in ks:
        kk = check_propagation_vector(sg, k)
        orbits = _satellite_orbits(sg, cell, parents, kk, wavelength,
                                   two_theta_max, two_theta_min)
        if orbits is None:
            out.append(np.zeros(0, dtype=np.float64))
            continue
        d_reps = orbits[2]
        out.append(d_reps[_order_by_d(d_reps)])
    return out


# --------------------------------------------------------------------------
# positions at a real modulation vector (WP-1993, N-W3a)
# --------------------------------------------------------------------------

def _declared_line(q):
    """``q`` as a :class:`~rietx.crystallography.superspace.ModulationVector`.

    Its text (``"(1/2,1/2,γ)"``) is read as
    :func:`~rietx.crystallography.representation.irreps.little_group_on_line`
    reads it; a bare vector of numbers is refused, because a float component
    would have to be guessed into a rational part and a free direction.
    """
    from .superspace.operators import ModulationVector

    if isinstance(q, ModulationVector):
        return q
    if isinstance(q, str):
        try:
            return ModulationVector.parse(q)
        except ValueError as exc:
            raise ValueError(
                f"satellite_positions: q={q!r} is not a modulation vector with a "
                f"free direction ({exc}). Spell the line with a parameter letter, "
                "for example '(1/2,1/2,γ)', and pass its value in lambdas; a "
                "commensurate k goes to satellite_reflections") from exc
    raise TypeError(
        f"satellite_positions: q must be a superspace ModulationVector (or its "
        f"text, such as '(1/2,1/2,γ)'), not {type(q).__name__} {q!r}. A vector of "
        "numbers does not say which components are exact and which are free: "
        "declare the line with ModulationVector.parse('(1/2,1/2,γ)') and pass the "
        "value of each free parameter in lambdas, a Fraction for a commensurate "
        "value. A commensurate k on its own goes to satellite_reflections")


def _declared_values(q, lambdas) -> tuple:
    """One value per free direction: ``Fraction`` (or int) exact, float real."""
    n = q.dimension
    if lambdas is None:
        raise ValueError(
            f"satellite_positions: q={q.label()} has {n} free parameter(s) and "
            "lambdas=None. The line is declared and its values are not inferred: "
            f"pass lambdas with {n} value(s), a Fraction for a commensurate value "
            "or a float for an incommensurate one")
    vals = tuple(lambdas) if np.ndim(lambdas) else (lambdas,)
    if len(vals) != n:
        raise ValueError(
            f"satellite_positions: q={q.label()} has {n} free parameter(s), and "
            f"lambdas gives {len(vals)} value(s) {vals!r}; pass one per free "
            "direction, in the order of q.free")
    out = []
    for v in vals:
        if isinstance(v, bool) or not isinstance(v, numbers.Real):
            raise TypeError(
                f"satellite_positions: lambdas value {v!r} is not a real number; "
                "pass a Fraction for a commensurate value or a float")
        if isinstance(v, (Fraction, int, np.integer)):
            out.append(Fraction(v) if isinstance(v, Fraction) else Fraction(int(v)))
            continue
        x = float(v)
        if not math.isfinite(x):
            raise ValueError(
                f"satellite_positions: lambdas value {v!r} is not finite")
        out.append(x)
    return tuple(out)


def _declared_orders(harmonics) -> tuple[int, ...]:
    """The orders m = +h, −h for each declared |m| = h, ascending in h."""
    hs = tuple(harmonics) if np.ndim(harmonics) else (harmonics,)
    bad = [h for h in hs if isinstance(h, bool)
           or not isinstance(h, (int, np.integer)) or int(h) < 1]
    if not hs or bad:
        raise ValueError(
            f"satellite_positions: harmonics={harmonics!r} must be a non-empty "
            "set of positive integers |m|, such as (1,) or (1, 2); both signs "
            "of each are taken, so (1,) is the orders m = +1 and m = -1")
    return tuple(o for h in sorted({int(h) for h in hs}) for o in (h, -h))


def _two_theta_window(two_theta_range) -> tuple[float, float]:
    try:
        lo, hi = (float(x) for x in two_theta_range)
    except (TypeError, ValueError):
        raise ValueError(
            f"satellite_positions: two_theta_range={two_theta_range!r} must be "
            "two angles (min, max) in degrees") from None
    if not (math.isfinite(lo) and math.isfinite(hi) and 0.0 <= lo < hi <= 180.0):
        raise ValueError(
            f"satellite_positions: two_theta_range={two_theta_range!r} must "
            "satisfy 0 <= min < max <= 180 degrees")
    return lo, hi


def _position_orbits(sg, cell, parents: np.ndarray, rational, free, lambdas,
                     orders: tuple[int, ...], wavelength: float,
                     two_theta_max: float, two_theta_min: float) -> np.ndarray:
    """One d per Laue orbit of the Q = H + m·q in range, descending.

    q = q_r + Σ_j λ_j f_j with ``rational`` the exact q_r, ``free`` the
    integer f_j and ``lambdas`` the float λ_j (both empty for an exact q).  A
    row is carried exactly as den·(H + m·q_r), an integer vector, and m, its
    coefficient on the free part; the λ_j are read as **generic**, rationally
    independent of each other and of 1 (an incommensurate q), so two rows are
    one Q exactly when both parts are equal.  The image of a row under the
    Laue operation Rᵀ is (Rᵀ·den·(H + m·q_r), m·Rᵀf_j), so the orbit merge of
    :func:`_satellite_orbits` carries over unchanged: integer codes, the
    lexicographically largest image as the orbit's key, the largest
    enumerated row as its representative.  With no free part and the orders
    (1, −1) it **is** that merge, bit for bit (``tests/test_satellite_positions.py``).
    d comes from the real indices H + m·q.
    """
    den = _common_denominator(tuple(rational))
    r_int = np.array([int(c * den) for c in rational], dtype=np.int64)
    fdir = np.asarray(free, dtype=np.int64).reshape(-1, 3)
    shift = np.asarray(lambdas, dtype=np.float64) @ fdir.astype(np.float64)
    n_par = len(parents)
    rows = np.concatenate([den * parents + m * r_int for m in orders], axis=0)
    m_of = np.repeat(np.asarray(orders, dtype=np.int64), n_par)
    real = rows.astype(np.float64) / den + m_of[:, None].astype(np.float64) * shift
    # Q = 0 is no position (a float λ that cancels q_r, or m·q in L* for an
    # exact q, which puts the other satellites of that order on lattice points)
    live = np.any(real != 0.0, axis=1)
    rows, m_of, real = rows[live], m_of[live], real[live]
    d_min = _d_min(wavelength, two_theta_max)
    d = d_spacings(real, *cell)
    in_range = d >= d_min * 0.999
    if two_theta_min > 0.0:
        d_max = wavelength / (2.0 * np.sin(np.radians(max(two_theta_min, 1e-3) / 2.0)))
        in_range &= d <= d_max * 1.001
    rows, m_of, d = rows[in_range], m_of[in_range], np.asarray(d)[in_range]
    if len(rows) == 0:
        return np.zeros(0, dtype=np.float64)

    images_op = _laue_images(sg)
    ops = np.unique(images_op.reshape(len(images_op), 9), axis=0).reshape(-1, 3, 3)
    # the exact part, coded as in _satellite_orbits
    base = int(np.abs(images_op).sum(axis=2).max()) * int(np.abs(rows).max()) + 1
    radix = 2 * base + 1
    w = np.array([radix * radix, radix, 1], dtype=np.int64)
    offset = base * (radix * radix + radix + 1)
    code = (np.transpose(ops, (0, 2, 1)) @ w) @ rows.T + offset
    own_code = rows @ w + offset
    # the free part: Rᵀ·f_j coded once per operation with balanced digits, so
    # the image of a row is m times its operation's code (linear, exact)
    free_code = np.zeros(len(ops), dtype=np.int64)
    own_free = np.zeros(len(rows), dtype=np.int64)
    if len(fdir):
        imgs = np.einsum("oij,fj->ofi", ops, fdir).reshape(len(ops), -1)
        top = int(np.abs(imgs).max()) * max(abs(o) for o in orders) + 1
        radix_f = 2 * top + 1
        if radix_f ** imgs.shape[1] >= 2 ** 62:  # pragma: no cover - |f| ~ 1
            raise ValueError(
                f"satellite_positions: the free directions {fdir.tolist()} are "
                "too long to code exactly; give them as the shortest integer "
                "vectors along each line")
        place = np.array([radix_f ** i for i in range(imgs.shape[1])], dtype=np.int64)
        free_code = imgs @ place
        ident = int(np.flatnonzero(np.all(ops.reshape(len(ops), 9)
                                          == np.eye(3, dtype=np.int64).ravel(),
                                          axis=1))[0])
        own_free = m_of * free_code[ident]
    image_free = free_code[:, None] * m_of[None, :]
    # the orbit's key: the lexicographically largest (exact, free) image
    key_code = code.max(axis=0)
    key_free = np.where(code == key_code, image_free,
                        np.iinfo(np.int64).min).max(axis=0)
    by_own = np.lexsort((-own_free, -own_code))
    keys = np.stack([key_code, key_free], axis=1)[by_own]
    first = np.sort(np.unique(keys, axis=0, return_index=True)[1])
    d_reps = d[by_own[first]]
    return d_reps[_order_by_d(d_reps)]


def _check_code_width(sg, cell, wavelength: float, two_theta_max: float,
                      rational, orders: tuple[int, ...]) -> None:
    """Refuse a q whose exact part cannot be coded in int64, before any work.

    A row is den·(H + m·q_r) and is coded with ``radix`` digits per component
    (:func:`_position_orbits`), so den·(reach of H and m·q_r) must keep
    radix³ under 2⁶².  The bound is read from the cell alone (|Q_i| ≤ a_i/d_min,
    the parent grid's reach), so no grid is built to find out.
    """
    den = _common_denominator(tuple(Fraction(c) for c in rational))
    d_min = _d_min(wavelength, two_theta_max)
    reach = max(int(math.floor(a / d_min)) for a in cell[:3]) + 2
    m_max = max(abs(o) for o in orders)
    q_max = max(math.ceil(abs(Fraction(c))) for c in rational)
    rows_max = den * (reach + m_max * (q_max + 1))
    ops_max = int(np.abs(_laue_images(sg)).sum(axis=2).max())
    radix = 2 * (ops_max * rows_max + 1) + 1
    if radix ** 3 >= 2 ** 62:
        raise ValueError(
            f"satellite_positions: the exact part of q has denominator {den}, "
            "too large to code its orbits exactly (they are int64 integers). "
            "Declare a float λ for an incommensurate value, or a shorter "
            "rational (a Fraction built from a float, such as "
            "Fraction(0.691), has denominator 2**53; Fraction(691, 1000) "
            "has 1000)")


def satellite_positions(space_group,
                        cell: tuple[float, float, float, float, float, float],
                        wavelength: float,
                        two_theta_range: tuple[float, float],
                        q, lambdas=None, harmonics=(1,)) -> np.ndarray:
    """The distinct satellite positions Q = H + m·q in range, as d (Å), descending.

    One d per Laue orbit of Q (Friedel mates merged, action Rᵀ), the
    positions :func:`satellite_d_spacings` gives for a commensurate k, now at
    a modulation vector that may be **incommensurate**.  A satellite of a
    modulated or magnetically ordered phase sits at H + m·q for every vector
    H of the average cell's reciprocal lattice and an integer harmonic m
    (de Wolff, P. M., Janssen, T. & Janner, A. (1981). *Acta Cryst.* A**37**,
    625, eqs (1.1)-(1.2)).

    * ``q`` is a :class:`~rietx.crystallography.superspace.ModulationVector`
      (or its text, ``"(1/2,1/2,γ)"``): the exact rational part q_r and the
      free directions f_j of q = q_r + Σ λ_j f_j.  A vector of numbers is
      refused, so a float never decides which part of q is exact.
    * ``lambdas`` gives one value per free direction, declared, never
      inferred (``None`` is refused).  **A rational q is a λ fixed at a
      rational value on its line**: when every λ is a ``Fraction`` (or an
      int), q is exact and the call takes the exact path, so at
      ``harmonics=(1,)`` the result is :func:`satellite_d_spacings`'s for
      that k, bit for bit.  A float λ takes the real path and is read as
      generic: positions that coincide only at that value (at λ = 0.5, H + q
      and H′ − q for q = (0, 0, λ)) are kept apart, so declare a commensurate
      value as a ``Fraction``.
    * ``harmonics`` is the declared set of |m| (magCIF ``q_coeff``), both
      signs taken: ``(1,)`` is the orders m = ±1 that
      :func:`satellite_reflections` enumerates; ``(1, 2)`` adds m = ±2.
      Satellite intensity falls fast with |m|, so the set is declared rather
      than open-ended, and with |m| bounded the positions in a 2θ range are
      finite (Dušek, M., Petříček, V., Wunschel, M., Dinnebier, R. E. & van
      Smaalen, S. (2001). *J. Appl. Cryst.* **34**, 398, p. 399).  An exact
      q whose m·q is a reciprocal-lattice vector puts that order on the
      lattice points, which are positions too (the m = 0 point itself is
      not); q itself in L* is k = 0 and refused
      (:func:`check_propagation_vector`).
    * ``two_theta_range`` is (min, max) in degrees, at ``wavelength``; as in
      :func:`satellite_reflections`, a position up to 0.1 % in d past either
      end is kept.

    H runs over the **reciprocal lattice** (:func:`reciprocal_lattice_mask`,
    centring only): glide and screw absences are conditions on the nuclear
    structure factor and are not applied, as in :func:`satellite_reflections`.
    One parent grid serves the call (:func:`_parent_grid`), widened for the
    largest |m·q_i|; d comes from the real indices H + m·q.  The main
    reflections (m = 0) are not among the positions and are untouched.  The
    (h k l m) rows, the dedup under the (3+1)D superspace point group with
    multiplicities, the absences derived from the superspace operators and
    the merge of coincident rows at a commensurate q are WP-1993's second
    half (N-W3b), not this call.
    """
    sg = _resolve(space_group)
    line = _declared_line(q)
    values = _declared_values(line, lambdas)
    orders = _declared_orders(harmonics)
    two_theta_min, two_theta_max = _two_theta_window(two_theta_range)
    if all(isinstance(v, Fraction) for v in values):
        kk = check_propagation_vector(sg, line.value(*values))
        _check_code_width(sg, cell, wavelength, two_theta_max, kk, orders)
        if orders == _ORDERS:
            # today's exact path, untouched: the positions the report arm
            # and the k-grid already read
            return satellite_d_spacings(sg, cell, wavelength, two_theta_max,
                                        [kk], two_theta_min)[0]
        rational, free, lams = kk, (), ()
        reach = [abs(float(c)) for c in kk]
    else:
        # a Fraction λ is exact: fold it into the rational part and leave
        # only the float directions free (q_r += λ_j·f_j)
        rational = list(line.rational)
        free, lams = [], []
        for v, f in zip(values, line.free):
            if isinstance(v, Fraction):
                rational = [c + v * int(fc) for c, fc in zip(rational, f)]
            else:
                free.append(f)
                lams.append(v)
        rational = tuple(Fraction(c) for c in rational)
        free, lams = tuple(free), tuple(lams)
        # a float is a dyadic rational exactly; where q is then integral the
        # float values are exact and the exact path's k = 0 refusal applies
        exact = line.value(*(Fraction(v) for v in values))
        if all(Fraction(c).denominator == 1 for c in exact):
            check_propagation_vector(sg, exact)
        _check_code_width(sg, cell, wavelength, two_theta_max, rational, orders)
        shift = np.asarray(lams, dtype=np.float64) @ np.asarray(free, dtype=np.float64)
        reach = [abs(float(c) + s) for c, s in zip(rational, shift)]
    # H = Q − m·q, so each index range reaches ⌈max|m·q_i|⌉ past the sphere,
    # plus one for the d filter's slack (the default 2 is |k_i| < 1)
    top = max(abs(o) for o in orders) * max(reach)
    margin = 1 + max(1, math.ceil(top))
    parents = _parent_grid(sg, cell, wavelength, two_theta_max, margin=margin)
    return _position_orbits(sg, cell, parents, rational, free, lams, orders,
                            wavelength, two_theta_max, two_theta_min)


def merge_satellites(nuclear: ReflectionSet, sat: ReflectionSet) -> ReflectionSet:
    """One reflection list carrying both, sorted by descending d.

    The compiled phase gets **one** array per quantity because everything
    downstream — the frozen windows, the FCJ node counts, the Le Bail
    partition, the Pawley block, the tick list, the observation count — is
    written over "the phase's reflections" and a satellite is one of those
    (WP-1326 § Seams).  What distinguishes them is ``satellite_order``, which
    the structure-factor path reads to contribute exactly zero there.

    ``sat`` is built by :func:`satellite_reflections` and is kept as its own
    object by the caller, so the second set is still a
    :class:`~rietx.crystallography.symmetry.ReflectionSet` frozen beside the
    nuclear one; this is the merge, not a replacement for it.
    """
    if len(sat) == 0:
        return nuclear
    hkl = np.concatenate([nuclear.hkl.astype(np.int64), sat.hkl.astype(np.int64)])
    mult = np.concatenate([nuclear.multiplicity, sat.multiplicity])
    d = np.concatenate([nuclear.d, sat.d])
    order = np.concatenate([np.zeros(len(nuclear), dtype=np.int64),
                            sat.satellite_order.astype(np.int64)])
    sort = _order_by_d(d)  # the nuclear list's tie rule, nuclear rows first
    return ReflectionSet(hkl=hkl[sort], multiplicity=mult[sort], d=d[sort],
                         spacegroup=nuclear.spacegroup,
                         extra=dict(nuclear.extra),
                         satellite_order=order[sort],
                         propagation_vector=sat.propagation_vector)


# --------------------------------------------------------------------------
# the candidate set (issue #257 A1, A2)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class KCandidate:
    """One candidate propagation vector, with the labels a reader can use.

    ``name`` is **positional** and deterministic (``k1``, ``k2``, …, in the
    generator's own order); ``vector`` is the plain-vector spelling, which is
    the label a user can always check; ``cdml`` is the CDML k-label and is
    ``None`` until the per-Bravais-lattice tables land (:func:`cdml_label`).
    ``origin`` names the generator that produced it, so a ranked list from a
    different candidate set says where it came from.
    """

    k: KVector
    name: str
    vector: str
    origin: str
    cdml: str | None = None

    @property
    def label(self) -> str:
        """What a report prints: the CDML label where there is one, else the vector."""
        return self.vector if self.cdml is None else f"{self.cdml} {self.vector}"


#: A candidate generator takes a space group and returns labelled k's.  Made a
#: function from day one (issue #257 A1) so the successor rung — a search over
#: every special point and line of the Brillouin zone, then a general-k grid —
#: drops into the report arm without touching it.
CandidateGenerator = Callable[[object], Sequence[KCandidate]]

#: The third-order points WP-1326 adds on a hexagonal P lattice, in
#: conventional reciprocal coordinates: K and H, which are points of symmetry
#: of that lattice alone (Bradley & Cracknell 1972, Table 3.6; Hinuma et al.
#: 2017, Tables 84-86).  On an R lattice they are not, in either setting
#: (ruled by Mike on #1688, WP-2221).  Two literals rather than a rule, and
#: that is the WP's choice: this rung enumerates, it does not search.
_TRIGONAL_POINTS = ((Fraction(1, 3), Fraction(1, 3), Fraction(0)),
                    (Fraction(1, 3), Fraction(1, 3), Fraction(1, 2)))


def cdml_label(space_group, k) -> str | None:
    """The CDML k-label of ``k``, or ``None`` — the deferred hook (#257 A2).

    MAGNDATA, ISODISTORT and k-SUBGROUPSMAG all speak these labels (Aroyo,
    M. I., Orobengoa, D., de la Flor, G., Tasci, E. S., Perez-Mato, J. M. &
    Wondratschek, H. (2014). *Acta Cryst.* A**70**, 126), so a report that
    carried them would let a user cross-check directly.  They need the
    per-Bravais-lattice k-label tables, which are a data source of their own
    and are **not** derivable from the operations alone — the same reason
    :mod:`rietx.crystallography.representation.irreps` labels its irreps
    positionally.  Returning ``None`` rather than inventing a scheme is the
    deliberate choice: a made-up label would look like CDML and disagree
    with it.
    """
    return None


def _shortest_spelling_key(k: KVector) -> tuple:
    """Order among equivalent spellings of one k: shortest, fewest minus signs.

    |k|₁ in conventional fractional components, then the number of negative
    components, then the plain tuple — a pure function of the numbers, so the
    spelling a report prints does not depend on the cell's metric.  On a P
    lattice it picks the member of {0, ½}³, which is the spelling the set had
    before it was derived from the lattice.
    """
    return (sum(abs(c) for c in k), sum(c < 0 for c in k), k)


def _order_two_kvectors(space_group) -> tuple[KVector, ...]:
    """The seven k ≢ 0 with k ≡ −k, one shortest spelling each, sorted.

    k ≡ −k exactly when 2k is a vector of the reciprocal lattice L* (the
    FullProf rule :func:`minus_k_is_k` states), so these are the points
    k = H/2 with H in L* and H not in 2L* — the classes of L*/2L* minus the
    origin, seven for every three-dimensional lattice.  In the primitive
    reciprocal basis they are ½(n₁b₁* + n₂b₂* + n₃b₃*), n ∈ {0, 1}³; on a P
    lattice that is {0, ½}³ minus the origin.  On a centred lattice written
    in conventional axes it is **not**: on F the three X points (1, 0, 0),
    (0, 1, 0), (0, 0, 1) are among them and (½, 0, 0) is not, because
    2·(½, 0, 0) = (1, 0, 0) violates the F condition (all indices of one
    parity), so +(½, 0, 0) and −(½, 0, 0) are two vectors and that point lies
    on a line inside the zone, halfway from Γ to X.

    Enumerated rather than derived from a basis: with N lattice points per
    conventional cell, N·Z³ lies in L*, so every class has a spelling with
    |components| ≤ N/2, and H = 2k runs over the integer box [−N, N]³ kept by
    :func:`reciprocal_lattice_mask`.  Two k are one class when their difference
    is an integer vector the same mask keeps.  The count is checked, not
    assumed.
    """
    sg = _resolve(space_group)
    n = len(_centring_rows(sg))
    span = np.arange(-n, n + 1)
    box = np.array(np.meshgrid(span, span, span, indexing="ij")).reshape(3, -1).T
    in_lattice = box[reciprocal_lattice_mask(sg, box)]

    def same_class(a: KVector, b: KVector) -> bool:
        diff = [x - y for x, y in zip(a, b)]
        if any(c.denominator != 1 for c in diff):
            return False
        return bool(reciprocal_lattice_mask(
            sg, np.array([[int(c) for c in diff]], dtype=np.int64))[0])

    zero = (Fraction(0),) * 3
    classes: list[KVector] = []
    for h in in_lattice:
        kk: KVector = tuple(Fraction(int(c), 2) for c in h)  # type: ignore[assignment]
        if same_class(kk, zero):
            continue
        for i, rep in enumerate(classes):
            if same_class(kk, rep):
                if _shortest_spelling_key(kk) < _shortest_spelling_key(rep):
                    classes[i] = kk
                break
        else:
            classes.append(kk)
    if len(classes) != 7:
        raise RuntimeError(
            f"{len(classes)} classes of k ≡ −k found on {sg.xhm()!r}; "
            "L*/2L* has eight elements on every three-dimensional lattice")
    return tuple(sorted(classes))


def zone_boundary_candidates(space_group, *,
                             parent: tuple[str, str] | None = None,
                             ) -> tuple[KCandidate, ...]:
    """The enumerated candidate set WP-1326 fixes — the default generator.

    The points where k ≡ −k on the phase's **own** lattice
    (:func:`_order_two_kvectors`), plus (⅓, ⅓, 0) and (⅓, ⅓, ½) on a hexagonal
    P lattice, reduced to **one representative per star**.  Those two are the
    K and H points, points of symmetry of the hexagonal P lattice only
    (Bradley, C. J. & Cracknell, A. P. (1972). *The Mathematical Theory of
    Symmetry in Solids*, Table 3.6; Hinuma et al. 2017, Tables 84-86).  An R
    group gets neither, in either setting, so ``:H``, ``:R`` and a child of
    either list the same stars, T, L and F (ruled by Mike on #1688).  The
    lattice is read from the tabulated setting, never from the crystal system,
    which takes in the R lattice too.

    ``parent`` is a child's ``(Phase.parent_cell.space_group,
    Phase.parent_cell.transform)``.  Given, the lattice is the **parent's**,
    and its K and H are carried into the child's axes through (P, p): a
    reciprocal vector transforms as k′ = k·P.  An operation list in axes no
    tabulated setting has, given no parent, gets neither point.  The star
    reduction is not a convenience: every arm of a star generates the
    identical satellite list (the enumeration merges over the whole Laue
    group), so keeping all of them would put exact ties in a ranking that is
    supposed to be read.  The representative of a star is its shortest
    spelling (:func:`_shortest_spelling_key`), and stars are listed in the
    order of their representatives.

    On a P lattice this is {0, ½}³ minus the origin, as the WP writes it:
    seven on P -1, three on P m -3 m, where the face and edge points collapse
    onto two stars.  On a centred lattice the literal {0, ½}³ in conventional
    axes is not that set — on F m m m only (½, ½, ½) of its seven members has
    2k in the reciprocal lattice, and the X point (1, 0, 0), where the
    Pr₀.₅Sr₀.₅MnO₃ structure of the GSAS-II tutorial "Magnetic-IV" orders, is
    not among them — so the set is derived from the lattice.  It is never
    longer than seven before the star merge, on any lattice.

    The set is a function of the group alone, so it is computed once per
    group and kept: the star reductions run in exact rationals and cost
    0.17-0.24 s on a cubic group (one loaded Mac, 2026-11-02), which a
    report paid once per phase per stage
    (WP-1335).  The tuple and its candidates are immutable.
    """
    sg = _resolve(space_group)
    key = (("hall", sg.hall) if isinstance(sg, gemmi.SpaceGroup) else ("ops", sg),
           parent)
    held = _ZONE_BOUNDARY_CACHE.get(key)
    if held is None:
        held = _ZONE_BOUNDARY_CACHE[key] = _zone_boundary_candidates(sg, parent)
    return held


#: :func:`zone_boundary_candidates` per group: one entry per setting a
#: process meets, so it is never evicted.
_ZONE_BOUNDARY_CACHE: dict[tuple, tuple[KCandidate, ...]] = {}


def _hexagonal_p_points(sg, parent) -> list[KVector]:
    """K and H in ``sg``'s axes where the lattice is hexagonal P, else none.

    The lattice letter is the tabulated setting's (``hm``'s first letter): an
    R group reads ``R`` in both settings, where gemmi's centring type reads
    ``P`` on rhombohedral axes.  With ``parent`` the setting is the parent's
    and the points are mapped by its (P, p).
    """
    if parent is not None:
        from .magnetic.operators import parse_transform

        setting = gemmi.SpaceGroup(parent[0])
        p_matrix, _ = parse_transform(parent[1])
    else:
        try:
            setting = sg.closest_type if isinstance(sg, OperatorGroup) else sg
        except ValueError:
            return []
        p_matrix = None
    if setting is None or setting.hm[0] != "P" or \
            setting.crystal_system_str() not in ("hexagonal", "trigonal"):
        return []
    if p_matrix is None:
        return list(_TRIGONAL_POINTS)
    return [tuple(sum((k[j] * p_matrix[j][i] for j in range(3)), Fraction(0))
                  for i in range(3))
            for k in _TRIGONAL_POINTS]


def _zone_boundary_candidates(sg, parent=None) -> tuple[KCandidate, ...]:
    stars: dict[frozenset[KVector], KVector] = {}
    for kk in _order_two_kvectors(sg):
        arms = frozenset(star(sg, kk))
        held = stars.get(arms)
        if held is None or _shortest_spelling_key(kk) < _shortest_spelling_key(held):
            stars[arms] = kk
    raw: list[KVector] = sorted(stars.values())
    # (⅓, ⅓, ·) is K/H only on a hexagonal P lattice (ruled by Mike on #1688).
    # A parent's K or H carried into a child that lost the parent's
    # translations (a √3 × √3 cell) can land on the child's reciprocal
    # lattice, k ≡ 0, where every satellite sits on a nuclear line.
    raw.extend(kk for kk in _hexagonal_p_points(sg, parent)
               if not equivalent_kvectors(sg, kk, (0, 0, 0)))
    out: list[KCandidate] = []
    seen: set[frozenset[KVector]] = set()
    for kk in raw:
        arms = frozenset(star(sg, kk))
        if arms in seen:
            continue
        seen.add(arms)
        out.append(KCandidate(
            k=kk, name=f"k{len(out) + 1}", vector=format_kvector(kk),
            origin="zone_boundary", cdml=cdml_label(sg, kk)))
    return tuple(out)


def check_candidate_denominators(candidates: Sequence[KCandidate]) -> None:
    """Raise if a generator returned a k this package cannot serve.

    A generator is a caller's function (issue #257 A1), so the arm validates
    what it gets rather than trusting it: every component must be a rational
    of denominator at most ``K_MAX_DENOMINATOR``, which is the commensurate
    fence, and no candidate may be k = 0.
    """
    for cand in candidates:
        for comp in cand.k:
            if comp.denominator > K_MAX_DENOMINATOR:
                raise ValueError(
                    f"candidate {cand.name} = {cand.vector} has a component "
                    f"with denominator {comp.denominator} > "
                    f"{K_MAX_DENOMINATOR}: this rung is commensurate only")
        if all(c == 0 for c in cand.k):
            raise ValueError(
                f"candidate {cand.name} is k = 0, which puts every satellite "
                "on a nuclear line and cannot be scored (see "
                "check_propagation_vector)")
