"""Displacive modes of a child structure in Å: complete, and in the reference metric.

A distorted structure (the *child*, group H) is its high-symmetry *parent*
(group G) plus a displacement field, and that field splits into components
that transform by single irreps of G.  This module builds the complete set of
symmetry-adapted modes a stated child admits, in the AMPLIMODES unit, and
decomposes a given child into amplitudes A_τ per (k, irrep, direction).

**Public API — WP-1419 chunk 1, 2026-10-13.**

::

    reference_metric(parent, child, transform, *, reference="parent")  -> (3, 3) float
    normalise_in_cell(fields, metric, *, lattice_points=1)            -> (m, N, 3) float
    distortion_basis(parent, child, transform, *, reference="parent")  -> ModeBasis
    mode_amplitudes(parent, child, transform, *, reference="parent", tolerance=1.5)
                                                                      -> ModeDecomposition
    displacive_statement(parent, child, transform, *, seed=DISTORTION_SEED,
                         reference="parent", tolerance=1.5)         -> DisplaciveStatement
    displacive_statement(parent, candidate=DistortionCandidate, *, seed=DISTORTION_SEED)
                                                                      -> DisplaciveStatement
    parent_site_ties(site_map, atoms, *, phase_index=0)              -> tuple of Biso ties
    reference_strain(phase)                                          -> (ε_a, ε_b, ε_c)

``displacive_statement`` is WP-1419 chunk 3 (2026-10-21): the child as its
parent plus absolute, refinable mode amplitudes (``Phase.distortion_modes``),
its cell derived from the parent's (``Phase.parent_cell``), from a stated
child or from a ``distortion_candidates`` entry.

``parent`` and ``child`` are :class:`~rietx.schemas.structure.Phase` objects.
``transform`` is (P, p) with r_parent = P·r_child + p: the columns of P are the
child's conventional axes in parent fractions, and p is the child's origin in
the parent cell.  :func:`distortion_basis` reads the child's group and cell
only; :func:`mode_amplitudes` also reads its atoms.

Conventions, each of which a caller can get wrong silently:

1. **The unit.**  A mode is normalised so that Σ mult·|ε|² = 1 over a
   *primitive* cell of the child lattice, with |ε| in Å, and the modes of one
   irrep are orthonormal in the same sum (Perez-Mato, Orobengoa & Aroyo 2010,
   eqs. 3–4, p. 560; Orobengoa et al. 2009, eq. 9, pp. 823–824).  The
   multiplicity is that of the primitive cell, not ITA's for a centred group
   (Orobengoa 2009's footnote): an I-centred child sums over half its
   conventional cell.  Normalising over one *parent* cell instead divides
   every amplitude by √(index), the ratio of the two primitive volumes.
   A_τ = (Σ_m A²_{τ,m})^½ is the norm of the field's projection on the
   irrep's subspace, so it does not depend on the basis chosen inside it
   (eqs. 5–7).  No mass and no occupancy weight enters: a partially occupied
   site counts once.
   Test: tests/test_distortion_modes.py::test_an_i_centred_child_sums_over_half_its_conventional_cell

2. **The metric is the unstrained reference metric**, G_ref = Pᵀ·G_parent·P,
   never the child's own cell.  Orobengoa 2009 § 2.2, p. 822: "for full
   mathematical consistency (orthogonality and completeness of the set of
   symmetry-adapted modes etc.), the symmetry-mode analysis of the distorted
   structure should be performed disregarding the strain component".  In the
   child's strained metric the parent point group is not an isometry, the
   irrep subspaces at one k are not orthogonal, and Σ A_τ² ≠ ‖u‖² (0.007 Å
   on the shipped LaMnO₃ fixture).  **The default, ``reference="parent"``,
   takes G_parent from the parent phase's stated cell**, read as its group's
   (``metric.read_stated_cell``: a symbol's ties and fixed angles, or an
   operation list's Reynolds average, imposed within the parameter table's
   band; past it refused, ``REFERENCE_CELL_NOT_PARENT_SYMMETRIC``).  That is AMPLIMODES's reference
   structure, the parent the user states (Orobengoa 2009 § 2.2, p. 822), and
   under it the printed amplitudes of Perez-Mato 2010's supplementary tables
   are reproduced at their last digit (SrZrO₃ and LaMnO₃ at 300 K; under
   ``"average"`` they miss by up to 0.013 Å).  ``reference="average"`` takes
   G_parent as the parent-symmetric part of the child's metric, the Reynolds
   average ⟨Rᵀ·G·R⟩ over the parent point group: the explicit choice for a
   parent with no measured cell.  The two differ by the Γ1 strain between the
   child's parent-symmetric cell and the stated one (Campbell et al. 2006
   § 4.5: strain is a Γ-point order parameter).  For a cubic parent
   A_τ(parent) = A_τ(average)/(1 + ε) exactly, with 1 + ε = a_rms/a_parent and
   a_rms = (tr G/3)^½ of the child's metric in the parent frame, a pure scale,
   so a guessed parent cell rescales every A_τ.  For a lower parent each free
   edge has its own ratio, one A_τ can mix them, and a free angle moves the
   amplitudes too.  ``ModeDecomposition.reference_strain`` and
   :func:`reference_strain` print ε per parent axis, edges only: a parent
   stated at a wrong free angle reads zero there.  SrZrO₃ (Pnma) read under
   ``"average"`` is ×0.9890 of the printed amplitudes.  The reference is
   fixed for the life of a ``DistortionModes`` record (``reference_cell``): a fit
   refines the parent's cell and the amplitudes, never re-decomposes, and
   reports A_τ = ‖A‖ in the stated reference with the strain beside it.
   Test: tests/test_distortion_modes.py::test_the_default_reproduces_the_printed_amplitudes_at_their_last_digit,
   ::test_a_guessed_parent_edge_rescales_every_amplitude_and_the_strain_says_by_how_much

3. **The uniform translation is not a mode.**  It is the acoustic part of the
   Γ-point polar irrep, and it is exactly flat in the data.  It is removed
   from that irrep's subspace, and a polar child's displacement field is
   shifted to keep the arithmetic centre of the atoms unmoved: "the choice
   that makes this global translation zero" (Perez-Mato 2010 p. 561;
   Orobengoa 2009 p. 831, YMnO₃).  The unweighted mean is removed for every
   child; for a non-polar one it is zero by symmetry.
   The polar Γ irrep therefore has one mode fewer than AMPLIMODES lists
   (BaTiO₃ Amm2: three GM4− modes here, four there, because its basis keeps
   the translation, Orobengoa 2009 § 2.2), so e(τ) is not comparable
   component by component; A_τ agrees.
   Test: tests/test_distortion_modes.py::test_a_polar_child_loses_its_global_translation

4. **The basis is complete.**  Every irrep with a non-zero subduction
   frequency under H contributes, primary or secondary, Γ-point ones included
   (Campbell et al. 2006 p. 611; Perez-Mato 2010 p. 561), so Σ_τ n_modes is the
   number of free coordinates of the child.  This is asserted before a basis
   is returned.
   Test: tests/test_distortion_modes.py::test_the_basis_is_complete

5. **Labels are this package's.**  ``irrep`` is the small-irrep label of
   :mod:`.irreps` at the first arm of the star present in the child, not
   Miller–Love's R4+ or M3+; the comparison with a published table is made on
   the isotropy subgroup each component reports, which does not depend on the
   gauge (the convention :mod:`~rietx.crystallography.magnetic.isotropy`
   states for its direction labels).  Two irreps can share an isotropy
   subgroup and a mode count (a perovskite's M2+ and M3+ both give P4/mbm
   with one mode), so the subgroup does not always name the row; the
   displacement pattern does.  Mode labels also depend on the parent's
   origin: with the B cation of a perovskite at the origin the octahedral
   tilt is R4+, with the A cation there it is R5− (Campbell et al. 2006
   § 4.7, p. 613; Perez-Mato 2010 footnote 8, p. 578).
   Test: tests/test_distortion_modes.py::test_lamno3_decomposes_alike_under_either_origin_of_its_parent

6. **Scope.**  Every k the child lattice admits is handled, with the arms of
   one star grouped into one irrep by the parent operations that carry one
   arm to another.  Complex irreps (2k not a reciprocal lattice vector) are
   built as the real span of the k and −k fields, which is the physically
   irreducible pair; the KNiCl₃ P6₃/mmc → P6₃cm decomposition printed in
   Perez-Mato 2010's supplementary material (K3 at k = (⅓, ⅓, 0)) checks
   that path.  A child whose atoms do not pair one to one with the
   parent's (an ordered vacancy, a substitution) is refused.
   Test: tests/test_distortion_modes.py::test_a_k_whose_double_is_not_reciprocal_is_counted_once,
   ::test_a_child_whose_atoms_do_not_pair_is_refused; a complex irrep against
   a published table: owed.

References
----------
Perez-Mato, J. M., Orobengoa, D. & Aroyo, M. I. (2010). *Acta Cryst.* A**66**,
558 — AMPLIMODES's normalisation (eqs. 3–4, p. 560), the amplitude A_τ
(eqs. 5–7), the polar origin (p. 561), primary and secondary irreps (p. 561),
and the LaMnO₃ decomposition of Table 13, p. 577.
Orobengoa, D., Capillas, C., Aroyo, M. I. & Perez-Mato, J. M. (2009).
*J. Appl. Cryst.* **42**, 820 — eq. (9), the Å unit and the primitive-cell
multiplicity; § 2.2, p. 822, the unstrained reference structure.
Campbell, B. J., Stokes, H. T., Tanner, D. E. & Hatch, D. M. (2006).
*J. Appl. Cryst.* **39**, 607 — strain as a Γ-point order parameter (§ 4.5)
and the complete mode set of a subgroup (p. 611).
"""

from __future__ import annotations

import functools
import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import TYPE_CHECKING

import numpy as np

from ... import _atom_paths
from ..species import element_symbol
from ..symmetry import _group_arrays, group_key, resolve_group, site_orbit
from ..wyckoff import SPGLIB_REFUSALS
from .irreps import canonical_kvector, equivalent_kvectors, small_irreps
from .modes import basis_vectors, magnetic_representation

if TYPE_CHECKING:
    from ...schemas.common import Diagnostic

#: Rank and residual tolerance on the projected subspaces.  Every matrix here
#: is an average of permutation-times-rotation matrices in a well-conditioned
#: metric, so true zeros sit at 1e-14 and true ones at 1.
_RANK_TOL = 1e-8

#: How close (in parent or child fractions) two positions must be to count as
#: the same atom, and an operation matrix to integers to keep the child lattice.
_POSITION_TOL = 1e-6

#: The round-off bound (Å) on the part of a paired displacement field the
#: child's own modes do not reach, above which the pairing broke the stated
#: group and is refused (``CHILD_FIELD_UNREACHED``), and within which two
#: lengths are equal when a reading is checked for ties.  It is a length and
#: :data:`_POSITION_TOL` a fraction, so each is retuned without moving the other.
_RESIDUAL_TOL = 1e-6

#: The order-of-magnitude scale (Å) of the generic displacement used to read a
#: component's isotropy subgroup with spglib, and spglib's tolerance on it.
_PROBE_AMPLITUDE = 0.05
_PROBE_SYMPREC = 1e-3

REFERENCES = ("average", "parent")


# --------------------------------------------------------------------------
# results
# --------------------------------------------------------------------------

@dataclass(frozen=True, eq=False)
class IrrepModes:
    """The modes one irrep of the parent contributes to a child.

    ``vectors[m]`` is mode m as ``(N, 3)`` displacements in child fractions
    per Å of amplitude, on :attr:`ModeBasis.positions`; the set is orthonormal
    over the child's primitive cell in the reference metric.  ``k`` is the
    first arm of the star present in the child (parent conventional reciprocal
    coordinates) and ``arms`` all of them.  ``isotropy_group`` is the group of
    a generic displacement inside this irrep's modes (Table 13's subgroup
    column), and ``primary`` says whether that group is the child's own, ``None`` when spglib
    named no group for the probe (nothing was checked, so neither answer is given).
    It is primary from the symmetry viewpoint (Perez-Mato, Orobengoa & Aroyo
    2010, *Acta Cryst.* A**66**, 558, § 2), not § 4's energetic sense, which
    this flag cannot decide.  All ``False`` on Pnma means the primaries are
    coupled (Campbell, Stokes, Tanner & Hatch 2006, *J. Appl. Cryst.* **39**,
    607, § 4.6); the amplitudes show which.
    """

    k: tuple[str, str, str]
    arms: tuple[tuple[str, str, str], ...]
    irrep: str
    isotropy_group: str
    primary: bool | None
    vectors: np.ndarray  # (m, N, 3) child fractions per Å

    @property
    def n_modes(self) -> int:
        return int(self.vectors.shape[0])


@dataclass(frozen=True, eq=False)
class ModeBasis:
    """Every mode a child admits, grouped by irrep, in the reference metric."""

    components: tuple[IrrepModes, ...]
    positions: np.ndarray  # (N, 3) reference positions, child fractions
    species: tuple[str, ...]
    transform: tuple[np.ndarray, np.ndarray]
    metric: np.ndarray  # (3, 3) G_ref in the child frame
    lattice_points: int
    child_group: str
    parent_atoms: np.ndarray  # (N,) index of the parent atom each position is an image of

    @property
    def n_modes(self) -> int:
        return sum(c.n_modes for c in self.components)


@dataclass(frozen=True, eq=False)
class ModeAmplitude:
    """One irrep's share of a child's distortion, in Å.

    Attributes
    ----------
    k
        The propagation vector of the irrep, as three fractions of the parent's
        reciprocal cell such as ``("1/2", "1/2", "0")``. Where the irrep has several,
        it is the first one that the child's cell holds.
    irrep
        The label rietx gives the irrep at ``k``. It is not Miller and Love's, and it
        depends on where the parent's origin is. Compare with a published table by
        ``isotropy_group`` and the displacements.
    isotropy_group
        The space group the parent would have after a general displacement along this
        irrep's modes alone, as its symbol and number, such as ``P4/mbm (127)``. It
        belongs to the modes and not to the amplitudes found, so a row with an
        ``amplitude`` of 0 has one too. ``unidentified`` where spglib named none.
    primary
        Whether that is the child's own space group. It does not say that the irrep's
        ``amplitude`` is large, or above 0. ``None`` where spglib named no group, for
        this irrep's modes or for the child's.
    n_modes
        How many modes of the irrep the child leaves free.
    amplitude
        The size of the irrep's part of the displacement, in Å. It is the root of the
        summed squares of ``mode_amplitudes``.
    mode_amplitudes
        The amplitude of each mode, in Å. They depend on how the modes were chosen
        inside the irrep, and ``amplitude`` does not.
    """

    k: tuple[str, str, str]
    irrep: str
    isotropy_group: str
    primary: bool | None
    n_modes: int
    amplitude: float
    mode_amplitudes: tuple[float, ...]


@dataclass(frozen=True, eq=False)
class ModeDecomposition:
    """A child decomposed against its parent into ``A_τ`` per (k, irrep, direction).

    ``reference_strain`` is the Γ1 strain ε_i = √(G_avg,ii/G_ref,ii) − 1 in the
    parent's frame (module docstring, convention 2).

    Attributes
    ----------
    rows
        One entry for each irrep the child admits, those with an amplitude of 0
        included.
    total
        The size of the whole displacement, in Å. It is the root of the squared
        displacements summed over the atoms of the child's primitive cell, without
        ``translation``. Its square is the sum of the squared amplitudes of ``rows``.
    residual
        The part of ``total`` that no mode reaches, in Å. It is rounding error, since
        a child with more than 1e-6 Å is refused.
    translation
        The mean displacement of the atoms, in fractions of the child's cell. It
        moves the whole structure, so it was taken out before the modes were fitted.
    displacements
        The displacement of each atom from the parent structure, in fractions of the
        child's cell and without ``translation``. An array with a row per atom, in
        the order of ``basis.positions``.
    basis
        The modes the displacements were split into, with the parent's atom positions
        and the undistorted cell they are measured in.
    pairing_margin
        How near the pairing of the child's atoms with the parent's came to another
        choice, in Å. It is the distance from an atom to the nearest other parent
        atom of its element, less the distance to its partner, at the atom where that
        is smallest. About 0 where an atom sits midway between two, so that the
        choice was arbitrary, and negative where an atom was paired past a nearer
        one. An undistorted child gives its shortest distance between like atoms.
    reference_strain
        How much longer the child's cell is than the undistorted one along each
        parent axis, as a fraction, after the child's cell is averaged over the
        parent's symmetry. 0 with ``reference="average"``. For a cubic parent every
        amplitude is 1/(1 + this) times what it would be with ``"average"``, so a
        guessed parent cell shows here.
    """

    rows: tuple[ModeAmplitude, ...]
    total: float
    residual: float
    translation: tuple[float, float, float]
    displacements: np.ndarray  # (N, 3)
    basis: ModeBasis
    pairing_margin: float
    reference_strain: tuple[float, float, float]


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _value(x) -> float:
    return float(getattr(x, "value", x))


def _cell_metric(cell) -> np.ndarray:
    from ..metric import metric_from_cell

    return metric_from_cell([_value(getattr(cell, n))
                             for n in ("a", "b", "c", "alpha", "beta", "gamma")])


def _group(phase):
    return resolve_group(phase.space_group, phase.symmetry_operations)


def _operations(group) -> tuple[np.ndarray, np.ndarray]:
    _, rot, tran = _group_arrays(group_key(group))
    return np.rint(rot).astype(np.int64), np.asarray(tran, dtype=np.float64)


def _transform(transform) -> tuple[np.ndarray, np.ndarray]:
    try:
        big, small = transform
    except (TypeError, ValueError):
        raise ValueError("transform must be (P, p): a 3×3 matrix whose columns are the "
                         "child's axes in parent fractions, and the child's origin") from None
    big = np.asarray(big, dtype=np.float64).reshape(3, 3)
    small = np.asarray(small, dtype=np.float64).reshape(3)
    if abs(np.linalg.det(big)) < 1e-9:
        raise ValueError(f"transform P is singular: {big.tolist()}")
    return big, small


def _wrap(x: np.ndarray) -> np.ndarray:
    out = x - np.floor(x + _POSITION_TOL)
    out[np.abs(out) < _POSITION_TOL] = 0.0
    return out


def _is_lattice(delta: np.ndarray, centrings: np.ndarray) -> bool:
    shifted = delta[None, :] - centrings
    return bool(np.any(np.all(np.abs(shifted - np.rint(shifted)) < _POSITION_TOL, axis=1)))


def _centrings(rot: np.ndarray, tran: np.ndarray) -> np.ndarray:
    """The group's centring translations: those of its identity-rotation operations.

    gemmi's operation list carries the conventional cell's centring, so these
    are (0, 0, 0) and the centring vectors: coset representatives of the
    lattice relative to the conventional cell's integer lattice, as many as the
    lattice points in one conventional cell (Souvignier 2016, *International
    Tables for Crystallography* Vol. A, 6th ed., ch. 1.3, pp. 24–25).
    """
    return tran[np.all(rot == np.eye(3, dtype=np.int64), axis=(1, 2))]


def _keeps_lattice(rc: np.ndarray, centrings: np.ndarray) -> bool:
    """Whether the rotation ``rc`` maps the lattice of ``centrings`` onto itself.

    ``rc`` is in the fractions of the cell the centrings are stated in, and the
    lattice is that cell's integer vectors plus the centrings, (0, 0, 0) among
    them.  A rotation keeps volume, so into itself is onto itself.
    """
    return all(_is_lattice(rc @ g, centrings) for g in (*np.eye(3), *centrings))


def _orth(columns: np.ndarray) -> np.ndarray:
    """Orthonormal basis (Euclidean) of the span of ``columns``."""
    if columns.size == 0:
        return np.zeros((columns.shape[0], 0))
    u, s, _ = np.linalg.svd(columns, full_matrices=False)
    if s.size == 0 or s[0] == 0.0:
        return np.zeros((columns.shape[0], 0))
    return u[:, s > _RANK_TOL * max(1.0, s[0])]


def _canonical(q: np.ndarray) -> np.ndarray:
    """A basis of span(q) that does not depend on which basis q is.

    An SVD returns an arbitrary rotation of a degenerate subspace, and which
    one depends on the LAPACK build.  The projector q·qᵀ does not, so its
    columns, taken in the natural order (atom 1 along a, atom 1 along b, …)
    and Gram–Schmidted until the rank is reached, give the same vectors on
    every platform: the trial-vector rule of :func:`.modes.basis_vectors`.
    """
    rank = q.shape[1]
    proj = q @ q.T
    scale = float(np.max(np.abs(proj))) if proj.size else 0.0
    out: list[np.ndarray] = []
    for column in proj.T:
        v = column.copy()
        for w in out:
            v -= w * (w @ v)
        norm = float(np.linalg.norm(v))
        if norm > 1e-6 * max(scale, 1e-300):
            out.append(v / norm)
        if len(out) == rank:
            break
    if len(out) != rank:
        raise RuntimeError("could not draw a canonical basis from a mode subspace; this is a bug")
    return np.array(out).T


#: The groups the two caches below were called with, by :func:`group_key`.
_GROUPS: dict = {}


@functools.lru_cache(maxsize=256)
def _small_irreps_cached(key, k):
    return small_irreps(_GROUPS[key], k)


@functools.lru_cache(maxsize=1024)
def _representation_cached(key, xyz, k):
    return magnetic_representation(_GROUPS[key], np.array(xyz), k, kind="polar")


def _irreps_and_representations(group, k, sites):
    """``small_irreps`` and each site's polar representation at ``k``, memoised.

    Both are pure functions of (group, k, site) and cost most of a basis
    (the factor-system checks); the candidates of one parent at one k ask for
    the same ones once per child, so they are computed once per process.
    """
    key = group_key(group)
    _GROUPS.setdefault(key, group)
    k = tuple(k)
    reps = [_representation_cached(key, tuple(float(v) for v in xyz), k) for xyz in sites]
    return _small_irreps_cached(key, k), reps


def _k_text(k) -> tuple[str, str, str]:
    return tuple(str(c) for c in k)  # type: ignore[return-value]


# --------------------------------------------------------------------------
# the metric and the normalisation
# --------------------------------------------------------------------------

def _stated_parent_metric(parent, *, takes_reference: bool) -> np.ndarray:
    """The parent's stated cell as one reading of it gives it, as a metric.

    :func:`_read_parent_cell` without the record of the move.
    """
    return _read_parent_cell(parent, takes_reference=takes_reference)[0]


def _read_parent_cell(parent, *, takes_reference: bool, why: str | None = None):
    """The parent's stated cell read as its group's: (metric, ``metric.CellReading``).

    One reading of a stated parent cell, the same one
    :func:`~rietx.crystallography.magnetic.isotropy.candidates` gives a
    ``cell=``: :func:`~rietx.crystallography.metric.read_stated_cell`.
    Inside the parameter table's band (``SYMMETRY_LENGTH_RTOL``,
    ``SYMMETRY_ANGLE_TOL_DEG``) a parent named by a symbol has its ties and
    fixed angles imposed, as its table reads it, and a parent stated by an
    operator list has the Reynolds average over its operations imposed; past
    the band it is refused (``REFERENCE_CELL_NOT_PARENT_SYMMETRIC``).  The
    ``"parent"`` reference, ``distortion_candidates`` and ``_from_candidate``
    all read the parent's cell here, so the package has one reading of it.
    ``takes_reference`` says whether the caller has a ``reference=`` argument:
    when it has, the refusal also names ``reference='average'``;
    :func:`~rietx.crystallography.magnetic.isotropy.distortion_candidates` has
    none, so its refusal names only the edit to the cell (#2024, item 2).
    ``why`` replaces the clause saying what the cell is used for.
    """
    from ..metric import read_stated_cell

    average = "reference='average' to take the parent-symmetric part of the child's cell"
    if why is None:
        why = ("the parent's stated cell is the unstrained reference" if takes_reference else
               "distortion_candidates builds each child's cell and its mode basis from the "
               "parent's stated cell")
    cell = [_value(getattr(parent.cell, n)) for n in ("a", "b", "c", "alpha", "beta", "gamma")]
    try:
        return read_stated_cell(_group(parent), cell, where="parent.cell")
    except ValueError as exc:
        fix = f", or pass {average}" if takes_reference else ""
        raise ValueError(f"REFERENCE_CELL_NOT_PARENT_SYMMETRIC: {str(exc).rstrip('.')}; {why}, "
                         f"so state it in its group's setting{fix}") from exc


def _parent_metric(parent, child, big, reference: str) -> np.ndarray:
    if reference not in REFERENCES:
        raise ValueError(f"reference must be one of {REFERENCES}, got {reference!r}")
    if reference == "parent":
        return _stated_parent_metric(parent, takes_reference=True)
    rot, _ = _operations(_group(parent))
    inv = np.linalg.inv(big)
    child_in_parent = inv.T @ _cell_metric(child.cell) @ inv
    return sum(r.T @ child_in_parent @ r for r in rot) / len(rot)


def reference_metric(parent, child, transform, *, reference: str = "parent") -> np.ndarray:
    """G_ref = Pᵀ·G_parent·P, the unstrained metric the modes live in (child frame).

    ``reference="parent"`` (the default) takes the parent phase's stated cell,
    its group's ties imposed as its table imposes them, refused when that
    cell is not invariant under the parent group; ``"average"`` takes the
    Reynolds average ⟨Rᵀ·G·R⟩ of the child's metric over the parent point
    group, at the child's own scale, for a parent with no measured cell.
    Orobengoa et al. (2009) § 2.2, p. 822; module docstring, convention 2.
    """
    big, _ = _transform(transform)
    return big.T @ _parent_metric(parent, child, big, reference) @ big


def normalise_in_cell(fields, metric, *, lattice_points: int = 1) -> np.ndarray:
    """Orthonormalise displacement fields over a primitive cell, in Å.

    ``fields`` is ``(m, N, 3)``: m fields on the N atoms of one conventional
    cell, in fractions of the cell ``metric`` belongs to.  The inner product is
    ⟨u, v⟩ = Σ_n u_nᵀ·G·v_n / ``lattice_points``, which is Perez-Mato et al.
    (2010) eq. (3) over the primitive cell when ``lattice_points`` counts the
    lattice points of the conventional cell (2 for I, 4 for F).  Gram–Schmidt
    in the given order, dependent fields dropped; the span is unchanged.
    """
    fields = np.asarray(fields, dtype=np.float64)
    if fields.ndim != 3 or fields.shape[2] != 3:
        raise ValueError(f"fields must be (m, N, 3), got {fields.shape}")
    if lattice_points < 1:
        raise ValueError(f"lattice_points must be >= 1, got {lattice_points}")
    chol = np.linalg.cholesky(np.asarray(metric, dtype=np.float64))
    flat = np.einsum("mni,ij->mnj", fields, chol).reshape(len(fields), -1)
    flat = flat / math.sqrt(lattice_points)
    kept: list[np.ndarray] = []
    out: list[np.ndarray] = []
    scale = max((float(np.linalg.norm(f)) for f in flat), default=0.0)
    for raw, f in zip(fields, flat):
        g = f.copy()
        coeffs = []
        for q in kept:
            c = float(q @ g)
            g -= c * q
            coeffs.append(c)
        norm = float(np.linalg.norm(g))
        if norm <= _RANK_TOL * max(scale, 1.0):
            continue
        # rebuild the field from the earlier outputs so it stays in fractions
        field = raw.copy()
        for c, prev in zip(coeffs, out):
            field = field - c * prev
        kept.append(g / norm)
        out.append(field / norm)
    return np.array(out).reshape(len(out), fields.shape[1], 3)


# --------------------------------------------------------------------------
# the reference structure in the child cell
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class _Reference:
    child_frac: np.ndarray      # (N, 3) in [0, 1)
    parent_frac: np.ndarray     # (N, 3) = P·child + p
    species: tuple[str, ...]
    site: np.ndarray            # (N,) index of the parent atom it is an image of
    sites: tuple[np.ndarray, ...]  # the parent sites' positions


def _refuse_shared_sites(parent) -> None:
    """Refuse a parent whose atoms share a site: the modes carry no occupancy weight."""
    group = _group(parent)
    sites: list[np.ndarray] = []
    for atom in parent.atoms:
        xyz = np.array([_value(atom.x), _value(atom.y), _value(atom.z)])
        orbit = site_orbit(group, xyz)
        for t, other in enumerate(sites):
            d = np.asarray(orbit.images) - other[None, :]
            if np.any(np.all(np.abs(d - np.rint(d)) < _POSITION_TOL, axis=1)):
                raise ValueError(
                    f"parent atoms {parent.atoms[t].label!r} and {atom.label!r} share one site; "
                    "a mixed-occupancy site is not handled, so give the site one atom (the "
                    "modes carry no occupancy weight)")
        sites.append(orbit.position)


def _reference(parent, big, small) -> _Reference:
    _refuse_shared_sites(parent)
    group = _group(parent)
    inv = np.linalg.inv(big)
    corners = np.array([big @ np.array(c, float) + small
                        for c in itertools.product((0, 1), repeat=3)])
    lo = np.floor(corners.min(axis=0)).astype(int) - 1
    hi = np.ceil(corners.max(axis=0)).astype(int) + 1
    shifts = np.array(list(itertools.product(*(range(a, b + 1) for a, b in zip(lo, hi)))),
                      dtype=np.float64)
    child, parent_pos, species, site, sites = [], [], [], [], []
    n_conv = 0
    for s, atom in enumerate(parent.atoms):
        xyz = np.array([_value(atom.x), _value(atom.y), _value(atom.z)])
        orbit = site_orbit(group, xyz)
        sites.append(orbit.position)
        n_conv += orbit.multiplicity
        for image in orbit.images:
            cands = ((image[None, :] + shifts) - small) @ inv.T
            inside = np.all((cands > -_POSITION_TOL) & (cands < 1 - _POSITION_TOL), axis=1)
            for c in cands[inside]:
                c = _wrap(c)
                child.append(c)
                parent_pos.append(big @ c + small)
                species.append(element_symbol(atom.species))
                site.append(s)
    expected = n_conv * abs(np.linalg.det(big))
    if abs(len(child) - expected) > 1e-6:
        raise ValueError(
            f"the child cell holds {len(child)} parent atoms but should hold {expected:.4g} "
            "(parent atoms per cell x |det P|): the transform does not describe a supercell of "
            "the parent lattice")
    return _Reference(np.array(child), np.array(parent_pos), tuple(species),
                      np.array(site, dtype=np.int64), tuple(sites))


def _permutation(rot, tran, ref: _Reference, inv, small) -> np.ndarray:
    """perm[n'] = n with g⁻¹·r_{n'} ≡ r_n modulo the child lattice."""
    rinv = np.linalg.inv(rot)
    back = (ref.parent_frac - tran[None, :]) @ rinv.T
    child = _wrap((back - small[None, :]) @ inv.T)
    perm = np.empty(len(child), dtype=np.intp)
    for i, c in enumerate(child):
        d = c[None, :] - ref.child_frac
        d -= np.rint(d)
        hit = np.flatnonzero(np.all(np.abs(d) < 1e-5, axis=1))
        if len(hit) != 1:
            raise RuntimeError("a parent operation did not map the reference structure onto "
                               "itself modulo the child lattice; this is a bug")
        perm[i] = hit[0]
    return perm


def _action(rot, perm, chol_t, chol_t_inv) -> np.ndarray:
    """The 3N × 3N matrix of (g·u)_{n'} = R·u_{perm(n')}, in whitened coordinates."""
    n = len(perm)
    block = chol_t @ rot @ chol_t_inv
    out = np.zeros((3 * n, 3 * n))
    for i, j in enumerate(perm):
        out[3 * i:3 * i + 3, 3 * j:3 * j + 3] = block
    return out


# --------------------------------------------------------------------------
# the basis
# --------------------------------------------------------------------------

def _child_operations(child, big, small, parent_group):
    """H's operations restated in the parent frame, checked to lie in G."""
    rot_h, tran_h = _operations(_group(child))
    rot_g, tran_g = _operations(parent_group)
    cen_g = _centrings(rot_g, tran_g)
    inv = np.linalg.inv(big)
    out = []
    for r, t in zip(rot_h, tran_h):
        rp = big @ r @ inv
        if np.max(np.abs(rp - np.rint(rp))) > 1e-6:
            raise ValueError(
                "CHILD_NOT_A_SUBGROUP: a child rotation is not a parent rotation under this "
                f"transform (P r P^-1 = {np.round(rp, 4).tolist()})")
        rp = np.rint(rp).astype(np.int64)
        tp = big @ t + small - rp @ small
        match = [tg for rg, tg in zip(rot_g, tran_g) if np.array_equal(rg, rp)]
        if not any(_is_lattice(tp - tg, cen_g) for tg in match):
            raise ValueError(
                "CHILD_NOT_A_SUBGROUP: a child operation is not an operation of the parent "
                "under this transform; check P, the origin shift p, and the parent's setting")
        out.append((rp, tp))
    return out


def _commensurate_kvectors(group, big, child_centrings) -> list:
    """Every k of the parent that is a reciprocal vector of the child lattice."""
    rot_g, tran_g = _operations(group)
    n_cen = len(_centrings(rot_g, tran_g))
    det = abs(np.linalg.det(big))
    denominators = [Fraction(float(v)).limit_denominator(48).denominator for v in big.ravel()]
    q = math.lcm(*denominators)
    box = max(1, int(round(n_cen * det * q ** 3)))
    inv = np.linalg.inv(big)
    gens = [big[:, i] for i in range(3)] + [big @ c for c in child_centrings]
    found: dict = {}
    limit = 4 * max(1, int(round(det * q ** 3))) * n_cen + 8
    for m in itertools.product(range(min(box, 64)), repeat=3):
        k = np.array(m, float) @ inv
        if any(abs(k @ g - round(k @ g)) > 1e-6 for g in gens):
            continue
        kf = tuple(Fraction(float(v)).limit_denominator(limit) for v in k)
        canon = canonical_kvector(group, kf)
        found.setdefault(canon, None)
    child_points = len(child_centrings)
    expected = det * n_cen / child_points
    if abs(len(found) - expected) > 1e-6:
        raise RuntimeError(
            f"found {len(found)} k-vectors commensurate with the child lattice but the volume "
            f"ratio says {expected:.4g}; this is a bug")
    return sorted(found, key=lambda k: (any(c != 0 for c in k), k))


def _find_star(group, k, stars: list) -> int | None:
    """The index of the star in ``stars`` that holds ``k``, or ``None``."""
    rot_g, _ = _operations(group)
    for i, rep in enumerate(stars):
        for r in rot_g:
            arm = tuple(sum(Fraction(int(r[a][b])) * rep[a] for a in range(3)) for b in range(3))
            if equivalent_kvectors(group, arm, k):
                return i
    return None


def _star_key(group, k, stars: list) -> int:
    found = _find_star(group, k, stars)
    if found is not None:
        return found
    stars.append(k)
    return len(stars) - 1


def _isotropy(field_frac, ref: _Reference, metric) -> tuple[str, int | None, int | None]:
    """spglib's name, space-group number and operation count of the reference displaced by ``field_frac``.

    Name ``"unidentified"`` and both numbers ``None`` when spglib refuses.  The
    operation count alone cannot tell a group from its supergroup, since spglib
    lists only the operations that preserve the input cell.
    """
    import spglib

    lattice = np.linalg.cholesky(metric)
    types = {s: i + 1 for i, s in enumerate(sorted(set(ref.species)))}
    cell = (lattice, _wrap(ref.child_frac + field_frac), [types[s] for s in ref.species])
    try:
        data = spglib.get_symmetry_dataset(cell, symprec=_PROBE_SYMPREC)
    except SPGLIB_REFUSALS:  # the same refusal in spglib's other error mode
        data = None
    if data is None:
        return "unidentified", None, None
    return f"{data.international} ({data.number})", int(data.number), len(data.rotations)


def distortion_basis(parent, child, transform, *, reference: str = "parent") -> ModeBasis:
    """Every symmetry-adapted mode a child of ``parent`` admits, in Å.

    Parameters
    ----------
    parent
        The undistorted phase.
    child
        The distorted phase. Its cell and space group are read, and its atoms are not.
    transform
        The child's cell in the parent's, as ``(P, p)``. The columns of the 3 × 3 matrix
        P are the child's axes and p is its origin, both in fractions of the parent
        cell.
    reference
        The undistorted cell the modes are normalised in. ``"parent"`` takes the cell of
        ``parent``. ``"average"`` takes the child's cell averaged over the parent's
        symmetry.

    Notes
    -----
    The modes are the displacement fields of the parent structure, periodic
    on the child lattice and invariant under the child's group H, split by
    the irreps of the parent group G: for each k of the parent that is a
    reciprocal vector of the child lattice, the polar representation of each
    parent site is projected onto the small irreps (:mod:`.modes`), the arms
    of one star are grouped into one irrep by the parent operations that
    carry one arm to another, the uniform translation is taken out at Γ, and
    the H-invariant part of each irrep's subspace is kept.  Primary and
    secondary irreps are both returned, so the basis is complete: Σ n_modes is
    the child's number of free coordinates, which is asserted.  Each mode is
    normalised over the child's primitive cell in the reference metric
    (Perez-Mato, Orobengoa & Aroyo 2010, eqs. 3–4; module docstring), the
    parent's stated cell by default (convention 2).
    """
    return _distortion_basis(parent, child, transform, reference)[0]


def _distortion_basis(parent, child, transform, reference: str, *, metric=None
                      ) -> tuple[ModeBasis, _Reference]:
    """:func:`distortion_basis`, with the reference structure it was built on.

    ``metric`` is the parent's metric when the caller has already read it
    (``distortion_candidates`` reads the parent's cell once and builds the
    child's cell at the same metric); ``None`` reads it here, by ``reference``.
    """
    big, small = _transform(transform)
    inv = np.linalg.inv(big)
    group = _group(parent)
    g_parent = _parent_metric(parent, child, big, reference) if metric is None else metric
    g_ref = big.T @ g_parent @ big
    ref = _reference(parent, big, small)
    n_atoms = len(ref.species)
    chol_t = np.linalg.cholesky(g_parent).T  # whitening: |chol_t·u|² = uᵀ G u
    chol_t_inv = np.linalg.inv(chol_t)
    whiten = np.kron(np.eye(n_atoms), chol_t)

    h_ops = _child_operations(child, big, small, group)
    child_centrings = [np.linalg.solve(big, t) for r, t in h_ops
                       if np.array_equal(r, np.eye(3, dtype=np.int64))]
    child_centrings = [_wrap(c) for c in child_centrings]
    lattice_points = len(child_centrings)
    if lattice_points < 1:
        raise RuntimeError("the child's group has no identity; this is a bug")

    # the parent's operations, one per rotation, and their actions on the child cell
    rot_g, tran_g = _operations(group)
    cen_g = _centrings(rot_g, tran_g)
    coset: dict = {}
    for r, t in zip(rot_g, tran_g):
        coset.setdefault(r.tobytes(), (r, t))
    g_ops = list(coset.values())
    g_actions = [_action(r.astype(float), _permutation(r, t, ref, inv, small), chol_t, chol_t_inv)
                 for r, t in g_ops]
    h_actions = [_action(r.astype(float), _permutation(r, t, ref, inv, small), chol_t, chol_t_inv)
                 for r, t in h_ops]
    fix_h = sum(h_actions) / len(h_actions)

    # one real subspace per (k, small irrep), from every parent site
    items: list[tuple[int, tuple, str, np.ndarray]] = []
    stars: list = []
    for k in _commensurate_kvectors(group, big, child_centrings):
        # a complex irrep is the real span of the k and -k fields: when no parent
        # operation takes k to -k the two are separate stars, and the first already
        # spans both, so the second would be counted twice.  The skip is per star:
        # a -k that is an arm of k's own star is kept, since the arms of one star
        # are merged below
        minus_k = tuple(-c for c in k)
        if (_find_star(group, k, stars) is None
                and _find_star(group, minus_k, stars) is not None):
            continue
        star = _star_key(group, k, stars)
        kk = np.array([float(c) for c in k])
        fields: dict[str, list[np.ndarray]] = {}
        irreps, reps = _irreps_and_representations(group, k, ref.sites)
        for s, rep in enumerate(reps):
            orbit = rep.positions
            members = np.flatnonzero(ref.site == s)
            where = []
            for n in members:
                for j, q in enumerate(orbit):
                    if _is_lattice(ref.parent_frac[n] - q, cen_g):
                        where.append((n, j, ref.parent_frac[n] - q))
                        break
                else:
                    raise RuntimeError("a reference atom is not an image of its own orbit")
            for ir in irreps:
                bv = basis_vectors(rep, ir)
                if bv.multiplicity == 0:
                    continue
                for vec in bv.vectors.reshape(-1, rep.n_atoms, 3):
                    field = np.zeros((n_atoms, 3), dtype=np.complex128)
                    for n, j, t in where:
                        field[n] = vec[j] * np.exp(2j * np.pi * float(kk @ t))
                    flat = whiten @ field.reshape(-1)
                    fields.setdefault(ir.label, []).extend((flat.real, flat.imag))
        for label, cols in fields.items():
            q = _orth(np.array(cols).T)
            if q.shape[1]:
                items.append((star, k, label, q))

    # group the arms of one star into one irrep of G
    parent_of = list(range(len(items)))

    def root(i: int) -> int:
        while parent_of[i] != i:
            parent_of[i] = parent_of[parent_of[i]]
            i = parent_of[i]
        return i

    for i, j in itertools.combinations(range(len(items)), 2):
        if items[i][0] != items[j][0] or root(i) == root(j):
            continue
        ki, kj = items[i][1], items[j][1]
        minus = tuple(-c for c in kj)
        for (r, _), act in zip(g_ops, g_actions):
            rinv = np.rint(np.linalg.inv(r)).astype(np.int64)
            image = tuple(sum(Fraction(int(rinv[a][b])) * ki[a] for a in range(3))
                          for b in range(3))
            if not (equivalent_kvectors(group, image, kj)
                    or equivalent_kvectors(group, image, minus)):
                continue
            overlap = np.linalg.norm(items[j][3].T @ act @ items[i][3]) ** 2
            if overlap > 0.5 * min(items[i][3].shape[1], items[j][3].shape[1]):
                parent_of[root(j)] = root(i)
                break

    groups: dict[int, list[int]] = {}
    for i in range(len(items)):
        groups.setdefault(root(i), []).append(i)

    translation = _orth(np.array([whiten @ np.tile(e, n_atoms) for e in np.eye(3)]).T)
    spaces = []
    for members in groups.values():
        q = _orth(np.hstack([items[i][3] for i in members]))
        star_k = items[members[0]][1]
        if all(c == 0 for c in star_k):
            q = _orth(q - translation @ (translation.T @ q))
        if q.shape[1]:
            spaces.append((members, q))

    total_dim = sum(q.shape[1] for _, q in spaces)
    expected = 3 * n_atoms // lattice_points - 3
    if total_dim != expected:
        raise RuntimeError(
            f"the irrep subspaces span {total_dim} dimensions but the fields periodic on the "
            f"child lattice, less the translations, span {expected}; this is a bug")

    probes = []
    for members, q in spaces:
        modes = _orth(fix_h @ q)
        if not modes.shape[1]:
            continue
        modes = _canonical(modes)
        first = items[members[0]]
        arms = tuple(dict.fromkeys(_k_text(items[i][1]) for i in members))
        fields_frac = np.array([(chol_t_inv @ m.reshape(n_atoms, 3).T).T
                                for m in modes.T])  # parent fractions
        fields_child = np.einsum("ij,mnj->mni", inv, fields_frac)
        vectors = normalise_in_cell(fields_child, g_ref, lattice_points=lattice_points)
        generic = np.tensordot(_PROBE_AMPLITUDE * (1.0 + 0.618 * np.arange(len(vectors))),
                               vectors, axes=1)
        probes.append((first, arms, vectors, generic))

    # the child's own group, read the way each component's is: a generic field invariant
    # under H has exactly H for its group
    _, child_number, n_child_ops = _isotropy(sum(p[3] for p in probes), ref, g_ref)
    components = []
    for first, arms, vectors, generic in probes:
        name, number, n_ops = _isotropy(generic, ref, g_ref)
        # the operation count alone passes a supergroup whose extra operations do not
        # preserve the child's cell, so the group itself is compared (#1002)
        primary = (None if n_ops is None or child_number is None
                   else n_ops == n_child_ops and number == child_number)
        components.append(IrrepModes(
            k=_k_text(first[1]), arms=arms, irrep=first[2], isotropy_group=name,
            primary=primary, vectors=vectors))

    n_modes = sum(c.n_modes for c in components)
    fixed_translations = _orth(fix_h @ translation).shape[1]
    free = _orth(fix_h).shape[1] - fixed_translations
    if n_modes != free:
        raise RuntimeError(
            f"the modes number {n_modes} but the child has {free} free coordinates; "
            "the basis is incomplete, which is a bug")

    return ModeBasis(
        components=tuple(components),
        positions=ref.child_frac,
        species=ref.species,
        transform=(big, small),
        metric=g_ref,
        lattice_points=lattice_points,
        child_group=str(child.space_group),
        parent_atoms=ref.site,
    ), ref


# --------------------------------------------------------------------------
# the decomposition of a given child
# --------------------------------------------------------------------------

def mode_amplitudes(parent, child, transform, *, reference: str = "parent",
                    tolerance: float = 1.5) -> ModeDecomposition:
    """Decompose a child structure into ``A_τ`` per (k, irrep, direction), in Å.

    Parameters
    ----------
    parent
        The undistorted phase.
    child
        The distorted phase, in its own cell and space group.
    transform
        The child's cell in the parent's, as ``(P, p)``. The columns of the 3 × 3 matrix
        P are the child's axes and p is its origin, both in fractions of the parent
        cell.
    reference
        The undistorted cell the amplitudes are measured in. ``"parent"`` takes the cell
        of ``parent``. ``"average"`` takes the child's cell averaged over the parent's
        symmetry, for a parent whose cell nobody measured.
    tolerance
        The furthest a child atom may lie from the parent atom it is paired with, in Å.

    Notes
    -----
    The child's atoms are paired one to one with the parent's images in the
    child cell (same element, nearest in the reference metric, at most
    ``tolerance`` Å apart), the mean displacement is removed (the polar
    origin of Perez-Mato et al. 2010 p. 561), and the field is projected on
    :func:`distortion_basis`'s modes.  A_τ is the norm of each projection
    over the child's primitive cell (eqs. 5–7), so Σ A_τ² equals the field's
    own squared norm and no A_τ depends on the basis inside its irrep.  A
    field the child's own modes do not reach is refused
    (``CHILD_FIELD_UNREACHED``), as :func:`displacive_statement` refuses it:
    the pairing broke the child's stated group.  How near the pairing came to another choice is
    :attr:`ModeDecomposition.pairing_margin`.

    The reference is the parent's stated cell by default, AMPLIMODES's
    (convention 2).  Its likeliest misuse is a parent typed at a round edge:
    every A_τ is then rescaled by the strain between that edge and the
    child's, which ``reference_strain`` prints per parent axis (−0.21 for a
    5.0 Å parent of LaMnO₃, whose amplitudes all come out ×1.27).
    """
    basis = distortion_basis(parent, child, transform, reference=reference)
    positions, species, *_ = _child_images(child)
    disp, _, margin = _pair(positions, species, basis, tolerance)

    shift = disp.mean(axis=0)
    disp = disp - shift[None, :]
    lp = basis.lattice_points

    def inner(u, v) -> float:
        return float(np.einsum("ni,ij,nj->", u, basis.metric, v)) / lp

    rows_out = []
    reached = np.zeros_like(disp)
    for comp in basis.components:
        amps = np.array([inner(v, disp) for v in comp.vectors])
        reached += np.tensordot(amps, comp.vectors, axes=1)
        rows_out.append(ModeAmplitude(
            k=comp.k, irrep=comp.irrep, isotropy_group=comp.isotropy_group,
            primary=comp.primary, n_modes=comp.n_modes,
            amplitude=float(np.linalg.norm(amps)),
            mode_amplitudes=tuple(float(a) for a in amps)))
    total = math.sqrt(max(inner(disp, disp), 0.0))
    left = disp - reached
    residual = math.sqrt(max(inner(left, left), 0.0))
    _refuse_unreached(residual, margin)
    big, _ = _transform(transform)
    return ModeDecomposition(
        rows=tuple(rows_out), total=total, residual=residual,
        translation=tuple(float(v) for v in shift), displacements=disp, basis=basis,
        pairing_margin=margin,
        reference_strain=_strain(_parent_metric(parent, child, big, "average"),
                                 _parent_metric(parent, child, big, reference)))


def _strain(g_cell, g_ref) -> tuple[float, float, float]:
    """ε_i = √(G_cell,ii/G_ref,ii) − 1 per parent axis, both metrics in the parent's frame."""
    return tuple(math.sqrt(float(g_cell[i, i]) / float(g_ref[i, i])) - 1.0
                 for i in range(3))  # type: ignore[return-value]


def reference_strain(phase) -> tuple[float, float, float]:
    """The Γ1 strain per parent axis between a statement's parent cell and its reference.

    ``phase`` carries ``distortion_modes`` (the reference, ``reference_cell``,
    fixed when the record was written) and ``parent_cell`` (the parent's cell,
    refined by a fit), both as :func:`displacive_statement` writes them.
    ε_i = a_i/a_ref,i − 1 for the parent's edges a, b, c, with a_ref the
    reference cell carried back into the parent's frame through the record's
    ``transform``.  Zero where the statement was made with
    ``reference="average"`` and the parent's cell has not moved; otherwise
    every A_τ the record reports is in a metric that much off the parent cell
    the fit measures (for a cubic parent A_τ scales as 1/(1 + ε); module
    docstring, convention 2).  Campbell, Stokes, Tanner & Hatch (2006),
    *J. Appl. Cryst.* **39**, 607, § 4.5, for strain as a Γ-point order
    parameter.  Raises for a phase lacking either record (a parent stated by
    an operator list has no ``parent_cell``).
    """
    from ..magnetic.operators import parse_transform

    record = getattr(phase, "distortion_modes", None)
    if record is None:
        raise ValueError(f"phase {phase.name!r} has no distortion_modes, so no reference")
    if phase.parent_cell is None:
        raise ValueError(
            f"phase {phase.name!r} has no parent_cell (a parent stated by an operator list "
            "keeps the child's own cell), so there is no parent cell to compare the "
            "reference with")
    big = np.asarray(parse_transform(record.transform)[0], dtype=np.float64)
    inv = np.linalg.inv(big)
    g_ref = inv.T @ _cell_metric_from(record.reference_cell) @ inv
    return _strain(_cell_metric(phase.parent_cell.cell), g_ref)


def _count(species) -> str:
    counts: dict[str, int] = {}
    for s in species:
        counts[s] = counts.get(s, 0) + 1
    return ", ".join(f"{n} {s}" for s, n in sorted(counts.items()))


# --------------------------------------------------------------------------
# the statement: a child as its parent plus refinable amplitudes (WP-1419 C3)
# --------------------------------------------------------------------------

#: The norm (Å, in the AMPLIMODES unit) of the seed :func:`displacive_statement`
#: puts on a child that sits exactly at its parent.  The pattern is invariant
#: under every lost parent operation's action on the amplitude vector, so at
#: A = 0 every amplitude outside the identity irrep has an exactly zero
#: gradient (#286, 2026-09-16; Perez-Mato, Orobengoa & Aroyo 2010 § 7), and a
#: fit has to start off it.  The magnitude is ours: small and non-zero, never
#: tuned toward an answer (``moments.SEED_TILT``'s rule for moments), here a
#: largest per-atom move of about 0.005 Å on NaTaO₃.  Measured on two
#: perovskites (synthetic NaTaO₃ P4/mbm and LaMnO₃ Pnma) at 0.003, 0.01 and
#: 0.03 Å; untested beyond them.
DISTORTION_SEED = 0.01


@dataclass(frozen=True)
class HeldVary:
    """One stated ``vary=True`` the statement reset, and what carries it now (WP-1419 C3b, round 4 of #1533).

    ``path`` is the child's row (``phases.0.cell.a``, ``phases.0.atoms.O4.x``)
    whose stored flag was ``True`` and is ``False`` on the returned phase,
    because the row is derived: a cell row from ``Phase.parent_cell``, a
    moved atom's coordinate from the mode amplitudes.  ``carried_by`` names
    what refines that freedom instead, as paths a stage's ``turn_on`` takes:
    ``phases.0.parent_cell.cell.*`` (which ``phases.*.cell.*`` reaches) and
    ``phases.0.parent_cell.strain.*`` (freed only by naming it) for a cell
    row, whichever of them moves that row at the statement's values, and the
    amplitude paths whose vectors move the coordinate for an atom.  Empty
    where nothing moves the row: an angle the child's group fixes at 90 deg,
    a coordinate no mode moves.
    """

    path: str
    carried_by: tuple[str, ...]


@dataclass(frozen=True, eq=False)
class DisplaciveStatement:
    """A child phase stated as its parent plus mode amplitudes (WP-1419).

    ``phase`` is the child with ``Phase.distortion_modes`` set and the
    coordinates of every moved atom written as ``base + Σ A·v``; it refines on
    the amplitudes (``phases.*.distortion_modes.modes.*.amplitude``).  Its cell
    is derived through ``Phase.parent_cell`` (the parent's cell plus held Γ
    strains) unless the parent is stated by an operator list.
    ``basis`` is the :class:`ModeBasis` the modes come from and ``transform``
    the (P, p) it was built with.  ``site_map[j]`` is the index in
    ``parent.atoms`` of the parent atom child atom j is an image of, and
    ``biso_ties`` ties every child Biso to the first child atom of its parent
    site (:func:`parent_site_ties`), as ``(path, source, coefficient,
    constant)`` for ``Refinement.tie``.  ``seed`` maps each amplitude path to
    the value the statement seeded it with, and is empty when the child was
    already distorted (it starts at its own decomposition and is never
    re-seeded).  ``held`` lists every row the caller stated free that the
    statement returns held, each with the paths that now carry it
    (:class:`HeldVary`), and ``diagnostics`` holds one ``CHILD_VARY_RESET``
    info row naming them when ``held`` is not empty (Michael's ruling of
    2026-11-24; WP-1419 C3b, round 4 of #1533).  Paths assume the phase is ``phases.0``.
    """

    phase: object
    basis: ModeBasis
    transform: tuple[np.ndarray, np.ndarray]
    site_map: tuple[int, ...]
    biso_ties: tuple[tuple[str, str, float, float], ...]
    seed: dict[str, float]
    held: tuple[HeldVary, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()


def parent_site_ties(site_map, atoms, *, phase_index: int = 0
                     ) -> tuple[tuple[str, str, float, float], ...]:
    """Tie every child Biso to the Biso of the first child atom of its parent atom.

    ``site_map[j]`` is the parent atom child atom j comes from, ``atoms[j]``.  One
    displacement parameter per parent site is what a child refined against its
    parent can measure: free child Biso alone can manufacture the superstructure
    intensity the model is being tested for (WP-1419 § The problem).
    Written once (Yue, #724, 2026-10-05), for ``solve_magnetic``'s
    ``tie_to_parent`` and for :func:`displacive_statement`.
    """
    first: dict[int, int] = {}
    ties = []
    bases = _atom_paths.bases(phase_index, atoms)
    for i, parent_atom in enumerate(site_map):
        if parent_atom not in first:
            first[parent_atom] = i
            continue
        ties.append((f"{bases[i]}.biso", f"{bases[first[parent_atom]]}.biso", 1.0, 0.0))
    return tuple(ties)


def _format_transform(big, small) -> str:
    """(P, p) as ``transform_BNS_Pp_abc`` text: the child's axes, then its origin."""
    def frac(v: float) -> Fraction:
        f = Fraction(float(v)).limit_denominator(96)
        if abs(float(f) - float(v)) > 1e-9:
            raise ValueError(f"transform entry {v!r} is not a simple rational")
        return f

    def term(f: Fraction, letter: str | None) -> str:
        mag = abs(f)
        if letter is None:
            return f"{mag.numerator}" if mag.denominator == 1 else f"{mag.numerator}/{mag.denominator}"
        head = letter if mag.numerator == 1 else f"{mag.numerator}{letter}"
        return head if mag.denominator == 1 else f"{head}/{mag.denominator}"

    def component(coeff, const) -> str:
        out = ""
        for f, letter in zip(coeff, "abc"):
            if f == 0:
                continue
            out += ("-" if f < 0 else ("+" if out else "")) + term(f, letter)
        if const != 0 or not out:
            out += ("-" if const < 0 else ("+" if out else "")) + term(const, None)
        return out

    cols = [component([frac(big[i][j]) for i in range(3)], Fraction(0)) for j in range(3)]
    offs = [component([Fraction(0)] * 3, frac(v)) for v in small]
    return f"{','.join(cols)};{','.join(offs)}"


def _cell_of(metric: np.ndarray) -> tuple[float, ...]:
    """(a, b, c, α, β, γ) of a metric tensor, Å and degrees."""
    a, b, c = (math.sqrt(float(metric[i, i])) for i in range(3))
    angle = [math.degrees(math.acos(max(-1.0, min(1.0, float(metric[i, j]) / (x * y)))))
             for (i, j), (x, y) in (((1, 2), (b, c)), ((0, 2), (a, c)), ((0, 1), (a, b)))]
    return (a, b, c, *angle)


def _child_images(child):
    """Every atom of the child cell, with the index of the listed atom it images.

    Also the image that *is* each listed atom (the one nearest its stored
    position, modulo the lattice), so the representative's displacement can be
    read off the paired field.
    """
    group = _group(child)
    pos, species, owner, rep = [], [], [], []
    for j, atom in enumerate(child.atoms):
        xyz = np.array([_value(atom.x), _value(atom.y), _value(atom.z)])
        images = [_wrap(np.asarray(im, dtype=np.float64))
                  for im in site_orbit(group, xyz).images]
        d = np.array(images) - xyz[None, :]
        d -= np.rint(d)
        rep.append(len(pos) + int(np.argmin(np.abs(d).max(axis=1))))
        for im in images:
            pos.append(im)
            species.append(element_symbol(atom.species))
            owner.append(j)
    return np.array(pos), tuple(species), np.array(owner), rep


def _pair(positions, species, basis: ModeBasis, tolerance: float
          ) -> tuple[np.ndarray, np.ndarray, float]:
    """Pair the child's atoms with the parent's images: (raw field, partner, margin).

    ``partner[i]`` is the reference atom child atom i is paired with and
    ``field[n]`` the displacement of reference atom n to its partner's nearest
    image in the reference metric (``_nearest_image``), child fractions; same
    element, the least total distance, at most ``tolerance`` Å apart.  The
    minimal image in child fractions is not the nearest in Å on a child cell far
    from reduced, so the cost is taken over the nearest image itself.  Where two
    images are equally near nothing in the geometry chooses, and the atom's
    displacement as the coordinates state it is kept, less its nearest integers.
    That can be longer than the tied images, and ``margin`` is then negative.
    ``margin``
    is :attr:`ModeDecomposition.pairing_margin`:
    the nearest other image is searched over every child cell that can hold one
    within the 27-cell window's own nearest distance R (``_nearest_other``), so
    a skewed child cell gives the geometry's margin.
    """
    from scipy.optimize import linear_sum_assignment

    ref_pos, ref_species = basis.positions, basis.species
    if len(positions) != len(ref_pos) or sorted(species) != sorted(ref_species):
        raise ValueError(
            f"CHILD_ATOMS_UNPAIRED: the child cell holds {len(positions)} atoms "
            f"({_count(species)}) and the parent's image of it {len(ref_pos)} "
            f"({_count(ref_species)}); a mode decomposition needs the same atoms, one to one")
    chol = np.linalg.cholesky(basis.metric)
    disp = np.zeros_like(ref_pos)
    partner = np.empty(len(positions), dtype=np.int64)
    margin = math.inf
    for element in sorted(set(ref_species)):
        rows = [i for i, s in enumerate(ref_species) if s == element]
        cols = [i for i, s in enumerate(species) if s == element]
        delta, cost = _nearest_image(positions[cols][None, :, :] - ref_pos[rows][:, None, :],
                                     chol)
        r_idx, c_idx = linear_sum_assignment(cost)
        field, length = delta[r_idx, c_idx], cost[r_idx, c_idx]
        for i, others in enumerate(_images_as_near(field, length, chol)):
            if others:
                stated = positions[cols[c_idx[i]]] - ref_pos[rows[r_idx[i]]]
                field[i] = stated - np.rint(stated)
                length[i] = float(np.linalg.norm(field[i] @ chol))
        worst = float(length.max())
        if worst > tolerance:
            raise ValueError(
                f"CHILD_ATOMS_UNPAIRED: a {element} atom of the child sits {worst:.3f} A from "
                f"the nearest free parent image, beyond tolerance={tolerance} A; check the "
                "transform and the origin shift")
        for i, (r, c) in enumerate(zip(r_idx, c_idx)):
            disp[rows[r]] = field[i]
            partner[cols[c]] = rows[r]
        nearest_other = _nearest_other(delta, chol, r_idx, c_idx)[c_idx]
        margin = min(margin, float((nearest_other - length).min()))
    return disp, partner, margin


def _short_basis(metric) -> np.ndarray:
    """An integer unimodular M whose rows are a pairwise-reduced basis of the same lattice.

    Gauss's step bᵢ ← bᵢ − q·bⱼ, q = rint(Gᵢⱼ/Gⱼⱼ), is taken while some |Gᵢⱼ| > Gⱼⱼ/2 and it
    shortens bᵢ; each step shortens a lattice vector, so it stops.  The image searches below
    are exact in any basis, and this one only keeps their window small: on a cell 0.03 Å high
    along one axis the child basis needed thousands of cells.  M is the identity on a cell
    that is already pairwise reduced, so the search there is the child basis's own.
    """
    metric = np.asarray(metric, dtype=np.float64)
    m = np.eye(3, dtype=np.int64)
    g = metric.copy()
    changed = True
    while changed:
        changed = False
        for i, j in itertools.permutations(range(3), 2):
            if abs(g[i, j]) <= 0.5 * g[j, j]:
                continue
            trial = m.copy()
            trial[i] -= int(np.rint(g[i, j] / g[j, j])) * m[j]
            g_trial = trial @ metric @ trial.T
            if g_trial[i, i] < g[i, i]:
                m, g, changed = trial, g_trial, True
    return m


def _in_short_basis(delta, chol):
    """``delta`` and ``chol`` restated on :func:`_short_basis`'s basis, and M (None if unchanged).

    With the rows L′ = M·L, the image δ·L is δ′·L′ for δ′ = δ·M⁻¹, and an image δ′ + n′ found
    there is δ + n′·M in the child basis, n′·M an integer vector.
    """
    metric = chol @ chol.T
    m = _short_basis(metric)
    if np.array_equal(m, np.eye(3, dtype=np.int64)):
        return delta, chol, None
    m_inv = np.rint(np.linalg.inv(m))
    return delta @ m_inv, np.linalg.cholesky(m @ metric @ m.T), m.astype(np.float64)


def _nearest_image(delta, chol) -> tuple[np.ndarray, np.ndarray]:
    """Each displacement's image nearest in the reference metric: (δ + n, its length in Å).

    ``delta`` (…, 3) is in child fractions and ``chol`` the Cholesky factor of the
    reference metric G = L·Lᵀ.  The minimal image in fractions, δ − rint(δ), is always the
    nearest only where the axes are orthogonal.  A reduced hexagonal or monoclinic cell can hold
    a nearer one for an atom well off its site, and on a skewed cell it can lie far out (on a
    (2a, 7a + b, c) child of a 4 Å cube, an atom 1.2 Å from its site reads 8.089 Å).  The 27
    cells round the minimal image give each displacement a bound, and R, the largest, bounds
    them all.  Every image within R has |nᵢ + δᵢ| ≤ R·|aᵢ*| along child axis i (aᵢ* the
    reciprocal vector, |aᵢ*|² = (G⁻¹)ᵢᵢ), so the integer |nᵢ| ≤ ⌊R·|aᵢ*| + |δᵢ|⌋, and a second
    pass over those cells, keeping a running minimum, finds every nearest image.  The search
    runs on :func:`_short_basis`'s basis, where the bound is small; on a reduced cell that is the
    child basis and the bound usually 1, the 27 cells already run.  Of two images equally near,
    round-off decides which is returned; :func:`_images_as_near` lists the others, for a caller
    whose answer depends on which.
    """
    delta, chol, m = _in_short_basis(np.asarray(delta, dtype=np.float64), chol)
    base = delta - np.rint(delta)
    best = base.copy()
    dist = np.linalg.norm(base @ chol, axis=-1)
    if dist.size == 0:
        return (best if m is None else best @ m), dist
    inv_len = np.sqrt(np.diag(np.linalg.inv(chol @ chol.T)))
    frac = np.abs(base).reshape(-1, 3).max(axis=0)
    reach = (1,) * 3
    seen = {(0, 0, 0)}
    for _ in range(2):
        for n in itertools.product(*(range(-k, k + 1) for k in reach)):
            if n in seen:
                continue
            seen.add(n)
            trial = base + np.array(n, dtype=np.float64)
            d = np.linalg.norm(trial @ chol, axis=-1)
            closer = d < dist
            if closer.any():
                best[closer] = trial[closer]
                dist = np.where(closer, d, dist)
        radius = float(dist.max())
        reach = tuple(int(math.floor(radius * x + f)) for x, f in zip(inv_len, frac))
    return (best if m is None else best @ m), dist


def _images_as_near(nearest, dist, chol) -> list[list[tuple[int, int, int]]]:
    """Per displacement, every lattice vector n ≠ 0 whose image δ + n is as near as δ.

    ``nearest`` (N, 3) and ``dist`` are :func:`_nearest_image`'s answer, and "as near" is within
    ``_RESIDUAL_TOL`` Å.  The window is that function's own bound, |nᵢ + δᵢ| ≤ R·|aᵢ*|, on
    :func:`_short_basis`'s basis, so it is exact on a skewed cell too, where a tied image can lie
    many child cells out.
    """
    delta, chol, m = _in_short_basis(np.asarray(nearest, dtype=np.float64), chol)
    out: list[list[tuple[int, int, int]]] = [[] for _ in range(len(delta))]
    if not out:
        return out
    inv_len = np.sqrt(np.diag(np.linalg.inv(chol @ chol.T)))
    radius = float(np.max(dist)) + _RESIDUAL_TOL
    reach = (int(math.floor(radius * x + f)) for x, f in zip(inv_len, np.abs(delta).max(axis=0)))
    for n in itertools.product(*(range(-k, k + 1) for k in reach)):
        if not any(n):
            continue
        step = np.array(n, dtype=np.float64)
        near = np.linalg.norm((delta + step) @ chol, axis=-1) <= dist + _RESIDUAL_TOL
        if near.any():
            image = tuple(int(v) for v in np.rint(step if m is None else step @ m))
            for i in np.flatnonzero(near):
                out[i].append(image)
    return out


def _nearest_other(delta, chol, r_idx, c_idx) -> np.ndarray:
    """Per child atom, the distance (Å) to its nearest reference image other than its partner's.

    ``delta[r, c]`` is the displacement (child fractions) of reference atom r from child atom
    c, at its nearest image (``_nearest_image``), and ``(r_idx, c_idx)`` the pairing.  The 27
    cells round it give a bound R, which is exact on a reduced cell only: on a skewed one the
    nearest image can lie further out.  Every image within R has |nᵢ + δᵢ| ≤ R·|aᵢ*| along child
    axis i (aᵢ* the reciprocal vector, |aᵢ*|² = (G⁻¹)ᵢᵢ), so the second pass runs the cells with
    |nᵢ| ≤ ⌊R·|aᵢ*| + |δᵢ|⌋, |δᵢ| at its largest over the atoms, keeping a running minimum so
    memory stays rows × columns.  R is the largest bound over the atoms, which is safe for each
    of them.  The search runs on :func:`_short_basis`'s basis, which moves no image: the
    partner's is still the zero shift.
    """
    delta, chol, _ = _in_short_basis(delta, chol)
    inv_len = np.sqrt(np.diag(np.linalg.inv(chol @ chol.T)))
    frac = np.abs(delta).reshape(-1, 3).max(axis=0)
    reach = (1,) * 3
    nearest = np.full(delta.shape[1], math.inf)
    seen: set[tuple[int, int, int]] = set()
    for _ in range(2):
        for n in itertools.product(*(range(-k, k + 1) for k in reach)):
            if n in seen:
                continue
            seen.add(n)
            d = np.linalg.norm((delta + np.array(n, dtype=np.float64)) @ chol, axis=2)
            if n == (0, 0, 0):
                d[r_idx, c_idx] = math.inf
            nearest = np.minimum(nearest, d.min(axis=0))
        radius = float(nearest.max())
        reach = tuple(int(math.floor(radius * x + f)) for x, f in zip(inv_len, frac))
    return nearest


def _refuse_unreached(residual: float, margin: float) -> None:
    """Refuse a paired field the child's own modes do not reach (above round-off).

    A tie (``margin`` zero to round-off, or negative) is named: the image taken can break a
    symmetry the child has.
    """
    if residual > _RESIDUAL_TOL:
        why = "its atoms do not have the symmetry its group states"
        if margin <= _RESIDUAL_TOL:
            why = ("a child atom is equally near two parent images, and the one taken may have "
                   "broken the symmetry its group states; if not, its atoms do not have it")
        raise ValueError(
            "CHILD_FIELD_UNREACHED: the child's displacement field is not reached by its own "
            f"modes (residual {residual:.3g} A): {why}")


def _whitener(basis: ModeBasis) -> np.ndarray:
    """Lᵀ/√lattice_points with L·Lᵀ = G_ref: |Lᵀ·u|² / lp is the AMPLIMODES norm."""
    return np.linalg.cholesky(basis.metric).T / math.sqrt(basis.lattice_points)


def _site_modes(comp: IrrepModes, ref: _Reference, labels, whiten) -> list[tuple[str, np.ndarray]]:
    """One irrep's modes re-based so that each moves one parent orbit.

    The parent's orbits are G-invariant, so each irrep's H-invariant subspace
    splits into its intersections with the fields on one orbit (the per-orbit
    modes AMPLIMODES tabulates, Orobengoa et al. 2009 § 2.3, *J. Appl. Cryst.* **42**, 820).  The split is
    orthogonal, so the modes stay orthonormal in the AMPLIMODES unit.  Where
    the global translation was removed at Γ, part of a polar irrep couples
    several orbits and cannot be split; that part keeps one basis, labelled
    with every orbit it moves.  Each piece takes :func:`_canonical`'s basis,
    so the result does not depend on the LAPACK build.
    """
    inv_w = np.linalg.inv(whiten)
    n_atoms = len(ref.species)
    q = np.array([(v @ whiten.T).reshape(-1) for v in comp.vectors]).T  # (3N, m)
    taken = np.zeros((q.shape[0], q.shape[0]))
    out: list[tuple[str, np.ndarray]] = []

    def unwhiten(cols: np.ndarray) -> list[np.ndarray]:
        # a component the symmetry zeroes comes back at 1e-17, and a true zero
        # is what tells the table a coordinate is not moved (held, as a fixed
        # special position's is), so round-off is taken to it
        out = []
        for c in cols.T:
            v = c.reshape(n_atoms, 3) @ inv_w.T
            v[np.abs(v) < _RANK_TOL * float(np.abs(v).max())] = 0.0
            out.append(v)
        return out

    for s, label in enumerate(labels):
        rows = np.repeat(ref.site == s, 3)
        if not rows.any():
            continue
        outside = q[~rows]
        if outside.size:
            _, sv, vt = np.linalg.svd(outside, full_matrices=True)
            rank = int(np.sum(sv > _RANK_TOL * max(1.0, sv[0] if sv.size else 0.0)))
            null = vt[rank:].T
        else:
            null = np.eye(q.shape[1])
        if null.shape[1] == 0:
            continue
        piece = _canonical(_orth(q @ null))
        taken += piece @ piece.T
        out.extend((label, v) for v in unwhiten(piece))
    rest = q @ q.T - taken
    left = _orth(rest)
    if left.shape[1]:
        piece = _canonical(left)
        moved = sorted({int(ref.site[n]) for n in range(n_atoms)
                        if np.abs(piece.reshape(n_atoms, 3, -1)[n]).max() > _RANK_TOL})
        label = "+".join(labels[s] for s in moved)
        out.extend((label, v) for v in unwhiten(piece))
    if len(out) != comp.n_modes:
        raise RuntimeError("the per-orbit split lost or gained a mode; this is a bug")
    return out


def _lost_translations(big, centrings) -> list[np.ndarray]:
    """The integer vectors modulo the child lattice, one per class.

    The translations the child's cell hides: the parent group acts on a field
    over the child cell only with them included, so the symmetry-adapted modes
    are those of the whole parent group (Perez-Mato, Orobengoa & Aroyo 2010,
    *Acta Cryst.* A**66**, 558, eqs. 3–4; Orobengoa et al. 2009, *J. Appl.
    Cryst.* **42**, 820, § 2.2).  The callers add them to every parent
    operation, and gemmi's operation list already carries the parent's
    ``centrings`` (:func:`_centrings`), so together they reach every parent
    lattice point modulo the child lattice: the shape
    ``magnetic.supercell.lattice_cosets`` takes for the same job.

    **Two counts are checked.**  The classes number h = |det P| × the order of
    P's columns modulo ℤ³: |det P| where P is integral, more where a centred
    parent's child cell is smaller than its conventional cell (Fm-3m → P2₁/n,
    |det P| = ½, h = 1, #2026).  With the centrings they cover |det P| × (lattice
    points per conventional parent cell) parent lattice points, the centring
    vectors being coset representatives of the parent lattice relative to the
    integer one (Souvignier 2016, *International Tables for Crystallography*
    Vol. A, 6th ed., ch. 1.3, pp. 24–25).  The cell's integer box is walked
    first, so an integral P's list and its order are what they were; a class
    the box misses is reached by a breadth-first walk over steps ±eᵢ, which
    visits each class of the finite group ℤ³ modulo the child lattice once.  Both
    walks close only on a rational P, so a P further than 1e-9 from a fraction with
    denominator up to 96 is refused with a ``ValueError`` before either runs.
    """
    # Both walks below close only on a rational P: for entries that are decimal
    # approximations of thirds they never do (period up to 10**6).  Refuse such a
    # P at once, as `_format_transform` refuses a transform entry that is not a
    # simple rational (same denominator bound, same 1e-9).
    rational = np.array([[float(Fraction(float(v)).limit_denominator(96)) for v in row]
                         for row in np.asarray(big, dtype=float)])
    if float(np.abs(rational - big).max()) > 1e-9:
        raise ValueError(
            "the child cell's transform P is not a simple rational matrix (an entry "
            "differs from every fraction with denominator up to 96 by more than 1e-9): "
            f"{np.asarray(big).tolist()!r}.  The parent lattice vectors it hides cannot be "
            "counted from it.  Write each entry as an exact fraction, such as 2/3 for 0.666667.")
    inv = np.linalg.inv(big)

    def key(v) -> tuple:
        return tuple(np.round(_wrap(inv @ v), 6))

    corners = np.array([big @ np.array(c, float) for c in itertools.product((0, 1), repeat=3)])
    lo = np.floor(corners.min(axis=0)).astype(int)
    hi = np.ceil(corners.max(axis=0)).astype(int)
    seen: dict[tuple, np.ndarray] = {}
    for t in itertools.product(*(range(a, b + 1) for a, b in zip(lo, hi))):
        seen.setdefault(key(np.array(t, float)), np.array(t, float))
    steps = np.vstack([np.eye(3), -np.eye(3)])
    frontier = list(seen.values())
    while frontier:
        found = []
        for v in frontier:
            for w in v[None, :] + steps:
                if key(w) not in seen:
                    seen[key(w)] = w
                    found.append(w)
        frontier = found

    # the order of P's columns modulo Z^3: the group they generate in (R/Z)^3
    columns = [_wrap(big[:, i].copy()) for i in range(3)]
    reached = {tuple(np.round(np.zeros(3), 6)): np.zeros(3)}
    frontier = [np.zeros(3)]
    while frontier:
        found = []
        for v in frontier:
            for c in columns:
                w = _wrap(v + c)
                if tuple(np.round(w, 6)) not in reached:
                    reached[tuple(np.round(w, 6))] = w
                    found.append(w)
        frontier = found
    det = abs(np.linalg.det(big))
    points = {key(t + np.asarray(c, float)) for t in seen.values() for c in centrings}
    if (abs(len(seen) - det * len(reached)) > 1e-6
            or abs(len(points) - det * len(centrings)) > 1e-6):
        raise RuntimeError("the parent lattice vectors in the child cell miscount; this is a bug")
    return list(seen.values())


def _parent_actions(parent, ref: _Reference, big, small) -> list[tuple[np.ndarray, np.ndarray]]:
    """The parent group's actions on a field over the child cell, as (child-frame R, permutation).

    (g·u)_{n'} = R·u_{perm(n')}: the whole parent group, its lost translations
    included, acting on a field over the child cell, the action whose
    invariant subspaces are the modes (Perez-Mato, Orobengoa & Aroyo 2010,
    *Acta Cryst.* A**66**, 558, eqs. 3–4).

    A mode field is periodic on the child lattice, so g·u depends on
    g = {R|t} only through its coset {R|t + RΔ}, Δ in the child lattice:
    ``_permutation`` is the same on every operation of one coset, and can
    differ between {R|t} and {R|t + Δ} when R does not keep the child lattice.
    The set is every listed parent operation (centrings included) combined
    with each integer vector modulo the child lattice, one action per distinct
    (rotation, permutation).  On Fm-3m → P2₁/n that is one action per coset,
    96 = |G| × |det P| (192 listed operations × ½), all distinct, although 32
    of the 48 rotations move the child lattice.  The integer vectors are
    distinct modulo the child lattice but not always modulo its image under R,
    so where a rotation moves the child lattice some cosets can go unreached,
    under a primitive or a centred parent (P = diag(2, 1, 1): 64 of 96 for
    Pm-3m, 128 of 192 for Im-3m).

    Two results read the set.  The ``parent_invariant`` flag does not need the
    unreached cosets: the set holds every parent lattice translation and at
    least one operation per rotation, and a field that every translation fixes
    is periodic on the parent lattice, so one operation decides each rotation.
    The rotations that move the child lattice are needed: without them the
    S6 k = 0 field of Fm-3m → P2₁/n is flagged ``parent_invariant``.  The
    seed's stabiliser order against |H| is counted on the operations that keep
    the child lattice alone (:func:`_keeps_lattice`): the actions are compared
    at the child cell's atoms only, so one that moves the child lattice can
    seem to fix a field it changes.
    """
    inv = np.linalg.inv(big)
    rot_g, tran_g = _operations(_group(parent))
    lost_all = _lost_translations(big, _centrings(rot_g, tran_g))
    seen: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
    for r, t in zip(rot_g, tran_g):
        rc = inv @ r.astype(float) @ big
        for lost in lost_all:
            perm = _permutation(r, t + lost, ref, inv, small)
            seen.setdefault((r.tobytes(), perm.tobytes()), (rc, perm))
    return list(seen.values())


def _act(action, field: np.ndarray) -> np.ndarray:
    rc, perm = action
    return field[perm] @ rc.T


def _stabiliser_order(field: np.ndarray, actions) -> int:
    """How many of ``actions`` leave ``field`` unchanged, to round-off.

    The order of the field's stabiliser in the parent group's action on the
    child cell, which the seed checks against the child group's order so that
    a seeded field keeps exactly H and no higher symmetry (Perez-Mato,
    Orobengoa & Aroyo 2010, *Acta Cryst.* A**66**, 558).  The fields are
    compared at the child cell's atoms, which decides g·u = u only when g·u
    repeats on the child lattice too: pass actions that keep that lattice
    (:func:`_keeps_lattice`).
    """
    scale = max(float(np.abs(field).max()), 1e-300)
    return sum(1 for a in actions if float(np.abs(_act(a, field) - field).max())
               <= _RANK_TOL * scale)


def _generic_seed(n: int) -> list[np.ndarray]:
    """Directions to try for the seed, generic first: no two coefficients equal.

    Unit vectors; the first coefficient is positive in each (the driving
    mode's sign is a domain choice, Perez-Mato, Orobengoa & Aroyo 2010 § 7,
    *Acta Cryst.* A**66**, 558).
    """
    base = 1.0 + 0.618 * np.arange(n)
    out = []
    for signs in (np.ones(n), np.array([(-1.0) ** (i * (i - 1) // 2) for i in range(n)])):
        c = base * signs
        out.append(c / np.linalg.norm(c))
    return out


def _tied_cell(phase, where: str):
    """``phase``'s cell with its group's own ties and fixed angles imposed (WP-1419).

    The cell is read the way the parameter table reads it, refusals
    included, so the statement refuses what the phase's own table refuses
    (Yue's review of #1533, round 2, item 1).  A fixed angle more than
    ``SYMMETRY_ANGLE_TOL_DEG`` from its value is refused
    (``check_cell_angles``, "refused, not normalised"), and so is a tied edge
    more than ``SYMMETRY_LENGTH_RTOL`` (relative) from its source
    (``check_cell_ties``, WP-2150); within those tolerances the group's value
    is imposed, as the table builds a tied edge from its source and never
    reads its stored value.  ``where`` (``"child.cell"``) names the cell in
    the message.  A phase stated by an operator list has no symbol to take
    the constraints from and keeps its cell as written.  Returns an object
    whose ``a`` … ``gamma`` are floats.
    """
    from types import SimpleNamespace

    from ..symmetry import cell_constraints, check_cell_angles, check_cell_ties

    names = ("a", "b", "c", "alpha", "beta", "gamma")
    values = {n: _value(getattr(phase.cell, n)) for n in names}
    if phase.symmetry_operations is None:
        check_cell_angles(_group(phase), values)
        check_cell_ties(_group(phase), values, prefix=where)
        cons = cell_constraints(_group(phase))
        for name, src in cons.ties.items():
            values[name] = values[src]
        values.update({n: float(v) for n, v in cons.fixed_angles.items()})
    return SimpleNamespace(**values)


def _from_candidate(parent, candidate, reference: str):
    """A ``DistortionCandidate``'s child, (P, p), basis and driving component, checked.

    Read by duck type (``.child``, ``.transform``, ``.basis``, ``.driving``,
    ``.refusal``, ``.candidate``), so this module imports nothing from
    ``magnetic/`` (#418's layering).  A candidate the probe refused has no
    child, and one whose isotropy group failed verification is not a child of
    its direction; both are refused, naming why.  The basis is the
    candidate's own, and it must have been built from this parent: the same
    atoms and the same cell (the parent's metric carried through P is the
    candidate child's, to ``_RANK_TOL``, relative), so a parent whose cell has
    moved since ``distortion_candidates`` ran is refused rather than stated on
    the old one.  That check is also why either ``reference`` is accepted: the
    candidate's child sits at the parent's metric, so its parent-symmetric
    part is the parent's cell and the two references are one metric.
    """
    name = getattr(candidate, "label", repr(candidate))
    refusal = getattr(candidate, "refusal", None)
    if refusal is not None:
        raise ValueError(f"candidate {name} has no child to state: {refusal.message}")
    inner = getattr(candidate, "candidate", None)
    if inner is not None and getattr(inner, "verified", None) is False:
        raise ValueError(
            f"candidate {name} failed verification ({inner.verification_reason}): its "
            "isotropy group is not the stabiliser of its direction, so its child is not "
            "this candidate's to state")
    if reference not in REFERENCES:
        raise ValueError(f"reference must be one of {REFERENCES}, got {reference!r}")
    big, small = _transform(candidate.transform)
    ref = _reference(parent, big, small)
    basis = candidate.basis
    if (len(ref.site) != len(basis.parent_atoms)
            or not np.array_equal(ref.site, basis.parent_atoms)
            or tuple(ref.species) != tuple(basis.species)
            or not np.array_equal(ref.child_frac, basis.positions)):
        raise ValueError(
            f"candidate {name}'s basis was not built from this parent ({parent.name!r}): "
            "its atoms are not this parent's images in the child cell")
    carried = big.T @ _read_parent_cell(
        parent, takes_reference=False,
        why="the candidate's child was built on the parent's stated cell")[0] @ big
    stated = _cell_metric(candidate.child.cell)
    drift = float(np.max(np.abs(carried - stated))) / float(np.max(np.abs(stated)))
    if drift > _RANK_TOL:
        raise ValueError(
            f"candidate {name} was built on another parent cell than {parent.name!r}'s: "
            f"the parent's metric carried through the candidate's transform differs from "
            f"the candidate child's by {drift:.3g} (relative), so the child's cell is not "
            "this parent's; rerun distortion_candidates on this parent")
    driving = candidate.driving
    index = next(i for i, c in enumerate(basis.components) if c is driving)
    return candidate.child, (big, small), basis, ref, index


def _parent_cell_of(parent, child, big, small):
    """The child's cell as its parent's plus Γ strains: (``ParentCell``, child cell, carriers) (WP-1419).

    The parent's cell is the parent-symmetric part of the child's metric
    carried into the parent's basis (the Reynolds average ⟨Rᵀ·G·R⟩ over the
    parent point group, ``reference="average"``'s metric), with the parent
    group's ties and fixed angles imposed; the strains are what is left,
    G′ = Pᵀ·(G_parent + 2·L·E·L)·P (``crystallography.metric``), read off in the
    orthonormal strain basis by ``metric.strain_amplitudes`` and held.  A child
    stated at its parent's metric (a candidate's child, a ``magnetic_supercell``
    child) has every strain at exactly zero; a strained child keeps its own cell, now as strains.  The
    child cell returned is the derived one, which the parameter table then
    reproduces to the bit.  The child's cell is read with its own group's ties
    and fixed angles imposed, as the parameter table reads it: a tied edge
    within ``SYMMETRY_LENGTH_RTOL`` of its source states as the exact tie
    does, and one beyond it is refused, as the child's own table refuses it
    (``_tied_cell``).  Campbell, Stokes, Tanner & Hatch
    (2006), *J. Appl. Cryst.* 39, 607, for the Γ strain as the part of a
    child's metric the parent's group does not fix.  ``None`` for a parent stated by an operator list,
    which ``ParentCell`` cannot name: that child keeps its own cell.
    ``carriers`` maps each of the child's six cell names to the globs that
    move it (``ParentCellBlock.carriers``, the table's own reading): the
    parent's cell, the strains, or neither, as an angle the child's group
    fixes at 90 deg is moved by neither.
    """
    if parent.symmetry_operations is not None:
        return None, None, {}
    from types import SimpleNamespace

    from ...schemas.common import Parameter
    from ...schemas.structure import Cell, ParentCell
    from .. import metric
    from ..symmetry import cell_constraints, get_spacegroup

    names = ("a", "b", "c", "alpha", "beta", "gamma")
    parent_sg = get_spacegroup(parent.space_group)
    cons = cell_constraints(parent_sg)
    # the child's cell as its table reads it: refused where its table refuses
    # it, and its own group's ties and fixed angles imposed within tolerance
    tied = _tied_cell(child, "child.cell")
    values = dict(zip(names, metric.cell_from_metric(
        _parent_metric(parent, SimpleNamespace(cell=tied), big, "average")), strict=True))
    for name, src in cons.ties.items():
        values[name] = values[src]
    values.update({n: float(v) for n, v in cons.fixed_angles.items()})
    exact = [[Fraction(float(v)).limit_denominator(96) for v in row] for row in big]
    basis = metric.strain_basis(
        metric.rotations_of(parent_sg),
        metric.in_parent_basis(exact, metric.rotations_of(_group(child))),
        cons.fixed_angles)
    amps, residual = metric.strain_amplitudes(
        [values[n] for n in names], big, _cell_metric(tied), basis, cons.fixed_angles)
    if residual > _RANK_TOL:
        raise ValueError(
            f"the child's cell, carried into the parent's basis, is not the parent's "
            f"metric plus a strain its group {child.space_group!r} allows (residual "
            f"{residual:.3g}): the cell does not have the symmetry its group states")
    amps[np.abs(amps) < _RANK_TOL] = 0.0
    for n in names:
        bound = getattr(parent.cell, n)
        if not bound.min <= values[n] <= bound.max:
            raise ValueError(
                f"the child's cell gives the parent {n} = {values[n]!r}, outside the "
                f"parent's bounds [{bound.min}, {bound.max}]: widen them or restate the child")
    record = ParentCell(
        space_group=str(parent.space_group), transform=_format_transform(big, small),
        cell=Cell(**{n: Parameter(value=float(values[n]), min=getattr(parent.cell, n).min,
                                  max=getattr(parent.cell, n).max) for n in names}),
        strain=[Parameter(value=float(s)) for s in amps])
    derived = metric.cell_from_metric(metric.child_metric(
        [values[n] for n in names], big, amps, basis))
    cell = child.cell.model_copy(update={
        n: getattr(child.cell, n).model_copy(update={"value": float(v), "vary": False})
        for n, v in zip(names, derived, strict=True)})
    from ...params.parent_cell import ParentCellBlock

    block = ParentCellBlock(
        "phases.0.parent_cell.cell", "phases.0.cell",
        [f"phases.0.parent_cell.strain.{j}" for j in range(len(basis))], big, basis)
    moves = block.carriers(
        np.array([values[n] for n in names] + [float(a) for a in amps], dtype=np.float64),
        ties={names.index(n): names.index(src) for n, src in cons.ties.items()},
        held=[names.index(n) for n in cons.fixed_angles])
    globs = ("phases.0.parent_cell.cell.*", "phases.0.parent_cell.strain.*")
    carriers = {n: tuple(g for g, m in zip(globs, row, strict=True) if m)
                for n, row in zip(names, moves, strict=True)}
    return record, cell, carriers


def displacive_statement(parent, child=None, transform=None, *, candidate=None,
                         seed: float = DISTORTION_SEED, reference: str = "parent",
                         tolerance: float = 1.5) -> DisplaciveStatement:
    """State ``child`` as ``parent`` plus refinable mode amplitudes (WP-1419).

    Parameters
    ----------
    parent
        The undistorted phase.
    child
        The distorted phase, in its own cell and space group. ``None`` only with
        ``candidate``.
    transform
        The child's cell in the parent's, as ``(P, p)``. The columns of the 3 × 3 matrix
        P are the child's axes and p is its origin, both in fractions of the parent
        cell. ``None`` only with ``candidate``.
    candidate
        A :func:`~rietx.crystallography.magnetic.isotropy.distortion_candidates`
        entry, read in place of ``child`` and ``transform``. Its child, its
        (P, p) and its mode basis are used as they come, and the seed lies in
        the driving irrep alone. A candidate the probe refused, or whose
        isotropy group failed verification, is refused with its reason.
    seed
        The size of the displacement, in Å, given to a child that sits at its parent's
        positions, so that a fit can move it. A child already distorted keeps its own.
        With 0 none is given, and a fit then refuses to free the amplitudes.
    reference
        The undistorted cell the amplitudes are measured in. ``"parent"`` takes the cell
        of ``parent``. ``"average"`` takes the child's cell averaged over the parent's
        symmetry, for a parent whose cell nobody measured.
    tolerance
        The furthest a child atom may lie from the parent atom it is paired with, in Å.

    Notes
    -----
    The child's coordinates become x_j = base_j + Σ_ν A_ν·v_νj, with one
    absolute amplitude A_ν (Å) per symmetry-adapted mode of
    :func:`distortion_basis`, so a fit refines the amplitudes and the
    coordinates follow (Perez-Mato, Orobengoa & Aroyo 2010, *Acta Cryst.* A66,
    558, eqs. 3–7).  Any stated child is accepted: a single-k isotropy
    subgroup, a multi-k child such as LaMnO₃'s Pnma, or a P1 supercell
    carrying every mode.  Its group is kept as stated, so the phase's one
    operator list is the full child group H, and every consumer — reflections,
    multiplicities, the cell, the orbit expansion of the mode field — reads it.
    The statement checks that this is safe: every operation of H carries each
    mode's representative vectors onto the mode's own field at the image
    atoms, with sign +1 (milestone row D).

    **The modes are re-based per parent orbit** (:func:`_site_modes`), so each
    carries the label of the parent atom it moves, and they come with the
    primary irreps first.  The amplitudes are the child's own decomposition
    (as :func:`mode_amplitudes` reads it, round-off below ``_RANK_TOL`` taken
    as zero); the record's ``base`` carries a polar child's global translation,
    which is not a mode.

    **The seed.**  A lost parent operation maps the child to a domain-related
    structure with the same powder pattern, so χ²(D(g)·A) = χ²(A) for the
    action D(g) of every parent operation on the amplitude vector, and its
    gradient at A = 0 lies in the identity irrep's subspace:
    every other amplitude has an exactly zero column at the parent (#286,
    2026-09-16, measured; Perez-Mato 2010 § 7 for the domains).  So when every
    amplitude outside the identity irrep is zero, the statement sets them to a
    vector of norm ``seed`` (Å), along a direction whose stabiliser in G is
    exactly H, checked on the parent operations' actions: a seed along one
    basis mode can sit on a higher-symmetry sub-direction and leave the other
    modes at a stationary point of the residual symmetry (``moments.SEED_TILT``
    records that shape for moments).  The first mode's sign is positive, which
    chooses a domain; the relative signs are the generic direction's, recorded
    in ``seed`` and never tuned.  A child already distorted is never
    re-seeded.  ``seed=0`` states the child at the parent unseeded, which a fit
    then refuses to free (``ParameterTable``).

    **From a candidate** (``candidate=``, a
    :func:`~rietx.crystallography.magnetic.isotropy.distortion_candidates`
    entry, read by duck type in place of ``child, transform``): the
    candidate's child, (P, p) and mode basis are used as they come, the
    driving irrep's modes come first, and the seed lies in the driving irrep
    alone, whose isotropy group is the child's by definition, so the
    secondary modes start at zero and move once it has.  A candidate the probe
    refused, or one whose isotropy group failed verification, is refused with
    its reason.

    **The cell is derived** (``Phase.parent_cell``, WP-1419 C2): the parent's
    cell, refined under the parent's own constraints, plus the Γ strains the
    child's group allows, held (the TOPAS/ISODISTORT convention #746 settled
    on).  The parent's cell is the parent-symmetric part of the child's metric
    and the strains the rest, so a child at its parent's metric (a candidate's)
    holds every strain at exactly zero and a strained stated child keeps its
    own cell, now as held strains; ``phases.*.cell.*`` frees the parent's
    edges, and a strain is freed only by naming it
    (``phases.*.parent_cell.strain.*``).  At a child sitting exactly at its
    parent (every amplitude outside the identity irrep zero, every strain
    zero) a strain has an exactly zero gradient too, since its subspace is the
    kernel of the parent's average; the seeded amplitudes lift that, and the
    parameter table refuses a stage that frees the block while all of it is
    zero.  No strain is seeded here: a held strain moved off zero would bias
    every fit that keeps it held.  A parent stated by an operator list has no
    symbol for ``ParentCell``, so its child keeps its own cell under its own
    group's constraints.  Drop the record (``phase.model_copy(update=
    {"parent_cell": None})``) to refine the child's six cell parameters
    instead.

    **Stated free flags on derived rows** (Michael's ruling of 2026-11-24; WP-1419 C3b, round 4 of #1533).
    With ``parent_cell`` written the child's six cell rows come back held, and
    a moved atom's x, y and z always do: those rows are derived, so the table
    could never free them.  Every one the caller stated free is listed in
    ``held`` with the paths that now carry it (``phases.*.cell.*`` frees the
    parent's edges, a strain only by name, the amplitudes move the atoms),
    and ``diagnostics`` says so once, as an ``info`` ``CHILD_VARY_RESET`` row.
    Not a warning, since the GSAS and GSAS-II importers state every refined
    child's cell free; not a refusal.  An operator-list parent's child keeps
    its own cell flags.

    **The reference** is the parent's stated cell by default
    (``reference="parent"``, AMPLIMODES's; module docstring, convention 2),
    written to the record as ``reference_cell`` and fixed for its life: a fit
    refines the parent's cell and the amplitudes against it, never
    re-decomposing.  ``reference="average"`` is the explicit choice for a
    parent with no measured cell.  :func:`reference_strain` reads the strain
    between the two off the returned phase, and a fit reports it beside each
    A_τ (``DistortionTotal.reference_strain``).

    A mixed-occupancy parent site is refused (two parent atoms on one site,
    ``_reference``), as are atoms that do not pair one to one
    (``CHILD_ATOMS_UNPAIRED``) and a paired field the child's own modes do not
    reach (``CHILD_FIELD_UNREACHED``).
    """
    from ...schemas.common import Parameter
    from ...schemas.structure import DistortionMode, DistortionModes

    if candidate is not None:
        if child is not None or transform is not None:
            raise ValueError("displacive_statement(): pass child and transform, or "
                             "candidate=, not both")
        child, _, basis, ref, driving = _from_candidate(parent, candidate, reference)
    elif child is None or transform is None:
        raise ValueError("displacive_statement() needs child and transform, or candidate=")
    else:
        basis, ref = _distortion_basis(parent, child, transform, reference)
        driving = None
    big, small = basis.transform
    labels = [a.label for a in parent.atoms]
    whiten = _whitener(basis)

    # the modes, per parent orbit: a candidate's driving irrep first, then the
    # primary irreps
    order = sorted(range(len(basis.components)),
                   key=lambda i: (i != driving, basis.components[i].primary is not True))
    actions = _parent_actions(parent, ref, big, small)
    modes: list[tuple[IrrepModes, int, str, bool, np.ndarray]] = []
    for i in order:
        comp = basis.components[i]
        for index, (label, v) in enumerate(_site_modes(comp, ref, labels, whiten)):
            invariant = all(float(np.abs(_act(a, v) - v).max()) <= _RANK_TOL * max(
                float(np.abs(v).max()), 1e-300) for a in actions)
            modes.append((comp, index, label, invariant, v))

    # the child's own field, paired with the reference
    positions, species, owner, reps = _child_images(child)
    raw, partner, margin = _pair(positions, species, basis, tolerance)
    shift = raw.mean(axis=0)
    disp = raw - shift[None, :]

    def inner(u, v) -> float:
        return float(np.einsum("ni,ij,nj->", u, basis.metric, v)) / basis.lattice_points

    amps = np.array([inner(v, disp) for *_, v in modes])
    amps[np.abs(amps) < _RANK_TOL] = 0.0
    fields = np.array([v for *_, v in modes]) if modes else np.zeros((0, len(ref.species), 3))
    left = disp - np.tensordot(amps, fields, axes=1)
    _refuse_unreached(math.sqrt(max(inner(left, left), 0.0)), margin)

    # row D made concrete: the declared group carries each mode onto itself
    rot_h, tran_h = _operations(_group(child))
    for comp, index, label, _, v in modes:
        for r, t in zip(rot_h, tran_h):
            image = _wrap(basis.positions @ r.T.astype(float) + t[None, :])
            for n, pos in enumerate(image):
                d = basis.positions - pos[None, :]
                d -= np.rint(d)
                hit = np.flatnonzero(np.all(np.abs(d) < 1e-5, axis=1))
                if len(hit) != 1 or float(np.abs(r @ v[n] - v[hit[0]]).max()) > (
                        _RANK_TOL * max(float(np.abs(v).max()), 1e-300) + 1e-12):
                    raise RuntimeError(
                        f"mode {comp.irrep} #{index} ({label}) is not carried onto itself by "
                        "an operation of the child's group; the phase's operator list and "
                        "the mode field's stabiliser differ, which is a bug")

    # the seed: every non-identity mode jointly, or a candidate's driving irrep
    broken = [i for i, (*_, inv_, _v) in enumerate(modes) if not inv_]
    lead = broken if driving is None else [
        i for i in broken if modes[i][0] is basis.components[driving]]
    seeded: dict[str, float] = {}
    if seed > 0.0 and lead and not np.any(amps[broken]):
        n_h = len(rot_h)
        # Only operations that keep the child lattice, its centrings included, are
        # counted.  Any other can match at the child cell's atoms and differ in the
        # next cell.  None that fixes the field is lost to the check: the field
        # would then also repeat on the moved lattice, so a parent translation
        # outside the child lattice fixes it, and that translation is counted.
        centrings = _centrings(rot_h, tran_h)
        kept = [a for a in actions if _keeps_lattice(a[0], centrings)]
        for direction in _generic_seed(len(lead)):
            trial = amps.copy()
            trial[lead] = seed * direction
            if _stabiliser_order(np.tensordot(trial, fields, axes=1), kept) == n_h:
                amps = trial
                seeded = {f"phases.0.distortion_modes.modes.{i}.amplitude": float(amps[i])
                          for i in lead}
                break
        else:
            where = "the child's modes" if driving is None else (
                f"the driving irrep {basis.components[driving].irrep}'s modes")
            raise ValueError(
                f"no seed direction in {where} has exactly the child's group "
                f"{child.space_group!r} as its stabiliser in the parent group: a generic "
                "distortion of the parent in this cell has more symmetry than the stated "
                "child, so the child is not an isotropy subgroup of its displacements; "
                "state it in the group a generic distortion reaches")

    # the record and the coordinates it derives
    placed = np.tensordot(amps, fields, axes=1) if len(modes) else np.zeros_like(disp)
    amp_paths = [f"phases.0.distortion_modes.modes.{i}.amplitude" for i in range(len(modes))]
    moved_held: list[HeldVary] = []
    atoms = []
    base_rows = []
    for j, atom in enumerate(child.atoms):
        i = reps[j]
        n = int(partner[i])
        xyz = np.array([_value(atom.x), _value(atom.y), _value(atom.z)])
        # the reference image the paired displacement starts from, so origin + disp[n] is the
        # stated position; on a skewed cell disp[n] can pass half a cell, so it comes off first
        origin = ref.child_frac[n] + shift
        origin = origin + np.rint(xyz - disp[n] - origin)
        base_rows.append(tuple(float(c) for c in origin))
        moved = any(np.any(v[n] != 0.0) for *_, v in modes)
        if not moved:
            atoms.append(atom)
            continue
        new = origin + placed[n]
        # a moved atom's coordinates are derived from the amplitudes, so a
        # stated free flag is reset and said (WP-1419 C3b, round 4 of #1533); a coordinate no mode moves
        # is fixed by the child's group, the basis being complete
        moved_held.extend(
            HeldVary(f"{_atom_paths.base(0, child.atoms, j)}.{c}",
                     tuple(amp_paths[i] for i, (*_, v) in enumerate(modes) if v[n][k] != 0.0))
            for k, c in enumerate("xyz") if getattr(atom, c).vary)
        atoms.append(atom.model_copy(update={
            c: getattr(atom, c).model_copy(update={"value": float(new[k]), "vary": False})
            for k, c in enumerate("xyz")}))
    site_map = tuple(int(basis.parent_atoms[partner[reps[j]]]) for j in range(len(child.atoms)))
    record = DistortionModes(
        parent_space_group=str(parent.space_group),
        transform=_format_transform(big, small),
        reference_cell=_cell_of(basis.metric),
        base=base_rows,
        modes=[DistortionMode(
            irrep=comp.irrep, k=comp.k, isotropy_group=comp.isotropy_group, index=index,
            site=label, parent_invariant=invariant,
            vectors=[tuple(float(x) for x in v[partner[reps[j]]])
                     for j in range(len(child.atoms))],
            amplitude=Parameter(value=float(a), unit="A"))
            for (comp, index, label, invariant, v), a in zip(modes, amps, strict=True)])
    update = {"atoms": atoms, "distortion_modes": record}
    parent_cell, cell, cell_carriers = _parent_cell_of(parent, child, big, small)
    held: list[HeldVary] = []
    if parent_cell is not None:
        update.update(parent_cell=parent_cell, cell=cell)
        held = [HeldVary(f"phases.0.cell.{n}", cell_carriers[n])
                for n in ("a", "b", "c", "alpha", "beta", "gamma")
                if getattr(child.cell, n).vary]
    held.extend(moved_held)
    phase = child.model_copy(update=update)
    return DisplaciveStatement(
        phase=phase, basis=basis, transform=(big, small), site_map=site_map,
        biso_ties=parent_site_ties(site_map, child.atoms), seed=seeded, held=tuple(held),
        diagnostics=_vary_reset_diagnostics(held))


def _vary_reset_diagnostics(held) -> tuple:
    """``CHILD_VARY_RESET``: the stated free rows the statement returned held (WP-1419 C3b, round 4 of #1533).

    One ``info`` row naming every reset path, grouped by what now carries
    it, or nothing when no stated flag was reset.  Info, never a warning:
    the GSAS and GSAS-II importers state all six cell flags free on every
    refined child, so a warning would fire on every import, and the reset
    changes nothing a fit could refine, the rows being derived (the
    parameter table holds a ``Phase.parent_cell`` child's cell and refuses a
    free coordinate on a mode-moved atom).  Michael's ruling of 2026-11-24 (WP-1419 C3b, round 4 of #1533).
    """
    from ...schemas.common import Diagnostic

    if not held:
        return ()
    groups: dict[tuple[str, ...], list[str]] = {}
    for h in held:
        groups.setdefault(h.carried_by, []).append(h.path)
    # one reason per row: a row something carries is derived by the statement
    # and named with its carriers; a row nothing carries is the child group's
    # a mode never moves a cell row, so for a cell row "nothing moves it" is the exact
    # reason; an atom row is one the child's group fixes, which no mode moves
    parts = []
    for carriers, paths in groups.items():
        if carriers:
            parts.append(f"{', '.join(paths)} (derived by the statement, carried by "
                         f"{', '.join(carriers)})")
            continue
        cells = [p for p in paths if ".cell." in p]
        atoms = [p for p in paths if ".cell." not in p]
        if cells:
            parts.append(f"{', '.join(cells)} (fixed by the child's group: nothing moves it)")
        if atoms:
            parts.append(f"{', '.join(atoms)} (fixed by the child's group: no mode moves it)")
    n = len(held)
    # the suggestion names only what carries a row in this statement
    carriers = {c for h in held for c in h.carried_by}
    ways = []
    if any(c.endswith(".parent_cell.cell.*") for c in carriers):
        ways.append("phases.*.cell.* reaches the parent's cell edges")
    if any(c.endswith(".parent_cell.strain.*") for c in carriers):
        ways.append("a strain is freed only by naming phases.*.parent_cell.strain.*")
    if any(".distortion_modes.modes." in c for c in carriers):
        ways.append("phases.*.distortion_modes.modes.*.amplitude moves the atoms")
    # some reset rows may have no carrier (a cell angle or an atom the group fixes)
    every = all(h.carried_by for h in held)
    lead = ("Free what carries each row instead" if every
            else "Free what carries each row that has a carrier instead")
    suggestion = (
        f"{lead} (DisplaciveStatement.held pairs them): " + "; ".join(ways) + "." if ways else
        ("Nothing carries this row: the child's group fixes it, so there is nothing to free."
         if n == 1 else
         "Nothing carries these rows: the child's group fixes them, so there is nothing to free."))
    return (Diagnostic(
        level="info", code="CHILD_VARY_RESET",
        where=[h.path for h in held], value=float(n),
        message=(f"displacive_statement(): {n} row{'' if n == 1 else 's'} stated free "
                 f"{'is' if n == 1 else 'are'} returned held: {'; '.join(parts)}."),
        suggestion=suggestion,
    ),)


# --------------------------------------------------------------------------
# the parent group on a stated child's amplitudes (WP-1419 C4a)
# --------------------------------------------------------------------------

class SignPatterns(Sequence):
    """Sign patterns over the irrep blocks, each made when it is read.

    ``DomainMap.representatives``: a read-only sequence of tuples of +1 and −1,
    one sign per block in ``DomainMap.blocks``' order, like ``range`` in that
    nothing is listed or stored.  It can be read any number of times, indexed,
    and sliced (a slice is a ``SignPatterns`` too).  The blocks in ``free`` take
    both signs, the last one changing fastest, and every other block is +1, so
    a domain map gives 2^len(free) patterns.  ``tuple(patterns)`` lists them
    all, and is what to compare with a tuple or to write as JSON: a
    ``SignPatterns`` equals only another one with the same blocks, the same
    ``free`` and the same patterns.  As for ``range``, ``len()`` raises
    OverflowError at 2^63 patterns and above, where reading (either way),
    indexing and slicing still work.
    """

    __slots__ = ("n_blocks", "free", "_numbers")

    def __init__(self, n_blocks: int, free: Sequence[int], _numbers: range | None = None):
        self.n_blocks = n_blocks
        self.free = tuple(free)
        self._numbers = range(2 ** len(self.free)) if _numbers is None else _numbers

    def _pattern(self, number: int) -> tuple[int, ...]:
        signs = [1] * self.n_blocks
        for block in reversed(self.free):
            if number & 1:
                signs[block] = -1
            number >>= 1
        return tuple(signs)

    def __iter__(self):
        return map(self._pattern, self._numbers)

    def __reversed__(self):
        return map(self._pattern, reversed(self._numbers))

    def __getitem__(self, index):
        if isinstance(index, slice):
            return SignPatterns(self.n_blocks, self.free, self._numbers[index])
        return self._pattern(self._numbers[index])

    def __len__(self) -> int:
        return len(self._numbers)

    def __bool__(self) -> bool:
        return bool(self._numbers)  # len() overflows at 2^63

    def _key(self):
        return self.n_blocks, self.free, self._numbers

    def __eq__(self, other) -> bool:
        return self._key() == other._key() if isinstance(other, SignPatterns) else NotImplemented

    def __hash__(self) -> int:
        return hash(self._key())

    def __repr__(self) -> str:
        r = self._numbers
        count = r.index(r[-1]) + 1 if r else 0  # len() overflows at 2^63
        return f"<SignPatterns: {count} over {self.n_blocks} blocks>"


@dataclass(frozen=True, eq=False)
class DomainMap:
    """The parent group on a stated child's mode amplitudes, block by block.

    From :meth:`AmplitudeAction.domain_map`.  ``blocks`` are the irrep blocks,
    ``(irrep, k, isotropy_group)`` in the record's order, and ``modes[b]`` the
    amplitude indices of block b.  ``operations`` are the parent operations
    (R, perm) whose images of the mode fields stay in their span, and for each
    one ``actions[g][b]`` is its matrix on block b's amplitudes (A_b ↦ M·A_b,
    orthogonal) and ``signs[g][b]`` its sign θ_B(g), +1 or −1, where that matrix
    is ±identity and ``None`` where it is not.

    ``invariant_products`` is a basis of the products of block signs every kept
    operation leaves unchanged, each a tuple of blocks: every domain shares
    them, and a product of basis members is invariant too.  Only blocks whose
    every action is ±identity enter.  ``representatives`` gives one sign
    pattern per inequivalent block-sign class (A_b ↦ s_b·A_b), the all-+1
    pattern first, made as it is read (:class:`SignPatterns`): their number
    doubles with each member of ``invariant_products``, so take the first few of
    a low-symmetry child's (``representatives[:10]``) rather than all of them.
    The representatives partition the sign space, and are not a cover of a
    fit's minima.  It is ``None`` where some block acts by a matrix other than
    ±identity, ``representatives_reason`` saying which (Perez-Mato, Orobengoa &
    Aroyo 2010, *Acta Cryst.* A**66**, 558, § 7, p. 570).

    The amplitudes are the whole of what is mapped: the map neglects strain
    (Orobengoa et al. 2009, p. 822; Perez-Mato, Orobengoa & Aroyo 2010,
    p. 570).  Every kept operation keeps the reference cell, the parent's
    restated in the child frame (parent-symmetric under either ``reference``),
    but not necessarily the phase's own: where the phase's cell is strained away
    from the operation's symmetry (LaMnO₃ restated in P2₁/m: a ≠ c under an
    operation swapping a and c, and, once β refines, β under one reversing it),
    the domain is the pair (R⁻ᵀ·G·R⁻¹, M·A), R = ``operations[g][0]`` and G the
    phase's metric, and its amplitudes alone in the unchanged cell predict
    another pattern.  ``invariant_products`` and ``representatives`` are taken
    the same way, with the cell carried: in a cell held at such a strain, two
    members of one class can predict different patterns, and a product every
    cell-keeping operation leaves unchanged can be missing (LaMnO₃'s two
    P4/mbm blocks at M: listed for Pnma, not for the same structure restated in
    P2₁/m).
    """

    blocks: tuple[tuple[str, tuple[str, str, str], str], ...]
    modes: tuple[tuple[int, ...], ...]
    operations: tuple[tuple[np.ndarray, np.ndarray], ...]
    actions: tuple[tuple[np.ndarray, ...], ...]
    signs: tuple[tuple[int | None, ...], ...]
    invariant_products: tuple[tuple[tuple[str, tuple[str, str, str], str], ...], ...]
    representatives: SignPatterns | None
    representatives_reason: str | None


@dataclass(frozen=True, eq=False)
class AmplitudeAction:
    """The parent group acting on a stated child's mode fields (:func:`amplitude_action`).

    ``fields[ν]`` is mode ν's displacement field over every atom of the child
    cell, child fractions per Å; ``operations`` holds one (R, perm) per
    operation g of the parent group G whose rotation keeps the child lattice,
    lost translations included, modulo that lattice, with
    (g·u)_{perm[n]} = R·u_n.  ``n_child`` is the order of the phase's own group
    H counted the same way, and ``parent_invariant`` is the record's flag per
    mode.  An operation that changes the child lattice is left out: it maps a
    field over the child cell to one with another period, which no list of the
    cell's atoms can hold.  ``mode_blocks`` is each mode's irrep block,
    ``(irrep, k, isotropy_group)`` as ``rietx.report.distortion.distortion_blocks``
    keys it, and ``metric`` the record's reference metric in the child frame,
    the inner product the fields are compared in.
    """

    fields: np.ndarray
    operations: tuple[tuple[np.ndarray, np.ndarray], ...]
    n_child: int
    parent_invariant: np.ndarray
    mode_blocks: tuple[tuple[str, tuple[str, str, str], str], ...]
    metric: np.ndarray

    def field(self, amplitudes) -> np.ndarray:
        """The displacement field Σ_ν A_ν·fields[ν] over the child cell."""
        return np.tensordot(np.asarray(amplitudes, dtype=np.float64), self.fields, axes=1)

    @staticmethod
    def act(operation, field: np.ndarray) -> np.ndarray:
        """g·u for one (R, perm) of :attr:`operations`."""
        rot, perm = operation
        out = np.empty_like(field)
        out[..., perm, :] = field @ rot.T
        return out

    def stabiliser(self, amplitudes) -> list[tuple[np.ndarray, np.ndarray]]:
        """The operations that leave the field of ``amplitudes`` unchanged, to round-off.

        The structure's own symmetry in G, within the child lattice
        (Perez-Mato, Orobengoa & Aroyo 2010, *Acta Cryst.* A**66**, 558).
        """
        u = self.field(amplitudes)
        tol = _RANK_TOL * max(float(np.abs(u).max()) if u.size else 0.0, 1e-300)
        return [g for g in self.operations if float(np.abs(self.act(g, u) - u).max()) <= tol]

    def even(self, amplitudes) -> np.ndarray:
        """Per mode: whether the pattern has no first-order term along it at ``amplitudes``.

        True where the mode has no component invariant under the structure's
        own symmetry (:meth:`stabiliser`): the pattern is invariant under that
        group, so its gradient lies in the invariant fields, and a mode outside
        them moves the pattern at second order in its amplitude, Δχ² at fourth.
        At the parent (every amplitude outside the identity irrep zero) the
        whole of G is the symmetry, and the record's ``parent_invariant``
        answers for every operation, those that change the child lattice
        included.  Elsewhere the stabiliser is read within the child lattice,
        so a mode whose invariant part only an operation outside it would
        remove reads False.
        """
        a = np.asarray(amplitudes, dtype=np.float64)
        if not np.any(a[~self.parent_invariant]):
            return ~self.parent_invariant
        stab = self.stabiliser(a)
        scale = max(float(np.abs(self.fields).max()), 1e-300)
        out = np.zeros(len(a), dtype=bool)
        for j, f in enumerate(self.fields):
            mean = sum(self.act(g, f) for g in stab) / len(stab)
            out[j] = float(np.abs(mean).max()) <= _RANK_TOL * scale
        return out

    def domain_map(self) -> DomainMap:
        """The parent group on the amplitude vector, block by block (:class:`DomainMap`).

        Every operation g of :attr:`operations` whose images of the mode fields
        stay in their span maps the structure of amplitudes A onto an equivalent
        one, a domain, of amplitudes M(g)·A; M(g) is block diagonal over the
        irrep blocks, and where each block's part is ±identity the domain is A
        with each block's sign multiplied by θ_B(g) = ±1 (Perez-Mato, Orobengoa
        & Aroyo 2010, *Acta Cryst.* A**66**, 558, § 7, p. 570).  M(g) is read off
        :meth:`act` in the metric inner product, M(g)_{μν} = ⟨f_μ, g·f_ν⟩ over
        ⟨f, f⟩.  An operation whose images leave the span is left out.  Numbers
        only: no verdict and no threshold beyond round-off.

        Displacive now.  A magnetic record needs :meth:`act` to apply the axial
        law det(R)·R and each primed operation's time-reversal sign, and
        :attr:`operations` to carry that sign; this method reads no field kind.
        """
        fields = self.fields
        n = len(fields)
        blocks = tuple(dict.fromkeys(self.mode_blocks))
        modes = tuple(tuple(i for i, b in enumerate(self.mode_blocks) if b == key)
                      for key in blocks)
        gram = np.einsum("ani,ij,bnj->ab", fields, self.metric, fields)
        scale = max(float(np.abs(fields).max()) if fields.size else 0.0, 1e-300)
        kept: list[tuple[np.ndarray, np.ndarray]] = []
        actions: list[tuple[np.ndarray, ...]] = []
        signs: list[tuple[int | None, ...]] = []
        for g in self.operations:
            images = np.stack([self.act(g, f) for f in fields]) if n else fields
            # images[ν] = Σ_μ M_{μν}·fields[μ]
            mat = np.linalg.solve(gram, np.einsum("ani,ij,bnj->ab", fields, self.metric, images))
            residual = images - np.einsum("ab,ani->bni", mat, fields)
            if n and float(np.abs(residual).max()) > _RANK_TOL * scale:
                continue  # leaves the mode space
            inside = np.zeros((n, n), dtype=bool)
            for idx in modes:
                inside[np.ix_(idx, idx)] = True
            if n and float(np.abs(mat[~inside]).max(initial=0.0)) > _RANK_TOL:
                raise RuntimeError(
                    "a parent operation that keeps the mode space mixes two irrep blocks; "
                    "this is a bug")
            parts = tuple(mat[np.ix_(idx, idx)] for idx in modes)
            kept.append(g)
            actions.append(parts)
            signs.append(tuple(_block_sign(part) for part in parts))
        return _domain_map(blocks, modes, tuple(kept), tuple(actions), tuple(signs))


def _block_sign(part: np.ndarray) -> int | None:
    """+1 or −1 where a block's action is ±identity to round-off, else ``None``."""
    eye = np.eye(len(part))
    for sign in (1, -1):
        if float(np.abs(part - sign * eye).max()) <= _RANK_TOL:
            return sign
    return None


def _gf2_rref(rows: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Reduced row echelon form over GF(2) and its pivot columns."""
    m = rows.copy() % 2
    pivots: list[int] = []
    r = 0
    for c in range(m.shape[1]):
        hit = np.flatnonzero(m[r:, c]) + r
        if not hit.size:
            continue
        m[[r, hit[0]]] = m[[hit[0], r]]
        for i in np.flatnonzero(m[:, c]):
            if i != r:
                m[i] ^= m[r]
        pivots.append(c)
        r += 1
        if r == m.shape[0]:
            break
    return m[:r], pivots


def _domain_map(blocks, modes, operations, actions, signs) -> DomainMap:
    """The sign products and class representatives of a block action."""
    sign_blocks = [j for j in range(len(blocks))
                   if all(row[j] is not None for row in signs)]
    rotating = [j for j in range(len(blocks)) if j not in sign_blocks]
    # θ_B(g) = (−1)^bit: a product over a set S of blocks is invariant under every
    # kept operation when S lies in the GF(2) null space of the bits
    bits = np.array([[int(row[j] == -1) for j in sign_blocks] for row in signs],
                    dtype=np.int8).reshape(len(signs), len(sign_blocks))
    rref, pivots = _gf2_rref(bits)
    free = [c for c in range(len(sign_blocks)) if c not in pivots]
    products = []
    for f in free:
        vec = np.zeros(len(sign_blocks), dtype=np.int8)
        vec[f] = 1
        for row, p in zip(rref, pivots):
            vec[p] = row[f]
        products.append(tuple(blocks[sign_blocks[c]] for c in np.flatnonzero(vec)))
    if rotating:
        names = "; ".join(f"{blocks[j][0]} at k = ({', '.join(blocks[j][1])}), "
                          f"{blocks[j][2]}, {len(modes[j])} modes" for j in rotating)
        return DomainMap(blocks, modes, operations, actions, signs, tuple(products), None,
                         f"block-sign classes are undefined: an operation acts on {names} "
                         "by a matrix other than ±identity")
    # the sign patterns are the row space of the bits; one representative per coset,
    # the one zero on every pivot column, both signs on the free ones (all +1 first)
    reps = SignPatterns(len(blocks), [sign_blocks[c] for c in free])
    return DomainMap(blocks, modes, operations, actions, signs, tuple(products), reps, None)


def amplitude_action(phase) -> AmplitudeAction:
    """The parent group's action on the mode fields of ``phase`` (WP-1419).

    ``phase`` carries ``Phase.distortion_modes`` (:func:`displacive_statement`).
    Every operation g of the parent group G maps the child's displacement field
    onto another, and χ² is invariant under it (χ²(g·u) = χ²(u), the
    statement's seed argument; Perez-Mato, Orobengoa & Aroyo 2010, *Acta
    Cryst.* A**66**, 558, eqs. 3–4 and § 7).  Built from the record alone: the
    parent group is ``parent_space_group`` restated in the child frame through
    ``transform``, and the field over the whole child cell is each listed
    atom's ``vectors`` carried through the phase's own group.  A polar child's
    ``base`` carries the global translation the statement removed, so each
    operation is matched with the smallest uniform offset that maps every atom
    onto one of its own species.
    """
    from ..magnetic.operators import parse_transform

    record = phase.distortion_modes
    if record is None:
        raise ValueError(f"phase {phase.name!r} has no distortion_modes")
    big, small = (np.asarray(x, dtype=np.float64) for x in parse_transform(record.transform))
    inv = np.linalg.inv(big)
    rot_h, _ = _operations(_group(phase))
    cell = _record_cell(phase)
    positions, species, field = cell.positions, cell.species, cell.fields
    metric = _cell_metric_from(record.reference_cell)

    codes = np.unique(np.asarray(species), return_inverse=True)[1]

    def matched(rc, tc) -> np.ndarray | None:
        """perm[n] = m with g·r_n ≡ r_m + δ for one uniform δ, the smallest that works."""
        moved = positions @ rc.T + tc[None, :]
        best = None
        for m0 in np.flatnonzero(codes == codes[0]):
            delta = moved[0] - positions[m0]
            delta -= np.rint(delta)
            d = (moved - delta)[:, None, :] - positions[None, :, :]
            d -= np.rint(d)
            hits = np.all(np.abs(d) < 1e-5, axis=2) & (codes[:, None] == codes[None, :])
            if not np.all(hits.sum(axis=1) == 1):
                continue
            size = float(delta @ metric @ delta)
            if best is None or size < best[0]:
                best = (size, np.argmax(hits, axis=1).astype(np.intp))
        return None if best is None else best[1]

    rot_g, tran_g = _operations(resolve_group(record.parent_space_group, None))
    lost_all = _lost_translations(big, _centrings(rot_g, tran_g))
    seen: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
    for r, t in zip(rot_g, tran_g):
        rc = inv @ r.astype(np.float64) @ big
        if not _keeps_lattice(rc, np.zeros((1, 3))):  # the cell edges' lattice, no centring
            continue  # changes the child lattice
        rc = np.rint(rc)
        for lost in lost_all:
            tc = inv @ (r.astype(np.float64) @ small + t + lost - small)
            perm = matched(rc, tc)
            if perm is None:
                raise RuntimeError(
                    "a parent operation did not map the child's reference structure onto "
                    "itself; the record's base, transform and parent group disagree")
            seen.setdefault((rc.astype(np.int64).tobytes(), perm.tobytes()), (rc, perm))
    return AmplitudeAction(
        fields=field, operations=tuple(seen.values()), n_child=len(rot_h),
        parent_invariant=np.array([m.parent_invariant for m in record.modes], dtype=bool),
        mode_blocks=tuple((m.irrep, tuple(m.k), m.isotropy_group) for m in record.modes),
        metric=metric)


@dataclass(frozen=True, eq=False)
class _RecordCell:
    """Every image of each listed atom in the child cell, built from the record's ``base``.

    ``fields[ν, n]`` is mode ν's displacement of image n (child fractions per
    Å), ``owner[n]`` the listed atom image n is an image of, and
    ``rotations[n]``, ``translations[n]`` the operation of the phase's own
    group that reaches it (image = R·base + t, before wrapping).
    """

    positions: np.ndarray
    species: list[str]
    fields: np.ndarray
    owner: np.ndarray
    rotations: np.ndarray
    translations: np.ndarray


def _record_cell(phase) -> _RecordCell:
    record = phase.distortion_modes
    vectors = np.array([m.vectors for m in record.modes], dtype=np.float64)  # (M, J, 3)
    rot_h, tran_h = _operations(_group(phase))
    pos: list[np.ndarray] = []
    species: list[str] = []
    fields: list[np.ndarray] = []
    owner: list[int] = []
    ops: list[int] = []
    for j, (xyz, atom) in enumerate(zip(np.asarray(record.base, dtype=np.float64),
                                        phase.atoms, strict=True)):
        for i, (r, t) in enumerate(zip(rot_h, tran_h)):
            image = _wrap(r @ xyz + t)
            if pos:
                d = np.asarray(pos) - image[None, :]
                d -= np.rint(d)
                if np.any(np.all(np.abs(d) < 1e-5, axis=1)):
                    continue
            pos.append(image)
            species.append(element_symbol(atom.species))
            fields.append(vectors[:, j, :] @ r.T.astype(np.float64))
            owner.append(j)
            ops.append(i)
    return _RecordCell(
        positions=np.asarray(pos), species=species,
        fields=np.transpose(np.asarray(fields), (1, 0, 2)),  # (M, N, 3)
        owner=np.asarray(owner, dtype=np.intp),
        rotations=rot_h[ops].astype(np.float64), translations=tran_h[ops])


@dataclass(frozen=True, eq=False)
class UnsettledReading:
    """Why :func:`fitted_reading` kept the parameters where a lattice-shifted reading exists.

    ``tied`` maps a listed atom (its index in ``Phase.atoms``) with two or more images equally
    near its reference to the lattice translations that reach them, counted as
    ``FittedReading.shifted`` counts them (child fractions); the tuple is empty where the tie is
    about another atom's site.  ``swapped`` lists the atoms a second pairing, as short in total,
    would pair otherwise.  ``rebuilds`` says whether the reading that was not taken puts the
    atoms back where the parameters do, modulo the child lattice and one uniform translation.
    ``amplitudes``, Å, is a vector of the same crystal shorter than the parameters that is
    itself read as it stands, followed from that reading (:func:`_standing_offer`), or ``None``
    where none was reached.  Only nearest images are tried, so ``None`` does not say that no
    shorter vector exists.
    """

    tied: dict[int, tuple[tuple[int, int, int], ...]]
    swapped: tuple[int, ...]
    rebuilds: bool
    amplitudes: np.ndarray | None


@dataclass(frozen=True, eq=False)
class FittedReading:
    """A stated child's fitted structure read back onto its own modes (:func:`fitted_reading`).

    ``amplitudes`` are the decomposed mode amplitudes, Å, and
    ``linear_map`` their derivative with respect to the parameter amplitudes
    (M × M), the map an esd goes through.  Where the structure is the one the
    parameters read directly (``shifted`` empty) both are the parameters
    themselves and the identity, as given.  ``shifted`` names, per listed
    atom (its index in ``Phase.atoms``) that some image of moved past its
    nearest image in the reference metric (past half a cell, on a cell with
    orthogonal axes) or onto another image of its species, the lattice
    translation between its own amplitude displacement and that
    displacement's nearest image, the one the pairing took (child fractions);
    ``repaired`` those of them whose images pair with another image of their
    species.  ``largest_pair_distance`` is the longest paired move, Å in the
    reference metric.  ``unsettled`` is set where a shifted reading exists and
    was not taken, and says why; the parameters then stand as given.
    """

    amplitudes: np.ndarray
    linear_map: np.ndarray
    shifted: dict[int, tuple[int, int, int]]
    repaired: tuple[int, ...]
    largest_pair_distance: float
    unsettled: UnsettledReading | None = None


def _standing_offer(phase, amps, length: float) -> np.ndarray | None:
    """``amps``, or the reading it leads to, once :func:`fitted_reading` leaves it as it stands.

    A reading drops the field's uniform translation, which can put an atom past its nearest
    image again, so the vector is read until nothing changes.  Every step has to be shorter
    than the one before (``length`` Å to start with), so it ends; ``None`` where one is not.
    """
    while float(np.linalg.norm(amps)) < length - _RESIDUAL_TOL:
        reading = fitted_reading(phase, amps)
        if reading.unsettled is not None:
            return reading.unsettled.amplitudes
        if not reading.shifted:
            return amps
        length, amps = float(np.linalg.norm(amps)), reading.amplitudes
    return None


def fitted_reading(phase, amplitudes) -> FittedReading:
    """Decompose the structure ``amplitudes`` put on a stated child, modulo the child lattice.

    The atoms at ``base + Σ A·vectors`` are carried through the phase's own
    group to the whole child cell and paired one to one with the record's
    reference images as :func:`mode_amplitudes` pairs a child with its parent
    (same element, nearest image in the reference metric, the least total
    distance), and the paired field is projected on the mode fields by least
    squares in the record's frozen ``reference_cell`` (Perez-Mato, Orobengoa
    & Aroyo 2010, *Acta Cryst.* A**66**, 558, eqs. 3–7).  A landing whose
    amplitudes move some atom by a lattice translation, or onto another image
    of its species, can describe the same crystal as a smaller amplitude
    vector.  That vector is the reading only where it is settled:

    * no paired atom has a second image equally near;
    * no second pairing is as short in total;
    * the decomposed amplitudes rebuild the paired field, up to one uniform
      translation of the crystal.

    Nearest images are taken atom by atom, so on a mirror or another special
    line two are equally near by symmetry, round-off picks one, and the pick
    can break the child's own symmetry, which its modes cannot follow.  Where
    any of the three fails the parameters are returned unchanged and
    ``unsettled`` says what was open; choosing is the caller's.  The three are
    equalities of lengths to round-off, ``_RESIDUAL_TOL``.

    Parameters that are themselves a shortest reading (every atom paired with
    its own reference, no image or pairing shorter) are returned unchanged
    with nothing open, whatever ties with them: so a vector the caller chose
    among tied ones is read as it stands.  Otherwise the reading differs from
    them by an image paired with another image, or by a nonzero lattice vector
    (each component rounded to the integer it equals to round-off).  No
    tolerance refuses a pairing: a fit-close reading never aborts the fit
    it describes, and ``largest_pair_distance`` carries the longest move.
    """
    from scipy.optimize import linear_sum_assignment

    record = phase.distortion_modes
    a = np.asarray(amplitudes, dtype=np.float64)
    cell = _record_cell(phase)
    vectors = np.array([m.vectors for m in record.modes], dtype=np.float64)
    moved = np.asarray(record.base, dtype=np.float64) + np.tensordot(a, vectors, axes=1)
    fitted = (np.einsum("nij,nj->ni", cell.rotations, moved[cell.owner])
              + cell.translations)
    metric = _cell_metric_from(record.reference_cell)
    chol = np.linalg.cholesky(metric)
    n = len(cell.positions)
    as_read = np.tensordot(a, cell.fields, axes=1)
    own = np.linalg.norm(as_read @ chol, axis=1)
    field = np.zeros_like(cell.positions)
    partner = np.arange(n)
    worst = 0.0
    stands = True
    tied: set[int] = set()
    swapped: set[int] = set()
    for element in sorted(set(cell.species)):
        rows = np.array([i for i, s in enumerate(cell.species) if s == element], dtype=np.intp)
        delta, cost = _nearest_image(
            fitted[rows][None, :, :] - cell.positions[rows][:, None, :], chol)
        r_idx, c_idx = linear_sum_assignment(cost)
        worst = max(worst, float(cost[r_idx, c_idx].max()))
        slack = _RESIDUAL_TOL * len(rows)
        stands &= bool(own[rows].sum() <= cost[r_idx, c_idx].sum() + slack)
        # a pairing as short as this one wins once this one's pairs each cost a round-off more
        dearer = cost.copy()
        dearer[r_idx, c_idx] += _RESIDUAL_TOL
        other = linear_sum_assignment(dearer)[1]
        swapped.update(int(cell.owner[rows[c]]) for c in c_idx[other != c_idx])
        c_idx = np.array(min(c_idx.tolist(), other.tolist()), dtype=np.intp)
        near = _images_as_near(delta[r_idx, c_idx], cost[r_idx, c_idx], chol)
        for r, c, others in zip(r_idx, c_idx, near):
            # of tied images the lexicographically first, so round-off does not choose
            images = sorted([(0, 0, 0), *others])
            field[rows[r]] = delta[r, c] + np.array(images[0], dtype=np.float64)
            partner[rows[r]] = rows[c]
            if others:
                tied.add(int(cell.owner[rows[c]]))
    unchanged = FittedReading(amplitudes=a, linear_map=np.eye(len(a)), shifted={},
                              repaired=(), largest_pair_distance=worst)
    elsewhere = partner != np.arange(n)
    translated = np.any(np.rint(as_read - field) != 0.0, axis=1)
    off = elsewhere | translated
    if stands or not off.any():
        return unchanged
    gram = np.einsum("mni,ij,knj->mk", cell.fields, metric, cell.fields)
    amps = np.linalg.solve(gram, np.einsum("mni,ij,nj->m", cell.fields, metric, field))
    left = field - np.tensordot(amps, cell.fields, axes=1)
    left -= left.mean(axis=0)
    rebuilds = float(np.linalg.norm(left @ chol, axis=1).max()) <= _RESIDUAL_TOL
    disp = moved - np.asarray(record.base, dtype=np.float64)
    nearest, dist = _nearest_image(disp, chol)
    if tied or swapped or not rebuilds:
        # named from the atom's own displacement, which does not depend on the pairing taken
        near = _images_as_near(nearest, dist, chol)
        ways = {j: tuple(sorted(tuple(int(v) for v in np.rint(disp[j] - nearest[j] - n))
                                for n in [(0, 0, 0), *near[j]])) if near[j] else ()
                for j in sorted(tied)}
        return replace(unchanged, unsettled=UnsettledReading(
            tied=ways, swapped=tuple(sorted(swapped)), rebuilds=rebuilds,
            amplitudes=(_standing_offer(phase, amps, float(np.linalg.norm(a)))
                        if rebuilds else None)))
    # the paired image partner[n] moves with the parameters as its own field does
    linear = np.linalg.solve(gram, np.einsum("mni,ij,knj->mk", cell.fields, metric,
                                             cell.fields[:, partner, :]))
    listed = sorted({int(j) for j in cell.owner[off]})
    shifted: dict[int, tuple[int, int, int]] = {}
    for j in listed:
        # the translation the reading took, off an image paired with its own site and carried
        # back by its rotation: a second search can take the other of two equally near images
        at = np.flatnonzero((cell.owner == j) & translated & ~elsewhere)
        step = (np.linalg.solve(cell.rotations[at[0]], as_read[at[0]] - field[at[0]])
                if len(at) else disp[j] - nearest[j])
        shifted[j] = tuple(int(v) for v in np.rint(step))
    return FittedReading(
        amplitudes=amps, linear_map=linear, shifted=shifted,
        repaired=tuple(sorted({int(j) for j in cell.owner[elsewhere]})),
        largest_pair_distance=worst)


def _cell_metric_from(cell) -> np.ndarray:
    """The metric of an (a, b, c, α, β, γ) tuple, Å and degrees."""
    a, b, c, al, be, ga = (float(v) for v in cell)
    ca, cb, cg = (math.cos(math.radians(v)) for v in (al, be, ga))
    return np.array([[a * a, a * b * cg, a * c * cb],
                     [a * b * cg, b * b, b * c * ca],
                     [a * c * cb, b * c * ca, c * c]], dtype=np.float64)
