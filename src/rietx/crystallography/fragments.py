"""Molecular fragments: a rigid-body template, its declared bonds and its body frame.

A rigid body (WP-1802, the second rung of rigid-bodies; issue #561) refines a
*template* as a whole: a set of atoms at Cartesian positions in Å.  This module
holds the template and one way of making it, and nothing of the refinement: no
orientation, no schema, no parameter table.

**The template's frame is its own.**  Coordinates are Å in the fragment's own
Cartesian frame and nothing here refers to a cell.  How a body's frame sits in
a crystal's is the frame contract WP-1803 decides; this module assumes nothing
about it.

**Bonds are declared, never perceived** (WP-1319's rule).  A coordinate-only
source cannot tell an aromatic ring from a chain of the same shape, so no
function here infers a bond from a distance.  ``Fragment.bonds`` is what the
caller declared: ``None`` when nothing was declared, a tuple of index pairs
otherwise, possibly empty.  :func:`from_zmatrix` takes its bonds as an
argument too, because a Z-matrix line's distance reference is a construction
choice and is not always a bond (a hydrogen may be placed from a dummy point).

**The body frame** (:meth:`Fragment.body_frame`) is fragment-internal: its
origin is the centroid, the point the body rotates about, and its axes are the
template's own.  It carries the rotations that move the fragment.  A rotation
about the unit axis n moves the fragment iff nᵀ·I·n > 0, where
I = Σᵢ (|rᵢ|²·𝟙 − rᵢ·rᵢᵀ) is the inertia tensor about the centroid with unit
weights.  Any positive weights give the same null space, so masses are not
needed, and the number of rotational degrees of freedom is rank(I): none for
one atom, two for a linear fragment (rotation about its own axis moves
nothing), three otherwise.  A near-linear fragment is counted by
:data:`INERTIA_RANK_TOL`.

**The Z-matrix** (:func:`from_zmatrix`) puts the first atom at the origin and
the second on +z.  The third is placed in the **x–z plane, on the x ≥ 0
side**.  The convention has to be chosen because the TOPAS Technical Reference
states it two ways: the x–z plane in § 10.22.7 (Coelho 2015, *TOPAS-Academic
V6 Technical Reference*, printed p. 103) and the x–y plane at the ``z_matrix``
keyword (printed p. 139).  The x–y reading cannot hold in general: the plane
of the first three atoms contains the first two, which lie on the z axis, and
the x–y plane does not contain the second, so a third atom lies in it only
for particular distances and angles.  The x ≥ 0 side is this module's choice.
``tests/test_fragments.py`` pins both.

**The dihedral sign.**  For a line "A bonded to B, at an angle to C, at a
dihedral to D", A's half-plane about the line B–C is D's half-plane rotated by
+φ, right-handed about the direction C → B (the keyword's rule, printed
p. 139).  This is the usual A–B–C–D torsion sign: positive when, looking from
B to C, the bond B–A turns clockwise onto C–D.  ``tests/test_fragments.py``
pins it on a hand-worked point.

**Collinearity.**  A dihedral is undefined when the three reference atoms B,
C and D lie on a line, because D then defines no half-plane about B–C.
:func:`from_zmatrix` refuses such a line and names the three atoms.  A bond
angle of 0° or 180° (A on the line B–C) is not refused: A is placed uniquely
and only its dihedral is inert, so from the fourth line on a line with
an angle of exactly 0° or 180° skips the collinearity check and ignores its
dihedral (acetylene needs no dummy).  An angle near but not at 0° or 180°
still needs a non-collinear B, C, D.  A dummy point (species :data:`DUMMY`) off the
line resolves a collinear triple; dummies are placed and then removed from the
returned fragment.

**The placement and its tangent** (WP-1814).  :func:`from_zmatrix` places
through :func:`zmatrix_points`, which takes the references and the internal
coordinates apart and also returns ∂(positions)/∂(internals) exactly: each
placement's six partials in closed form (:func:`_place_partials`), chained
forward through the lines in order.  :func:`zmatrix_reach` reads off the
references which lines each line's internals can move.  Nothing here refines:
the parameters, their paths and their composition with a body's pose are the
rigid-body table's.

**Writing a Z-matrix** (:func:`to_zmatrix`) is the reverse: each line's
internal coordinates are measured off the positions in the convention above,
so :func:`from_zmatrix` rebuilds the fragment up to a rigid motion (never its
mirror image) when the writer chose the references.  The reference atoms are a
construction choice, the caller's when given; otherwise each line's b is the
nearest earlier atom among those *declared* bonded to it, else the nearest
earlier atom.  c and d are the pair of earlier atoms that puts B, C, D
furthest from a line (the largest sine at C), because a nearly collinear
reference triple makes the dihedral's half-plane ill-conditioned; a triple
that the 0°/180° writes below put on one line is never chosen, whatever its
sine at C (the write judged it at B); exact ties
go to atoms declared bonded, then to nearer ones.  Distance only orders the
candidates; it declares no bond.  An atom on its reference line B–C (sine
under :data:`COLLINEAR_TOL`) is written at exactly 0° or 180° with an inert
dihedral, which is how :func:`from_zmatrix` accepts it, so a linear molecule
writes and reads back without a dummy; the write moves that atom by at most
r·:data:`COLLINEAR_TOL` (r its distance to B).  That small move is what an
ill-conditioned triple magnifies: a triple whose sine at C is s turns the
dihedral's half-plane by the move over |CD|·s, so near a sine of 1e-6 the atom
lands tenths of an ångström away, or on the other side of a plane.  Lines
measured off positions are therefore placed again, and one that puts an atom
more than :data:`ZMATRIX_REBUILD_TOL` from its place is refused naming its
triple (:func:`check_placement`, which
:func:`~rietx.crystallography.bodies.zmatrix_body_from_atoms` calls too).  The
test is on the positions and not on the triple's angle, because a nearly
collinear triple with no moved atom behind it still places its atom to
rounding.  The writer adds no dummy: an atom off
a line on which every earlier atom lies has no dihedral reference and is
refused, and putting an off-line atom earlier in the order resolves it.

**XYZ** (:func:`from_xyz`, :func:`read_xyz`) is the bare molecular format:
an atom count, a comment line, then one line per atom holding its element and
its Cartesian coordinates in Å.  It states nothing else (no cell, no bond, no
bond order, no symmetry), so a fragment read from it declares the bonds its
caller passes and no others, and a coordinate-only file is untrusted for an
aromatic or multiple-bond body until those are declared.  One frame is read;
a file holding several is refused rather than cut.

**SMILES** (:func:`from_smiles`) needs RDKit, the optional extra
``rietx[smiles]`` (BSD-3; issue #1617), and refuses without it before any work,
naming the extra.  A SMILES string states the molecule's graph, so its bonds
*are* declared: the fragment carries every bond the string (with its
hydrogens) states, and none is perceived from the positions.  Bond orders,
aromaticity and formal charges stay in the string: a :class:`Fragment` has no
field for them, and a species is the element (an isotope label kept, ``[2H]``
is ``2H``), as :func:`from_xyz` stores it.  The positions are one 3-D
embedding: ETKDG v3 distance geometry (Riniker & Landrum 2015, *J. Chem. Inf.
Model.* **55**, 2562; Wang, Witek, Landrum & Riniker 2020, *J. Chem. Inf.
Model.* **60**, 2044) from the caller's seed, then the caller's force-field
minimisation: MMFF94 (Halgren 1996, *J. Comput. Chem.* **17**, 490), MMFF94s,
its variant for time-averaged geometries such as a crystal's (Halgren 1999,
*J. Comput. Chem.* **20**, 720), UFF (Rappé et al. 1992, *J. Am. Chem. Soc.*
**114**, 10024), or none.  Three choices the string does not settle are left
to the caller, since competent users differ on each: which force field, as
above; whether the template keeps its hydrogens (an X-ray body usually does
not, a neutron one does; they are always embedded, since the heavy atoms'
geometry depends on them); and the configuration of a stereocentre or a
double bond, which the string must assign (a seed would pick one in silence,
and no later refinement of a rigid body can invert it).

Internal: nothing here is exported from ``rietx.crystallography`` or
``rietx``.  Lengths are in Å and the Z-matrix's angles and dihedrals, which a
caller types, in degrees.
"""

from __future__ import annotations

import functools
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import gemmi
import numpy as np

#: The Z-matrix species of a dummy point: placed, used as a reference, then
#: removed (module docstring, "Collinearity").
DUMMY: str = "X"

#: Below this sine of the angle at C between C→B and C→D, a Z-matrix line's
#: reference triple B, C, D is collinear.  A 15-digit template leaves ~1e-15 of
#: rounding in the dihedral's reference direction; at a sine of 1e-6 that
#: direction is still good to ~1e-9 rad, and a real reference triple bent by
#: less than 2e-4° is a typing error, not a geometry.
COLLINEAR_TOL: float = 1e-6

#: A refined Z-matrix bond length stops this far (Å) above 0, where
#: :func:`zmatrix_points` refuses a line (r ≤ 0), so a step that lands on the
#: box's edge, as the default LM driver's does, still places every line.  A
#: bond this short is no geometry, and its angle and dihedral columns are
#: near zero too; the value is the March-Dollase floor's (``MARCH_R_MIN``).
ZMATRIX_R_FLOOR: float = 1e-6

#: A refined Z-matrix angle stops this many degrees short of 0° and 180°,
#: where a later line that takes this line as a reference triple finds it
#: collinear.  It is the angle whose sine is twice :data:`COLLINEAR_TOL`, so
#: a triple whose bend is this line's angle clears the collinearity test with
#: a factor of two.  A line that is exactly on the line (0° or 180°) at its
#: anchor stays there: its angle is not refined.
ZMATRIX_ANGLE_EDGE: float = math.degrees(2.0 * COLLINEAR_TOL)

#: Lines measured off a set of positions must put every atom back within this
#: (Å), or its reference triple is refused.  The 0°/180° write moves an atom
#: ~r·:data:`COLLINEAR_TOL`, 1-2e-6 Å, and a triple at sine s magnifies that by
#: about 1/s, so the refusal starts near s = 1e-2, a triple within about half a
#: degree of a line.  Measured on random fragments, a sound triple (s > 0.1)
#: put atoms within 7e-6 Å (10 011) and the writer's own choice within 6e-6 Å
#: (6084).  A coordinate typed to three decimals in Å is already off by up to
#: 5e-4 Å, five times this.
ZMATRIX_REBUILD_TOL: float = 1e-4

# zmatrix_points' remedy for a collinear reference triple, which to_zmatrix,
# refusing dummies, replaces with its own
_DUMMY_ADVICE = f"insert a dummy atom (species {DUMMY!r}) off the line"

#: An eigenvalue of the inertia tensor below this fraction of the largest is a
#: null rotation.  I's eigenvalues scale as the squared distance from an axis,
#: so 1e-6 counts a fragment as linear when its atoms sit within ~1e-3 of its
#: size from one line: a 4-decimal rounding of a linear molecule stays
#: linear, and a triatomic bent by 1° does not.
INERTIA_RANK_TOL: float = 1e-6

#: The largest eigenvalue (Å²) below which the atoms coincide: no rotation DOF.
_COINCIDENT_A2 = 1e-20

# XYZ tokens: an ASCII count or atomic number, a plain decimal coordinate
# (no nan/inf, no underscores, no Fortran D exponent), and the letters a
# symbol may have
_DIGITS = re.compile(r"[0-9]+")
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_SYMBOL = re.compile(r"[A-Za-z]{1,2}")


@dataclass(frozen=True, eq=False)
class BodyFrame:
    """A fragment's own frame: origin at the centroid, the template's axes.

    ``rotation_axes`` holds orthonormal rows spanning the rotations that move
    the fragment: shape (0, 3) for one atom, (2, 3) for a linear fragment
    (the plane perpendicular to its axis), and the identity for any other,
    since every axis then moves it.  Both arrays are read-only.
    """

    origin: np.ndarray         # (3,) Å, in the template's frame
    rotation_axes: np.ndarray  # (k, 3), orthonormal rows

    @property
    def rotation_dofs(self) -> int:
        """The number of rotational degrees of freedom: 0, 2 or 3."""
        return int(self.rotation_axes.shape[0])


@dataclass(frozen=True, eq=False)
class Fragment:
    """A rigid-body template: species, Cartesian positions in Å, declared bonds.

    ``xyz`` is in the fragment's own frame (module docstring) and is stored
    read-only.  ``bonds`` is ``None`` when none were declared, and a tuple of
    index pairs (i < j) otherwise, possibly empty; it is never inferred from
    the positions.
    """

    species: tuple[str, ...]
    xyz: np.ndarray  # (n, 3) float64, Å
    bonds: tuple[tuple[int, int], ...] | None = None

    def __post_init__(self):
        if isinstance(self.species, str):
            raise ValueError(f"species {self.species!r} is one string; pass a "
                             f"sequence with one species per atom")
        species = tuple(str(s) for s in self.species)
        # the shape is the caller's, read before anything is reshaped: a
        # transposed (3, n) array has 3n elements too
        xyz = np.array(self.xyz, dtype=np.float64)
        if not species and xyz.size == 0:
            xyz = np.zeros((0, 3))
        if xyz.shape != (len(species), 3):
            raise ValueError(f"xyz has shape {np.shape(self.xyz)}; expected "
                             f"({len(species)}, 3), one row per species")
        if not np.all(np.isfinite(xyz)):
            raise ValueError("xyz holds a non-finite coordinate")
        if any(not s for s in species):
            raise ValueError("a species is empty")
        xyz.setflags(write=False)
        bonds = self.bonds
        if bonds is not None:
            norm = []
            for pair in bonds:
                i, j = _bond_indices(pair)
                if i == j or not (0 <= i < len(species) and 0 <= j < len(species)):
                    raise ValueError(f"bond {tuple(pair)} does not join two "
                                     f"distinct atoms of {len(species)}")
                norm.append((min(i, j), max(i, j)))
            if len(set(norm)) != len(norm):
                raise ValueError("a bond is listed twice")
            bonds = tuple(norm)
        object.__setattr__(self, "species", species)
        object.__setattr__(self, "xyz", xyz)
        object.__setattr__(self, "bonds", bonds)

    def __len__(self) -> int:
        return len(self.species)

    def centroid(self) -> np.ndarray:
        """Unweighted mean position (Å)."""
        return self.xyz.mean(axis=0)

    def body_frame(self, *, tol: float = INERTIA_RANK_TOL) -> BodyFrame:
        """The fragment's body frame and its rotation DOFs (module docstring).

        The rotation axes are the eigenvectors of :func:`inertia_tensor` whose
        eigenvalue exceeds ``tol`` × the largest; where all three do, the
        template's own axes are returned instead of an eigenbasis, which is
        arbitrary within a degenerate eigenvalue.
        """
        origin = self.centroid() if len(self) else np.zeros(3)
        w, v = np.linalg.eigh(inertia_tensor(self.xyz))
        top = float(w[-1]) if len(self) else 0.0
        if top <= _COINCIDENT_A2:
            axes = np.zeros((0, 3))
        else:
            moving = w > tol * top
            axes = np.eye(3) if moving.all() else v[:, moving].T.copy()
        origin = np.array(origin, dtype=np.float64)
        origin.setflags(write=False)
        axes.setflags(write=False)
        return BodyFrame(origin, axes)


def _bond_indices(pair) -> tuple[int, int]:
    """A declared bond's two indices, refusing a non-integer (as a Z-matrix
    reference is refused) rather than truncating it."""
    pair = tuple(pair)
    if len(pair) != 2 or any(isinstance(k, bool) or int(k) != k for k in pair):
        raise ValueError(f"bond {pair} must be two integer atom indices")
    return int(pair[0]), int(pair[1])


def inertia_tensor(xyz) -> np.ndarray:
    """Σᵢ (|rᵢ|²·𝟙 − rᵢ·rᵢᵀ) about the centroid, unit weights (Å²)."""
    r = np.asarray(xyz, dtype=np.float64).reshape(-1, 3)
    if len(r) == 0:
        return np.zeros((3, 3))
    r = r - r.mean(axis=0)
    s = r.T @ r
    return np.trace(s) * np.eye(3) - s


def rotation_dof_count(fragment: Fragment, *, tol: float = INERTIA_RANK_TOL) -> int:
    """Rotational DOFs of a rigid ``fragment``: 0 (atom), 2 (linear) or 3.

    The rank of its inertia tensor (:meth:`Fragment.body_frame`); a body's
    origin adds three translations on a general position.
    """
    return fragment.body_frame(tol=tol).rotation_dofs


# --- Z-matrix → Cartesian ----------------------------------------------------


def _unit(v):
    return v / np.linalg.norm(v)


def _place(b, c, d, r, angle_deg, dihedral_deg):
    """A at distance r from B, angle A–B–C, dihedral A–B–C–D (module docstring).

    With û = (B − C)/|B − C| (the thumb, C → B) and p̂ the unit part of D − C
    perpendicular to û, the new atom is
    B + r·(−cos θ·û + sin θ·(cos φ·p̂ + sin φ·û × p̂)).
    """
    u = _unit(b - c)
    p = d - c
    p = _unit(p - (p @ u) * u)
    th = math.radians(angle_deg)
    ph = math.radians(dihedral_deg)
    return b + r * (-math.cos(th) * u
                    + math.sin(th) * (math.cos(ph) * p + math.sin(ph) * np.cross(u, p)))


def _place_partials(b, c, d, r, angle_deg, dihedral_deg):
    """The six partials of :func:`_place`, in closed form.

    Returns ∂A/∂B, ∂A/∂C, ∂A/∂D (3 × 3 each), then ∂A/∂r (per Å), ∂A/∂θ and
    ∂A/∂φ (3-vectors, **per degree**: θ and φ are typed in degrees, so each
    carries π/180).  With L = |B − C|, û = (B − C)/L, w = D − C,
    w⊥ = w − (w·û)û, p̂ = w⊥/|w⊥|, n̂ = û × p̂ and
    g = −cos θ·û + sin θ·(cos φ·p̂ + sin φ·n̂), so that A = B + r·g:

    * dû = (𝟙 − ûûᵀ)(dB − dC)/L;
    * dw⊥ = (𝟙 − ûûᵀ)·dw − (ûwᵀ + (w·û)𝟙)·dû, with dw = dD − dC;
    * dp̂ = (𝟙 − p̂p̂ᵀ)·dw⊥/|w⊥| and dn̂ = dû × p̂ + û × dp̂;
    * dA = dB + r·(−cos θ·dû + sin θ·(cos φ·dp̂ + sin φ·dn̂)) + g·dr
      + r·(sin θ·û + cos θ·(cos φ·p̂ + sin φ·n̂))·dθ
      + r·sin θ·(−sin φ·p̂ + cos φ·n̂)·dφ.
    """
    eye = np.eye(3)
    v = b - c
    length = float(np.linalg.norm(v))
    u = v / length
    w = d - c
    wp = w - (w @ u) * u
    wlen = float(np.linalg.norm(wp))
    p = wp / wlen
    n = np.cross(u, p)
    th = math.radians(angle_deg)
    ph = math.radians(dihedral_deg)
    ct, st, cp, sp = math.cos(th), math.sin(th), math.cos(ph), math.sin(ph)
    pu = eye - np.outer(u, u)
    pp = eye - np.outer(p, p)
    lift = (w @ u) * eye + np.outer(u, w)
    # dû/dB = Pu/L, dû/dC = −Pu/L, dû/dD = 0; dw/dB = 0, dw/dC = −1, dw/dD = 1
    du_db = pu / length
    out = []
    for du, dw in ((du_db, np.zeros((3, 3))), (-du_db, -eye), (np.zeros((3, 3)), eye)):
        dp = pp @ (pu @ dw - lift @ du) / wlen
        dn = np.cross(du.T, p).T + np.cross(u, dp.T).T
        out.append(r * (-ct * du + st * (cp * dp + sp * dn)))
    out[0] = out[0] + eye
    deg = math.radians(1.0)
    g = -ct * u + st * (cp * p + sp * n)
    d_r = g
    d_th = r * (st * u + ct * (cp * p + sp * n)) * deg
    d_ph = r * st * (-sp * p + cp * n) * deg
    return out[0], out[1], out[2], d_r, d_th, d_ph


def _collinear_sine(b, c, d) -> float:
    """sin of the angle at C between C→B and C→D; 0 when a length is 0."""
    cb, cd = b - c, d - c
    nb, nd = np.linalg.norm(cb), np.linalg.norm(cd)
    if nb == 0.0 or nd == 0.0:
        return 0.0
    return float(np.linalg.norm(np.cross(cb, cd)) / (nb * nd))


def proper_rotation(a, b):
    """The rotation R, never a reflection, that minimises Σ|R·aᵢ − bᵢ|².

    ``a`` and ``b`` are centred already.  Reference: W. Kabsch (1976), *Acta
    Cryst.* A32, 922-923, with the determinant's sign carried on the smallest
    singular vector (W. Kabsch (1978), *Acta Cryst.* A34, 827-828).
    """
    u, _, vt = np.linalg.svd(a.T @ b)
    flip = np.diag([1.0, 1.0, float(np.sign(np.linalg.det(vt.T @ u.T)))])
    return vt.T @ flip @ u.T


def check_placement(xyz, placed, refs: Sequence[Sequence[int]],
                    names: Sequence[str], *, who: str, advice: str) -> None:
    """Refuse lines that do not put the atoms they were measured from back.

    ``placed`` is :func:`zmatrix_points` of lines measured off ``xyz`` with the
    reference lines ``refs``.  The two sets are laid on each other by a rotation
    and a shift, and an atom more than :data:`ZMATRIX_REBUILD_TOL` from its
    place raises ``ValueError``.  Positions are compared and not distances: a
    dihedral half-plane that turns by 180° puts a mirror image down with every
    distance kept.  The line named is the first that breaks the fit of the
    lines up to it, so its own dihedral reference is what failed; the message
    says how far off a line its reference atoms are.  ``who`` opens the message
    and ``advice`` closes it.
    """
    x, y = np.asarray(xyz, dtype=np.float64), np.asarray(placed, dtype=np.float64)

    def off_place(n: int) -> float:
        a, b = y[:n] - y[:n].mean(axis=0), x[:n] - x[:n].mean(axis=0)
        moved = a @ proper_rotation(a, b).T - b
        return float(np.sqrt((moved * moved).sum(axis=1).max()))

    if len(x) == 0 or off_place(len(x)) <= ZMATRIX_REBUILD_TOL:
        return
    i = next((n for n in range(1, len(x) - 1)
              if off_place(n + 1) > ZMATRIX_REBUILD_TOL), len(x) - 1)
    triple = ", ".join(f"{k} ({names[k]})" for k in refs[i])
    message = (f"{who}: the lines up to {i} ({names[i]}) put an atom {off_place(i + 1):.2g} Å "
               f"from where it was measured. Line {i}'s reference atoms {triple}")
    if len(refs[i]) == 3:
        off = math.degrees(math.asin(min(1.0, _collinear_sine(*x[list(refs[i])]))))
        message += f" are {off:.2g}° off a line, too little to fix its dihedral"
    raise ValueError(f"{message}; {advice}")


def zmatrix_points(refs: Sequence[Sequence[int]], values: Sequence[Sequence[float]],
                   *, tangents: bool = False, names: Sequence[str] | None = None):
    """Every Z-matrix line's position, and with ``tangents`` its exact tangent.

    ``refs[i]`` holds line i's earlier reference lines and ``values[i]`` its
    internal coordinates: ``()`` and ``()`` for line 0, ``(b,)`` and ``(r,)``
    for line 1, ``(b, c)`` and ``(r, angle)`` for line 2, and ``(b, c, d)``
    and ``(r, angle, dihedral)`` from line 3 on (:func:`from_zmatrix` for the
    convention; r in Å, angles in degrees).  Every line is placed, a dummy
    included: dropping dummies is the caller's.  ``names`` (one per line)
    only labels the refusals.

    Returns the positions, (n, 3) in Å.  With ``tangents=True`` it returns
    ``(positions, tangent)``, the tangent ∂(position)/∂ζ of shape (m, n, 3),
    the column-first layout of the rigid-body block's twist tangents.  ζ lists
    every line's internals in line order, r then angle then dihedral, so line
    1 owns column 0, line 2 columns 1–2, and line i ≥ 3 columns 3i − 6 to
    3i − 4; columns are per Å for r and **per degree** for an angle or a
    dihedral.  The tangent is propagated forward through the placement
    recursion with the closed-form partials of each placement
    (:func:`_place_partials`): a line's tangent is its own internals' column
    plus the chain through its reference lines' tangents.  Where a length only
    carries a later line along its own bond, that line's partial is the bond's,
    written as such rather than summed down the chain (:func:`_carried_lines`).

    **At an angle of exactly 0° or 180°** (from line 3 on) the position is
    B − r·cos θ·û, whatever the dihedral, and the dihedral's column is zero.
    The angle sits at the edge of its domain [0, 180], so its column is the
    one-sided derivative inside it, which bends A into the half-plane the
    dihedral names; when B, C and D are collinear no angle other than the
    edge is admissible (any other is refused), and the angle's column is zero.

    Refusals (``ValueError``): a reference that is not an earlier line or
    names one line twice, r ≤ 0, an angle outside [0, 180], and a collinear
    reference triple B, C, D at an angle other than 0° or 180°
    (:data:`COLLINEAR_TOL`), named with its three lines.
    """
    if len(refs) != len(values):
        raise ValueError(f"{len(refs)} reference rows for {len(values)} value rows; "
                         f"pass one of each per Z-matrix line")
    n_lines = len(refs)
    if names is not None and len(names) != n_lines:
        raise ValueError(f"{len(names)} names for {n_lines} Z-matrix lines")

    def who(i):
        return f"Z-matrix line {i}" + ("" if names is None else f" ({names[i]})")

    def atom(k):
        return f"{k}" + ("" if names is None else f" ({names[k]})")

    m = sum(min(i, 3) for i in range(n_lines))
    pos = np.zeros((n_lines, 3))
    tan = np.zeros((m, n_lines, 3)) if tangents else None
    col = 0
    for i in range(n_lines):
        want = min(i, 3)
        ref = tuple(refs[i])
        val = tuple(values[i])
        if len(ref) != want or len(val) != want:
            raise ValueError(f"{who(i)} has {len(ref)} references and {len(val)} "
                             f"values; line {i} takes {want} of each")
        if any(isinstance(k, bool) or int(k) != k for k in ref):
            raise ValueError(f"{who(i)}: the atom references {list(ref)} must be "
                             f"integer line indices")
        ref = tuple(int(k) for k in ref)
        for k in ref:
            if not 0 <= k < i:
                raise ValueError(f"{who(i)} refers to atom {k}, which is not an "
                                 f"earlier line")
        if len(set(ref)) != len(ref):
            raise ValueError(f"{who(i)} names atom {list(ref)} more than once")
        if i >= 1:
            r = float(val[0])
            if not r > 0:
                raise ValueError(f"{who(i)}: distance {r} Å is not positive")
        if i >= 2:
            angle = float(val[1])
            if not 0.0 <= angle <= 180.0:
                raise ValueError(f"{who(i)}: angle {angle}° is outside [0, 180]")
        cols = range(col, col + want)
        col += want
        if i == 0:
            continue
        if i == 1:
            pos[1] = (0.0, 0.0, r)
            if tangents:
                tan[cols[0], 1, 2] = 1.0
            continue
        b, c = pos[ref[0]], pos[ref[1]]
        if i == 2:
            # the reference half-plane is x ≥ 0: a virtual D on +x from C,
            # which moves with C
            d = c + np.array([1.0, 0.0, 0.0])
            pos[2] = _place(b, c, d, r, angle, 0.0)
            if tangents:
                pb, pc, pd, d_r, d_th, _ = _place_partials(b, c, d, r, angle, 0.0)
                tan[:, 2] = tan[:, ref[0]] @ pb.T + tan[:, ref[1]] @ (pc + pd).T
                tan[cols[0], 2] += d_r
                tan[cols[1], 2] += d_th
            continue
        d = pos[ref[2]]
        dihedral = float(val[2])
        on_line = angle in (0.0, 180.0)
        open_triple = _collinear_sine(b, c, d) >= COLLINEAR_TOL
        if on_line:
            # A on the line B–C: the dihedral moves nothing, so D is not
            # needed and its collinearity is no refusal
            pos[i] = b - r * math.cos(math.radians(angle)) * _unit(b - c)
        elif not open_triple:
            names_ = ", ".join(atom(k) for k in ref)
            raise ValueError(
                f"{who(i)}: reference atoms {names_} are "
                f"collinear, so the dihedral about {ref[0]}–{ref[1]} is "
                f"undefined; {_DUMMY_ADVICE}")
        else:
            pos[i] = _place(b, c, d, r, angle, dihedral)
        if not tangents:
            continue
        if open_triple:
            pb, pc, pd, d_r, d_th, d_ph = _place_partials(b, c, d, r, angle, dihedral)
            if on_line:
                d_ph = np.zeros(3)
        else:
            # A = B − r·cos θ·û, with no admissible θ but this one
            v = b - c
            length = float(np.linalg.norm(v))
            u = v / length
            cos_t = math.cos(math.radians(angle))
            pc = r * cos_t * (np.eye(3) - np.outer(u, u)) / length
            pb = np.eye(3) - pc
            pd = np.zeros((3, 3))
            d_r, d_th, d_ph = -cos_t * u, np.zeros(3), np.zeros(3)
        tan[:, i] = (tan[:, ref[0]] @ pb.T + tan[:, ref[1]] @ pc.T
                     + tan[:, ref[2]] @ pd.T)
        tan[cols[0], i] += d_r
        tan[cols[1], i] += d_th
        tan[cols[2], i] += d_ph
    if not tangents:
        return pos
    (c, i, p), still = _carried_lines(
        tuple(tuple(int(k) for k in ref) for ref in refs),
        tuple(len(v) > 1 and float(v[1]) in (0.0, 180.0) for v in values),
        tuple(len(v) < 3 or float(v[2]) % 180.0 == 0.0 for v in values))
    tan[c, i] = tan[c, p]
    tan[still] = 0.0
    return pos, tan


@functools.lru_cache(maxsize=64)
def _carried_lines(refs: tuple[tuple[int, ...], ...], on_line: tuple[bool, ...],
                   flat: tuple[bool, ...]):
    """The lines each length carries along its bond, and those it leaves still.

    Line p's ``r`` moves line p by v, the unit vector along its bond p–q.  A
    later line is placed from its references alone, A = B + r·g(û, half-plane
    of D) with û along C → B, so it moves exactly as B does wherever the motion
    turns neither û nor the plane through B, C and D.  Every line so far being
    carried (by v) or still:

    * û keeps its direction when B and C move alike, or both lie on the line
      p–q, which v runs along;
    * the plane keeps its own when B, C and D move alike, or it contains the
      line p–q.  The planes through that line are told apart by a label, the
      first line found in each: a line placed at a dihedral of 0° or 180°
      (``flat``) over references in one of them is in it too;
    * at an angle of 0° or 180° (``on_line``) the plane places nothing.

    A line that meets neither is left to the recursion, and so is any placed
    from it.  Read off the references and these exact values, never off a
    computed partial: summed down a chain the partials of a carried line come
    out apart by its rounding, 12 eps of their size over 20 lines and 116 over
    150, where the truth is that they are equal.

    ``on_line`` and ``flat`` are per line.  Returns ``(column, line, p)`` of
    the carried lines and ``(column, line)`` of the still ones, as index
    arrays, the columns in :func:`zmatrix_points`' order.
    """
    carried, still = [], []
    for p in range(1, len(refs)):
        q, column = refs[p][0], (0, 0, 1)[p] if p < 3 else 3 * p - 6
        # per line: carried, still, or neither (None); and its plane through
        # the line p–q (None: on that line, so in every one of them)
        moves: list[bool | None] = [False] * p + [True]
        plane: list[int | None] = [None if k in (p, q) else k for k in range(p + 1)]
        if p >= 2 and on_line[p]:
            plane[refs[p][1]] = None
        elif p >= 3 and flat[p]:
            plane[refs[p][2]] = plane[refs[p][1]]
        for i in range(p + 1, len(refs)):
            b, c = refs[i][:2]
            line = {plane[k] for k in (b, c)} - {None}
            seen = {plane[k] for k in refs[i]} - {None}
            direction = moves[b] is not None and (
                moves[b] == moves[c] or (moves[c] is not None and not line))
            half_plane = on_line[i] or all(moves[k] is not None for k in refs[i]) and (
                len({moves[k] for k in refs[i]}) == 1 or len(seen) <= 1)
            moves.append(moves[b] if direction and half_plane else None)
            if on_line[i]:
                plane.append(None if not line else line.pop() if len(line) == 1 else i)
            else:
                plane.append(seen.pop() if flat[i] and len(seen) == 1 else i)
            if moves[i] is not None:
                (carried if moves[i] else still).append((column, i, p))
    index = [np.array(x, dtype=np.intp).reshape(-1, 3).T for x in (carried, still)]
    return index[0], (index[1][0], index[1][1])


def zmatrix_reach(refs: Sequence[Sequence[int]]) -> tuple[frozenset[int], ...]:
    """The lines each line's own internal coordinates move, from the references.

    Entry i holds line i and, transitively, every later line that refers to a
    line already in it (as b, c or d); line 0 has no internals, so its entry
    is empty.  Line 2's virtual reference point moves with its c, so the
    references are the whole dependency graph, and an internal's tangent
    column (:func:`zmatrix_points`) is zero on every line outside its entry.
    The entry may hold lines the tangent leaves still (a line whose own
    geometry absorbs the motion), so it is a covering pattern, not a
    measurement; dummies are included, and dropping them is the caller's.
    """
    refs = [tuple(int(k) for k in ref) for ref in refs]
    out: list[frozenset[int]] = []
    for i in range(len(refs)):
        if i == 0:
            out.append(frozenset())
            continue
        reached = {i}
        for j in range(i + 1, len(refs)):
            if any(k in reached for k in refs[j]):
                reached.add(j)
        out.append(frozenset(reached))
    return tuple(out)


def from_zmatrix(lines: Sequence[Sequence], bonds=None) -> Fragment:
    """Cartesian fragment from a Z-matrix.

    Each line is ``(species,)`` for the first atom, ``(species, b, r)`` for
    the second, ``(species, b, r, c, angle)`` for the third, and
    ``(species, b, r, c, angle, d, dihedral)`` from the fourth on.  ``b``,
    ``c`` and ``d`` are 0-based indices of earlier lines, ``r`` is in Å,
    ``angle`` (A–B–C) and ``dihedral`` (A–B–C–D) in degrees.  First atom at
    the origin, second on +z, third in the x–z plane with x ≥ 0, and the
    dihedral right-handed about C → B (module docstring, with the page
    references for the convention).

    A line whose reference atoms b, c, d are collinear is refused, naming
    them, unless its angle is exactly 0° or 180° (its dihedral is then
    inert).  Lines with species :data:`DUMMY` are placed and then left out of
    the result; the remaining atoms keep their order.  ``bonds`` are declared
    as pairs of line indices and renumbered with the atoms; a bond to a dummy
    is refused.  With ``bonds=None`` the fragment declares none.
    """
    species: list[str] = []
    refs: list[tuple[int, ...]] = []
    values: list[tuple[float, ...]] = []
    for i, line in enumerate(lines):
        line = tuple(line)
        want = 1 if i == 0 else 3 if i == 1 else 5 if i == 2 else 7
        if len(line) != want:
            raise ValueError(f"Z-matrix line {i} ({line[0] if line else '?'}) has "
                             f"{len(line)} entries; line {i} takes {want}")
        sp = str(line[0])
        if any(isinstance(k, bool) or int(k) != k for k in line[1::2]):
            raise ValueError(f"Z-matrix line {i} ({sp}): the atom references "
                             f"{list(line[1::2])} must be integer line indices")
        species.append(sp)
        refs.append(tuple(int(k) for k in line[1::2]))
        values.append(tuple(float(v) for v in line[2::2]))
    pos = zmatrix_points(refs, values, names=species)
    keep = [i for i, s in enumerate(species) if s != DUMMY]
    index = {old: new for new, old in enumerate(keep)}
    declared = None
    if bonds is not None:
        declared = []
        for pair in bonds:
            i, j = _bond_indices(pair)
            for k in (i, j):
                if not 0 <= k < len(species):
                    raise ValueError(f"bond {tuple(pair)} names line {k}, which "
                                     f"is not in the Z-matrix")
                if species[k] == DUMMY:
                    raise ValueError(f"bond {tuple(pair)} joins dummy line {k}, "
                                     f"which is not in the fragment")
            declared.append((index[i], index[j]))
    xyz = np.array([pos[i] for i in keep]).reshape(-1, 3)
    return Fragment(tuple(species[i] for i in keep), xyz,
                    None if declared is None else tuple(declared))


def from_xyz(text: str, bonds=None, *, source: str = "XYZ text") -> Fragment:
    """A fragment from the text of a bare XYZ file: one frame, Å, Cartesian.

    The format (module docstring, "XYZ"): line 1 is the atom count, line 2 a
    comment, which is ignored, and each of the next ``count`` lines holds an
    element and three Cartesian coordinates in Å, separated by whitespace.  An
    element is a one- or two-letter symbol in any case or an atomic number
    1–118, and is stored as its symbol's standard spelling (``fe`` and ``26``
    are ``Fe``).  A coordinate is a decimal number, an exponent allowed.
    Lines end at ``\n``, a ``\r`` before it is dropped, a byte-order mark
    before line 1 is dropped, and blank lines after the frame are allowed.

    ``bonds`` are declared by the caller as pairs of 0-based atom indices in
    file order (:class:`Fragment`); a file states none, and none is inferred.
    ``source`` only names the text in the refusals (:func:`read_xyz` passes
    the path).

    Refusals (``ValueError``, naming ``source`` and the line): a first line
    that is not a non-negative integer count, fewer atom lines than the count,
    an atom line with other than four fields, a coordinate that is not a
    decimal number (``nan``, ``inf``, ``1_0`` and Fortran's ``1.0D0`` among
    them) or overflows a double (``1e400``), an element that is neither a
    known symbol, the whole token, nor an atomic number 1–118 (a site label
    such as ``C1`` or ``Fe3``, a name such as ``Carbon`` and a charge such as
    ``Na+`` are not elements, and :data:`DUMMY` is the Z-matrix dummy, not an
    atom), and anything but blank
    lines after the frame, which is a second frame or a miscount: this reader
    takes one frame.
    """
    lines = [line.removesuffix("\r") for line in text.removeprefix("\ufeff").split("\n")]
    if lines[-1] == "":
        lines.pop()  # the final line end closes a line; it opens none
    if not lines or not lines[0].strip():
        raise ValueError(f"{source}: line 1 must hold the atom count; it is empty")
    head = lines[0].split()
    count = int(head[0]) if len(head) == 1 and _DIGITS.fullmatch(head[0]) else -1
    if count < 0:
        raise ValueError(f"{source}: line 1 must hold the atom count, a "
                         f"non-negative integer; it reads {lines[0].strip()!r}")
    body = lines[2:2 + count]
    if len(body) < count:
        raise ValueError(f"{source}: line 1 counts {count} atoms but the file "
                         f"has {len(body)} atom lines after the comment line")
    species: list[str] = []
    xyz: list[tuple[float, float, float]] = []
    for k, line in enumerate(body):
        where = f"{source}, line {k + 3}"
        fields = line.split()
        if len(fields) != 4:
            raise ValueError(f"{where}: an atom line holds an element and three "
                             f"coordinates (4 fields); it has {len(fields)}: "
                             f"{line.strip()!r}")
        element = fields[0]
        if _DIGITS.fullmatch(element):
            z = int(element)
            if not 1 <= z <= 118:
                raise ValueError(f"{where}: atomic number {z} is not 1–118")
            element = gemmi.Element(z).name
        else:
            # gemmi reads a token by its leading letters ('Carbon' is Ca,
            # 'Fe3' is Fe), so the whole token must spell the symbol
            name = gemmi.Element(element).name if _SYMBOL.fullmatch(element) else DUMMY
            if name == DUMMY or name.lower() != element.lower():
                raise ValueError(f"{where}: {element!r} is not an element symbol"
                                 + (" (it is the Z-matrix dummy)" if element == DUMMY
                                    else ""))
            element = name
        if not all(_DECIMAL.fullmatch(v) for v in fields[1:]):
            raise ValueError(f"{where}: a coordinate is not a decimal number: "
                             f"{line.strip()!r}")
        point = tuple(float(v) for v in fields[1:])
        if not all(math.isfinite(v) for v in point):
            raise ValueError(f"{where}: a coordinate overflows a double: "
                             f"{line.strip()!r}")
        species.append(element)
        xyz.append(point)
    for k, line in enumerate(lines[2 + count:], start=3 + count):
        if line.strip():
            raise ValueError(f"{source}, line {k}: text after the {count} atoms "
                             f"of line 1's count ({line.strip()!r}); a second "
                             f"frame or a miscount, and this reader takes one frame")
    return Fragment(tuple(species), np.array(xyz, dtype=np.float64).reshape(-1, 3),
                    bonds)


def read_xyz(path, bonds=None) -> Fragment:
    """A fragment from a bare XYZ file (:func:`from_xyz`, which has the format
    and the refusals; ``bonds`` are the caller's, in file order).  The file is
    read as UTF-8, a byte-order mark allowed; any other encoding is refused
    (``ValueError`` naming the file and the first byte that does not decode)."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")  # from_xyz takes the mark off
    except UnicodeDecodeError as exc:
        raise ValueError(f"{p}: not UTF-8 text (byte {exc.object[exc.start]:#04x} "
                         f"at offset {exc.start})") from exc
    return from_xyz(text, bonds, source=str(p))


#: The force fields :func:`from_smiles` minimises an embedding with, by name
#: (``None``, also accepted, keeps the bare embedding).
SMILES_FORCE_FIELDS: tuple[str, ...] = ("mmff94", "mmff94s", "uff")


def _rdkit():
    """RDKit's ``Chem``, ``AllChem`` and ``rdBase``, or the refusal naming the extra."""
    from .._about import DIST_NAME

    try:
        from rdkit import Chem, rdBase
        from rdkit.Chem import AllChem
    except ImportError as exc:
        raise ImportError(
            "from_smiles needs the optional RDKit dependency: install with  "
            f'pip install "{DIST_NAME}[smiles]"  (or  uv pip install -e '
            '".[dev,smiles]"  in a source checkout)') from exc
    return Chem, AllChem, rdBase


def from_smiles(smiles: str, *, hydrogens: bool, force_field: str | None,
                seed: int = 0, max_iterations: int = 2000) -> Fragment:
    """A fragment built from a SMILES string: one 3-D embedding, bonds declared.

    Needs RDKit (``pip install "rietx[smiles]"``); without it the call raises
    ``ImportError`` naming the extra before any work.  The module docstring
    ("SMILES") has what the string carries into the fragment and what it does
    not, and the sources of the embedding and the force fields.

    ``hydrogens`` is required: ``True`` keeps every hydrogen (those the string
    implies are added), ``False`` drops every hydrogen, isotopes included,
    after the geometry is built with them.  Atoms are in the string's order,
    the added hydrogens after them; ``bonds`` are the string's, re-indexed.

    ``force_field`` is required too: ``"mmff94"``, ``"mmff94s"`` (planar
    where a conjugated nitrogen is, as crystal structures show it), ``"uff"``
    (parameters for the whole periodic table, so a metal MMFF94 refuses), or
    ``None`` for the bare embedding.  A distance-geometry embedding is a
    sample inside bond-length bounds, not an equilibrium, so its bonds spread
    (benzene's C–C over 0.017 Å bare, within 1e-5 Å after MMFF94; RDKit
    2026.09, seed 0).  A force field places a hydrogen at its internuclear
    distance, which X-ray data see shortened.  A minimisation not converged
    within ``max_iterations`` is refused, never returned.

    ``seed`` makes the embedding repeatable: one seed gives the same positions
    on one RDKit release.  It also picks the conformer of a flexible molecule,
    so a rigid template of one is the caller's choice of conformer, as from any
    other source.  It never picks a configuration: a stereocentre or a
    stereogenic double bond the string leaves unassigned is refused, naming
    it (write ``@``/``@@`` or ``/``/``\\`` to assign it).

    Refusals: ``ValueError`` for a string RDKit cannot parse or sanitise
    (naming the problem it reports), an empty one, a dummy atom ``*``, a
    string holding more than one molecule (a ``.``-separated salt or solvate:
    a rigid body is one connected unit, so build each separately), an
    unassigned stereocentre or double bond, an
    embedding that fails for the seed (another seed may succeed), a force
    field without parameters for the molecule, and a minimisation that does
    not converge; ``TypeError`` for a ``hydrogens`` or ``seed`` of the wrong
    type, and ``ValueError`` for a ``seed`` outside 0 to 2³¹ − 1 (RDKit reads
    −1 as "draw a random seed" and holds a seed in a C ``int``) or
    ``max_iterations`` under 1.
    """
    from .._nearmiss import check_choice

    if not isinstance(smiles, str):
        raise TypeError(f"smiles must be a str; got {type(smiles).__name__}")
    if not isinstance(hydrogens, bool):
        raise TypeError(f"hydrogens must be True or False; got {hydrogens!r}")
    if force_field is not None:
        check_choice("force_field", force_field, SMILES_FORCE_FIELDS)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError(f"seed must be an int; got {seed!r}")
    if not 0 <= seed <= 2**31 - 1:
        raise ValueError(f"seed {seed} is outside 0 to 2**31 - 1: RDKit reads a "
                         f"negative seed as 'draw one at random' and holds a seed "
                         f"in a C int")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise ValueError(f"max_iterations must be a positive int; got {max_iterations!r}")
    Chem, AllChem, rdBase = _rdkit()
    if not smiles.strip():
        raise ValueError("SMILES is empty")
    with rdBase.BlockLogs():
        mol = Chem.MolFromSmiles(smiles, sanitize=False)
        if mol is None:
            raise ValueError(f"SMILES {smiles!r} does not parse")
        problems = Chem.DetectChemistryProblems(mol)
        if problems:
            raise ValueError(f"SMILES {smiles!r}: {problems[0].Message()}")
        # the standard parse, which also reads the string's / and \ into
        # double-bond configurations (sanitize=False leaves them unperceived)
        mol = Chem.MolFromSmiles(smiles)
    if mol.GetNumAtoms() == 0:
        raise ValueError(f"SMILES {smiles!r} holds no atom")
    if any(a.GetAtomicNum() == 0 for a in mol.GetAtoms()):
        raise ValueError(f"SMILES {smiles!r} holds a dummy atom '*', which has "
                         f"no element")
    parts = len(Chem.GetMolFrags(mol))
    if parts > 1:
        raise ValueError(f"SMILES {smiles!r} holds {parts} disconnected molecules; "
                         f"a rigid body is one connected unit, so build each "
                         f"separately")
    open_stereo = []
    for info in Chem.FindPotentialStereo(mol, cleanIt=True, flagPossible=True):
        if info.specified != Chem.StereoSpecified.Unspecified:
            continue
        if info.type == Chem.StereoType.Bond_Double:
            bond = mol.GetBondWithIdx(info.centeredOn)
            open_stereo.append(f"the double bond between atoms "
                               f"{bond.GetBeginAtomIdx()} and {bond.GetEndAtomIdx()}")
        else:
            open_stereo.append(f"atom {info.centeredOn} "
                               f"({mol.GetAtomWithIdx(info.centeredOn).GetSymbol()})")
    if open_stereo:
        raise ValueError(
            f"SMILES {smiles!r} leaves the configuration of {'; '.join(open_stereo)} "
            f"unassigned (0-based, in the string's atom order); a seed would pick "
            f"one in silence, so assign it with @/@@ at a centre or / and \\ "
            f"around a double bond")
    mol = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = seed
    params.numThreads = 1
    with rdBase.BlockLogs():
        conf_id = AllChem.EmbedMolecule(mol, params)
    if conf_id < 0:
        raise ValueError(f"RDKit could not embed {smiles!r} in 3-D with seed "
                         f"{seed}; another seed may succeed")
    if force_field is not None:
        with rdBase.BlockLogs():
            if force_field.startswith("mmff"):
                has_params = AllChem.MMFFHasAllMoleculeParams(mol)
                fix = 'pass force_field="uff", or None for the bare embedding'
            else:
                has_params = AllChem.UFFHasAllMoleculeParams(mol)
                fix = "pass force_field=None for the bare embedding"
        if not has_params:
            raise ValueError(f"force field {force_field!r} has no parameters for "
                             f"an atom of {smiles!r}; {fix}")
        with rdBase.BlockLogs():
            if force_field.startswith("mmff"):
                status = AllChem.MMFFOptimizeMolecule(
                    mol, mmffVariant={"mmff94": "MMFF94", "mmff94s": "MMFF94s"}[force_field],
                    maxIters=max_iterations)
            else:
                status = AllChem.UFFOptimizeMolecule(mol, maxIters=max_iterations)
        if status != 0:
            raise ValueError(
                f"the {force_field} minimisation of {smiles!r} did not converge in "
                f"max_iterations={max_iterations}" if status == 1 else
                f"RDKit could not set up the {force_field} force field for "
                f"{smiles!r}")
    xyz = np.array(mol.GetConformer(conf_id).GetPositions(), dtype=np.float64)
    keep = [a.GetIdx() for a in mol.GetAtoms()
            if hydrogens or a.GetAtomicNum() != 1]
    index = {old: new for new, old in enumerate(keep)}
    species = []
    for k in keep:
        atom = mol.GetAtomWithIdx(k)
        isotope = atom.GetIsotope()
        species.append(f"{isotope}{atom.GetSymbol()}" if isotope else atom.GetSymbol())
    bonds = tuple((index[b.GetBeginAtomIdx()], index[b.GetEndAtomIdx()])
                  for b in mol.GetBonds()
                  if b.GetBeginAtomIdx() in index and b.GetEndAtomIdx() in index)
    return Fragment(tuple(species), xyz[keep].reshape(-1, 3), bonds)


def _measure(x, i, ref):
    """Line i's internal coordinates (r, angle, dihedral) read off positions x
    for the reference lines ``ref``, with an angle whose sine is under
    :data:`COLLINEAR_TOL` written as exactly 0° or 180° (dihedral 0°)."""
    out = []
    if len(ref) >= 1:
        out.append(float(np.linalg.norm(x[i] - x[ref[0]])))
    if len(ref) >= 2:
        u, v = x[i] - x[ref[0]], x[ref[1]] - x[ref[0]]
        on_line = _collinear_sine(x[i], x[ref[0]], x[ref[1]]) < COLLINEAR_TOL
        if on_line:
            out.append(0.0 if float(u @ v) > 0.0 else 180.0)
        else:
            out.append(math.degrees(math.atan2(float(np.linalg.norm(np.cross(u, v))),
                                               float(u @ v))))
    if len(ref) >= 3:
        if on_line:
            out.append(0.0)
        else:
            b1, b2, b3 = x[ref[0]] - x[i], x[ref[1]] - x[ref[0]], x[ref[2]] - x[ref[1]]
            n1, n2 = np.cross(b1, b2), np.cross(b2, b3)
            out.append(math.degrees(math.atan2(float(np.linalg.norm(b2) * (b1 @ n2)),
                                               float(n1 @ n2))))
    return tuple(out)


def _sines(p, q, r) -> np.ndarray:
    """:func:`_collinear_sine` broadcast over stacked points: the sine at q
    between q→p and q→r, 0 where a length is 0."""
    u, v = p - q, r - q
    den = np.linalg.norm(u, axis=-1) * np.linalg.norm(v, axis=-1)
    cross = np.linalg.norm(np.cross(u, v), axis=-1)
    return np.divide(cross, den, out=np.zeros_like(cross), where=den > 0.0)


def _choose_refs(fragment: Fragment) -> list[tuple[int, ...]]:
    """Each line's reference lines, chosen from the earlier atoms (module
    docstring, "Writing a Z-matrix"): declared bonds first, then distance.

    A line's candidate triples are judged together, as arrays: O(n³)
    arithmetic over the fragment (about 0.2 s for 200 atoms) and O(n²)
    memory per line."""
    x = fragment.xyz
    n = len(fragment)
    bonded = np.zeros((n, n), dtype=bool)
    for i, j in fragment.bonds or ():
        bonded[i, j] = bonded[j, i] = True
    dist = np.linalg.norm(x[:, None, :] - x[None, :, :], axis=-1)

    def ranked(pool, near):
        """``pool`` in preference order seen from ``near``: declared bonded
        first, then nearer, then lower index."""
        pool = np.asarray(pool, dtype=np.intp)
        return pool[np.lexsort((pool, dist[near, pool], ~bonded[near, pool]))]

    # the atoms each 0°/180° write puts exactly on one line: no triple among
    # them can be a dihedral's reference once written
    written_lines = np.zeros((0, n), dtype=bool)
    refs: list[tuple[int, ...]] = []
    for i in range(n):
        if i < 2:
            refs.append(tuple(range(i))[-1:])
            continue
        earlier = np.arange(i)
        b = int(ranked(earlier, i)[0])
        cs = ranked(earlier[earlier != b], b)
        c0 = int(cs[0])
        if _collinear_sine(x[i], x[b], x[c0]) < COLLINEAR_TOL:
            # the angle is written as 0° or 180° and the dihedral is inert
            on = written_lines[:, b] & written_lines[:, c0]
            if on.any():
                written_lines[np.argmax(on), i] = True
            else:
                row = np.zeros((1, n), dtype=bool)
                row[0, [b, c0, i]] = True
                written_lines = np.vstack([written_lines, row])
            if i > 2:
                refs.append((b, c0, int(ranked(earlier[(earlier != b) & (earlier != c0)],
                                               c0)[0])))
                continue
        if i == 2:
            refs.append((b, c0))
            continue
        # the best-conditioned dihedral: a triple B, C, D barely off its line
        # turns D's half-plane by O(1) under the ~r·COLLINEAR_TOL an earlier
        # 0°/180° write moves an atom, so the largest sine at C wins and the
        # preference order only breaks ties.  A triple the writes put on one
        # line is out whatever its sine at C: the write judged it at B
        # (atoms 0, 2, 1 of a C, C, C, H with atom 2 0.8e-6 of a radian off
        # the line 0–1 have a sine of 1.2e-6 at 2, and of 0 once 2 is written)
        cs = cs[_sines(x[i], x[b], x[cs]) >= COLLINEAR_TOL]
        if len(cs):
            at_c = _sines(x[b], x[cs][:, None, :], x[None, :i, :])
            lines_b = written_lines[written_lines[:, b]]
            written = (lines_b[:, cs][:, :, None] & lines_b[:, None, :i]).any(axis=0)
            admitted = ((earlier[None, :] != b) & (earlier[None, :] != cs[:, None])
                        & ~written & (at_c >= COLLINEAR_TOL))
        if not len(cs) or not admitted.any():
            raise ValueError(
                f"to_zmatrix: atom {i} ({fragment.species[i]}) is off the line "
                f"that atoms 0–{i - 1} lie on, so no earlier atoms give it a "
                f"dihedral; put an atom off that line earlier in the order")
        best = at_c[admitted].max()
        k, d = np.nonzero(admitted & (at_c == best))
        c = cs[k]
        # exact ties: c in its order from b, then d in its order from c
        first = np.lexsort((d, dist[c, d], ~bonded[c, d], k))[0]
        refs.append((b, int(c[first]), int(d[first])))
    return refs


def to_zmatrix(fragment: Fragment, refs=None) -> list[tuple]:
    """The fragment as Z-matrix lines, in :func:`from_zmatrix`'s form.

    One line per atom, in the fragment's order: ``(species,)``,
    ``(species, b, r)``, ``(species, b, r, c, angle)``, then
    ``(species, b, r, c, angle, d, dihedral)``, with r in Å and the angles in
    degrees, measured off the fragment's positions in :func:`from_zmatrix`'s
    convention.  With the references chosen here,
    ``from_zmatrix(to_zmatrix(f), f.bonds)`` is ``f`` up to a rigid motion,
    its mirror image excluded, with every bond intact, less the 0°/180° write
    below.

    ``refs`` gives each line's reference atoms as earlier indices, ``()``,
    ``(b,)``, ``(b, c)``, then ``(b, c, d)``.  Without it they are chosen
    (module docstring, "Writing a Z-matrix"): b is the nearest earlier atom
    bonded to the line's atom, else the nearest earlier atom; c and d are the
    earlier pair that makes B, C, D furthest from collinear (the largest sine
    at C, never three atoms the 0°/180° writes put on one line).  An atom on its
    reference line within :data:`COLLINEAR_TOL` is written at exactly 0° or
    180° with an inert 0° dihedral, the form :func:`from_zmatrix` accepts
    there, which moves it by at most r·:data:`COLLINEAR_TOL` (per atom, r its
    distance to b).  Given ``refs`` put every atom back to
    :data:`ZMATRIX_REBUILD_TOL` or are refused (:func:`check_placement`): a
    triple barely off a line can turn the dihedral measured from it on the way
    back and move an atom by tenths of an ångström.

    These references are chosen for the geometry, not for a refinement: r
    need not be a bond length, nor the dihedral a torsion about a bond.
    Refining these lines as a body would give esds on those quantities, so
    a refinable Z-matrix body takes its references from a bond tree the
    caller declares instead
    (:func:`rietx.crystallography.bodies.zmatrix_body_from_atoms`, WP-1814).

    Refusals (``ValueError``): an atom of species :data:`DUMMY`, which
    :func:`from_zmatrix` would drop; with ``refs`` chosen here, an atom off
    a line every earlier atom lies on (no dihedral reference exists without a
    dummy); with ``refs`` given, a malformed reference (an index that is not
    a finite integer naming an earlier atom among them); and a reference
    triple that is collinear as placed, refused with :func:`zmatrix_points`'s
    words naming the line, and with the writer's advice (other ``refs``, or
    another order) in place of a dummy; and a triple too nearly collinear to
    place its line within :data:`ZMATRIX_REBUILD_TOL`, with the same advice.
    """
    x = fragment.xyz
    for i, s in enumerate(fragment.species):
        if s == DUMMY:
            raise ValueError(f"to_zmatrix: atom {i} has species {DUMMY!r}, the "
                             f"Z-matrix dummy, which from_zmatrix drops")
    if refs is None:
        refs = _choose_refs(fragment)
    else:
        refs = [tuple(ref) for ref in refs]
        if len(refs) != len(fragment):
            raise ValueError(f"to_zmatrix: {len(refs)} reference rows for "
                             f"{len(fragment)} atoms")
        for i, ref in enumerate(refs):
            if len(ref) != min(i, 3) or any(
                    isinstance(k, bool) or not isinstance(k, (int, float, np.number))
                    or not math.isfinite(k) or int(k) != k or not 0 <= k < i
                    for k in ref):
                raise ValueError(f"to_zmatrix: line {i} ({fragment.species[i]}) "
                                 f"takes {min(i, 3)} earlier atom indices; got {ref}")
        refs = [tuple(int(k) for k in ref) for ref in refs]
    values = [_measure(x, i, ref) for i, ref in enumerate(refs)]
    # the placement's own refusals, with its words, before anything is
    # returned; the dummy it advises is refused here, so the advice is the
    # writer's
    advice = ("pass refs whose three reference atoms are off a line, or put an "
              "atom off that line earlier in the order")
    try:
        placed = zmatrix_points(refs, values, names=fragment.species)
    except ValueError as err:
        if _DUMMY_ADVICE not in str(err):
            raise
        raise ValueError("to_zmatrix: "
                         + str(err).replace(_DUMMY_ADVICE, advice)) from None
    check_placement(x, placed, refs, fragment.species, who="to_zmatrix", advice=advice)
    lines: list[tuple] = []
    for s, ref, val in zip(fragment.species, refs, values, strict=True):
        line: list = [s]
        for k, v in zip(ref, val, strict=True):
            line += [k, v]
        lines.append(tuple(line))
    return lines
