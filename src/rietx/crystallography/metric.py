"""The metric of a child cell: the parent's cell carried through P, plus the Γ strains.

A child of a parent structure (a superstructure, a distortion, a magnetic
supercell) is stated in a cell whose basis is P in the parent's,
(a′, b′, c′) = (a, b, c)·P, and whose metric is therefore

    G′ = Pᵀ·(G_parent + Δ)·P,

where G_parent is invariant under the parent's point group and Δ is the
**lattice strain** the lower symmetry allows.  The strain is a Γ-point
order parameter of its own: a polar symmetrised second-rank tensor
(Campbell, Stokes, Tanner & Hatch 2006, *J. Appl. Cryst.* 39, 607, § 4.5,
p. 611), present in the child exactly when it is invariant under the child's
point group H and absent from the parent, i.e. in

    S = {Δ : RᵀΔR = Δ for every R in H} ∩ ker ⟨·⟩_parent,

where ⟨Δ⟩_parent = (1/|K|) Σ_{R∈K} RᵀΔR is the Reynolds average over the
parent's point group K.  ⟨·⟩_parent fixes every parent-invariant metric and
maps the H-invariant ones onto them, so the H-invariant metric subspace is
exactly the parent-invariant one ⊕ S, and the split is unique: a parent cell
and a set of strain amplitudes name every metric the child's symmetry allows,
once.  That is the "metric subspace" #293 asked for, in the form #746 settled
on (the parent's cell refined under its own constraints, the child's derived,
a strain freed only where the data show one), the convention TOPAS's
mode-amplitude refinement uses (Campbell, Evans, Perselli & Stokes 2007,
*IUCr Comput. Comm. Newsl.* 8, 81).

**The strain is dimensionless and exact.**  Δ = 2·L·E·L with L = diag(a, b, c)
of the parent and E = Σⱼ sⱼ·Eⱼ.  For a parent whose cell angles its symmetry
fixes, M·L⁻¹ is a constant frame N (unit-length columns), so
E_cart = N⁻ᵀ·E·N⁻¹ and G′ = Pᵀ·Mᵀ(I + 2E_cart)M·P: E_cart is the
Green–Lagrange strain of the parent's Cartesian frame (x ∥ a, z ∥ a × b),
exactly, at any size — the definition E = ½(FᵀF − I) with FᵀF read off the
metric, no linearisation.  The basis Eⱼ is orthonormal in that frame
(Σ_ik E_ik² = 1), so sⱼ is a strain amplitude.  For a parent with a free
angle (monoclinic, triclinic, rhombohedral axes) the frame N moves with the
angle, so the basis is orthonormalised at 90° in the free angle(s) and sⱼ is
the length-normalised metric change; the map stays exact either way.

**Why the length scaling is legitimate.**  L·S·L = S needs every parent
rotation to mix only axes of equal length, and in a tabulated setting it does
(signed permutations among tied axes; the hexagonal a–b block, where L is a·I).
:func:`strain_basis` checks it rather than assumes it.  Because the scaling is
by the parent's *current* lengths, the basis Eⱼ is a constant of the group and
the transform, never of the cell: a rebuild at a moved cell reproduces the
same child metric from the same amplitudes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

import numpy as np

from .wyckoff import _VOIGT, _nullspace_int, adp_basis

#: |cos| this close to an exact value a lattice symmetry can force (0, ±½) is
#: snapped onto it — see :func:`cell_from_metric`.
COSINE_SNAP = 1e-12


def rotations_of(group) -> list[np.ndarray]:
    """The distinct integer rotation matrices of a group's operations."""
    seen: dict[tuple[int, ...], np.ndarray] = {}
    for op in group.operations():
        rot = np.array([[int(round(v / op.DEN)) for v in row] for row in op.rot],
                       dtype=np.int64)
        seen.setdefault(tuple(rot.ravel()), rot)
    return list(seen.values())


def in_parent_basis(p_matrix, rotations) -> list[list[list[Fraction]]]:
    """Each child rotation in the parent's basis, P·R·P⁻¹, exactly.

    x_parent = P·x_child + p, so a child operation x_c ↦ R·x_c is
    x_p ↦ P·R·P⁻¹·x_p on the parent's coordinates.
    """
    p = [[Fraction(v) for v in row] for row in p_matrix]
    det = (p[0][0] * (p[1][1] * p[2][2] - p[1][2] * p[2][1])
           - p[0][1] * (p[1][0] * p[2][2] - p[1][2] * p[2][0])
           + p[0][2] * (p[1][0] * p[2][1] - p[1][1] * p[2][0]))
    if det == 0:
        raise ValueError("the transform's P is singular")
    inv = [[(p[(j + 1) % 3][(i + 1) % 3] * p[(j + 2) % 3][(i + 2) % 3]
             - p[(j + 1) % 3][(i + 2) % 3] * p[(j + 2) % 3][(i + 1) % 3]) / det
            for j in range(3)] for i in range(3)]

    def mul(x, y):
        return [[sum(x[i][t] * y[t][j] for t in range(3)) for j in range(3)]
                for i in range(3)]

    return [mul(mul(p, [[Fraction(int(v)) for v in row] for row in r]), inv)
            for r in rotations]


def invariant_metric_basis(rotations) -> np.ndarray:
    """Integer basis of the direct metrics a rotation set leaves invariant, (m, 6).

    Rows are (G11, G22, G33, G12, G13, G23) *values*.  A rotation acting on
    fractional coordinates, x′ = R·x, preserves lengths when RᵀGR = G — the
    **transposed** action on a direct-space tensor.  ``adp_basis`` solves
    R·U·Rᵀ = U, so it is handed Rᵀ (the root CLAUDE.md's Rᵀ trap: the
    untransposed set is a group too and gives a subspace of the right
    dimension and the wrong orientation, which only a span test catches).
    """
    return adp_basis([np.asarray(r, dtype=np.int64).T for r in rotations])


def _sym(v) -> list[list]:
    """A Voigt 6-vector of values as the symmetric 3×3 it stands for."""
    m = [[0] * 3 for _ in range(3)]
    for value, (i, j) in zip(v, _VOIGT, strict=True):
        m[i][j] = m[j][i] = value
    return m


def _voigt(m) -> list:
    return [m[i][j] for i, j in _VOIGT]


def _congruence(r, m) -> list[list]:
    """Rᵀ·M·R, exactly (integer or Fraction entries)."""
    return [[sum(r[k][i] * m[k][ll] * r[ll][j] for k in range(3) for ll in range(3))
             for j in range(3)] for i in range(3)]


def _reynolds(parent_rotations, v) -> list[Fraction]:
    """⟨RᵀGR⟩ over the parent's point group, of a Voigt value vector."""
    total = [[Fraction(0)] * 3 for _ in range(3)]
    m = _sym([Fraction(x) for x in v])
    for r in parent_rotations:
        c = _congruence([[int(x) for x in row] for row in r], m)
        total = [[total[i][j] + c[i][j] for j in range(3)] for i in range(3)]
    n = len(parent_rotations)
    return [x / n for x in _voigt(total)]


def strain_basis(parent_rotations, child_rotations, fixed_angles=None
                 ) -> np.ndarray:
    """The Γ strains a child group allows and its parent does not, (n, 3, 3).

    ``parent_rotations`` is the parent's point group, ``child_rotations`` the
    child's, both **in the parent's basis** (R_parent = P·R_child·P⁻¹).
    Returns n symmetric matrices Eⱼ spanning S of the module docstring,
    orthonormal in the parent's Cartesian frame and signed so that each one's
    first component above 1e-12 is positive, in a deterministic order (the
    exact rational basis, Gram–Schmidt in natural order — the platform rule of
    ``representation.distortion``).  ``fixed_angles`` maps ``"alpha"`` …
    ``"gamma"`` to the angle the parent's symmetry fixes (``cell_constraints``);
    an angle it does not fix is taken at 90° for the orthonormalisation only.

    On m-3m, 4/mmm and 6/mmm parents each Eⱼ lies in a single Γ irrep of the
    parent's point group (Eg or T2g; B1g, B2g or Eg; E1g or E2g), tested on
    thirteen children against the characters printed by Prince (2004,
    *Mathematical Techniques in Crystallography and Materials Science*, 3rd
    ed., pp. 34-37); no label names the irrep, and the property is not shown
    for other parents.

    Refuses a child rotation that is not a parent rotation, and a parent
    rotation that mixes axes whose lengths its symmetry does not tie (the
    length scaling would then not preserve S; see the module docstring).
    """
    parent = [np.asarray(r, dtype=np.int64) for r in parent_rotations]
    keys = {tuple(r.ravel()) for r in parent}
    child = []
    for r in child_rotations:
        rr = np.asarray([[float(v) for v in row] for row in r], dtype=np.float64)
        ri = np.rint(rr).astype(np.int64)
        exact = all(Fraction(v).denominator == 1 for row in r for v in row)
        if not exact or tuple(ri.ravel()) not in keys:
            raise ValueError(
                "strain_basis(): a rotation of the child group, carried into the "
                f"parent's basis, is {rr.tolist()}, which is not a rotation of the "
                "parent's point group: the child is not a subgroup of this parent "
                "under this transform")
        child.append(ri)
    # the parent's invariant metric rows, built once: every pair below asks the
    # same question of the same group (it was 0.24 s a call, rebuilt per pair)
    tied_rows = invariant_metric_basis(parent)
    for r in parent:
        for i, j in product(range(3), repeat=2):
            if i != j and r[i, j] != 0 and not _axes_tied(i, j, tied_rows):
                raise ValueError(
                    f"strain_basis(): the parent rotation {r.tolist()} mixes axes "
                    f"{'abc'[i]} and {'abc'[j]}, whose lengths its symmetry does "
                    "not make equal, so the strain cannot be scaled by the "
                    "parent's lengths; state the parent in a tabulated setting")
    invariant = invariant_metric_basis(child)
    if len(invariant) == 0:
        return np.zeros((0, 3, 3))
    # the combinations c of the H-invariant rows that the parent average kills
    images = [_reynolds(parent, row) for row in invariant]
    rows = [[images[t][q] for t in range(len(invariant))] for q in range(6)]
    coeffs = _nullspace_int(rows, len(invariant))
    if len(coeffs) == 0:
        return np.zeros((0, 3, 3))
    exact = [np.array(_sym(c @ invariant), dtype=np.float64) for c in coeffs]
    frame = _normalised_frame(fixed_angles or {})
    inv = np.linalg.inv(frame)
    out: list[np.ndarray] = []
    for d in exact:
        # Gram–Schmidt in the Cartesian frame, E_cart = N⁻ᵀ·E·N⁻¹
        e = d.copy()
        for q in out:
            e = e - _inner(inv, e, q) * q
        e = e / np.sqrt(_inner(inv, e, e))
        flat = e[[i for i, _ in _VOIGT], [j for _, j in _VOIGT]]
        first = flat[np.abs(flat) > 1e-12][0]
        out.append(e if first > 0 else -e)
    return np.array(out)


def _axes_tied(i: int, j: int, basis) -> bool:
    """Whether the point group maps axis i onto ±axis j (so their lengths tie).

    ``basis`` is the group's ``invariant_metric_basis``.
    """
    # an axis is carried onto a combination of others by some rotation; when
    # the group makes |a_i| = |a_j| by symmetry, the metric's invariant
    # subspace has G_ii = G_jj on every row
    return bool(np.all(basis[:, i] == basis[:, j]))


def _inner(inv, e1, e2) -> float:
    a = inv.T @ e1 @ inv
    b = inv.T @ e2 @ inv
    return float(np.sum(a * b))


def _normalised_frame(fixed_angles) -> np.ndarray:
    """M·L⁻¹ at unit lengths, the parent's fixed angles and 90° for a free one."""
    from .adp import cartesian_basis

    angles = [float(fixed_angles.get(n, 90.0)) for n in ("alpha", "beta", "gamma")]
    return np.asarray(cartesian_basis(1.0, 1.0, 1.0, *angles), dtype=np.float64)


def child_metric(parent_cell, p_matrix, strains=None, basis=None) -> np.ndarray:
    """G′ = Pᵀ·(G_parent + 2·L·E·L)·P, numpy, angles in degrees.

    With no strain (``strains`` ``None`` or all zero) the sum adds an exact
    zero, so G′ is bit-for-bit what ``magnetic_supercell`` has always built
    from the parent's cell.
    """
    from .lattice import direct_metric_tensor

    g = np.asarray(direct_metric_tensor(*(float(v) for v in parent_cell)),
                   dtype=np.float64)
    if strains is not None and len(strains):
        lengths = np.asarray([float(v) for v in parent_cell[:3]], dtype=np.float64)
        e = np.tensordot(np.asarray(strains, dtype=np.float64), basis, axes=1)
        g = g + 2.0 * np.outer(lengths, lengths) * e
    p = np.asarray(p_matrix, dtype=np.float64)
    return p.T @ g @ p


def strain_amplitudes(parent_cell, p_matrix, g_child, basis, fixed_angles=None
                      ) -> tuple[np.ndarray, float]:
    """The inverse of :func:`child_metric`: (strain amplitudes, residual).

    Reads E = (P⁻ᵀ·G′·P⁻¹ − G_parent) / (2·L·Lᵀ) off the child's metric
    ``g_child`` and projects it on ``basis`` (``strain_basis``'s rows) in the
    parent's Cartesian frame, where the basis is orthonormal, so
    ``child_metric(parent_cell, p_matrix, amplitudes, basis)`` gives
    ``g_child`` back.  ``fixed_angles`` is the one :func:`strain_basis` was
    given (the parent's ``cell_constraints``): the projection is orthonormal
    only in that frame.  The residual is the largest entry of the part of E
    the basis does not span, dimensionless; a child metric its group allows
    leaves rounding only, so the caller judges it against its own tolerance.
    The amplitudes are the Γ-point strain order parameters, polar symmetrised
    second-rank tensors (Campbell, Stokes, Tanner & Hatch 2006, *J. Appl.
    Cryst.* 39, 607, § 4.5, p. 611); the split of the metric they rest on is
    the module docstring's.

    The likeliest misuse is to read the amplitudes and not the residual: a
    child metric the basis cannot reach (a strain the child's group forbids, a
    ``fixed_angles`` other than the basis was built with, a parent cell other
    than the child was built on) still returns amplitudes, the projection of
    a strain they do not reproduce.  Refuses a singular ``p_matrix``.
    """
    from .lattice import direct_metric_tensor

    p = np.asarray(p_matrix, dtype=np.float64)
    if p.shape != (3, 3) or np.linalg.det(p) == 0.0:
        raise ValueError(
            f"strain_amplitudes(): p_matrix must be a non-singular 3x3 matrix, got "
            f"{p.tolist()}")
    g_parent = np.asarray(direct_metric_tensor(*(float(v) for v in parent_cell)),
                          dtype=np.float64)
    inv = np.linalg.inv(p)
    lengths = np.sqrt(np.diag(g_parent))
    strain = ((inv.T @ np.asarray(g_child, dtype=np.float64) @ inv - g_parent)
              / (2.0 * np.outer(lengths, lengths)))
    frame = np.linalg.inv(_normalised_frame(fixed_angles or {}))
    amplitudes = np.array([_inner(frame, strain, e) for e in basis])
    left = strain - (np.tensordot(amplitudes, basis, axes=1) if len(basis) else 0.0)
    return amplitudes, float(np.abs(left).max())


def cell_from_metric(g) -> tuple[float, ...]:
    """(a, b, c, α, β, γ) of a direct metric, the cosines snapped (degrees).

    The *cosine* is snapped onto the exact values a lattice symmetry can force
    (0, ±½) within :data:`COSINE_SNAP`: a hexagonal γ comes out of
    ``arccos(-0.5000000000000001)`` as 119.999999999999986, and a cell whose γ
    is not 120 is a cell whose space-group constraint the refinement has to
    re-impose.  The snap is far below any physical departure and far above the
    rounding it removes.
    """
    g = np.asarray(g, dtype=np.float64)
    lengths = np.sqrt(np.diag(g))
    angles = []
    for i, j in ((1, 2), (0, 2), (0, 1)):
        cosine = float(g[i, j] / (lengths[i] * lengths[j]))
        for exact in (0.0, 0.5, -0.5):
            if abs(cosine - exact) <= COSINE_SNAP:
                cosine = exact
                break
        angles.append(float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))))
    return (float(lengths[0]), float(lengths[1]), float(lengths[2]), *angles)


# --------------------------------------------------------------------------
# a cell stated for a group, read as that group's
# --------------------------------------------------------------------------

#: Largest departure of a metric from invariance under its group that is
#: round-off and not a stated cell: max over the group's rotations of
#: |RᵀGR − G|_ij / √(G_ii·G_jj), each element against its own axes so a long
#: axis does not hide a short one's drift.  A metric this close is left as it
#: is (an exact parent stays bit-identical, and a second reading moves
#: nothing), and :func:`~rietx.crystallography.magnetic.isotropy.
#: structure_factors` refuses a lattice past it.  Measured: ``compatible_cell``
#: over every tabulated setting sits within 7.1e-16 of invariance and every
#: cell :func:`read_stated_cell` returns within 1.7e-14, while the first
#: absence count to move on a drifted long cell needs 1.7e-9 (P n m a,
#: P 6₃/m m c, P 4/m m m with a 30 Å axis); the bound sits between, see
#: ``tests/test_stated_parent_cell.py``.
METRIC_ROUNDOFF = 1e-12

_CELL_NAMES = ("a", "b", "c", "alpha", "beta", "gamma")


def metric_drift(g, rotations) -> float:
    """How far a metric is from invariance under ``rotations``: max |RᵀGR − G|_ij / √(G_ii·G_jj).

    ``rotations`` act on fractional coordinates (x′ = R·x), so a length is kept
    when RᵀGR = G (:func:`invariant_metric_basis`).  Each element is measured
    against its own two axes, so the drift of a 3 Å axis is not read against
    a 30 Å one.
    """
    g = np.asarray(g, dtype=np.float64)
    diag = np.sqrt(np.diag(g))
    norm = np.outer(diag, diag)
    worst = 0.0
    for r in rotations:
        r = np.asarray(r, dtype=np.float64)
        worst = max(worst, float(np.max(np.abs(r.T @ g @ r - g) / norm)))
    return worst


def metric_from_cell(cell) -> np.ndarray:
    """The direct metric of (a, b, c, α, β, γ), Å and degrees."""
    a, b, c, al, be, ga = (float(v) for v in cell)
    ca, cb, cg = (math.cos(math.radians(v)) for v in (al, be, ga))
    return np.array([[a * a, a * b * cg, a * c * cb],
                     [a * b * cg, b * b, b * c * ca],
                     [a * c * cb, b * c * ca, c * c]], dtype=np.float64)


def _cell_of(g) -> tuple[float, ...]:
    """(a, b, c, α, β, γ) of a metric as it stands, no cosine snapped."""
    g = np.asarray(g, dtype=np.float64)
    lengths = np.sqrt(np.diag(g))
    angles = (float(np.degrees(np.arccos(np.clip(g[i, j] / (lengths[i] * lengths[j]), -1, 1))))
              for i, j in ((1, 2), (0, 2), (0, 1)))
    return (*(float(v) for v in lengths), *angles)


@dataclass(frozen=True)
class CellReading:
    """How a cell stated for a group was read as that group's, and by how much it moved.

    rietx reads a stated parent cell one way: inside the parameter
    table's band (:data:`~rietx.crystallography.symmetry.SYMMETRY_LENGTH_RTOL`,
    :data:`~rietx.crystallography.symmetry.SYMMETRY_ANGLE_TOL_DEG`) the group's
    metric is imposed, and past it the cell is refused.  ``how`` says which
    imposition was used:

    * ``"ties"``: a group named by a symbol, read as its parameter table reads
      it: a tied length set to its source, a symmetry-fixed angle to its value.
    * ``"projection"``: a group stated by an operation list, read as the
      Reynolds average ⟨RᵀGR⟩ over its rotations, the nearest metric the list
      leaves invariant, which needs no symbol.
    * ``"unchanged"``: the cell was invariant to round-off
      (:data:`METRIC_ROUNDOFF`) and is kept as stated, bit for bit.

    ``stated`` and ``read`` are (a, b, c, α, β, γ) in Å and degrees.
    :attr:`moves` gives each parameter's move in the unit its tolerance is
    stated in: relative for a length, degrees for an angle.  One lattice stated
    by its symbol and by its own operation list is accepted and refused alike,
    and the two cells read differ by at most the drift, each reported here.
    """

    how: str
    stated: tuple[float, float, float, float, float, float]
    read: tuple[float, float, float, float, float, float]

    @property
    def moves(self) -> dict[str, float]:
        """Each parameter's move: (read − stated)/stated for a length, read − stated (°) for an angle."""
        out = {}
        for i, name in enumerate(_CELL_NAMES):
            before, after = self.stated[i], self.read[i]
            out[name] = (after - before) / before if i < 3 else after - before
        return out

    @property
    def moved(self) -> bool:
        """Whether any parameter was moved."""
        return self.how != "unchanged" and any(v != 0.0 for v in self.moves.values())

    def __str__(self) -> str:
        if not self.moved:
            return "the stated cell was kept as stated: its group's metric already held"
        how = ("its group's ties and fixed angles imposed" if self.how == "ties"
               else "the Reynolds average over its operations imposed")
        parts = [f"{name} {move:+.3g}" + ("" if i < 3 else "°")
                 for i, (name, move) in enumerate(self.moves.items()) if move != 0.0]
        return (f"the stated cell was read with {how}: " + ", ".join(parts)
                + " (lengths relative, angles in degrees)")


def read_stated_cell(group, cell, *, where: str) -> tuple[np.ndarray, CellReading]:
    """A cell stated for ``group``, read as that group's: (metric, :class:`CellReading`).

    ``cell`` is (a, b, c, α, β, γ) in Å and degrees.  ``where`` names the cell
    in a refusal (``"parent.cell"``, ``"cell="``).

    The acceptance band is the parameter table's, read the way the table reads
    a phase of this group (:func:`~rietx.crystallography.symmetry.
    check_cell_angles`, :func:`~rietx.crystallography.symmetry.check_cell_ties`
    on its constraints).  A group stated by an operation list is read through
    the same constraints, those of its closest tabulated setting
    (:attr:`~rietx.crystallography.symmetry.OperatorGroup.closest_type`), so a
    lattice stated by a symbol and by that symbol's own operation list is
    accepted and refused alike, at every drift.  An operation list whose axes
    have no tabulated setting has no symbol to agree with and no table that
    reads it; its band is stated on its operations instead: every cell length
    within ``SYMMETRY_LENGTH_RTOL`` (relative) of the length of its image under
    each operation, and every angle within ``SYMMETRY_ANGLE_TOL_DEG`` of the
    projected cell's.  Past the band a ``ValueError`` names the parameter, the
    size and the fix.

    Inside the band the group's metric is imposed (:class:`CellReading` says
    how) unless the cell is already invariant to :data:`METRIC_ROUNDOFF`, and
    the move is returned with the metric.  Rule 1's first kind: no competent
    refiner reads a cubic cell typed with a 1e-7 disagreement as non-cubic,
    and the move is recorded with its size.
    """
    from .symmetry import (
        SYMMETRY_ANGLE_TOL_DEG,
        SYMMETRY_LENGTH_RTOL,
        OperatorGroup,
        _closest_type,
        cell_constraints,
        check_cell_angles,
        check_cell_ties,
    )

    stated = tuple(float(v) for v in cell)
    values = dict(zip(_CELL_NAMES, stated, strict=True))
    g = metric_from_cell(stated)
    rotations = rotations_of(group)
    listed = isinstance(group, OperatorGroup)
    if not listed or _closest_type(group.xyz) is not None:
        check_cell_angles(group, {n: values[n] for n in ("alpha", "beta", "gamma")})
        check_cell_ties(group, values, prefix=where.rstrip("=") or None)
    else:
        _check_list_band(group, rotations, g, reynolds_average(g, rotations), stated, where,
                         SYMMETRY_LENGTH_RTOL, SYMMETRY_ANGLE_TOL_DEG)
    if metric_drift(g, rotations) <= METRIC_ROUNDOFF:
        return g, CellReading("unchanged", stated, stated)
    if listed:
        projected = reynolds_average(g, rotations)
        return projected, CellReading("projection", stated, _cell_of(projected))
    cons = cell_constraints(group)
    for name, src in cons.ties.items():
        values[name] = values[src]
    values.update({n: float(v) for n, v in cons.fixed_angles.items()})
    tied = tuple(values[n] for n in _CELL_NAMES)
    read = metric_from_cell(tied)
    left = metric_drift(read, rotations)
    if left > METRIC_ROUNDOFF:  # pragma: no cover - cell_constraints spans every setting's metric
        raise RuntimeError(
            f"{getattr(group, 'xhm', lambda: str(group))()!r}: its ties and fixed angles leave "
            f"the metric {left:.3g} from "
            f"invariance under its operations; cell_constraints does not span this setting's "
            f"metric, which is a bug")
    return read, CellReading("ties", stated, tied)


def reynolds_average(g, rotations) -> np.ndarray:
    """⟨RᵀGR⟩ over ``rotations``: the nearest metric they leave invariant (a projection)."""
    g = np.asarray(g, dtype=np.float64)
    mats = [np.asarray(r, dtype=np.float64) for r in rotations]
    return sum(r.T @ g @ r for r in mats) / len(mats)


def _check_list_band(group, rotations, g, projected, stated, where, length_rtol,
                     angle_tol) -> None:
    """The band of an operation list whose axes have no tabulated setting (see :func:`read_stated_cell`)."""
    lengths = np.sqrt(np.diag(g))
    for r in rotations:
        r = np.asarray(r, dtype=np.float64)
        image = np.sqrt(np.diag(r.T @ g @ r))
        off = np.abs(image - lengths) / lengths
        i = int(np.argmax(off))
        if off[i] > length_rtol:
            raise ValueError(
                f"the operations of {group.xhm()!r} carry {where.rstrip('=')} axis "
                f"{_CELL_NAMES[i]} onto a vector of length {image[i]:.8g} Å, but the cell "
                f"states {_CELL_NAMES[i]} = {lengths[i]:.8g} Å, off by {off[i]:.3g} relative, "
                f"{length_rtol:g} allowed. State a cell its operations leave unchanged.")
    projected = _cell_of(projected)
    for i in range(3, 6):
        off = abs(projected[i] - stated[i])
        if off > angle_tol:
            raise ValueError(
                f"the operations of {group.xhm()!r} put {where.rstrip('=')} "
                f"{_CELL_NAMES[i]} at {projected[i]:.8g}°, but the cell states "
                f"{stated[i]:.8g}°, off by {off:.6g}°, {angle_tol:g}° allowed. State a cell "
                f"its operations leave unchanged.")
