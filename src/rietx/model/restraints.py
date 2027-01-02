"""Soft observational restraints as extra residual rows (WP-0406).

A restraint contributes a single row  √weight·(computed − target)/σ  to the
residual vector, appended *after* the data (and background-penalty / Pawley-
restraint) rows — the same penalty-row seam the P-spline background and Pawley
equal-split already use, so the rows land in the covariance (JᵀJ) but are
excluded from Rwp/Durbin-Watson/Bérar-Lelann (soft observations, not data;
Waser, 1963, Acta Cryst. 16, 1091; Watkin, 1994, Acta Cryst. A50, 411).

Unlike those two precedents the rows are **nonlinear** in the parameters: a
bond length d = √(Δxᵀ·G·Δx) and a bond angle both depend on the refined
fractional coordinates *and* the cell, so their rows and Jacobian are
recomputed per-θ.  The geometry is expressed twice:

* :func:`restraint_residual` — the traceable value (``xp`` ops), so the whole
  residual stays one differentiable function for the autodiff backends;
* :func:`restraint_partials` / :func:`summarise_restraints` — host-side numpy,
  the exact analytic ∂row/∂p that :func:`optimize.least_squares._make_jacobian`
  chains through the affine constraint block (Jacobian *support*, never
  traced — the same split as ``structure_factor.d_f2_d_xyz`` vs the forward
  ``structure_factors_squared``).

Periodic boundary conditions: the neighbour atom is taken at a symmetry image
``R·x + t + n``.  ``(R, t, n)`` are **frozen per stage** (the exact analogue of
the frozen hkl list / orbit-op subsets); either named explicitly on the
restraint by a CIF symmetry code, counted in the space group's own operations
(``symmetry_j="2_655"``, WP-2435), or resolved to the minimum image at
the stage's compile-time coordinates.  Positions still move smoothly inside a
stage — only the discrete image choice is fixed — so the residual stays smooth
for the FD/autodiff Jacobians.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass, field
from types import SimpleNamespace

import numpy as np

from .. import _atom_paths, _symcode
from ..backend import get_backend
from ..crystallography.lattice import direct_metric_tensor
from ..optimize import lapack
from ..params.derived import cartesian_frame
from ..params.expression import Expression
from ..schemas.common import Diagnostic
from ..schemas.structure import (
    AngleRestraint,
    AntiBumpRestraint,
    BondRestraint,
    ExpressionRestraint,
    PlanarityRestraint,
    TetherRestraint,
    TorsionRestraint,
    restraint_atoms,
)

_CELL_NAMES = ("a", "b", "c", "alpha", "beta", "gamma")
_XYZ = ("x", "y", "z")
#: the minimum-image search's first pass, n ∈ {−1,0,1}³ around each centred
#: image.  It only bounds the search: the second pass covers every image
#: within the first pass's nearest distance, sized per cell, so the answer is
#: the nearest image in any cell.  One shell alone missed 72 of 2518 pairs
#: within 4 Å in cells stored at β 135-150° (WP-2002).
MIN_IMAGE_SHELL = 1
#: cos θ is clamped just inside [−1, 1] before ``arccos``: the angle derivative
#: ∝ 1/sin θ blows up at 0°/180°, which are not supported restraint targets.
_COS_CLAMP = 1.0 - 1e-9
#: a minimum-image candidate closer than this (Å²) is treated as a coincident
#: self-image and skipped (matters only for same-atom M–M restraints).
_COINCIDENT_D2 = 1e-6
#: two frozen images are one copy when their rotations are equal and their
#: translations (op translation plus lattice shift, fractional) agree to this:
#: both are exact small rationals and integers, so any tolerance far below
#: the smallest nonzero op translation and far above roundoff decides the
#: same inputs (``RESTRAINT_ON_FIXED_BODY_GEOMETRY``).
_SAME_IMAGE_TOL = 1e-9
#: a planarity set is refused when its two smallest scatter eigenvalues lie
#: within this fraction of the largest: no direction is uniquely the
#: flattest, so no normal is defined.  The points lie on a line (or
#: coincide), or spread alike in every direction (a regular tetrahedron's
#: corners) (WP-1809, #759 § 3a).
PLANE_DEGENERATE_REL = 1e-6


# ----------------------------------------------------------------------
# compiled, frozen-per-stage restraint objects
# ----------------------------------------------------------------------
@dataclass
class _Bond:
    phase: int
    bases: tuple[str, ...]  # ``_atom_paths.bases`` of the phase, all its atoms
    i: int
    j: int
    R: np.ndarray  # (3,3) frozen rotation for the atom_j image
    t: np.ndarray  # (3,) frozen op translation
    n: np.ndarray  # (3,) frozen lattice shift
    target: float
    sigma: float
    weight: float
    #: ``None`` two-sided; ``"max"`` a tether (row only past the target),
    #: ``"min"`` an anti-bump (row only inside it) — WP-1809
    side: str | None = None


@dataclass
class _Angle:
    phase: int
    bases: tuple[str, ...]  # ``_atom_paths.bases`` of the phase, all its atoms
    i: int
    j: int  # vertex
    k: int
    Ri: np.ndarray
    ti: np.ndarray
    ni: np.ndarray
    Rk: np.ndarray
    tk: np.ndarray
    nk: np.ndarray
    target_deg: float
    sigma: float
    weight: float


@dataclass
class _Value:
    path: str
    target: float
    sigma: float
    weight: float
    phase: int | None = None


@dataclass
class _Linear:
    """A structure-level row on Σ cₖ·pₖ over entry paths (WP-1942).

    Linear in the physical values, so its partials are the constant
    coefficients: the shape ``origin.origin_partials`` chains through C,
    inside the soft-restraint block.  ``index`` is its place in
    ``Structure.restraints``, the stable key its report row carries
    (``restraints.<index>``), one row however many paths it reads.
    """

    index: int
    paths: tuple
    coefficients: tuple
    target: float
    sigma: float
    weight: float
    phase: int | None = None

    @property
    def key(self) -> str:
        return f"restraints.{self.index}"


@dataclass
class _Formula:
    """A structure-level row on a formula over entry paths (WP-1995).

    ``expression`` is the parsed :class:`~rietx.params.expression.Expression`,
    ``names`` its names and ``paths`` the entry each one reads, in one order.
    The value is ``Expression.evaluate`` on any backend and the partials are
    ``Expression.gradient``, exact, one rule per operator.  Two names may read
    one entry; their partials then add.
    """

    index: int
    expression: Expression
    names: tuple
    paths: tuple
    target: float
    sigma: float
    weight: float
    phase: int | None = None

    @property
    def key(self) -> str:
        return f"restraints.{self.index}"

    def bindings(self, values: dict) -> dict:
        """Each name of the expression bound to its entry's value."""
        return {n: values[p] for n, p in zip(self.names, self.paths, strict=True)}


def resolve_structure_restraints(structure) -> list:
    """The compiled rows of ``structure.restraints``, in list order (WP-1942).

    Nothing is frozen but what the row declares, a ``LinearRestraint``'s
    coefficients or an ``ExpressionRestraint``'s parsed text (WP-1995): no
    image, no orbit and no geometry is resolved here, and an empty list
    compiles to nothing.
    """
    def formula(k, r):
        named = r._name_paths()
        return _Formula(k, Expression(r.expression), tuple(named),
                        tuple(named.values()), float(r.target), float(r.sigma),
                        float(r.weight))

    return [formula(k, r) if isinstance(r, ExpressionRestraint) else
            _Linear(k, tuple(p for p, _ in r.terms),
                    tuple(float(c) for _, c in r.terms),
                    float(r.target), float(r.sigma), float(r.weight))
            for k, r in enumerate(getattr(structure, "restraints", ()))]


def _linear_value(it: "_Linear", values: dict):
    """Σ cₖ·pₖ, traceable: each coefficient a python float on the left."""
    total = 0.0
    for path, c in zip(it.paths, it.coefficients, strict=True):
        total = total + c * values[_linear_path(it, path, values)]
    return total


def _linear_path(it: "_Linear", path: str, held) -> str:
    """``path``, or a ``ValueError`` naming the row when ``held`` lacks it."""
    if path not in held:
        raise ValueError(
            f"linear restraint {it.index} names {path}, which this fit's "
            f"parameter table does not hold; name an entry path "
            f"(Refinement.parameters() lists them)")
    return path


@dataclass
class _Plane:
    """A planarity restraint: one row per entry, its distance to the LS plane.

    Each entry ``m`` is atom ``atoms[m]`` at its frozen image
    ``R[m]·x + t[m] + n[m]``.  ``normal`` is the plane normal (Cartesian, in
    :func:`~rietx.params.derived.cartesian_frame`'s frame) at compile, frozen only as
    the sign reference for the eigenvector: an eigensolver's sign is
    arbitrary, and the rows are signed.
    """

    phase: int
    bases: tuple[str, ...]  # ``_atom_paths.bases`` of the phase, all its atoms
    atoms: list
    R: list
    t: list
    n: list
    sigma: float
    weight: float
    normal: np.ndarray

    @property
    def n_rows(self) -> int:
        return len(self.atoms)


@dataclass
class _Torsion:
    """A torsion A–B–C–D: entry ``m`` is atom ``atoms[m]`` at ``R[m]·x + t[m] + n[m]``.

    The one item both a :class:`~rietx.schemas.structure.TorsionRestraint`
    and a :class:`~rietx.schemas.results.GeometryTorsion` row compile to
    (WP-1815), so the row a fit is restrained by and the row an esd is
    propagated through share :func:`_torsion_row_partials`.
    """

    phase: int
    bases: tuple[str, ...]  # ``_atom_paths.bases`` of the phase, all its atoms
    atoms: list
    R: list
    t: list
    n: list
    target_deg: float
    sigma: float
    weight: float


def _item_rows(it) -> int:
    return it.n_rows if isinstance(it, _Plane) else 1


def _item_paths(it) -> tuple[str, ...]:
    """The entry dot-paths an item's rows read: what its value is a function of.

    A value restraint reads its path, a structure-level row the paths it sums
    over (WP-1942) or its formula names (WP-1995); every geometric kind reads its phase's
    six cell parameters and the fractional coordinates of its atoms, which is
    the set :func:`restraint_partials` writes partials against.
    """
    if isinstance(it, _Value):
        return (it.path,)
    if isinstance(it, (_Linear, _Formula)):
        return tuple(it.paths)    # its own paths, no cell
    atoms = (it.i, it.j) if isinstance(it, _Bond) else (
        (it.i, it.j, it.k) if isinstance(it, _Angle) else tuple(it.atoms))
    return (tuple(f"phases.{it.phase}.cell.{k}" for k in _CELL_NAMES)
            + tuple(f"{it.bases[j]}.{c}" for j in dict.fromkeys(atoms)
                    for c in _XYZ))


def relative_atoms(it) -> tuple[int, ...] | None:
    """The atoms of an item that reads **differences** of their positions alone.

    A distance (a bond, a tether or an anti-bump row), an angle, a torsion and
    a distance to a fitted plane are unchanged when all their atoms move by one
    vector.  An image R·x + t + n moves by R·v, so v has to be a vector every
    rotation part of the group leaves as it is, which is what a floating
    direction of the origin is (:func:`~rietx.crystallography.wyckoff.
    floating_origin_basis`); t and n are constants.

    ``None`` for every other kind, one this function does not know included: a
    value, linear or formula row reads entries as they are, and its gradient is
    never presumed zero.
    """
    if isinstance(it, _Bond):
        return it.i, it.j
    if isinstance(it, _Angle):
        return it.i, it.j, it.k
    if isinstance(it, (_Plane, _Torsion)):
        return tuple(it.atoms)
    return None


@dataclass
class CompiledRestraints:
    """The frozen restraint rows of a compiled model, in schema order.

    One row per item, except a planarity item, which has one per atom.
    """

    items: list
    #: compile-time findings about the restraints (``Diagnostic``), which the
    #: result build carries to ``diagnostics``:
    #: ``RESTRAINT_ON_FIXED_BODY_GEOMETRY``
    findings: list = field(default_factory=list)
    #: per phase index, its atoms' labels in list order: the items number
    #: atoms, and a report names them (WP-2140)
    labels: dict = field(default_factory=dict)

    @property
    def n_rows(self) -> int:
        return sum(_item_rows(it) for it in self.items)

    def item_rows(self) -> list[tuple[slice, tuple[str, ...]]]:
        """Each item's rows in the block, with the entry paths they read.

        One pair per item, in item order: the slice of the soft-restraint
        block its rows fill, and the dot-paths its value depends on.  A joint
        fit reads it to tell a row it holds once per structure from a row
        each pattern holds of its own (WP-1995).
        """
        out, start = [], 0
        for it in self.items:
            stop = start + _item_rows(it)
            out.append((slice(start, stop), _item_paths(it)))
            start = stop
        return out


# ----------------------------------------------------------------------
# compile-time resolution (minimum-image freeze)
# ----------------------------------------------------------------------
def resolve_phase_restraints(phase, ip: int, sites, cell,
                             findings: list | None = None,
                             room: int | None = None) -> list:
    """Freeze the PBC image of every restraint of ``phase`` at its coordinates.

    ``sites`` is the phase's :class:`PhaseSites` (frozen orbit-op subsets);
    ``cell`` its compile-time (a, b, c, α, β, γ).  Returns the ordered list of
    compiled restraint objects (empty if the phase declares none).  A
    restraint names its atoms by label; the items number them, resolved here
    once, so the rows and their partials read indices (WP-2140).  A
    restraint on geometry a rigid body holds fixed is kept as a row and its
    ``RESTRAINT_ON_FIXED_BODY_GEOMETRY`` warning appended to ``findings``.
    With ``room``, a nearest-image search over more lattice shifts than that
    raises ``ValueError`` instead of running.
    """
    if findings is None:
        findings = []
    g = _metric_g(cell)
    place = _placer(phase, sites, g, room)
    out: list = []
    eye, zero = np.eye(3), np.zeros(3)
    # an in-place change to the lists re-ran no validator
    phase._check_restraint_atoms()
    index = {a.label: j for j, a in enumerate(phase.atoms)}
    bases = _atom_paths.bases(ip, phase.atoms)
    for k, r in enumerate(phase.restraints):
        at = [index[label] for _, label in restraint_atoms(r)]
        if isinstance(r, (BondRestraint, TetherRestraint, AntiBumpRestraint)):
            i, j = at
            x_i, x_j = _atom_xyz(phase, i), _atom_xyz(phase, j)
            rot, tr, n = place(j, x_i, x_j, r.symmetry_j)
            if isinstance(r, TetherRestraint):
                target, side = r.max_distance, "max"
            elif isinstance(r, AntiBumpRestraint):
                target, side = r.min_distance, "min"
            else:
                target, side = r.target, None
                findings.extend(_fixed_body_findings(
                    phase, k, "bond", at,
                    [(eye, zero), (rot, tr + n)]))
            out.append(_Bond(ip, bases, i, j, rot, tr, n,
                             target, r.sigma, r.weight, side))
        elif isinstance(r, AngleRestraint):
            i, j, m = at
            x_i, x_j, x_k = (_atom_xyz(phase, a) for a in at)
            ri, ti, ni = place(i, x_j, x_i, r.symmetry_i)
            rk, tk, nk = place(m, x_j, x_k, r.symmetry_k)
            findings.extend(_fixed_body_findings(
                phase, k, "angle", at,
                [(ri, ti + ni), (eye, zero), (rk, tk + nk)]))
            out.append(_Angle(ip, bases, i, j, m,
                             ri, ti, ni, rk, tk, nk,
                             r.target_deg, r.sigma, r.weight))
        elif isinstance(r, (PlanarityRestraint, TorsionRestraint)):
            plane = isinstance(r, PlanarityRestraint)
            item = (_resolve_plane if plane else _resolve_torsion)(
                phase, ip, place, cell, r, at)
            findings.extend(_fixed_body_findings(
                phase, k, "planarity" if plane else "torsion", item.atoms,
                [(rot, t + n) for rot, t, n in zip(item.R, item.t, item.n,
                                                   strict=True)]))
            out.append(item)
        else:  # ValueRestraint
            out.append(_Value(r.path, r.target, r.sigma, r.weight, ip))
    return out


def contact_value(phase, restraint, sites) -> float | None:
    """What ``restraint`` of ``phase`` measures at the stored coordinates, or
    ``None`` where that cannot be measured.

    A length in Å, an angle or torsion in degrees, and for a plane the largest
    distance in Å of one of its atoms from it.  ``sites`` is the phase's, as in
    :func:`resolve_phase_restraints`, which places the images.  A structure is
    opening, so nothing here may fail or run away: the nearest-image search
    has the room the geometry table gives a phase's chains.
    """
    from .geometry import _room  # geometry imports this module

    # the atoms the restraint names and no other, so that a warning naming
    # many restraints does not build the whole phase for each value
    named = {label for _, label in restraint_atoms(restraint)}
    keep = [j for j, a in enumerate(phase.atoms) if a.label in named]
    one = phase.model_copy(update={"atoms": [phase.atoms[j] for j in keep],
                                   "restraints": [restraint], "rigid_bodies": []})
    cell = phase.cell.lengths_angles()
    try:
        with np.errstate(divide="ignore", invalid="ignore"):
            (it,) = resolve_phase_restraints(
                one, 0, SimpleNamespace(ops=[sites.ops[j] for j in keep]), cell,
                room=_room(len(phase.atoms)).chains)
            values = _phase_values(one, 0, cell)
            if isinstance(it, _Plane):
                value = np.abs(_plane_geometry_np(it, values)[0]).max()
            elif isinstance(it, _Torsion):
                value = _torsion_geometry_np(it, values)[0]
            elif isinstance(it, _Angle):
                value, arms = _angle_geometry_np(it, values)
                if min(arms["su"], arms["sv"]) < _COINCIDENT_D2:
                    return None  # an arm of no length
            else:
                value = _bond_value_np(it, values)
    # a straight torsion, a plane with no normal, or a cell too extreme to search
    except (ValueError, OverflowError):
        return None
    return float(value) if math.isfinite(value) else None


def _fixed_body_findings(phase, k: int, kind: str, atoms: list,
                         images: list) -> list:
    """``RESTRAINT_ON_FIXED_BODY_GEOMETRY``: restrained or refined, never both.

    Restraint ``k`` of ``phase`` (a bond, angle, torsion or planarity
    restraint, entry m being atom ``atoms[m]`` at the frozen image
    ``images[m]`` = (R, t + n)) is reported, as a one-element list holding a
    warning (an empty list when it is not), when its quantity is one its rigid
    body holds fixed, so its row is a constant that no parameter moves.  The
    row is kept: a competent refiner may want it as the template's penalty
    (the maintainer's ruling, 2026-11-13).  The test:

    * every entry is an atom of one body, all at one image (one copy of the
      body: an isometry of the template, which keeps every distance, angle,
      torsion and plane distance), or, for a body with no torsion, all in one
      copy of its molecule, its images under the origin's site group included
      (:func:`_one_molecule`, #1987); and
    * no **declared** torsion of the body changes it.  A torsion turns its
      ``moves`` rigidly about the line through its two axis atoms, which it
      leaves in place, so it keeps the quantity unless the restraint's atoms
      other than those two lie partly in ``moves`` and partly outside.
      Torsions apply in order, each an isometry of whatever it leaves
      together, so a chain of them keeps what each keeps.

    The rule reads the declaration, never ``vary``: a stage that holds a
    torsion keeps the restraint as a constant row, as rietx keeps any row of
    a held parameter, which is also the scope: the structural reading, on
    bodies with no Z-matrix.  A body with a Z-matrix is never reported: its
    lines' lengths, angles and dihedrals are declared parameters of its
    geometry, which can change the quantity, as a declared torsion can (the
    WP-1814 design review's M20).  Only the two axis atoms count as on the
    axis, not an atom that happens to sit on the line, so any error lands on
    accepting a restraint.  The body's pose (origin, rotation) and the cell move a copy
    as a whole and change none of these quantities (the template is in Å).
    A Tether or anti-bump row is one-sided and is not checked.
    """
    if not phase.rigid_bodies:
        return []
    r0, s0 = images[0]
    one_image = all(np.array_equal(rot, r0)
                    and np.allclose(shift, s0, rtol=0.0, atol=_SAME_IMAGE_TOL)
                    for rot, shift in images[1:])
    labels = [phase.atoms[j].label for j in atoms]
    named = set(labels)
    body = next((b for b in phase.rigid_bodies if named <= set(b.atoms)), None)
    if body is None or body.zmatrix:
        return []
    if not one_image and (body.torsions
                          or not _one_molecule(phase, atoms, images)):
        return []
    for t in body.torsions:
        off_axis = named - set(t.axis)
        turned = off_axis & set(t.moves)
        if turned and turned != off_axis:
            return []
    unique = list(dict.fromkeys(labels))
    torsions = (f"none of its {len(body.torsions)} declared torsions turns some "
                "of them and not the others" if body.torsions
                else "it declares no torsion")
    copy = "" if one_image else " (its molecule, its images under the site group included)"
    return [Diagnostic(
        level="warning", code="RESTRAINT_ON_FIXED_BODY_GEOMETRY",
        where=[f"{phase.name} {lab}" for lab in unique],
        message=(f"The {kind} restraint {k} of phase {phase.name!r} on "
                 f"{', '.join(labels)} measures geometry rigid body "
                 f"{body.name!r} holds fixed: every atom is in one copy of the "
                 f"body{copy} and {torsions}, so no parameter moves the row. The row "
                 f"is kept."),
        suggestion=("Drop the restraint, declare a torsion of the body that "
                    "changes it, take the atoms out of the body and restrain "
                    "them as free atoms, or keep the row as the template's "
                    "penalty."),
    )]


def _one_molecule(phase, atoms: list, images: list) -> bool:
    """Whether the entries, each atom ``atoms[m]`` at ``images[m]`` = (R, t + n),
    lie in one copy of a site body's molecule (#1987).

    Mapped back by entry 0's operation, every entry must land in the body's
    own molecule (:func:`body_molecules`): a stored atom or one of its images
    under the origin's site group.  The molecule of a body with no torsion is
    an isometry of its template, so the restraint's quantity is fixed.
    """
    molecule = body_molecules(phase)
    g = _metric_g(phase.cell.lengths_angles())
    r0, s0 = images[0]
    back = np.linalg.inv(np.asarray(r0, dtype=np.float64))
    for j, (rot, shift) in zip(atoms, images, strict=True):
        y = np.asarray(rot) @ _atom_xyz(phase, j) + np.asarray(shift)
        if not _in_molecule(back @ (y - s0), molecule[j], g):
            return False
    return True


def _resolve_plane(phase, ip, place, cell, r, at) -> _Plane:
    """Freeze each entry's image and the normal's sign; refuse a line.

    The first entry sits where it is stored unless an image is named; every
    other entry left ``None`` takes the image nearest the centroid of the
    entries resolved so far, so a plane of eight or ten atoms stays inside
    one molecule where a symmetry copy of a neighbour sits closer to the
    first atom than the far side of the ring does.
    """
    codes = r.symmetries or [None] * len(r.atoms)
    eye, zero = np.eye(3), np.zeros(3)
    placed: list[np.ndarray] = []
    Rs, ts, ns = [], [], []
    for m, (j, code) in enumerate(zip(at, codes, strict=True)):
        if m == 0 and code is None:
            rot, t, n = eye, zero, zero
        else:
            rot, t, n = place(j, np.mean(placed, axis=0) if placed else None,
                              _atom_xyz(phase, j), code)
        Rs.append(rot)
        ts.append(t)
        ns.append(n)
        placed.append(rot @ _atom_xyz(phase, j) + t + n)
    pts = np.array([rot @ _atom_xyz(phase, j) + t + n for j, rot, t, n
                    in zip(at, Rs, ts, ns, strict=True)])
    cart = pts @ np.asarray(cartesian_frame(cell), dtype=np.float64).T
    d = cart - cart.mean(axis=0)
    lam, vec = lapack.eigh(d.T @ d)
    if lam[1] - lam[0] <= PLANE_DEGENERATE_REL * max(lam[2], 1e-300):
        labels = list(r.atoms)
        raise ValueError(
            f"planarity restraint on {phase.name!r} atoms {labels}: no direction "
            f"is uniquely the flattest (scatter eigenvalues {lam[0]:.3g}, "
            f"{lam[1]:.3g}, {lam[2]:.3g} Å²), so no plane normal is defined: the "
            "points lie on a line, or spread alike in every direction; restrain "
            "a set that is close to one plane, or use bond and angle restraints")
    return _Plane(ip, _atom_paths.bases(ip, phase.atoms), list(at), Rs, ts, ns, r.sigma, r.weight,
                  vec[:, 0].copy())


def _resolve_torsion(phase, ip, place, cell, r, at) -> _Torsion:
    """Freeze each entry's image along the chain; refuse a straight bond angle.

    The first entry sits where it is stored unless an image is named; every
    other entry left ``None`` takes the image of its atom nearest the entry
    before it, so A–B–C–D follows the chain's own bonds.
    """
    codes = r.symmetries or [None] * 4
    eye, zero = np.eye(3), np.zeros(3)
    Rs, ts, ns = [], [], []
    prev = None
    for m, (j, code) in enumerate(zip(at, codes, strict=True)):
        if m == 0 and code is None:
            rot, t, n = eye, zero, zero
        else:
            rot, t, n = place(j, prev, _atom_xyz(phase, j), code)
        Rs.append(rot)
        ts.append(t)
        ns.append(n)
        prev = rot @ _atom_xyz(phase, j) + t + n
    item = _Torsion(ip, _atom_paths.bases(ip, phase.atoms), list(at), Rs, ts, ns,
                    float(r.target_deg), r.sigma, r.weight)
    values = _phase_values(phase, ip, cell)
    if not _torsion_defined(item, values):
        labels = list(r.atoms)
        raise ValueError(
            f"torsion restraint on {phase.name!r} atoms {labels}: a bond angle "
            "of the chain is straight (or two of its atoms coincide), so no "
            "torsion is defined; restrain a chain whose A-B-C and B-C-D angles "
            "are bent")
    return item


def _phase_values(phase, ip: int, cell) -> dict:
    """The value dict a host-side geometry function reads, for one phase."""
    out = {f"phases.{ip}.cell.{k}": float(v) for k, v in zip(_CELL_NAMES, cell,
                                                              strict=True)}
    for base, a in zip(_atom_paths.bases(ip, phase.atoms), phase.atoms, strict=True):
        for c in _XYZ:
            out[f"{base}.{c}"] = float(getattr(a, c).value)
    return out


def _atom_xyz(phase, j: int) -> np.ndarray:
    a = phase.atoms[j]
    return np.array([a.x.value, a.y.value, a.z.value], dtype=np.float64)


def _phase_symops(phase) -> list:
    """``(R, t)`` of each operation the phase's group lists, which a code counts in."""
    from ..crystallography.symmetry import resolve_group
    from .geometry import _symop_table  # geometry imports this module

    return _symop_table(resolve_group(phase.space_group, phase.symmetry_operations))


def _placer(phase, sites, g, room=None):
    """``place(j, reference, x_j, code) -> (R, t, n)``: the image a restraint names.

    The one reader of a restraint's code.  It counts in the space group's own
    list, the one the geometry table prints from, so the image is the same
    whatever orbit split the stage counts atom ``j`` by (WP-2435).  With no
    code the image is the nearest one (:func:`_nearest_image`), over
    ``sites``, the phase's :class:`PhaseSites`.
    """
    symops = None

    def place(j, reference, base_xyz, code):
        nonlocal symops
        if code is None:
            return _nearest_image(sites, j, reference, base_xyz, g, room)
        from .geometry import place_code  # geometry imports this module

        if symops is None:
            symops = _phase_symops(phase)
        return place_code(code, symops,
                          f"phase {phase.name!r}, atom {phase.atoms[j].label!r}")

    return place


def _anti_bump_ends(phase, place, i: int, j: int, code) -> list[np.ndarray]:
    """Where an anti-bump row's second atom can sit: one place, or two.

    A stored step can hold a row as the release that wrote it did, on a number
    with two readings or a shift no code writes (:mod:`rietx._symcode`).  A fit
    refuses such a row.  What is searched after one still counts it, at every
    image its text names (WP-2435).
    """
    x_i, x_j = _atom_xyz(phase, i), _atom_xyz(phase, j)
    if code is not None and _symcode.fault(code) is not None:
        if _symcode.no_operation(code):
            code = None  # its shift was dropped for the nearest image
        else:
            symops = _phase_symops(phase)
            return [symops[op][0] @ x_j + symops[op][1] + shift
                    for op, shift in _symcode.held_images(code)]
    rot, tr, n = place(j, x_i, x_j, code)
    return [rot @ x_j + tr + n]


def _nearest_image(sites, j, reference, base_xyz, g, room=None):
    """Freeze (R, t, n) for the image of atom ``j`` nearest ``reference``.

    The minimum-image search enumerates the atom's
    frozen orbit ops × a lattice shell and keeps the closest (non-coincident)
    image, measured with the compile-time metric ``g``.  The first pass over
    :data:`MIN_IMAGE_SHELL` finds some image at distance d; every image nearer
    than d lies within the shell ``geometry._shell(g, d)`` spans (the
    plane-spacing bound), so the second pass over that shell is complete in
    any cell, reduced or not.

    The shell is centred, per op, on the lattice vector that brings the image
    nearest ``reference`` (``round(reference − R·x − t)``), so the search does
    not depend on which unit cell a coordinate happens to be stored in.  A
    shell around n = 0 missed the image whenever the two stored coordinates
    differed by more than about one cell after the operation — an atom at
    x = 1.05 and its partner's ``−x`` image at x = −1.1 — and then froze a
    distant image as "nearest".  Coordinates outside [0, 1) are ordinary: CIFs
    store a molecule whole across a cell edge, and a rigid body places its
    atoms about an origin anywhere.
    """
    ops_r, ops_t = sites.ops[j]
    m = len(ops_r)
    from .geometry import _shell  # geometry imports this module

    def nearest(shifts, best=None):
        # a tie keeps the image found first, so a second pass changes the
        # answer only where it finds a strictly nearer one
        for mi in range(m):
            img0 = ops_r[mi] @ base_xyz + ops_t[mi]
            centre = np.round(reference - img0)
            for s in shifts:
                n = centre + s
                dx = img0 + n - reference
                d2 = float(dx @ (g @ dx))
                if d2 < _COINCIDENT_D2:
                    continue
                if best is None or d2 < best[0]:
                    best = (d2, mi, n)
        return best

    shell = range(-MIN_IMAGE_SHELL, MIN_IMAGE_SHELL + 1)
    best = nearest(np.array([(na, nb, nc) for na in shell for nb in shell
                             for nc in shell], dtype=np.float64))
    if best is None:  # every image coincident (a self-restraint at the origin)
        return (np.asarray(ops_r[0], dtype=np.float64),
                np.asarray(ops_t[0], dtype=np.float64),
                np.zeros(3, dtype=np.float64))
    best = nearest(_shell(g, math.sqrt(best[0]), room), best)
    _, mi, n = best
    return (np.asarray(ops_r[mi], dtype=np.float64),
            np.asarray(ops_t[mi], dtype=np.float64), n)


# ----------------------------------------------------------------------
# traceable residual value (xp ops — one differentiable function)
# ----------------------------------------------------------------------
def restraint_residual(compiled: CompiledRestraints, values: dict):
    """√w·(computed − target)/σ rows, traceable: one per compiled restraint, and
    one per listed atom for a planarity item."""
    xp = get_backend()
    rows = []
    for it in compiled.items:
        if isinstance(it, _Plane):
            pref = math.sqrt(it.weight) / it.sigma
            rows.extend(d * pref for d in _plane_distances(it, values))
            continue
        if isinstance(it, _Torsion):
            rows.append(_torsion_deviation_traced(it, values)
                        * (math.sqrt(it.weight) / it.sigma))
            continue
        if isinstance(it, _Bond):
            computed, target = _bond_distance(it, values), it.target
        elif isinstance(it, _Angle):
            computed, target = _angle_deg(it, values), it.target_deg
        elif isinstance(it, _Linear):
            computed, target = _linear_value(it, values), it.target
        elif isinstance(it, _Formula):
            computed, target = it.expression.evaluate(it.bindings(values), xp), it.target
        else:  # _Value
            computed, target = values[it.path], it.target
        dev = computed - target
        side = getattr(it, "side", None)
        if side == "max":          # a tether: nothing inside its range
            dev = xp.maximum(dev, 0.0 * dev)
        elif side == "min":        # an anti-bump: nothing beyond its range
            dev = xp.minimum(dev, 0.0 * dev)
        rows.append(dev * (math.sqrt(it.weight) / it.sigma))
    return xp.stack(rows)


def _plane_distances(it: "_Plane", values: dict):
    """The signed distances (Å) of a planarity item's entries to their LS plane.

    Traceable: the normal is ``xp.linalg.eigh``'s eigenvector of the smallest
    eigenvalue of the Cartesian scatter matrix, signed against the frozen
    compile-time normal (the sign has zero derivative, and +1 where the two
    are perpendicular).
    """
    xp = get_backend()
    ip = it.phase
    amat = cartesian_frame(_cell_tuple(values, ip))
    pts = xp.stack([
        xp.matmul(amat, xp.asarray(R) @ _xyz_traced(values, it.bases, j, xp)
                  + xp.asarray(t) + xp.asarray(n))
        for j, R, t, n in zip(it.atoms, it.R, it.t, it.n, strict=True)])
    d = pts - xp.sum(pts, axis=0) / len(it.atoms)
    scatter = xp.einsum("ki,kj->ij", d, d)
    _, vec = xp.linalg.eigh(scatter)
    normal = vec[:, 0]
    # sign(0) = 0 would zero the whole plane where the normal turns
    # perpendicular to the frozen one; the numpy twin takes +1 there
    dot = xp.sum(normal * xp.asarray(it.normal))
    normal = normal * xp.where(dot >= 0.0, 1.0 + 0.0 * dot, -1.0 + 0.0 * dot)
    dist = xp.matmul(d, normal)
    return [dist[m] for m in range(len(it.atoms))]


def _torsion_deviation_traced(it: "_Torsion", values: dict):
    """The circular difference φ − target in degrees, traceable.

    φ = atan2(|b₂|·b₁·(b₂×b₃), (b₁×b₂)·(b₂×b₃)) with bₖ the Cartesian bond
    vectors along the chain (see :func:`_torsion_geometry_np`), and the
    difference is taken as atan2(sin(φ − t), cos(φ − t)) from the same two
    arguments, so the row is smooth wherever φ is, 180° included.
    """
    xp = get_backend()
    ip = it.phase
    amat = cartesian_frame(_cell_tuple(values, ip))
    p = [xp.matmul(amat, xp.asarray(R) @ _xyz_traced(values, it.bases, j, xp)
                   + xp.asarray(t) + xp.asarray(n))
         for j, R, t, n in zip(it.atoms, it.R, it.t, it.n, strict=True)]
    b1, b2, b3 = p[1] - p[0], p[2] - p[1], p[3] - p[2]
    n1, n2 = _cross_traced(b1, b2, xp), _cross_traced(b2, b3, xp)
    y = xp.sqrt(xp.sum(b2 * b2)) * xp.sum(b1 * n2)
    x = xp.sum(n1 * n2)
    tr = math.radians(it.target_deg)
    ct, st = math.cos(tr), math.sin(tr)
    return xp.degrees(xp.arctan2(y * ct - x * st, x * ct + y * st))


def _cross_traced(u, v, xp):
    return xp.stack([u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
                     u[0] * v[1] - u[1] * v[0]])


def _cell_tuple(values: dict, ip: int) -> tuple:
    return tuple(values[f"phases.{ip}.cell.{k}"] for k in _CELL_NAMES)


def _xyz_traced(values: dict, bases: tuple[str, ...], j: int, xp):
    return xp.stack([values[f"{bases[j]}.{c}"] for c in _XYZ])


def _bond_distance(it: _Bond, values: dict):
    xp = get_backend()
    ip = it.phase
    x_i = _xyz_traced(values, it.bases, it.i, xp)
    x_j = _xyz_traced(values, it.bases, it.j, xp)
    dx = xp.asarray(it.R) @ x_j + xp.asarray(it.t) + xp.asarray(it.n) - x_i
    g = direct_metric_tensor(*_cell_tuple(values, ip))
    return xp.sqrt(dx @ (g @ dx))


def _angle_deg(it: _Angle, values: dict):
    xp = get_backend()
    ip = it.phase
    x_i = _xyz_traced(values, it.bases, it.i, xp)
    x_j = _xyz_traced(values, it.bases, it.j, xp)
    x_k = _xyz_traced(values, it.bases, it.k, xp)
    u = xp.asarray(it.Ri) @ x_i + xp.asarray(it.ti) + xp.asarray(it.ni) - x_j
    v = xp.asarray(it.Rk) @ x_k + xp.asarray(it.tk) + xp.asarray(it.nk) - x_j
    g = direct_metric_tensor(*_cell_tuple(values, ip))
    cos = (u @ (g @ v)) / xp.sqrt((u @ (g @ u)) * (v @ (g @ v)))
    cos = xp.clip(cos, -_COS_CLAMP, _COS_CLAMP)
    return xp.degrees(xp.arccos(cos))


# ----------------------------------------------------------------------
# host-numpy geometry + analytic partials (Jacobian support, never traced)
# ----------------------------------------------------------------------
_DEG = math.pi / 180.0


def _metric_g(cell) -> np.ndarray:
    a, b, c, al, be, ga = (float(v) for v in cell)
    ca, cb, cg = np.cos(np.radians([al, be, ga]))
    return np.array([[a * a, a * b * cg, a * c * cb],
                     [a * b * cg, b * b, b * c * ca],
                     [a * c * cb, b * c * ca, c * c]], dtype=np.float64)


def _metric_g_derivs(cell) -> list[np.ndarray]:
    """The six exact ∂G/∂{a,b,c,α,β,γ} (angles in degrees, hence the π/180)."""
    a, b, c, al, be, ga = (float(v) for v in cell)
    ca, cb, cg = np.cos(np.radians([al, be, ga]))
    sa, sb, sg = np.sin(np.radians([al, be, ga]))
    z = 0.0
    dal, dbe, dga = -b * c * sa * _DEG, -a * c * sb * _DEG, -a * b * sg * _DEG
    return [
        np.array([[2 * a, b * cg, c * cb], [b * cg, z, z], [c * cb, z, z]]),
        np.array([[z, a * cg, z], [a * cg, 2 * b, c * ca], [z, c * ca, z]]),
        np.array([[z, z, a * cb], [z, z, b * ca], [a * cb, b * ca, 2 * c]]),
        np.array([[z, z, z], [z, z, dal], [z, dal, z]]),
        np.array([[z, z, dbe], [z, z, z], [dbe, z, z]]),
        np.array([[z, dga, z], [dga, z, z], [z, z, z]]),
    ]


def _xyz_np(values: dict, bases: tuple[str, ...], j: int) -> np.ndarray:
    return np.array([values[f"{bases[j]}.{c}"] for c in _XYZ],
                    dtype=np.float64)


def _bond_value_np(it: _Bond, values: dict) -> float:
    ip = it.phase
    g = _metric_g(_cell_tuple(values, ip))
    dx = it.R @ _xyz_np(values, it.bases, it.j) + it.t + it.n - _xyz_np(values, it.bases, it.i)
    return math.sqrt(float(dx @ (g @ dx)))


def _angle_value_np(it: _Angle, values: dict) -> float:
    theta, _ = _angle_geometry_np(it, values)
    return theta


def _angle_geometry_np(it: _Angle, values: dict):
    ip = it.phase
    cell = _cell_tuple(values, ip)
    g = _metric_g(cell)
    u = it.Ri @ _xyz_np(values, it.bases, it.i) + it.ti + it.ni - _xyz_np(values, it.bases, it.j)
    v = it.Rk @ _xyz_np(values, it.bases, it.k) + it.tk + it.nk - _xyz_np(values, it.bases, it.j)
    gu, gv = g @ u, g @ v
    su, sv, p = float(u @ gu), float(v @ gv), float(u @ gv)
    root = math.sqrt(su * sv) if su > 0.0 and sv > 0.0 else 0.0
    cos = min(max(p / root, -_COS_CLAMP), _COS_CLAMP) if root > 0.0 else 0.0
    theta = math.degrees(math.acos(cos))
    return theta, dict(u=u, v=v, gu=gu, gv=gv, su=su, sv=sv, p=p,
                       root=root, cos=cos, g=g, cell=cell)


def restraint_partials(compiled: CompiledRestraints, values: dict, table,
                       *, gross: np.ndarray | None = None) -> np.ndarray:
    """∂row_i/∂p_phys as (n_rows × n_entries), physical-parameter columns.

    The affine constraint chain ∂p_phys/∂θ = C·dφ/du is applied by the caller
    (``J[restr, :n_table] = (R_phys @ C.toarray()) · dpdu``), so this need only
    write each row's partials against the *entry* dot-paths it touches — atom
    x/y/z and the six cell parameters for bond/angle, the target path for a
    value restraint.  DOF chaining then falls out of the shared C the analytic
    structural columns use.

    ``gross``, an array of the same shape, is filled in the same pass with
    each row's **gross** partials: the sum of the absolute values of every
    term that adds into an entry, before they cancel.  It is what
    ``model.geometry``'s cancellation floor scales by, because a torsion held
    fixed by symmetry has partials that cancel between two images of one atom
    — every entry's net partial is roundoff, so a floor scaled by the net
    partials would be roundoff too (WP-1815).  A row of any other kind takes
    the absolute value of its net row, the scale the floor always had.
    """
    idx = table._paths
    r_phys = np.zeros((compiled.n_rows, len(table.entries)), dtype=np.float64)
    row = 0
    for it in compiled.items:
        pref = math.sqrt(it.weight) / it.sigma
        if isinstance(it, _Plane):
            _plane_row_partials(r_phys, row, it, values, idx, pref)
            row += it.n_rows
            continue
        if isinstance(it, _Torsion):
            _torsion_row_partials(r_phys, row, it, values, idx, pref, gross=gross)
            row += 1
            continue
        if isinstance(it, _Bond):
            _bond_row_partials(r_phys, row, it, values, idx, pref)
        elif isinstance(it, _Angle):
            _angle_row_partials(r_phys, row, it, values, idx, pref)
        elif isinstance(it, _Linear):  # ∂row/∂pₖ = cₖ·√w/σ, constant
            for path, c in zip(it.paths, it.coefficients, strict=True):
                r_phys[row, idx[_linear_path(it, path, idx)]] += c * pref
        elif isinstance(it, _Formula):  # ∂row/∂pₖ = √w/σ · ∂f/∂pₖ, exact
            _, grad = it.expression.gradient(it.bindings(values), it.names)
            for path, g in zip(it.paths, grad, strict=True):
                r_phys[row, idx[path]] += float(g) * pref
        else:  # _Value: ∂row/∂path = √w/σ
            r_phys[row, idx[it.path]] += pref
        if gross is not None:
            gross[row] = np.abs(r_phys[row])
        row += 1
    return r_phys


def _plane_geometry_np(it: _Plane, values: dict):
    """Host twin of :func:`_plane_distances`, with what the partials need."""
    ip = it.phase
    cell = _cell_tuple(values, ip)
    amat = np.asarray(cartesian_frame(cell), dtype=np.float64)
    frac = np.array([R @ _xyz_np(values, it.bases, j) + t + n for j, R, t, n
                     in zip(it.atoms, it.R, it.t, it.n, strict=True)])
    d = frac @ amat.T
    d = d - d.mean(axis=0)
    lam, vec = lapack.eigh(d.T @ d)
    normal = vec[:, 0] * (1.0 if float(vec[:, 0] @ it.normal) >= 0.0 else -1.0)
    return d @ normal, dict(cell=cell, amat=amat, frac=frac, d=d, lam=lam,
                            vec=vec, normal=normal)


def _plane_row_partials(r_phys, row0, it, values, idx, pref) -> None:
    """∂dₖ/∂p for every row of a planarity item (exact eigenvector derivative).

    With D_m the centred Cartesian points, M = Σ D_m D_mᵀ, n its unit
    eigenvector of the smallest eigenvalue λ and P = Σ_{i≠0} vᵢvᵢᵀ/(λᵢ − λ)
    the pseudo-inverse of M − λI, a move of point m gives
    dn = −P(dₘ I + D_m nᵀ)·dp_m (Magnus 1985, *Econometric Theory* 1, 179,
    Theorem 1), so ∂dₖ/∂p_m = n(δₖₘ − 1/N − D_mᵀPDₖ) − dₘPDₖ.  A fractional
    coordinate enters through p = A·(R·x + t + n); the cell through A, and
    since the distances depend on the points only through their inner
    products, dA = ½·A⁻ᵀ·∂G serves for every cell parameter.
    """
    dist, s = _plane_geometry_np(it, values)
    d, lam, vec, normal, amat = s["d"], s["lam"], s["vec"], s["normal"], s["amat"]
    n_pts = len(it.atoms)
    pinv = sum(np.outer(vec[:, i], vec[:, i]) / (lam[i] - lam[0]) for i in (1, 2))
    pd = d @ pinv                                  # row k: P·D_k
    a_inv_t = np.linalg.inv(amat).T
    dg = _metric_g_derivs(s["cell"])
    ip = it.phase
    for k in range(n_pts):
        row = row0 + k
        # g[m] = ∂d_k/∂p_m (Cartesian), for every point m
        coef = (np.arange(n_pts) == k) - 1.0 / n_pts - d @ pd[k]
        g = coef[:, None] * normal[None, :] - dist[:, None] * pd[k][None, :]
        for m, (j, R) in enumerate(zip(it.atoms, it.R, strict=True)):
            _scatter_xyz(r_phys, row, idx, it.bases, j, pref * (R.T @ (amat.T @ g[m])))
        cell_row = []
        for gq in dg:
            da = 0.5 * a_inv_t @ gq
            cell_row.append(pref * float(np.sum(g * (s["frac"] @ da.T))))
        _scatter_cell(r_phys, row, idx, ip, cell_row)


def _scatter_xyz(r_phys, row, idx, bases, j, vec3) -> None:
    for c, name in enumerate(_XYZ):
        r_phys[row, idx[f"{bases[j]}.{name}"]] += vec3[c]


def _scatter_cell(r_phys, row, idx, ip, vals6) -> None:
    for q, name in enumerate(_CELL_NAMES):
        r_phys[row, idx[f"phases.{ip}.cell.{name}"]] += vals6[q]


def _bond_row_partials(r_phys, row, it, values, idx, pref) -> None:
    ip = it.phase
    cell = _cell_tuple(values, ip)
    g = _metric_g(cell)
    dx = it.R @ _xyz_np(values, it.bases, it.j) + it.t + it.n - _xyz_np(values, it.bases, it.i)
    gdx = g @ dx
    d = math.sqrt(float(dx @ gdx))
    if d <= 0.0:  # coincident atoms: leave the row zero (dead but not a crash)
        return
    # a one-sided row (WP-1809) has zero slope on its flat side; at the kink
    # itself the slope is taken as zero, the side the row value is on
    if (it.side == "max" and d <= it.target) or (it.side == "min" and d >= it.target):
        return
    # ∂d/∂x_i = −(GΔx)/d ; ∂d/∂x_j = Rᵀ(GΔx)/d ; ∂d/∂cell_q = ΔxᵀG_q Δx / 2d
    _scatter_xyz(r_phys, row, idx, it.bases, it.i, pref * (-gdx / d))
    _scatter_xyz(r_phys, row, idx, it.bases, it.j, pref * (it.R.T @ gdx / d))
    _scatter_cell(r_phys, row, idx, ip,
                  [pref * float(dx @ (gq @ dx)) / (2.0 * d)
                   for gq in _metric_g_derivs(cell)])


def _angle_row_partials(r_phys, row, it, values, idx, pref) -> None:
    theta, s = _angle_geometry_np(it, values)
    su, sv, p, root, cos = s["su"], s["sv"], s["p"], s["root"], s["cos"]
    if root <= 0.0:
        return
    sin_t = math.sqrt(max(1.0 - cos * cos, 0.0))
    if sin_t <= 0.0:  # clamped to 0°/180° — ill-conditioned, leave zero
        return
    # θ (deg) = (180/π)·arccos(cos) ⇒ ∂θ/∂cos = −(180/π)/sinθ
    fac = -(180.0 / math.pi) / sin_t
    gu, gv, u, v = s["gu"], s["gv"], s["u"], s["v"]
    # ∂cosθ/∂u = (Gv − (p/su)Gu)/root ;  ∂cosθ/∂v = (Gu − (p/sv)Gv)/root
    dth_du = fac * (gv - (p / su) * gu) / root
    dth_dv = fac * (gu - (p / sv) * gv) / root
    ip = it.phase
    _scatter_xyz(r_phys, row, idx, it.bases, it.i, pref * (it.Ri.T @ dth_du))
    _scatter_xyz(r_phys, row, idx, it.bases, it.k, pref * (it.Rk.T @ dth_dv))
    _scatter_xyz(r_phys, row, idx, it.bases, it.j, pref * (-(dth_du + dth_dv)))
    cell_row = []
    for gq in _metric_g_derivs(s["cell"]):
        dp = float(u @ (gq @ v))
        dsu = float(u @ (gq @ u))
        dsv = float(v @ (gq @ v))
        dcos = (dp - (p / (2.0 * su * sv)) * (sv * dsu + su * dsv)) / root
        cell_row.append(pref * fac * dcos)
    _scatter_cell(r_phys, row, idx, ip, cell_row)


#: |b₁ × b₂|² or |b₂ × b₃|² at or below this fraction of the arms' squared
#: lengths' product is a straight (or collapsed) bond angle, where a torsion
#: is undefined: sin² of the angle, so it is ``restraints._COS_CLAMP``'s own
#: limit, 1 − cos² at the clamp, derived rather than chosen.
_TORSION_SIN2_FLOOR = 1.0 - _COS_CLAMP * _COS_CLAMP


def wrap_degrees(angle: float) -> float:
    """``angle`` mapped into (−180°, 180°], the cif_core torsion range."""
    out = math.remainder(float(angle), 360.0)
    return 180.0 if out <= -180.0 else out + 0.0


@functools.lru_cache(maxsize=16)
def _frame_np(cell: tuple) -> tuple[np.ndarray, np.ndarray, tuple]:
    """``cartesian_frame``, its inverse transpose and ``_metric_g_derivs`` for
    one cell, host-side and cached: a torsion row needs all three, and the
    geometry table asks for the same cell once per row at fit close."""
    amat = np.asarray(cartesian_frame(cell), dtype=np.float64)
    amat.setflags(write=False)
    a_inv_t = np.linalg.inv(amat).T
    a_inv_t.setflags(write=False)
    return amat, a_inv_t, tuple(_metric_g_derivs(cell))


def _torsion_geometry_np(it: _Torsion, values: dict):
    """φ (degrees, in (−180, 180]) and what the partials need, host-side.

    Klyne & Prelog (1960, *Experientia* 16, 521) define the sign: looking
    along B → C, φ > 0 when B–A turns clockwise, by less than 180°, to
    eclipse C–D.  With b₁ = B − A, b₂ = C − B, b₃ = D − C in Cartesian
    coordinates and n₁ = b₁ × b₂, n₂ = b₂ × b₃,

        φ = atan2(|b₂|·b₁·n₂, n₁·n₂)

    which is exact at 0° and 180°, where arccos of the normals' cosine loses
    its derivative (the singularity Blondel & Karplus 1996, *J. Comput.
    Chem.* 17, 1132, set out to remove).
    """
    ip = it.phase
    cell = tuple(float(v) for v in _cell_tuple(values, ip))
    amat, a_inv_t, dg = _frame_np(cell)
    frac = np.array([R @ _xyz_np(values, it.bases, j) + t + n for j, R, t, n
                     in zip(it.atoms, it.R, it.t, it.n, strict=True)])
    p = frac @ amat.T
    b1, b2, b3 = p[1] - p[0], p[2] - p[1], p[3] - p[2]
    n1, n2 = _cross3(b1, b2), _cross3(b2, b3)
    lb2 = math.sqrt(float(b2 @ b2))
    phi = math.degrees(math.atan2(lb2 * float(b1 @ n2), float(n1 @ n2)))
    return wrap_degrees(phi), dict(cell=cell, amat=amat, a_inv_t=a_inv_t, dg=dg,
                                   frac=frac, b1=b1, b2=b2, b3=b3, n1=n1, n2=n2,
                                   lb2=lb2)


def _cross3(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """u × v for two 3-vectors (``np.cross`` costs 25 µs a call in a loop
    that runs once per torsion row at fit close)."""
    return np.array([u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
                     u[0] * v[1] - u[1] * v[0]])


def _torsion_defined(it: _Torsion, values: dict) -> bool:
    """Whether neither bond angle of the chain is straight (nor an arm zero)."""
    return _bent_chain(_torsion_geometry_np(it, values)[1])


def _bent_chain(s: dict) -> bool:
    b1, b2, b3, n1, n2 = s["b1"], s["b2"], s["b3"], s["n1"], s["n2"]
    l1, l2, l3 = (float(v @ v) for v in (b1, b2, b3))
    return (min(l1, l2, l3) > 0.0
            and float(n1 @ n1) > _TORSION_SIN2_FLOOR * l1 * l2
            and float(n2 @ n2) > _TORSION_SIN2_FLOOR * l2 * l3)


def _torsion_cartesian_gradient(s: dict) -> np.ndarray:
    """∂φ/∂p for the four Cartesian points, (4, 3), in degrees per Å.

    With the end gradients ∂φ/∂A = −|b₂|·n₁/|n₁|² and ∂φ/∂D = |b₂|·n₂/|n₂|², the
    middle two follow from translation invariance and the bond projections,

        ∂φ/∂B = (b₃·b₂/|b₂|²)·∂φ/∂D − (1 + b₁·b₂/|b₂|²)·∂φ/∂A
        ∂φ/∂C = (b₁·b₂/|b₂|²)·∂φ/∂A − (1 + b₃·b₂/|b₂|²)·∂φ/∂D,

    analytic everywhere a torsion is defined, 0° and 180° included (a central
    difference of the value itself straddles the ±180° cut there and returned
    an esd of 6·10⁶°, #759 § 2).  Derived here from the atan2 form and checked
    against a central difference of φ away from the cut
    (``tests/test_geometry_torsions.py``); derivatives of this kind, free of
    the arccos singularity, are the subject of Blondel & Karplus (1996).
    """
    b1, b2, b3, n1, n2, lb2 = (s[k] for k in ("b1", "b2", "b3", "n1", "n2", "lb2"))
    l2sq = lb2 * lb2
    ga = -lb2 / float(n1 @ n1) * n1
    gd = lb2 / float(n2 @ n2) * n2
    f1, f3 = float(b1 @ b2) / l2sq, float(b3 @ b2) / l2sq
    gb = f3 * gd - (1.0 + f1) * ga
    gc = f1 * ga - (1.0 + f3) * gd
    return np.degrees(np.array([ga, gb, gc, gd]))


def _torsion_row_partials(r_phys, row, it, values, idx, pref, *,
                          gross: np.ndarray | None = None) -> None:
    """∂φ/∂p for a torsion row, fractional coordinates and cell.

    A fractional coordinate enters through p = A·(R·x + t + n); the cell
    through A.  φ is invariant under a rotation of the Cartesian frame, so it
    depends on A only through G = AᵀA, and dA = ½·A⁻ᵀ·∂G serves for every
    cell parameter, as for a plane (:func:`_plane_row_partials`).  A chain
    whose bond angle is straight has no torsion and leaves the row zero.
    ``gross`` receives every term's absolute value as well
    (:func:`restraint_partials`).
    """
    _, s = _torsion_geometry_np(it, values)
    if not _bent_chain(s):
        return
    grad = _torsion_cartesian_gradient(s)
    amat = s["amat"]
    ip = it.phase
    for m, (j, R) in enumerate(zip(it.atoms, it.R, strict=True)):
        term = pref * (R.T @ (amat.T @ grad[m]))
        _scatter_xyz(r_phys, row, idx, it.bases, j, term)
        if gross is not None:
            _scatter_xyz(gross, row, idx, it.bases, j, np.abs(term))
    a_inv_t = s["a_inv_t"]
    cell_row, cell_gross = [], []
    for gq in s["dg"]:
        da = 0.5 * a_inv_t @ gq
        per_atom = pref * np.sum(grad * (s["frac"] @ da.T), axis=1)
        cell_row.append(float(np.sum(per_atom)))
        cell_gross.append(float(np.sum(np.abs(per_atom))))
    _scatter_cell(r_phys, row, idx, ip, cell_row)
    if gross is not None:
        _scatter_cell(gross, row, idx, ip, cell_gross)


# ----------------------------------------------------------------------
# reporting
# ----------------------------------------------------------------------
def summarise_restraints(compiled: CompiledRestraints | None, values: dict,
                         weight_scale: float = 1.0, *,
                         held_once: tuple[list[bool], dict] | None = None):
    """A :class:`RestraintReport` of computed-vs-target deviations, or None.

    Deviations in units of σ are the headline — an over-tight restraint
    fighting the data shows up as a large ``deviation_over_sigma`` here
    (never hide a bad sub-fit).  ``restraint_chi2`` = Σ weight·(dev/σ)² is S_G at unit c_w.

    ``weight_scale`` is the stage's c_w (McCusker eq 7), recorded rather than
    applied: it is what turns the reported S_G into the penalty the fit
    actually minimised, and without it a reader of a result — which carries no
    plan — cannot tell a satisfied restraint from a barely-weighted one.

    ``held_once`` is a joint fit's ``(shared, values0)``.  Its residual holds a
    restraint ``shared`` flags once, from pattern 0
    (:func:`~rietx.optimize.least_squares._joint_restraint_layout`), so that
    restraint is read at ``values0``, pattern 0's, in every pattern's report,
    and every other one at ``values``.  The two differ only where a shared
    column decodes differently per pattern: a size coefficient is pattern 0's
    column times (λ_h/λ_0)^p in pattern h (WP-1131), and at pattern h's value
    the row would report a deviation nothing held (#1492 review).  The choice
    is per restraint, since one held once and one each pattern holds may read
    the same size (WP-1995).
    """
    if compiled is None:
        return None
    from ..schemas.results import RestraintReport, RestraintRow

    shared, values0 = held_once if held_once is not None else ([], values)
    own = values

    def named(ip, places):
        return [compiled.labels[ip][j] for j in places]

    rows = []
    chi2 = 0.0
    for k_item, it in enumerate(compiled.items):
        values = values0 if shared and shared[k_item] else own
        if isinstance(it, _Plane):
            dist, _ = _plane_geometry_np(it, values)
            for k, dk in enumerate(dist):
                dev_sig = float(dk) / it.sigma
                chi2 += it.weight * dev_sig * dev_sig
                rows.append(RestraintRow(
                    phase_index=it.phase, kind="planarity",
                    atoms=named(it.phase, [it.atoms[k]] + it.atoms[:k] + it.atoms[k + 1:]),
                    computed=float(dk), target=0.0, sigma=it.sigma,
                    weight=it.weight, deviation=float(dk),
                    deviation_over_sigma=dev_sig))
            continue
        if isinstance(it, _Torsion):
            computed, _ = _torsion_geometry_np(it, values)
            dev = wrap_degrees(computed - it.target_deg)
            dev_sig = dev / it.sigma
            chi2 += it.weight * dev_sig * dev_sig
            rows.append(RestraintRow(
                phase_index=it.phase, kind="torsion", atoms=named(it.phase, it.atoms),
                computed=computed, target=it.target_deg, sigma=it.sigma,
                weight=it.weight, deviation=dev, deviation_over_sigma=dev_sig))
            continue
        if isinstance(it, _Bond):
            computed, target = _bond_value_np(it, values), it.target
            kind = {"max": "tether", "min": "anti_bump"}.get(it.side, "bond")
            atoms, path, ph = named(it.phase, [it.i, it.j]), None, it.phase
        elif isinstance(it, _Angle):
            computed, target = _angle_value_np(it, values), it.target_deg
            kind, path, ph = "angle", None, it.phase
            atoms = named(ph, [it.i, it.j, it.k])
        elif isinstance(it, _Linear):
            computed, target = float(_linear_value(it, values)), it.target
            kind, atoms, path, ph = "linear", None, it.key, None
        elif isinstance(it, _Formula):
            computed, target = float(it.expression.evaluate(it.bindings(values))), it.target
            kind, atoms, path, ph = "expression", None, it.key, None
        else:  # _Value
            computed, target = float(values[it.path]), it.target
            kind, atoms, path, ph = "value", None, it.path, it.phase
        dev = computed - target
        if getattr(it, "side", None) == "max":
            dev = max(dev, 0.0)
        elif getattr(it, "side", None) == "min":
            dev = min(dev, 0.0)
        dev_sig = dev / it.sigma
        chi2 += it.weight * dev_sig * dev_sig
        rows.append(RestraintRow(
            phase_index=ph, kind=kind, atoms=atoms, path=path,
            computed=computed, target=target, sigma=it.sigma, weight=it.weight,
            deviation=dev, deviation_over_sigma=dev_sig))
    return RestraintReport(rows=rows, restraint_chi2=chi2, n_restraints=len(rows),
                           weight_scale=float(weight_scale))


# ----------------------------------------------------------------------
# building an anti-bump pair list (WP-1809)
# ----------------------------------------------------------------------
def _atom_places(phase) -> dict[str, int]:
    """Each atom's label and its place in ``Phase.atoms``."""
    return {a.label: k for k, a in enumerate(phase.atoms)}


def body_molecules(phase) -> dict[int, np.ndarray]:
    """Per rigid-body atom, where the atom sits in its own molecule (#1987).

    A body lists one atom per image under its origin's site group G_o, and
    the space group places the rest (WP-1807), so **the molecule is the stored
    atoms plus their images under G_o**.  Each g ∈ G_o fixes the origin o, so
    the image of a stored x is o + R_g·(x − o), with no lattice shift to
    choose.  At a general origin G_o is the identity alone and the molecule is
    the stored atoms, the body's own copy.  The images are those of the origin
    snapped onto its element, as the space group places them.  A body
    disordered across its site (occupancy 1/|G_o|, with or without a
    ``disorder_group``) is one molecule in the same sense: its images are its
    other orientations, never present beside it.

    Returns ``{atom index: (h, 3) fractional positions}``, the stored position
    first, for every atom of every body; atoms of no body are absent.  The
    anti-bump skip, :func:`body_own_rows`, the end-of-run search and the fixed
    geometry check read it, and so does the misfit check's released arm.
    """
    from ..crystallography.symmetry import resolve_group

    bodies = getattr(phase, "rigid_bodies", [])
    if not bodies:
        return {}
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    index = {a.label: k for k, a in enumerate(phase.atoms)}
    out: dict[int, np.ndarray] = {}
    for body in bodies:
        o, rots = _site_group(sg, body)
        rots = [r for r in rots if not np.array_equal(r, np.eye(3))]
        for label in body.atoms:
            if label not in index:
                continue
            x = _atom_xyz(phase, index[label])
            out[index[label]] = np.array([x, *(o + r @ (x - o) for r in rots)])
    return out


def _site_group(sg, body) -> tuple[np.ndarray, np.ndarray]:
    """The body's origin snapped onto its site element, and the rotations of
    the origin's site group.  The table accepts an origin up to ``SITE_TOL``
    off its element, and the space group's images are those of the snapped
    point, so o + R·(x − o) is measured about it, on the stored lattice branch.
    """
    from ..crystallography.symmetry import site_orbit

    o = np.asarray(body.origin.values(), dtype=np.float64)
    orbit = site_orbit(sg, o)
    snapped = o + ((np.asarray(orbit.position) - o + 0.5) % 1.0 - 0.5)
    return snapped, orbit.stabilizer.astype(np.float64)


def _in_molecule(y, images, g) -> bool:
    """Whether the fractional point ``y`` is one of ``images`` (a row of
    :func:`body_molecules`), to the coincidence distance."""
    dx = np.asarray(images) - np.asarray(y)
    return bool((np.einsum("ki,ij,kj->k", dx, g, dx) < _COINCIDENT_D2).any())


def anti_bump_restraints(phase, min_distance, *, sigma: float = 0.05,
                         weight: float = 1.0, margin: float = 0.5,
                         atoms=None, exclude_same_body: bool = True) -> list:
    """Every atom pair (with its symmetry image) that could bump, as rows.

    The candidate list, built **once** from the phase's present coordinates
    by the caller, who appends the rows to ``Phase.restraints``; explicit rows
    are kept for every stage, so the restraint row count never moves between
    stages.  (WP-1803's record has the engine freeze the list at plan compile;
    this builder is the caller-side form of the same freeze.)  A pair enters
    when its image distance is under its minimum plus ``margin`` (Å); a pair
    that later comes closer from outside the list is not seen by the
    list, which is what the margin is for; :func:`stale_anti_bump_pairs` names
    it at the end of a fit.

    ``min_distance`` is a number (every pair), a mapping from an unordered
    species pair ``(a, b)`` to Å, or a callable ``(species_i, species_j) ->
    Å | None``; a pair with no minimum gets no row (never a default nobody
    stated — #677's rule).  ``atoms`` restricts the first atom of each pair
    to those site labels; every atom is then a second atom, so a pair of two
    listed atoms comes back once per order.  Two atoms of one rigid body are skipped by default **in
    the body's own molecule**: the stored atoms and, for a body whose origin
    sits on a special position, their images under the origin's site group
    (:func:`body_molecules`, #1987).  Every other image is a neighbouring
    molecule and keeps its row.  The skip assumes
    the pair's distance is the template's, which holds for a pair no declared
    torsion moves.  A torsion turns its ``moves`` about its axis, so two atoms
    on opposite sides of it change distance, and such a pair is skipped too:
    **contacts inside the molecule are not checked** (WP-2144, #1507); a
    Z-matrix body's freed internals do the same (WP-1814).  A fit
    that turns a torsion or moves a Z-matrix internal of such a body warns
    ``RESTRAINT_BODY_CONTACTS_UNCHECKED``
    (:func:`body_own_rows`).  ``exclude_same_body=False``
    lists the body's own pairs like any other, the bonded ones included, each
    held to the same intermolecular minimum; as for every pair, only those
    inside the minimum plus ``margin`` at the present coordinates get a row,
    and :func:`stale_anti_bump_pairs` still skips the body's own pairs.

    Images: every operation of the second atom's orbit, times a lattice shell
    centred on the image's nearest lattice vector to the first atom and
    ⌈(r₀ + margin)·|a*ₖ|⌉ + 1 cells wide along each axis, so the list does not
    depend on which cell a coordinate is stored in.  A coincident image (an
    atom with itself, or on a special position with its own image) gets no
    row.  Rows
    come back as :class:`~rietx.schemas.structure.AntiBumpRestraint` with
    ``symmetry_j`` set, the image's code in the space group's own operations,
    so the compiled image is the one measured here on every later fit, also
    after the atom has landed on a special position (WP-2435).  Raises where
    an image is too many cells away for a code.
    """
    from .geometry import _symmetry_code  # geometry imports this module

    rows = []
    symops = _phase_symops(phase)
    for i, j, op, n, r0 in _contacts(phase, min_distance, symops, margin=margin,
                                     atoms=atoms, exclude_same_body=exclude_same_body):
        a, b = phase.atoms[i].label, phase.atoms[j].label
        code = _symmetry_code(symops, op, n)
        if code is None:
            raise ValueError(
                f"phase {phase.name!r}: the contact {a}-{b} is to an image "
                f"{tuple(int(v) for v in n)} cells away, too far for a symmetry code; "
                "bring the two atoms nearer by adding whole cells to the coordinates "
                "of one")
        rows.append(AntiBumpRestraint(atom_i=a, atom_j=b, min_distance=r0, sigma=sigma,
                                      weight=weight, symmetry_j=code))
    return rows


def _contacts(phase, min_distance, symops, *, margin: float, atoms=None,
              exclude_same_body: bool = True, every_op: bool = False):
    """The search of :func:`anti_bump_restraints`: ``(i, j, op, shift, r0)`` for each
    contact, ``op`` a place in ``symops``, the group's list.  Each separate image is
    tried once; ``every_op`` tries every operation, so an image on a special position
    comes once under each operation that gives it."""
    from ..crystallography.symmetry import resolve_group, site_orbit

    if callable(min_distance):
        rule = min_distance
    elif isinstance(min_distance, (int, float)):
        def rule(a, b, _r=float(min_distance)):
            return _r
    else:
        table = {tuple(sorted(k)): float(v) for k, v in min_distance.items()}

        def rule(a, b):
            return table.get(tuple(sorted((a, b))))
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    images = [range(len(symops)) if every_op else site_orbit(group, _atom_xyz(phase, j)).ops
              for j in range(len(phase.atoms))]
    g = _metric_g(phase.cell.lengths_angles())
    body_of = {label: b.name for b in getattr(phase, "rigid_bodies", [])
               for label in b.atoms}
    molecule = body_molecules(phase) if exclude_same_body else {}
    first = range(len(phase.atoms)) if atoms is None else _listed_atoms(phase, atoms)
    astar = np.sqrt(np.diag(np.linalg.inv(g)))      # reciprocal axis lengths, 1/Å
    for i in first:
        ai = phase.atoms[i]
        x_i = _atom_xyz(phase, i)
        for j, aj in enumerate(phase.atoms):
            if atoms is None and j < i:
                continue
            same_body = (exclude_same_body and ai.label in body_of
                         and body_of.get(aj.label) == body_of[ai.label])
            r0 = rule(ai.species, aj.species)
            if r0 is None:
                continue
            x_j = _atom_xyz(phase, j)
            for op in images[j]:
                rot, tr = symops[op]
                img = rot @ x_j + tr
                # the shell is centred on the image's nearest lattice vector, so
                # the list does not depend on which cell a coordinate is stored
                # in (a body placed about any origin, a free atom anywhere)
                centre = np.round(x_i - img)
                # and wide enough for the cut: |Δx_k| ≤ (r0 + margin)·|a*_k|
                reach = [range(-m, m + 1) for m in
                         np.ceil((r0 + margin) * astar).astype(int) + 1]
                # every shift at once, in the order a, b, c nested loops give
                shifts = centre + np.stack(np.meshgrid(*reach, indexing="ij"),
                                           axis=-1).reshape(-1, 3)
                dx = img + shifts - x_i
                d2 = np.einsum("ki,ij,kj->k", dx, g, dx)
                hit = (d2 >= _COINCIDENT_D2) & (np.sqrt(d2) < r0 + margin)
                for n in shifts[hit]:
                    if same_body and _in_molecule(img + n, molecule[j], g):
                        # the body's own molecule: its geometry is the
                        # template's; every other image is another
                        # molecule and is kept
                        continue
                    yield i, j, op, n, r0


def _listed_atoms(phase, atoms) -> list[int]:
    """The places of the atoms ``anti_bump_restraints(atoms=...)`` names by label.

    A place where a label belongs, or a label the phase lacks, raises before
    any work, as in a restraint itself (WP-2140).
    """
    from .._nearmiss import did_you_mean

    index = _atom_places(phase)
    if isinstance(atoms, str):
        raise ValueError(f"atoms takes a list of site labels, such as [{atoms!r}]")
    out = []
    for label in atoms:
        if label not in index:
            hint = (did_you_mean(label, index) if isinstance(label, str) else
                    f"atoms takes site labels, such as {next(iter(index))!r}, "
                    "and not places in the list")
            raise ValueError(f"atoms names {label!r}, which phase {phase.name!r} "
                             "does not have" + (f"; {hint}" if hint else ""))
        out.append(index[label])
    return out


def body_own_rows(phase) -> dict[str, int]:
    """Per rigid body with a torsion or a Z-matrix, its anti-bump rows inside its molecule (WP-2144).

    A row is inside the body's own molecule when both atoms are the body's and
    the image is the stored atom or one of its images under the origin's site
    group (:func:`body_molecules`, the builder's skip, #1987).  Under
    ``exclude_same_body=True`` (the default) the count is 0, unless a member
    came onto a special position after the rows were built: a row to its own
    image then ends on the member itself.  A stored row with two readings
    counts where both are inside.  Whatever the
    count, :func:`stale_anti_bump_pairs` skips the body's own pairs, so a pair
    a torsion folds and no row holds is never reported: that is why a body is
    listed with any count.  A Z-matrix body is listed for the same reason,
    since a freed internal moves most of its pairs (WP-1814).  A body with
    neither keeps its template distances and is left out.  Empty when the
    phase has no anti-bump row.
    Keys come in ``Phase.rigid_bodies`` order.
    """
    from ..crystallography.structure_factor import compile_phase_sites

    listed = [r for r in phase.restraints if isinstance(r, AntiBumpRestraint)]
    bodies = [b for b in getattr(phase, "rigid_bodies", []) if b.torsions or b.zmatrix]
    if not listed or not bodies:
        return {}
    index = {a.label: k for k, a in enumerate(phase.atoms)}
    g = _metric_g(phase.cell.lengths_angles())
    place = _placer(phase, compile_phase_sites(phase), g)
    molecule = body_molecules(phase)
    out: dict[str, int] = {}
    for body in bodies:
        members = set(body.atoms)
        count = 0
        for r in listed:
            if r.atom_i not in members or r.atom_j not in members:
                continue
            i, j = index[r.atom_i], index[r.atom_j]
            count += all(_in_molecule(end, molecule[j], g)
                         for end in _anti_bump_ends(phase, place, i, j, r.symmetry_j))
        out[body.name] = count
    return out


#: two contacts of one atom pair are one contact when their distances agree to
#: this (Å): a symmetry copy of a listed contact is restrained by its row
_SAME_CONTACT_A = 1e-6


def _inside_contacts(phase, listed):
    """Every contact inside its r₀ at the phase's coordinates, listed or not.

    r₀ is read off the rows: per unordered species pair, the largest
    ``min_distance`` any row of that pair states; a species pair with no row
    is not searched (#677's rule: no minimum nobody gave).  Returns
    ``(key, distance, r0)`` with ``key = (atom_i, atom_j, operation, shift)``
    naming the contact itself, its atoms by label and its operation by place in
    the group's list, in the builder's own order.  Not a symmetry code, which
    an image outside −5 to +4 cells has none of.  Every operation is tried, so a
    contact has the same keys before and after its atom comes onto a special
    position.
    """
    sp = {a.label: a.species for a in phase.atoms}
    rule: dict[tuple[str, str], float] = {}
    for r in listed:
        key = tuple(sorted((sp[r.atom_i], sp[r.atom_j])))
        rule[key] = max(rule.get(key, 0.0), r.min_distance)
    g = _metric_g(phase.cell.lengths_angles())
    symops = _phase_symops(phase)
    out = []
    for i, j, op, n, r0 in _contacts(phase, rule, symops, margin=0.0, every_op=True):
        rot, tr = symops[op]
        dx = rot @ _atom_xyz(phase, j) + tr + n - _atom_xyz(phase, i)
        d = math.sqrt(float(dx @ (g @ dx)))
        out.append(((phase.atoms[i].label, phase.atoms[j].label, op,
                     tuple(int(v) for v in n)), d, r0))
    return out


def _on_landed_positions(phase):
    """``phase`` with each atom at a special position exactly on it."""
    from ..crystallography.symmetry import resolve_group, site_orbit
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    atoms = []
    for j, atom in enumerate(phase.atoms):
        x = _atom_xyz(phase, j)
        at = np.asarray(site_orbit(sg, x).position)
        # ``model_copy`` checks no limit, and one can lie between the atom and
        # the position
        atoms.append(atom.model_copy(update={
            name: getattr(atom, name).model_copy(update={"value": float(v)})
            for name, v in zip(_XYZ, x + (at - x + 0.5) % 1.0 - 0.5, strict=True)}))
    return phase.model_copy(update={"atoms": atoms})


def anti_bump_contact_keys(phase) -> frozenset:
    """The contacts inside their r₀ right now, as keys for ``since=`` (WP-1809).

    Take it at the coordinates a fit *starts* from and hand it to
    :func:`stale_anti_bump_pairs` at the answer, which then reports only a
    contact that was not inside r₀ then.  Empty when the phase has no
    anti-bump row.  An atom on a special position is measured on the position
    itself, as there.
    """
    listed = [r for r in phase.restraints if isinstance(r, AntiBumpRestraint)]
    if not listed:
        return frozenset()
    return frozenset(k for k, _, _ in _inside_contacts(_on_landed_positions(phase), listed))


def stale_anti_bump_pairs(phase, *, since=None) -> list[tuple[str, str, float, float]]:
    """Contacts inside their minimum that no anti-bump row restrains (WP-1809).

    The caller builds the pair list once (:func:`anti_bump_restraints`), so a
    pair that drifts inside r₀ from outside it gets no row.  This searches the
    phase at its present coordinates as the builder does (no margin) and
    returns ``(atom_i, atom_j, distance, r0)``, the atoms by label in the order
    the phase lists them, for every contact closer than
    its r₀ that matches no row, sorted by how far inside r₀ it sits.

    **``since`` is what makes "entered from outside" true.**  The list does
    not remember the coordinates it was built from, so a pair the caller left
    out on purpose (a bonded C–C under a 3.3 Å rule) is indistinguishable
    from a drifted one by the answer alone.  ``since`` is
    :func:`anti_bump_contact_keys` taken at the coordinates the run started
    from: a contact inside r₀ there is the caller's own state and is never
    named.  Without it, every unlisted contact under r₀ is returned.

    r₀ is the strictest ``min_distance`` any row states for the contact's
    species pair, so a contact is held to a minimum a row of its *species*
    stated, not necessarily one for its atoms.  A contact is matched to a row
    of the same two atoms whose image sits at the same distance (to
    ``_SAME_CONTACT_A``), so a symmetry copy of a listed contact is not
    named.  A body's own pairs inside its own molecule (:func:`body_molecules`)
    are skipped, as the builder skips them, including a pair a declared
    torsion has folded together
    (WP-2144): those are never named here.  Empty when the phase has no
    anti-bump row.

    An atom on a special position is measured on the position itself, where the
    images that met there are one contact: a solver stops a little off it.
    """
    from ..crystallography.structure_factor import compile_phase_sites

    listed = [r for r in phase.restraints if isinstance(r, AntiBumpRestraint)]
    if not listed:
        return []
    phase = _on_landed_positions(phase)
    g = _metric_g(phase.cell.lengths_angles())
    place = _placer(phase, compile_phase_sites(phase), g)
    index = _atom_places(phase)
    known: dict[tuple[str, str], list[float]] = {}
    for r in listed:
        i, j = index[r.atom_i], index[r.atom_j]
        key = tuple(sorted((r.atom_i, r.atom_j), key=index.__getitem__))
        for end in _anti_bump_ends(phase, place, i, j, r.symmetry_j):
            dx = end - _atom_xyz(phase, i)
            known.setdefault(key, []).append(math.sqrt(float(dx @ (g @ dx))))
    out = []
    seen: set[tuple[str, str, float]] = set()
    for ck, d, r0 in _inside_contacts(phase, listed):
        if since is not None and ck in since:
            continue
        key = tuple(sorted(ck[:2], key=index.__getitem__))
        if any(abs(d - k) <= _SAME_CONTACT_A for k in known.get(key, ())):
            continue
        tag = (*key, round(d, 6))
        if tag in seen:
            continue
        seen.add(tag)
        out.append((key[0], key[1], d, r0))
    return sorted(out, key=lambda p: p[2] - p[3])


# ----------------------------------------------------------------------
# building a conserved elemental ratio (WP-1942, issue #212)
# ----------------------------------------------------------------------
def elemental_ratio_restraint(structure, numerator, denominator, ratio: float,
                              sigma: float, *, phases=None, weight: float = 1.0,
                              label: str | None = None):
    """A :class:`~rietx.schemas.structure.LinearRestraint` holding an elemental ratio.

    The moles of element E in a specimen are proportional to
    Σ_p S_p·V_p·n_{E,p}, where n_{E,p} is the occupancy-weighted count of E in
    one cell of phase p: Hill & Howard's (1987, *J. Appl. Cryst.* 20, 467)
    W_p ∝ S_p·(ZMV)_p, divided by the cell mass (ZM)_p, is the number of cells.
    So the ratio r = Σ_E∈num / Σ_E∈den is held by the row

        Σ_p a_p·S_p = 0,   a_p = V_p·(n_{num,p} − r·n_{den,p}) / D₀,

    which is linear in the scales, with constant partials.  D₀ =
    Σ_p S_p·V_p·n_{den,p} at the scales ``structure`` holds now.  The row is
    (D/D₀)·(r − ``ratio``), so at the declared scales ``sigma`` is a σ on the
    ratio itself, and away from them a σ of ``sigma``·D₀/D: declare it once
    the scales are refined, never from placeholder ones, and rebuild it where
    the scales drift (a series whose overall scale moves).

    ``numerator`` and ``denominator`` are element symbols (a string or an
    iterable of them); ``phases`` the phase indices the row spans, every
    phase by default.  Each index is a distinct integer from 0 to
    ``len(structure.phases) - 1``; any other is refused before anything is
    read, since a negative one would name a path no table holds.  A phase
    holding none of the elements has a zero coefficient and leaves the row;
    an element no spanned phase holds is
    refused by name, since a misspelt symbol would otherwise build a row that
    drives the other side's scales to zero.  So is a spanned phase
    whose ``intensities`` are not ``"structure"``: a Pawley phase's scale is
    held, an extracted table's is arbitrary, and the atoms of either may be
    placeholders.  Leave it out with ``phases``.  The cell volumes and the
    occupancies are read now and frozen.  The row records each occupancy it
    read (``occupancies``), and a fit whose occupancies have moved from them
    reports ``LINEAR_RESTRAINT_STALE``; a refined cell volume moves a
    coefficient by its own relative change and is not reported.  The
    declared ratio is the caller's input, and no result field stores it as
    measured.

    The coefficients assume Hill & Howard's relation as written, with no
    microabsorption correction: under Brindley's correction a phase's
    fraction is the scale times its τ, and this row does not carry it.
    """
    from ..crystallography.species import element_symbol
    from ..crystallography.symmetry import resolve_group
    from ..optimize.qpa import phase_zmv
    from ..schemas.structure import LinearRestraint

    num = {element_symbol(e) for e in
           ([numerator] if isinstance(numerator, str) else numerator)}
    den = {element_symbol(e) for e in
           ([denominator] if isinstance(denominator, str) else denominator)}
    if not num or not den:
        raise ValueError("an elemental ratio needs a numerator and a denominator")
    if num & den:
        raise ValueError(f"{sorted(num & den)} is on both sides of the ratio")
    if not (math.isfinite(ratio) and ratio >= 0.0):
        raise ValueError(f"ratio must be finite and non-negative, got {ratio}")
    n_phases = len(structure.phases)
    span = range(n_phases) if phases is None else _phase_span(phases, n_phases)
    terms: list = []
    occ: dict = {}
    held: set = set()
    d0 = 0.0
    rows = []
    for ip in span:
        phase = structure.phases[ip]
        if phase.intensities != "structure":
            raise ValueError(
                f"phase {ip} ({phase.name!r}) has intensities="
                f"{phase.intensities!r}: its intensities do not come from its "
                f"atoms, so its scale does not count its cells and the elements "
                f"it holds are not known here. Name the other phases with "
                f"phases=")
        zmv = phase_zmv(resolve_group(phase.space_group, phase.symmetry_operations),
                        phase.cell.lengths_angles(),
                        [(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
                         for a in phase.atoms])
        held |= {e for e, n in zmv.element_counts.items() if n > 0.0}
        n_num = sum(zmv.element_counts.get(e, 0.0) for e in num)
        n_den = sum(zmv.element_counts.get(e, 0.0) for e in den)
        d0 += float(phase.scale.value) * zmv.cell_volume * n_den
        rows.append((ip, zmv.cell_volume * (n_num - ratio * n_den)))
        if n_num + n_den > 0.0:
            occ.update({f"{base}.occ": float(a.occ.value) for base, a in
                        zip(_atom_paths.bases(ip, phase.atoms), phase.atoms, strict=True)})
    missing = sorted((num | den) - held)
    if missing:
        raise ValueError(
            f"no phase spanned holds {missing}; name elements by symbol "
            f"(the phases hold {sorted(held)})")
    if not d0 > 0.0:
        raise ValueError(
            f"no phase spanned holds {sorted(den)} at a positive scale, so the "
            f"ratio has no denominator")
    for ip, a in rows:
        if a != 0.0:
            terms.append((f"phases.{ip}.scale", a / d0))
    if not terms:
        raise ValueError("every coefficient is zero: no phase spanned holds "
                         "the elements named")
    return LinearRestraint(
        terms=terms, target=0.0, sigma=sigma, weight=weight,
        label=label or f"{'+'.join(sorted(num))}/({'+'.join(sorted(den))}) = {ratio:g}",
        occupancies=occ)


def _phase_span(phases, n_phases: int) -> list[int]:
    """``elemental_ratio_restraint``'s ``phases``, checked before any work.

    Each member is a distinct non-negative integer below ``n_phases``.  A
    negative index is refused rather than read from the end: it would build
    ``phases.-1.scale``, a path no table holds.
    """
    fix = (f"name each phase once by its index, 0 to {n_phases - 1}, or leave "
           f"phases=None for every phase")
    try:
        span = list(phases)
    except TypeError:
        raise TypeError(f"phases must be a list of phase indices, got {phases!r}; "
                        f"{fix}") from None
    seen: set[int] = set()
    for k, i in enumerate(span):
        if isinstance(i, bool) or not isinstance(i, (int, np.integer)):
            raise TypeError(f"phases[{k}] is {i!r}, not an integer; {fix}")
        if not 0 <= i < n_phases:
            raise ValueError(f"phases[{k}] is {int(i)}, but the structure has "
                             f"{n_phases} phase(s); {fix}")
        if int(i) in seen:
            raise ValueError(f"phases names phase {int(i)} twice; {fix}")
        seen.add(int(i))
    return [int(i) for i in span]
