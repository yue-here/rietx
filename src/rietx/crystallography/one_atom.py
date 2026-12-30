"""A split pair that ended on its special position, stated as one atom (#2716).

A fit decides how many images a site has at its start and keeps the count
(WP-2052).  A half-occupied atom beside a mirror can end on the mirror, where
its coordinates give half as many images.  A file states a site by its
coordinates, and every program that reads one counts from them.  Written as it
stands, such a site has lost half its atoms.

One atom on the position, at the occupancy that keeps the atoms per cell,
scatters as the pair does.  :func:`as_one_atom` states it so.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np

from .. import _atom_paths
from .adp import tensor_from_voigt, voigt_from_tensor
from .structure_factor import phase_orbit_split
from .symmetry import resolve_group, site_orbit
from .twins import _body_stands, body_sites_kept

_XYZ = ("x", "y", "z")
_UIJ = ("u11", "u22", "u33", "u12", "u13", "u23")


@dataclass(frozen=True)
class OneAtomSite:
    """One site :func:`as_one_atom` restated."""

    #: the atom's dot-path, and where it is
    path: str
    phase_index: int
    atom_index: int
    label: str
    phase_name: str
    #: the special position, on the stored coordinates' lattice branch
    position: tuple[float, float, float]
    #: images in the cell the fit counted, and those of one atom there
    fitted: int
    images: int
    #: the refined occupancy, and the one that keeps the atoms per cell
    refined: float
    occupancy: float
    #: the refined tensor and the position's, where that forbids the refined one
    tensor: tuple[tuple[float, ...], tuple[float, ...]] | None
    #: paths of values the position fixes, and of those whose esd is not known
    fixed: tuple[str, ...]
    unknown: tuple[str, ...]


def images_of_split(structure, split) -> dict[str, int]:
    """``{atom path: images}`` where ``split`` counts more than the coordinates do."""
    return {_atom_paths.base(ip, phase.atoms, j): len(kept[0])
            for ip, (phase, sites) in enumerate(zip(structure.phases, split, strict=True))
            for j, (kept, now) in enumerate(zip(sites, phase_orbit_split(phase), strict=True))
            if len(kept[0]) > len(now[0])}


def images_of_findings(structure, diagnostics,
                       refined: Mapping[str, float] = MappingProxyType({})) -> dict[str, int]:
    """The same, read off a result's ``SITE_MULTIPLICITY_KEPT`` findings.

    A finding's value is the atoms per cell that the fresh count loses, so with
    the occupancy it gives the fitted count.  Where that is no count the group
    can give, ``structure`` states the site otherwise than the fit left it, and
    its own count stands.  ``refined`` gives an occupancy the fit ended at where
    ``structure`` holds a limit in its place.
    """
    out = {}
    for d in diagnostics:
        if d.code != "SITE_MULTIPLICITY_KEPT" or d.value is None:
            continue
        for path in d.where:
            at = _atom_paths.locate(path, structure.phases)
            if at is None:
                continue
            phase = structure.phases[at[0]]
            atom = phase.atoms[at[1]]
            orbit = _orbit(phase, atom)
            occ = refined.get(f"{path}.occ", atom.occ.value)
            if occ <= 0.0:
                continue
            ratio = 1.0 + d.value / (occ * orbit.multiplicity)
            whole = round(ratio)
            if (whole > 1 and math.isclose(ratio, whole, rel_tol=1e-9)
                    and len(orbit.stabilizer_ops) % whole == 0):
                out[path] = whole * orbit.multiplicity
    return out


def _orbit(phase, atom):
    return site_orbit(resolve_group(phase.space_group, phase.symmetry_operations),
                      np.array([atom.x.value, atom.y.value, atom.z.value]))


def as_one_atom(structure, images: Mapping[str, int]) -> tuple[object, list[OneAtomSite]]:
    """``structure`` with each site of ``images`` as one atom on its position.

    ``images`` gives the count the fit used, by atom path.  The occupancy and
    its esd are multiplied by the images lost.  The coordinates move onto the
    position, less than ``SITE_TOL``, but for an atom a rigid body places, whose
    coordinates are the body's.  A tensor the position forbids becomes its
    average over the site group, U ↦ (1/|G|) Σ R·U·Rᵀ, which has the pair's mean
    square displacements (:func:`~.twins._fixed_by_symmetry`).

    A coordinate or a component the position fixes has no esd.  One that is now
    a mean of several needs their covariance, so its esd is unknown.
    ``structure`` itself is not changed, and is returned where nothing is.  A
    rigid body stays the one its fit left where it stands
    (:func:`~.twins.keep_body_sites`).
    """
    if not images:
        return structure, []
    began = body_sites_kept(structure)
    phases = list(structure.phases)
    done: list[OneAtomSite] = []
    for path, fitted in images.items():
        ip, j = _atom_paths.locate(path, phases)
        phase = phases[ip]
        atom = phase.atoms[j]
        orbit = _orbit(phase, atom)
        k = fitted / orbit.multiplicity
        rotations = [r.astype(np.float64) for r in orbit.stabilizer]
        fixed: list[str] = []
        unknown: list[str] = []

        def moved(params, names, values, average, base=path, fixed=fixed, unknown=unknown):
            """Each value on the position, its esd kept only where it is its own."""
            out = {}
            for name, p, v, row in zip(names, params, values, average, strict=True):
                own = np.zeros(len(names))
                own[names.index(name)] = 1.0
                if np.allclose(row, own):
                    continue
                parts = [q for q, c in zip(params, row, strict=True) if not np.isclose(c, 0.0)]
                if not parts:
                    fixed.append(f"{base}.{name}")
                elif any(q.stderr is not None for q in parts):
                    unknown.append(f"{base}.{name}")
                out[name] = p.model_copy(update={"value": float(v), "stderr": None})
            return out

        xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
        # the image of the position nearest the stored coordinates
        on = orbit.position + np.round(xyz - orbit.position)
        placed = any(atom.label in b.atoms for b in phase.rigid_bodies)
        update = moved([getattr(atom, n) for n in _XYZ], _XYZ, xyz if placed else on,
                       sum(rotations) / len(rotations))
        occ = atom.occ
        esd = None if occ.stderr is None else occ.stderr * k
        update["occ"] = occ.model_copy(update={"value": occ.value * k, "stderr": esd})
        tensors = None
        if atom.aniso is not None:
            def mean(u6):
                u = tensor_from_voigt(np.asarray(u6, dtype=np.float64))
                return voigt_from_tensor(sum(r @ u @ r.T for r in rotations) / len(rotations))

            was = np.array(atom.aniso.values(), dtype=np.float64)
            now = mean(was)
            average = np.array([mean(e) for e in np.eye(6)]).T
            cells = moved([getattr(atom.aniso, n) for n in _UIJ], _UIJ, now, average)
            update["aniso"] = atom.aniso.model_copy(update=cells)
            if np.abs(now - was).max() > 1e-6 * max(np.abs(was).max(), 1e-6):
                tensors = (tuple(was.tolist()), tuple(now.tolist()))
        atoms = list(phase.atoms)
        atoms[j] = atom.model_copy(update=update)
        phases[ip] = phase.model_copy(update={"atoms": atoms})
        done.append(OneAtomSite(
            path, ip, j, atom.label, phase.name, tuple(on.tolist()), fitted,
            orbit.multiplicity,
            occ.value, occ.value * k, tensors, tuple(fixed), tuple(unknown)))
    for ip in {site.phase_index for site in done}:
        bodies = [b.model_copy(update={"origin": b.origin.model_copy()})
                  for b in phases[ip].rigid_bodies]
        phases[ip] = phases[ip].model_copy(update={"rigid_bodies": bodies})
        for b, body in enumerate(bodies):
            start = began.get(f"phases.{ip}.rigid_bodies.{b}.origin")
            if start is not None:
                body.origin._began_at = (start, _body_stands(phases[ip], body))
    return structure.model_copy(update={"phases": phases}), done


def rows_as_one_atom(rows, structure, sites: list[OneAtomSite]) -> list:
    """``Refinement.parameters()`` rows, for the ``structure`` that states ``sites``.

    An occupancy, its limits and what it follows are multiplied as its value
    was, and what follows it is divided.  A coordinate or a component the
    position moved keeps what it follows, from its new value.
    """
    scale = {f"{s.path}.occ": s.occupancy / s.refined for s in sites if s.refined}
    now = {}
    for site in sites:
        atom = structure.phases[site.phase_index].atoms[site.atom_index]
        now.update({f"{site.path}.{n}": getattr(atom, n).value for n in _XYZ})
        if atom.aniso is not None:
            now.update({f"{site.path}.{n}": getattr(atom.aniso, n).value for n in _UIJ})
    out = []
    for row in rows:
        k = scale.get(row.path, 1.0)
        value = now.get(row.path, row.value * k)
        tie = row.tie
        if tie is not None and tie.expression is None:
            tie = tie.model_copy(update={
                "terms": [(p, c * k / scale.get(p, 1.0)) for p, c in tie.terms],
                "const": tie.const * k + (value - row.value * k)})
        out.append(row.model_copy(update={
            "value": value, "tie": tie,
            "lo": None if row.lo is None else row.lo * k,
            "hi": None if row.hi is None else row.hi * k}))
    return out


def said(site: OneAtomSite, file: str = "This file") -> str:
    """What was restated, for the file or the export's notes."""
    text = (
        f"Site {site.label} of {site.phase_name} was refined as {site.fitted} positions "
        f"in the cell at occupancy {site.refined:.6g}, a split pair or group, and ended on "
        f"a special position that has {site.images}. {file} states one atom there at occupancy "
        f"{site.occupancy:.6g}, which keeps the refined {site.fitted * site.refined:.6g} "
        f"atoms per cell.")
    if site.occupancy > 1.0:
        text += (" That is more than one atom there holds, so the site is split or its "
                 "occupancy is wrong.")
    if site.tensor is not None:
        was, now = (", ".join(f"{n.upper()}={v:.4g}" for n, v in zip(_UIJ, t, strict=True))
                    for t in site.tensor)
        text += (f" Its refined tensor ({was}) is one the position forbids to one atom. "
                 f"{file} states the average over the position's symmetry ({now}), and "
                 "the fit was made with the refined one.")
    return text
