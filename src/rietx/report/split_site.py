"""Can the data tell a split site from one elongated atom? (WP-2053, issue #1010)

A pair of half atoms at ±d/2 along a unit vector n, each with displacement
tensor U, and one atom at the pair's midpoint with U + (d²/4)·n·nᵀ have the
same first and second moments of their density (Bachmann & Schulz 1984,
*Acta Cryst.* A40, 668).  A pair is centrosymmetric about its midpoint, so
the two descriptions differ in the structure factor only from fourth order:
per reflection of spacing D along n the site's amplitude ratio differs from 1
by cos x − exp(−x²/2) ≈ −x⁴/12, x = πd/D.  A cluster of three about a 3-fold
axis has a third moment as well, which no harmonic atom carries.  So
a pattern tells them apart only when its resolution reaches far enough, and a
fixed distance cannot say where that is.  The usual tests do not apply
either: F is even in d, so ∂F/∂d = 0 at d = 0 and the information matrix of
(d², U∥) is singular there (Hamilton 1965, *Acta Cryst.* 18, 502, assumes a
regular nested parameter).

:func:`split_site_tests` answers on demand, never inside a fit, and changes
no model (ruled 2026-11-17: "a field, and the caller decides").  For each
site of a fitted Rietveld refinement held in one description it builds the
moment-matched alternative in the other and reports the Δχ² a refit of the
alternative would show, predicted without refitting:

    Δχ² = min_δ ‖r_alt + J_alt·δ‖² − min_δ ‖r + J·δ‖²

where r is the fitted model's weighted residual, r_alt the alternative's at
the matched values with everything else as fitted, and J and J_alt their
Jacobians over the parameters the fit freed at its answer, mapped onto the
alternative's site.  Each is one Gauss-Newton step inside the parameters'
bounds, so the alternative's is the linearised refit, and the fit's own
step takes back what a fresh compile or a loose intermediate tolerance left
unrecovered, which would otherwise be credited to the alternative.  On the WP's probe (``tests/split_site_probe.py``)
it reproduced the refit Δχ² to within 5 % on noise-free data at d = 0.15,
0.20 and 0.30 Å.  Positive favours the description the model holds; negative
favours the alternative.  ``lambda_`` scales it by the fit's χ²_red·f², as
:class:`~rietx.report.DistortionBlockTest` does, so a misfit elsewhere and
serially correlated residuals do not read as evidence.

Two descriptions are paired, the ones the issue's probe fits and Bachmann &
Schulz compare:

* **Held as a split site.**  An atom two or more of whose own images lie
  closer than the pattern's d_min (λ_min/(2 sin θ_max) over the fitted
  range), clustered about a special position, whose images hold at most one
  atom between them (occupancy × k ≤ 1, to k roundings of the second decimal,
  half of ``cif.OCCUPANCY_TOLERANCE`` each).  Its alternative is one atom
  on that position, carrying the cluster's whole content and the cluster's
  second moment, (1/k)·Σ(R·U*·Rᵀ + δδᵀ) over the position's site-symmetry
  operations, anisotropic.  d_min is the cut because at d = d_min the last
  reflection along the pair has x = π, where cos x = −1 against e^(−x²/2) ≈
  0.007, so a pair that far apart is outside the zone the test is for.  A
  pattern whose peaks die out well before θ_max resolves less than its d_min.
* **Held as one elongated atom.**  An anisotropic atom on a special position
  whose largest principal axis n is reversed by an operation of its site
  symmetry, so that a displacement along n splits it into a pair.  Its
  alternative is that pair at ±d/2 along n with d = 2√(U∥ − U⊥), each half
  isotropic at U⊥, the mean of the two smaller principal values (the
  isotropic halves nearest the tensor's second moment in the Frobenius norm,
  exact when the tensor is uniaxial).  A triaxial tensor leaves the halves
  (U_mid − U_min)/2 off on each perpendicular axis, a second-order difference
  that Δχ² then carries too.  Every anisotropic atom on an inversion centre
  qualifies, since inversion reverses every axis.

``bound`` is 2√(U∥ − U⊥) of the one-atom description, the model's or the
alternative's: the largest static split its second moment allows if the
thermal part along n is no smaller than across it (issue #1010).  Ordinary
ADPs never show the absence of disorder (Senn et al. 2016, *Phys. Rev. Lett.*
116, 207602), so a small Δχ² says the pattern cannot choose, never that the
site is ordered.
"""
from __future__ import annotations

import fnmatch
import warnings

import numpy as np

from .. import _atom_paths
from ..crystallography.adp import (
    cartesian_basis,
    isotropic_u6,
    reciprocal_axis_lengths,
    ustar_from_ucif,
    voigt_from_tensor,
)
from ..crystallography.cif import OCCUPANCY_TOLERANCE
from ..crystallography.structure_factor import select_orbit_ops
from ..crystallography.symmetry import _group_arrays, group_key, resolve_group, site_orbit
from ..crystallography.wyckoff import adp_basis, adp_projection, stabilizer_rotations
from ..optimize import lapack
from ..schemas.structure import AnisoU, Atom, Phase
from .schemas import SplitSiteTest


def _cell_matrices(phase: Phase):
    cell = phase.cell.lengths_angles()
    m = cartesian_basis(*cell)
    return cell, m, np.linalg.inv(m), np.asarray(reciprocal_axis_lengths(*cell))


def _ustar(atom: Atom, cell, astar) -> np.ndarray:
    """The atom's U* (fractional tensor), isotropic atoms included."""
    u6 = (atom.aniso.values() if atom.aniso is not None
          else isotropic_u6(atom.biso.value / (8.0 * np.pi ** 2), cell))
    return np.asarray(ustar_from_ucif(u6, astar), dtype=np.float64)


def _ucif(ustar: np.ndarray, astar) -> np.ndarray:
    return voigt_from_tensor(ustar / np.outer(astar, astar))


def _xyz(atom: Atom) -> np.ndarray:
    return np.array([atom.x.value, atom.y.value, atom.z.value], dtype=np.float64)


def _nearest(frac: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """``frac`` moved by a lattice vector to the branch nearest ``ref``."""
    return frac - np.round(frac - ref)


def _bound(ucart: np.ndarray) -> tuple[float, np.ndarray, float, float]:
    """2√(U∥ − U⊥), the major axis n, U∥ and U⊥ of a Cartesian tensor."""
    lam, vec = lapack.eigh(ucart)
    u_perp = 0.5 * (lam[0] + lam[1])
    return 2.0 * np.sqrt(max(lam[2] - u_perp, 0.0)), vec[:, 2], lam[2], u_perp


def _merged(phase: Phase, j: int, split_ops, d_min: float):
    """The one-atom alternative to a split site, or ``None`` where j is none."""
    atom = phase.atoms[j]
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    cell, m, minv, astar = _cell_matrices(phase)
    x = _xyz(atom)
    rot, tran = split_ops
    images = [_nearest(r @ x + t, x) for r, t in zip(rot, tran, strict=True)]
    near = [f for f in images if np.linalg.norm(m @ (f - x)) < d_min]
    if len(near) < 2:
        return None
    centre = site_orbit(sg, np.mean(near, axis=0))
    k = len(rot) // centre.multiplicity
    if k < 2 or k * centre.multiplicity != len(rot) or k != len(near):
        return None
    # images that together hold more than one atom are atoms in contact (a
    # peroxide O-O across an inversion centre), not one site's disorder.  The
    # reader's slack is two roundings of an occupancy, and here one occupancy is
    # counted k times: 1/6 printed 0.17 fills six images with 1.02
    if round(atom.occ.value * k - 1.0, 9) > k * OCCUPANCY_TOLERANCE / 2:
        return None
    p = _nearest(centre.position, x)
    _, all_rot, all_tran = _group_arrays(group_key(sg))
    ustar = _ustar(atom, cell, astar)
    second = np.zeros((3, 3))
    for op in centre.stabilizer_ops:
        r, t = all_rot[op], all_tran[op]
        delta = m @ (_nearest(r @ x + t, p) - p)
        second += m @ (r @ ustar @ r.T) @ m.T + np.outer(delta, delta)
    ucart = second / len(centre.stabilizer_ops)
    u6 = _ucif(minv @ ucart @ minv.T, astar)
    _, u6, _ = adp_projection(adp_basis(stabilizer_rotations(sg, p)), u6)
    bound = _bound(ucart)[0]
    separation = max(np.linalg.norm(m @ (a - b)) for a in near for b in near)
    alt = atom.model_copy(update={
        "x": atom.x.model_copy(update={"value": float(p[0])}),
        "y": atom.y.model_copy(update={"value": float(p[1])}),
        "z": atom.z.model_copy(update={"value": float(p[2])}),
        "occ": atom.occ.model_copy(update={"value": atom.occ.value * k}),
        "biso": atom.biso.model_copy(update={"value": float(np.trace(ucart) / 3 * 8.0 * np.pi ** 2),
                                             "vary": False}),
        "aniso": AnisoU.from_values(u6)}, deep=True)
    return "split", alt, float(separation), float(bound)


def _parted(phase: Phase, j: int, split_ops):
    """The split-pair alternative to one elongated atom, or ``None``."""
    atom = phase.atoms[j]
    if atom.aniso is None:
        return None
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    cell, m, minv, astar = _cell_matrices(phase)
    x = _xyz(atom)
    ucart = m @ _ustar(atom, cell, astar) @ m.T
    bound, n, _, u_perp = _bound(ucart)
    if not bound > 0.0:
        return None
    # each site operation maps a non-degenerate axis to ±itself; an axis a 3-
    # or 4-fold makes degenerate is mapped elsewhere and has no pair to split
    # into.  Inversion maps every axis to its negative, so on a centre every
    # anisotropic atom qualifies, and ``bound`` says how far it could split
    signs = [float(n @ (m @ r @ minv @ n)) for r in stabilizer_rotations(sg, x)]
    if not all(abs(abs(s) - 1.0) < 1e-6 for s in signs) or min(signs) > 0.0:
        return None
    half = x + minv @ (0.5 * bound * n)
    k = len(select_orbit_ops(sg, half)[0]) / len(split_ops[0])
    if k != 2:
        return None
    alt = atom.model_copy(update={
        "x": atom.x.model_copy(update={"value": float(half[0])}),
        "y": atom.y.model_copy(update={"value": float(half[1])}),
        "z": atom.z.model_copy(update={"value": float(half[2])}),
        "occ": atom.occ.model_copy(update={"value": atom.occ.value / 2}),
        "biso": atom.biso.model_copy(update={"value": float(u_perp * 8.0 * np.pi ** 2)}),
        "aniso": None}, deep=True)
    return "single", alt, float(bound), float(bound)


def _site_paths(table, prefix: str) -> dict[str, list[str]]:
    """The site's entries by role: coordinates, displacement, occupancy."""
    out: dict[str, list[str]] = {"coords": [], "disp": [], "occ": []}
    for e in table.entries:
        if not e.path.startswith(prefix) or e.locked:
            continue
        rest = e.path[len(prefix):]
        if rest.startswith("dof."):
            out["coords"].append(e.path)
        elif rest == "biso" or rest.startswith("adp."):
            out["disp"].append(e.path)
        elif rest == "occ":
            out["occ"].append(e.path)
    return out


def _stepped(model, table, keep) -> tuple[float, np.ndarray, int]:
    """min ||r + J d||^2 over the columns of ``keep``, inside the table's bounds.

    One Gauss-Newton step from ``table.x0()``, solved as a bounded linear
    least-squares problem in column-normalised units, so a parameter the fit
    left on a bound cannot be stepped past it.  Returns the stepped χ², the
    unstepped residual and the number of columns the step moved.
    """
    from scipy.optimize import lsq_linear

    from ..optimize.least_squares import _make_jacobian, _make_residual

    theta = table.x0()
    r = np.asarray(_make_residual(model, table)(theta), dtype=np.float64)
    jac = np.asarray(_make_jacobian(model, table)(theta), dtype=np.float64)
    lo, hi = table.bounds()
    norms = np.linalg.norm(jac, axis=0)
    use = [i for i, p in enumerate(table.free_paths) if p in keep and norms[i] > 0.0]
    if not use:
        return float(r @ r), r, 0
    a = jac[:, use] / norms[use]
    lb = np.minimum((lo[use] - theta[use]) * norms[use], 0.0)
    ub = np.maximum((hi[use] - theta[use]) * norms[use], 0.0)
    step = lsq_linear(a, -r, bounds=(lb, ub), lsq_solver="exact").x
    left = r + a @ step
    return float(left @ left), r, len(use)


def split_site_tests(refinement, data, *, sites=None) -> list[SplitSiteTest]:
    """One :class:`~rietx.report.SplitSiteTest` per split or elongated site.

    The method is :meth:`rietx.Refinement.split_site_tests`; the module
    docstring has the physics.  ``sites`` is a list of fnmatch patterns over
    atom labels; ``None`` tests every site that qualifies.  A pattern that
    matches no atom, or only atoms that do not qualify, warns.
    """
    from ..model.forward import compile_model, orbit_split_of
    from ..params.vector import ParameterTable
    from ..schemas.structure import structure_as_it_ran

    if isinstance(sites, str):
        sites = [sites]
    result = refinement.result_
    if result is None or refinement._model is None:
        raise ValueError("Refinement.split_site_tests() reads a fitted model: "
                         "call fit(data) first")
    if refinement._mode != "rietveld":
        raise ValueError(
            f"Refinement.split_site_tests() compares two structures, and a "
            f"{refinement._mode!r} fit has none: fit in mode='rietveld' first")
    # a stored step's restraints as its fit read them
    structure = structure_as_it_ran(refinement.structure)
    instrument = refinement.instrument
    # a Pawley phase's intensities are an off-table block a fresh compile
    # neither carries nor reads from ``table.x0()``, so its residual here would
    # not be the fit's
    pawley = [ph.name for ph in structure.phases if ph.intensities == "pawley"]
    if pawley:
        raise ValueError(
            f"Refinement.split_site_tests() recomputes the fit's residual, and "
            f"phase {pawley[0]!r} holds Pawley intensities it cannot carry: "
            f"fit with every phase's intensities='structure' or 'extracted'")
    split = orbit_split_of(refinement._model)
    if [len(p) for p in split] != [len(ph.atoms) for ph in structure.phases]:
        # a fresh split would halve a pair the fit drove onto its mirror (#1088)
        raise ValueError(
            "Refinement.split_site_tests() reads the fitted model, and the "
            "structure has changed since the fit: call fit(data) again")
    table = refinement._working_table()
    kw = dict(mode="rietveld", two_theta_limits=refinement._limits,
              **refinement._answer_compile())
    model = compile_model(structure, instrument, data, orbit_split=split,
                          moving_paths=set(table.moving_paths), **kw)
    d_min = float(min(model.line_wavelengths)
                  / (2.0 * np.sin(np.radians(float(np.max(model.tt))) / 2.0)))
    stats = result.statistics
    f = 1.0 if stats.esd_inflation is None else float(stats.esd_inflation)
    scale = float(stats.chi2) * f * f
    # the restored free set still names what the last stage held (an unseen
    # phase, WP-1301); those were not refined at the answer, so the step
    # leaves them where the fit did
    held = set(refinement._held)
    free = set(table.free_paths) - held
    # the fit's own χ² takes the same step, so what a fresh compile or an
    # intermediate tolerance left unrecovered is not credited to the alternative
    chi2_fit, resid, _ = _stepped(model, table, free)
    matched = {s: False for s in (sites or [])}
    rows: list[SplitSiteTest] = []
    for ip, phase in enumerate(structure.phases):
        if phase.intensities != "structure" or phase.distortion_modes is not None:
            continue
        in_body = {lab for body in phase.rigid_bodies
                   for lab in (*body.atoms, *body.riding)}
        for j, atom in enumerate(phase.atoms):
            hits = [s for s in matched if fnmatch.fnmatchcase(atom.label, s)]
            if sites is not None and not hits:
                continue
            if atom.moment is not None or atom.label in in_body:
                continue
            found = (_merged(phase, j, split[ip][j], d_min)
                     or _parted(phase, j, split[ip][j]))
            if found is None:
                continue
            for s in hits:
                matched[s] = True
            form, alt_atom, separation, bound = found
            prefix = _atom_paths.base(ip, phase.atoms, j) + "."
            roles = _site_paths(table, prefix)
            alt_phase = phase.model_copy(deep=True)
            alt_phase.atoms[j] = alt_atom
            alt_structure = structure.model_copy(deep=True)
            alt_structure.phases[ip] = alt_phase
            alt_roles = _site_paths(ParameterTable(alt_structure, instrument), prefix)
            asked = [p for p in table.free_paths
                     if not p.startswith(prefix) and p not in held]
            for role in ("coords", "disp", "occ"):
                if free & set(roles[role]):
                    asked += alt_roles[role]
            trial = refinement._trial(record=False)
            trial.structure = alt_structure
            # a user tie touching the site names paths the other description
            # lacks or locks: dropped, its follower off the site keeps its
            # fitted value and stays free where its source was
            kept = {}
            for path, spec in trial._ties.items():
                sources = [p for p, _ in spec.terms]
                if path.startswith(prefix) or any(p.startswith(prefix) for p in sources):
                    if (not path.startswith(prefix) and free & set(sources)
                            and path not in asked):
                        asked.append(path)
                    continue
                kept[path] = spec
            trial._ties = kept
            trial._free_paths = asked
            trial._free_set_declared = True
            alt_table = trial._working_table()
            alt_split = [list(p) for p in split]
            alt_split[ip][j] = select_orbit_ops(
                resolve_group(phase.space_group, phase.symmetry_operations),
                _xyz(alt_atom))
            alt_model = compile_model(alt_structure, instrument, data,
                                      orbit_split=alt_split,
                                      moving_paths=set(alt_table.moving_paths), **kw)
            chi2_alt, r_alt, n_moved = _stepped(alt_model, alt_table,
                                                set(alt_table.free_paths))
            if r_alt.shape != resid.shape:
                raise RuntimeError(
                    f"the alternative to {atom.label!r} built {len(r_alt)} residual "
                    f"rows against the fit's {len(resid)}")
            delta = chi2_alt - chi2_fit
            rows.append(SplitSiteTest(
                phase=ip, atom=j, label=atom.label, form=form,
                separation=separation, bound=bound, d_min=d_min,
                delta_chi2=delta, chi2_red=float(stats.chi2),
                esd_inflation=stats.esd_inflation, lambda_=delta / scale,
                n_free_alternative=n_moved,
                alternative=alt_phase))
    for s, hit in matched.items():
        if not hit:
            warnings.warn(
                f"split_site_tests: {s!r} matches no atom held as a split pair "
                f"closer than d_min = {d_min:.3f} Å whose images hold at most one "
                f"atom between them, or as an anisotropic atom "
                f"on a special position with a major axis its site symmetry "
                f"reverses", UserWarning, stacklevel=3)
    return rows

