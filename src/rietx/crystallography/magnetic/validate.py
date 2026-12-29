"""One validator for a magnetic phase: its symmetric statement against its own P 1 list.

:func:`validate_magnetic_phase` is the one authority the readers, the
writers, ``Refinement.__init__`` and the trials of ``solve_magnetic`` call
(issue #758, WP-1918 V-a).  It
holds the two checks that found silent misreads on the 2026-10-06 sweep of the MAGNDATA collection (Gallego
et al., 2016), each run on a structure rietx has already accepted:

``MAGNETIC_P1_MISMATCH`` (error)
    The forward model's reflection intensities of the phase, m·⟨|F_N|²⟩ and
    m·p²⟨|F_⊥|²⟩ per reflection to d = :data:`P1_CHECK_DMIN` (at a fit whose
    data reach lower, to their lowest d or :data:`P1_CHECK_DMIN_CAP`), summed
    at each d, against the same sums for :func:`~.p1.restate_phase_in_p1` of the same
    phase.  The two run through different code: the symmetric phase's
    reflection list is built from the parent's Laue orbits and masked by its
    centring and by the magnetic lattice
    (:func:`~.scattering.magnetic_reflections`), its intensities are orbit
    averages over frozen operation subsets; the P 1 list has one atom per
    image, no mask and Friedel pairs only.  On the sweep they disagreed on 20
    files whose magnetic peaks the mask dropped (misread class M1, fixed by
    PR #763), with ``predict()`` off by 0.5-32 % of its maximum and no
    diagnostic.  This check is what keeps that class fixed.

``MAGNETIC_P1_CHECK_SKIPPED`` (info)
    The comparison above was not run, because an atom's element has no
    tabulated neutron scattering length (Sears 1992) and the forward model
    cannot be built; the overlap test below still runs, and says what it finds
    under its own code.  The phase is not thereby wrong, and the read, the write and the fit go on.  At a read it
    also says that neither test was run, where the forward model refuses the
    phase for another reason, which the message carries
    (:func:`validate_as_read`).

``MAGNETIC_SITES_OVERLAP`` (warning)
    Atoms of the P 1 list within :data:`OVERLAP_DISTANCE` of one another
    whose occupancies sum above 1 + :data:`~rietx.crystallography.cif.
    OCCUPANCY_TOLERANCE`: a pair, or a group all that close (:func:`_overlap`).  The P 1 comparison cannot see this: an orbit listed
    twice is counted twice on both sides.  On the sweep it caught the three
    files that counted one atom twice (classes M2 and M3); the magCIF reader
    now merges or drops those (``CIF_SITE_TWINS_MERGED``,
    ``CIF_SITE_LISTED_TWICE``, PR #765), so on a magCIF it fires only where
    the reader could not tell a copy from a second species, and on a phase
    built any other way it is the only check of the kind.  A fit gives it on
    its result (:func:`overlap_findings`), for the structure it starts from
    (a series, for the one it was given).

**Rounding is not a mismatch.**  A cell stored a rounding step off its group's
ties or fixed angles is read as the group's own on both sides
(:func:`_on_its_groups_cell`).  A coordinate printed a few 1e-5 off its
special position is a special position to the orbit code (``SITE_TOL``), and
the symmetric and P 1 statements of it then differ by up to a few 1e-4 of the
strongest line, which is not what this check is for.  Both sides are
therefore computed after every site is snapped onto its special position
(:func:`~rietx.crystallography.symmetry.site_orbit`, the forward model's own
authority); the phase that is returned or written is not changed.

**What is not here, and where it is.**  The other checks the sweep ran are
enforced where a statement enters rietx, as refusals:
a moment outside its site's allowed subspace (``Phase``'s schema), an image
reached with two moments or a group that is not a symmetry of the structure
(:func:`~.scattering.check_group_is_structure_symmetry`, at every reader and
at ``Refinement.__init__``), a stated BNS or OG number against the operators
(``CIF_MAGNETIC_NUMBER_MISMATCH``) and a ``symmform`` against them
(``CIF_MAGNETIC_SYMMFORM``).  A net moment against the magnetic point group,
anti-centrings against k, equal moduli across an orbit and a plausibility
bound on a moment are WP-1918's V-b and V-d.

References
----------
* Gallego, S. V. et al. (2016). *J. Appl. Cryst.* **49**, 1750-1776 —
  MAGNDATA, the collection the two checks were measured on
  (https://cryst.ehu.es/magndata/).
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel

from ... import _atom_paths
from ..._about import REPO_URL
from ...schemas.common import Diagnostic, Parameter

#: The d-spacing, in Å, down to which the two statements' reflection
#: intensities are compared at read, at write and when a fit is built.  A fit
#: whose data reach below it checks further, once (``refine``'s
#: ``_judge_magnetic_reach``), down to the data's lowest d or
#: :data:`P1_CHECK_DMIN_CAP`.  *(Chosen: WP-1918, 2026-12-08 — the bound the
#: 2026-10-06 sweep compared |F|² to, from #758.  Not free: the fcc type-I
#: reproducer's first dropped line is at 1.97 Å, so a bound above that misses
#: it, while 0.25 to 1.5 Å give the same verdicts on both reproducers.  Its
#: evidence is the M1 class: 2 synthetic cases and 20 planted sweep files,
#: whose worst gap lay at 1.61 Å or above.  Read and write have no data and
#: look no lower; ruled by Mike, 2026-12-10.)*
P1_CHECK_DMIN = 1.0

#: The lowest d, in Å, a fit's check reaches by default: data reaching below it
#: are checked down to it and a warning (``MAGNETIC_P1_CHECK_CAPPED``) names the
#: lines left unchecked and the override.  A cost cap: the comparison's
#: reflections grow as 1/d³, so the sweep's slowest file took 0.83 s at 1.0 Å,
#: 7.8 s at 0.5 Å and 197 s at 0.25 Å (one run each, load 4-8, darwin/arm64,
#: 2026-12-10; the ratio between them is what the cap rests on, and it does not
#: move with load), and at Q = 2π/d ≈ 12.6 Å⁻¹ the magnetic form factor is under
#: 0.015 for the 3d ions and at most 0.14 for the 4f ions in ``form_factor``,
#: except Sm³⁺ (0.61).
#: *(Chosen: WP-1918, 2026-12-10 — 0.5 Å rather than 0.25 Å, which took 25 times
#: as long on that file; the verdicts were unchanged from 1.5 Å down to 0.25 Å
#: on both reproducers and four magCIFs, and every M1 gap lay at 1.61 Å or
#: above.  Change it if a case needs it.)*
P1_CHECK_DMIN_CAP = 0.5

#: The largest difference between the two statements' summed intensities at
#: one d, relative to the strongest such sum, that is still agreement.  The two
#: are the same arithmetic regrouped, so they agree to roundoff: the sweep
#: measured ≤ 8e-13 on every file once M1 was fixed, and the smallest M1
#: disagreement was 5e-3.  Amplitudes that cancel are judged against this
#: share of their in-phase intensity instead (:func:`_in_phase_intensities`),
#: their strongest line being round-off.  *(Chosen: WP-1918, 2026-12-08 — #758's 1e-8, four
#: decades above the measured roundoff and five below the smallest fault.)*
P1_CHECK_REL_TOL = 1e-8

#: Two atoms closer than this, in Å, with occupancies summing above one,
#: cannot both be in the crystal.  *(Chosen: WP-1918, 2026-12-08 — the
#: 2026-10-06 sweep's bound: the closest legitimate pair it met, two images
#: of one split site at summed occupancy ≤ 1, was 0.20 Å apart, and the three
#: double counts were 0.001-0.005 Å; no bond is shorter than 0.74 Å.)*
OVERLAP_DISTANCE = 0.3

#: The reflection × atom terms one shell of the comparison computes at once:
#: below 1 Å the P 1 statement's reflections grow as 1/d³, and one compile of
#: them all held 5.8 GB at 0.5 Å for the sweep's slowest file (MAGNDATA 0.60,
#: 666 atoms in P 1) and was killed at 0.25 Å on a 32 GB machine.  It only
#: partitions the rows, so no verdict depends on it.  *(Chosen: WP-1918,
#: 2026-12-10 — 2e7 terms held a 1.2 GB peak at 0.8 Å on that file, and
#: that file checked to 1 Å is one shell.)*
_SHELL_TERMS = 20_000_000

#: Two d-spacings within this fraction of each other are one powder line: the
#: two statements list the same reciprocal-lattice points under different
#: Laue groups, so their d values agree to roundoff, and an accidental
#: coincidence closer than this falls in one line on both sides alike.
#: *(Chosen: WP-1918, 2026-12-08 — a roundoff merge, six decades above the
#: 1e-15 the two statements' d values of one point agree to.)*
_SAME_D = 1e-9


def validate_magnetic_phase(phase, *, prefix: str = "phases.0",
                            dmin: float | None = None) -> list[Diagnostic]:
    """The magnetic phase ``phase`` checked against its own P 1 restatement.

    Returns the findings as :class:`~rietx.schemas.common.Diagnostic` rows,
    an empty list when the phase is consistent or carries no moment:
    ``MAGNETIC_P1_MISMATCH`` (error) when the forward model's intensities of
    the phase and of its P 1 list differ, and ``MAGNETIC_SITES_OVERLAP``
    (warning) when two atoms of the cell sit on one point with more than one
    atom's occupancy between them.  The module docstring says what each
    measures and why.  ``prefix`` is the phase's path in its structure, which
    every ``where`` starts with.  ``dmin`` is the d, in Å, the intensities are
    compared down to; ``None`` is :data:`P1_CHECK_DMIN`, as at read and write.

    The structure is read and nothing about it is changed.  A phase the forward
    model itself refuses (a group that leaves an image without a moment, a
    moment outside its subspace) raises here with the forward model's message,
    since there is no model to check.  The readers call this, through
    :func:`validate_as_read`, on every magCIF they read into a ``diagnostics=``
    list, and the magCIF and TOPAS writers
    refuse a phase it finds in error (``verify=False`` on either skips it).

    The likely misuse is calling it on a phase with no moment and reading the
    empty list as "the magnetic structure is valid": there is nothing to check,
    and the list is empty for that reason.  Call it on a phase that carries
    moments, or read ``phase.magnetic_symmetry`` first.
    """
    if phase.magnetic_symmetry is None or not any(
            a.moment is not None for a in phase.atoms):
        return []
    snapped = _comparable(phase)
    p1 = _p1_list(snapped)
    out: list[Diagnostic] = []
    dmin = P1_CHECK_DMIN if dmin is None else float(dmin)
    if not (np.isfinite(dmin) and dmin > 0.0):
        raise ValueError(f"dmin is a d-spacing in Å and must be positive, got {dmin!r}")
    untabulated = _untabulated_species(phase)
    if untabulated:
        # the comparison compiles a neutron model, which an element with no
        # tabulated length cannot have: skip it and say so, since asking for
        # diagnostics must not decide whether a file reads (#2103)
        out.append(_skipped(phase, untabulated, prefix))
    else:
        mismatch = _p1_mismatch(phase, snapped, p1, prefix, dmin)
        if mismatch is not None:
            out.append(mismatch)
    overlap = _overlap(phase, snapped, p1, prefix)
    if overlap is not None:
        out.append(overlap)
    return out


def validate_as_read(phase) -> list[Diagnostic]:
    """:func:`validate_magnetic_phase` for a reader: a phase the forward model
    refuses is reported as not checked, since asking for diagnostics must not
    decide whether a file reads.  A fit refuses such a phase for its own reason."""
    try:
        return validate_magnetic_phase(phase)
    except ValueError as exc:
        return [Diagnostic(
            level="info", code="MAGNETIC_P1_CHECK_SKIPPED",
            message=(
                f"phase {phase.name!r}: the comparison with its P 1 restatement and "
                f"the overlap test were not run, since the forward model refuses the "
                f"phase as read: {exc}"),
            where=["phases.0"],
            suggestion=(
                "Correct what the message names before a fit, which refuses the phase "
                "for the same reason, then run validate_magnetic_phase on it."),
            value=None)]


def overlap_findings(phase, prefix: str) -> list[Diagnostic]:
    """The overlap test of :func:`validate_magnetic_phase` alone, for a fit's result.

    A fit refuses a phase in error and otherwise goes on, so its result is where
    ``MAGNETIC_SITES_OVERLAP`` reaches a phase no reader checked.  Empty for a
    phase with no moment and for one the forward model refuses, which the fit
    refuses for its own reason.
    """
    if phase.magnetic_symmetry is None or not any(
            a.moment is not None for a in phase.atoms):
        return []
    try:
        snapped = _comparable(phase)
        found = _overlap(phase, snapped, _p1_list(snapped), prefix)
    except ValueError:
        return []
    return [] if found is None else [found]


def refuse_if_invalid(phase, what: str, opt_out: str = "", *,
                      dmin: float | None = None) -> None:
    """Raise ``ValueError`` when :func:`validate_magnetic_phase` finds ``phase`` in error.

    The writers' gate, the fit's and a solve's trials': ``what`` names the caller in the message
    and ``opt_out`` the writers' sentence naming their opt-out (the fit has
    none, so its refusal ends on the suggestion's one action).  ``dmin`` is
    passed to :func:`validate_magnetic_phase`.  A warning does
    not stop a write or a fit.  Nor does a phase the forward model cannot compile
    (a group that leaves an image without a moment): there is no model to
    compare, and what the writer does with such a phase, its own refusal or a
    file a reader will refuse, is the writer's as it was before this gate.
    """
    if phase.magnetic_symmetry is None or not any(
            a.moment is not None for a in phase.atoms):
        return
    try:
        found = validate_magnetic_phase(phase, dmin=dmin)
    except ValueError:
        return
    errors = [d for d in found if d.level == "error"]
    if errors:
        raise ValueError(
            f"{what} refuses phase {phase.name!r}: {errors[0].message} "
            f"{errors[0].suggestion}" + (f" {opt_out}" if opt_out else ""))


def check_verify(verify, name: str = "verify") -> None:
    """``verify`` is ``True`` or ``False`` and nothing else: a writer skips the
    check on ``False`` only, so a string such as ``"no"`` would run it silently
    where the caller meant to skip it, and ``0`` would skip it unsaid.  ``name``
    is the keyword the message names (the fit's override uses the same rule)."""
    if not (verify is True or verify is False):
        raise ValueError(f"{name} must be True or False, not {verify!r}")


# --------------------------------------------------------------- internals


def _p1_list(snapped):
    """The P 1 restatement of a :func:`_comparable` phase.

    P 1 constrains no cell, so the list carries the cell's six numbers and not
    the record that derives them for the child's own group: that record's
    strains are counted for the group, and P 1 allows more of them.
    """
    from .p1 import restate_phase_in_p1

    return restate_phase_in_p1(snapped).model_copy(update={"parent_cell": None})


def _comparable(phase):
    """``phase`` with every site on its special position and nothing but its structure.

    What does not enter |F|² and that :func:`~.p1.restate_phase_in_p1` refuses
    to restate (restraints, a Stephens model, a texture) is dropped; so are the
    records that place the asymmetric unit's atoms by name or number (distortion
    modes, rigid bodies), since the coordinates they give are the stored ones and
    a P 1 list has other atoms; a
    satellite rung's k (``propagation_vector``) is dropped, since the
    comparison is of the structure's own reflections; and the intensities are
    the structure's, whatever the phase's fit mode.  Every parameter is held:
    nothing is refined here, and a setting the parameter table refuses (a
    coordinate of a fixed position set to refine, which
    ``fix_special_positions`` clears later) must not end the check unsaid.
    """
    from ..symmetry import resolve_group, site_orbit

    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    atoms = []
    for atom in phase.atoms:
        xyz = np.array([atom.x.value, atom.y.value, atom.z.value], dtype=np.float64)
        orbit = site_orbit(sg, xyz)
        if orbit.shift == 0.0:
            atoms.append(atom)
            continue
        position = np.asarray(orbit.position, dtype=np.float64)
        atoms.append(atom.model_copy(update={
            axis: getattr(atom, axis).model_copy(update={"value": float(v)})
            for axis, v in zip(("x", "y", "z"), position, strict=True)}))
    return _on_its_groups_cell(_all_held(phase.model_copy(update={
        "atoms": atoms, "restraints": [], "microstrain": None, "texture": None,
        "distortion_modes": None, "rigid_bodies": [],
        "propagation_vector": None, "intensities": "structure",
        "extracted_intensities": None})), sg)


def _on_its_groups_cell(phase, group):
    """``phase`` with a cell exactly its group's.

    The parameter table accepts a stored tied length up to 1e-5 off its source,
    which it then takes, and a symmetry-fixed angle up to 1e-3° off, which it
    keeps.  P 1 ties nothing, so its list would split every line such a rounding
    separates, and the two statements would differ by whole lines.  The cell is
    therefore read as :func:`~rietx.crystallography.metric.read_stated_cell`
    reads one stated for a group, and past the table's bands it raises, as at a
    fit.  A cell stated through ``parent_cell`` is derived again from the
    parent's, read the same way for the parent's group.
    """
    from ..metric import read_stated_cell

    if phase.parent_cell is not None:
        return _on_its_parents_cell(phase, group)
    _metric, reading = read_stated_cell(group, phase.cell.lengths_angles(), where="cell")
    if not reading.moved:
        return phase
    return phase.model_copy(update={"cell": _cell_at(phase.cell, reading.read)})


def _on_its_parents_cell(phase, group):
    """:func:`_on_its_groups_cell` for a cell stated through ``Phase.parent_cell``.

    A parent angle a rounding step off its group carries into the child, where
    it is off the child's group too.  A stored child cell that is not the one
    its parent gives is refused first, by the parameter table's own test.
    """
    from ...params.vector import child_cell_block, parent_cell_basis
    from ..metric import cell_from_metric, child_metric, read_stated_cell
    from ..symmetry import resolve_group

    declared = phase.parent_cell
    parent_group = resolve_group(declared.space_group)
    p_matrix, basis = parent_cell_basis("phases.0", group, declared, parent_group)
    child_cell_block("phases.0", phase, parent_group, p_matrix, basis,
                     [f"phases.0.parent_cell.strain.{j}" for j in range(len(basis))])
    _metric, reading = read_stated_cell(
        parent_group, declared.cell.lengths_angles(), where="parent_cell.cell")
    child = cell_from_metric(child_metric(
        reading.read, p_matrix, [s.value for s in declared.strain], basis))
    return phase.model_copy(update={
        "cell": _cell_at(phase.cell, child),
        "parent_cell": declared.model_copy(update={
            "cell": _cell_at(declared.cell, reading.read)})})


def _cell_at(cell, values):
    """A copy of ``cell`` at the six ``values``."""
    from ..symmetry import CELL_NAMES

    return cell.model_copy(update={
        n: getattr(cell, n).model_copy(update={"value": float(v)})
        for n, v in zip(CELL_NAMES, values, strict=True)})


def _all_held(node):
    """A copy of ``node`` (a model, a list of them) with every parameter fixed."""
    from .p1 import _held

    if isinstance(node, Parameter):
        return _held(node)
    if isinstance(node, list):
        return [_all_held(v) for v in node]
    if isinstance(node, BaseModel):
        return node.model_copy(update={
            k: _all_held(v) for k, v in node if isinstance(v, (BaseModel, list))})
    return node


def _shell_edges(p1, dmin: float) -> list[float]:
    """The d edges, falling from ∞ to ``dmin``, of the shells the comparison runs in.

    Each shell holds about :data:`_SHELL_TERMS` reflection × atom terms of the
    P 1 statement, estimated from the reciprocal-lattice volume: P 1 lists
    (2π/3)·V/d³ reflections down to d, half the sphere, since Friedel mates
    are one row.  The sweep's slowest file, checked to 1 Å, is one shell.
    """
    a, b, c, al, be, ga = p1.cell.lengths_angles()
    ca, cb, cg = (np.cos(np.radians(x)) for x in (al, be, ga))
    volume = a * b * c * np.sqrt(max(1.0 - ca * ca - cb * cb - cg * cg
                                     + 2.0 * ca * cb * cg, 0.0))
    rows_per_unit = 2.0 * np.pi / 3.0 * volume  # P 1 rows per Å⁻³ of 1/d³
    step = _SHELL_TERMS / max(len(p1.atoms), 1) / rows_per_unit
    n = max(1, int(np.ceil(dmin ** -3 / step)))
    return [np.inf] + [(k * step) ** (-1.0 / 3.0) for k in range(1, n)] + [dmin]


def _line_intensities(phase, dmin: float, edges: list[float] | None = None
                      ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(d, hkl, m·⟨|F_N|²⟩, m·p²⟨|F_⊥|²⟩) per reflection of the compiled forward model, d ≥ ``dmin``.

    The model is compiled as a fit would compile it, at an unpolarised
    constant-wavelength neutron instrument whose range reaches ``dmin``; only
    the structure factors are read, so the instrument and the grid change
    nothing but which rows exist.  The wavelength is 1 Å down to ``dmin`` =
    1 Å and ``dmin`` itself below, so the range ends at 2θ = 61° whatever
    ``dmin`` is (a fixed 1 Å has no angle for d < 0.5 Å), and the range starts
    where 1 Å started it, at d ≈ 57 Å, so no line at large d is lost.

    ``edges`` (:func:`_shell_edges`) splits the d range into shells compiled
    one at a time, each row kept by exactly one shell (``lo ≤ d < hi``), so
    the memory is one shell's and the rows are those of one compile.
    """
    edges = [np.inf, dmin] if edges is None else edges
    parts = [_shell_intensities(phase, dmin, hi, lo, last=k == len(edges) - 2)
             for k, (hi, lo) in enumerate(zip(edges[:-1], edges[1:]))]
    return tuple(np.concatenate([p[i] for p in parts]) for i in range(4))


def _shell_intensities(phase, dmin: float, hi: float, lo: float, *, last: bool):
    """:func:`_line_intensities`' rows with ``lo ≤ d < hi`` (``d ≥ lo`` less roundoff for the last)."""
    from ...model.forward import compile_model
    from ...params.vector import ParameterTable
    from ...schemas.instrument import Instrument
    from ...schemas.pattern import PatternData
    from ...schemas.structure import Structure

    wavelength = min(1.0, dmin)
    tt_max = 2.0 * np.degrees(np.arcsin(wavelength / (2.0 * lo))) + 1.0
    # 1° at 1 Å, the same largest d at every shorter wavelength
    tt_min = 2.0 * np.degrees(np.arcsin(wavelength * np.sin(np.radians(0.5))))
    if np.isfinite(hi):
        tt_min = max(tt_min, 2.0 * np.degrees(np.arcsin(wavelength / (2.0 * hi))) - 1.0)
    grid = np.linspace(tt_min, tt_max, 16).tolist()
    structure = Structure(phases=[phase])
    instrument = Instrument.constant_wavelength_neutron(wavelength)
    model = compile_model(structure, instrument,
                          PatternData(two_theta=grid, intensity=[0.0] * len(grid)))
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())
    cp = model.phases[0]
    cell = tuple(values[f"phases.0.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    d = np.asarray(cp.reflections.d, dtype=np.float64)
    m = np.asarray(cp.reflections.multiplicity, dtype=np.float64)
    nuclear = m * np.asarray(model._nuclear_f2(0, d, values, cell), dtype=np.float64)
    magnetic = model._magnetic_f2(0, d, values, cell)
    magnetic = (np.zeros_like(nuclear) if magnetic is None
                else m * np.asarray(magnetic, dtype=np.float64))
    keep = (d >= lo * (1.0 - _SAME_D)) if last else (d >= lo)
    keep &= d < hi
    hkl = np.asarray(cp.reflections.hkl)
    return d[keep], hkl[keep], nuclear[keep], magnetic[keep]


def _lines(d_a: np.ndarray, d_b: np.ndarray):
    """One index per powder line for each of two d lists, over their union."""
    union = np.sort(np.concatenate([d_a, d_b]))
    if len(union) == 0:
        return np.zeros(0, int), np.zeros(0, int), 0
    starts = np.concatenate([[True], np.diff(union) > _SAME_D * union[1:]])
    heads = union[starts]

    def index(d):
        return np.searchsorted(heads, d * (1.0 + _SAME_D), side="right") - 1

    return index(d_a), index(d_b), len(heads)


def _in_phase_intensities(p1) -> tuple[float, float]:
    """(Σ occ·|b|)² and p²·(Σ occ·|m|)² over the P 1 list, in fm²: every atom of
    the cell, and every moment, scattering in phase.  Round-off in |F|² is
    measured from these.

    Amplitudes that cancel on one site leave round-off, 1e-16 of the whole, and
    the strongest line is then no scale to judge a difference by: two equal
    ions at +m and −m, or a null-scattering mix, differ from their own P 1
    list by up to 100 % of it.
    """
    from ..neutron import b_coh
    from .operators import moment_magnitude
    from .scattering import P_MAGNETIC_FM

    cell = p1.cell.lengths_angles()
    nuclear = sum(a.occ.value * abs(b_coh(a.species)) for a in p1.atoms)
    magnetic = P_MAGNETIC_FM * sum(
        a.occ.value * moment_magnitude(a.moment.values(), cell)
        for a in p1.atoms if a.moment is not None)
    return nuclear ** 2, magnetic ** 2


def _p1_mismatch(phase, snapped, p1, prefix: str, dmin: float) -> Diagnostic | None:
    edges = _shell_edges(p1, dmin)
    d_s, hkl_s, n_s, m_s = _line_intensities(snapped, dmin, edges)
    d_p, _hkl_p, n_p, m_p = _line_intensities(p1, dmin, edges)
    i_s, i_p, n_lines = _lines(d_s, d_p)
    worst = []
    nuclear, magnetic = _in_phase_intensities(p1)
    for name, ys, yp, whole in (("|F_N|²", n_s, n_p, nuclear),
                                ("p²|F_⊥|²", m_s, m_p, magnetic)):
        line_s = np.zeros(n_lines)
        line_p = np.zeros(n_lines)
        np.add.at(line_s, i_s, ys)
        np.add.at(line_p, i_p, yp)
        scale = max(float(np.max(line_s, initial=0.0)),
                    float(np.max(line_p, initial=0.0)))
        if scale == 0.0:
            continue
        cancelled = scale < P1_CHECK_REL_TOL * whole
        if cancelled:
            scale = P1_CHECK_REL_TOL * whole
        gap = np.abs(line_s - line_p) / scale
        k = int(np.argmax(gap))
        if gap[k] > P1_CHECK_REL_TOL:
            heads = np.full(n_lines, np.nan)
            heads[i_p] = d_p
            heads[i_s] = d_s
            listed = [tuple(int(c) for c in h) for h, j in zip(hkl_s, i_s, strict=True)
                      if j == k]
            worst.append((float(gap[k]), name, float(heads[k]),
                          float(line_s[k]), float(line_p[k]), listed, cancelled))
    if not worst:
        return None
    worst.sort(reverse=True)
    gap, name, d, sym, p1_sum, listed, _ = worst[0]
    terms = " and ".join(
        f"{w[1]} by {w[0]:.1e} of "
        + (f"{P1_CHECK_REL_TOL:g} of its in-phase intensity (its amplitudes cancel)"
           if w[6] else "the strongest line")
        for w in sorted(worst, key=lambda w: w[1]))
    row = (f"listed there as ({' '.join(map(str, listed[0]))})" if listed
           else "where the symmetric phase lists no reflection")
    return Diagnostic(
        level="error", code="MAGNETIC_P1_MISMATCH",
        message=(
            f"phase {phase.name!r}: the forward model's intensities of the "
            f"symmetric phase and of its P 1 restatement differ, {terms} "
            f"(to d = {dmin:g} Å); the largest gap "
            f"is in {name} at d = {d:.4f} Å, {row}: {sym:.4g} against "
            f"{p1_sum:.4g} fm² summed over the line."),
        where=[prefix],
        suggestion=(
            "Do not fit or export this phase until the cause is found: the two "
            "statements are one structure, so one side's bookkeeping is wrong. "
            "restate_in_p1() gives the every-atom list to compare by hand, and "
            f"a file that reads this way is worth an issue at {REPO_URL}/issues."),
        value=gap)


def _untabulated_species(phase) -> list[str]:
    """The species of ``phase``'s atoms with no tabulated neutron scattering length.

    The forward model of the comparison needs one per atom.  A label it cannot
    read at all is not listed: that is the forward model's own refusal and
    reaches the caller as it always did.
    """
    from ..neutron import b_coh, normalize_species

    out: list[str] = []
    for atom in phase.atoms:
        try:
            key = normalize_species(atom.species)
        except KeyError:
            continue        # reads as no species at all: the forward model's refusal
        try:
            b_coh(key)
        except KeyError:
            if atom.species not in out:
                out.append(atom.species)
    return out


def _skipped(phase, species: list[str], prefix: str) -> Diagnostic:
    named = ", ".join(repr(sp) for sp in species)
    return Diagnostic(
        level="info", code="MAGNETIC_P1_CHECK_SKIPPED",
        message=(
            f"phase {phase.name!r}: the comparison with its P 1 restatement was "
            f"not run, since no neutron scattering length is tabulated for "
            f"{named} (Sears 1992) and the forward model needs one per atom; "
            f"the overlap test was run, and MAGNETIC_SITES_OVERLAP says what it "
            f"finds."),
        where=[prefix],
        suggestion=(
            "Nothing was found wrong. The comparison needs a length for every "
            "atom: to have it, run it on a copy of the phase with a tabulated "
            "element on that site, and keep the phase as it is."),
        value=None)


def _overlap(phase, snapped, p1, prefix: str) -> Diagnostic | None:
    """Atoms of the cell that cannot all be present at once.

    Two tests, both necessary conditions for a real crystal.  A *pair* closer
    than :data:`OVERLAP_DISTANCE` cannot hold two atoms at once, so its
    occupancies sum to at most one.  Neither can any *group* of atoms all
    within that distance of one another, and the atoms within half the
    distance of one atom are such a group (each two are at most the distance
    apart), so their occupancies sum to at most one as well: five half atoms
    within 0.1 Å pass every pair and fail here.  Atoms merely in a chain, each
    near the next, are no such group and are not judged.
    """
    import gemmi
    from scipy.spatial import cKDTree

    from ..cif import OCCUPANCY_TOLERANCE
    from ..structure_factor import select_orbit_ops
    from ..symmetry import resolve_group

    atoms = p1.atoms
    if len(atoms) < 2:
        return None
    # which listed site each P 1 atom is an image of: restate_phase_in_p1
    # lists each site's images in order, one per operation of its subset
    sg = resolve_group(snapped.space_group, snapped.symmetry_operations)
    owner = np.concatenate([
        np.full(len(select_orbit_ops(sg, np.array([a.x.value, a.y.value, a.z.value]))[0]), j)
        for j, a in enumerate(snapped.atoms)])
    frac = np.array([[a.x.value, a.y.value, a.z.value] for a in atoms], dtype=np.float64)
    occ = np.array([a.occ.value for a in atoms], dtype=np.float64)
    orth = np.asarray(gemmi.UnitCell(*p1.cell.lengths_angles()).orth.mat, dtype=np.float64)
    shifts = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1)
                       for k in (-1, 0, 1)], dtype=np.float64)
    images = (frac[None, :, :] + shifts[:, None, :]).reshape(-1, 3) @ orth.T
    tree = cKDTree(images)
    centre = frac @ orth.T
    limit = 1.0 + OCCUPANCY_TOLERANCE
    found: list[tuple[float, float, list[int]]] = []   # (distance, occupancy, atoms)
    for i, near in enumerate(tree.query_ball_point(centre, OVERLAP_DISTANCE)):
        dist = {flat % len(atoms): float(np.linalg.norm(images[flat] - centre[i]))
                for flat in near if flat % len(atoms) != i}
        for j, d in dist.items():
            if j > i and occ[i] + occ[j] > limit:
                found.append((d, float(occ[i] + occ[j]), [i, j]))
        ball = [j for j, d in dist.items() if d <= OVERLAP_DISTANCE / 2]
        if len(ball) > 1 and occ[i] + occ[ball].sum() > limit:
            found.append((max(dist[j] for j in ball), float(occ[i] + occ[ball].sum()),
                          [i, *ball]))
    if not found:
        return None
    found.sort(key=lambda f: (f[0], -f[1]))
    dist, total, members = found[0]
    sites = sorted({int(owner[k]) for _, _, group in found for k in group})
    labels = [phase.atoms[s].label for s in sites]
    names = ", ".join(atoms[k].label for k in members)
    return Diagnostic(
        level="warning", code="MAGNETIC_SITES_OVERLAP",
        message=(
            f"phase {phase.name!r}: atoms of the cell from site(s) "
            f"{', '.join(labels)} lie within {OVERLAP_DISTANCE:g} Å of one another "
            f"with occupancies summing above 1; the closest group is {names}, "
            f"within {dist:.4f} Å, at summed occupancy {total:.3g}. Every one of "
            f"them is counted in every structure factor."),
        where=[_atom_paths.under(prefix, phase.atoms, s) for s in sites],
        suggestion=(
            "Check these sites against the source: one orbit is listed twice "
            "(remove the copy), or the sites share a position (state their "
            "occupancies so they sum to at most 1), or a site that overlaps its own "
            "image belongs on the special position beside it (move it there) or is "
            "split about it (lower its occupancy so its images sum to at most 1)."),
        value=dist)
