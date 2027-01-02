"""The one verb that puts a site's coinciding images on its special position (#1007).

:func:`~.symmetry.site_twin_merge` is the rule; this is where a ``Structure``
meets it, from every boundary that can say so.  The schema is strict and has no
diagnostics channel (root ``CLAUDE.md``: *a silent correction is a reader's to
make, never a table's*), so ``Phase`` validation moves nothing.  Instead each
boundary that builds or changes a structure calls :func:`merge_site_twins` and
reports on its own channel: ``structure_from_cif`` (as ``CIF_SITE_TWINS_MERGED``,
through its own message), the project readers' ``to_structure``,
``RefinementTree.load``, and the ``Refinement`` verbs that take a structure in
(construction, ``edit``, ``set_values``, ``checkout``), which carry the finding
to the next result they return.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import NamedTuple

import numpy as np

from .. import _atom_paths, _symcode
from .._atom_paths import SEGMENT
from ..schemas.common import Diagnostic, combined_setting
from ..schemas.params import TieSpec
from ..schemas.structure import (
    _RESTRAINT_KIND,
    LABEL_ALLOWED_CHARACTERS,
    Phase,
    Structure,
    ValueRestraint,
    is_scaffold_phase,
    label_segment_fault,
    restraint_atoms,
    restraint_images,
    restraint_on,
)
from .adp import U_NAMES, tensor_from_voigt, voigt_from_tensor
from .symmetry import (
    TWIN_COORD_TOL,
    TwinMerge,
    _group_arrays,
    expand_positions,
    group_key,
    resolve_group,
    site_orbit,
    site_stabilizer_indices,
    site_twin_merge,
)
from .wyckoff import adp_basis, adp_projection, coordinate_basis, stabilizer_rotations


def _num(v: float) -> str:
    return f"{v:.4g}"


def _content_change(occ: float, merge: TwinMerge) -> str:
    """The merge's atoms per cell both ways, for the message.

    The merge keeps the stated occupancy, so the site's content goes from
    ``before × occ`` to ``after × occ`` atoms per cell.  It happens only where
    the unmerged model puts more than one atom at one place
    (:func:`applied_twin_merges`), so the split-pair reading, which would
    divide the content by ``before/after``, is the kept branch's to say.
    """
    return (f"Atoms per cell (multiplicity × occupancy): {merge.before} × {_num(occ)} = "
            f"{_num(merge.before * occ)} → {merge.after} × {_num(occ)} = "
            f"{_num(merge.after * occ)}.")


#: :func:`_content_change`'s sentence: its numbers can carry a decimal point.
_CONTENT_SENTENCE = re.compile(r"Atoms per cell \(multiplicity × occupancy\): .*? = \S+ → .*? = \S+?\.(?= |$)")


def message_notes(message: str) -> str:
    """What a ``SITE_TWINS_MERGED`` message says after its atoms-per-cell sentence.

    The coordinates released and the tensor projected, each as its own sentence,
    with their leading space; ``""`` if there are none.  For a reader that
    rewrites the head of the message and must keep what the merge said about
    making the site fit its position (#1014 round 7, item 3).
    """
    m = _CONTENT_SENTENCE.search(message)
    return message[m.end():] if m else ""


def _fixed_by_symmetry(atom, sg, position: np.ndarray, diagnostics_note: list[str]):
    """``atom``'s coordinates and tensor as the special position ``position`` allows them.

    What the merge moves onto a position, the parameter table then checks
    against that position, and refuses what it did not allow before the move:
    a coordinate with ``vary=True`` where the site symmetry allows no positional
    freedom, and an anisotropic tensor outside the allowed subspace.  So the
    merge clears ``vary`` on exactly the coordinates
    :meth:`~rietx.refine.Refinement.fix_special_positions` would, and projects
    the tensor onto the allowed patterns by the group average U ↦ (1/|G|) Σ R·U·Rᵀ
    over the site group, R untransposed (the Reynolds operator; the patterns
    are :func:`~.wyckoff.adp_basis`'s, which is the same invariant subspace,
    Peterse & Palm, 1966, Acta Cryst. 20, 147).
    A mean of congruences of a positive-definite tensor is positive definite,
    so the projection cannot make a tensor the model then refuses
    (``ADP_NOT_POSITIVE_DEFINITE``), which a least-squares projection in the six
    components, whose metric the site group does not preserve, did on 1.3 % of
    hexagonal tensors (maintainer's measurement, #1014 round 4).  Each is said in
    ``diagnostics_note``.
    """
    rotations = stabilizer_rotations(sg, position)
    update: dict = {}
    coords = {}
    for n, v in zip("xyz", position, strict=True):
        param = getattr(atom, n).model_copy(update={"value": float(v)})
        coords[n] = param
    if len(coordinate_basis(rotations)) == 0 and any(p.vary for p in coords.values()):
        for p in coords.values():
            p.vary = False
        diagnostics_note.append(
            "Its coordinates were set to vary=False: the position allows no "
            "positional freedom.")
    update.update(coords)
    if atom.aniso is not None:
        u0 = np.array(atom.aniso.values(), dtype=np.float64)
        tensor = tensor_from_voigt(u0)
        mean = sum(r.astype(np.float64) @ tensor @ r.astype(np.float64).T
                   for r in rotations) / len(rotations)
        u1 = voigt_from_tensor(mean)
        change = float(np.abs(u1 - u0).max())
        if change > 1e-6 * max(float(np.abs(u0).max()), 1e-6):
            aniso = atom.aniso.model_copy(update={
                name: getattr(atom.aniso, name).model_copy(update={"value": float(v)})
                for name, v in zip(("u11", "u22", "u33", "u12", "u13", "u23"),
                                   u1, strict=True)})
            update["aniso"] = aniso
            diagnostics_note.append(
                f"Its anisotropic tensor was projected onto the tensors the "
                f"position allows (largest change {change:.2g} Å²).")
    return update


def _tensor_fits(sg, atom) -> bool:
    """Whether the atom's position allows its anisotropic tensor to one atom."""
    xyz = (atom.x.value, atom.y.value, atom.z.value)
    basis = adp_basis(stabilizer_rotations(sg, np.array(xyz)))
    return adp_projection(basis, np.array(atom.aniso.values()))[2]


def _landed_here(atom) -> tuple[float, float, float, float]:
    """What :attr:`AnisoU._landed_at` holds: the site, as a site count reads it."""
    return (atom.x.value, atom.y.value, atom.z.value, atom.occ.value)


def keeps_landed_tensor(atom) -> bool:
    """Whether a fit left this atom's tensor at the coordinates it has now."""
    return atom.aniso is not None and atom.aniso._landed_at == _landed_here(atom)


def _aniso_sites(structure):
    """``(phase index, atom index, group, atom)`` of each anisotropic atom."""
    for i, phase in enumerate(structure.phases):
        if any(a.aniso is not None for a in phase.atoms):
            sg = resolve_group(phase.space_group, phase.symmetry_operations)
            yield from ((i, j, sg, a) for j, a in enumerate(phase.atoms)
                        if a.aniso is not None)


def keep_landed_tensors(structure) -> None:
    """Mark each tensor its position forbids as the one a fit ended with (WP-2418).

    For models a fit wrote.  A split pair refines with the freedoms of the
    general position, and may end within the site tolerance of a mirror with a
    U12 the mirror forbids to one atom.  The fit counted the pair as two atoms,
    whose tensors are each other's images, so the curve is well defined and the
    tensor is its answer.  The parameter table carries a marked tensor exactly,
    and refuses an unmarked one, which is somebody's statement.
    """
    for _, _, sg, atom in _aniso_sites(structure):
        atom.aniso._landed_at = None if _tensor_fits(sg, atom) else _landed_here(atom)


def carry_landed_tensors(old, new) -> None:
    """Carry the marks of :func:`keep_landed_tensors` onto an edited structure.

    An edit may rebuild its atoms from a document, which holds no mark.  A tensor
    the edit restated is the caller's, and is left unmarked.
    """
    for io, i in _phase_pairs(old, new):
        a, b = old.phases[io].atoms, new.phases[i].atoms
        for jo, jn in _matched_atoms(old, io, new, i):
            was, now = a[jo].aniso, b[jn].aniso
            if was is not None and now is not None:
                now._landed_at = (was._landed_at if was.values() == now.values()
                                  else None)


def _tensor_settings(phase, atom) -> list[bool | None]:
    """The refine setting of each component of ``atom``'s tensor that its position
    in ``phase``, the phase holding it, lets move: a flag on one that symmetry
    holds at zero is not read."""
    try:
        sg = resolve_group(phase.space_group, phase.symmetry_operations)
    except (ValueError, RuntimeError):
        return []                          # a table refuses the group
    basis = adp_basis(stabilizer_rotations(
        sg, np.array([atom.x.value, atom.y.value, atom.z.value])))
    return [getattr(atom.aniso, u).vary
            for v, u in enumerate(U_NAMES) if np.any(basis[:, v])]


def carry_displacement_fix(old, new, through: Mapping[str, str | None] | None = None
                           ) -> None:
    """Keep an atom's displacement fixed through a switch between Biso and U^ij.

    A parameter a person fixed is never freed later by the package (Yue's ruling
    of 2026-12-05, extended to this switch on 2026-12-31, WP-2435).  The two
    are one displacement in two forms, so where ``old`` holds it fixed
    (``vary=False``) in the form it had, ``new`` holds it fixed in the form it
    takes.  A tensor counts as fixed where any component is, the rule a row of
    several sources follows (:func:`~rietx.schemas.common.combined_setting`).

    While the tensor is there the old ``biso.vary`` is a record nothing reads.  A
    tensor the person set to refine since is their release of the displacement, so
    its Biso comes back left to the plan.  One left to the plan says nothing, and
    a ``False`` on the Biso stands.

    What the edit itself says wins: a new form set to refine stays so, and so
    does a tensor whose Biso the same edit released.  A tensor with some
    components at ``False`` and none set to refine has the rest fixed too.  A Biso fixed only in
    ``new`` is no fix of the person's, since declaring a tensor asks for one that
    does not refine.  An atom that was not in ``old`` switched nothing, though it
    has the place of one that was (WP-2429): an atom or a phase under a new name is
    the old one where all but the displacements is unchanged, or where ``through``
    (:func:`_phase_pairs`') says so.  Nor did
    one a new file put elsewhere: a tensor's fix is carried to a Biso only at the
    same position and occupancy, since a file's own Biso carries no setting that
    would tell the two apart.
    """
    def pairs(before, after, field: str, stated: Callable[[], list[tuple[int, int]]]):
        return dict(stated()) if through is not None else _same_items(
            before, after, field, read=_but_displacements)

    for io, i in pairs(old.phases, new.phases, "name",
                       lambda: _phase_pairs(old, new, through=through)).items():
        a, b = old.phases[io].atoms, new.phases[i].atoms
        for jo, jn in pairs(a, b, "label", lambda io=io, i=i: _matched_atoms(
                old, io, new, i, through=through)).items():
            was, now = a[jo], b[jn]
            if was.aniso is None and now.aniso is not None:
                if (was.biso.vary is False and now.biso.vary is False
                        and True not in _tensor_settings(new.phases[i], now)):
                    for u in U_NAMES:
                        getattr(now.aniso, u).vary = False
            elif (was.aniso is not None and now.aniso is None
                    and _landed_here(was) == _landed_here(now)):
                tensor = combined_setting(_tensor_settings(old.phases[io], was))
                if tensor is False and now.biso.vary is None:
                    now.biso.vary = False
                elif tensor is True and was.biso.vary is False and now.biso.vary is False:
                    now.biso.vary = None


def restate_landed_tensors(structure) -> list[str]:
    """Make a marked tensor its position's where the caller has restated the site.

    One atom at occupancy 1 on the mirror, say, where the fit had a split pair:
    its tensor must obey the mirror, and no verb can set the component that
    does not.  The group average of :func:`_fixed_by_symmetry`, which leaves the
    pair's mean square displacements as they were.  Returns one sentence for each
    site, naming both tensors.
    """
    said = []
    for i, j, sg, atom in list(_aniso_sites(structure)):
        if atom.aniso._landed_at is None or keeps_landed_tensor(atom):
            continue
        if not _tensor_fits(sg, atom):
            was = atom.aniso.values()
            xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
            new = _fixed_by_symmetry(atom, sg, xyz, []).get("aniso", atom.aniso)
            structure.phases[i].atoms[j].aniso = new
            said.append(
                f"{_atom_paths.base(i, structure.phases[i].atoms, j)}: the last fit "
                f"left the tensor {_tensor_text(was)}, which the position does not "
                f"allow to one atom. The site has been restated since, so its tensor "
                f"is now {_tensor_text(new.values())}, the average over the "
                f"position's symmetry")
        structure.phases[i].atoms[j].aniso._landed_at = None
    return said


def _body_stands(phase, body) -> tuple:
    """What decides how a body's sites are read: its origin and each member
    atom as a site count reads it, under the phase's group.  ``None`` stands for an
    atom the phase lacks, as in an edit not checked yet, which refuses it."""
    atoms = {a.label: _landed_here(a) for a in phase.atoms}
    return (body.origin.values(), tuple(atoms.get(lab) for lab in body.atoms),
            phase.space_group, tuple(phase.symmetry_operations or ()))


def keep_body_sites(structure, began: Mapping[str, Sequence[float]] = MappingProxyType({})
                    ) -> None:
    """Mark each rigid body as the one a fit left where it stands (WP-2418).

    For models a fit wrote.  A fit builds a body once, at its start, and may
    carry it onto a symmetry element.  With an atom there and the origin off it,
    a table refuses a body somebody states (``RIGID_BODY_NOT_INVARIANT``), since
    a turn takes the atom off its site and the next stage counts more images.
    A later call keeps the fit's count, so that reason is gone.  With the origin
    there, a table gives the body the freedoms of the element, and the fit had
    all of them: a tilt of a disordered body changes the curve to first order.

    So a marked body is built as its fit built it, with the site symmetry of the
    position the fit started from.  ``began`` gives that origin by
    ``phases.i.rigid_bodies.b.origin`` (``ParameterTable.body_sites``).  A body it
    does not name keeps the start it was marked with, else takes its own origin.
    A body, an occupancy or a group changed since is the caller's statement.
    """
    kept = body_sites_kept(structure)
    for i, phase in enumerate(structure.phases):
        for b, body in enumerate(phase.rigid_bodies):
            base = f"phases.{i}.rigid_bodies.{b}.origin"
            start = began.get(base, kept.get(base, body.origin.values()))
            body.origin._began_at = (tuple(float(v) for v in start),
                                     _body_stands(phase, body))


def body_sites_kept(structure) -> dict[str, tuple[float, float, float]]:
    """``{origin base path: the origin its fit began from}`` of each body still
    standing where a fit left it (:func:`keep_body_sites`)."""
    return {f"phases.{i}.rigid_bodies.{b}.origin": mark[0]
            for i, phase in enumerate(structure.phases)
            for b, body in enumerate(phase.rigid_bodies)
            if (mark := body.origin._began_at) is not None
            and mark[1] == _body_stands(phase, body)}


def body_partners(old, new, through: Mapping[str, str | None] | None = None
                  ) -> dict[tuple[int, int], tuple[int, int]]:
    """``{(phase, body) in new: (phase, body) in old}``, matched by name, one
    under a new name by what it holds (:func:`_same_items`).  ``through``, where
    given, is :func:`value_moves`' answer, which names every body."""
    if through is not None:
        return {tuple(int(n) for n in now.split(".")[1::2]): (io, bo)
                for io, phase in enumerate(old.phases) for bo in range(len(phase.rigid_bodies))
                if (now := through.get(f"phases.{io}.rigid_bodies.{bo}")) is not None}
    return {(i, b): (io, bo) for io, i in _phase_pairs(old, new)
            for bo, b in _same_items(old.phases[io].rigid_bodies,
                                     new.phases[i].rigid_bodies, "name").items()}


def _body_pose(phase, body) -> tuple:
    """What states a body: :func:`_body_stands` with its pose for its atoms' places."""
    occ = {a.label: a.occ.value for a in phase.atoms}
    return (body.origin.values(), tuple(body.orientation),
            tuple(t.angle for t in body.torsions), tuple(map(tuple, body.template)),
            tuple(occ.get(lab) for lab in body.atoms),
            phase.space_group, tuple(phase.symmetry_operations or ()))


def same_body(old, was: tuple[int, int], new, now: tuple[int, int],
              tol: float = 0.0) -> bool:
    """Whether the body at ``now`` in ``new`` stands within ``tol`` of the one
    at ``was`` in ``old``.

    Its atoms are where they were, or its pose is.  A body keeps its size in Å,
    so a change of the cell alone moves its atoms' fractions and restates
    nothing about it.
    """
    (a, x), (b, y) = ((s.phases[i], s.phases[i].rigid_bodies[k])
                      for s, (i, k) in ((old, was), (new, now)))
    return (_nearly(_body_stands(a, x), _body_stands(b, y), tol)
            or _nearly(_body_pose(a, x), _body_pose(b, y), tol))


def same_body_atoms(old, new, tol: float = 0.0) -> dict[tuple[int, int], tuple[int, int]]:
    """``{(phase, atom) in new: (phase, atom) in old}`` of each atom placed by a
    body that is the same in both (:func:`same_body`)."""
    out = {}
    for (i, b), (io, bo) in body_partners(old, new).items():
        body, was = new.phases[i].rigid_bodies[b], old.phases[io].rigid_bodies[bo]
        if body.atoms == was.atoms and same_body(old, (io, bo), new, (i, b), tol):
            now, then = ({a.label: j for j, a in enumerate(p.atoms)}
                         for p in (new.phases[i], old.phases[io]))
            out.update({(i, now[lab]): (io, then[lab]) for lab in body.atoms})
    return out


def follow_the_cell(old, new) -> None:
    """Carry the marks of a landed body and of its atoms' tensors from ``old`` to
    ``new``, where the cell alone has moved its atoms (:func:`same_body`)."""
    kept = body_sites_kept(old)
    for (i, b), (io, bo) in body_partners(old, new).items():
        start = kept.get(f"phases.{io}.rigid_bodies.{bo}.origin")
        if start is not None and same_body(old, (io, bo), new, (i, b)):
            body = new.phases[i].rigid_bodies[b]
            body.origin._began_at = (start, _body_stands(new.phases[i], body))
    for (i, j), (io, jo) in same_body_atoms(old, new).items():
        now, was = new.phases[i].atoms[j], old.phases[io].atoms[jo]
        if (now.aniso is not None and keeps_landed_tensor(was)
                and now.aniso.values() == was.aniso.values()):
            now.aniso._landed_at = _landed_here(now)


def _nearly(a, b, tol: float) -> bool:
    """Whether two :func:`_body_stands` agree, each number to ``tol``."""
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(_nearly(x, y, tol)
                                        for x, y in zip(a, b, strict=True))
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= tol
    return a == b


def carry_body_sites(old, new, tol: float = 0.0,
                     through: Mapping[str, str | None] | None = None) -> None:
    """Carry the marks of :func:`keep_body_sites` onto ``new``, where each body
    stands within ``tol`` of where ``old`` has it.

    For an edit, whose document holds no mark, and for a series' next pattern,
    which solves for the coordinates it takes over.  A body ``old`` lacks is the
    caller's statement, whatever fit it was copied from.  ``through`` is
    :func:`_phase_pairs`'.
    """
    kept = body_sites_kept(old)
    partners = body_partners(old, new, through)
    for i, phase in enumerate(new.phases):
        for b, body in enumerate(phase.rigid_bodies):
            io, bo = partners.get((i, b), (None, None))
            start = kept.get(f"phases.{io}.rigid_bodies.{bo}.origin")
            if start is not None and same_body(old, (io, bo), new, (i, b), tol):
                body.origin._began_at = (start, _body_stands(phase, body))
            elif start is not None or body.origin._began_at:
                _as_stated(phase, body)


def _as_stated(phase, body) -> None:
    """Unmark ``body``, and unset ``vary=True`` on an origin its position fixes.

    The fit set the flag down there, not the caller, and a table refuses it.
    """
    origin = body.origin
    origin._began_at = None
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    if not len(coordinate_basis(stabilizer_rotations(sg, np.array(origin.values())))):
        for param in (origin.x, origin.y, origin.z):
            if param.vary:
                param.vary = None


def as_stated_bodies(structure):
    """``structure`` with no body marked, a copy where one was.

    For a constructor: a body another fit left is this caller's statement.
    """
    if not any(body.origin._began_at for phase in structure.phases
               for body in phase.rigid_bodies):
        return structure
    structure = structure.model_copy(deep=True)
    for phase in structure.phases:
        for body in phase.rigid_bodies:
            if body.origin._began_at:
                _as_stated(phase, body)
    return structure


def off_body_site(sg, phase, atom):
    """The rigid body of ``atom`` where its origin is off the atom's element, else ``None``."""
    body = next((b for b in phase.rigid_bodies if atom.label in b.atoms), None)
    if body is None:
        return None
    at = site_stabilizer_indices(sg, _landed_here(atom)[:3])
    origin = site_stabilizer_indices(sg, body.origin.values())
    return None if set(at) <= set(origin) else body


def recount_bodies(structure, split) -> None:
    """Unmark a body with an atom ``split`` counts afresh on an element its fit began off.

    The refusal's reason then holds: a turn the fit had takes the atom off, and
    the next stage would count other images.  Read at the start the mark holds,
    since the origin may have landed on the element with the atom.
    """
    for phase, ops in zip(structure.phases, split, strict=True):
        marked = {lab: b for b in phase.rigid_bodies if b.origin._began_at
                  for lab in b.atoms}
        if not marked:
            continue
        sg = resolve_group(phase.space_group, phase.symmetry_operations)
        for atom, (rot, _) in zip(phase.atoms, ops, strict=True):
            body = marked.get(atom.label)
            if body is None or (mark := body.origin._began_at) is None:
                continue
            orbit = site_orbit(sg, np.array(_landed_here(atom)[:3]))
            if len(orbit.stabilizer_ops) == 1 or len(rot) > orbit.multiplicity:
                continue
            if not {int(g) for g in orbit.stabilizer_ops} <= set(
                    site_stabilizer_indices(sg, mark[0])):
                _as_stated(phase, body)


def _tensor_text(u6) -> str:
    return ("(" + ", ".join(f"{n.upper()} {_num(v)}" for n, v in
                            zip(U_NAMES, u6, strict=True)) + ") Å²")


def landed_tensor_note(sg, atom) -> str:
    """What ``SITE_MULTIPLICITY_KEPT`` adds for a tensor the position forbids."""
    if atom.aniso is None or _tensor_fits(sg, atom):
        return ""
    xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
    one = _fixed_by_symmetry(atom, sg, xyz, []).get("aniso", atom.aniso)
    return (f" Its tensor {_tensor_text(atom.aniso.values())} is kept as fitted, and "
            "the components the position forbids to one atom are held from here on. "
            "A new object refuses it there. "
            f"One atom there takes {_tensor_text(one.values())}.")


def _kept_message(atom, phase_name: str | None, source: str | None, xyz, merge: TwinMerge,
                  position: list[float]) -> tuple[str, str]:
    """Message and suggestion for a site left as stored, whose merge would lose content."""
    occ = atom.occ.value
    ratio = merge.before / merge.after
    message = (
        f"{source + ': ' if source else ''}site {atom.label!r}"
        f"{f' of phase {phase_name!r}' if phase_name else ''} is stated at {[round(float(v), 6) for v in xyz]}, "
        f"where it puts {merge.before} positions in the cell in pairs "
        f"{merge.gap:.2g} Å apart; nothing was moved. The coordinates cannot "
        f"say which of two things this is. One atom stated off its special "
        f"position {[round(v, 6) for v in position]} ({merge.after} positions) "
        f"holds {merge.after} × {_num(occ)} = {_num(merge.after * occ)} atoms "
        f"per cell there, at occupancy {_num(occ)}. A split pair of part-atoms "
        f"holds {merge.before} × {_num(occ)} = {_num(merge.before * occ)} as "
        f"stored, and {merge.after} × {_num(occ * ratio)} = "
        f"{_num(merge.before * occ)} on the position, at occupancy "
        f"{_num(occ * ratio)}. The model is left as stored and counts the "
        f"second.")
    suggestion = (
        f"state the site on the special position at occupancy {_num(occ)} if "
        f"it is one atom stated off its position, or at occupancy "
        f"{_num(occ * ratio)} if it is a split pair; or state it more than "
        f"{_num(TWIN_COORD_TOL)} (fractional) from the special position "
        f"to say it is split.")
    return message, suggestion


class DofMove(NamedTuple):
    """Where one DOF of a site goes when the site's symmetry changes.

    A coordinate DOF (``…dof.k``) is a direction in (x, y, z).  An anisotropic
    ADP DOF (``…adp.k``, :func:`~.wyckoff.adp_basis`) is a pattern in
    (U11, U22, U33, U12, U13, U23), and every sentence below reads the same
    with "pattern" for "direction".  The ADP DOF is absolute rather than a
    displacement, but both are coefficients on a basis vector, so θ on the old
    one is s·θ on the new one either way.

    ``path`` is the new DOF whose direction is parallel to the old one, with
    ``scale`` = s such that old direction = s × new, so a value θ on the old
    DOF is s·θ on the new one and a coefficient c on it is c/s; ``None`` where
    no new direction is parallel.  ``linked`` names every new DOF the old one
    shares a direction with (:func:`_linked`), each with its direction in
    (x, y, z): the parallel one, or, where the position couples coordinates,
    as (x, 2x, z) in P 6₃/mmc does, the coupled direction that moves this one
    (#1014, round 6).  A hold follows ``linked``; a tie and a value need the
    single direction ``path``.  ``direction`` is the old DOF's own, in
    (x, y, z), for the message.

    ``linked`` and ``direction`` default to ``()``, which means *not computed*,
    not an answer: the carry reads an empty ``linked`` as "the position fixes
    this direction", so a hand-built ``DofMove`` that leaves it out drops a hold
    in silence.  :func:`_dof_moves` is the only writer and always fills both.
    """

    path: str | None
    scale: float
    linked: tuple[tuple[str, tuple[int, ...]], ...] = ()
    direction: tuple[int, ...] = ()


def _expansion(basis: np.ndarray, v: np.ndarray) -> np.ndarray | None:
    """The coefficients c with ``v`` = Σₖ cₖ·basisₖ, or ``None`` outside their span."""
    if len(basis) == 0:
        return None
    b = np.asarray(basis, dtype=np.float64).T
    c = np.linalg.lstsq(b, np.asarray(v, dtype=np.float64), rcond=None)[0]
    return c if np.allclose(b @ c, v, atol=1e-9) else None


def _linked(old_basis: np.ndarray, new_basis: np.ndarray) -> set[tuple[int, int]]:
    """The (old k, new j) DOF pairs that share a direction.

    New direction j and old direction k are linked where moving along one
    moves along the other: j written in the old directions uses k (a site
    gaining symmetry, whose new directions lie in the old span), or k written
    in the new directions uses j (a site losing it).  A parallel pair is the
    one-to-one case.  On PbSO₄'s y = ¼ mirror, x and z each link to one new
    DOF and y to none: the position fixes it.  On (x, 2x, z) in P 6₃/mmc,
    the new direction [1, 2, 0] is old x + 2 × old y, so both old x and old y
    link to it: the position couples them.
    """
    pairs: set[tuple[int, int]] = set()
    for j, n in enumerate(new_basis):
        c = _expansion(old_basis, n)
        if c is not None:
            pairs.update((k, j) for k, ck in enumerate(c) if abs(ck) > 1e-9)
    for k, b in enumerate(old_basis):
        a = _expansion(new_basis, b)
        if a is not None:
            pairs.update((k, j) for j, aj in enumerate(a) if abs(aj) > 1e-9)
    return pairs


def _dof_moves(old_basis: np.ndarray, new_basis: np.ndarray, prefix: str,
               new_prefix: str | None = None, kind: str = "dof") -> dict[str, DofMove]:
    """Where each coordinate DOF of a site goes when the site's symmetry changes.

    ``phases.i.atoms.j.dof.k`` is the k-th direction the site symmetry allows,
    so a site that moves onto a special position renumbers them: PbSO₄'s O5 has
    x, y, z as DOFs 0-2 on the general position and x, z as DOFs 0-1 on the
    y = ¼ mirror, where ``dof.1`` is z (#1014, round 4).  Each old DOF's
    :class:`DofMove` names its parallel new DOF, if any, and every new DOF it
    is linked to (:func:`_linked`).  ``kind`` is ``"adp"`` for the
    anisotropic ADP patterns, which a site's symmetry renumbers the same way.
    """
    pairs = _linked(old_basis, new_basis)
    new_site = new_prefix or prefix
    moves: dict[str, DofMove] = {}
    for k, old in enumerate(old_basis):
        old = np.asarray(old, dtype=np.float64)
        target, scale = None, 1.0
        for j, new in enumerate(new_basis):
            new = np.asarray(new, dtype=np.float64)
            s = float(old @ new) / float(new @ new)
            if np.allclose(old, s * new, atol=1e-9):
                target, scale = f"{new_site}.{kind}.{j}", s
                break
        linked = tuple((f"{new_site}.{kind}.{j}", tuple(int(v) for v in new_basis[j]))
                       for j in range(len(new_basis)) if (k, j) in pairs)
        moves[f"{prefix}.{kind}.{k}"] = DofMove(target, scale, linked,
                                             tuple(int(v) for v in old_basis[k]))
    return moves


@dataclass(frozen=True)
class CoordinateSnapshot:
    """What :func:`numbering_moves` reads of a structure: its groups, labels and coordinates.

    A caller that must look at the structure *before* a write (``_write_back``,
    once per stage) takes this instead of deep-copying the whole structure,
    which cost more than the carry it served (#1014 round 6, item 4).
    ``names`` are the phases' names, which match phases across two snapshots
    (WP-1991); a snapshot without them matches its phases by position.
    """

    phases: tuple[tuple[str, object, tuple[str, ...], np.ndarray], ...]
    names: tuple[str, ...] = ()


class NumberingMoves(dict):
    """:func:`numbering_moves`' result: ``{old DOF path: DofMove}``.

    The keys are paths of the *old* structure, the diagnostics a caller
    reports name the new one's, and the two differ where an atom was renamed or
    its phase has another number (#1014 round 7, item 2).  ``sites`` maps each
    renumbered site's old path (``phases.i.atoms.O5``) to its path in the new
    structure.  ``atoms`` is :func:`atom_moves` of the same pair: every atom
    and phase whose path changes, which is what a path on an atom
    whose DOFs did not move needs (#1264).
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sites: dict[str, str] = {}
        self.atoms: dict[str, str | None] = {}

    def new_site(self, old_site: str) -> str:
        """The new structure's path of the site that was ``old_site``."""
        return (self.sites.get(old_site) or renumber_path(old_site, self.atoms)
                or old_site)

    def renumber(self, path: str) -> str | None:
        """``path`` as the new structure spells it (:func:`renumber_path`)."""
        return renumber_path(path, self.atoms)

    def in_new_numbering(self) -> NumberingMoves:
        """These DOF moves keyed by the *new* structure's paths.

        A caller that has already put its paths on the new structure
        (:func:`renumber_path`) carries them through this; the targets were
        always the new structure's.
        """
        out = NumberingMoves({
            f"{self.new_site(site)}{path[len(site):]}": m
            for path, m in self.items() for site in [site_of(path)]})
        out.sites = {new: new for new in self.sites.values()}
        return out


#: An atom's own path at the start of a dot-path: ``phases.i.atoms.O1``.
_ATOM_PATH = re.compile(rf"^(phases\.\d+\.atoms\.{SEGMENT})(?=\.|$)")

#: A phase's own path at the start of a dot-path: ``phases.i``.
_PHASE_PATH = re.compile(r"^(phases\.\d+)(?=\.|$)")

#: A rigid body's own path, and that of a torsion or a Z-matrix line in it, which
#: all count places.
_BODY_PATH = re.compile(r"^(phases\.\d+\.rigid_bodies\.\d+)(?=\.|$)")
_IN_BODY_PATH = re.compile(
    r"^(phases\.\d+\.rigid_bodies\.\d+\.(?:torsions|zmatrix)\.\d+)(?=\.|$)")

#: A site-symmetry DOF a renumbering moves: a coordinate's or an anisotropic ADP's.
_SITE_DOF = re.compile(r"\.(?:dof|adp)\.\d+$")


def site_of(path: str) -> str:
    """The site a :class:`DofMove` key belongs to: ``…atoms.O5.adp.3`` → ``…atoms.O5``."""
    return _SITE_DOF.sub("", path)


def renumber_path(path: str, atoms: dict[str, str | None]) -> str | None:
    """``path`` with its atom (``phases.i.atoms.O1``), else its phase, read through ``atoms``.

    ``atoms`` is what :func:`atom_moves` returns.  A path on an atom or phase
    it does not name, a glob, and a path on no phase pass unchanged; a path on
    an atom or a phase the new structure no longer has is ``None``.  A
    :class:`NumberingMoves` is refused, since it keys coordinate directions and
    would pass every path unchanged (#2724).  :func:`value_moves`' answer names
    each rigid body and what is in it too, and then a path on one is read through it.
    """
    if isinstance(atoms, NumberingMoves):
        raise TypeError("a NumberingMoves holds coordinate directions; use its renumber()")
    for pattern in (_ATOM_PATH, _IN_BODY_PATH, _BODY_PATH, _PHASE_PATH):
        m = pattern.match(path)
        if m is not None and m.group(1) in atoms:
            new = atoms[m.group(1)]
            return None if new is None else new + path[m.end(1):]
    return path


def _pair_off(pairs: dict[int, int], old_keys: Sequence, new_keys: Sequence, *,
              in_order: bool = False, uneven: bool = False) -> None:
    """Add to ``pairs`` (old index to new) the items left over that share a key.

    A key one leftover item on each side holds.  ``in_order`` also pairs a key
    several hold, first with first, where both sides hold it equally often, and
    with ``uneven`` however often.  ``None`` is no key.
    """
    taken = set(pairs.values())
    was: dict = {}
    now: dict = {}
    for keys, at, used in ((old_keys, was, pairs), (new_keys, now, taken)):
        for j, key in enumerate(keys):
            if j not in used and key is not None:
                at.setdefault(key, []).append(j)
    for key, js in was.items():
        here = now.get(key, [])
        if len(js) == len(here) == 1 or (in_order and (uneven or len(js) == len(here))):
            pairs.update(zip(js, here, strict=not uneven))


#: A parameter's esd in a dumped model.  A quote inside a string is escaped, so
#: no name or label reads as one.
_STDERR = re.compile(r'"stderr":(?:null|"[^"]*"|[^,}"]+)')


def contents(item, *, but: str | None = None) -> str:
    """All that ``item``, an atom, a phase or a list entry, holds, to tell it by.

    Less the field ``but``, and less every esd: a fit's own history step stores
    none and the working model does, so an atom renamed straight after a fit
    read as another atom (WP-2429).
    """
    return _STDERR.sub('"stderr":null', item.model_dump_json(
        exclude=None if but is None else {but}))


#: An atom's displacement in a dumped model, in either form.
_DISPLACEMENT = re.compile(r'"(?:biso|aniso)":(?:null|\{(?:[^{}]|\{[^{}]*\})*\})')


def _but_restraints(phase, *, but: str | None = None) -> str:
    """:func:`contents` less the restraints a phase holds."""
    return contents(phase.model_copy(update={"restraints": []}), but=but)


def _but_displacements(item, *, but: str | None = None) -> str:
    """:func:`contents` less every atom's Biso and tensor."""
    return _DISPLACEMENT.sub("", contents(item, but=but))


def _same_items(before: Sequence, after: Sequence, field: str, *,
                contents_first: bool = False, known: Mapping[int, int] | None = None,
                read: Callable[..., str] = contents) -> dict[int, int]:
    """``{old index: new index}`` of the atoms, or the phases, two lists share.

    ``field`` is what names one: an atom's ``label``, a phase's ``name``.  An
    item under the name it had is that item.  An item under a new name is one
    the list lost where it alone holds exactly what that one held, the name
    apart.  Everything held is compared exactly (:func:`contents`), so nothing here
    is a guess from where an item stands.  Contents that two of the missing or two of the
    arrived items share (an atom replaced by two copies of it) name neither.

    Phases may share a name.  Those are told apart by all they hold, then paired
    in order where both lists hold the name equally often.

    ``contents_first`` asks the contents before the name.  Then an item whose
    name another one took in the same change is still found
    (:func:`names_taken`).  ``known`` holds the pairs settled already, and ``read``
    says what an item holds.
    """
    pairs = dict(known or {})
    named = [[getattr(x, field) for x in items] for items in (before, after)]
    dumped: dict[tuple[int, int], tuple[str, str]] = {}

    def held(side: int, *, whole: bool) -> list:
        """What each leftover item holds, with its name or without."""
        items, used = ((before, pairs), (after, set(pairs.values())))[side]
        out: list = []
        for j, x in enumerate(items):
            if j in used:
                out.append(None)
                continue
            if (side, j) not in dumped:
                dumped[side, j] = (getattr(x, field), read(x, but=field))
            out.append(dumped[side, j] if whole else dumped[side, j][1])
        return out

    def left() -> bool:
        return len(pairs) < len(before) and len(pairs) < len(after)

    def by_contents() -> None:
        if left():
            _pair_off(pairs, held(0, whole=False), held(1, whole=False))

    def by_name() -> None:
        _pair_off(pairs, *named)
        if left() and any(len(set(names)) < len(names) for names in named):
            _pair_off(pairs, held(0, whole=True), held(1, whole=True),
                      in_order=True, uneven=True)
            _pair_off(pairs, *named, in_order=True)

    if contents_first:
        _pair_off(pairs, held(0, whole=True), held(1, whole=True),
                      in_order=True, uneven=True)
        by_contents()
        by_name()
    else:
        by_name()
        by_contents()
    return pairs


def _in_place(pairs: dict[int, int], n_old: int, n_new: int) -> list[tuple[int, int]]:
    """``pairs`` and, where the list kept its length, each place both sides have left over."""
    pairs = dict(pairs)
    if n_old == n_new:
        taken = set(pairs.values())
        pairs.update({j: j for j in range(n_old) if j not in pairs and j not in taken})
    return sorted(pairs.items())


def _phase_pairs(old: Structure | CoordinateSnapshot, new: Structure | CoordinateSnapshot,
                 *, placed: bool = True, through: Mapping[str, str | None] | None = None,
                 recorded: bool = False) -> list[tuple[int, int]]:
    """(old index, new index) of the phases two structures both hold.

    By name, a renamed phase by what it holds (:func:`_same_items`): removing a
    phase ahead of another renumbers every ``phases.N`` path, as removing an
    atom did (#1264, WP-1991).  A snapshot holds names alone.

    ``placed`` adds a phase the change put where another stood, the list as long
    as before.  That is a new phase or the old one changed, and nothing says
    which.  It serves what is read again at the site or the plan (a site count,
    the free set), never a constraint its caller declared (WP-2429).

    ``through`` states the answer: :func:`atom_moves` of a pair that differs
    from this one in values alone.

    ``recorded`` says both are steps of a history.  The edit that renamed a phase
    has renumbered or dropped its restraints by then, so one still unmatched is
    told by the rest of what it holds.
    """
    if through is not None:
        out = []
        for io in range(len(old.phases)):
            now = renumber_path(f"phases.{io}", through)
            if now is not None and (i := int(now.split(".")[1])) < len(new.phases):
                out.append((io, i))
        return out
    snapped = isinstance(old, CoordinateSnapshot) or isinstance(new, CoordinateSnapshot)
    if snapped:
        pairs: dict[int, int] = {}
        names = [s.names if isinstance(s, CoordinateSnapshot) else [p.name for p in s.phases]
                 for s in (old, new)]
        _pair_off(pairs, *names)
        _pair_off(pairs, *names, in_order=True)
    elif new._phases_matched is not None:
        pairs = new._phases_matched
    else:
        pairs = _same_items(old.phases, new.phases, "name")
        if recorded:
            pairs = _same_items(old.phases, new.phases, "name", known=pairs,
                                read=_but_restraints)
    return (_in_place(pairs, len(old.phases), len(new.phases)) if placed
            else sorted(pairs.items()))


def _bare(before, after) -> bool:
    """Whether either phase holds a bare cell's placeholder, which is no atom's new name."""
    return is_scaffold_phase(before) or is_scaffold_phase(after)


def _renamed(before, after) -> dict[str, str]:
    """``{old label: new label}`` of each atom phase ``after`` holds under a new label.

    An atom unchanged but for its label (:func:`_same_items`).  Where the renames
    are stated already (``Phase._atoms_renamed``), they are the whole answer.
    """
    if after._atoms_renamed is not None:
        return after._atoms_renamed
    if _bare(before, after):
        return {}
    return {was: now for jo, jn in _same_items(before.atoms, after.atoms, "label").items()
            if (was := before.atoms[jo].label) != (now := after.atoms[jn].label)}


def state_renames(old: Structure, new: Structure) -> None:
    """Write on ``new`` which phases and atoms it holds under a new name.

    For ``Refinement.edit``, before it merges a site's coinciding images: a merge
    moves the atom, and then neither its contents nor its phase's say that it
    was renamed (``Structure._phases_matched``, ``Phase._atoms_renamed``).
    """
    new._phases_matched = _same_items(old.phases, new.phases, "name")
    for io, i in _phase_pairs(old, new):
        new.phases[i]._atoms_renamed = _renamed(old.phases[io], new.phases[i])


def _matched_atoms(old: Structure | CoordinateSnapshot, io: int,
                   new: Structure | CoordinateSnapshot, i: int, *, placed: bool = True,
                   through: Mapping[str, str | None] | None = None) -> list[tuple[int, int]]:
    """(old index, new index) of the atoms phase ``io`` of ``old`` and ``i`` of ``new`` share.

    By label, a renamed atom under its new one (:func:`_renamed`, for which a
    snapshot holds too little).  ``placed`` and ``through`` are
    :func:`_phase_pairs`'.  A bare cell's placeholder stands in no atom's place.
    """
    lo, ln = ([*s.phases[k][2]] if isinstance(s, CoordinateSnapshot) else
              [a.label for a in s.phases[k].atoms] for s, k in ((old, io), (new, i)))
    if through is not None:
        at = {_atom_paths.base(i, ln, jn): jn for jn in range(len(ln))}
        return [(jo, at[now]) for jo in range(len(lo))
                if (now := renumber_path(_atom_paths.base(io, lo, jo), through)) in at]
    if lo == ln:
        return [(j, j) for j in range(len(lo))]
    if not (isinstance(old, CoordinateSnapshot) or isinstance(new, CoordinateSnapshot)):
        now = _renamed(old.phases[io], new.phases[i])
        lo = [now.get(x, x) for x in lo]
        placed = placed and not _bare(old.phases[io], new.phases[i])
    # a stored step may repeat a label, and its occurrences pair in order
    pairs: dict[int, int] = {}
    _pair_off(pairs, lo, ln, in_order=True)
    return _in_place(pairs, len(lo), len(ln)) if placed else sorted(pairs.items())


def atom_moves(old: Structure | CoordinateSnapshot, new: Structure | CoordinateSnapshot, *,
               placed: bool = True, through: Mapping[str, str | None] | None = None,
               recorded: bool = False) -> dict[str, str | None]:
    """``{old path: new path, or None}`` for each atom and phase an edit moves.

    An atom's path is its phase's number and its own label (WP-2140), so
    reordering atoms, or adding or removing another one, changes none.  The
    keys are the atoms the edit renamed or removed (``None``), matched as
    :func:`_matched_atoms` matches them, and the phases (``phases.i``) whose
    number changed or whose number another phase took (``None``), matched as
    :func:`_phase_pairs` does, whose ``placed``, ``through`` and ``recorded`` these are.
    :func:`renumber_path` reads a path through
    its atom, else its phase.  Empty when no path changes, the common case.
    """
    out: dict[str, str | None] = {}
    phase_partner = dict(_phase_pairs(old, new, placed=placed, through=through,
                                      recorded=recorded))
    labels = [[p[2] if isinstance(s, CoordinateSnapshot) else tuple(a.label for a in p.atoms)
               for p in s.phases] for s in (old, new)]
    for io, lo in enumerate(labels[0]):
        pn = phase_partner.get(io)
        if pn is None:
            if io < len(new.phases):          # another phase took its number
                out[f"phases.{io}"] = None
            continue
        if pn != io:
            out[f"phases.{io}"] = f"phases.{pn}"
        ln = labels[1][pn]
        if lo == ln and through is None:      # stated, one label can be two atoms
            continue
        partner = dict(_matched_atoms(old, io, new, pn, placed=placed, through=through))
        for jo, label in enumerate(lo):
            jn = partner.get(jo)
            if jn is None or ln[jn] != label:
                out[_atom_paths.base(io, lo, jo)] = (
                    None if jn is None else _atom_paths.base(pn, ln, jn))
    return out


def handed_over(structure: Structure) -> list[tuple]:
    """Each phase of ``structure``, with its atoms and its rigid bodies, each
    with its torsions and Z-matrix lines: the objects :func:`value_moves` looks for
    after a hook."""
    return [(p, list(p.atoms), [(b, {held: list(getattr(b, held)) for held in _IN_BODY})
                                for b in p.rigid_bodies]) for p in structure.phases]


#: The lists a rigid body holds.
_IN_BODY = ("torsions", "zmatrix")


def _same_in_body(held: str, was: Sequence, now: Sequence,
                  known: Mapping[int, int] | None = None) -> dict[int, int]:
    """``{old index: new index}`` of what two lists of a rigid body share, for the
    values they hold, by :func:`_same_items`: a torsion by its name, a Z-matrix line
    by its atom.  ``known`` is what a hook left standing, and ``None`` where none ran.

    A dummy line names no atom.  Where no hook ran it is the line in its place, and
    past a hook only the same object or the same contents say which it is.
    """
    if known is None and held == "zmatrix":
        pairs: dict[int, int] = {}
        _pair_off(pairs, *([(line.atom,) for line in lines] for lines in (was, now)),
                  in_order=True)
        return pairs
    return _same_items(was, now, "name" if held == "torsions" else "atom",
                       contents_first=known is not None, known=known)


def _body_path(i: int, b: int) -> str:
    """The path of rigid body ``b`` of phase ``i``."""
    return f"phases.{i}.rigid_bodies.{b}"


def _in_body(i: int, b: int, body) -> list[str]:
    """The path of that body, and of each torsion and Z-matrix line in it."""
    base = _body_path(i, b)
    return [base, *(f"{base}.{held}.{k}" for held in _IN_BODY
                    for k in range(len(getattr(body, held))))]


def body_moves(old: Structure, new: Structure,
               through: Mapping[str, str | None] | None = None) -> dict[str, str | None]:
    """``{path in old: path in new, or None}`` of each rigid body, and of each
    torsion and Z-matrix line in it, for the values they hold.

    ``through`` is :func:`value_moves`' answer for the hooks between the two.
    Where no hook ran, each is the one of its name.
    """
    if through is not None:
        return {path: now for path, now in through.items() if _BODY_PATH.match(path)}
    partners = {was: now for now, was in body_partners(old, new).items()}
    out: dict[str, str | None] = {}
    for io, phase in enumerate(old.phases):
        for bo, body in enumerate(phase.rigid_bodies):
            out.update(dict.fromkeys(_in_body(io, bo, body)))
            if (at := partners.get((io, bo))) is None:
                continue
            a, b = _body_path(io, bo), _body_path(*at)
            out[a] = b
            for held in _IN_BODY:
                out.update({f"{a}.{held}.{k}": f"{b}.{held}.{m}" for k, m in _same_in_body(
                    held, getattr(body, held),
                    getattr(new.phases[at[0]].rigid_bodies[at[1]], held)).items()})
    return out


def value_moves(old: Structure, new: Structure, handed: Sequence[tuple]
                ) -> tuple[dict[str, str | None], dict[str, str | None]]:
    """Where a series' ``prepare`` hook left each atom, phase and rigid body, and
    each torsion and Z-matrix line in one, for the values they hold.

    ``old`` is a copy taken before the hook, and ``handed`` the objects the hook
    was given in ``old``'s order (:func:`handed_over`).  Returns ``{path in old:
    path in new}`` and the reverse, every one of them a key, ``None`` where the
    other side has it not.

    A value belongs to the atom and never to its label, so this asks in another
    order than :func:`atom_moves`: the same object first, since a hook edits what
    it is given, then the contents, then the label (:func:`_same_items`).  Never
    the place: an atom the hook put where another stood took that one's values
    (WP-2429).
    """
    def standing(objects: Sequence, after: Sequence) -> dict[int, int]:
        at = {id(x): j for j, x in enumerate(after)}
        return {j: at[id(x)] for j, x in enumerate(objects) if id(x) in at}

    def shared(before: Sequence, objects: Sequence, after: Sequence, field: str
               ) -> dict[int, int]:
        return _same_items(before, after, field, contents_first=True,
                           known=standing(objects, after))

    def all_of(structure: Structure) -> dict[str, str | None]:
        return {path: None for i, p in enumerate(structure.phases)
                for path in (f"phases.{i}", *_atom_paths.bases(i, p.atoms), *(
                    path for b, body in enumerate(p.rigid_bodies)
                    for path in _in_body(i, b, body)))}

    there, back = all_of(old), all_of(new)
    for io, i in shared(old.phases, [x[0] for x in handed], new.phases, "name").items():
        before, after = old.phases[io].atoms, new.phases[i].atoms
        _, atoms, bodies = handed[io]
        same = [(f"phases.{io}", f"phases.{i}")] + [
            (_atom_paths.base(io, before, jo), _atom_paths.base(i, after, jn))
            for jo, jn in shared(before, atoms, after, "label").items()]
        was, now = old.phases[io].rigid_bodies, new.phases[i].rigid_bodies
        for bo, b in shared(was, [x[0] for x in bodies], now, "name").items():
            x, y = _body_path(io, bo), _body_path(i, b)
            same += [(x, y)] + [
                (f"{x}.{held}.{k}", f"{y}.{held}.{m}") for held in _IN_BODY
                for k, m in _same_in_body(
                    held, getattr(was[bo], held), getattr(now[b], held),
                    standing(bodies[bo][1][held], getattr(now[b], held))).items()]
        there.update(same)
        back.update((b, a) for a, b in same)
    return there, back


#: Why :func:`item_moves` cannot place an item, each with what to do instead.
REPLACED = ("it removes or changes a list entry and adds another in one go",
            "Make one change per edit")
ALIKE = ("it removes one of several list entries that hold the same values",
         "Give each of them its own value, or an extra component its own label, "
         "in an edit before this one")


def item_moves(old_keys: Sequence, new_keys: Sequence, path: Callable[[int], str], *,
               unsure: dict[str, tuple[str, str]] | None = None
               ) -> dict[str, str | None]:
    """``{old path: new path, or None}`` for each item of a list whose path changes.

    For the lists whose items carry no label (:func:`entry_moves`): a dot-path
    names such an item by its place, so an item inserted, removed
    or reordered ahead of another renumbers it (#1264).  ``old_keys`` and
    ``new_keys`` say which item is which, one hashable key per item, matched
    as :func:`matched_labels` matches labels.  ``path``
    gives the path of the item at an index, and an item keeping its index is
    left out.  An item with no partner is gone, and maps to ``None``.

    Items of one key are alike, so a list of the same length whose items kept
    their places but for the ones changed in place is matched by place, and a
    key held a different number of times pairs its items in order.  An item
    added beside its double then takes nothing from it.

    ``unsure``, when given, gains the old path of each item the keys cannot
    place, with why: :data:`REPLACED` for one with no partner in a list that
    also gained an item with none, which the edit removed or changed into one
    of the new items, and :data:`ALIKE` for each item of a key the edit left
    fewer of, since nothing says which of them went.
    """
    lo, ln = list(old_keys), list(new_keys)
    if lo == ln:
        return {}
    apart = [(a, b) for a, b in zip(lo, ln, strict=False) if a != b]
    if len(lo) == len(ln) and {a for a, _ in apart}.isdisjoint(b for _, b in apart):
        return {}                             # changed where they stand
    partner = dict(matched_labels(lo, ln))
    taken = set(partner.values())
    alike: set[int] = set()
    for key in dict.fromkeys(lo):
        was = [j for j, x in enumerate(lo) if x == key and j not in partner]
        now = [j for j, x in enumerate(ln) if x == key and j not in taken]
        partner.update(zip(was, now, strict=False))
        taken.update(now[:len(was)])
        if now and len(now) < len(was):
            alike.update(was)
    gained = len(taken) < len(ln)
    out: dict[str, str | None] = {}
    for jo in range(len(lo)):
        jn = partner.get(jo)
        if unsure is not None and (jo in alike or (jn is None and gained)):
            unsure[path(jo)] = ALIKE if jo in alike else REPLACED
        if jn != jo:
            out[path(jo)] = None if jn is None else path(jn)
    return out


class EntryMoves(dict):
    """:func:`entry_moves`' result: ``{old path: new path, or None}``.

    ``unsure`` holds the old path of each entry the edit does not say the fate
    of, with why (:func:`item_moves`).  A constraint on one
    cannot be carried or dropped safely, since the entry may still be there
    under a new number, so ``Refinement.edit`` refuses it (:meth:`refuse`).
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.unsure: dict[str, tuple[str, str]] = {}

    def is_unsure(self, path: str) -> bool:
        """Whether ``path`` is on an entry in ``unsure``."""
        return any(path == k or path.startswith(k + ".") for k in self.unsure)

    def refuse(self, paths: Iterable[str], release: str) -> None:
        """Raise ``ValueError`` where one of ``paths``, in the new structure's
        phase numbering, is on an entry in ``unsure``.  ``release`` says how to
        take the constraint off, the other way out."""
        named = {p: why for p in paths for k, why in self.unsure.items()
                 if p == k or p.startswith(k + ".")}
        if named:
            what, instead = next(iter(named.values()))
            raise ValueError(
                f"{what}, so it cannot say whether {', '.join(sorted(named))} still "
                f"names the entry it was declared on.  {instead}, or {release} first")


class InstrumentLists(NamedTuple):
    """What tells the entries of an instrument's unlabelled lists, at one moment.

    The objects are the instrument's own, so a list changed in place, by a caller
    or a series' ``prepare`` hook, is compared with what it held before
    (:func:`instrument_moves`).
    """

    #: the background's kind
    background: str
    #: what tells each of its terms: a placed point's 2θ, the knots a P-spline's
    #: cubic stands on, or a Chebyshev term's order
    terms: tuple
    components: tuple
    #: each peak equation's target
    targets: tuple[str, ...]
    #: the emission lines.  A neutron source builds its own afresh at each access,
    #: at λ/n of the present λ, so its stored harmonics stand for them
    lines: tuple
    #: whether a P-spline has its air term
    air: bool = False


def instrument_lists(instrument) -> InstrumentLists:
    """``instrument``'s :class:`InstrumentLists` now."""
    bkg = instrument.background
    terms: tuple = ()
    if bkg.kind == "manual":
        terms = tuple(bkg.two_theta)
    elif bkg.kind == "pspline":
        # the five knots under each cubic of the clamped basis
        # (background.models.bspline_design_matrix)
        b = bkg.breakpoints
        knots = (*[b[0]] * 3, *b, *[b[-1]] * 3)
        terms = tuple(knots[k:k + 5] for k in range(len(knots) - 4))
    else:
        terms = tuple(range(len(getattr(bkg, "chebyshev", bkg).coefficients)))
    source = instrument.source
    lines = (source.lines if "lines" in type(source).model_fields
             else (source, *getattr(source, "harmonics", ())))
    return InstrumentLists(
        bkg.kind, terms, tuple(instrument.extra_components),
        tuple(eq.target for eq in instrument.peak_equations),
        tuple(lines),
        getattr(bkg, "air_scatter", None) is not None)


def instrument_moves(was: InstrumentLists, now: InstrumentLists, *,
                     refitted: bool = False, replaced: bool = False) -> EntryMoves:
    """:func:`entry_moves` for the instrument's own lists.

    A component and an emission line are the same object first, since a hook or a
    caller edits what it holds, and then the same content.

    ``refitted`` says the change is one recorded step that moved values too, as a fit
    after a component was appended in place does.  An entry whose content is then
    nowhere keeps its number, where the entry there is as unknown.

    ``replaced`` says that a new component or line of other content replaces the one
    it stands for, as in a hook handed the objects themselves, so no value goes to it.
    """
    out = EntryMoves()

    def carry(old_keys, new_keys, path: str, unsure=out.unsure) -> None:
        out.update(item_moves(old_keys, new_keys, path.format, unsure=unsure))

    def told(before, after, path: str, first: tuple[str, ...] = ()) -> None:
        at = {id(x): j for j, x in enumerate(before)}
        same = [at.get(id(x)) for x in after]
        lo = [j if j in same else contents(x) for j, x in enumerate(before)]
        ln = [contents(x) if j is None else j for j, x in zip(same, after, strict=True)]
        if refitted:
            unknown = [j for j, (a, b) in enumerate(zip(lo, ln, strict=False))
                       if a not in ln and b not in lo]
            for j in unknown:
                lo[j] = ln[j] = ("where it stood", j)
        lo, ln = [*first, *lo], [*first, *ln]
        carry(lo, ln, path)
        if replaced:
            out.update({path.format(j): None for j, k in enumerate(lo) if k not in ln})

    if was.background != now.background:
        # every term went, whatever number the new ones start at (WP-2439)
        out["instrument.background"] = None
    elif was.background == "manual":
        carry(was.terms, now.terms, "instrument.background.h{}")
    else:
        # a cubic on other knots is another term, so none is unsure
        carry(was.terms, now.terms, "instrument.background.c{}", None)
        if was.air and not now.air:
            out["instrument.background.air"] = None
    told(was.components, now.components, "instrument.extra_components.{}")
    carry(was.targets, now.targets, "instrument.peak_equations.{}")
    if was.lines and now.lines:
        told(was.lines[1:], now.lines[1:], "instrument.source.lines.{}", ("the primary",))
    return out


def _phase_entry_moves(before: Phase, after: Phase, io: int, i: int,
                       through: Mapping[str, str | None] | None = None) -> EntryMoves:
    """:func:`entry_moves` for the lists phase ``before``, number ``io``, held and
    ``after``, number ``i``, holds."""
    out = EntryMoves()

    def carry(old_keys, new_keys, path: str) -> None:
        out.update(item_moves(old_keys, new_keys, path.format, unsure=out.unsure))

    def targets(equations) -> list[str]:
        return [eq.target for eq in equations]

    def modes(phase) -> list[tuple]:
        held = phase.distortion_modes
        return [] if held is None else [
            (m.irrep, m.k, m.isotropy_group, m.index, m.site) for m in held.modes]

    def partners(was, now, at: str) -> dict[int, int]:
        """``{old index: new index}`` of the items of the list at ``at``, a path in the
        old structure: as ``through`` says, else by :func:`_same_items`."""
        if through is None:
            return _same_items(was, now, "name")
        return {j: int(new.rsplit(".", 1)[1]) for j in range(len(was))
                if (new := through.get(f"{at}.{j}")) is not None}

    def named(was, now, at: str, path: str, what: str, where: str) -> None:
        """Each path of the list at ``at`` that moves, in ``out``.  An item the edit
        took out while it brought another is in ``unsure``, whatever ``through``
        says, as an atom is (:func:`unplaced_items`): nothing says it is that one."""
        pairs, by_name = partners(was, now, at), _same_items(was, now, "name")
        arrived = [x.name for j, x in enumerate(now) if j not in by_name.values()]
        for j, x in enumerate(was):
            if j not in by_name and arrived:
                out.unsure[f"{path}.{j}"] = (
                    _may_hold(what, x.name, where, arrived),
                    f"Rename or remove {x.name!r} in an edit of its own")
            if (k := pairs.get(j)) != j:
                out[f"{path}.{j}"] = None if k is None else f"{path}.{k}"

    carry(targets(before.peak_equations), targets(after.peak_equations),
          f"phases.{i}.peak_equations.{{}}")
    # what is inside a body before the body itself, since the first key a path is
    # under is the one read (:func:`renumber_entry`)
    was, now, bodies = before.rigid_bodies, after.rigid_bodies, f"phases.{io}.rigid_bodies"
    for bo, bn in partners(was, now, bodies).items():
        base = _body_path(i, bo)
        had = set(out)
        named(was[bo].torsions, now[bn].torsions, f"{bodies}.{bo}.torsions",
              f"{base}.torsions", "torsion",
              f"rigid body {now[bn].name!r} of phase {after.name!r}")
        carry([row.atom for row in was[bo].zmatrix], [row.atom for row in now[bn].zmatrix],
              f"{base}.zmatrix.{{}}")
        for path in out.keys() - had:
            if out[path] is not None:
                out[path] = _body_path(i, bn) + out[path][len(base):]
    named(was, now, bodies, f"phases.{i}.rigid_bodies", "rigid body", f"phase {after.name!r}")
    carry(modes(before), modes(after), f"phases.{i}.distortion_modes.modes.{{}}")
    return out


def entry_moves(old_structure: Structure, new_structure: Structure,
                old_instrument, new_instrument, *,
                handed: InstrumentLists | None = None,
                through: Mapping[str, str | None] | None = None) -> EntryMoves:
    """``{old path: new path, or None}`` for each unlabelled list entry an edit renumbers.

    An atom has a label and a phase a name (:func:`atom_moves`).  These lists
    name their entries by place alone, so a hold on ``instrument.background.h3``
    held another point once a point was added below it (WP-2382's code
    review).  An entry is told by what the edit cannot have changed:

    - a manual background's point by its 2θ, exactly, since the heights are
      what a fit moves;
    - a P-spline's coefficient by the five knots its cubic stands on, and a
      Chebyshev coefficient by its order, which is its number;
    - a peak equation, the instrument's or a phase's, by its target, since
      each list holds one equation per target;
    - a rigid body and a torsion in it by name, one under a new name by all it
      holds, as an atom and a phase are (:func:`_same_items`); a line of its
      Z-matrix by its atom, and a distortion mode by the keys that say which
      mode it is;
    - an extra component by its whole content, since it has no field a fit
      leaves alone (its ``label`` is a free tag, not a name), and an entry
      the edit did not touch comes back as it was served;
    - an emission line by its content too, except line 0: its place is its
      role, the primary every other line's weight is relative to, so
      ``lines.0`` after an edit is the primary whatever its wavelength.

    The same count with one entry changed is that entry changed in place, but
    for a body or a torsion, whose name says that another stands there.  A
    background of another kind has none of the old one's terms (WP-2439).

    ``handed`` is the old instrument's lists as a series' ``prepare`` hook was
    given them, which hold the very objects it edits.  ``through`` is
    :func:`value_moves`' answer for that hook.  A tie the series was told follows its
    phase, its body and what is in the body by it, as it follows its atom.

    The keys are paths in the *new* structure's phase numbering
    (``phases.i.peak_equations.j``), and the paths of a manual point are the
    height's own (``instrument.background.h3``): read a path through
    :func:`renumber_entry` after :meth:`NumberingMoves.renumber`.
    """
    out = EntryMoves()
    if new_structure is not old_structure:
        for io, i in _phase_pairs(old_structure, new_structure, through=through):
            moved = _phase_entry_moves(old_structure.phases[io], new_structure.phases[i],
                                       io, i, through)
            out.update(moved)
            out.unsure.update(moved.unsure)
    if new_instrument is old_instrument:
        return out
    instrument = instrument_moves(handed or instrument_lists(old_instrument),
                                  instrument_lists(new_instrument))
    out.update(instrument)
    out.unsure.update(instrument.unsure)
    return out


def renumber_entry(path: str, moves: dict[str, str | None]) -> str | None:
    """``path`` read through :func:`entry_moves`' ``moves``; ``None`` where its entry is gone.

    A key is a whole path (a manual point's height) or the prefix of the
    entry's paths (``instrument.extra_components.1`` of ``….1.area``, and
    ``instrument.background`` where its kind changed).  A path
    under no key, a glob among them, passes unchanged.  So does a glob over the
    background that names no term's number (``instrument.background.*``): it means
    whatever background there is, and a recorded stage is picked with it.
    """
    for key, new in moves.items():
        if path == key or path.startswith(key + "."):
            rest = path[len(key):]
            if (key == "instrument.background" and re.search(r"[*?[]", rest)
                    and not re.search(r"\d", rest)):
                return path
            return None if new is None else new + rest
    return path


class HookedEntries(NamedTuple):
    """What a series' hooks did to the entries of one pattern's lists (WP-2439).

    ``named`` is :func:`entry_moves`' for what names an entry, a tie or a
    restraint, and ``told`` the same past the hook's own objects (its ``through``),
    for a tie the series was told.  ``there`` and ``back`` are for the values the instrument's entries
    hold: each a list of maps to read a path through in turn, from the declared
    instrument to the pattern's and the reverse (:func:`instrument_moves`).
    """

    named: EntryMoves | None = None
    there: tuple[EntryMoves, ...] = ()
    back: tuple[EntryMoves, ...] = ()
    told: EntryMoves | None = None

    def then(self, was: InstrumentLists, now: InstrumentLists, *,
             replaced: bool = False) -> HookedEntries:
        """These, and after them the change from ``was`` to ``now``."""
        there, back = (instrument_moves(a, b, replaced=replaced)
                       for a, b in ((was, now), (now, was)))
        return self._replace(there=(*self.there, there), back=(back, *self.back))


def through_entries(path: str | None, moves: Iterable[Mapping[str, str | None]]) -> str | None:
    """``path`` read through each of ``moves`` in turn (:func:`renumber_entry`)."""
    for m in moves:
        if path is None:
            return None
        path = renumber_entry(path, m)
    return path


class CarriedRestraints(NamedTuple):
    """What :func:`carry_restraints` answers."""

    structure: Structure
    #: each restraint dropped because ``structure`` lacks an atom it named
    dropped: list[str]
    #: each restraint that followed an atom the edit renamed or a phase it
    #: renumbered, with what it is on now
    followed: list[str]


def carry_restraints(old: Structure, new: Structure,
                     entries: EntryMoves | None = None) -> CarriedRestraints:
    """``new`` with the restraints it carried from ``old`` on the atoms they named.

    A restraint names its atoms by label (WP-2140), so a reorder, an insertion
    and a removal leave every other one where it was, and nothing here
    renumbers one.  Two edits still touch a restraint ``old`` held and ``new``
    holds unchanged.  An atom **renamed** and otherwise unchanged
    (:func:`_renamed`) takes its restraints with it, and each is named in
    ``followed``.  A restraint on an atom ``new`` **lacks** is dropped, and named
    in ``dropped``.  Where the missing atom may be one of the atoms the edit
    brought (:func:`unplaced_items`), it raises ``ValueError``, whatever the
    restraint's kind.  Any other restraint is the caller's own and is left
    as written, for the caller's validation.

    A :class:`~rietx.schemas.structure.ValueRestraint` holds a dot-path, which
    numbers its phase, so it is read onto ``new`` as a tie is (#1264), and
    follows a renamed atom; one whose path changed is named in ``followed``
    too, and so is a structure-level row.  Which structure its path names is decided by its
    place in the list.  One **equal to the restraint the old partner phase held
    at the same place** was carried over, so its path is ``old``'s and is
    read onto ``new``.  One appended after the old list's length was written
    for ``new``, and so was one whose path is the same in both: each is left
    as written.  Any other changed in the same edit that renamed or removed its
    atom or renumbered its phase, and could mean either, so it raises
    ``ValueError``.

    ``entries`` is :func:`entry_moves`' of the same edit.  A path on a list
    entry it renumbers is read through it by the same rules, and one on an
    entry it cannot tell raises ``ValueError``.  A list whose paths the caller
    already renumbered is left as written (:func:`_renumbered_by_hand`).

    A distortion-mode record (one ``base`` row and one ``vectors`` row per
    atom, in order, WP-1419) carried unchanged is permuted with its atoms where
    the atoms were only reordered; any other change to the atom list leaves it
    to the phase's own check, which refuses a count that differs.  Rigid bodies
    name atoms by label and need nothing.

    ``structure`` is ``new`` itself when nothing moved, and ``new`` is never
    mutated.
    """
    atoms, unplaced = atom_moves(old, new, placed=False), unplaced_items(old, new)
    entries = EntryMoves() if entries is None else entries
    dropped: list[str] = []
    followed: list[str] = []
    phases = list(new.phases)
    changed = False

    def gone(was: str, path: str | None) -> bool:
        """Whether ``was``, a path in ``old`` that reads as ``path`` in ``new``, names nothing there."""
        if path is None:
            return True
        m = _PHASE_PATH.match(path)
        if m is not None and int(m.group(1).split(".")[1]) >= len(phases):
            return True
        return (_atom_paths.split(path) is not None
                and _atom_paths.locate(path, phases) is None
                and not _names_no_atom(was, old.phases))

    pairs = {pn: io for io, pn in _phase_pairs(old, new, placed=False)}
    came = [io for io in range(len(old.phases)) if io not in pairs.values()]
    for pn, after in enumerate(new.phases):
        if pn not in pairs:
            restraints = [_arrived_value(r, pn, old, came, unplaced, atoms, entries, gone,
                                         after, dropped, followed) for r in after.restraints]
            if restraints != list(after.restraints):
                phases[pn] = after.model_copy(update={
                    "restraints": [r for r in restraints if r is not None]})
                changed = True
            continue
        io = pairs[pn]
        before = old.phases[io]
        restraints = []
        read = _path_reader(atoms, entries, before.restraints, after.restraints)
        # the labels ``after`` no longer holds, each with what it became
        lost = ({} if not after.restraints else
                {a.label: atoms.get(_atom_paths.base(io, before.atoms, j))
                 for j, a in enumerate(before.atoms)
                 if _atom_paths.place(a.label, after.atoms) is None})
        for k, r in enumerate(after.restraints):
            if isinstance(r, ValueRestraint):
                prior = before.restraints[k] if k < len(before.restraints) else None
                was = r.path
                if r == prior:
                    refuse_unplaced(unplaced, [r.path], f"the value restraint on {r.path}")
                    entries.refuse([renumber_path(r.path, atoms) or ""],
                                   "take the restraint off")
                r = _carried_value(r, k, prior, old, after.name, read, gone, dropped)
                if r is not None and r.path != was:
                    followed.append(f"the value restraint on {was} is now on {r.path}")
                if r is not None:
                    restraints.append(r)
                continue
            named = [label for _, label in restraint_atoms(r)]
            if lost.keys() & named and r in before.restraints:
                said = (f"the {_RESTRAINT_KIND[type(r).__name__]} restraint "
                        f"{'–'.join(named)} of phase {after.name!r}")
                refuse_unplaced(unplaced, (_atom_paths.under(f"phases.{io}", [x], 0)
                                           for x in named), said)
                if any(x in lost and lost[x] is None for x in named):
                    dropped.append(said)
                    continue
                now = restraint_on(r, {was: _atom_paths.split(new_path).atom
                                       for was, new_path in lost.items() if new_path})
                followed.append(f"{said} is now on "
                                f"{'–'.join(x for _, x in restraint_atoms(now))}")
                r = now
            restraints.append(r)
        update: dict = {}
        if restraints != list(after.restraints):
            update["restraints"] = restraints
        modes = after.distortion_modes
        if (modes is not None and before.distortion_modes is not None
                and contents(modes) == contents(before.distortion_modes)):
            n_new = len(after.atoms)
            order = [_atom_paths.locate(renumber_path(base, atoms) or "", new.phases)
                     for base in _atom_paths.bases(io, before.atoms)]
            order = [None if at is None else at[1] for at in order]
            if (None not in order and order != list(range(n_new))
                    and sorted(order) == list(range(n_new))):
                src = {jn: jo for jo, jn in enumerate(order)}
                update["distortion_modes"] = modes.model_copy(update={
                    "base": [modes.base[src[j]] for j in range(n_new)],
                    "modes": [m.model_copy(update={
                        "vectors": [m.vectors[src[j]] for j in range(n_new)]})
                        for m in modes.modes]})
        if update:
            # unvalidated, as merge_site_twins writes: the caller checks the
            # whole structure once (``Structure._check_atom_references``)
            phases[pn] = after.model_copy(update=update)
            changed = True
    linear, moved_linear = _carry_structure_restraints(old, new, atoms, entries, unplaced,
                                                       gone, dropped, followed)
    if changed or moved_linear:
        new = new.model_copy(update={"phases": phases, "restraints": linear})
    return CarriedRestraints(new, dropped, followed)


def _arrived_value(r, pn: int, old: Structure, came: Sequence[int], unplaced, atoms,
                   entries: EntryMoves, gone, after: Phase, dropped: list[str],
                   followed: list[str]):
    """Restraint ``r`` of phase ``pn``, which the edit brought, on what it names.

    A value restraint one of the missing phases (``came``, by number) held is
    that one's, copied, so its path is in the old numbering.  One on the phase
    that held it names the phase it is in now.  Any other restraint was written
    for the new structure.
    """
    io = next((k for k in came if r in old.phases[k].restraints), None)
    if io is None or not isinstance(r, ValueRestraint):
        return r
    own = (m := _PHASE_PATH.match(r.path)) is not None and m.group(1) == f"phases.{io}"
    if own:
        atoms = {**atoms, f"phases.{io}": f"phases.{pn}"}
        entries = _phase_entry_moves(old.phases[io], after, io, pn)
    else:
        refuse_unplaced(unplaced, [r.path], f"the value restraint on {r.path}")
    entries.refuse([renumber_path(r.path, atoms) or ""], "take the restraint off")
    read = _path_reader(atoms, entries, old.phases[io].restraints, after.restraints)
    # an atom its own phase lacks now is refused by name, since nothing says it went
    now = _carried_value(r, 0, r, old, after.name, read,
                         (lambda was, path: path is None) if own else gone, dropped)
    if now is not None and now.path != r.path:
        followed.append(f"the value restraint on {r.path} is now on {now.path}")
    return now


def unplaced_items(old: Structure, new: Structure) -> dict[str, tuple[str, str] | None]:
    """``{path in old: (its name, what the edit did)}`` of what ``new`` may hold unseen.

    An atom whose label is gone, or a phase whose name is, where no arrival is
    that one renamed (:func:`_same_items`) and the edit brought at least one that
    is no other's rename.  So it was removed, or renamed and changed as well, and
    nothing says which.  Any
    reference to it, whatever its kind, refuses the edit (:func:`refuse_unplaced`):
    dropping it could lose a constraint its caller still wants, and following
    its place in the list put it on another atom or phase (WP-2140, WP-2429).

    ``None`` is a phase the edit removed bringing in none, or one a bare cell took
    the place of, or the reverse (:func:`~rietx.schemas.structure.is_scaffold_phase`):
    a cell is no model's new name.  What named such a phase is dropped.
    """
    out: dict[str, tuple[str, str] | None] = {}
    pairs = dict(_phase_pairs(old, new, placed=False))
    came = [p for i, p in enumerate(new.phases) if i not in pairs.values()]
    models = [p.name for p in came if not is_scaffold_phase(p)]
    for io, phase in enumerate(old.phases):
        if io not in pairs:
            out[f"phases.{io}"] = None if not models or is_scaffold_phase(phase) else (
                phase.name, _may_hold("phase", phase.name, "the model", models))
    for io, pn in pairs.items():
        before, after = old.phases[io].atoms, new.phases[pn].atoms
        lo, ln = [a.label for a in before], [a.label for a in after]
        if set(lo) <= set(ln) or _bare(old.phases[io], new.phases[pn]):
            continue
        now = _renamed(old.phases[io], new.phases[pn])
        arrived = set(ln) - set(lo) - set(now.values())
        if arrived:
            out.update({_atom_paths.base(io, before, j): (
                x, _may_hold("atom", x, f"phase {new.phases[pn].name!r}", arrived))
                for j, x in enumerate(lo) if x not in ln and x not in now})
    return out


def _may_hold(what: str, name: str, where: str, arrived: Iterable[str]) -> str:
    """What an edit did that leaves open whether ``name`` is still there."""
    a_what = "an atom" if what == "atom" else f"a {what}"
    return (f"this change takes {name!r} out of {where} and brings in {_listed(arrived)}, "
            f"and nothing says which of them, if any, is {name!r}: {a_what} "
            f"counts as renamed where it alone holds exactly what {name!r} holds in "
            f"the working structure")


def refuse_unplaced(unplaced: Mapping[str, tuple[str, str] | None], paths: Iterable[str],
                    said: str) -> None:
    """Raise ``ValueError`` where a reference carried from the old structure names an
    atom or a phase in ``unplaced`` (:func:`unplaced_items`), with what to do instead.

    ``said`` is the reference in words, such as "the bond restraint S2–O5".
    """
    for path in paths:
        for pattern, what in ((_ATOM_PATH, "atom"), (_PHASE_PATH, "phase")):
            m = pattern.match(path)
            if m is not None and (found := unplaced.get(m.group(1))) is not None:
                name, did = found
                raise ValueError(
                    f"{did}. {said[0].upper()}{said[1:]} names {name!r}. "
                    f"Make one change per edit, on a copy of the working structure: rename or "
                    f"remove that {what} first, then make the rest of the change. Or take the "
                    f"reference off first, and declare it again after the change")


def names_taken(old: Structure, new: Structure) -> dict[str, str]:
    """``{path in old: what happened}`` of each atom, phase, rigid body or torsion
    whose name another one took.

    What the name was on is in ``new`` unchanged under another name
    (:func:`_same_items`, contents first), and the name is on something else.
    A reference stays with the name (Yue, 2026-11-09), so it is on another atom
    or phase than before, which ``Refinement.edit`` says.
    """
    out: dict[str, str] = {}

    def taken(before, after, field: str, what: str, path: Callable[[int], str]) -> None:
        kept = _same_items(before, after, field)
        for jo, jn in _same_items(before, after, field, contents_first=True).items():
            was, now = getattr(before[jo], field), getattr(after[jn], field)
            if was != now and kept.get(jo, jn) != jn:
                out[path(jo)] = f"{what} {was!r}, and what was {was!r} is now {now!r}"

    taken(old.phases, new.phases, "name", "phase", "phases.{}".format)
    for io, i in _phase_pairs(old, new, placed=False):
        before = old.phases[io].atoms
        taken(before, new.phases[i].atoms, "label", "atom",
              lambda j, io=io, before=before: _atom_paths.base(io, before, j))
        was, now = old.phases[io].rigid_bodies, new.phases[i].rigid_bodies
        taken(was, now, "name", "rigid body", lambda b, io=io: _body_path(io, b))
        for bo, b in _same_items(was, now, "name").items():
            taken(was[bo].torsions, now[b].torsions, "name", "torsion",
                  lambda t, io=io, bo=bo: _body_path(io, bo, t))
    return out


def references(structure: Structure, ties: Mapping[str, TieSpec]
               ) -> Iterable[tuple[str, object, list[str]]]:
    """``(in words, the restraint or None, the paths it names)`` for each restraint of
    ``structure`` and each of ``ties``.  A bond's atoms are given by their paths."""
    for path, spec in ties.items():
        yield f"the tie {path} = {spec.describe()}", None, [path, *spec.sources]
    for i, phase in enumerate(structure.phases):
        for r in phase.restraints:
            if isinstance(r, ValueRestraint):
                yield f"the value restraint on {r.path}", r, [r.path]
                continue
            named = [label for _, label in restraint_atoms(r)]
            yield (f"the {_RESTRAINT_KIND[type(r).__name__]} restraint {'–'.join(named)} "
                   f"of phase {phase.name!r}", r,
                   [_atom_paths.under(f"phases.{i}", [x], 0) for x in named])
    for k, r in enumerate(structure.restraints):
        yield (f"the {r._kind} restraint {k}" + (f" ({r.label})" if r.label else ""), r,
               list(dict.fromkeys(r._named_paths())))


def _listed(labels: Iterable[str]) -> str:
    return ", ".join(repr(x) for x in sorted(labels))


def _names_no_atom(path: str, phases) -> bool:
    """Whether ``path`` names an atom its phase in ``phases``, the old structure, lacks.

    The list was changed in place, so this edit did not take the atom out.  Such
    a restraint is kept, for the check that refuses it by name, as it does a
    bond's.  Its phase's number is still read into the new structure, so it never
    lands on an atom of the same label in another phase.
    """
    at = _atom_paths.split(path)
    return (at is not None and at.phase < len(phases)
            and _atom_paths.place(at.atom, phases[at.phase].atoms) is None)


def _path_reader(atoms: dict[str, str | None], entries: EntryMoves, was: Sequence,
                 now: Sequence) -> Callable[[str], str | None]:
    """How a path the restraints ``was`` held reads in the new structure, ``now``
    being the list that replaces them: through its atom or phase, then its list
    entry, unless ``now`` already reads the entries so (:func:`_renumbered_by_hand`)."""
    if not entries or _renumbered_by_hand(entries, was, now):
        return lambda path: renumber_path(path, atoms)

    def read(path: str) -> str | None:
        path = renumber_path(path, atoms)
        return None if path is None else renumber_entry(path, entries)

    return read


def restraint_paths(r) -> list[str]:
    """The parameter paths restraint ``r`` names; none for one on atoms alone."""
    if isinstance(r, ValueRestraint):
        return [r.path]
    named = getattr(r, "_named_paths", None)      # a relation between parameters
    return named() if named else []


def _read_paths(r, read: Callable[[str], str | None]):
    """``r`` with each path read through ``read``, or ``None`` where one is gone."""
    now = {p: read(p) for p in restraint_paths(r)}
    if None in now.values():
        return None
    if all(p == q for p, q in now.items()):
        return r
    return (r.model_copy(update={"path": now[r.path]}) if isinstance(r, ValueRestraint)
            else r._renamed(now.get))


def _renumbered_by_hand(entries: EntryMoves, was: Sequence, now: Sequence) -> bool:
    """Whether ``now`` starts with the restraints ``was`` as ``entries`` renumbers them.

    A caller who deletes an extra component and corrects the restraints on the
    later ones in the same edit has already done what an edit does.  Its list is
    then ``was`` without the restraints on what went, each other one renumbered.
    A list that still starts with ``was`` was carried as it stood.
    """
    done = [r for r in (_read_paths(r, lambda p: renumber_entry(p, entries)) for r in was)
            if r is not None]
    return bool(done) and list(now[:len(done)]) == done and list(now[:len(was)]) != list(was)


def _carried_value(r, k: int, prior, old: Structure, phase: str, read, gone,
                   dropped: list[str]):
    """Value restraint ``k`` read as :func:`carry_restraints` says, or ``None``
    where it was carried and its atom is gone, which ``dropped`` then names."""
    path = read(r.path)
    moved = (None if gone(r.path, path) else
             r if path == r.path else r.model_copy(update={"path": path}))
    if prior is not None and r == prior:
        if moved is None:
            at = _atom_paths.locate(r.path, old.phases)
            named = "" if at is None else f" ({old.phases[at[0]].atoms[at[1]].label})"
            dropped.append(f"the value restraint on {r.path}{named} of phase {phase!r}")
        return moved
    if prior is None or moved == r:
        return r            # appended, or one path in both structures
    # changed in the same edit that moved its path: both readings are a
    # restraint the caller could mean (WP-2121)
    raise ValueError(
        f"restraint {k} of phase {phase!r} differs from the one the "
        f"phase held at that place. This change also moves the path it names "
        f"to another, so it could mean either structure. Deleting "
        f"a restraint counts as changing every one after it, since each "
        f"moves up a place. Make the other change alone, which carries "
        f"every restraint onto what it named, and then change the restraints. "
        f"A restraint appended after the carried ones is read in the new "
        f"numbering")


def _carry_structure_restraints(old: Structure, new: Structure, atoms,
                             entries: EntryMoves, unplaced, gone, dropped: list[str],
                             followed: list[str]) -> tuple[list, bool]:
    """``new.restraints`` with each row carried from ``old`` read into the new numbering.

    The structure-level rows (``LinearRestraint``, WP-1942;
    ``ExpressionRestraint``, WP-1995) name a phase by its number and an atom by
    its label in their paths, so the place rule
    of a phase's own list holds (WP-2121): a row equal to the one ``old``
    held at its index was carried and is renumbered, through
    :func:`_path_reader`; one appended past the old list, or one reading the
    same entries in either numbering, is left as written; any other changed
    in the edit that renumbered what it names, and could mean either, so it
    raises ``ValueError``.  A carried row naming a phase or atom ``new``
    lacks, including a trailing phase :func:`atom_moves` gives no key, is
    dropped and named in ``dropped``, and one whose paths changed is named in
    ``followed``.  Returns (the rows, whether any changed).
    """
    read = _path_reader(atoms, entries, old.restraints, new.restraints)

    def read_old(r):
        if any(gone(p, read(p)) for p in r._named_paths()):
            return None
        return r._renamed(read)

    out: list = []
    moved = False
    for k, r in enumerate(new.restraints):
        prior = old.restraints[k] if k < len(old.restraints) else None
        if r == prior:
            refuse_unplaced(unplaced, r._named_paths(), f"the {r._kind} restraint {k}"
                            + (f" ({r.label})" if r.label else ""))
            entries.refuse([renumber_path(p, atoms) or "" for p in r._named_paths()],
                           "take the restraint off")
        carried = read_old(r)
        if prior is not None and r == prior:
            if carried is None:
                dropped.append(f"the {r._kind} restraint {k}"
                               + (f" ({r.label})" if r.label else "")
                               + " on " + ", ".join(dict.fromkeys(r._pulled_paths())))
                moved = True
            else:
                out.append(carried)
                moved = moved or carried is not r
                was, now = (list(dict.fromkeys(x._pulled_paths())) for x in (r, carried))
                if now != was:
                    followed.append(f"the {r._kind} restraint {k}"
                                    + (f" ({r.label})" if r.label else "")
                                    + f" on {', '.join(was)} is now on {', '.join(now)}")
        elif prior is None or carried == r:
            out.append(r)
        else:
            raise ValueError(
                f"{r._kind} restraint {k} differs from the one the structure held "
                f"at that place. This change also renumbers the phases, atoms or "
                f"list entries it names, so its paths could mean either numbering. Deleting "
                f"a row counts as changing every one after it, since each moves "
                f"up a place. Make the other change alone, which carries "
                f"every row onto what it named, and then change the rows. A row "
                f"appended after the carried ones is read in the new numbering")
    return out, moved


def drop_restraints_on(structure: Structure, gone: Callable[[str], bool]
                       ) -> tuple[Structure, list[str]]:
    """``structure`` without each restraint that names a path ``gone`` says went,
    and a name for each one dropped.

    For a parameter whose row an edit removed with no atom or list entry to
    follow, such as a phase's extinction switched off: ``Refinement.edit`` drops
    a tie on it, and a restraint left on it stopped the next fit.
    """
    dropped: list[str] = []

    def keep(rows: Sequence, whose: str) -> list:
        out = []
        for k, r in enumerate(rows):
            on = [p for p in dict.fromkeys(restraint_paths(r)) if gone(p)]
            if on:
                kind = "value restraint" if isinstance(r, ValueRestraint) else (
                    f"{r._kind} restraint {k}")
                dropped.append(f"the {kind} on {', '.join(on)}{whose}")
            else:
                out.append(r)
        return out

    phases = [keep(p.restraints, f" of phase {p.name!r}") for p in structure.phases]
    rows = keep(structure.restraints, "")
    if dropped:
        # unvalidated, as :func:`carry_restraints` writes
        structure = structure.model_copy(update={
            "restraints": rows,
            "phases": [p.model_copy(update={"restraints": r})
                       for p, r in zip(structure.phases, phases, strict=True)]})
    return structure, dropped


def restraints_dropped_message(dropped: Sequence[str]) -> str:
    """The warning for :func:`carry_restraints`' drops, in the tie drop's words (#1264)."""
    return (f"{len(dropped)} restraint(s) named an atom, a phase or a parameter this model "
            f"no longer has and were dropped: {'; '.join(dropped)}.")


def constraints_followed_message(followed: Sequence[str]) -> str:
    """The warning for each restraint and tie an edit read onto a new path or label.

    One sentence for both, since the caller declared both (WP-2140).  A refine
    setting is not here: it is the parameter's own and moves with it (WP-2341).
    """
    return (f"{len(followed)} constraint(s) followed what they name through this "
            f"change, which renamed or renumbered it: {'; '.join(followed)}.")


def restraint_images_moved(old: Structure, new: Structure) -> list[str]:
    """Each carried restraint whose symmetry code an edit re-pointed, named (WP-2140).

    A code counts in the group's own list of operations, so it names one image
    wherever its atom moves (WP-2435).  An edit that changes the phase's group
    or its operation list changes what the code counts, and it can then name
    another operation, or none.  Only that case is reported.
    A restraint is checked where the old phase held one of the
    same kind naming the same atoms by label with the same images, a renamed
    atom under its new label (:func:`_renamed`), wherever
    in the list (a dropped restraint moves the later ones up), so one written
    for the new structure in the same edit is read as written.  An edit that
    mutates ``ref.structure`` in place has no old structure to compare, and
    is not seen here.  ``new`` is as :func:`carry_restraints` leaves it.
    """
    out: list[str] = []

    def signature(r, now: Mapping[str, str] = MappingProxyType({})):
        return (type(r).__name__,
                tuple(now.get(label, label) for _, label in restraint_atoms(r)),
                tuple((field, entry, code) for field, entry, _, code in restraint_images(r)))

    def operation(code: str, rot, tran):
        """The operation ``code`` names, or ``None`` where the list has no such one."""
        try:
            at = _symcode.read(code, len(rot))
        except ValueError:
            return None
        return None if at is None else (rot[at[0]], tran[at[0]])

    for io, pn in _phase_pairs(old, new, placed=False):
        po, pnew = old.phases[io], new.phases[pn]
        if (po.space_group == pnew.space_group
                and po.symmetry_operations == pnew.symmetry_operations):
            continue
        carried = {signature(r, _renamed(po, pnew)) for r in po.restraints}
        rows = [(k, r) for k, r in enumerate(pnew.restraints)
                if restraint_images(r) and signature(r) in carried]
        if not rows:
            continue
        try:
            (_, ro, to), (_, rn, tn) = (_group_arrays(group_key(resolve_group(
                p.space_group, p.symmetry_operations))) for p in (po, pnew))
        except (ValueError, RuntimeError):
            continue          # the table build refuses a group it cannot resolve
        for k, r in rows:
            for _, _, label, code in restraint_images(r):
                was, now = operation(code, ro, to), operation(code, rn, tn)
                if was is None or (now is not None and np.array_equal(was[0], now[0])
                                   and np.allclose(was[1], now[1])):
                    continue
                kind = _RESTRAINT_KIND.get(type(r).__name__, type(r).__name__)
                out.append(
                    f"phase {pnew.name!r}, {kind} restraint {k} names image {code!r} of "
                    f"atom {label!r}, and the edit changed the space group's operations, "
                    f"so that code now names another operation, or none")
    return out


def restraint_images_moved_message(moved: Sequence[str]) -> str:
    """The refusal for :func:`restraint_images_moved`, naming each restraint."""
    return (f"{'; '.join(moved)}. Set that code to None, for the nearest image, or pick "
            f"it again in the new group, and edit again")


def coordinate_snapshot(structure: Structure,
                        positions: Mapping[str, np.ndarray] | None = None
                        ) -> CoordinateSnapshot:
    """The coordinates and the labels, groups and operation lists they are read against.

    ``positions`` (``{"phases.i.atoms.O1": xyz}``) stands in for the stored
    coordinates of the sites it names, as ``ParameterTable``'s
    ``site_positions`` does.
    """
    at = positions or {}
    return CoordinateSnapshot(tuple(
        (p.space_group, p.symmetry_operations, tuple(a.label for a in p.atoms),
         np.array([at.get(_atom_paths.base(i, p.atoms, j), (a.x.value, a.y.value, a.z.value))
                   for j, a in enumerate(p.atoms)],
                  dtype=np.float64).reshape(-1, 3))
        for i, p in enumerate(structure.phases)),
        tuple(p.name for p in structure.phases))


def numbering_moves(old: Structure | CoordinateSnapshot,
                    new: Structure | CoordinateSnapshot, *, placed: bool = True,
                    through: Mapping[str, str | None] | None = None) -> NumberingMoves:
    """Where each coordinate DOF of ``old`` goes in ``new``, wherever a site's DOFs differ.

    The one reading of "this structure's DOF numbering changed", whatever
    changed it: a merge, a coordinate a fit landed within 5e-5 of a mirror
    (which :func:`~.symmetry.site_orbit` already counts as special, so no
    merge fires), a value ``set_values`` wrote, an edit that moved a site off
    its position.  A holder of a hold, tie, free path or stored path applies it
    with :func:`carry_constraints`, so the carry does not depend on which route
    moved the site (#1014 round 5, items 2-6).  Phases are matched by name
    (:func:`_phase_pairs`) and atoms by label (see :func:`matched_labels`), so
    a structure edited to add or rename an atom or a phase keeps the carry for
    the others; a phase whose group changed is a different model and is left
    to the caller's own reconciliation.

    An anisotropic ADP DOF (``…adp.k``) is numbered by the same site symmetry
    (:func:`~.wyckoff.adp_basis`), so it renumbers with the coordinates: on
    PbSO₄'s y = ¼ mirror ``adp.3`` is U13, and on the general position it is
    U12.  Its moves are listed whether or not the atom carries a tensor, since
    a path on a DOF the model does not have is carried by nobody.

    An atom whose coordinates did not move is not looked at, and one that did
    costs the site's stabiliser (:func:`~.symmetry.site_stabilizer_indices`,
    no orbit) at the two positions: the same operations fixing both is the
    same DOF numbering, whatever else moved.
    """
    given = old, new
    old = old if isinstance(old, CoordinateSnapshot) else coordinate_snapshot(old)
    new = new if isinstance(new, CoordinateSnapshot) else coordinate_snapshot(new)
    moves = NumberingMoves()
    how = {"placed": placed, "through": through}
    moves.atoms = atom_moves(*given, **how)
    for io, i in _phase_pairs(*given, **how):
        (go, _, _, xo_all), (gn, ops_n, _, xn_all) = old.phases[io], new.phases[i]
        if go != gn:
            continue
        pairs = [(jo, jn) for jo, jn in _matched_atoms(given[0], io, given[1], i, **how)
                 if not np.array_equal(xo_all[jo], xn_all[jn])]
        if not pairs:
            continue
        try:
            sg = resolve_group(gn, ops_n)
        except (ValueError, RuntimeError):
            continue
        for jo, jn in pairs:
            xo, xn = xo_all[jo], xn_all[jn]
            if site_stabilizer_indices(sg, xo) == site_stabilizer_indices(sg, xn):
                continue
            try:
                ro, rn = stabilizer_rotations(sg, xo), stabilizer_rotations(sg, xn)
                bases = (("dof", coordinate_basis(ro), coordinate_basis(rn)),
                         ("adp", adp_basis(ro), adp_basis(rn)))
            except ValueError:
                continue
            for kind, bo, bn in bases:
                if len(bo) == len(bn) and np.array_equal(np.asarray(bo), np.asarray(bn)):
                    continue
                was = _atom_paths.base(io, old.phases[io][2], jo)
                now = _atom_paths.base(i, new.phases[i][2], jn)
                moves.update(_dof_moves(bo, bn, was, now, kind))
                moves.sites[was] = now
    return moves


def matched_labels(lo: Sequence[str], ln: Sequence[str]) -> list[tuple[int, int]]:
    """(old index, new index) of the atoms two label lists both hold.

    The same list in the same order matches by position.  Otherwise (an atom
    appended, one renamed, one removed: the GUI's add-atom path) an atom is
    matched by its label (#1014 round 6, item 2).  A label both phases hold
    equally often pairs its occurrences in order, so a model built with
    repeated labels keeps them.  Where no atom was added or removed, an atom
    renamed where it stands is matched by position: one whose label the new
    phase does not hold, at an index whose new label the old phase does not
    hold.  Any other atom has no partner and is a different atom (#1264).  A
    rename beside a removal is one of those, since nothing in the labels says
    which atom went.

    A phase's labels are unique (WP-2140), so the rest is for what can still
    repeat: the keys of :func:`item_moves`, and the labels of a stored step
    (``RefinementTree.load``).  One block of entries inserted or removed at a
    single place the keys fix is matched by position on either side of it,
    first: appending an ``O`` to a list already holding one changes that key's
    count, and the key rule alone would then lose both.  Where the block could
    sit at more than one place (``O O S`` to ``O S``) the keys do not say which
    entries went, and the key rule decides.
    """
    lo, ln = list(lo), list(ln)
    if lo == ln:
        return [(j, j) for j in range(len(lo))]
    if len(lo) != len(ln):
        short, long_ = (lo, ln) if len(lo) < len(ln) else (ln, lo)
        k = len(long_) - len(short)
        head = 0
        while head < len(short) and short[head] == long_[head]:
            head += 1
        tail = 0
        while tail < len(short) and short[-1 - tail] == long_[-1 - tail]:
            tail += 1
        if head == len(short) - tail:        # the block fits at one place only
            kept = [*range(head), *range(head + k, len(long_))]
            return (list(enumerate(kept)) if short is lo
                    else [(jo, jn) for jn, jo in enumerate(kept)])
    old_at: dict[str, list[int]] = {}
    new_at: dict[str, list[int]] = {}
    for j, x in enumerate(lo):
        old_at.setdefault(x, []).append(j)
    for j, x in enumerate(ln):
        new_at.setdefault(x, []).append(j)
    pairs = [pair for label, old in old_at.items()
             if len(old) == len(new_at.get(label, ()))
             for pair in zip(old, new_at[label], strict=True)]
    if len(lo) == len(ln):
        pairs.extend((j, j) for j in range(len(lo))
                     if lo[j] not in new_at and ln[j] not in old_at)
    return sorted(pairs)


def _move(m) -> DofMove:
    """A move as :class:`DofMove`; a bare ``(path, scale)`` pair links its parallel DOF only."""
    if isinstance(m, DofMove):
        return m
    path, scale = m[0], m[1]
    return DofMove(path, scale, ((path, ()),) if path is not None else ())


def _axes(v: Sequence[int]) -> Sequence[str]:
    """What a direction's components are: the coordinates, or the six U^ij of a pattern."""
    return "xyz" if len(v) == 3 else [n.upper() for n in U_NAMES]


def _along(linked) -> str:
    return " and ".join(f"{p} (along {list(v)} in {', '.join(_axes(v))})" if v else p
                        for p, v in linked)


def _coords(v: Sequence[int]) -> str:
    """The coordinates a direction moves, as words: ``[1, 2, 0]`` → ``"x and y"``."""
    names = [_axes(v)[i] for i, c in enumerate(v) if c]
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def _coupling(m: DofMove, targets) -> str:
    """Why a path on ``m``'s DOF now covers ``targets`` rather than one parallel DOF."""
    old = {i for i, c in enumerate(m.direction) if c}
    if len(targets) == 1 and {i for i, c in enumerate(targets[0][1]) if c} > old:
        return (f"the special position couples {_coords(targets[0][1])}, and this is "
                f"the one direction that moves {_coords(m.direction)}")
    return (f"the site's new position no longer couples {_coords(m.direction)}, and "
            f"each of these moves part of the direction it named")


def _carry_paths(moves: dict, paths: Iterable[str], what: str, notes: list[str], *,
                 free: bool = False) -> list[str]:
    """``paths`` (holds, or with ``free`` free paths) carried through ``moves``.

    A hold follows every new DOF its direction is linked to
    (:attr:`DofMove.linked`): on a parallel one it is the same hold renumbered,
    and where the position couples it with another coordinate, as
    (x, 2x, z) does x with y, the coupled direction is the only one that moves
    x, so holding x holds it (#1014, round 6).  A hold linked to nothing is on
    a direction the position fixes, and is dropped.  A free path frees a new
    DOF only where every old direction linked to it was free, so freeing x
    alone does not free the (x, 2x, z) direction, which moves y too.  Paths
    ``moves`` does not name (another site, a glob) pass unchanged.
    """
    paths = list(paths)
    out: list[str] = []
    if free:
        sources: dict[str, set[str]] = {}
        for old, m in moves.items():
            for new, _ in _move(m).linked:
                sources.setdefault(new, set()).add(old)
        given = set(paths)
    for path in paths:
        if path not in moves:
            if path not in out:
                out.append(path)
            continue
        m = _move(moves[path])
        targets = list(m.linked)
        if free:
            targets = [(p, v) for p, v in targets if sources[p] <= given]
        if not targets:
            if not m.linked:
                why = "the special position fixes that direction"
            else:
                why = (f"the special position couples it with a direction that was "
                       f"not free ({_along(m.linked)})")
            notes.append(f"the {what} on {path} was dropped: {why}")
            continue
        if m.path is not None and [p for p, _ in targets] == [m.path]:
            if m.path != path:
                notes.append(f"the {what} on {path} now reads {m.path}")
        else:
            notes.append(f"the {what} on {path} now covers {_along(targets)}: "
                         f"{_coupling(m, targets)}")
        for p, _ in targets:
            if p not in out:
                out.append(p)
    return out


def _carry_tie(moves: dict, target: str, spec: TieSpec) -> tuple[str | None, TieSpec | None, str]:
    """One tie through ``moves``: its new target and spec, or ``None`` and the reason.

    A DOF value is a displacement along the DOF's direction, so with old
    direction = s × new a value θ on the old DOF is s·θ on the new one
    (:class:`DofMove`).  The tie θₜ = Σ cᵢ·θᵢ + k then reads
    s_t·θₜ = Σ (s_t·cᵢ/sᵢ)·(sᵢ·θᵢ) + s_t·k on the new DOFs: each coefficient
    takes the target's scale over its source's, and the constant the target's
    (#1014, round 6).  ``_nullspace_int`` scales every basis vector to coprime
    integers with its first nonzero entry positive, so two parallel ones are
    equal and every s is 1 today
    (``test_parallel_basis_vectors_are_equal_so_every_dof_scale_is_one``); this
    is the arithmetic for the day that changes.  A tie needs one direction per
    path, so a target or source the position fixes or couples drops it.
    """
    def one(path: str) -> tuple[str | None, float, DofMove | None]:
        if path not in moves:
            return path, 1.0, None
        m = _move(moves[path])
        return m.path, m.scale, m

    new_target, s_t, m_t = one(target)
    sources = [(one(p), c) for p, c in spec.terms]
    lost = [m for path, _, m in [(new_target, s_t, m_t), *(o for o, _ in sources)]
            if path is None]
    if lost:
        why = ("coupled with another by the special position, and a tie needs "
               "a single direction" if any(m.linked for m in lost)
               else "fixed by the special position")
        return None, None, f"the tie on {target} was dropped: a direction it uses is {why}"
    terms = [(p, float(s_t * c / s)) for (p, s, _), c in sources]
    note = ""
    if new_target != target or any(p != q for (p, _), (q, _) in
                                   zip(terms, spec.terms, strict=True)):
        note = f"the tie on {target} now reads {new_target}"
    return new_target, spec.model_copy(update={
        "terms": terms, "const": float(s_t * spec.const)}), note


def carry_constraints(moves: dict[str, DofMove], *,
                      holds: Iterable[str] = (),
                      ties: dict[str, TieSpec] | None = None,
                      free_paths: Iterable[str] = ()
                      ) -> tuple[list[str], dict[str, TieSpec], list[str], list[str]]:
    """``holds``, user ``ties`` and ``free_paths`` carried through a DOF renumbering.

    ``moves`` is what :func:`numbering_moves` returns, for one site.  A hold
    follows its direction, onto the coupled direction where the position
    couples it with another coordinate, and is dropped where the position fixes
    it; a free path follows only onto a direction every coordinate it moves was
    free on (:func:`_carry_paths`).  A tie is carried only if its target and
    every source keep a single direction, its coefficients and constant
    rescaled (:func:`_carry_tie`); otherwise it is dropped (a source that moved
    would otherwise change meaning in silence).  Returns
    ``(holds, ties, free_paths, notes)``, ``notes`` naming each thing dropped
    and each hold or tie that now sits on a different DOF.
    """
    notes: list[str] = []
    held = _carry_paths(moves, holds, "hold", notes)
    free = _carry_paths(moves, free_paths, "free path", notes, free=True)
    new_ties: dict[str, TieSpec] = {}
    for target, spec in (ties or {}).items():
        new_target, new_spec, note = _carry_tie(moves, target, spec)
        if note:
            notes.append(note)
        if new_target is not None:
            new_ties[new_target] = new_spec
    return held, new_ties, free, notes


def _site_moves(moves: dict) -> Iterable[tuple[str, dict]]:
    """``moves`` split by site, as ``(old site path, its moves)``."""
    for site in sorted({site_of(path) for path in moves}):
        yield site, {p: m for p, m in moves.items() if site_of(p) == site}


def carry_action_constraints(action, moves: dict[str, DofMove]) -> dict[str, list[str]]:
    """A recorded ``NodeAction``'s paths carried through a DOF renumbering, in place.

    A node records the paths its action named (a stage's ``turn_on``, a
    ``set_vary``'s ``turn_on``/``turn_off``, a ``set_value``'s ``values``, a
    ``set_hold``'s ``held``/``unheld``, a ``set_tie``'s ``ties``/``untied``)
    in the numbering of the state it acted on.  When a log is loaded and that
    site merges, the state's registers follow (:func:`carry_state_constraints`)
    and so must these, or a ``cherry_pick`` of a stage whose ``turn_on`` names
    y's ``dof.1`` frees z on the merged site (#1014, round 5).  A turn-on is
    carried as a free path and a turn-off, hold or release as a hold; a value
    is a displacement, s·θ on the new DOF, and is dropped with its DOF.
    Returns ``{new site path: notes}``.
    """
    out: dict[str, list[str]] = {}
    kind = action.kind
    for site, site_moves in _site_moves(moves):
        notes: list[str] = []
        action.turn_on = _carry_paths(site_moves, action.turn_on,
                                      f"recorded {kind}'s turn_on", notes, free=True)
        for field in ("turn_off", "held", "unheld"):
            setattr(action, field, _carry_paths(
                site_moves, getattr(action, field), f"recorded {kind}'s {field}", notes))
        values: dict[str, float] = {}
        for path, value in action.values.items():
            if path not in site_moves:
                values[path] = value
                continue
            m = _move(site_moves[path])
            if m.path is None:
                notes.append(f"the recorded {kind}'s value on {path} was dropped: the "
                             f"special position {'couples' if m.linked else 'fixes'} "
                             f"that direction")
                continue
            values[m.path] = m.scale * value
            if m.path != path:
                notes.append(f"the recorded {kind}'s value on {path} now reads {m.path}")
        action.values = values
        ties: dict[str, TieSpec] = {}
        for target, spec in action.ties.items():
            new_target, new_spec, note = _carry_tie(site_moves, target, spec)
            if note:
                notes.append(f"recorded {kind}: {note}")
            if new_target is not None:
                ties[new_target] = new_spec
        action.ties = ties
        untied: list[str] = []
        for path in action.untied:
            new = _move(site_moves[path]).path if path in site_moves else path
            if new is None:
                notes.append(f"the recorded {kind}'s untie of {path} was dropped: "
                             f"the special position takes that direction")
            elif new not in untied:
                untied.append(new)
        action.untied = untied
        if notes:
            new_site = moves.new_site(site) if isinstance(moves, NumberingMoves) else site
            out.setdefault(new_site, []).extend(notes)
    return out


def carry_state_constraints(state, moves: dict[str, DofMove],
                            found: list[Diagnostic]) -> None:
    """:func:`carry_constraints` on a ``RefinementState``'s registers, in place.

    A stored node carries its holds, user ties and free paths against the DOF
    numbering of the structure it recorded; when that structure's site merges,
    they follow it.  What is dropped is named in the site's
    ``SITE_TWINS_MERGED`` message in ``found``, replaced in the list.
    """
    for site, site_moves in _site_moves(moves):
        holds, ties, free, notes = carry_constraints(
            site_moves, holds=state.holds, ties=state.ties,
            free_paths=state.free_paths)
        state.holds, state.ties, state.free_paths = holds, ties, free
        new_site = moves.new_site(site) if isinstance(moves, NumberingMoves) else site
        for n, d in enumerate(found):
            if notes and d.code == "SITE_TWINS_MERGED" and d.where == [new_site]:
                found[n] = d.model_copy(update={
                    "message": d.message + " Constraints: " + "; ".join(notes) + "."})


def _same_site(sg, a: np.ndarray, b: np.ndarray) -> bool:
    """Whether ``b`` is an image of ``a`` under the group, within the merge's reach.

    Grouped at :data:`~.symmetry.TWIN_COORD_TOL` per coordinate, the reach the
    merge itself moves a site by: an unmerged model puts co-occupants that
    close at one place, and a fit moves them apart by that much unless they
    are tied (#1014, round 5).
    """
    for image in expand_positions(sg, a):
        d = np.asarray(image, dtype=np.float64) - b
        if np.all(np.abs(d - np.round(d)) <= TWIN_COORD_TOL * (1.0 + 1e-9)):
            return True
    return False


def applied_twin_merges(sg, cell, xyzs: Sequence[np.ndarray | None],
                        occs: Sequence[float]
                        ) -> tuple[dict[int, TwinMerge], dict[int, TwinMerge]]:
    """Which sites' coinciding images the merge acts on, and which it leaves as stored.

    ``xyzs[j]`` is site j's stated position, ``None`` for a site that takes no
    part (a rigid-body atom); ``occs[j]`` its occupancy.  Returns
    ``(applied, kept)``, each ``{j: TwinMerge}``.  One gate at every boundary,
    readers included (maintainer's ruling, #1014 round 5): where the occupancy
    at the site's position, summed over every atom there with each × (images
    before / images after), is above 1, the unmerged model puts more than one
    atom at one place and the merge is arithmetic.  At most 1 the stated
    numbers read both as one atom off its position and as a split pair of
    part-atoms (#1088): that site is *kept*, and the caller says both readings.
    The sum is over the atoms sharing the position (Fe 0.5 and Mn 0.5 on one
    site is 1 per position, doubled by the collapse), never per atom.  GSAS-II
    drops an image only within 2e-4 fractional, FullProf and BGMN not at all,
    TOPAS only on request.
    """
    found: dict[int, TwinMerge] = {}
    for j, xyz in enumerate(xyzs):
        if xyz is None:
            continue
        try:
            merge = site_twin_merge(sg, cell, xyz)
        except ValueError:
            continue             # an orbit refusal speaks at compile
        if merge is not None:
            found[j] = merge

    def position_of(j: int) -> np.ndarray | None:
        """Where atom j sits as the merge would leave it, for sharing."""
        if j in found:
            return found[j].position
        xyz = xyzs[j]
        if xyz is None:
            return None
        try:
            return np.asarray(site_orbit(sg, xyz).position)
        except ValueError:
            return None

    def per_position(j: int) -> float:
        here = found[j].position
        total = 0.0
        for k in range(len(xyzs)):
            if k != j:
                other = position_of(k)
                if other is None or not _same_site(sg, here, other):
                    continue
            ratio = found[k].before / found[k].after if k in found else 1.0
            total += occs[k] * ratio
        return total

    applied: dict[int, TwinMerge] = {}
    kept: dict[int, TwinMerge] = {}
    for j, merge in found.items():
        if round(per_position(j), 6) <= 1.0:
            kept[j] = merge
        else:
            applied[j] = merge
    return applied, kept


def merge_site_twins(structure: Structure, *,
                     diagnostics: list[Diagnostic] | None = None,
                     source: str | None = None) -> Structure:
    """``structure`` with every site whose own images coincide moved onto its position.

    A site whose special position lies within
    :data:`~.symmetry.TWIN_COORD_TOL` of its coordinates, per coordinate, is one
    atom counted twice; it is moved to the special position its orbit collapses
    to, and one ``SITE_TWINS_MERGED`` warning per site is appended to
    ``diagnostics``.  A split site, a site already on its position and a
    rigid-body atom (the body's pose writes it; a body across a symmetry
    element is the body's own question, #876) are left alone.  Returns the
    argument itself when nothing moved, and never mutates it.

    A moved site is also made fit for its new position: coordinates the
    position fixes lose ``vary``, and an anisotropic tensor is projected onto
    the allowed patterns, each said in the message (otherwise the parameter
    table refuses the merged model, #1014).  The coordinate DOFs of a site whose
    symmetry changes renumber; :func:`numbering_moves` reads that off two
    structures, for :func:`carry_constraints`.

    Which sites merge is :func:`applied_twin_merges`'s one gate: a site whose
    occupancy summed over the atoms at its position, each × (images before /
    images after), is at most 1 is **left as stored** and ``SITE_TWINS_KEPT``
    gives both readings; above 1 the merge is arithmetic and happens, with the
    stated occupancy kept.

    ``source`` prefixes the message (a file path, as the readers' messages do).

    The rule and its references are :func:`~.symmetry.site_twin_merge`'s:
    International Tables for Crystallography vol. A (Wyckoff positions) and
    Grosse-Kunstleve & Adams (2002), Acta Cryst. A58, 60.
    """
    phases = list(structure.phases)
    changed = False
    for i, phase in enumerate(phases):
        try:
            sg = resolve_group(phase.space_group, phase.symmetry_operations)
        except (ValueError, RuntimeError):
            continue             # the symbol's own refusal is someone else's
        bodied = {label for body in phase.rigid_bodies for label in body.atoms}
        cell = phase.cell.lengths_angles()
        atoms = list(phase.atoms)
        stated = {j: np.array([a.x.value, a.y.value, a.z.value])
                  for j, a in enumerate(atoms)}
        applied, kept = applied_twin_merges(
            sg, cell,
            [None if a.label in bodied else stated[j] for j, a in enumerate(atoms)],
            [a.occ.value for a in atoms])
        found = {**applied, **kept}

        moved_any = False
        for j, merge in found.items():
            atom = atoms[j]
            xyz = stated[j]
            position = [float(v) for v in merge.position]
            if j in kept:
                if diagnostics is not None:
                    message, suggestion = _kept_message(
                        atom, phase.name, source, xyz, merge, position)
                    diagnostics.append(Diagnostic(
                        level="warning", code="SITE_TWINS_KEPT",
                        where=[_atom_paths.base(i, phase.atoms, j)], value=merge.gap,
                        message=message, suggestion=suggestion))
                continue
            notes: list[str] = []
            atoms[j] = atom.model_copy(update=_fixed_by_symmetry(
                atom, sg, np.array(position), notes))
            moved_any = True
            if diagnostics is not None:
                content = _content_change(atom.occ.value, merge)
                diagnostics.append(Diagnostic(
                    level="warning", code="SITE_TWINS_MERGED",
                    where=[_atom_paths.base(i, phase.atoms, j)], value=merge.gap,
                    message=(
                        f"{source + ': ' if source else ''}site "
                        f"{atom.label!r} of phase {phase.name!r} was given at "
                        f"{[round(float(v), 6) for v in xyz]}, where it puts "
                        f"{merge.before} positions in the cell in pairs "
                        f"{merge.gap:.2g} Å apart; it was moved onto the "
                        f"special position {[round(v, 6) for v in position]}, "
                        f"{merge.after} positions, with its occupancy unchanged. "
                        f"{content}" + "".join(" " + n for n in notes)),
                    suggestion=(
                        "check the coordinate against its source: a special "
                        "position stated a few 1e-5 off (a hand edit, a "
                        "rounded project file) is the usual cause. "
                        + f"To keep a genuinely displaced atom, state "
                        f"it more than {_num(TWIN_COORD_TOL)} (fractional) "
                        f"from the special position.")))
        if moved_any:
            # model_copy skips validation on purpose: the move is the repair,
            # and an assignment would re-run every validator of the phase
            phases[i] = phase.model_copy(update={"atoms": atoms})
            changed = True
    if not changed:
        return structure
    return structure.model_copy(update={"phases": phases})


def _label_stem(label: str, species: str | None, k: int) -> str:
    """A label that can be a path segment, before a clash is resolved.

    Each character outside :data:`LABEL_ALLOWED_CHARACTERS` becomes ``_``
    (``O(1)`` is ``O_1_``, ``C1'`` is ``C1_``).  A label of digits only takes
    its element in front (``3`` on an Fe site is ``Fe3``), the form a
    structure file's labels take; an empty one is the element and the site's
    place in the list.  ``X`` stands in for an element where the species
    names none.
    """
    label = "".join(c if c in LABEL_ALLOWED_CHARACTERS else "_" for c in label)
    element = re.match(r"[A-Za-z]+", species or "")
    prefix = element.group(0) if element else "X"
    if not label:
        return f"{prefix}{k + 1}"
    if label_segment_fault(label) is not None:   # digits only
        return f"{prefix}{label}"
    return label


def renamed_labels(labels: Sequence[str],
                   species: Sequence[str] | None = None,
                   ) -> list[tuple[int, str, str]]:
    """How a reader renames atom labels a phase refuses: ``(index, old, new)``.

    A phase refuses a repeated label and one that cannot be a dot-path
    segment (``Phase._labels_are_unique``, :func:`label_segment_fault`), so a
    reader renames them where nothing it reads names the label again, and a
    rename then moves no number (WP-2140).  A label that cannot be a segment
    is spelled as one first (:func:`_label_stem`).  Of several atoms sharing
    a label, the first keeps it and each later one takes ``_2``, ``_3`` and so
    on.  A new label never takes a name any atom already holds.  ``species``,
    parallel to ``labels``, gives a digits-only label its element.  Empty
    when every label is unique and a segment.
    """
    taken = set(labels)
    kept: set[str] = set()
    out: list[tuple[int, str, str]] = []
    for k, label in enumerate(labels):
        if label not in kept and label_segment_fault(label) is None:
            kept.add(label)
            continue
        stem = _label_stem(label, species[k] if species else None, k)
        new, n = stem, 2
        while new in taken:
            new, n = f"{stem}_{n}", n + 1
        taken.add(new)
        out.append((k, label, new))
    return out


def labels_renamed(source: str, phase: str,
                   renames: Sequence[tuple[int, str, str]],
                   atoms: Sequence | None, prefix: str = "phases.0") -> Diagnostic:
    """The ``ATOM_LABELS_RENAMED`` note a reader appends for :func:`renamed_labels`.

    ``info``: the rename moves no number, and the note is how a caller learns
    the new labels.  ``atoms`` holds the phase's atoms (or their labels) as
    renamed; ``None`` leaves ``where`` to a reader that has not built them yet.
    """
    said = ", ".join(f"atom {k + 1} {old!r} → {new!r}" for k, old, new in renames)
    return Diagnostic(
        level="info", code="ATOM_LABELS_RENAMED",
        message=(f"{source}: phase {phase!r} names atoms with labels a phase "
                 f"cannot hold (one used more than once, or one that cannot "
                 f"be a parameter path segment), so each is renamed: {said}."),
        suggestion=("Refer to these atoms by their new labels, or give each "
                    "atom its own label in the file and read it again."),
        where=([] if atoms is None else
               [f"{_atom_paths.under(prefix, atoms, k)}.label" for k, _, _ in renames]),
        value=float(len(renames)))
