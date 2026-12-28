"""Does the data want a rigid body to be a different shape?

A rigid body imposes a geometry, and a wrong one still refines to a converged
fit with sensible esds.  Measured on a synthetic pattern of a small organic
molecule: the right body fitted at GOF 1.01, the same body with one C–C bond 0.3 Å too long at GOF 2.33
(Δχ² ≈ 1.7×10⁴ at equal parameter count), and nothing named the body —
a body has no restraint rows, so no ``deviation_over_sigma`` speaks for it.

**The check.**  Per body, two short refinements from the fitted state, each an
internal trial (``telemetry=False``, no history):

* the **body** arm: the body's own DOFs (origin, rotation, and the torsions and
  Z-matrix internals the caller's fit refined) and the caller's ``free`` globs;
* the **released** arm: the body removed and its heavy atoms' coordinates
  freed, held near the template by soft restraints on every template bond and
  bonded angle among them (observational restraints, Waser 1963, *Acta Cryst.*
  **16**, 1091), with the same ``free`` globs.  For a body on a special
  position "among them" includes the atoms' images under the origin's site
  group, which are the same molecule (``model.restraints.body_molecules``,
  #1987): the bonds joining a half molecule to its other half are restrained
  too, and an image is named with a prime (C1–C1′).  Each riding hydrogen
  (``RigidBody.riding``, WP-1810) keeps riding: its coordinate DOFs are tied
  to its parent's, so it takes its parent's every shift and its parent–H
  vector stays as the body placed it.  The arm then adds 3·n_heavy − n_pose
  parameters, read off the fit (36 on acridine, 14 heavy atoms against a
  6-DOF pose; issue #1008, WP-1989).  :func:`released_arm` builds it, and
  ``Refinement.released_arm`` is the same builder for a caller who fits it by
  hand or frees other members.

Both arms are history-free
:meth:`~rietx.refine.Refinement._trial` trials, so they carry
the caller's declarations (2θ limits, user ties, named variables, holds,
backend, solver).  A tie, variable-bearing tie or hold on a path of the released
body — or of a later body of its phase, whose index the removal shifts — cannot
mean the same thing in the released arm and is dropped there; the row's
``dropped`` lists each.  The arm's own rider ties are declared after that
drop, so it never reaches them.  The body arm frees the body's origin and rotation, and
only those of its torsions (WP-1808, #823) and Z internals (WP-1814) that a stage
of the caller's fit freed, read off ``StageResult.freed`` and, after a
``run_stage`` ladder, off the rows its last stage left free; the same rule for a
plain and a Z body.  It does not read ``BodyTorsion.vary`` or an internal's
``vary``: a fit does not write them back, so they do not say what was refined,
and a torsion the caller fixed at a wrong value, freed here, could fit the data
and give a false all-clear (R8, ruled by Yue 2026-12-15; after the 2026-12-05
ruling that a parameter a person fixed is never freed later by the package).
A torsion and a dihedral about one bond are never free together
(``RIGID_BODY_TORSION_REACH``), so where different stages refined the two, the
arm frees the one the fit freed last and holds the other at the fit's value
(:func:`_held_about_a_bond`).

**What riding by tie is.**  The tie is on the coordinate DOFs, which are
displacements in fractional coordinates, so at a held cell the parent–H
vector is kept exactly.  It is the riding model in its constant-vector form:
the H is not re-placed from its parent's neighbours, so a turn of the heavy
skeleton turns the body arm's H and leaves the released arm's where it points,
and a refined cell rescales the vector by the cell strain.  Re-placing it is
riding on a free atom (#759), not built.

The two are compared on the **data** χ² (restraint rows excluded, as every
``Statistics`` field is) with the package's two model-comparison tests, both at
the effective sample size N/f² (``optimize.statistics.effective_sample_size``,
#270): Hamilton's R-factor ratio test (Hamilton 1965, *Acta Cryst.* **18**, 502),
as its p-value, and ΔBIC (Schwarz 1978, *Ann. Statist.* **6**, 461) through
:func:`~rietx.report.layer2.delta_bic`.  Both are numbers on the row, and the
caller judges them: the check sets no threshold and warns of no misfit
(WP-2018, under the maintainer's ruling of 2026-11-16 that a verdict on a
tuned threshold is a field).  A small p-value *and* a positive ΔBIC favour the
released atoms, which is a reason to check the template against its source.

**Where.**  The released arm's restrained bond and angle deviations from the
template, in units of their restraint σ, ranked (``deviations``, largest
first).  A bond or angle with a riding H in it is not restrained: the tie
holds its bond exactly, and its angle would restrain the skeleton's turn
against an H that cannot turn.

**Not found.**  A template bond wrong by more than ``BOND_SLACK_ANG`` beyond
its covalent-radii sum is not found as a bond, so it is neither restrained in
the released arm nor named: the geometry table's criterion applies to the
template as placed.  The check is blind to that large-error case; read it as
"the data want a different shape", never as "the template is right".

It is never run inside ``fit()``: it costs two refinements per body, so a
caller asks for it once, before quoting a body's geometry or calling a solve
solved.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

import numpy as np

from .. import _atom_paths
from .._nearmiss import refuse_retired
from ..schemas.common import Diagnostic
from ..schemas.pattern import require_two_theta
from ..schemas.structure import AngleRestraint, BondRestraint, Structure

#: The two limits went with ``RIGID_BODY_MISFIT`` (WP-2018): the caller judges.
_RETIRED_KEYWORDS: dict[str, str] = {
    "alpha": "the check no longer judges a body. Compare each row's p_value "
             "with your own level",
    "bic_threshold": "the check no longer judges a body. Compare each row's "
                     "delta_bic with your own level",
}


@dataclass
class BodyMisfitRow:
    """One body's comparison; ``deviations`` are (label, template, released, Δ/σ).

    ``status_body`` and ``status_released`` are the two arms' own ``status``,
    and ``chi2_ordered`` says the released arm's cost (data plus restraint
    rows, what the solver minimised) sits at or below the
    body arm's, within the absolute margin
    :data:`~rietx.report.layer2.NESTED_COST_MARGIN` (the released arm contains
    every pose the body can take).
    Where they say an arm fell short of its optimum, the bias has a direction
    (WP-2220): a short released arm understates the released atoms' gain, and
    a short body arm overstates it.

    ``p_value`` is Hamilton's, the chance of a χ² drop this large if the body
    had the right shape, and ``delta_bic`` is positive where the drop is more
    than the added parameters cost.  Both tests charge ``n_charged``, the parameters the released arm states
    beyond the body arm: each arm's free ones and those its stage held.
    ``n_added`` is the solver's count alone, as
    :class:`~rietx.report.FreedComparison` has the pair.  A held parameter
    moved nothing, so charging it makes the F-test the more conservative.
    """

    phase_index: int
    body: str
    chi2_body: float
    chi2_released: float
    n_points: int
    n_effective: float
    n_free_body: int
    n_added: int
    n_charged: int
    #: ``None``, with ``p_value``, where the test is undefined: no parameter
    #: charged, no degree of freedom left at ``n_effective``, or a
    #: ``chi2_released`` that is not positive
    f_statistic: float | None
    p_value: float | None
    #: ``None`` where either χ² is not positive, which leaves no ratio
    delta_bic: float | None
    # no defaults: a defaulted "converged" would read as an answer about a
    # refit no code had looked at (WP-1076's rule)
    status_body: str
    status_released: str
    chi2_ordered: bool
    deviations: list[tuple[str, float, float, float]] = field(default_factory=list)
    #: declarations of the caller's that could not follow into the released arm
    dropped: list[str] = field(default_factory=list)


@dataclass
class BodyMisfitResult:
    """A row per body, and a ``COMPARISON_UNCONVERGED`` warning per body whose
    two arms did not both reach their optimum."""

    rows: list[BodyMisfitRow]
    diagnostics: list[Diagnostic]


@dataclass
class ReleasedArm:
    """One body's released arm, built by :func:`released_arm`.

    Fit it as the check does: a ``Refinement`` over ``structure``, each of
    ``ties`` declared with ``Refinement.tie(path, source)``, and a stage
    freeing ``free`` beside the scale and background globs.
    """

    #: the structure with the body removed and ``restraints`` added
    structure: Structure
    phase_index: int
    #: the body's name
    body: str
    #: the member labels whose coordinate DOFs ``free`` frees
    freed: list[str]
    #: each riding H that rides, by label, and the parent label it is tied to
    riders: dict[str, str]
    #: the restraints added, at the geometry the body placed its atoms in
    restraints: list[BondRestraint | AngleRestraint]
    #: the coordinate-DOF globs of the freed members
    free: list[str]
    #: each rider's DOF path and its source, ``{parent DOF path: coefficient}``
    ties: dict[str, dict[str, float]]


def _body_at(structure: Structure, body: str, phase: int | None):
    hits = [(ip, b) for ip, ph in enumerate(structure.phases)
            if phase is None or ip == phase
            for b, x in enumerate(ph.rigid_bodies) if x.name == body]
    if len(hits) != 1:
        names = sorted({x.name for ph in structure.phases for x in ph.rigid_bodies})
        raise ValueError(
            f"{'no' if not hits else 'more than one'} rigid body named {body!r}"
            + (f" in phase {phase}" if phase is not None else "")
            + (" (name the phase with phase=)" if hits else "")
            + f"; bodies: {names or 'none'}")
    return hits[0]


def _rider_ties(phase, ip: int, rider: int, parent: int) -> dict[str, dict[str, float]]:
    """The rider's DOF rows as its parent's: B_Hᵀ·θ_H = B_Pᵀ·θ_P, so both
    atoms take one fractional shift (the riding model, Sheldrick 2015,
    *Acta Cryst.* C71, 3–8, in the constant-vector form of the fractional
    coordinates).

    A rider DOF that no parent DOF drives gets no row: the parent cannot move
    that way, so the rider is held there, which is what riding means.
    """
    from ..crystallography.symmetry import resolve_group
    from ..crystallography.wyckoff import coordinate_basis, stabilizer_rotations
    from ..optimize import lapack

    sg = resolve_group(phase.space_group, phase.symmetry_operations)

    def basis(j):
        a = phase.atoms[j]
        return np.asarray(coordinate_basis(stabilizer_rotations(
            sg, np.array([a.x.value, a.y.value, a.z.value]))), dtype=np.float64)

    bh, bp = basis(rider), basis(parent)
    if not len(bp):
        return {}           # a parent with no freedom: the rider is held with it
    c = lapack.lstsq(bh.T, bp.T)[0] if len(bh) else None
    if c is None or not np.allclose(bh.T @ c, bp.T, atol=1e-12):
        raise ValueError(
            f"{phase.atoms[rider].label!r} cannot take every shift of its parent "
            f"{phase.atoms[parent].label!r}: its site symmetry allows fewer "
            "directions; list it in freed= of Refinement.released_arm and fit that arm "
            "by hand (check_rigid_bodies takes no freed=)")
    ridden, held = (_atom_paths.base(ip, phase.atoms, j) for j in (rider, parent))
    return {f"{ridden}.dof.{k}": {
        f"{held}.dof.{m}": float(c[k, m])
        for m in range(len(bp)) if c[k, m] != 0.0}
        for k in range(len(bh)) if np.any(c[k] != 0.0)}


def released_arm(structure: Structure, body: str, *, phase: int | None = None,
                 freed: Iterable[str] | None = None, bond_sigma: float = 0.02,
                 angle_sigma: float = 2.0) -> ReleasedArm:
    """The released arm of the rigid body ``body``: the model the misfit check
    compares the body with.

    The body is removed from its phase and its atoms stay where it placed
    them.  ``freed`` lists the member labels whose coordinates the arm frees;
    by default every member that is not a riding H.  Each riding H not in
    ``freed`` rides: its DOFs are tied to its parent's (the nearest atom of
    the template that does not ride, the rule
    :func:`~rietx.crystallography.riding.set_riding_lengths` places it by), so
    it adds no parameter.  ``freed=body.atoms`` frees every member, riding H
    included, as the check did before WP-1989.  A member neither freed nor
    riding is held where the body placed it.

    Every template bond and bonded angle with a freed atom in it and no rider
    is restrained at its placed value, bonds at ``bond_sigma`` (Å) and angles
    at ``angle_sigma`` (deg), by the geometry table's bonding criterion.  On a
    special position that includes the bonds and angles to the atoms' images
    under the origin's site group, each at the image it joins
    (:func:`_template_geometry`).
    ``phase`` names the phase when two phases carry a body of that name.
    """
    from ..crystallography.riding import riding_parents
    from ..crystallography.structure_factor import compile_phase_sites

    ip, b = _body_at(structure, body, phase)
    ph = structure.phases[ip]
    rb = ph.rigid_bodies[b]
    chosen = [lab for lab in rb.atoms if lab not in rb.riding] if freed is None \
        else list(dict.fromkeys(freed))
    outside = sorted(set(chosen) - set(rb.atoms))
    if outside:
        raise ValueError(f"freed= names atoms that are not members of {body!r}: {outside}")
    index = {a.label: j for j, a in enumerate(ph.atoms)}
    riders = {h: p for h, p in riding_parents(rb).items() if h not in chosen}
    free_j = {index[lab] for lab in chosen}
    rider_j = {index[h] for h in riders}
    _, bonds, angles, places = _template_geometry(ph, rb)
    sites = compile_phase_sites(ph)
    image = {p: _image_op(sites, p[0], np.array([ph.atoms[p[0]].x.value,
                                                ph.atoms[p[0]].y.value,
                                                ph.atoms[p[0]].z.value]), y)
             for p, y in places.items()}

    def kept(*js):
        return not rider_j & set(js) and bool(free_j & set(js))
    lab = [a.label for a in ph.atoms]
    restraints: list[BondRestraint | AngleRestraint] = [
        BondRestraint(atom_i=lab[i], atom_j=lab[q[0]], target=d, sigma=bond_sigma,
                      op_index=image[q][0], translation=image[q][1])
        for i, q, d in bonds if kept(i, q[0])]
    restraints += [AngleRestraint(atom_i=lab[p[0]], atom_j=lab[k], atom_k=lab[q[0]],
                                  target_deg=a, sigma=angle_sigma, op_index_i=image[p][0],
                                  translation_i=image[p][1], op_index_k=image[q][0],
                                  translation_k=image[q][1])
                   for p, k, q, a in angles if kept(p[0], k, q[0])]
    released = structure.model_copy(deep=True)
    released.phases[ip] = ph.model_copy(update={
        "rigid_bodies": [x for x in ph.rigid_bodies if x.name != rb.name],
        "restraints": [*ph.restraints, *restraints]}, deep=True)
    ties: dict[str, dict[str, float]] = {}
    for h, p in riders.items():
        ties.update(_rider_ties(released.phases[ip], ip, index[h], index[p]))
    return ReleasedArm(
        structure=released, phase_index=ip, body=rb.name, freed=chosen, riders=riders,
        restraints=restraints,
        free=[f"{_atom_paths.base(ip, ph.atoms, index[lab])}.dof.*" for lab in chosen], ties=ties)


def _element(species: str) -> str:
    """``crystallography.species.element_symbol``, the one parser: a label gemmi
    maps to its 1.0 Å placeholder is refused there, and would otherwise change
    which pairs count as bonds."""
    from ..crystallography.species import element_symbol

    return element_symbol(species)


def _template_geometry(phase, body):
    """Bonded pairs and angles of the body's molecule as placed, by the
    geometry table's bonding criterion (covalent radii + ``BOND_SLACK_ANG``).

    The molecule is the stored atoms plus their images under the origin's
    site group (``model.restraints.body_molecules``, #1987), so a body on a
    special position gets the bonds and angles that join it to its own
    images.  Two inputs say the images are the body's other orientations,
    never present beside it, and then bring none.  An atom in a disorder
    group with a minus prefix brings no image (CIF core
    ``_atom_site_disorder_group``: its symmetry copies are alternatives).  A
    body any of whose images lies within ``RIGID_BODY_IMAGE_OVERLAP``'s limit
    of a stored atom brings none at all, which covers a body disordered by
    occupancy alone.  A point is ``(atom, e)``, row ``e`` of the atom's
    molecule positions, 0 the stored atom.  Each bond has a stored end and
    each angle a stored vertex; one related to another by the site group is
    the same restraint and is listed once.  Returns ``(members, bonds,
    angles, places)``: bonds ``(i, q, d)`` with ``i`` stored and ``q`` a
    point, angles ``(p, k, q, deg)`` with vertex ``k`` stored, and
    ``places`` each point's fractional position.
    """
    import gemmi

    from ..crystallography.symmetry import resolve_group
    from ..model.geometry import BOND_SLACK_ANG
    from ..model.restraints import _COINCIDENT_D2, _site_group, body_molecules
    from ..params.derived import cartesian_frame
    from ..schemas.structure import RIGID_BODY_OVERLAP_FACTOR

    index = {a.label: j for j, a in enumerate(phase.atoms)}
    members = [index[lab] for lab in body.atoms]
    molecule = body_molecules(phase)
    m = np.asarray(cartesian_frame(phase.cell.lengths_angles()))
    o, group = _site_group(resolve_group(phase.space_group, phase.symmetry_operations),
                           body)

    def point(j, y):
        # the first row of j's molecule at y: an atom on the site element is
        # its own image, and stays one point
        d = (molecule[j] - y) @ m.T
        return (j, int(np.flatnonzero((d * d).sum(axis=1) < _COINCIDENT_D2)[0]))

    rad = {j: float(gemmi.Element(_element(phase.atoms[j].species)).covalent_r)
           for j in members}
    places = {(j, 0): molecule[j][0] for j in members}
    images = {(j, e): molecule[j][e] for j in members for e in range(1, len(molecule[j]))
              if point(j, molecule[j][e]) == (j, e)
              and not str(phase.atoms[j].disorder_group or "").startswith("-")}
    # an image overlapping a stored atom (RIGID_BODY_IMAGE_OVERLAP's limit) is
    # another orientation of a body disordered across its site, declared by
    # occupancy alone or by a group: such a body brings no image
    overlap = any(np.linalg.norm(m @ (y - places[(k, 0)]))
                  < RIGID_BODY_OVERLAP_FACTOR * (rad[q[0]] + rad[k])
                  for q, y in images.items() for k in members)
    if not overlap:
        places.update(images)
    xyz = {p: m @ y for p, y in places.items()}

    def canonical(ends, vertex=None):
        # the site group's orbit of a bond or angle, keyed by its least image
        keys = []
        for r in group:
            moved = [point(j, o + r @ (places[(j, e)] - o)) for j, e in ends]
            keys.append((None if vertex is None else
                         point(vertex[0], o + r @ (places[vertex] - o)),
                         tuple(sorted(moved))))
        return min(keys, key=repr)

    neigh: dict[int, list[tuple[int, int]]] = {j: [] for j in members}
    bonds, seen = [], set()
    for i in members:
        for q in places:
            if q == (i, 0) or (q[1] == 0 and q[0] in members[:members.index(i) + 1]):
                continue
            d = float(np.linalg.norm(xyz[(i, 0)] - xyz[q]))
            if d > rad[i] + rad[q[0]] + BOND_SLACK_ANG:
                continue
            neigh[i].append(q)
            if q[1] == 0:
                neigh[q[0]].append((i, 0))
            key = canonical([(i, 0), q])
            if key not in seen:
                seen.add(key)
                bonds.append((i, q, d))
    angles, seen = [], set()
    for k, nb in neigh.items():
        for a in range(len(nb)):
            for b in range(a + 1, len(nb)):
                p, q = nb[a], nb[b]
                u, v = xyz[p] - xyz[(k, 0)], xyz[q] - xyz[(k, 0)]
                ang = math.degrees(math.acos(np.clip(
                    u @ v / (np.linalg.norm(u) * np.linalg.norm(v)), -1.0, 1.0)))
                if not 5.0 < ang < 175.0:         # a straight angle is not restrainable
                    continue
                key = canonical([p, q], (k, 0))
                if key not in seen:
                    seen.add(key)
                    angles.append((p, k, q, ang))
    return members, bonds, angles, places


def _image_op(sites, j, x, y) -> tuple[int, tuple[int, int, int]]:
    """The frozen orbit operation of atom ``j`` (stored at fractional ``x``)
    and the lattice shift that put it at the fractional point ``y``: a
    restraint's ``op_index`` and ``translation``."""
    ops_r, ops_t = sites.ops[j]
    for k, (r, t) in enumerate(zip(ops_r, ops_t, strict=True)):
        d = np.asarray(y) - (np.asarray(r) @ x + np.asarray(t))
        n = np.round(d)
        if np.allclose(d, n, rtol=0.0, atol=1e-6):
            return k, tuple(int(v) for v in n)
    raise ValueError(f"atom {j}'s orbit has no operation placing it at {y}")


def _later_bodies(ip: int, b: int):
    """The matcher for paths of body ``b`` of phase ``ip`` or of a later body,
    whose index removing ``b`` shifts."""
    import re
    pat = re.compile(rf"phases\.{ip}\.rigid_bodies\.(\d+)\.")

    def hit(path: str) -> bool:
        m = pat.match(path)
        return m is not None and int(m.group(1)) >= b
    return hit


def _held_about_a_bond(ref, body, base: str, refined: dict[str, int],
                       free: tuple[str, ...]) -> set[str]:
    """The refined rows the body arm holds so that one stage can free the rest.

    A torsion and a dihedral about the same bond may not be free together
    (``RIGID_BODY_TORSION_REACH``, ``ParameterTable.refuse_free_internals``),
    but a fit may refine them in turn.  Per bond, over all its torsions and
    dihedrals at once, the side the fit freed last stays, which is the one it
    left free where it left either.  ``refined`` maps each path the fit
    refined to the last stage that freed it, and a path the caller's ``free``
    globs name is free in the arm whatever the fit did, so its side stays.  A
    path counts by every row that moves with it (``entry_reach``): a dihedral
    may follow a named variable or another line's.
    """
    held: set[str] = set()
    if not (body.torsions and body.zmatrix):
        return held
    table = ref._table_for(ref.fitted_structure)
    reach = table.entry_reach()
    last = {**refined, **dict.fromkeys(table.would_free(list(free)), math.inf)}
    for bond in {frozenset(t.axis) for t in body.torsions}:
        twists = {f"{base}.torsions.{t}.twist" for t, torsion in enumerate(body.torsions)
                  if set(torsion.axis) == bond}
        dihedrals = {f"{base}.zmatrix.{k}.dihedral" for k, z in enumerate(body.zmatrix)
                     if z.dihedral is not None
                     and {body.zmatrix[z.b].atom, body.zmatrix[z.c].atom} == bond}
        turns, bends = ([p for p in last if rows & set(reach.get(p, [p]))]
                        for rows in (twists, dihedrals))
        if turns and bends:
            held |= set(bends if max(last[p] for p in turns) > max(last[p] for p in bends)
                        else turns)
    return held


def _fit(ref, structure, data, globs, max_iter, drop=None, ties=None):
    """One arm: a trial over the caller's declarations, on ``structure``.

    ``drop`` (a path predicate) removes the ties that could not mean
    the same thing on ``structure``; the paths dropped are returned.  ``ties``
    (``ReleasedArm.ties``) are the arm's own, declared once ``structure`` is
    in, so the drop never reaches them.
    """
    from ..strategy.staged import RefinementPlan, Stage

    trial = ref._trial(record=False)
    dropped: list[str] = []
    if drop is not None:
        for path in [p for p, s in trial._ties.items()
                     if drop(p) or any(drop(q) for q in s.sources)]:
            del trial._ties[path]
            dropped.append(f"tie {path}")
        # a fixed row's refine setting rides on the model object it is in
        # (WP-2341), so it follows a body renumbering with no drop here
    trial.edit(structure=structure)
    if ties:
        # the caller's free set names the removed body's rows, and a tie's
        # table build would restore it and warn they are gone; the arm's one
        # stage replaces the free set anyway
        trial._free_paths = []
        for path, source in ties.items():
            trial.tie(path, source)
    # an arm frees its globs and nothing else.  A row the caller set to refine
    # (``vary=True``) is free in every fit, and one no stage names refuses the
    # fit (WP-2341), so each such row outside the globs is held where it stands
    table = trial._table_for(trial.structure)
    named = set(table.would_free(list(globs)))
    trial._pin(p for p in table.would_free(table.paths_with_setting(True))
               if p not in named)
    res = trial.fit(data, mode=ref._mode, telemetry=False,
                    two_theta_limits=ref._limits,
                    plan=RefinementPlan(stages=[
                        Stage("misfit_check", list(globs), max_iter=max_iter)],
                        # the plan settings the caller's fit ran with
                        # (``Refinement._plan_settings``, WP-2002 B1)
                        correlation_guard=trial._plan_settings["correlation_guard"],
                        phase_support_sigma=trial._plan_settings["phase_support_sigma"],
                        # and its last stage's stop (WP-2317 R6)
                        shift_over_esd_tol=trial._plan_settings["shift_over_esd_tol"],
                        # and no closing stage: the two arms are compared with
                        # each other, never with the fit, so their windows need
                        # only agree, and a trial the package discards pays for
                        # no extra solve (WP-2002, the sixth round's Q1 and Q2)
                        closing_window_tol=None))
    return trial, res, dropped


def rigid_body_misfit(ref, data, *, free: tuple[str, ...] = (
        "phases.*.scale", "instrument.background.*"),
        bond_sigma: float = 0.02, angle_sigma: float = 2.0,
        max_iter: int = 200,
        on_arm: Callable[[str, str, object], None] | None = None,
        **retired) -> BodyMisfitResult:
    """Compare every rigid body of ``ref``'s fitted model with its atoms released.

    ``ref`` must have been fitted: both arms start from its refined state, and
    from an unrefined pose a badly placed body would read as a misshapen one.
    ``on_arm(body, "body" | "released", result)`` sees each arm's result.

    ``free`` are the non-body globs both arms refine (the scale and background
    by default; add the profile or a free atom's DOFs to match your plan).
    ``bond_sigma`` (Å) and ``angle_sigma`` (deg) are the released arm's
    restraint widths: stiff enough to keep the molecule a molecule, loose enough
    that the data can say which bond it disagrees with.  Returns a row per
    body, whose ``p_value``, ``delta_bic`` and ``deviations`` the caller
    judges, and a ``COMPARISON_UNCONVERGED`` warning per body whose two arms
    did not both reach their optimum (WP-2220).
    """
    from ..refine import require_refinement

    refuse_retired("check_rigid_bodies()", retired, _RETIRED_KEYWORDS)
    require_refinement(ref, "rigid_body_misfit")
    require_two_theta(data, "rigid_body_misfit()", instrument=ref.instrument)
    if ref.result_ is None:
        raise ValueError(
            "rigid_body_misfit needs a fitted Refinement: both arms start from "
            "its refined state, and from an unrefined pose a badly placed body "
            "would read as a misshapen one. Call ref.fit(...) first.")
    from scipy.stats import f as f_dist

    from ..crystallography.structure_factor import compile_phase_sites
    from ..optimize.statistics import _chi2_absolute, effective_sample_size
    from ..params.derived import cartesian_frame
    from .layer2 import (
        _chi2_ordered,
        _chi2_read_beside,
        _comparison_unconverged,
        _hamilton_f,
        _stage_held,
        delta_bic,
    )

    # every path any stage of the caller's fit freed (R8), and every row the
    # last one left free: a ``run_stage`` result holds its own stage alone, and
    # ``freed`` names only what a stage added to the rows already free.  Each
    # maps to the last stage that freed it, a row left free to past the last
    stages = ref.result_.stages
    refined = {path: k for k, st in enumerate(stages) for path in st.freed}
    refined |= {p.path: len(stages) for p in ref.result_.parameters if p.vary}
    base: Structure = ref.fitted_structure.model_copy(deep=True)
    rows: list[BodyMisfitRow] = []
    diagnostics: list[Diagnostic] = []
    for ip, phase in enumerate(base.phases):
        if not phase.rigid_bodies:
            continue
        labels = [a.label for a in phase.atoms]
        index = {lab: j for j, lab in enumerate(labels)}
        for b, body in enumerate(phase.rigid_bodies):
            bb = f"phases.{ip}.rigid_bodies.{b}"
            # the body's own torsions and Z internals are the body arm's DOFs
            # only where the caller's fit refined them (R8, Yue's ruling of
            # 2026-12-15 on #2187): read off the fit's StageResult.freed, the
            # same rule for a plain and a Z body.  BodyTorsion.vary and an
            # internal's vary say what the model declares, not what the fit
            # refined, and a torsion the caller held at a wrong value would
            # be freed here, fit the data and give a false all-clear
            own = [f"{bb}.torsions.{t}.twist" for t in range(len(body.torsions))]
            own += [f"{bb}.zmatrix.{k}.{name}" for k, line in enumerate(body.zmatrix)
                    for name, _p in line.internals()]
            held = _held_about_a_bond(ref, body, bb, refined, free)
            shape = [q for q in own if q in refined and q not in held]
            ref_a, res_a, _ = _fit(ref, base.model_copy(deep=True), data,
                               [*free, f"{bb}.origin.dof.*", f"{bb}.rotation.*",
                                *shape], max_iter)
            if on_arm is not None:
                on_arm(body.name, "body", res_a)
            # the released arm: same model, this body's heavy atoms freed and
            # held by restraints at the geometry the body placed them in, each
            # riding H tied to its parent (WP-1989)
            arm = released_arm(base, body.name, phase=ip, bond_sigma=bond_sigma,
                               angle_sigma=angle_sigma)
            ref_b, res_b, dropped = _fit(
                ref, arm.structure, data, [*free, *arm.free], max_iter,
                drop=_later_bodies(ip, b), ties=arm.ties)
            if on_arm is not None:
                on_arm(body.name, "released", res_b)
            sa, sb = res_a.statistics, res_b.statistics
            # both on the released arm's windows, as compare_freed reads a pair
            chi_a, chi_b = _chi2_read_beside(ref_a, ref_b), _chi2_absolute(sb)
            n = int(sa.n_points)
            n_eff = effective_sample_size(n, sa.esd_inflation)
            k_a = int(sa.n_free_parameters)
            added = int(sb.n_free_parameters) - k_a
            # what a stage held is still a parameter of its arm (WP-2018, C22)
            stated_a = k_a + len(_stage_held(res_a))
            charged = k_a + added + len(_stage_held(res_b)) - stated_a
            test = _hamilton_f(chi_a, chi_b, n, stated_a, charged, n_effective=n_eff)
            if test is None:
                f_stat, p = None, None
            else:
                f_stat, dof = test
                p = float(f_dist.sf(f_stat, charged, dof))
            dbic = delta_bic(chi_a, chi_b, n, charged, n_effective=n_eff)
            # the comparison is between two optima: an arm short of its own
            # biases it (WP-2220)
            ordered = _chi2_ordered(res_a, res_b, (chi_a, chi_b))
            members = [index[lab] for lab in body.atoms]
            short = _comparison_unconverged(
                res_a.status, res_b.status, chi_a, chi_b, ordered,
                where=[_atom_paths.base(ip, phase.atoms, j) for j in members],
                names=("rigid-body", "released"))
            if short is not None:
                diagnostics.append(short.model_copy(update={
                    "message": f"Rigid body {body.name!r} (phase {ip}): "
                               + short.message}))
            # where: the released geometry against the template, in σ units,
            # for each restrained bond and angle
            fitted = ref_b.fitted_structure.phases[ip]
            devs = []
            m = np.asarray(cartesian_frame(fitted.cell.lengths_angles()))

            sites = compile_phase_sites(fitted)

            def cart(j, op=None, n=(0, 0, 0), ph=fitted, m=m, sites=sites):
                x = np.array([ph.atoms[j].x.value, ph.atoms[j].y.value,
                              ph.atoms[j].z.value])
                if op is not None:
                    x = (np.asarray(sites.ops[j][0][op]) @ x
                         + np.asarray(sites.ops[j][1][op]) + np.asarray(n))
                return m @ x

            def name(j, op, n, x0):
                # an image of the stored atom (a site body's other half) is primed
                return labels[j] + ("" if np.allclose(cart(j, op, n), x0) else "′")
            for r in arm.restraints:
                if isinstance(r, BondRestraint):
                    i, j, d = index[r.atom_i], index[r.atom_j], r.target
                    xj = cart(j, r.op_index, r.translation)
                    d1 = float(np.linalg.norm(cart(i) - xj))
                    devs.append((f"{labels[i]}–{name(j, r.op_index, r.translation, cart(j))}",
                                 d, d1, (d1 - d) / bond_sigma))
                else:
                    i, k, j = (index[x] for x in (r.atom_i, r.atom_j, r.atom_k))
                    a = r.target_deg
                    xi = cart(i, r.op_index_i, r.translation_i)
                    xj = cart(j, r.op_index_k, r.translation_k)
                    u, v = xi - cart(k), xj - cart(k)
                    a1 = math.degrees(math.acos(np.clip(
                        u @ v / (np.linalg.norm(u) * np.linalg.norm(v)), -1, 1)))
                    devs.append((f"{name(i, r.op_index_i, r.translation_i, cart(i))}–"
                                 f"{labels[k]}–"
                                 f"{name(j, r.op_index_k, r.translation_k, cart(j))}",
                                 a, a1, (a1 - a) / angle_sigma))
            devs.sort(key=lambda r: -abs(r[3]))
            rows.append(BodyMisfitRow(
                phase_index=ip, body=body.name, chi2_body=chi_a, chi2_released=chi_b,
                n_points=n, n_effective=n_eff, n_free_body=k_a, n_added=added,
                n_charged=charged,
                f_statistic=f_stat, p_value=p, delta_bic=dbic,
                deviations=devs, dropped=dropped, status_body=res_a.status,
                status_released=res_b.status, chi2_ordered=ordered))
    return BodyMisfitResult(rows=rows, diagnostics=diagnostics)
