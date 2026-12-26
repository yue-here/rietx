"""The rigid-body derived block (WP-1805): a body's atoms from its pose.

One :class:`~rietx.params.derived.DerivedBlock` per ``RigidBody``.  Inputs, in
this order: the phase's six cell entries (live, WP-1803's record), the body's
origin x, y, z (fractional; themselves anchored rows on the origin's site
basis), the k rotation DOFs θ (rad), and one twist increment δφ_t (degrees)
per named-bond torsion (WP-1808).  Outputs: x, y, z of every member atom, in
template order.  The map is

    x_i = o + M⁻¹(cell) · Exp(E·θ) · R₀ · T_i(φ₀ + δφ),

with T(φ) the template after its torsions (:func:`apply_torsions`).

with δω = E·θ the rotation increment in the Cartesian frame.  **k is the
template's inertia rank** (``fragments.Fragment.body_frame``): three, with
E = I, for any body that is not linear; two for a linear one, with E's columns
the two lab directions perpendicular to its axis R₀·u, since a rotation about
the axis moves nothing and a third DOF would be a flat direction that blinds
every atom's esd.

**On a special position E is read from the site** (WP-1807).  The origin's
stabiliser G_o fixes the axial directions W = span{M·v : v ∈ V}, with
V = ∩ ker(det(R)·R − I) (``wyckoff.axial_basis``; the law is Gallego et al.
2012, *J. Appl. Cryst.* 45, 1236, eq. 3), and a turn commutes with every
g ∈ G_o exactly when its axis lies in W: for an improper W_c,
W_c·[ω]×·W_cᵀ = [det(W_c)·W_c·ω]×.  So E is an orthonormal basis of
W ∩ span(R₀·A), A the template's inertia axes.  dim W is 0, 1 or 3, never 2
(a nontrivial proper rotation fixes one line), so the cases are: dim W = 3,
today's E; dim W = 1, W = span{n}, E = n for a body that is not linear, and
for a linear one n when the axis is perpendicular to it and nothing when it
is parallel, each to within the tilt that atoms typed within the site
tolerance can give it (:meth:`RigidBodyBlock._axis_tilt_bound`, in radians,
from :func:`site_reach` in Å), or, with no reach given (atoms not typed on a
site, so nothing was snapped), the nearer of the two untested; dim W = 0, no
rotation DOF at all.
``site_axes`` carries W in the Cartesian frame; it is cell-independent in
every setting but rhombohedral axes, which the table refuses for a site body.

Its Jacobian is closed-form, block by block (the design report's § 2.2):

* ∂x_i/∂o = I;
* ∂x_i/∂θ_j = Σ_k M⁻¹ · ∂R/∂δω_k · T_i · E_kj, with ∂R/∂δω_k from
  ``rotation.d_matrix_d_vector`` (Solà et al. 2018, eqs. 72, 145);
* ∂x_i/∂cell_q = −M⁻¹ · ∂M/∂cell_q · (x_i − o), from
  ``derived.d_cartesian_frame_d_cell``;
* ∂x_i/∂δφ_t = M⁻¹ · Exp(E·θ) · R₀ · ∂T_i/∂φ_t, the body-frame tangent
  propagated forward through the torsions in order
  (:meth:`RigidBodyBlock.body_tangents`).

An atom the body's own inputs do not move, one at a turn's centre or on a
torsion's axis line, gets exact zeros in their columns rather than rounding
residues (:meth:`RigidBodyBlock._zero_still_atoms`, WP-2314), so a column
summed over the cached site gradients is zero where the truth is.

**The increment composes at commit** (:meth:`RigidBodyBlock.commit_rotation`,
the record in ``docs/DESIGN.md``): R₀ ← Exp(δω)·R₀ and θ ← 0, so every stage
starts at the identity of the exponential map, where its Jacobian is never
singular (Triggs, McLauchlan, Hartley & Fitzgibbon 2000, *Bundle adjustment —
a modern synthesis*, LNCS 1883, § 2.2).  The same call returns the k × k
matrix ∂θ_old/∂θ_new that carries a solver outcome into the composed chart;
for a site body it is [[1]] (k = 1: J_l(ω*)·n = n when ω* ∥ n) and nothing
at all for k = 0.
**A torsion is an anchored rotation too** (WP-1808), composed by the same
commit (:meth:`RigidBodyBlock.commit_torsions`): φ₀ ← φ₀ + δφ, δφ ← 0.  About
one axis composing is addition, so its chart moves by a translation and
∂θ_old/∂θ_new is the identity on its columns; nothing about it needs
re-charting but the value.

TOPAS states the same chain for a body's esds (Coelho, *TOPAS-Academic V6
Technical Reference*, § 10.22.8): every body atom's coordinate is a function of
the body's parameters and its esd comes through them.
"""

from __future__ import annotations

import numpy as np

from ..backend import get_backend
from ..crystallography import rotation
from ..crystallography.fragments import Fragment
from ..crystallography.symmetry import _SITE_TOL_SLACK, SITE_TOL
from .derived import DerivedBlock, cartesian_frame, d_cartesian_frame_d_cell, fractional_frame

CELL_NAMES = ("a", "b", "c", "alpha", "beta", "gamma")
_DEG = np.pi / 180.0
#: a moved atom nearer its torsion's axis line than this (Å) does not move;
#: nor, in the block's partials, does an atom that one of the body's own
#: inputs moves by less than this per radian or per Å (``_zero_still_atoms``)
TORSION_STILL_TOL = 1e-6
#: How far ``site_orbit``'s snap can move a typed site, per fractional
#: coordinate: the snapped position is the mean of images each within
#: ``SITE_TOL`` × (1 + its slack) of the site, so the mean is too.  The
#: linear-body axis test's tilt bound is built on it (:func:`site_reach`).
_SNAP_REACH = SITE_TOL * (1.0 + _SITE_TOL_SLACK)


def site_reach(frame) -> float:
    """The farthest (Å) a typed atom on a site can sit from its symmetry element.

    The snapped position lies on the element, and the snap moves the atom by
    at most :data:`_SNAP_REACH` in each fractional coordinate.  |M·δ| is
    convex in δ, so over that box it peaks at a corner: the reach is
    :data:`_SNAP_REACH` × the longest of the cell's four body diagonals
    |M·(±1, ±1, ±1)|, with ``frame`` the Cartesian frame M.
    """
    m = np.asarray(frame, dtype=np.float64)
    corners = np.array([[1, 1, 1], [1, 1, -1], [1, -1, 1], [-1, 1, 1]], dtype=np.float64)
    return _SNAP_REACH * float(np.linalg.norm(corners @ m.T, axis=1).max())


def wrap_degrees(angle: float) -> float:
    """``angle`` (degrees) taken into (−180, 180], the ``_geom_torsion`` range.

    An angle already inside is returned bit for bit: the arithmetic of the
    wrap rounds (180 − (180 − 0.1) is 0.09999999999999432), and a record that
    moved at every commit would drift with nothing turning it.
    """
    angle = float(angle)
    if -180.0 < angle <= 180.0:
        return angle
    return 180.0 - (180.0 - angle) % 360.0


def _rodrigues(d, u, c, s):
    """R·d for the right-handed rotation by (cos, sin) = (c, s) about unit u.

    Rodrigues (1840, *J. Math. Pures Appl.* 5, 380):
    R·d = d cos φ + (u × d) sin φ + u (u·d)(1 − cos φ).
    ``d`` is one point (3,) or a stack (m, 3).
    """
    cross = np.cross(u, d)
    if d.ndim == 2:
        return d * c + cross * s + np.outer(d @ u, u) * (1.0 - c)
    return d * c + cross * s + u * (d @ u) * (1.0 - c)


def apply_torsions(points: np.ndarray, torsions, angles_deg) -> np.ndarray:
    """The body-frame points after each named-bond torsion, in order (WP-1808).

    ``torsions`` is a sequence of ``(axis_a, axis_b, moves)`` index triples
    into ``points``; torsion t turns ``moves`` by ``angles_deg[t]`` about the
    line from point ``axis_a`` to point ``axis_b`` (TOPAS's
    ``Rotate_about_points``, Coelho 2018, *J. Appl. Cryst.* 51, 210;
    *TOPAS-Academic V6 Technical Reference*, § 10.22.4), with the axis read
    off the points **as earlier torsions left them**.
    """
    pts = np.array(points, dtype=np.float64)
    for (ia, ib, moves), ang in zip(torsions, angles_deg, strict=True):
        a = pts[ia]
        v = pts[ib] - a
        u = v / np.linalg.norm(v)
        phi = float(ang) * _DEG
        pts[moves] = a + _rodrigues(pts[moves] - a, u, np.cos(phi), np.sin(phi))
    return pts


def compose_rotation(omega: np.ndarray, r0: np.ndarray) -> np.ndarray:
    """Exp(ω)·R₀, the re-exponentiation a commit performs (numpy).

    A module function so that a test can replace it with what skipping the
    re-exponentiation would do — (I + [ω]×)·R₀, or R₀ unchanged — and see the
    commit-time guard refuse the result.
    """
    return np.asarray(rotation.matrix_from_vector(np.asarray(omega, dtype=np.float64)),
                      dtype=np.float64) @ r0


def rotation_axes(template: np.ndarray) -> np.ndarray:
    """The template-frame rotation axes that move the body, (3, k) columns.

    The rows of ``Fragment.body_frame().rotation_axes`` (WP-1802): the
    identity for any body that is not linear (k = 3), the plane perpendicular
    to the axis for a linear one (k = 2).  A template whose points coincide has
    no rotation at all and is refused, naming why.
    """
    pts = np.asarray(template, dtype=np.float64)
    axes = Fragment(species=("X",) * len(pts), xyz=pts).body_frame().rotation_axes
    if axes.shape[0] < 2:
        raise ValueError(
            "a rigid body whose template points coincide has no orientation "
            "to refine; give its atoms distinct template positions")
    return np.array(axes.T, dtype=np.float64)


class ZMatrixMap:
    """A body's Z-matrix as its block evaluates it: T(ζ) = Z(ζ) − c₀ (WP-1814).

    Placement and its exact tangent are ``fragments.zmatrix_points`` (per Å
    for r, per degree for an angle or a dihedral); this holds what the block
    needs besides the values: each line's references, which lines are the
    body's atoms (``keep``, in ``RigidBody.atoms`` order; the rest are
    dummies), c₀, and the internal columns in the tangent's order, each as
    (line, name).  The values themselves are block inputs, so a stage that
    refines them hands them in on every call.
    """

    def __init__(self, refs, keep, c0, names, anchor_values):
        from ..crystallography.fragments import COLLINEAR_TOL, _collinear_sine, zmatrix_points
        from ..schemas.structure import ZLINE_INTERNALS

        self.refs = [tuple(int(k) for k in r) for r in refs]
        self.keep = np.asarray(keep, dtype=np.intp)
        self.c0 = np.asarray(c0, dtype=np.float64).reshape(3)
        self.names = list(names)
        #: (line, internal name) per column, the order of ``zmatrix_points``' ζ
        self.columns = [(i, n) for i in range(len(self.refs))
                        for n in ZLINE_INTERNALS[:min(i, 3)]]
        pos = zmatrix_points(self.refs, anchor_values, names=self.names)
        #: lines placed on the b–c line over a collinear b, c, d (angle 0° or
        #: 180°): the traced twin takes ``zmatrix_points``' on-line formula
        #: there, read at the anchor (a stage cannot open such a triple: the
        #: angle that would is refused, ``ParameterTable.refuse_free_internals``)
        self.on_line = frozenset(
            i for i, ref in enumerate(self.refs) if i >= 3
            and _collinear_sine(pos[ref[0]], pos[ref[1]], pos[ref[2]]) < COLLINEAR_TOL)

    def _values(self, zeta) -> list[tuple]:
        out, col = [], 0
        for i in range(len(self.refs)):
            w = min(i, 3)
            out.append(tuple(zeta[col:col + w]))
            col += w
        return out

    def points(self, zeta, *, tangents: bool = False):
        """T(ζ) over the atoms (n, 3); with ``tangents`` also ∂T/∂ζ (m, n, 3)."""
        from ..crystallography.fragments import zmatrix_points

        vals = self._values([float(v) for v in zeta])
        if not tangents:
            return zmatrix_points(self.refs, vals, names=self.names)[self.keep] - self.c0
        pos, tan = zmatrix_points(self.refs, vals, tangents=True, names=self.names)
        return pos[self.keep] - self.c0, tan[:, self.keep]

    def reach(self) -> list[frozenset[int]]:
        """Per column, the member atoms (indices into ``keep``) its internal can
        move: ``fragments.zmatrix_reach`` over the references, dummies dropped."""
        from ..crystallography.fragments import zmatrix_reach

        member = {int(line): j for j, line in enumerate(self.keep)}
        lines = zmatrix_reach(self.refs)
        return [frozenset(member[k] for k in lines[i] if k in member)
                for i, _ in self.columns]

    def points_traced(self, zeta) -> list:
        """T(ζ) over the atoms, a list of traced (3,) points: the placement of
        ``fragments._place`` in ``xp`` ops (the traced twin, M28), Coelho's
        (2015, *TOPAS-Academic V6 Technical Reference*, § 10.22.7, printed
        p. 103) as ``fragments``' module docstring fixes it."""
        xp = get_backend()
        vals = self._values(list(zeta))
        ex = xp.asarray(np.array([1.0, 0.0, 0.0]), dtype=np.float64)
        ez = xp.asarray(np.array([0.0, 0.0, 1.0]), dtype=np.float64)

        def unit(v):
            return v / xp.sqrt(xp.sum(v * v))

        def cross(a, b):
            return xp.stack([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
                             a[0] * b[1] - a[1] * b[0]])

        pos = []
        for i, ref in enumerate(self.refs):
            if i == 0:
                pos.append(ez * 0.0)
                continue
            r = vals[i][0]
            if i == 1:
                pos.append(ez * r)
                continue
            b, c = pos[ref[0]], pos[ref[1]]
            u = unit(b - c)
            th = xp.radians(vals[i][1])
            if i in self.on_line:
                pos.append(b - u * (r * xp.cos(th)))
                continue
            d = c + ex if i == 2 else pos[ref[2]]
            p = d - c
            p = unit(p - u * xp.sum(p * u))
            if i == 2:
                arm = p
            else:
                ph = xp.radians(vals[i][2])
                arm = p * xp.cos(ph) + cross(u, p) * xp.sin(ph)
            pos.append(b + (u * (-xp.cos(th)) + arm * xp.sin(th)) * r)
        c0 = xp.asarray(self.c0, dtype=np.float64)
        return [pos[int(i)] - c0 for i in self.keep]


class RigidBodyBlock(DerivedBlock):
    """x_i = o + M⁻¹·Exp(δω)·R₀·T_i for one body; see the module docstring."""

    #: inputs before the body's own: the six cell entries
    N_CELL = 6

    def __init__(self, *, phase_base: str, body_base: str, atom_bases: list[str],
                 template: np.ndarray, q0, torsions=(), angles=(), names=(),
                 site_axes=None, site_reach: float | None = None, labels=(),
                 zmatrix=None):
        self.template = np.asarray(template, dtype=np.float64)
        #: the Z-matrix (WP-1814): ``None``, or a :class:`ZMatrixMap`
        self.zmatrix = zmatrix
        #: the template-frame axes the rotation DOFs turn about, (3, k)
        self.body_axes = rotation_axes(self.template)
        #: W, the Cartesian axial directions the origin's site allows, (3, d)
        #: orthonormal with d ∈ {0, 1, 3}; ``None`` for a general origin
        self.site_axes = (None if site_axes is None or np.shape(site_axes)[1] == 3
                          else np.asarray(site_axes, dtype=np.float64).reshape(3, -1))
        #: the member atoms' labels, in template order, for the refusals
        self.labels = ([str(a) for a in labels]
                       or [str(i) for i in range(len(self.template))])
        #: the most (rad) a linear body's axis tilts off its site's plane or
        #: line with every atom within ``site_reach`` Å of it (:func:`site_reach`);
        #: ``None`` when no reach is given: the atoms were not typed on a site,
        #: so no snap bounds the tilt and the axis test does not apply (a body
        #: typed exactly still tilts by rounding, 5.5e-17 rad on Linux and up
        #: to 5.9e-16 rad on macOS arm64, which a bound of 0 would refuse;
        #: #1551's review)
        self.axis_tol = (None if site_reach is None
                         else self._axis_tilt_bound(float(site_reach)))
        self._set_anchor(np.asarray(q0, dtype=np.float64))
        #: (axis_a, axis_b, moves) index triples into the template (WP-1808)
        self.torsions = [(int(a), int(b), np.asarray(m, dtype=np.intp))
                         for a, b, m in torsions]
        #: φ₀, each torsion's anchor (degrees): its record, composed at commit
        self.phi0 = np.array(angles, dtype=np.float64).reshape(len(self.torsions))
        #: each torsion's declared name, for the refusals that name it
        self.names = [str(n) for n in names] or [str(t) for t in range(len(self.torsions))]
        self._refuse_still_torsions()
        self.inputs = (
            *(f"{phase_base}.cell.{n}" for n in CELL_NAMES),
            *(f"{body_base}.origin.{c}" for c in "xyz"),
            *self.rotation_paths(body_base),
            *self.twist_paths(body_base),
            *self.zmatrix_paths(body_base),
        )
        self.outputs = tuple(f"{a}.{c}" for a in atom_bases for c in "xyz")
        self.frame_inputs = self.inputs[:self.N_CELL]

    def _refuse_still_torsions(self) -> None:
        """A torsion whose moved atoms all lie on its axis line moves nothing.

        Read at the anchor, with the earlier torsions applied, since that is
        the geometry the torsion turns.  Its column would be identically zero:
        a parameter the data can never see, refused rather than reported.  An
        axis shorter than ``TORSION_STILL_TOL`` is refused too, before it is
        divided by: two coincident template points, or an earlier torsion that
        carried one axis atom onto the other, would otherwise put NaN on every
        atom of the body with no error.
        """
        pts = np.array(self.template, dtype=np.float64)
        for t, (ia, ib, moves) in enumerate(self.torsions):
            a = pts[ia]
            length = float(np.linalg.norm(pts[ib] - a))
            if not length >= TORSION_STILL_TOL:
                raise ValueError(
                    f"torsion {self.names[t]!r} has a zero-length axis: its two "
                    f"axis atoms are {length:.3g} Å apart (read at the anchor, "
                    "with the earlier torsions applied), so the axis direction "
                    "is undefined")
            u = (pts[ib] - a) / length
            d = pts[moves] - a
            off = np.linalg.norm(d - np.outer(d @ u, u), axis=1)
            if off.max() < TORSION_STILL_TOL:
                raise ValueError(
                    f"torsion {self.names[t]!r} moves nothing: every atom it moves lies on its "
                    "axis line, so its twist has no effect on the structure")
            phi = self.phi0[t] * _DEG
            pts[moves] = a + _rodrigues(d, u, np.cos(phi), np.sin(phi))

    def twist_paths(self, body_base: str) -> tuple[str, ...]:
        return tuple(f"{body_base}.torsions.{t}.twist" for t in range(len(self.torsions)))

    def zmatrix_paths(self, body_base: str) -> tuple[str, ...]:
        """The Z-matrix internals' paths, in the tangent's column order (WP-1814)."""
        if self.zmatrix is None:
            return ()
        return tuple(f"{body_base}.zmatrix.{i}.{name}" for i, name in self.zmatrix.columns)

    @property
    def _n_twist(self) -> int:
        return len(self.torsions)

    @property
    def n_rot(self) -> int:
        """The number of rotation DOFs, E's columns: the template's inertia rank
        (2 or 3) at a general origin, 0 or 1 on a site that fixes a direction."""
        return int(self.axes.shape[1])

    def _axis_tilt_bound(self, reach: float) -> float:
        """The most (rad) a linear body's axis tilts off its site's plane or line.

        Exact, from the template alone.  Let u be the template's axis, the
        principal axis of its points about their centroid, s_i each point's
        offset along u, and h_i its offset from the site's plane (normal n)
        or from its line (along n).  Σ s_i = 0, and the points' offsets across
        u are orthogonal to s because u is an eigenvector of their scatter, so
        n·u = Σ s_i h_i / Σ s_i² (and u − (n·u)n likewise).  With |h_i| at most
        ``reach``, the sine of the tilt is at most reach × Σ|s_i| / Σ s_i².
        A point at the centroid adds nothing, so no radius threshold enters.
        """
        if self.body_axes.shape[1] == 3:
            return 0.0
        u = np.cross(self.body_axes[:, 0], self.body_axes[:, 1])
        s = (self.template - self.template.mean(axis=0)) @ u
        return reach * float(np.abs(s).sum() / (s @ s))

    def _increment_basis(self, r0: np.ndarray) -> np.ndarray:
        """E at anchor ``r0``: the module docstring's cases, (3, k)."""
        if self.site_axes is None:
            return np.eye(3) if self.body_axes.shape[1] == 3 else r0 @ self.body_axes
        if self.site_axes.shape[1] == 0:
            return np.zeros((3, 0))
        n = self.site_axes[:, 0]
        if self.body_axes.shape[1] == 3:
            return n.reshape(3, 1)
        u = r0 @ np.cross(self.body_axes[:, 0], self.body_axes[:, 1])
        # the sines of the axis's tilt off the plane perpendicular to n and off
        # n itself; the nearer case holds within the tilt its atoms' snap can
        # leave (:meth:`_axis_tilt_bound`), in radians like the tilt
        c = abs(float(n @ u))
        off = float(np.linalg.norm(u - (n @ u) * n))
        perpendicular = c <= off
        if self.axis_tol is None:
            # no typed site: the nearer case, untested (the table, which types
            # the atoms, always passes a reach)
            return n.reshape(3, 1) if perpendicular else np.zeros((3, 0))
        if perpendicular and c <= self.axis_tol:
            return n.reshape(3, 1)
        if not perpendicular and off <= self.axis_tol:
            return np.zeros((3, 0))
        # each atom's offset from the origin, which sits on the site's element
        pts = self.template @ r0.T
        along = np.outer(pts @ n, n)
        far = self.labels[int(np.argmax(np.linalg.norm(
            along if perpendicular else pts - along, axis=1)))]
        raise ValueError(
            "RIGID_BODY_NOT_INVARIANT: a linear body on this site must lie "
            "along its one allowed turn axis or perpendicular to it; its axis is "
            "tilted "
            f"{float(np.degrees(np.arcsin(min(c if perpendicular else off, 1.0)))):.3g}° "
            f"from {'perpendicular' if perpendicular else 'the turn axis'}, more than "
            f"the {float(np.degrees(self.axis_tol)):.3g}° that atoms within the site "
            f"tolerance allow, and its atom {far!r} lies furthest off")

    def rotation_paths(self, body_base: str) -> tuple[str, ...]:
        return tuple(f"{body_base}.rotation.{k}" for k in range(self.n_rot))

    def _set_anchor(self, q0: np.ndarray, r0: np.ndarray | None = None) -> None:
        """R₀ from its record, and the lab-frame increment basis E it implies.

        ``q0`` is the canonical unit quaternion the model stores; ``r0`` the
        matrix when it is already in hand.  E = I for k = 3, so the increment's
        components are the Cartesian frame's; for a linear body E = R₀·A, the
        template-frame perpendicular axes A carried into the lab, so E moves
        with every composition and stays perpendicular to the axis.
        """
        self.q0 = q0
        self.r0 = (np.asarray(rotation.matrix_from_quaternion(q0), dtype=np.float64)
                   if r0 is None else r0)
        self.axes = self._increment_basis(self.r0)

    def omega(self, theta_rot) -> np.ndarray:
        """δω = E·θ (rad, Cartesian) from the k rotation DOFs."""
        return self.axes @ np.asarray(theta_rot, dtype=np.float64)

    # -- the template after its torsions (WP-1808) ------------------------
    def _angles(self, x: np.ndarray) -> np.ndarray:
        """φ₀ + δφ (degrees), the torsions' angles at inputs ``x``."""
        k = 9 + self.n_rot
        return self.phi0 + np.asarray(x, dtype=np.float64)[k:k + self._n_twist]

    def _zeta(self, x) -> list:
        """The Z-matrix internals at inputs ``x`` (the inputs after the twists)."""
        return list(x)[9 + self.n_rot + self._n_twist:]

    def _template(self, x: np.ndarray) -> np.ndarray:
        """T(ζ) = Z(ζ) − c₀, the template before the torsions (WP-1814), numpy."""
        if self.zmatrix is None:
            return self.template
        return self.zmatrix.points(self._zeta(np.asarray(x, dtype=np.float64)))

    def body_points(self, x: np.ndarray) -> np.ndarray:
        """The template in the body frame, before the pose (n, 3), numpy."""
        template = self._template(x)
        if not self.torsions:
            return template
        return apply_torsions(template, self.torsions, self._angles(x))

    def body_tangents(self, x: np.ndarray) -> np.ndarray:
        """∂(body points)/∂(twist, per degree; then each internal), (k + m, n, 3).

        With a Z-matrix (WP-1814) the m internals' columns follow the twists':
        seeded with ∂T/∂ζ (``fragments.zmatrix_points``, per Å and per degree)
        and carried through the torsions by the same loop, so a torsion whose
        axis an internal moves turns that internal's motion with it.

        Forward-mode tangent propagation through the torsions in order: each
        carries every tangent through its own rotation, including the motion of
        its axis when an earlier torsion moved an axis atom.  For torsion j,
        moved point p' = a + R(d), d = p − a, u = (b − a)/|b − a|, and

            dp' = da + R(dd) + (du × d) sin φ + du (u·d)(1 − cos φ)
                  + u (du·d)(1 − cos φ) + δ_jk (−d sin φ + (u × d) cos φ
                  + u (u·d) sin φ)·π/180,
            du = (I − u uᵀ)(db − da)/|b − a|.

        The last term is ∂(Rd)/∂φ = u × (Rd) per radian.  φ = φ₀ + δφ, so the
        tangent is the same per degree of twist as per degree of angle.
        """
        k = len(self.torsions)
        if self.zmatrix is None:
            pts = np.array(self.template, dtype=np.float64)
            tan = np.zeros((k, len(pts), 3), dtype=np.float64)
        else:
            pts, ztan = self.zmatrix.points(
                self._zeta(np.asarray(x, dtype=np.float64)), tangents=True)
            tan = np.concatenate([np.zeros((k, len(pts), 3)), ztan])
        for j, ((ia, ib, moves), ang) in enumerate(
                zip(self.torsions, self._angles(x), strict=True)):
            a, b = pts[ia].copy(), pts[ib].copy()
            v = b - a
            length = float(np.linalg.norm(v))
            u = v / length
            phi = float(ang) * _DEG
            c, s = np.cos(phi), np.sin(phi)
            d = pts[moves] - a                                   # (m, 3)
            ud = d @ u                                           # (m,)
            for t in range(len(tan)):
                da, db = tan[t, ia].copy(), tan[t, ib].copy()
                du = (db - da - u * ((db - da) @ u)) / length
                dd = tan[t, moves] - da
                term = (np.cross(du, d) * s + np.outer(ud, du) * (1.0 - c)
                        + np.outer(d @ du, u) * (1.0 - c))
                new = da + _rodrigues(dd, u, c, s) + term
                if t == j:
                    new = new + (-d * s + np.cross(u, d) * c
                                 + np.outer(ud, u) * s) * _DEG
                tan[t, moves] = new
            pts[moves] = a + _rodrigues(d, u, c, s)
        return tan

    def body_points_traced(self, x):
        xp = get_backend()
        if self.zmatrix is None:
            pts = [xp.asarray(t) for t in self.template]
        else:
            pts = self.zmatrix.points_traced(self._zeta(x))
        k = 9 + self.n_rot
        twists = list(x)[k:k + self._n_twist]
        for (ia, ib, moves), phi0, dphi in zip(self.torsions, self.phi0, twists,
                                               strict=True):
            a = pts[ia]
            v = pts[ib] - a
            u = v / xp.sqrt(xp.sum(v * v))
            phi = xp.radians(dphi + float(phi0))
            c, s = xp.cos(phi), xp.sin(phi)
            for m in moves:
                d = pts[int(m)] - a
                cross = xp.stack([u[1] * d[2] - u[2] * d[1],
                                  u[2] * d[0] - u[0] * d[2],
                                  u[0] * d[1] - u[1] * d[0]])
                pts[int(m)] = a + d * c + cross * s + u * (xp.sum(u * d) * (1.0 - c))
        return pts

    # -- the map ---------------------------------------------------------
    def _pose(self, x: np.ndarray):
        cell = tuple(float(v) for v in x[:6])
        o, w = x[6:9], self.omega(x[9:9 + self.n_rot])
        minv = np.asarray(fractional_frame(cell), dtype=np.float64)
        rot = np.asarray(rotation.matrix_from_vector(np.asarray(w)),
                         dtype=np.float64) @ self.r0
        return cell, o, w, minv, rot

    def evaluate(self, x):
        x = np.asarray(x, dtype=np.float64)
        _, o, _, minv, rot = self._pose(x)
        pts = self.body_points(x)
        return (o + pts @ (minv @ rot).T).ravel()

    def jacobian(self, x):
        x = np.asarray(x, dtype=np.float64)
        cell, o, w, minv, rot = self._pose(x)
        pts = self.body_points(x)
        n = len(pts)
        jac = np.zeros((3 * n, len(self.inputs)), dtype=np.float64)
        rel = pts @ (minv @ rot).T                        # x_i − o, fractional
        dm = d_cartesian_frame_d_cell(cell)
        for q in range(6):
            jac[:, q] = -(rel @ (minv @ dm[q]).T).ravel()
        for c in range(3):
            jac[c::3, 6 + c] = 1.0
        dr = np.asarray(rotation.d_matrix_d_vector(np.asarray(w), self.r0),
                        dtype=np.float64)
        # d_matrix_d_vector includes R₀; the body points are pre-R₀ coordinates
        k = self.n_rot
        dw = np.stack([(pts @ (minv @ dr[c]).T).ravel() for c in range(3)], axis=1)
        jac[:, 9:9 + k] = dw @ self.axes
        tangents = self.body_tangents(x)
        for t in range(len(tangents)):
            jac[:, 9 + k + t] = (tangents[t] @ (minv @ rot).T).ravel()
        self._zero_still_atoms(jac, cell)
        return jac

    def _zero_still_atoms(self, jac: np.ndarray, cell) -> None:
        """Write as exact zeros the body's own columns at an atom they do not move.

        An atom at a turn's centre, or on a torsion's axis line, does not
        move under it, and its partials are zero in truth.  Computed, they
        come out at rounding size: a template point at the centroid is a
        difference that lands near 1e-16 Å rather than 0, and a turn of it
        gives ~1e-17 per radian.  The peak chain's difference never saw
        such a partial, since its step moves the atom by less than half an
        ulp.  Summed analytically over the cached site gradients (WP-2314),
        it is a column of ~1e-13 where the truth is zero, and the covariance
        reads any column that is not exactly zero as live
        (``statistics.normal_covariance``).

        So an atom that moves less than :data:`TORSION_STILL_TOL` Å per unit
        of one of the body's own inputs gets exact zeros in that column: per
        radian for a turn, per degree carried to per radian for a twist or a
        Z-matrix angle, per Å for a bond length.  That is the constant's own
        reading, an atom nearer the axis line than it does not move, made
        true of the partials.  The displacement is measured in Å through the
        cell (|M·∂x/∂θ|), so the test is the same in every frame.  The
        origin's and the cell's columns are left as computed: the origin
        moves every atom by one, and the cell's columns are not summed over
        the site gradients, since the data rows read the cell.
        """
        m = np.asarray(cartesian_frame(cell), dtype=np.float64)
        n = len(self.outputs) // 3
        per_rad = np.ones(len(self.inputs) - 9)
        per_rad[self.n_rot:self.n_rot + self._n_twist] = 1.0 / _DEG
        if self.zmatrix is not None:
            for t, (_line, name) in enumerate(self.zmatrix.columns):
                if name != "r":
                    per_rad[self.n_rot + self._n_twist + t] = 1.0 / _DEG
        own = jac[:, 9:].reshape(n, 3, -1)
        moved = np.linalg.norm(np.einsum("ij,njc->nic", m, own), axis=1) * per_rad
        still = moved < TORSION_STILL_TOL
        if still.any():
            own[np.broadcast_to(still[:, None, :], own.shape)] = 0.0
            jac[:, 9:] = own.reshape(len(self.outputs), -1)

    def evaluate_traced(self, x):
        xp = get_backend()
        cell = tuple(x[:6])
        o = xp.stack(list(x[6:9]))
        if self.n_rot:
            w = xp.matmul(xp.asarray(self.axes, dtype=np.float64),
                          xp.stack(list(x[9:9 + self.n_rot])))
        else:   # a site that fixes every direction: no rotation input at all
            w = xp.asarray(np.zeros(3), dtype=np.float64)
        minv = fractional_frame(cell)
        frame = xp.matmul(minv, xp.matmul(rotation.matrix_from_vector(w),
                                          xp.asarray(self.r0)))
        out = []
        for p in self.body_points_traced(x):
            v = o + xp.matmul(frame, p)
            out.extend([v[0], v[1], v[2]])
        return out

    def reach_pattern(self):
        """Pose and cell reach every atom; a torsion reaches what it moves,
        and what any later torsion whose axis it moved moves in turn."""
        pattern = np.zeros((len(self.outputs), len(self.inputs)), dtype=bool)
        k = 9 + self.n_rot
        pattern[:, :k] = True
        n_tw = len(self.torsions)
        z_reach = [] if self.zmatrix is None else self.zmatrix.reach()
        dep = np.zeros((n_tw + len(z_reach), len(self.template)), dtype=bool)
        for c, atoms in enumerate(z_reach):
            dep[n_tw + c, list(atoms)] = True
        for j, (ia, ib, moves) in enumerate(self.torsions):
            dep[j, moves] = True
            # a column that moved the axis turns the moved atoms with it: the
            # earlier twists, and every internal (seeded before any torsion)
            for t in (*range(j), *range(n_tw, len(dep))):
                if dep[t, ia] or dep[t, ib]:
                    dep[t, moves] = True
        for t in range(len(dep)):
            for i in np.flatnonzero(dep[t]):
                pattern[3 * i:3 * i + 3, k + t] = True
        return pattern

    # -- the record --------------------------------------------------------
    def orientation(self, theta_rot) -> np.ndarray:
        """The pose's quaternion, canonical, at rotation DOFs ``theta_rot``.

        Exactly the record R₀ came from where θ = 0, which is every value a
        commit leaves; elsewhere (a value set by hand and not yet committed)
        the pose Exp(E·θ)·R₀ it describes.
        """
        w = self.omega(theta_rot)
        if not w.any():
            return self.q0
        return np.asarray(rotation.canonical_quaternion(
            rotation.quaternion_from_matrix(compose_rotation(w, self.r0))),
            dtype=np.float64)

    def commit_rotation(self, theta_rot) -> np.ndarray | None:
        """Compose the increment into the anchor: R₀ ← Exp(E·θ)·R₀, θ ← 0.

        Returns ∂θ_old/∂θ_new at the committed pose (k × k), the matrix that
        restates a solver outcome in the new chart, or ``None`` when θ = 0 and
        nothing moved.  Derivation (Solà et al. 2018, eq. 72): the old chart
        reaches R = Exp(ω_old)·R₀ and the new one R = Exp(ω_new)·R*, with
        R* = Exp(ω*)·R₀; near the pose Exp(ω* + δ)·R₀ = Exp(J_l(ω*)·δ)·R*, so
        δω_old = J_l(ω*)⁻¹·δω_new.  For k = 3 that is the answer.  For a linear
        body ω lives on E's plane, and J_l⁻¹·E_new·δθ_new leaves it by a
        component along n = J_l(ω*)⁻¹·R*·u, the old chart's null direction
        (a turn about the axis moves no atom), so the matrix is the E_old part
        of the solve [E_old | n]·[c; d] = J_l⁻¹·E_new.

        The new anchor is left as the raw product, not yet canonicalised, so
        the caller's rigidity guard reads the very rotation the atoms will be
        written from; :meth:`settle_anchor` turns it into the record.
        """
        theta_rot = np.asarray(theta_rot, dtype=np.float64)
        if not theta_rot.any():
            return None
        w = self.omega(theta_rot)
        axes_old = self.axes
        r_new = compose_rotation(w, self.r0)
        if self.site_axes is not None:
            # k = 1 about the site's fixed n: J_l(ω*)·n = n for ω* ∥ n, so the
            # chart is the identity and E (n itself) does not move
            self.r0 = r_new
            self.axes = self._increment_basis(r_new)
            return np.eye(self.n_rot)
        jl_inv = np.linalg.inv(np.asarray(rotation.left_jacobian(w), dtype=np.float64))
        self.r0 = r_new
        self.axes = np.eye(3) if self.n_rot == 3 else r_new @ self.body_axes
        if self.n_rot == 3:
            return jl_inv
        axis = r_new @ np.cross(self.body_axes[:, 0], self.body_axes[:, 1])
        basis = np.column_stack([axes_old, jl_inv @ axis])
        return np.linalg.solve(basis, jl_inv @ self.axes)[:2]

    def settle_anchor(self) -> None:
        """Store the committed R₀ as its canonical quaternion record.

        R₀ is re-read from that quaternion, so a table rebuilt from the
        written-back model anchors on the identical matrix.
        """
        q = np.asarray(rotation.canonical_quaternion(
            rotation.quaternion_from_matrix(self.r0)), dtype=np.float64)
        self._set_anchor(q)

    def restore_anchor(self, q0, r0, axes) -> None:
        """Put back an anchor a commit replaced (a collapsed phase's restore)."""
        self.q0, self.r0, self.axes = q0, r0, axes

    def angles(self, twists) -> np.ndarray:
        """The torsions' record (degrees, in (−180, 180]) at increments ``twists``.

        Exactly φ₀ where δφ = 0, which is every value a commit leaves;
        elsewhere (a twist set by hand and not committed) the angle it
        describes.
        """
        return np.array([wrap_degrees(v) for v in self.phi0 + np.asarray(
            twists, dtype=np.float64)], dtype=np.float64).reshape(len(self.torsions))

    def commit_torsions(self, twists) -> bool:
        """Compose each twist into its anchor: φ₀ ← φ₀ + δφ, δφ ← 0 (WP-1808).

        The new anchor is wrapped into (−180, 180], a whole turn away at most,
        which moves no atom beyond rounding.  Returns whether any torsion
        turned.  No chart matrix: about one axis Rot(φ₀ + δφ_old) =
        Rot(φ₀' + δφ_new) with φ₀' = φ₀ + δφ*, so δφ_old = δφ_new + δφ* and
        ∂θ_old/∂θ_new is the identity on the twist columns.
        """
        twists = np.asarray(twists, dtype=np.float64)
        if not twists.any():
            return False
        self.phi0 = self.angles(twists)
        return True

    def restore_torsions(self, phi0) -> None:
        """Put back the torsion anchors a commit replaced."""
        self.phi0 = np.array(phi0, dtype=np.float64)
