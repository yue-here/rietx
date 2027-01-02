"""Building rigid bodies: from placed atoms, or a template placed as new atoms.

The schema is ``schemas.structure.RigidBody`` and the refinement map is
``params.bodies.RigidBodyBlock`` (WP-1805); this module is the caller's side:

* :func:`body_from_atoms` — a body over atoms a phase already holds, its
  template their Cartesian positions about their centroid, so declaring it
  moves nothing (the table decodes them back to < 1e-12);
* :func:`add_body` — a template (a ``Fragment`` from ``fragments.from_zmatrix``,
  or Cartesian points) placed at an origin and orientation as **new** atoms;
* :func:`zmatrix_body_from_atoms` — a body over placed atoms whose template is
  a Z-matrix along a declared spanning tree, so its bond lengths, angles and
  dihedrals refine (WP-1814);
* :func:`place_body_atoms` — rewrite every body atom from its body, after a
  caller moved a body's origin or orientation by hand;
* :func:`body_fractional` — where a body puts its atoms, without a table.

All four use the one map the table uses, x_i = o + M⁻¹·R·T_i, with M the
closed-form frame of ``params.derived``.

**A body on a special position** (WP-1807) lists one atom per image under its
origin's site symmetry G_o; the space group places the rest, as it does for
any atom.  :func:`body_from_atoms` takes the origin it is given
(``origin=``, an atom label or a point) so that the origin can sit on the
element the atoms share, and :func:`add_body`, the one caller that sees the
whole fragment, checks it maps onto itself under G_o and keeps the first atom
of each image set.
"""

from __future__ import annotations

import warnings
from collections.abc import Sequence

import numpy as np

from ..schemas.common import Parameter
from ..schemas.structure import (
    Atom,
    BodyOrigin,
    BodyTorsion,
    Phase,
    RigidBody,
    ZLine,
    zmatrix_template,
)
from . import rotation


def _frames(cell):
    from ..params.derived import cartesian_frame, fractional_frame
    return (np.asarray(cartesian_frame(tuple(cell)), dtype=np.float64),
            np.asarray(fractional_frame(tuple(cell)), dtype=np.float64))


def _points(body: RigidBody) -> np.ndarray:
    """The body-frame points the map places: the template after its torsions."""
    from ..params.bodies import apply_torsions

    pts = np.asarray(body.template, dtype=np.float64)
    if not body.torsions:
        return pts
    member = {label: i for i, label in enumerate(body.atoms)}
    return apply_torsions(
        pts, [(member[t.axis[0]], member[t.axis[1]], [member[m] for m in t.moves])
              for t in body.torsions], [t.angle for t in body.torsions])


def body_fractional(body: RigidBody, cell) -> np.ndarray:
    """Fractional coordinates (n, 3) of ``body``'s atoms at its record."""
    _, minv = _frames(cell)
    r = np.asarray(rotation.matrix_from_quaternion(np.array(body.orientation)))
    return np.asarray(body.origin.values()) + _points(body) @ (minv @ r).T


def body_from_atoms(phase: Phase, labels: Sequence[str], name: str, *,
                    rotation_vary: bool | None = None, origin_vary: bool | None = None,
                    origin: str | Sequence[float] | None = None) -> RigidBody:
    """A body over atoms ``phase`` already holds, placed where they are.

    The template is the atoms' Cartesian coordinates about the origin (Å), the
    orientation the identity: so the body reproduces the atoms exactly and
    refining it moves them as one.  ``origin`` is the label of an atom of the
    phase, a fractional point, or ``None`` for the atoms' centroid.  The atoms
    are taken as stored — each at its listed position, never a symmetry image
    — so a molecule split across the asymmetric unit must be listed whole
    first, unless the body sits on a special position: then list one atom per
    image under the origin's site symmetry and put the origin on the element
    they share (PbSO₄'s SO₄ on the Pnma mirror: S, O1, O2, O3 with
    ``origin="S"``), which the table refines with only the turns that site
    allows (WP-1807).
    """
    by_label = {a.label: a for a in phase.atoms}
    missing = [lab for lab in labels if lab not in by_label]
    if isinstance(origin, str) and origin not in by_label:
        missing.append(origin)
    if missing:
        raise ValueError(f"phase {phase.name!r} has no atom(s) {missing}")
    cell = phase.cell.lengths_angles()
    m, _ = _frames(cell)
    frac = np.array([[by_label[lab].x.value, by_label[lab].y.value,
                      by_label[lab].z.value] for lab in labels])
    if origin is None:
        centre = frac.mean(axis=0)
    elif isinstance(origin, str):
        a = by_label[origin]
        centre = np.array([a.x.value, a.y.value, a.z.value], dtype=np.float64)
    else:
        _refuse_not_finite(f"body_from_atoms {name!r}", "origin", origin)
        centre = np.asarray(origin, dtype=np.float64).reshape(3)
    template = (frac - centre) @ m.T
    return RigidBody(
        name=name, atoms=list(labels),
        template=[tuple(float(v) for v in t) for t in template],
        origin=BodyOrigin(**{c: Parameter(value=float(v), vary=origin_vary)
                             for c, v in zip("xyz", centre, strict=True)}),
        rotation_vary=rotation_vary)


def _internals(a, b, c, d) -> tuple[float, float, float]:
    """(r, angle, dihedral) that place ``a`` from ``b``, ``c``, ``d`` (Cartesian Å).

    The inverse of ``fragments._place``: with û = (b − c)/|b − c| and p̂ the
    unit part of d − c perpendicular to û, w = a − b has angle
    atan2(|w⊥|, −w·û) and dihedral atan2(w⊥·(û × p̂), w⊥·p̂), so placing from
    them returns ``a`` to rounding whatever the frame.  ``d`` is ``None`` for
    line 2, which ``zmatrix_points`` places in its reference half-plane.  An
    ``a`` on the line b–c (|w⊥| ≤ ``COLLINEAR_TOL``·|w|) reads exactly 0° or
    180° with a dihedral of 0, whatever the line's direction.
    """
    from .fragments import COLLINEAR_TOL

    w = a - b
    r = float(np.linalg.norm(w))
    u = (b - c) / np.linalg.norm(b - c)
    along = float(w @ u)
    perp = w - along * u
    if float(np.linalg.norm(perp)) <= COLLINEAR_TOL * r:
        # a on the line b–c (to ``COLLINEAR_TOL``, the dihedral's own test):
        # exactly 0° or 180°, which ``zmatrix_points`` reads as on the line,
        # in any direction; its dihedral then moves nothing and reads 0.  The
        # rounding of a linear group not laid along a Cartesian axis would
        # otherwise leave 180° − ε, and a later line over the collinear
        # triple is refused (#1665)
        return r, (0.0 if along < 0.0 else 180.0), 0.0
    angle = float(np.degrees(np.arctan2(np.linalg.norm(perp), -along)))
    if d is None:
        return r, angle, 0.0
    p = d - c
    full = float(np.linalg.norm(p))
    p = p - (p @ u) * u
    norm = float(np.linalg.norm(p))
    if norm <= COLLINEAR_TOL * full:
        # d on the line b–c (to ``COLLINEAR_TOL``): the reference half-plane is undefined, and so is
        # the dihedral; 0 matches ``zmatrix_points`` on an angle of 0° or 180°
        return r, angle, 0.0
    p = p / norm
    dihedral = float(np.degrees(np.arctan2(perp @ np.cross(u, p), perp @ p)))
    return r, angle, dihedral


def zmatrix_body_from_atoms(phase: Phase, labels: Sequence[str], name: str, *,
                            tree: Sequence[tuple[str, str]],
                            origin: str | None = None) -> RigidBody:
    """A Z-matrix body over atoms ``phase`` already holds, placed where they are (WP-1814).

    ``tree`` declares the spanning tree the Z-matrix follows, as bonds (pairs
    of labels) joining every atom of ``labels`` exactly once: it is never
    perceived from distances, since which bonds a ring's tree leaves out
    decides what a refined internal moves (a free tree bond in a ring moves
    the closure bond too).  The Z-matrix is rooted at ``origin`` (an atom of
    ``labels``) or at ``labels[0]``, and lists the atoms breadth-first from
    there, which is the body's atom order: each atom is placed from its tree
    parent (b), b's parent or an earlier neighbour (c), and the first earlier
    atom that makes b, c, d non-collinear (d).  Its internals are read off
    the atoms, each left to the plan (``vary=None``, WP-2341).

    c₀ is the Z-frame centroid with ``origin=None``, and the body's origin
    the atoms' centroid; with ``origin`` it is that atom, which sits at the
    Z-matrix's line 0, so no internal moves it.  R₀ is the proper rotation
    taking Z(ζ₀) − c₀ onto the atoms (Kabsch 1976, *Acta Cryst.* A32, 922).
    A molecule with a collinear stretch that no earlier atom opens is refused
    by the Z-matrix (place it from a dummy, by writing the lines by hand), and
    so is a b, c, d so nearly collinear that its line does not put the atom back
    (``fragments.check_placement``).
    """
    by_label = {a.label: a for a in phase.atoms}
    labels = list(dict.fromkeys(labels))
    missing = [lab for lab in labels if lab not in by_label]
    if missing:
        raise ValueError(f"phase {phase.name!r} has no atom(s) {missing}")
    root = labels[0] if origin is None else origin
    if root not in labels:
        raise ValueError(f"zmatrix_body_from_atoms {name!r}: origin {root!r} is not in labels")
    neigh: dict[str, list[str]] = {lab: [] for lab in labels}
    for pair in tree:
        i, j = pair
        if i not in neigh or j not in neigh or i == j:
            raise ValueError(f"zmatrix_body_from_atoms {name!r}: tree bond {tuple(pair)} "
                             "must join two different atoms of labels")
        neigh[i].append(j)
        neigh[j].append(i)
    order, parent = [root], {root: None}
    for lab in order:
        for nb in neigh[lab]:
            if nb not in parent:
                parent[nb] = lab
                order.append(nb)
    if len(tree) != len(labels) - 1 or len(order) != len(labels):
        raise ValueError(
            f"zmatrix_body_from_atoms {name!r}: the tree's {len(tree)} bonds must "
            f"join all {len(labels)} atoms without a cycle (a spanning tree has "
            f"{len(labels) - 1}); it reaches {len(order)}")
    m, _ = _frames(phase.cell.lengths_angles())
    xyz = {lab: m @ np.array([by_label[lab].x.value, by_label[lab].y.value,
                              by_label[lab].z.value]) for lab in order}
    line = {lab: i for i, lab in enumerate(order)}
    from .fragments import COLLINEAR_TOL, _collinear_sine, check_placement, proper_rotation

    zm = []
    for i, lab in enumerate(order):
        if i == 0:
            zm.append(ZLine(atom=lab))
            continue
        b = parent[lab]
        if i == 1:
            r = float(np.linalg.norm(xyz[lab] - xyz[b]))
            zm.append(ZLine(atom=lab, b=0, r=Parameter(value=r)))
            continue
        earlier = order[:i]
        c = parent[b] if parent[b] is not None else next(
            x for x in earlier if x != b)
        if i == 2:
            r, angle, _ = _internals(xyz[lab], xyz[b], xyz[c], None)
            zm.append(ZLine(atom=lab, b=line[b], c=line[c], r=Parameter(value=r),
                            angle=Parameter(value=angle)))
            continue
        pool = [x for x in (parent[c], *neigh[b], *earlier)
                if x is not None and x in line and line[x] < i and x not in (b, c)]
        d = next((x for x in pool if _collinear_sine(xyz[b], xyz[c], xyz[x])
                  >= COLLINEAR_TOL), pool[0])
        r, angle, dihedral = _internals(xyz[lab], xyz[b], xyz[c], xyz[d])
        zm.append(ZLine(atom=lab, b=line[b], c=line[c], d=line[d],
                        r=Parameter(value=r), angle=Parameter(value=angle),
                        dihedral=Parameter(value=dihedral)))
    z = np.asarray(zmatrix_template(zm, (0.0, 0.0, 0.0)), dtype=np.float64)
    x = np.array([xyz[lab] for lab in order])
    check_placement(x, z, [ln.refs() for ln in zm], order,
                    who=f"zmatrix_body_from_atoms {name!r}",
                    advice="list the bond to an atom off that line earlier in the "
                           "tree, or write the lines by hand with a dummy")
    c0 = z.mean(axis=0) if origin is None else z[0]
    centre = x.mean(axis=0) if origin is None else x[0]
    rot = proper_rotation(z - c0, x - centre)
    q = rotation.canonical_quaternion(rotation.quaternion_from_matrix(rot))
    frac_centre = np.linalg.solve(m, centre)
    return RigidBody(
        name=name, atoms=list(order),
        template=[tuple(float(v) for v in t) for t in z - c0],
        origin=BodyOrigin(**{c: Parameter(value=float(v))
                             for c, v in zip("xyz", frac_centre, strict=True)}),
        orientation=tuple(float(v) for v in np.asarray(q)),
        zmatrix=zm, zmatrix_origin=tuple(float(v) for v in c0))


def add_body(phase: Phase, name: str, labels: Sequence[str],
             species: Sequence[str], template, origin, *,
             orientation=(1.0, 0.0, 0.0, 0.0), biso: float = 1.0,
             occ: float = 1.0, centre: bool = True, rotation_vary: bool | None = None,
             origin_vary: bool | None = None, torsions: Sequence[BodyTorsion] = (),
             zmatrix: Sequence[ZLine] | None = None) -> Phase:
    """A copy of ``phase`` with a body's atoms appended and the body declared.

    ``template`` is (n, 3) Cartesian Å, or a ``fragments.Fragment`` (its
    ``xyz``); with ``centre`` its centroid is moved to its zero first, so
    ``origin`` (fractional) is where the body's centroid goes, on a special
    position as on a general one.  There the centroid is that of the whole
    template, images included, and a template already centred to the rounding
    of its typed coordinates keeps that rounding (:func:`_centring_shift`).

    **With ``zmatrix``** (WP-1814; ``template=None``) the template is the
    Z-matrix's, Z(ζ) − c₀, and its internals refine: each line's ``atom`` is
    the label in ``labels`` (``None`` for a dummy).  c₀
    (``RigidBody.zmatrix_origin``) is frozen here: the shift above with
    ``centre``, the Z-matrix's own origin (line 0) without.  ``orientation`` is a
    quaternion (w, x, y, z), normalised here and stored canonical.
    ``torsions`` (WP-1808) are
    declared on the body and applied before the pose.  The new atoms take
    ``biso`` and ``occ`` and are written at the positions the body gives them.
    A number that is not finite is refused, naming its argument.

    **With ``origin`` on a special position** (WP-1807) the whole template must
    map onto itself under the origin's site symmetry G_o: each point's image
    lands on a same-species point within ``RIGID_BODY_INVARIANCE_TOL``, or the
    call refuses ``RIGID_BODY_NOT_INVARIANT`` naming the first point that
    misses.  It then keeps the first listed point of each image set — the
    space group places the others — and warns naming the labels it dropped.
    A Z-matrix keeps a dropped atom's line as a dummy, placed where the image
    is at declaration and still a reference for later lines; a free internal
    that would part it from the image is refused at stage start
    (:func:`zmatrix_image_standins`).
    """
    who = f"add_body {name!r}"
    for arg, value in (("origin", origin), ("orientation", orientation),
                       ("biso", biso), ("occ", occ)):
        _refuse_not_finite(who, arg, value)
    if not np.any(np.asarray(orientation, dtype=np.float64)):
        raise ValueError(f"{who}: orientation {orientation} has no length; the "
                         "identity is (1, 0, 0, 0)")
    c0 = np.zeros(3)
    if zmatrix is not None:
        if template is not None:
            raise ValueError(f"add_body {name!r}: pass template=None with zmatrix; "
                             "the Z-matrix is the template")
        zmatrix = [ZLine.model_validate(z) for z in zmatrix]
        pts = np.asarray(zmatrix_template(zmatrix, (0.0, 0.0, 0.0)), dtype=np.float64)
    else:
        pts = np.asarray(getattr(template, "xyz", template), dtype=np.float64)
    if pts.shape != (len(labels), 3) or len(species) != len(labels):
        raise ValueError(
            f"add_body {name!r}: {len(labels)} labels, {len(species)} species "
            f"and a template of shape {pts.shape} do not agree")
    _refuse_not_finite(who, "template" if zmatrix is None else "zmatrix", pts)
    q = rotation.canonical_quaternion(np.asarray(orientation, dtype=np.float64)
                                      / np.linalg.norm(orientation))
    if centre:
        c0 = _centring_shift(phase, origin, pts.mean(axis=0), q)
        pts = pts - c0
    body = RigidBody(
        name=name, atoms=list(labels),
        template=[tuple(float(v) for v in t) for t in pts],
        origin=BodyOrigin(**{c: Parameter(value=float(v), vary=origin_vary)
                             for c, v in zip("xyz", origin, strict=True)}),
        orientation=tuple(float(v) for v in np.asarray(q)),
        rotation_vary=rotation_vary, torsions=list(torsions),
        zmatrix=list(zmatrix or []),
        zmatrix_origin=tuple(float(v) for v in c0) if zmatrix else (0.0, 0.0, 0.0))
    frac = body_fractional(body, phase.cell.lengths_angles())
    keep = _site_representatives(phase, name, labels, species, body, frac)
    if len(keep) == 1 and len(labels) > 1:
        kept = keep[0]
        at = ", ".join(f"{v:.5g}" for v in frac[kept])
        raise ValueError(
            f"add_body {name!r}: its origin is on a special position, so the "
            f"space group places every other point as an image of "
            f"{labels[kept]!r}, and one atom is no rigid body. Add "
            f"{labels[kept]!r} to the phase as an atom at ({at}); a "
            "BondRestraint with atom_i = atom_j holds its distance to the image")
    if len(keep) < len(labels):
        dropped = [lab for k, lab in enumerate(labels) if k not in keep]
        warnings.warn(
            f"add_body {name!r}: its origin is on a special position, so the "
            f"space group places {dropped} as images of the atoms kept; the "
            f"body lists {len(keep)} of the template's {len(labels)} points",
            UserWarning, stacklevel=2)
        for t in torsions:
            named = {*t.axis, *t.moves} & set(dropped)
            if named:
                raise ValueError(
                    f"add_body {name!r}: its torsion {t.name!r} names "
                    f"{sorted(named)[0]!r}, which the space group places as an "
                    "image of an atom kept; a twist of one image is not a twist "
                    "of its set — name the kept atom in the torsion instead")
        labels = [labels[k] for k in keep]
        species = [species[k] for k in keep]
        frac = frac[keep]
        # a Z-matrix keeps every line: a dropped atom's line becomes a dummy,
        # placed where the image is at declaration and still a reference for
        # later lines.  Nothing ties it to the image after that: a free
        # internal that would part the two is refused at stage start
        # (zmatrix_image_standins, ``ParameterTable.refuse_free_internals``)
        lines = [z.model_copy(update={"atom": z.atom if z.atom in labels else None})
                 for z in body.zmatrix]
        body = RigidBody.model_validate({
            **body.model_dump(), "atoms": list(labels),
            "template": [body.template[k] for k in keep],
            "zmatrix": [z.model_dump() for z in lines]})
    atoms = list(phase.atoms) + [
        Atom(label=lab, species=sp, x=Parameter(value=float(f[0])),
             y=Parameter(value=float(f[1])), z=Parameter(value=float(f[2])),
             occ=Parameter(value=occ), biso=Parameter(value=biso))
        for lab, sp, f in zip(labels, species, frac, strict=True)]
    # validated, not ``model_copy``'d: the phase's own checks (a label the
    # phase already has, an atom in two bodies) then raise here, where the
    # mistake is made, rather than at the next JSON round trip (#801)
    return Phase.model_validate({
        **phase.model_dump(), "atoms": [a.model_dump() for a in atoms],
        "rigid_bodies": [*phase.model_dump()["rigid_bodies"], body.model_dump()]})


def _refuse_not_finite(who: str, arg: str, value) -> None:
    rows = np.atleast_2d(np.asarray(value, dtype=np.float64))
    bad = ~np.isfinite(rows).all(axis=1)
    if bad.any():
        named = ", ".join(f"{v:g}" for v in rows[int(bad.argmax())])
        raise ValueError(f"{who}: {arg} ({named}) is not finite")


def _centring_shift(phase: Phase, origin, c: np.ndarray, q) -> np.ndarray:
    """What :func:`add_body` takes off a template of centroid ``c`` to centre it (Å).

    ``c`` itself, but for a template on a special position that is already
    centred as typed.  Its centroid is then the mean ε̄ of its points' rounding
    errors, and taking ε̄ off adds (I − W)·ε̄ to each point's miss under a site
    operation W, which can pass the bound ``RIGID_BODY_INVARIANCE_TOL`` puts on
    typed coordinates (WP-1807, #1005 round 3).  Only the part of ε̄ the site
    fixes comes off there, which adds nothing.  The test is that bound's own
    arithmetic: a typed point is off by at most half of it, and so is a mean of
    typed points.  The site's operations act on the crystal's axes and ``c`` is
    in the template's, so they are carried back through the orientation ``q``.
    """
    from ..schemas.structure import RIGID_BODY_INVARIANCE_TOL
    from .symmetry import resolve_group, site_orbit

    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    orbit = site_orbit(sg, np.asarray(origin, dtype=np.float64))
    if len(orbit.stabilizer_ops) == 1:
        return c
    m, minv = _frames(phase.cell.lengths_angles())
    r0 = np.asarray(rotation.matrix_from_quaternion(q), dtype=np.float64)
    mean = sum(m @ r.astype(np.float64) @ minv for r in orbit.stabilizer)
    fixed = r0.T @ (mean / len(orbit.stabilizer)) @ r0 @ c
    typed = np.linalg.norm(c - fixed) <= RIGID_BODY_INVARIANCE_TOL / 2.0
    return fixed if typed else c


def _site_representatives(phase: Phase, name: str, labels, species, body,
                          frac: np.ndarray) -> list[int]:
    """The template indices :func:`add_body` keeps: all, at a general origin.

    On a special position, every point's image under each g ∈ G_o (the
    Cartesian W_g = M·R_g·M⁻¹ about the origin, which g fixes) must land on a
    same-species point within ``RIGID_BODY_INVARIANCE_TOL``; the first listed
    point of each image set is kept.
    """
    from ..schemas.structure import RIGID_BODY_INVARIANCE_TOL
    from .symmetry import _group_arrays, group_key, resolve_group, site_orbit

    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    origin = np.asarray(body.origin.values(), dtype=np.float64)
    orbit = site_orbit(sg, origin)
    if len(orbit.stabilizer_ops) == 1:
        return list(range(len(labels)))
    ops = _group_arrays(group_key(sg))[0]
    m, minv = _frames(phase.cell.lengths_angles())
    rel = (frac - origin) @ m.T
    # G_o is a group, so the images of point k over every g are its whole
    # image set, the same set for each member: keep k when it is the least
    first = list(range(len(labels)))
    for g, r in zip(orbit.stabilizer_ops, orbit.stabilizer, strict=True):
        w = m @ r.astype(np.float64) @ minv
        for k, p in enumerate(rel):
            d = np.linalg.norm(rel - w @ p, axis=1)
            same = [j for j in np.argsort(d)
                    if species[j] == species[k] and d[j] <= RIGID_BODY_INVARIANCE_TOL]
            if not same:
                raise ValueError(
                    f"RIGID_BODY_NOT_INVARIANT: add_body {name!r} has its origin "
                    f"on a special position of {phase.space_group!r} (site "
                    f"symmetry of order {len(orbit.stabilizer_ops)}), and its "
                    f"point {labels[k]!r} maps under {ops[int(g)].triplet()} "
                    f"{float(d.min()):.3g} Å from the nearest {species[k]!r} point "
                    "of the template; a body on a site must map onto itself under "
                    "the site's symmetry — orient it so that it does, or list it "
                    "as atoms and declare the body over one atom per image "
                    "(body_from_atoms(..., origin=...))")
            first[k] = min(first[k], int(same[0]))
    return [k for k in range(len(labels)) if first[k] == k]


def zmatrix_image_standins(phase: Phase, body: RigidBody
                           ) -> list[tuple[int, int, int, np.ndarray]]:
    """The dummy lines of a Z body on a special position that stand in for a site image.

    :func:`add_body` keeps a dropped image's line as a dummy, placed where the
    image is at declaration, and later lines may still be placed from it.
    Nothing ties it to the image afterwards: a free internal that moves the
    kept atom and not its stand-in (or the reverse) leaves every line placed
    from the stand-in following a point that is no longer an atom, while that
    line's held internals still read as if it were (WP-1814, #1665).

    Read off the geometry at the record: a dummy line j stands in for the
    image of member line k under g ∈ G_o when z_j − c₀ = W·(z_k − c₀) to
    ``RIGID_BODY_INVARIANCE_TOL``, with W = R₀ᵀ·W_g·R₀ the site operation in
    the body frame and the image not k itself.  A turn the site allows
    commutes with G_o, so W does not change while the body turns.  Only a
    stand-in some member line is placed from (as b, c or d, directly or
    through other lines) is returned, as (j, k, m, W) with m the first such
    member line.  Empty at a general origin.
    """
    from ..schemas.structure import RIGID_BODY_INVARIANCE_TOL
    from .fragments import zmatrix_points
    from .symmetry import resolve_group, site_orbit

    if not body.zmatrix:
        return []
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    orbit = site_orbit(sg, np.asarray(body.origin.values(), dtype=np.float64))
    if len(orbit.stabilizer_ops) == 1:
        return []
    refs = [z.refs() for z in body.zmatrix]
    z = zmatrix_points(refs, [tuple(p.value for _, p in ln.internals())
                              for ln in body.zmatrix]) - np.asarray(body.zmatrix_origin)
    members = [i for i, ln in enumerate(body.zmatrix) if ln.atom is not None]
    m, minv = _frames(phase.cell.lengths_angles())
    r0 = np.asarray(rotation.matrix_from_quaternion(np.array(body.orientation)),
                    dtype=np.float64)
    ops = [r0.T @ (m @ r.astype(np.float64) @ minv) @ r0 for r in orbit.stabilizer]
    out = []
    for j, line in enumerate(body.zmatrix):
        if line.atom is not None:
            continue
        # the lines placed from j, directly or through other lines
        placed = {j}
        for i in range(j + 1, len(refs)):
            if any(k in placed for k in refs[i]):
                placed.add(i)
        users = sorted(i for i in placed - {j} if body.zmatrix[i].atom is not None)
        if not users:
            continue
        hit = next(((k, w) for w in ops for k in members
                    if np.linalg.norm(w @ z[k] - z[k]) > RIGID_BODY_INVARIANCE_TOL
                    and np.linalg.norm(z[j] - w @ z[k]) <= RIGID_BODY_INVARIANCE_TOL),
                   None)
        if hit is not None:
            out.append((j, hit[0], users[0], hit[1]))
    return out


def place_body_atoms(phase: Phase) -> Phase:
    """A copy of ``phase`` with every body atom rewritten from its body.

    A Z body's template is rewritten from its Z-matrix first (WP-1814), so an
    internal edited by hand reaches the atoms too.
    """
    out = phase.model_copy(deep=True)
    cell = out.cell.lengths_angles()
    index = {a.label: a for a in out.atoms}
    for body in out.rigid_bodies:
        if body.zmatrix:
            body.template = zmatrix_template(body.zmatrix, body.zmatrix_origin)
        for lab, f in zip(body.atoms, body_fractional(body, cell), strict=True):
            atom = index[lab]
            atom.x.value, atom.y.value, atom.z.value = (float(v) for v in f)
    return out


def body_line(body: RigidBody) -> np.ndarray | None:
    """The unit direction (body frame) of a linear body's line, else ``None``.

    The template's inertia rank decides it, as it decides the body's rotation
    DOFs (``params.bodies.rotation_axes``): a linear body has two, and a turn
    about its line moves no atom.  The direction is the cross product of the
    two axes that move it, the one ``RigidBodyBlock`` reads its axis from.
    Arithmetic on the template only; the inertia rank's source is
    ``fragments.Fragment.body_frame``'s.
    """
    from .fragments import Fragment

    pts = np.asarray(body.template, dtype=np.float64)
    axes = Fragment(species=("X",) * len(pts), xyz=pts).body_frame().rotation_axes
    if axes.shape[0] != 2:
        return None
    u = np.cross(axes[0], axes[1])
    return u / np.linalg.norm(u)


def body_rotations(phase: Phase, body: RigidBody, *,
                   tol: float | None = None) -> list[tuple[np.ndarray, tuple[int, ...]]]:
    """The proper rotations of a body's frame that map the body onto itself (WP-1811).

    Each is ``(g, perm)``: a 3 × 3 rotation g of the body frame and the
    permutation it makes of the body's atoms, g·T_i = T_perm[i] for template
    point T_i, every pair of one species and within ``tol`` Å (default
    :data:`~rietx.schemas.structure.RIGID_BODY_INVARIANCE_TOL`, the bound
    :func:`add_body` checks a site operation against, which a template typed
    to three decimals meets).  The identity comes first.  Since
    R·g·T_i = R·T_perm[i], the orientation R·g with the atoms relabelled by
    ``perm`` is the same arrangement of atoms as R: two fits whose
    orientations differ by g found one crystal.  The set is the body's proper
    point group, ±q of the quaternion being one rotation, as the double cover
    makes it (``crystallography.rotation``).  An improper element is not a
    turn and has no place here.

    Found by elementary geometry: two template points p₁, p₂ not on one line
    with the origin fix a rotation once their images q₁, q₂ are chosen (the
    orthonormal frames they span), so every pair of
    same-species points at the same distances from the origin and from each
    other is tried and kept where every other point lands on one.  A template
    typed beyond ``tol`` (four-decimal fractional coordinates in a cell of
    about 20 Å miss by up to 3.5e-3 Å) keeps only the elements it still
    meets, so an element it lacks is reported as a turn and never assumed.

    Only species and place are matched: whether two atoms an element swaps
    also agree in occupancy and displacement is the caller's to ask
    (``sequential._swaps_like_atoms``).  Only the listed atoms and turns about
    the body's own origin are looked at, so a body on a special position, whose other
    atoms are symmetry images, or one with its origin on an off-centre atom
    can lack an element its whole molecule has; two equal arrangements then
    read as a turn apart, never the reverse.

    Restricted to what a refinement keeps equal:

    * **torsions**: g must fix each torsion's two axis atoms and map its moved
      set onto itself, so g turns about that torsion's own axis and commutes
      with its twist at every angle;
    * **a Z-matrix body** (WP-1814): the identity alone, since its internals
      refine and the template's symmetry at declaration is not the refined
      template's;
    * **a linear body** (:func:`body_line`): the turns about its line move no
      atom and are not listed; the half turn about a perpendicular axis is,
      where it maps the body onto itself (Br–C≡C–Br, not H–C≡N).
    """
    from ..schemas.structure import RIGID_BODY_INVARIANCE_TOL

    tol = RIGID_BODY_INVARIANCE_TOL if tol is None else float(tol)
    pts = np.asarray(body.template, dtype=np.float64)
    n = len(pts)
    identity = (np.eye(3), tuple(range(n)))
    if body.zmatrix:
        return [identity]
    kind = {a.label: a.species for a in phase.atoms}
    species = [kind.get(lab, lab) for lab in body.atoms]
    index = {lab: i for i, lab in enumerate(body.atoms)}

    def match(g: np.ndarray) -> tuple[int, ...] | None:
        moved = pts @ g.T
        d = np.linalg.norm(moved[:, None, :] - pts[None, :, :], axis=2)
        perm = []
        for i in range(n):
            ok = [j for j in range(n) if species[j] == species[i] and d[i, j] <= tol]
            if len(ok) != 1:
                return None
            perm.append(ok[0])
        if len(set(perm)) != n:
            return None
        for t in body.torsions:
            a, b = (index[x] for x in t.axis)
            moves = {index[x] for x in t.moves}
            if perm[a] != a or perm[b] != b or {perm[m] for m in moves} != moves:
                return None
        return tuple(perm)

    line = body_line(body)
    if line is not None:
        # a half turn about the axis perpendicular to the line nearest x, y or z
        e = np.eye(3)[int(np.argmin(np.abs(line)))]
        axis = np.cross(line, e)
        axis /= np.linalg.norm(axis)
        flip = 2.0 * np.outer(axis, axis) - np.eye(3)
        perm = match(flip)
        return [identity] if perm is None else [identity, (flip, perm)]

    r = np.linalg.norm(pts, axis=1)
    order = np.argsort(-r, kind="stable")
    p1 = int(order[0])
    cross = np.linalg.norm(np.cross(pts[p1], pts), axis=1)
    p2 = int(np.argmax(cross))

    def frame(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        e1 = u / np.linalg.norm(u)
        e3 = np.cross(u, v)
        e3 /= np.linalg.norm(e3)
        return np.column_stack([e1, np.cross(e3, e1), e3])

    f0 = frame(pts[p1], pts[p2])
    found: list[tuple[np.ndarray, tuple[int, ...]]] = [identity]
    for q1 in range(n):
        if species[q1] != species[p1] or abs(r[q1] - r[p1]) > tol:
            continue
        for q2 in range(n):
            if (q2 == q1 or species[q2] != species[p2] or abs(r[q2] - r[p2]) > tol
                    or abs(np.linalg.norm(pts[q1] - pts[q2])
                           - np.linalg.norm(pts[p1] - pts[p2])) > 2.0 * tol):
                continue
            if np.linalg.norm(np.cross(pts[q1], pts[q2])) <= 0.0:
                continue
            if (q1, q2) == (p1, p2):
                continue            # the identity, already listed
            # a pair's images fix g, so two pairs never give one element
            g = frame(pts[q1], pts[q2]) @ f0.T
            perm = match(g)
            if perm is None:
                continue
            found.append((g, perm))
    return found
