"""The named ↔ flat-vector translation layer.

Compiles a (Structure, Instrument) pair into:

* an ordered table of every :class:`Parameter` with a stable dot-separated
  path (``phases.0.cell.a``, ``instrument.profile.w``,
  ``instrument.background.c2`` …);
* an affine constraint block **p_phys = C·p_free + d** (sparse C, rebuilt at
  every stage boundary, constant during a least-squares run — a constant
  matmul stays exact under the future autodiff backends).  Crystal-system
  cell ties are the identity-row special case; Wyckoff site constraints
  (``crystallography.wyckoff``) supply general rows;
* the mapping between the free vector θ (what the optimiser sees, each
  column in its parameter's own units since WP-1938) and the full physical
  value dict consumed by the forward model;
* zero or more **derived blocks** (``params.derived``, WP-1804) applied after
  the affine matmul: closed-form nonlinear maps onto locked rows, a rigid
  body's atoms being the case they exist for.  "Constant during a run" is a
  property of the affine rows only; every reader that needs ∂p/∂θ takes
  :meth:`ParameterTable.local_jacobian`, and every reader of *which* rows a
  column reaches takes :meth:`ParameterTable.reach_block`.  Both are C itself
  on a table that declares no block.

The decode path is plain float/array arithmetic on a pre-built sparse
matrix — no pydantic objects are touched per iteration.
"""

from __future__ import annotations

import fnmatch
import math
import re
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import Literal

import numpy as np
from pydantic import ValidationError
from scipy import sparse

from .. import _atom_paths
from ..crystallography.adp import U_NAMES
from ..crystallography.fragments import ZMATRIX_ANGLE_EDGE, ZMATRIX_R_FLOOR
from ..crystallography.magnetic.moments import (
    canonical_dofs,
    dofs_from_moment,
    dofs_in_frame,
    moment_frame,
    moment_from_dofs,
    wrap_angle,
)
from ..crystallography.spherical_harmonics import lowest_order as lowest_texture_order
from ..crystallography.spherical_harmonics import texture_names
from ..crystallography.stephens import S_NAMES, isotropic_coefficients, strain_basis
from ..crystallography.symmetry import (
    cell_constraints,
    check_cell_angles,
    check_cell_ties,
    resolve_group,
    rotation_matrices,
    site_orbit,
)
from ..crystallography.twins import (
    body_sites_kept,
    coordinate_snapshot,
    keeps_landed_tensor,
)
from ..crystallography.wyckoff import (
    adp_basis,
    adp_projection,
    axial_basis,
    coordinate_basis,
    floating_origin_basis,
    stabilizer_rotations,
)
from ..optimize import lapack
from ..optimize.statistics import DiscardedSubspace
from ..schemas.common import Parameter, combined_setting
from ..schemas.instrument import (
    CAPILLARY_OFFSETS,
    COMPONENT_FIELDS,
    TOF_CONSTANTS,
    BackgroundFixedPlusChebyshev,
    BackgroundManual,
    BackgroundPSpline,
    Instrument,
    ProfileTOF,
)
from ..schemas.modulation import component_parameters
from ..schemas.structure import (
    BANK_SIZE_UNITS,
    MOMENT_COMPONENTS,
    SCAN_SIZE_UNITS,
    Structure,
    _parent_records_disagree,
    zmatrix_template,
)
from .derived import DerivedBlock

#: Dot-path suffix of a source line's wavelength row.  One authority for the
#: spelling, since three places test for it: the collector, the freedom check
#: below and the ``WAVELENGTH_CALIBRATION`` diagnostic in ``refine.py`` (shared
#: with the joint path in ``joint.py``).
WAVELENGTH_SUFFIX = ".wavelength"

#: The largest esd whose square is still a double (≈ 1.3e+154).  Past it a
#: physical esd is read as unmeasured, as an infinite one is (WP-1463,
#: ``ParameterTable._phys_sigma_free``).
_SIGMA_MAX = float(np.sqrt(np.finfo(np.float64).max))

#: How far a moment frame (orthonormal rows, entries of order one) may move
#: between stages before :meth:`ParameterTable.reframe_moments` rebuilds it
#: (or :meth:`ParameterTable.pull_moment_frames` takes a model's).
#: Above roundoff and far below anything a fit could see: a frame moved by
#: 1e-12 moves the moment by 1e-12 of its modulus.
_MOMENT_REFRAME_TOL = 1e-12

#: The exact invariance test of :meth:`ParameterTable._refuse_body_off_its_sites`,
#: in units of ``symmetry.SITE_TOL``.  For an operation fixing both a body atom
#: and its origin (mod the lattice), R(p − o) − (p − o) is a lattice vector
#: plus the two positions' residuals from their sites, each at most SITE_TOL
#: per component for an operation ``site_orbit``'s step 1 admitted and at most
#: 3 × SITE_TOL for one the snap added.  Taking the larger, the two positions
#: miss by at most 6 × SITE_TOL on the atom's own element (the step-1 case is
#: 2 ×, attained and never exceeded on 25 site pairs in 17 groups); on an
#: element a lattice vector away the miss is at least 1 − 6 × SITE_TOL.  Any
#: factor from 6 to 1/SITE_TOL − 6 refuses the same inputs; 8 keeps a
#: factor-of-two margin over 6, so float rounding there cannot decide.
_BODY_SITE_MISS_FACTOR = 8.0

#: How far (child fractions) a stored coordinate of an atom a distortion mode
#: moves may sit from ``base + Σ A·v`` before it counts as edited by hand
#: (WP-1419).  The write-back stores exactly what the rows compute, so a fitted
#: model differs by round-off only (the affine row's own sum against a numpy
#: sum, 1e-16 here); anything past this bound was edited, and silently moving
#: it back would undo the edit without a word, so the table refuses it naming
#: the coordinate (``RIGID_BODY_DRIFT_TOL``'s rule for a body atom).
DISTORTION_DRIFT_TOL = 1e-9

#: How far (relative to the vector's own size) a mode vector may leave its
#: atom's site-symmetry subspace, R·v = v for every rotation of the site's
#: stabiliser, before the mode is refused (WP-1419).  Linear-algebra round-off:
#: the vectors are averages of permutation-times-rotation matrices, so a true
#: zero sits at 1e-15 and a vector the site forbids is O(1) off.
DISTORTION_SITE_TOL = 1e-8


def _is_wavelength(path: str) -> bool:
    return (path.startswith("instrument.source.lines.")
            and path.endswith(WAVELENGTH_SUFFIX))


#: The cell lengths, the rows a d scale lives in.  An angle scales nothing,
#: so a held angle pins nothing (WP-2148): only held lengths do.
_CELL_LENGTHS = ("a", "b", "c")


def _cell_length_phase(path: str) -> str | None:
    """The phase index segment of a cell-length path, or ``None``."""
    parts = path.split(".")
    if (len(parts) == 4 and parts[0] == "phases" and parts[2] == "cell"
            and parts[3] in _CELL_LENGTHS):
        return parts[1]
    return None


def wavelength_pins(wavelength_held: list[bool],
                    cells: list[Mapping[object, str | None]],
                    columns: list[object] | None = None) -> list[str | None]:
    """Per pattern, what pins its d scale, or ``None``: the first of
    :func:`wavelength_pin_sets`, which holds the rule."""
    return [pins[0] if pins else None
            for pins in wavelength_pin_sets(wavelength_held, cells, columns)]


def linked_patterns(cells: Sequence[Collection[object]],
                    columns: Sequence[object]) -> list[int]:
    """Per pattern, the first pattern of the set it is linked to: patterns that
    share a cell, or one wavelength, share one d scale."""
    first = list(range(len(cells)))
    for h in range(len(cells)):
        for k in range(h):
            if columns[h] == columns[k] or not set(cells[h]).isdisjoint(cells[k]):
                old, new = sorted((first[h], first[k]), reverse=True)
                first = [new if f == old else f for f in first]
    return first


def wavelength_pin_sets(wavelength_held: list[bool],
                        cells: list[Mapping[object, str | None]],
                        columns: list[object] | None = None,
                        blocked: Sequence[bool] = (),
                        held_despite: bool = True,
                        ) -> list[tuple[str, ...]]:
    """Per pattern, everything that pins its d scale — the wavelength fence's one rule.

    A powder pattern measures d = λ/(2 sin θ), so scaling a pattern's λ and
    every cell length that pattern sees by one factor leaves every computed
    position unchanged.  That direction is broken by anything in it that
    cannot move: a **held wavelength**, or the **cell the caller fixed of a
    phase in the pattern** — a certified standard in the mixture, which is how
    a wavelength is calibrated (WP-2148, issue #1550).  A cell carries the
    scale from one pattern to every other that shares it, so the rule is
    connectivity (:func:`linked_patterns`): a pattern's scale is pinned when
    the set it is linked to contains a pin.

    ``wavelength_held[h]`` says pattern *h* has a held wavelength.
    ``cells[h]`` maps a key per phase in pattern *h* (the same key wherever
    the cell is shared) to a length path of
    that phase's cell when the cell pins the scale, or ``None`` when it does
    not (:meth:`ParameterTable.cell_pins`: it moves, or it is fixed and nobody
    said so).  The answer per pattern is every pin its set reaches — the cell
    length paths first, the more specific answer, then ``"pattern.{k}"`` for a
    held wavelength of pattern *k* — and empty where nothing pins it.
    ``columns[h]`` keys pattern *h*'s wavelength column, the same key where one
    wavelength is shared.  Omitted, each pattern has its own.

    **A pin breaks the flat direction and says nothing of a wrong answer.**
    ``blocked[h]`` says something in pattern *h* stays put at a value nobody
    vouches for (:meth:`ParameterTable.wavelength_blocks`).  Every row free
    beside it takes on its error and hands it on, by whatever route, so a fixed
    cell pins no pattern of that set.  A held wavelength still does where
    ``held_despite`` says the fit is one the count of WP-1134 admits.

    One pattern is the case ``ParameterTable`` asks; N sharing one free cell
    with one λ held is the "N − 1 free" count this replaces; a per-pattern
    free cell is a set of its own, refused unless its own phases pin it.
    """
    columns = list(range(len(cells))) if columns is None else columns
    first = linked_patterns(cells, columns)
    shut = {f for f, b in zip(first, blocked, strict=False) if b}
    out: dict[int, tuple[str, ...]] = {}
    for f in set(first):
        own = [h for h, g in enumerate(first) if g == f]
        by_cell: dict[object, str] = {}
        by_wave: dict[object, str] = {}
        for h in own:
            for key, path in cells[h].items():
                if path is not None:
                    by_cell.setdefault(key, path)
            if wavelength_held[h]:
                by_wave.setdefault(columns[h], f"pattern.{h}")
        out[f] = (*(() if f in shut else by_cell.values()),
                  *(by_wave.values() if f not in shut or held_despite else ()))
    return [out[f] for f in first]


#: why a standard's fixed cell does not free λ beside an undecided cell, said
#: by the refusals and by ``WAVELENGTH_NOT_FREED``
_BESIDE_A_STANDARD = (
    "beside a cell you fixed, a wavelength refines only where every other cell in "
    "the pattern is free or fixed by you too, and nothing an earlier stage refined "
    "is fixed, because it takes on the error of what stays put")

#: why it does not in a joint fit with a time-of-flight bank
BESIDE_A_BANK = (
    "in a joint fit with a time-of-flight bank a wavelength refines only against "
    "another pattern whose wavelength is held, and a cell you fixed is not enough: "
    "the bank's calibration and line shape take on any error in it and hand it on.  "
    "Fit the constant-wavelength patterns without the bank to calibrate the "
    "wavelength, then keep it fixed here")


#: how :func:`check_wavelength_freedom` opens its last remedy beside a standard,
#: which a joint fit ends by the call that unsets a wavelength set to refine
OR_FIX_WAVELENGTH = "Or fix the wavelength"


def check_wavelength_freedom(unpinned: list[str], n_wavelengths: int,
                             n_patterns: int, *,
                             cell_shared: bool = True,
                             notes: Iterable[str] = (),
                             blocked: Collection[str] = (),
                             bank: bool = False) -> None:
    """Refuse the free wavelengths whose d scale nothing pins.  Six wordings.

    ``unpinned`` are the free wavelength paths :func:`wavelength_pins` left
    without a pin, spelled as the caller's own surface spells them;
    ``n_wavelengths`` is how many wavelengths the whole problem could free (a
    shared one counts once, and a secondary line's, locked to line 0, not at
    all) and ``n_patterns`` how many patterns it stacks.  Which of them is refused is
    the pin rule's answer; this function only says why, in the case's words.

    A powder pattern measures d = λ/(2 sin θ), which fixes only the *product*
    λ·(1/d) — so for **one** pattern a free λ beside a free cell is a flat
    direction, exactly, unless a phase with a held cell is in the pattern.
    Across **N** patterns of one specimen sharing one cell the degeneracy
    breaks: holding one λ pins the cell's scale, and the remaining N − 1 are
    then over-determined by that shared cell and genuinely measurable.  Holding
    *all* of them instead forces every monochromator's calibration error into
    the shared cell; freeing all of them restores the flat direction, unless a
    held standard's cell pins it (WP-2148).

    **With no cell fixed by the caller, the shared cell is the whole
    mechanism, so it is part of the rule**:

        a free wavelength requires its pattern's cell to be *shared* with at
        least one pattern whose wavelength is held.

    "Exactly one held, at most N − 1 free" is that statement's special case
    when every pattern shares one cell, which is the default
    (a joint call's :class:`~rietx.schemas.declaration.Declaration` shares
    everything that is not ``instrument.*`` or ``*.scale``).  Un-share the cell — a legitimate thing to
    want, when two patterns are two preparations — and the degeneracy of a
    single-pattern fit is back inside the joint one, per pattern, which is
    why ``cell_shared=False`` refuses every free λ with no fixed standard in
    its own pattern rather than letting the fit wander.

    **Which one to hold is not arbitrary**: hold the wavelength of the
    pattern that determines the cell.  On a synchrotron-plus-neutron pair
    that is the synchrotron — its wavelength calibration is the better known
    *and* its angular resolution makes its cell the better determined — and the
    neutron wavelengths then refine against a cell the X-ray data has pinned.
    A standard whose cell the caller fixed is the other way to measure a
    monochromator's calibration.

    This is :class:`~rietx.schemas.instrument.EmissionLine`'s weight convention
    one rank up — one member of a set pinned to fix a scale the data cannot
    set, the rest free — and the same argument fixes *where* each is enforced.
    A line weight's scale lives inside one source, so line 0 can be locked in
    the collector.  A wavelength's scale lives in the *cell*, which is shared
    across instruments, so no single instrument can see the set and the check
    has to sit at the two constructors that see it: :class:`ParameterTable`
    (which sees one instrument, hence always the N = 1 case) and
    :class:`~rietx.params.multi.MultiParameterTable` (which sees all of them).
    That is why this is a function and not a validator on ``EmissionLine``.

    ``cell_shared`` picks the wording only: with a per-pattern cell no other
    pattern's held λ can reach this one, which is the remedy to name.
    ``notes`` are :meth:`ParameterTable.unpinned_notes`' sentences for the
    patterns refused: why each cell that stays put there pins nothing.
    ``blocked`` are those of ``unpinned`` with a standard's cell in reach, which
    something undecided keeps from serving
    (:meth:`ParameterTable.wavelength_blocks`), or a time-of-flight ``bank`` does.

    **Scope: constant-wavelength only.**  Its time-of-flight form, a bank's
    DIFC against the shared cell, is
    :func:`rietx.params.multi.check_calibration_freedom` (T-5b).
    """
    if not unpinned:
        return
    said = "".join(f"  {n}" for n in dict.fromkeys(notes))
    if blocked:
        because = f"{BESIDE_A_BANK}." if bank else f"{_BESIDE_A_STANDARD}.{said}"
        raise ValueError(
            f"{', '.join(sorted(blocked))} cannot vary: {because}  "
            f"{OR_FIX_WAVELENGTH}{'' if len(blocked) == 1 else 's'}.")
    if n_patterns < 2:
        raise ValueError(
            f"{unpinned[0]} cannot vary in a single-pattern fit with no "
            "phase's cell held: d = λ/(2 sin θ) fixes only the product, so a "
            "free wavelength beside free cells is an exactly flat direction.  "
            "Hold the cell of a standard in the pattern (how a wavelength is "
            "calibrated), or fit several patterns of one specimen sharing "
            "one cell (rietx.refine_joint), where one wavelength is held and "
            f"the rest are free.{said}")
    if not cell_shared:
        raise ValueError(
            f"{unpinned[0]} cannot vary while the cell is per-pattern and "
            "no phase in its pattern has its whole cell held: λ is measurable only "
            "against a cell something has pinned, and a pattern with its own "
            "free cell is back in the single-pattern degeneracy — inside a "
            "joint fit, where it looks solved.  Share the cell (the default "
            f"does), hold a standard's cell, or hold every wavelength.{said}")
    if len(unpinned) < n_wavelengths:
        # some other λ is held or pinned, and no free cell carries it here:
        # the count is not what is wrong, so it is not what is said
        raise ValueError(
            f"{', '.join(sorted(unpinned))} cannot vary: no phase in its pattern "
            "has its whole cell held, and no free cell links it to a pattern "
            "whose scale is pinned, so λ and the cells it sees scale together, "
            "an exactly flat direction.  (In a Rietveld fit, a phase whose scale is "
            "fixed at 0 is not in a pattern: it pins and links nothing there.)  Hold "
            f"that wavelength, or hold the cell of a standard in its pattern.{said}")
    raise ValueError(
        f"{len(unpinned)} of {n_wavelengths} wavelengths are free; hold one.  "
        "Or hold the cell of a standard in the mixture.  Across "
        f"{n_patterns} "
        "patterns of one specimen the shared cell makes N − 1 wavelengths "
        "measurable, but only because something held pins the cell's scale — "
        "free every wavelength beside every cell and the flat direction of a "
        f"single-pattern fit is back.  Hold {sorted(unpinned)[0]}"
        + (" (the convention is to hold the best-calibrated pattern's) and "
           "leave the others free" if n_wavelengths > 1 else "") + f".{said}")


def background_parameters(bkg) -> list[tuple[str, Parameter]]:
    """(sub-path, Parameter) pairs for any background model, in design order.

    Design order is what the name says: ``compile_model`` builds the linear
    block's rows in this order, so ``scale`` comes after the Chebyshev
    coefficients here because its row is appended after theirs — the
    ``air`` term's arrangement one member over, and for the same reason.
    """
    if isinstance(bkg, BackgroundPSpline):
        out = [(f"c{n}", p) for n, p in enumerate(bkg.coefficients)]
        if bkg.air_scatter is not None:  # absent is no term, not a zero one
            out.append(("air", bkg.air_scatter))
        return out
    if isinstance(bkg, BackgroundFixedPlusChebyshev):
        out = [(f"c{n}", p) for n, p in enumerate(bkg.chebyshev.coefficients)]
        out.append(("scale", bkg.scale))
        return out
    if isinstance(bkg, BackgroundManual):
        # a height per placed point, named for what it is rather than as a
        # coefficient (WP-2382's ruling on the kind's names)
        return [(f"h{n}", p) for n, p in enumerate(bkg.heights)]
    return [(f"c{n}", p) for n, p in enumerate(bkg.coefficients)]


def tof_source_parameters(source) -> list[tuple[str, Parameter]]:
    """(sub-path, Parameter) pairs for a ``neutron_tof`` bank, or [].

    The third member of the :func:`roughness_parameters` /
    :func:`extra_component_parameters` family, and here for exactly their
    reason: the collector and :meth:`ParameterTable.apply_to_models` must walk
    one list, or a value written into θ is silently dropped at the next
    rebuild — the half-wired-parameter failure this module's docstring names.

    :data:`~rietx.schemas.instrument.TOF_CONSTANTS` under ``instrument.source.``
    (``difc``, ``difa``, ``tzero``, ``difb``, the four-term flight-time
    relation), then :class:`ProfileTOF`'s ten coefficients under
    ``instrument.source.profile_tof.``, then the incident spectrum's.  The name
    lists are **read off their own authority** — the constants tuple the schema
    validator uses, and the pydantic field order of ``ProfileTOF`` — rather
    than typed here, so a coefficient added to the container reaches the table
    without a second edit.

    ``[]`` for every constant-wavelength source, so a table built from one is
    byte-for-byte the table it was.
    """
    if getattr(source, "kind", None) != "neutron_tof":
        return []
    return ([(name, getattr(source, name)) for name in TOF_CONSTANTS]
            + [(f"profile_tof.{name}", getattr(source.profile_tof, name))
               for name in ProfileTOF.model_fields]
            + incident_spectrum_parameters(source.incident_spectrum))


def incident_spectrum_parameters(spectrum) -> list[tuple[str, Parameter]]:
    """(sub-path, Parameter) pairs for the incident spectrum, or [].

    **Numbered from 1, as the manual numbers them.**  GSAS calls the
    coefficients P₁…P_N (Larson & Von Dreele, 2004, LAUR 86-748, GSAS Technical
    Manual p. 128-129) and the file writes them in that order, so the path is
    ``…incident_spectrum.p1``.  The background's ``c0`` is 0-based because its
    T₀ genuinely is the zeroth Chebyshev term; here a 0-based path would put an
    off-by-one between a parameter's name and the manual a reader is holding.

    ``[]`` when the bank declares ``ITYP 0`` — no coefficients, no rows — which
    is the default.
    """
    return [(f"incident_spectrum.p{i}", p)
            for i, p in enumerate(spectrum.coefficients, start=1)]


#: The constant-wavelength instrument rows a ``neutron_tof`` bank **does not
#: carry** (yue-here/rietx issue #442), each beside the bank's own row that
#: plays its part.  A bank has widths, a zero and a position calibration, under
#: other names: ``instrument.source.profile_tof.*`` for the Caglioti terms,
#: ``instrument.source.tzero`` for the degree ``zero_shift``, and
#: ``instrument.source.difc``/``difa`` for the two 2θ position aberrations.
#: Registering the constant-wavelength rows force-fixed would make a glob like
#: ``instrument.profile.*`` *match* on a bank and free nothing — silent under
#: ``MultiParameterTable.unreached_patterns``' "matched, not freed" rule, which
#: is right for a row with nothing to refine (a capillary's
#: ``sample_displacement``) and wrong for one whose role the bank fills under
#: another name.  Absent, the glob matches nothing on the bank and the
#: existing ``STAGE_FREED_NOTHING`` says so, with no new rule.  The geometry
#: rows with nothing to refine on a bank (axial divergence, the capillary
#: offsets) stay registered and force-fixed, which is the capillary case.
BANK_ABSENT_PATHS: tuple[str, ...] = (
    "instrument.zero_shift",
    "instrument.geometry.sample_displacement",
    "instrument.geometry.sample_transparency",
    *(f"instrument.profile.{name}" for name in ("u", "v", "w", "x", "y")),
)

#: Where a bank keeps those roles, for each message that must say so.
BANK_ROLES = ("widths in instrument.source.profile_tof.*, the zero in "
              "instrument.source.tzero, the position calibration in "
              "instrument.source.difc/difa")


# ``BANK_SIZE_UNITS`` (imported above, defined beside the fields in
# ``schemas.structure``) is the unit a ``neutron_tof`` table registers each
# sample **size** width in, and the unit :meth:`ParameterTable.apply_to_models`
# writes back on the parameter: the schema's ``deg`` and ``deg^2`` are the
# constant-wavelength reading, (180/π)·K·λ/L; a white beam has no λ, so on a
# bank ``lor_size`` holds K/L in Å⁻¹ and ``gauss_size`` its square
# (``model.forward_tof.sample_broadening_terms``).  The strain pair is
# λ-free and keeps the schema's unit on both arms (#1548 review, item 12).


#: a rigid body's rotation rows and torsion rows, whose setting is a plain
#: field on the body rather than a ``Parameter`` (WP-2341)
_ROTATION_PATH = re.compile(r"^phases\.(?P<ip>\d+)\.rigid_bodies\.(?P<b>\d+)\.rotation\.\d+$")
_TWIST_PATH = re.compile(
    r"^phases\.(?P<ip>\d+)\.rigid_bodies\.(?P<b>\d+)\.torsions\.(?P<t>\d+)\.twist$")


def _bank_absent(instrument: Instrument, path: str) -> bool:
    """Whether ``path`` is one of :data:`BANK_ABSENT_PATHS` on a bank."""
    return (instrument.source.kind == "neutron_tof"
            and path in BANK_ABSENT_PATHS)


def extra_component_parameters(components) -> list[tuple[str, Parameter]]:
    """(sub-path, Parameter) pairs for ``Instrument.extra_components``, or [].

    Shared by the collector and by :meth:`ParameterTable.apply_to_models` for
    the reason :func:`roughness_parameters` is — a parameter registered in one
    and forgotten in the other silently loses its refined value at the next
    stage's recompile, which has bitten this file before.  ``[]`` for the empty
    list, so a table built from an instrument that declares no component is
    byte-for-byte the pre-``extra_components`` table.

    The index comes first (``0.position``, not ``position.0``) so the component,
    not the field, is the thing a path prefix names, and so a plan can free one
    declared component (``instrument.extra_components.0.*``) without touching
    the others.

    **Member-agnostic by dispatch, never by ``isinstance``.**  Which fields a
    member refines is read from :data:`~rietx.schemas.instrument.COMPONENT_FIELDS`
    keyed by its ``kind`` — clause 4 of the member contract, whose whole point is
    that this function and ``apply_to_models`` cannot be grown out of step.  A
    ladder here would be a second ladder there, and the failure is silent.
    """
    return [(f"{i}.{name}", getattr(comp, name))
            for i, comp in enumerate(components)
            for name in COMPONENT_FIELDS[comp.kind]]


#: The monochromator box's coefficients (WP-2324), in path order.
BOX_PARAMETERS: tuple[str, ...] = ("box_a", "box_b")


def box_parameters(profile) -> list[tuple[str, Parameter]]:
    """(name, Parameter) for each monochromator-box coefficient the profile
    declares, or [] (WP-2324).

    Shared by the collector and by :meth:`ParameterTable.apply_to_models` for
    the reason :func:`roughness_parameters` is.  An undeclared coefficient is
    skipped rather than added locked, so a table built from a profile without
    the term is byte-for-byte the table built before it.
    """
    return [(name, p) for name in BOX_PARAMETERS
            if (p := getattr(profile, name, None)) is not None]


def roughness_parameters(rough) -> list[tuple[str, Parameter]]:
    """(sub-path, Parameter) pairs for a surface-roughness block, or [].

    Shared by the collector and by :meth:`ParameterTable.apply_to_models` on
    purpose: a parameter registered in one and forgotten in the other silently
    loses its refined value at the next stage's recompile, which has bitten this
    file before (see the coordinate write-back comment below).  One source of
    truth for the field names makes that class of bug unrepresentable.

    The sub-path is the model's own field name, so the ``kind`` is legible
    straight from the dot-path (``…surface_roughness.b`` vs
    ``…surface_roughness.tau``) and a glob over
    ``instrument.geometry.surface_roughness.*`` frees whichever model is
    attached without the stage plan having to know which one it is.
    """
    if rough is None:
        return []
    return [(name, getattr(rough, name)) for name in type(rough).model_fields
            if name != "kind"]


@dataclass(frozen=True)
class AffineTie:
    """Declares one physical parameter as an affine function of others.

    value(path) = Σ coeff · value(source path) + const.  Sources may
    themselves be tied (chains are flattened at rebuild); cycles are an
    error.  :meth:`identity` gives the b ← a cell-tie special case.
    """

    terms: tuple[tuple[str, float], ...]
    const: float = 0.0

    @classmethod
    def identity(cls, source: str) -> "AffineTie":
        return cls(terms=((source, 1.0),))


@dataclass
class Entry:
    """One row of the internal free-parameter vector — ``.value`` is the number.

    Public callers want the mirror instead:
    ``rietx.ParameterRow``/``Refinement.parameters()``, which adds the esd a
    completed fit measured and every held row this internal table drops.
    """

    path: str
    value: float
    vary: bool
    lo: float
    hi: float
    tie: AffineTie | None = None  # affine dependence on other entries
    locked: bool = False  # structurally fixed: set_vary may never free it
    #: this parameter does not move, whatever a glob asks (WP-1435).  Two
    #: writers, and :meth:`ParameterTable.held_by` is the one place that says
    #: which.  :meth:`ParameterTable._hold_fixed_settings` holds every row the
    #: models set ``False`` (WP-2341), and a joint fit's hold register writes
    #: through :meth:`ParameterTable.set_held`.  :meth:`ParameterTable._fix_origin` writes
    #: the floating-origin hold, derived from ``Phase.floating_origin`` (WP-1912),
    #: which *is* in the models and so is rebuilt with the table.
    #:
    #: Read by :meth:`set_vary` alongside ``locked``, which is the whole
    #: mechanism.  The two differ in who said so and in what can undo it: a
    #: locked entry is the space group's and no caller may free it, a held one
    #: is the caller's own, by either route, and ``Refinement.unhold`` takes it
    #: back.  A verb that has to tell the routes apart asks ``held_by``, never
    #: its own register.
    held: bool = False


#: Path prefix of a caller's own named variable (WP-1119).  A variable is a
#: synthetic entry like a Wyckoff DOF, so it needs a namespace outside the model
#: tree; ``phases`` and ``instrument`` are that tree's only top-level segments,
#: so ``vars.`` cannot collide, and it is a plain dot-path so ``set_vary("vars.*")``
#: globs it like anything else.  Declared here because this module is where a
#: path means something, and read by ``Refinement`` and the tie verbs.
VAR_PREFIX = "vars."


def is_variable_path(path: str) -> bool:
    """Is ``path`` a caller's named variable rather than a model parameter?

    One predicate rather than a repeated ``startswith``, because three rules
    turn on it and they must not drift: a tied source is accepted only where
    this is true (a variable may follow other variables — TOPAS's ``prm B =
    2 A`` — while a tied *model* path keeps the refusal that steers a caller to
    what it follows); only a path answering true is written back to the
    variable register instead of into the pydantic models; and a freeze asking
    what a column *moves* drops these before deciding, because the forward
    model never reads one (``refine._only_moves``, WP-1342).

    All three are the same fact — a variable is not a model parameter — and it
    is a fact about the **namespace** rather than a guess from a name: the
    model tree's only top-level segments are ``phases`` and ``instrument``, so
    nothing it owns can answer true here.
    """
    return path.startswith(VAR_PREFIX)


#: ``fnmatch``'s metacharacters.  A ``set_vary``/``turn_on`` entry carrying
#: none of them is a *literal* path, and a literal is the one spelling that can
#: be wrong in a way a pattern cannot (WP-1414).
_GLOB_CHARS = frozenset("*?[")


#: :func:`_split_globs`' answer: the literal paths, and the patterns
_Globs = tuple[frozenset[str], tuple[str, ...]]


def _split_globs(path_globs: Iterable[str]) -> _Globs:
    """Literals apart from patterns, by :func:`is_literal_path` (WP-2355).

    A literal holds none of ``*``, ``?``, ``[``, so ``fnmatchcase`` matches
    it to its own string alone, and a set lookup gives the same answer.
    """
    literal: set[str] = set()
    patterns: list[str] = []
    for g in path_globs:
        if is_literal_path(g):
            literal.add(g)
        else:
            patterns.append(g)
    return frozenset(literal), tuple(patterns)


def _matches(path: str, globs: _Globs) -> bool:
    """Does ``path`` match any of the split globs?  The one test both halves
    of ``ParameterTable``'s matching rule read.  Called once a row, so its
    import is the module's."""
    literal, patterns = globs
    return path in literal or any(fnmatch.fnmatchcase(path, g) for g in patterns)


def is_literal_path(glob: str) -> bool:
    """Does ``glob`` name exactly one path, rather than match a family?

    The distinction every "matched nothing" rule turns on (WP-1414).  A
    pattern that matches nothing is ordinary: the shipped plans free
    ``phases.*.microstrain.dof.*`` and ``instrument.extra_components.*`` on
    models with neither, and a rule firing there would fire on every healthy
    plan.  A literal names one parameter, so if the table has no such entry the
    caller is wrong — a typo, or a path renamed under them.  Also the test
    ``Refinement.set_vary`` applies before refusing a held path, so that the
    two cannot disagree about which spellings are claims.
    """
    return not any(ch in _GLOB_CHARS for ch in glob)


def retired_spelling(path: str) -> str | None:
    """``path`` in the current spelling, when it uses a name a release retired.

    ``None`` for a path this release spells as written.  The answer is
    :func:`rietx.schemas.migrate.migrate_document_text`'s, the one authority on
    renamed dot-paths, so there is no second list of retired names to drift
    from it: ``instrument.background_peaks.*`` comes back as
    ``instrument.extra_components.*`` (WP-1102).  A stored plan is migrated as
    it is read; a plan written in code reaches the table under the old name,
    and this is how a stage tells that miss from a healthy one.
    """
    from ..schemas.migrate import migrate_document_text

    current, moved = migrate_document_text(path)
    return current if moved else None


def unknown_paths_among(path_globs: Iterable[str], known: set[str]) -> list[str]:
    """The ``turn_on`` entries that name nothing in ``known`` and can be wrong.

    Three kinds, none of which a shipped plan writes (WP-1414): a literal no entry has (:func:`is_literal_path`), a pattern
    under a retired spelling (:func:`retired_spelling`) that matches nothing,
    and a pattern that picks phases or atoms the model lacks
    (:func:`~rietx._atom_paths.picked`, WP-2140): ``phases.0.atoms.O5.dof.*``
    after O5 was renamed, or ``phases.0.atoms.[0-3].biso``, which counted
    atoms until schema 0.64.
    Any other pattern matching nothing stays out, because that is how the
    shipped plans reach a component a model may not declare, and none of them
    picks a phase or an atom.  A retired
    pattern that does match something (a ``vars.background_peaks`` the
    caller declared) is answered and stays out too.  Order kept, repeats
    dropped.  The one statement of the rule, for :class:`ParameterTable` and
    the joint table alike.
    """
    import fnmatch

    def unknown(g: str) -> bool:
        if is_literal_path(g):
            return g not in known
        if _atom_paths.missing(g, known):
            return True
        return (retired_spelling(g) is not None
                and not any(fnmatch.fnmatchcase(p, g) for p in known))

    return [g for g in dict.fromkeys(path_globs) if unknown(g)]


#: Cell parameter names in table order — lengths first, then angles.
_CELL_NAMES = ("a", "b", "c", "alpha", "beta", "gamma")

#: Relative disagreement (on a length or an angle, against max(|value|, 1))
#: between a ``Phase.parent_cell`` child's stored cell and the one its parent
#: and strains give, past which the table refuses rather than overwrite it
#: (WP-1419).  The builder and every write-back store the derived value itself,
#: so a stored cell agrees to the bit; this only has to sit above a JSON round
#: trip's zero and far below any edit a person makes.
PARENT_CELL_DRIFT_TOL = 1e-9

#: How far inside the positive-definite box a freed ``Phase.parent_cell`` strain
#: is bounded, relative to the box (WP-1419, review of #1108).  The box of
#: :meth:`ParameterTable._guard_strain_domain` is the sufficient condition
#: Σⱼ 2|sⱼ|·‖Eⱼ‖₂ < λ_min(C) (Weyl's inequality: λ_min(C + 2E) ≥ λ_min(C) − ‖2E‖₂),
#: which is arithmetic.  Its edge itself can be a singular metric, and the
#: default LM driver lands a value exactly on a bound, so the bound sits this
#: fraction inside it: at the edge λ_min(C + 2E) ≥ PARENT_STRAIN_PD_MARGIN·λ_min(C),
#: some six decades above the round-off of an ``eigvalsh`` of a matrix of order
#: one.  A numerical floor, not a choice of how far a lattice may strain: the
#: package bounds a strain where the model is defined, and a tighter, physical
#: bound is the caller's (``Parameter.min``/``max`` on the strain, kept where
#: tighter).  #1224 moved this from a tier-3 fraction of ½.
PARENT_STRAIN_PD_MARGIN = 1e-9

#: Unconditional post-solve safety window (fraction, degrees): the
#: **trigger** for a runaway, never a value anything is moved to.  See
#: ``refine.reset_cell_runaway``, which tests every cell parameter that is
#: itself a free *column* against it, regardless of ``phase_support``, after a
#: stage has solved and committed.  A phase with one parameter outside it gets
#: its whole free cell put back at the stage's starting values and held while
#: the stage solves again (WP-2002, B8, ruled 2026-10-19); until then the
#: parameter was pulled back to this window's edge, a value no fit produced.
#: **"Free" is narrower than "moving" here**
#: (the ``moving_paths``-vs-``free_paths`` rule, root CLAUDE.md), and the gap
#: is not closed: a cell tied to a caller's free ``vars.X`` is a *moving*
#: path, not a *free* one, so it is never reset directly — resetting the
#: driver would move every other value it also reaches, which is not this
#: function's decision to make.  Such an escape is named instead, never
#: silently passed through: see ``refine._vars_driven_cell_escapes`` and the
#: review of #385 finding 1.  The hold on a phase the data cannot see
#: (``refine._hold_unsupported_phases``, WP-1301) is a
#: per-phase test and cannot see a *joint* degeneracy: two free
#: phases sharing a near-identical cell trade scale against each other along
#: an axis that is exactly as flat as an absent phase's, and the phase that
#: ends up walking it can be the one with the real, undiminished scale — its
#: own modelled contribution never drops below
#: :data:`~rietx.model.forward.PHASE_SUPPORT_SIGMA`, so the hold never
#: applies to it.  Measured (a multi-phase in-situ
#: series, 2026-09-17): a synthetic two-phase LaB6 pattern, one copy at full scale
#: and a second at a 2 % trace with the *same* starting cell, freeing scale
#: and cell together in one stage — the fully-supported phase's own cell
#: (not the trace phase's) ran 4.1566 -> 3803 Å in twenty TRF iterations of
#: that one stage and crashed the next stage's
#: ``generate_reflections`` with the WP-1110 refusal.
#:
#: Applied to the *outcome*, never as a live solver bound: a bound scipy's
#: TRF actually sees changes its trust-region step scaling even when never
#: hit (measured, WP-1110: bounding an honest phase's cell alone took the
#: IUCr ``cpd-1c`` collapsed refit from 82 to its 400-iteration budget and
#: left it at a worse Rwp).  A stage that never
#: leaves this window (every one WP-1110's own 51-transition survey measured:
#: worst honest single-stage move 2.8e-4 relative, 500 times inside it) is
#: therefore bit-identical whether or not this check exists at all.
#: ±15 % is wide enough that no
#: real measurement needs it (thermal expansion and a composition swing are
#: each a few percent at most) and narrow enough that an escaping cell is
#: caught in Å rather than left to reach the thousands.  It fired in none of
#: WP-1523's 104 fits.
#:
#: Until 1.15 a stage also bounded an unseen phase's cell at a third of this.
#: The hold (WP-1301) holds such a column first, so that window bounded a free
#: cell in none of the 3 060 solves counted and was removed (WP-2017 group H).
CELL_SAFETY_FRACTION = 0.15
CELL_SAFETY_ANGLE_DEG = 6.0


def _cell_parameter_name(path: str) -> str | None:
    """``"phases.0.cell.a"`` → ``"a"``, and ``None`` for any other path.

    Asked by ``refine``'s post-solve safety net (``reset_cell_runaway`` and the
    helpers that name, word and withhold around it), of every phase's cell.
    Read off the path rather than recorded on the :class:`Entry`.
    """
    parts = path.split(".")
    # a phase's own cell, or the parent's cell a ``Phase.parent_cell`` child
    # refines in its place (WP-1419): the latter is the cell that moves, and
    # the child's own six are locked outputs, so the safeguards must read it
    if (len(parts) == 4 and parts[0] == "phases" and parts[2] == "cell") or (
            len(parts) == 5 and parts[0] == "phases" and parts[2] == "parent_cell"
            and parts[3] == "cell"):
        name = parts[-1]
        return name if name in _CELL_NAMES and parts[1].isdigit() else None
    return None


def cell_ran_away(name: str, start: float, value: float) -> bool:
    """Whether cell parameter ``name`` left its window about ``start``.

    :data:`CELL_SAFETY_FRACTION` of a length and :data:`CELL_SAFETY_ANGLE_DEG` of
    an angle, either way, as ``CELL_RUNAWAY`` prints it.  A value that is not a
    number has left it.
    """
    if name in ("alpha", "beta", "gamma"):
        return not abs(value - start) <= CELL_SAFETY_ANGLE_DEG
    return not abs(value - start) <= CELL_SAFETY_FRACTION * abs(start)


#: The sample strain terms this cap covers, in the units each one is stored in:
#: ``lor_strain`` is a Lorentzian **FWHM** coefficient (deg 2θ, multiplying
#: tanθ) and ``gauss_strain`` a Gaussian **variance** coefficient (deg² 2θ,
#: multiplying tan²θ) — see :mod:`rietx.model.profiles.caglioti`.  So one cap
#: expressed as a width governs both, squared for the variance, and there is no
#: second number to calibrate.
_STRAIN_NAMES = ("lor_strain", "gauss_strain")

#: How much of the **fitted** 2θ range one strain term's own FWHM contribution
#: may reach at the pattern's highest θ.  1.0 is the statement that a line
#: wider than the whole range it was measured over is not a line: at that width
#: the phase has stopped being a set of peaks and become a second background,
#: which is a numerical regime and not a strained sample.  Deliberately not
#: calibrated to any material — see :func:`strain_cap`.
STRAIN_CAP_RANGE_FRACTION = 1.0

#: Hysteresis.  The cap is armed only where the term has already reached it
#: (:func:`strain_cap_hi`), and TRF leaves a bounded iterate a hair *inside*
#: its bound, so an exactly-equal test would disarm the cap on the stage after
#: it fired and let the runaway restart.  Eight orders of magnitude above the
#: ~1e-14 relative offset ``run_least_squares``' feasibility clip introduces,
#: and far below any move a fit makes on purpose.
STRAIN_CAP_ARM_RTOL = 1e-6

#: Both range backstops have a pole at θ = 90°, i.e. at 2θ = 180° — tanθ → ∞
#: for strain and cosθ → 0 for size — where the cap would collapse to zero for a
#: reason that is about arithmetic and not about peak widths.  A pattern reaching
#: there is clipped to this θ instead.  One constant because it is one
#: pathology; see :func:`_backstop_span_theta`.
_BACKSTOP_THETA_MAX_DEG = 89.0


def _backstop_span_theta(tt_min: float, tt_max: float) -> tuple[float, float] | None:
    """``(span, θ)`` for a range backstop, or ``None`` where the range states none.

    The part of :func:`strain_cap` and :func:`size_cap` that is genuinely *one*
    rule — "a line wider than the interval it was measured over is not a line",
    evaluated at the highest θ the scan reaches, clipped off the shared
    2θ = 180° pole (:data:`_BACKSTOP_THETA_MAX_DEG`).

    What is **not** shared deliberately stays with each cap: the angular factor
    is the physics (÷tanθ for strain, ×cosθ for size) and each carries its own
    fraction, so folding those in would make one function that means two things.
    Nor is the degenerate handling folded in — each cap guards its own trig
    value, because "θ too small for tanθ to be usable" and "cosθ ≈ 1, so the
    backstop is just the span" are different answers to the same θ.

    ``None`` is "no claim", the honest output for an empty or inverted fitted
    range, which both callers read as ``inf``.
    """
    span = float(tt_max) - float(tt_min)
    if not span > 0.0:
        return None
    return span, min(float(tt_max) / 2.0, _BACKSTOP_THETA_MAX_DEG)


def _strain_parameter_name(path: str) -> str | None:
    """``"phases.0.lor_strain"`` → ``"lor_strain"``, anything else → None.

    Read off the path for the same reason :func:`_cell_parameter_name` is: the
    cap is applied at the optimiser interface, where entries arrive from
    :meth:`ParameterTable.bounds` with nothing but their paths to go on.
    """
    parts = path.split(".")
    if len(parts) == 3 and parts[0] == "phases" and parts[2] in _STRAIN_NAMES:
        try:
            int(parts[1])
        except ValueError:
            return None
        return parts[2]
    return None


def strain_cap(tt_min: float, tt_max: float) -> float:
    """The widest ``lor_strain`` (deg 2θ) the *fitted range* can express.

    **Why strain needs a bound at all.**  The sample strain terms enter the
    profile as Γ_L = ``lor_strain``·tanθ and Γ_G² = ``gauss_strain``·tan²θ
    (:mod:`rietx.model.profiles.caglioti`), and nothing in that arithmetic
    stops at a physical strain.  Measured on a 248-pattern CuO→Cu reduction
    series (issue #140): Cu's ``lor_strain`` exceeded 1 in 133 of 248 patterns
    and peaked at 1.1e5, against 0.3 in the TOPAS protocol for the same data.
    The consequences are not a slightly wide peak — at that width the phase's
    lines are flat across the whole scan, so it is degenerate with the
    background, a genuine 16 wt % support phase was starved below 1 wt % in
    195 of 248 patterns, absolute weight fractions inflated ×1.19, and the
    covariance overflowed until 179 of 248 patterns returned weight-fraction
    esds above 100 wt % (worst 1.3e10).

    **Where the number comes from.**  Not from a material and not from TOPAS's
    0.3, both of which are claims about how strained a sample may be — a bound
    on *that* would prejudge the physics, and nanocrystalline and heavily
    defective specimens legitimately live far out in that tail.  It comes from
    the measurement instead: a peak whose FWHM exceeds the 2θ interval it was
    measured over carries no information the fit could have got from the data.
    So the contribution the strain term alone makes at the pattern's highest θ
    is held to :data:`STRAIN_CAP_RANGE_FRACTION` of the fitted range,

        ``lor_strain`` · tan(θ_max) ≤ f · (2θ_max − 2θ_min),

    and the Gaussian variance to the square of the same width.  This is
    dimensional and self-scaling — a 15–80° lab scan and a 0.5–50° synchrotron
    scan get different caps out of one rule, and no magic constant enters —
    which is the same reasoning ``mu_t``'s off state and the observation counts
    already use: a bound the measurement itself states.

    It is also *generous by construction*.  On a 10–80° scan it is ≈ 83.4 deg:
    278× the TOPAS protocol's 0.3 and still 1300× under the runaway above.
    That separation is the design and not slack — this fence is not the
    judgement about whether a strain is *believable*, which is a question about
    the sample that only a reader can settle, off
    ``RefinementResult.microstructure``.

    **Enforced at stage granularity**: a single stage that starts below the cap is
    unbounded and can cross it, and the *next* stage — plans are cumulative,
    so a strain term freed once stays free — pulls it back and reports
    ``BOUND_HIT``.  A fence to be pulled back behind, not one it is forbidden
    to cross.  That is also what keeps an untriggered fit bit-identical: a
    finite bound is never free (TRF takes its per-coordinate trust-region scale
    from the distance to the bounds), so it is spent only where the value has
    already gone somewhere the data cannot express.

    Returns ``inf`` when the range cannot state a bound — an empty or
    degenerate fit range, or one that does not reach far enough in θ for tanθ
    to be usable — because "no claim" is the honest output there.
    """
    backstop = _backstop_span_theta(tt_min, tt_max)
    if backstop is None:
        return math.inf
    span, theta = backstop
    tan_theta = math.tan(math.radians(theta)) if theta > 0.0 else 0.0
    if not tan_theta > 0.0:
        return math.inf
    return STRAIN_CAP_RANGE_FRACTION * span / tan_theta


def strain_cap_hi(name: str, value: float, hi: float, cap: float) -> float:
    """The upper bound one strain term takes this stage — ``hi`` unless capped.

    ``cap`` is :func:`strain_cap`'s width; ``gauss_strain`` is a variance and
    takes its square, so the two terms are held to the *same* width.

    Two clauses, and both are load-bearing:

    * **A finite stored bound is the caller's claim and is kept.**  ``±inf`` is
      what a :class:`~rietx.schemas.common.Parameter` carries when nobody set
      its bounds, so an infinite side is the only side on which no claim was
      made — TOPAS's rule, *"user defined min/max
      limits override the defaults"*.  Setting ``max`` on the parameter is
      therefore also the one-line way to switch this cap off: any finite value,
      including a deliberately enormous one, outranks it.
    * **Armed only where the term has already reached the cap**
      (:data:`STRAIN_CAP_ARM_RTOL`).  A bound changes the solver's step in a
      coordinate even where it is never approached, so a fit whose strain stays
      in the range the data can express must not pay for it, and does not: it
      gets no bound at all and is bit-identical to an uncapped build.
    """
    if not math.isinf(hi):
        return hi
    if not math.isfinite(cap):
        return hi
    limit = cap * cap if name == "gauss_strain" else cap
    if value >= limit * (1.0 - STRAIN_CAP_ARM_RTOL):
        return limit
    return hi


#: The sample size terms this cap covers, in the units each one is stored in:
#: ``lor_size`` is a Lorentzian **FWHM** coefficient (deg 2θ, multiplying
#: 1/cosθ) and ``gauss_size`` a Gaussian **variance** coefficient (deg² 2θ,
#: multiplying 1/cos²θ) — see :mod:`rietx.model.profiles.caglioti`.  So one cap
#: expressed as a width governs both, squared for the variance, exactly as the
#: strain pair above.
_SIZE_NAMES = ("lor_size", "gauss_size")

#: The range backstop's fraction, the strain rule reused: a size term whose own
#: FWHM at the highest θ exceeds this fraction of the fitted range is a line
#: wider than the interval it was measured over.  It is the whole size bound.
#: The 2 nm crystallite floor that once sat beside it was removed in 1.10
#: (WP-2002, B8 ruling); :func:`size_cap` says why.  On a Cu Kα 10–80° scan
#: the backstop is ≈ 54 deg, a crystallite of ≈ 0.15 nm.
SIZE_CAP_RANGE_FRACTION = 1.0

#: Hysteresis, for the reason :data:`STRAIN_CAP_ARM_RTOL` is: TRF leaves a
#: bounded iterate a hair inside its bound, so an exactly-equal arming test
#: would disarm the cap on the stage after it fired.
SIZE_CAP_ARM_RTOL = 1e-6


def _size_parameter_name(path: str) -> str | None:
    """``"phases.0.lor_size"`` → ``"lor_size"``, anything else → None.

    Read off the path like :func:`_strain_parameter_name`, for the same reason:
    the cap is applied at the optimiser interface where entries arrive from
    :meth:`ParameterTable.bounds` with nothing but their paths to go on.
    """
    parts = path.split(".")
    if len(parts) == 3 and parts[0] == "phases" and parts[2] in _SIZE_NAMES:
        try:
            int(parts[1])
        except ValueError:
            return None
        return parts[2]
    return None


def size_cap(tt_min: float, tt_max: float) -> float:
    """The widest ``lor_size`` (deg 2θ) the *fitted range* can express.

    **Why size needs a bound at all.**  The sample size terms enter the profile
    as Γ_L = ``lor_size``/cosθ and Γ_G² = ``gauss_size``/cos²θ
    (:mod:`rietx.model.profiles.caglioti`).  Nothing in that arithmetic stops at
    a physical crystallite.  This is the runaway geometry the strain terms have:
    a phase's lines widen until they behave like background.

    **The bound is the strain rule with 1/cosθ in place of tanθ.**  A line whose
    size contribution alone is wider than the interval it was measured over
    carries no information the fit could have got from the data.  So at the
    highest θ the scan reaches, where 1/cosθ is largest,

        ``lor_size``/cos θ_max ≤ f·(2θ_max − 2θ_min),   f = :data:`SIZE_CAP_RANGE_FRACTION`

    and the Gaussian variance takes the square of the same width.  On a Cu Kα
    10–80° scan the cap is ≈ 54 deg, which Scherrer reads as a crystallite of
    ≈ 0.15 nm.  The shared θ clip (:func:`_backstop_span_theta`) keeps 1/cosθ
    off its pole at 2θ = 180°.  Returns ``inf`` for an empty or inverted range,
    since "no claim" is the honest output there.

    **There is no size floor** (WP-2002, the B8 ruling of 2026-10-19).  Until
    1.10 a second term held every crystallite at 2 nm or more.  A small size is
    still a physical quantity, and a chosen limit on one is the caller's to
    state with a finite ``max``.  Below about 2 nm a crystallite is a few unit
    cells, and broadened Bragg peaks may not describe its pattern; the Debye
    scattering equation does (Debye, 1915, *Ann. Phys.* **351**, 809).  The
    size is on ``RefinementResult.microstructure``.

    **Practice.**  Two of the three codes floor size and one does not.  TOPAS's
    ``CS_L`` macro limits the size to 0.3-10 000 nm (Technical Reference
    Version 9, § 2.17).  GSAS-II 5.8.4 clamps the stored size to 0.001-10 µm
    after each refinement (``GSASIIstrIO.py:3531-3540``).  FullProf sets no
    limit.  The backstop here sits below both floors on an ordinary scan.

    Enforced at stage granularity, armed only on a term that has already
    reached the cap, and outranked by any finite stored ``max``, all exactly as
    :func:`strain_cap`/:func:`strain_cap_hi` and for the same measured identity
    reason: a finite bound is never free.
    """
    backstop = _backstop_span_theta(tt_min, tt_max)
    if backstop is None:
        return math.inf
    span, theta = backstop
    cos_theta = math.cos(math.radians(theta)) if theta > 0.0 else 1.0
    return SIZE_CAP_RANGE_FRACTION * span * cos_theta


#: (π/360), the one factor between a stored strain **coefficient** and the
#: Δd/d it means.  A deliberate second spelling of
#: :func:`~rietx.model.profiles.caglioti.microstrain_width`'s constant,
#: because this module stays free of a ``params`` → ``model`` import, and held
#: to it by an equality pin rather
#: than by this comment (``tests/test_strain_cap.py``).  The physics: the
#: Stokes-Wilson broadening is Δ2θ = 2·(Δd/d)·tanθ in *radians*, so a
#: coefficient c in degrees carries Δd/d = (π/180)·c/2.
_STRAIN_COEFFICIENT_TO_DD = math.pi / 360.0


def tof_strain_cap(tof_min: float, tof_max: float, difc: float,
                   d_max: float) -> float:
    """:func:`strain_cap` on a **bank**: the widest ``lor_strain`` its own
    fitted range can express.

    The flight-time twin of the rule one function up, and the same rule: a
    line whose width exceeds the interval it was measured over carries no
    information the fit could have got from the data.  What differs is the
    arithmetic, because a bank's strain broadening is a flight time and not an
    angle (:func:`~rietx.model.profiles.tof.tof_sample_gamma`):

        ΔT_strain(d) = DIFC·ε·d,   ε = Δd/d as a FWHM

    which is largest at the **longest** fitted d, exactly as the angular
    ``tanθ`` term is largest at the highest θ.  Holding that contribution to
    :data:`STRAIN_CAP_RANGE_FRACTION` of the fitted flight-time extent,

        DIFC·ε·d_max ≤ f·(T_max − T_min)

    and converting ε back to the stored degree coefficient
    (:data:`_STRAIN_COEFFICIENT_TO_DD`) gives what this returns.  With
    DIFA = DIFB = ZERO = 0 the bound reads exactly as the brief states it —
    T = DIFC·d makes it ε ≤ f·(d_max − d_min)/d_max, **the fitted d range's own
    fractional width** — and taking it off the flight-time window rather than
    off that identity is what keeps it right on a bank whose DIFA is not zero.

    Same three properties as the angular cap, and they are what make it
    landable: dimensional and self-scaling (no magic constant enters);
    generous by construction (a GEM bank at DIFC = 2822 µs/Å over
    3500-22 000 µs, i.e. d = 1.24-7.79 Å, caps ε at 0.841 — **84 % Δd/d**,
    against the ~10⁻³ a real specimen shows and the ~10⁻² a badly defective
    one does); and **armed only on a
    term that has already reached it** (:func:`strain_cap_hi`), so a fit inside
    the range the data can express gets no bound at all and is bit-identical to
    an uncapped build.

    Returns ``inf`` when the range cannot state a bound — a degenerate window,
    a non-positive DIFC or d_max — because "no claim" is the honest output.
    """
    span = tof_max - tof_min
    if not (span > 0.0 and difc > 0.0 and d_max > 0.0):
        return math.inf
    dd = STRAIN_CAP_RANGE_FRACTION * span / (difc * d_max)
    return dd / _STRAIN_COEFFICIENT_TO_DD


def tof_size_cap(tof_min: float, tof_max: float, difc: float,
                 d_max: float) -> float:
    """:func:`size_cap` on a **bank**: the widest ``lor_size`` allowed, in Å⁻¹.

    The flight-time twin of :func:`size_cap`, and the same single clause, the
    fitted-range backstop, with its arithmetic changed by the one fact that
    makes a twin necessary: on a ``neutron_tof`` table ``lor_size`` holds
    **K/L in Å⁻¹**, not a width in degrees
    (``model.forward_tof.sample_broadening_terms``).

    **The backstop is the strain rule with d² for d**, because a size
    broadening is ΔT = DIFC·(K/L)·d² and that is largest at the longest fitted
    d (:func:`tof_strain_cap` for the flight-time-extent argument):

        DIFC·(K/L)·d_max² ≤ f·(T_max − T_min)

    with f = :data:`SIZE_CAP_RANGE_FRACTION`.

    **There is no size floor**, on a bank as on a scan (:func:`size_cap`, the
    WP-2002 B8 ruling): a small crystallite is a physical quantity, and a
    limit on one is the caller's to state with a finite ``max``.

    The Gaussian term takes the square of the same width, and the cap is armed
    only where the coefficient has already reached it — both
    :func:`size_cap_hi`, unchanged: it is a statement about the *stored* pair
    and knows nothing about which arm computed the width.  Returns ``inf``
    when the range cannot state a bound — a degenerate window, a non-positive
    DIFC or d_max — because "no claim" is the honest output.
    """
    span = tof_max - tof_min
    if not (span > 0.0 and difc > 0.0 and d_max > 0.0):
        return math.inf
    return SIZE_CAP_RANGE_FRACTION * span / (difc * d_max * d_max)


def size_cap_hi(name: str, value: float, hi: float, cap: float) -> float:
    """The upper bound one size term takes this stage — ``hi`` unless capped.

    The mirror of :func:`strain_cap_hi`: ``cap`` is :func:`size_cap`'s width,
    ``gauss_size`` is a variance and takes its square, a finite stored ``hi`` is
    the caller's claim and is kept (the off switch), and the cap is armed only
    where the coefficient has already reached it.  Reaching it means the size
    term alone has made a line wider than the fitted range, which is where a
    runaway lives.
    """
    if not math.isinf(hi):
        return hi
    if not math.isfinite(cap):
        return hi
    limit = cap * cap if name == "gauss_size" else cap
    if value >= limit * (1.0 - SIZE_CAP_ARM_RTOL):
        return limit
    return hi


def _tie_text(tie: AffineTie) -> str:
    """``2·phases.0.atoms.O1.biso + 0.5`` — a tie in the spelling a caller wrote."""
    parts = [f"{coeff:g}\u00b7{src}" for src, coeff in tie.terms]
    if tie.const:
        parts.append(f"{tie.const:g}")
    return " + ".join(parts)


def _follows_not_held(name: str, entry: Entry, sources: list[str] | None = None) -> str:
    """What ``hold`` says of a literal naming a row that follows others.

    ``sources`` are their names where the caller's differ from the table's.
    """
    named = ", ".join(repr(s) for s in sources or [src for src, _ in entry.tie.terms])
    return (f"cannot hold {name!r}: it follows {_tie_text(entry.tie)}, so a fix on "
            f"it would stop nothing; hold {named} instead")


def tie_window(lo: float, hi: float, coeff: float,
               offset_lo: float, offset_hi: float) -> tuple[float, float]:
    """Where a source must stay for its dependent to honour *its own* bounds.

    A tie says ``dependent = coeff·source + offset``, and the dependent carries
    the schema's declared physical limits ``[lo, hi]``: ``occ`` at or above 0,
    March-Dollase ``r`` above its pole floor, or a caller's own.  The solver's
    box, though, covers the **free** column, and a tied entry is not one, so
    nothing stops a coefficient other than 1 carrying the dependent straight
    past a limit that is physics.  This is the interval that stops it:
    ``lo ≤ coeff·s + offset ≤ hi`` solved for ``s``, with the sign of ``coeff``
    swapping the ends.

    ``offset_lo``/``offset_hi`` bracket everything in the tie that is *not*
    this source — the flattened constant, every held source, and every other
    free source at its own declared bounds.  With one source they are equal and
    the answer is exact.  With several they are not, and the answer is the
    **outer** box: the projection of a half-space onto one axis, which can
    admit an infeasible corner but can never exclude a feasible point.  That
    direction is the whole point — a relaxation bounds the runaway wherever the
    co-sources are themselves bounded and gets out of the way where they are
    not, whereas the inner box would quietly delete solutions the caller asked
    for.  An unbounded co-source gives ±inf here, which is the honest answer.

    Applied in :meth:`ParameterTable.bounds` beside
    :func:`strain_cap_hi` and :func:`size_cap_hi`, and for the same reason they
    live there: it is a **solver** bound for the stage about to run, derived
    from two declarations the caller already made, never a fact about the
    stored parameter — so it must not surface through ``ParameterRow`` or the
    ``.rxt`` document as a claim nobody wrote.  **Last of the three, and that is
    load-bearing**: the two caps read an infinite side as the side
    nobody claimed, so a window applied ahead of them would pass as a claim the
    caller never made and switch the cap off.

    **Prior art.**  TOPAS honours bounds inside the matrix solve and lets a
    limit itself be an expression of other parameters (Coelho, 2018,
    *J. Appl. Cryst.* **51**, 210, §3.2).  Structurally it never meets this
    case at all: a constrained quantity there is an *equation* rather than a
    parameter, so it carries no limits of its own and the limit is written on
    the independent one, by hand and visibly.  rietx cannot copy that — its
    limits are schema physics that go on existing after a parameter is tied —
    so it derives what TOPAS has the user write, and reports it: a source held
    at a window it did not declare comes back through ``bound_findings`` like
    any other bound the stage imposed, as ``BOUND_HIT``, or as ``FLOOR_HIT``
    where the window it inherits is a floor of 0 (a ``Biso``'s, WP-1929).
    """
    a, b = lo - offset_hi, hi - offset_lo
    a, b = a / coeff, b / coeff
    return (a, b) if coeff > 0.0 else (b, a)


def landed(value: float, lo: float, hi: float, size: float) -> float:
    """``value``, or the bound it crossed where it did so by rounding alone.

    A value computed from other parameters carries their rounding: with
    occ_Zn = 1 − occ_Zr − occ_Ca, a site filled to its limit comes out at
    −5.6e-17 as often as at 0.  A model holds no value outside its bounds, so
    the write-back refused the answer of a fit that broke nothing (WP-2018).
    ``size`` is the sum of the terms' sizes, |const| + Σ|coeff·source|, and a
    crossing within :data:`~rietx.optimize.lm._ROW_ROUNDING` of it is the one
    the default driver counts as the rounding of a row it holds.  Any larger
    crossing comes back as it is, and is refused where it is written.
    """
    from ..optimize.lm import _ROW_ROUNDING  # lazy: optimize imports params

    bound = lo if value < lo else hi if value > hi else value
    # a size that is not finite (a formula's infinite slope) measures nothing
    near = math.isfinite(size) and abs(value - bound) <= _ROW_ROUNDING * size
    return bound if near else value


def _magnetic_component_drawn(phase, instrument) -> bool:
    """Whether a pattern on ``instrument`` draws ``phase``'s magnetic term.

    :func:`rietx.model.forward.magnetic_wanted` is the one authority on that
    dispatch and this only asks it.  A source it refuses by name is refused
    again, by the same words, at compile — so here it reads as "not drawn"
    rather than raising from a table build.
    """
    from ..model.forward import magnetic_wanted

    try:
        return magnetic_wanted(phase, instrument.source)
    except ValueError:
        return False


#: :data:`FLOOR_SEEDS`' size for a width in deg 2θ, and through its square for
#: a Gaussian variance in deg².
FLOOR_SEED_DEG = 1e-3

#: :data:`FLOOR_SEEDS`' size for an extinction coefficient in µm².
FLOOR_SEED_UM2 = 1e-3

#: A typical size for a width-like row, keyed by the unit its
#: :class:`Parameter` declares.  One reader: the forward-difference step of a
#: row bounded below at 0 is sized by it (``optimize.least_squares._fd_typicals``,
#: WP-1936), so a column at exactly 0 is measured over a step the physics
#: notices rather than an absolute one.  ``Refinement.suggest`` no longer
#: seeds a width from it (WP-1938, ``strategy.suggest`` has the measurement).
#:
#: **The sizes.**  A width in deg 2θ is 1e-3°, the extinction stage's own
#: seed.  A Gaussian variance in deg² is its square, so it adds the same 1e-3°
#: to the FWHM.  An extinction coefficient in µm² is 1e-3 too.  WP-1936's log
#: has the step measured against the jax Jacobian at these sizes.
#:
#: The table was WP-1930's floor seed first, which started a freed softplus
#: row on its floor at these values because its column there was twelve orders
#: below its neighbours.  WP-1938 refines every row in its own units, so the
#: column at a floor is the physical one and that seed is gone; the sizes
#: stayed, being the step's.  A new width unit belongs here.
#:
#: The two sizes are the named numbers above, so the audit walk sees them (it
#: cannot see into a dict); the deg² entry is the deg one squared by
#: construction (WP-2017 Q22b).
FLOOR_SEEDS: dict[str, float] = {"deg": FLOOR_SEED_DEG, "deg^2": FLOOR_SEED_DEG ** 2,
                                 "um^2": FLOOR_SEED_UM2}


@dataclass(frozen=True)
class _OriginPhase:
    """One phase's floating origin, as the table found it at collection (WP-1912).

    Built by :meth:`ParameterTable._declare_origin` from the space group and
    the displacement DOFs the table has just built, and read by
    :meth:`ParameterTable._fix_origin` at every build, tie and hold.
    """

    space_group: str
    #: the directions the origin floats in: ``floating_origin_basis``'s rows
    directions: tuple[tuple[int, int, int], ...]
    #: direction → the displacement DOF paths a shift along it moves (a
    #: nonzero coefficient in the site's own expression of the shift), atoms in
    #: phase order and body origins after them: the order the fix walks to
    #: choose what it holds
    candidates: dict[tuple[int, int, int], tuple[str, ...]]
    #: DOF path → the label of the atom (or the name of the body) it moves
    labels: dict[str, str]
    #: every coordinate row a DOF of this phase drives: the rows a shift of
    #: the whole phase moves, and the targets :meth:`_origin_floats` solves for
    coords: tuple[str, ...]
    #: ``Phase.floating_origin`` as declared: ``"hold"`` or ``"centroid"``
    mode: str = "hold"
    #: site base path (``phases.i.atoms.j`` or ``phases.i.rigid_bodies.b.origin``)
    #: → (label, the atom indices whose coordinates the forward model reads
    #: and a shift of that site moves), in candidate order.  The centroid
    #: restraint's sites (``model.origin``): its row reads ``{base}.x/y/z``,
    #: and its curvature moves the atoms
    sites: dict[str, tuple[str, tuple[int, ...]]] = field(
        default_factory=dict)


def _candidate_sites(rec: _OriginPhase, f: tuple[int, int, int]) -> set[str]:
    """The sites (atoms, body origins) whose DOFs a shift along ``f`` moves."""
    return {d.rsplit(".dof.", 1)[0] for d in rec.candidates[f]}


def _mode_moved_atoms(phase) -> set[int]:
    """The indices of the atoms some distortion mode of ``phase`` moves."""
    modes = phase.distortion_modes
    if modes is None:
        return set()
    return {j for j in range(len(phase.atoms))
            if any(any(v != 0.0 for v in mode.vectors[j]) for mode in modes.modes)}


def _symmetry_position(base: str, site, site_positions) -> np.ndarray:
    """The position a site's symmetry is read at: its own, unless
    ``site_positions`` (:class:`ParameterTable`) names another."""
    if site_positions and base in site_positions:
        return np.asarray(site_positions[base], dtype=np.float64)
    return np.array([site.x.value, site.y.value, site.z.value])


def fixed_sites_asking_to_vary(structure: Structure, site_positions=None,
                               ) -> list[tuple[str, object]]:
    """Every site whose coordinates its symmetry fixes, while one asks to vary.

    The one authority for which sites those are, read by the table's refusal
    and by ``Refinement.fix_special_positions`` (WP-1913), because the verb
    once walked atoms alone and missed a rigid body's origin.  It routes as
    :meth:`ParameterTable._collect` does: an atom a rigid body places or a
    distortion mode moves is checked by that owner's own refusal, and every
    other atom and every body origin against its stabiliser.  Returns
    ``(base path, site)`` pairs in walk order, the site being the structure's
    own ``Atom`` or ``BodyOrigin``.  ``site_positions`` is
    :class:`ParameterTable`'s.  A body's origin a fit carried there keeps its
    flag (``twins.keep_body_sites``) and is not named.
    """
    found: list[tuple[str, object]] = []
    for ip, phase in enumerate(structure.phases):
        sg = resolve_group(phase.space_group, phase.symmetry_operations)
        placed = {label for body in phase.rigid_bodies for label in body.atoms}
        moved = _mode_moved_atoms(phase)
        sites = [(_atom_paths.base(ip, phase.atoms, j), atom) for j, atom in enumerate(phase.atoms)
                 if atom.label not in placed and j not in moved]
        sites += [(f"phases.{ip}.rigid_bodies.{b}.origin", body.origin)
                  for b, body in enumerate(phase.rigid_bodies)
                  if body.origin._began_at is None]
        for base, site in sites:
            if not any(getattr(site, c).vary for c in ("x", "y", "z")):
                continue
            xyz = _symmetry_position(base, site, site_positions)
            if len(coordinate_basis(stabilizer_rotations(sg, xyz))) == 0:
                found.append((base, site))
    return found


def clear_fixed_site_flags(structure: Structure, to: bool | None
                           ) -> list[tuple[str, str, Parameter]]:
    """Set ``vary=to`` on every free coordinate of a fully fixed site.

    :func:`fixed_sites_asking_to_vary` names the sites, so this clears exactly
    what a table over ``structure`` would refuse.  Returns ``(base path, axis,
    Parameter)`` for each flag cleared, in walk order.  ``False`` is a person's
    hold (WP-2341), for a caller who asked; a fit that landed there passes ``None``.
    """
    cleared: list[tuple[str, str, Parameter]] = []
    for base, site in fixed_sites_asking_to_vary(structure, body_sites_kept(structure)):
        for axis in ("x", "y", "z"):
            param = getattr(site, axis)
            if param.vary:
                param.vary = to
                cleared.append((base, axis, param))
    return cleared


def _refuse_fixed_but_free(bases: list[str]) -> None:
    """Refuse every site that asks for a free coordinate it cannot have.

    One site keeps the sentence it always had, byte for byte.  Several are
    named together, in walk order, so one ``vary=False`` pass fixes them all.
    """
    if not bases:
        return
    fix = ("set vary=False (Refinement.fix_special_positions() does it for "
           "every such site)")
    if len(bases) == 1:
        raise ValueError(
            f"{bases[0]} sits on a fully fixed special position; its site "
            f"symmetry allows no positional freedom — {fix}")
    named = ", ".join(bases[:-1]) + f" and {bases[-1]}"
    raise ValueError(
        f"{named} sit on fully fixed special positions; their site symmetry "
        f"allows no positional freedom — {fix}")


def parent_cell_basis(base: str, sg, declared, parent_sg):
    """``(P, Γ strain basis)`` of a phase that states its cell through
    ``declared`` (a ``ParentCell``) under the phase's group ``sg``: the
    transform's matrix, and the strains the child's group allows that the
    parent's does not.  Refused by name: a group that is no subgroup of the
    parent's under the transform, and a strain list of the wrong length.  The
    one reading of ``ParameterTable._collect_parent_cell`` and of
    :func:`~rietx.geometry_table` (WP-1513), so the census refuses what the
    table refuses."""
    from ..crystallography import metric
    from ..crystallography.magnetic.operators import parse_transform

    p_matrix, _origin = parse_transform(declared.transform)
    try:
        basis = metric.strain_basis(
            metric.rotations_of(parent_sg),
            metric.in_parent_basis(p_matrix, metric.rotations_of(sg)),
            cell_constraints(parent_sg).fixed_angles)
    except ValueError as exc:
        raise ValueError(
            f"{base}.parent_cell: the phase's group under the transform "
            f"{declared.transform!r} against the parent "
            f"{declared.space_group!r}: {exc}") from exc
    if len(declared.strain) != len(basis):
        raise ValueError(
            f"{base}.parent_cell.strain has {len(declared.strain)} "
            f"amplitude(s); the phase's group allows {len(basis)} Γ "
            f"strain(s) that the parent {declared.space_group!r} does not, "
            f"so it needs exactly {len(basis)} (zero and held is the "
            f"parent's metric carried through the transform)")
    return p_matrix, basis


def child_cell_block(base: str, phase, parent_sg, p_matrix, basis,
                     strains: list[str]):
    """The ``ParentCellBlock`` of ``phase``, refused when its stored child cell
    is not the one the parent's cell and strains give, beyond
    :data:`PARENT_CELL_DRIFT_TOL` (``ParameterTable._collect_parent_cell``'s
    drift test, which says why)."""
    from .parent_cell import ParentCellBlock

    declared = phase.parent_cell
    block = ParentCellBlock(f"{base}.parent_cell.cell", f"{base}.cell",
                            strains, [[float(v) for v in row] for row in p_matrix],
                            basis)
    # the parent's tied entries hold their source's value only after the
    # rebuild, so the drift test reads the sources through the constraints
    cons = cell_constraints(parent_sg)
    parent_values = {n: getattr(declared.cell, n).value for n in _CELL_NAMES}
    for name, src in cons.ties.items():
        parent_values[name] = parent_values[src]
    x = np.array([parent_values[n] for n in _CELL_NAMES]
                 + [p.value for p in declared.strain], dtype=np.float64)
    derived = block.evaluate(x)
    stored = np.array(phase.cell.lengths_angles(), dtype=np.float64)
    drift = np.abs(derived - stored) / np.maximum(np.abs(stored), 1.0)
    if float(drift.max()) > PARENT_CELL_DRIFT_TOL:
        worst = int(np.argmax(drift))
        raise ValueError(
            f"{base}.cell.{_CELL_NAMES[worst]} is stored as "
            f"{float(stored[worst])!r}, but the parent's cell and strains "
            f"give {float(derived[worst])!r}: the child's cell is derived "
            f"(Phase.parent_cell), so the two sides disagree and the table "
            f"cannot tell which was edited.  An edit of the child's cell "
            f"would be overwritten; an edit of the parent's cell or a "
            f"strain in the model leaves the child's stored cell behind.  "
            f"Move the parent through a verb that re-derives it "
            f"(``Refinement.set_values`` on {base}.parent_cell.cell.* or "
            f"{base}.parent_cell.strain.*), or drop parent_cell to refine "
            f"the six parameters directly")
    return block


def _axis_turn(a: np.ndarray, b: np.ndarray, e0: np.ndarray) -> np.ndarray:
    """The least turn (rad, a rotation vector) carrying unit axis ``a`` onto ``b``.

    A linear body's whole turn: one about its own axis moves no atom, so two
    records of one pose can differ by it.  ``e0``, normal to ``a``, is the
    axis taken where the two are exactly antiparallel (#801).
    """
    axis = np.cross(a, b)
    sin, cos = float(np.linalg.norm(axis)), float(a @ b)
    # near antiparallel the cross product is rounding noise, with
    # a component along ``a`` that E's plane would drop, shortening
    # the turn (1e-5 in a coordinate at sin = 6e-17); any axis
    # normal to ``a`` is exact there, so project onto that plane
    axis = axis - (axis @ a) * a
    norm = float(np.linalg.norm(axis))
    if norm != 0.0:
        return axis / norm * math.atan2(sin, cos)
    if cos > 0.0:
        return np.zeros(3)
    return math.pi * e0 / np.linalg.norm(e0)


class ParameterTable:
    """The tree-to-flat-θ machinery behind a fit — internal, not the agent surface.

    A caller wanting numbers out wants ``Refinement.parameters()`` instead:
    this table's own :meth:`decode` returns a plain dict, by design (no
    pydantic in the hot loop), and it holds only free/tied entries, unlike the
    public surface, which also lists held rows and why.
    """

    def __init__(self, structure: Structure, instrument: Instrument, *,
                 joint: bool = False,
                 site_positions: Mapping[str, np.ndarray] | None = None,
                 recorded: bool = False):
        # a label assigned in place (``phase.atoms[4].label = "O3"``) runs no
        # validator, and two atoms on one path would share every edit (WP-2140)
        for phase in structure.phases:
            phase._refuse_repeated_labels()
        #: atom base path → the position its site symmetry is read at, for an
        #: atom whose stored coordinates say another.  A fit builds one table,
        #: at its start, so an atom it carried onto a special position keeps
        #: the freedoms it began with.  A history step drawn again hands in
        #: where that fit started (``refine._fitted_sites``, WP-1990).
        #: A rigid body's origin is in it too, where a fit left the body on a
        #: special position (``twins.keep_body_sites``, WP-2418).
        self._site_positions = {**body_sites_kept(structure), **(site_positions or {})}
        #: body origin base path → the position its site symmetry was read at
        self.body_sites: dict[str, tuple[float, float, float]] = {}
        #: ``True`` for the models of a history step.  A step holds no mark of
        #: :func:`~rietx.crystallography.twins.keep_landed_tensors`, and a
        #: tensor there that its position forbids is one a fit ended with.
        self._recorded = recorded
        #: ``True`` when this table is one pattern of a joint fit, so the
        #: wavelength count is somebody else's to make —
        #: :class:`~rietx.params.multi.MultiParameterTable`, the only object
        #: that can see the whole set (:func:`check_wavelength_freedom`).
        #: ``False`` (the default) is a single-pattern fit, where a free
        #: wavelength is refused here, in ``__init__``, like every other
        #: symmetry-of-the-problem refusal.
        self._joint = joint
        #: phases fitted without a structure by their own declaration, whose
        #: intensities do not carry ``Phase.scale`` (:meth:`_phase_absent`)
        self._declared_pawley = frozenset(
            str(ip) for ip, ph in enumerate(structure.phases)
            if ph.intensities == "pawley")
        #: the fit's own mode, which can make every phase one of those
        #: (:meth:`set_fit_mode`); ``None`` until a fit states it
        self._fit_mode: str | None = None
        #: the rows a stage run on this table left free
        #: (:meth:`note_moving_rows`): a value this fit refined is no standard
        self._stage_moved: set[str] = set()
        #: the rows free when the running stage settled its free
        #: set.  One that is fixed now was fixed by the run (a support hold, a
        #: collapse), which decides nothing about it (:meth:`wavelength_blocks`)
        self._settled_free: set[str] = set()
        #: phase indices the last answer could not see (:meth:`note_unseen`):
        #: they add nothing to the pattern, so their cells block no λ
        self._unseen: set[str] = set()
        #: the same as the last answer alone read them, which is what
        #: :meth:`wavelength_doubts` asks
        self._unseen_now: set[str] = set()
        #: the wavelengths this fit refined, by path: whether the last answer that
        #: moved one measured it (``MultiParameterTable.note_measured``)
        self.wavelength_measured: dict[str, bool] = {}
        #: phase indices whose cells an earlier run judged (:meth:`judge_cells`)
        self._judged: set[str] = set()
        #: the wavelengths a stage refined against a standard and a later one
        #: keeps fixed (``refine.settle_wavelength_fence``): still asked for, so
        #: each stage after asks again
        self.let_go: set[str] = set()
        #: the wavelengths free in the working state that this table would not
        #: free again (``Refinement._prepare_table``, which warns)
        self.not_restored: set[str] = set()
        #: whether the free λ was measured against a standard with no
        #: undecided cell beside it (:meth:`note_moving_rows`)
        self._on_standard = False
        #: phase index → why its cell pinned nothing when a stage last declined
        #: λ (:meth:`note_unpinned`), for ``WAVELENGTH_NOT_FREED``
        self.unpinned_said: dict[str, str] = {}
        #: the same for a cell that blocked λ, once a later stage frees it
        self._said_later: dict[str, str] = {}
        #: and the reason and remedy that go with them
        self.declined_because: tuple[str, str] | None = None
        #: the coordinates this table's site DOFs were numbered from.  A fit
        #: solves every stage on one table, so a site it lands on a special
        #: position leaves the models numbered differently from these rows
        #: (``Refinement._in_model_numbering``, WP-2418)
        self.numbered_from = coordinate_snapshot(structure, self._site_positions)
        #: each phase's name, in order, for a reader that holds no ``Structure``
        #: (``viz.snapshot``)
        self.phase_names = [p.name for p in structure.phases]
        self.entries: list[Entry] = []
        #: phase base path → the Stephens DOF vector of the *unit* isotropic
        #: limit (1 ppm), kept so :meth:`seed_stephens` can put a freed block
        #: on the isotropic ray without rebuilding the symmetry basis
        self._strain_unit: dict[str, np.ndarray] = {}
        #: the stage's strain cap, or ``None`` for "no claim made" —
        #: see :meth:`freeze_strain_cap`
        self._strain_cap: float | None = None
        #: the stage's size cap (a width, deg 2θ), or ``None`` for "no claim
        #: made" — see :meth:`freeze_size_cap`
        self._size_cap: float | None = None
        #: displacement DOF path → the coordinate rows anchored on it, as
        #: ``(path, coefficient)`` pairs.  Built where the anchor is built
        #: (:meth:`_collect_atom_coords`) rather than read back off a name,
        #: because "this entry is a displacement from a stored value" is a
        #: fact about how the row was constructed and nothing in the row says
        #: it — the ADP and Stephens DOFs spell their paths the same way and
        #: are absolute.  :meth:`rebase_anchored_dofs` is the one consumer.
        self._anchored_dofs: dict[str, tuple[tuple[str, float], ...]] = {}
        #: the anchored DOF paths :meth:`rebase_anchored_dofs` has already
        #: taken out of their coordinates on *this* table.  The correction is
        #: a subtraction from a stored constant, so it is not idempotent and a
        #: second application walks the coordinate the other way — exactly the
        #: defect it exists to end, mirrored.
        self._rebased: set[str] = set()
        #: the anchored DOF paths :meth:`reanchor_dofs` has corrected on this
        #: table — a subtraction from a stored constant, guarded as above
        self._reanchored: set[str] = set()
        #: path → a fixed positive factor between this table's *physical* value
        #: and the number the free column carries — see :meth:`apply_value_scale`.
        #: Empty for every single-pattern table, which is why an unscaled
        #: table's arithmetic is untouched: the rebuild writes the literal 1.0
        #: it always wrote, and ``x0``/``bounds`` skip the lookup's branch.
        self._value_scale: dict[str, float] = {}
        #: rows a caller tied (:meth:`set_tie`), beside the ones the symmetry,
        #: a body or a mode ties when the table is built
        self._caller_tied: set[str] = set()
        #: whether the values are a solve's answer (:meth:`commit`) and not an
        #: edit's: an answer may open the limit of a row the package places
        #: (:meth:`crossed_limits`), an edit is refused there
        self.holds_answer = False
        #: the rows whose limit :meth:`apply_to_models` opened on the models
        self._opened: set[str] = set()
        #: path → the unit its :class:`Parameter` declared, for every entry
        #: :meth:`_add` built.  Read by ``optimize.least_squares._fd_typicals``,
        #: which sizes a column's step by unit (WP-1936); kept
        #: beside :class:`Entry` rather than in it, because ``Entry`` mirrors
        #: ``ParameterRow`` field for field.
        self._units: dict[str, str | None] = {}
        #: atom base path (``phases.0.atoms.O3``) → the orthonormal frame of
        #: that site's allowed moment subspace, in crystal-axis rows.  Built
        #: here from the declared cell, rebuilt at every stage start by
        #: :meth:`reframe_moments` from the cell that stage starts from, and
        #: read by :meth:`_refresh_moment_components`.  The runners hand these
        #: to the forward model (:meth:`push_moment_frames`) rather than let each
        #: compile build its own, so there is exactly one frame per site per
        #: stage and the table is its authority (issue #598).
        self._moment_frames: dict[str, np.ndarray] = {}
        #: the nonlinear maps applied after the affine block, in order
        #: (WP-1804, ``params.derived``).  Empty for every table that declares
        #: no rigid body, and every reader below takes the affine path
        #: bit-for-bit when it is.
        self.derived: list[DerivedBlock] = []
        #: formula target → the tie each of its followers had before its block
        #: wrote them, which :meth:`remove_expression` gives back
        self._formula_ties: dict[str, dict[str, AffineTie]] = {}
        #: (body base path, body name, its block), in collection order
        #: (WP-1805): the write-back and the rigidity check walk this
        #: A body's rotation DOFs are the **anchored-rotation** kind (WP-1805),
        #: read off its block (``block.rotation_paths(bbase)``), which holds
        #: the anchor and the axes they turn about: the kind belongs to the
        #: group of rows, so a per-row field or a second map would restate
        #: what the block already knows (the maintainer's answer (a),
        #: 2026-10-08).  An increment δω = E·θ composed into the body's R₀
        #: and zeroed at every :meth:`commit`, so its value is a step within
        #: one stage and never a position; never read off a path's name, for
        #: ``_anchored_dofs``' reason, and never *in* ``_anchored_dofs``,
        #: whose subtraction rule is wrong for a rotation by O(δω²)
        #: (WP-1803's record), so nothing rebases one.
        self._bodies: list[tuple[str, str, DerivedBlock]] = []
        #: the cell blocks of ``Phase.parent_cell`` phases (WP-1419), declared
        #: before every body block, which reads a phase's cell
        self._cell_blocks: list[DerivedBlock] = []
        #: strain path → the amplitude at which the child's metric stops being
        #: positive definite, however it is combined (WP-1419); applied in
        #: :meth:`bounds` to a **free** strain, never stored on the entry
        self._strain_domain: dict[str, float] = {}
        #: body base path → its torsions' twist increments (WP-1808): the
        #: same anchored-rotation kind about one named axis each, composed
        #: into the torsion's ``angle`` and zeroed at every :meth:`commit`
        self._anchored_torsions: dict[str, tuple[str, ...]] = {}
        #: body base path → its Z-matrix internals' paths (WP-1814): absolute
        #: entries, in the block's column order; empty for a constant template
        self._zmatrix_paths: dict[str, tuple[str, ...]] = {}
        #: body base path → (the schema body, its member atoms on a special
        #: position): what the stage-start refusals of a free internal read
        #: (:meth:`refuse_free_internals`)
        self._zmatrix_bodies: dict[str, tuple[object, frozenset[str]]] = {}
        # per Z body on a special position, the dummy lines standing in for a
        # site image that a member is placed from
        # (``crystallography.bodies.zmatrix_image_standins``)
        self._zmatrix_standins: dict[str, list] = {}
        #: a body origin's displacement DOFs (they are in ``_anchored_dofs``
        #: too, being an atom-like site): with the rotations, the increments
        #: that restart at every build while the record moves, which is what
        #: :meth:`_refuse_body_increment_tie` refuses as a tie source
        self._body_origin_dofs: dict[str, tuple[str, ...]] = {}
        #: body base path → (q₀, R₀, E) as the last :meth:`commit` found them,
        #: so a stage that restores a collapsed phase to where it began can
        #: put the anchor back too (:meth:`restore_body_anchors`)
        self._precommit_anchor: dict[str, tuple] = {}
        #: body base path → φ₀ as the last :meth:`commit` found it (WP-1808)
        self._precommit_torsions: dict[str, np.ndarray] = {}
        #: phase index → its floating-origin declaration (WP-1912), for every
        #: phase with ``Phase.floating_origin`` set and a group whose origin
        #: floats.  Empty for every other table, and then nothing below runs:
        #: the table is the one every earlier version built.
        self._origin: dict[int, _OriginPhase] = {}
        #: path → (phase index, direction) of every entry the floating-origin
        #: fix holds (:meth:`_fix_origin`), the one authority for
        #: :attr:`origin_holds`.  Kept beside :class:`Entry`, whose ``held``
        #: it sets, because ``Entry`` mirrors ``ParameterRow`` field for field.
        self._origin_held: dict[str, tuple[int, tuple[int, int, int]]] = {}
        #: phase index → the floating directions no entry could be held for
        self._origin_unfixed: dict[int, list[tuple[int, int, int]]] = {}
        #: phase index → (direction, the tied phases it slides with, its first
        #: holdable candidate) for each direction a ``"centroid"`` phase slides
        #: along only together with another phase (:meth:`_fix_origin`, WP-2029)
        self._origin_tied: dict[int, list[tuple[tuple[int, int, int],
                                                tuple[int, ...], str | None]]] = {}
        #: phase index → ``(space_group, symmetry_operations)``, for every
        #: phase: what :meth:`_phase_floats` resolves, lazily, for a phase a
        #: cross-phase tie couples to a declaring one (WP-2029)
        self._phase_groups: dict[int, tuple] = {}
        #: phase index → (its floating directions, the coordinate rows its
        #: DOFs drive), filled by :meth:`_phase_floats` on first ask
        self._phase_floating: dict[int, tuple[tuple, tuple[str, ...]]] = {}
        #: the paths a caller marked through :meth:`set_held`, so that moving
        #: the origin fix off an entry leaves the caller's own hold on it
        self._caller_held: set[str] = set()
        #: path → the caller's refine setting for the row (WP-2341): ``True``
        #: (refine in every fit), ``False`` (fixed), ``None`` (left to the
        #: plan).  Kept beside :class:`Entry`, for :attr:`_origin_held`'s
        #: reason.  A row with its own ``Parameter`` takes that field; a
        #: derived row (a coordinate, ADP, Stephens or moment DOF) takes
        #: :func:`~rietx.schemas.common.combined_setting` over the sources it
        #: moves; a rigid body's rotation and torsion rows take their plain
        #: fields; a named variable takes its declaration.  Read through
        #: :meth:`setting` and :meth:`paths_with_setting`.
        self._settings: dict[str, bool | None] = {}
        #: derived row → the model paths its setting is computed from and
        #: written through to (WP-2341): a coordinate DOF's x, y, z, an ADP
        #: pattern's U^ij, a Stephens DOF's S_HKL (each where the basis moves
        #: it) and a moment DOF's three components.  Read by
        #: :meth:`setting_sources`.
        self._setting_sources: dict[str, tuple[str, ...]] = {}
        #: the rows held because their setting is ``False`` (WP-2341):
        #: marked in :meth:`_hold_fixed_settings` on every build, through
        #: ``Entry.held``, so no glob frees them.  A subset of
        #: :attr:`_caller_held`, since the model is the caller's; kept apart
        #: so :meth:`set_held` cannot release one (only the model can).
        self._setting_held: set[str] = set()
        #: the rows :meth:`set_held` was asked to hold, so a setting taken
        #: back (:meth:`change_setting`) leaves such a hold standing
        self._verb_held: set[str] = set()
        #: origin-held path → the ``vary`` its caller last asked for: the value
        #: it had when the fix took it, then whatever a glob reaching it set
        #: (:meth:`set_vary`).  Restored when the fix moves off the entry, so a
        #: take-back leaves the row as the caller left it, never silently fixed.
        self._origin_wanted: dict[str, bool] = {}
        #: phase base path → (its amplitude paths, which of them are invariant
        #: under the whole parent group, which sit at k = Γ, its
        #: ``Phase.parent_cell`` strain paths), for every phase with
        #: ``Phase.distortion_modes`` (WP-1419).  Built by
        #: :meth:`_collect_distortion_modes`; read by
        #: :meth:`_refuse_unseeded_distortion`.  Empty for every other table.
        self._distortion: dict[str, tuple[tuple[str, ...], tuple[bool, ...],
                                          tuple[bool, ...], tuple[str, ...]]] = {}
        # every fixed site at once, before the walk, which would stop at the
        # first (WP-1913, #728 item 4)
        if not recorded:        # a fit may have ended there with the flag set
            _refuse_fixed_but_free([base for base, _ in fixed_sites_asking_to_vary(
                structure, self._site_positions)])
        self._collect(structure, instrument)
        self._hold_fixed_settings()
        self._rebuild()
        if self._origin:
            self._fix_origin()
        for block in self._cell_blocks:
            self.add_derived(block)
        if self._bodies:
            # the stored atoms are checked against their bodies before the
            # blocks write them, so an edit of a body atom is refused rather
            # than silently undone; ``add_derived`` then validates each block
            # (locked outputs, declaration order, shapes) and writes its rows
            self._check_body_drift()
            for _, _, block in self._bodies:
                self.add_derived(block)
        if self._distortion:
            self._refuse_unseeded_distortion()

    # -- collection ----------------------------------------------------
    def _add(self, path: str, p: Parameter, *, force_fixed: bool = False,
             tie: AffineTie | None = None, unit: str | None = None) -> None:
        # every entry is refined in its own units (WP-1938); ``unit`` is the
        # one this table's pattern gives it where that is not the schema's
        # (a bank's size pair, #1548 review item 12)
        self.entries.append(Entry(
            path=path, value=p.value, vary=p.vary is True and not force_fixed and tie is None,
            lo=p.min, hi=p.max, tie=tie,
            locked=force_fixed,
        ))
        self._settings[path] = p.vary
        self._units[path] = p.unit if unit is None else unit

    def _hold_fixed_settings(self) -> None:
        """Hold every row whose setting is ``False``, so no glob frees it (WP-2341).

        Clause 2 of the design: a plan's ``turn_on`` skips a row the caller
        fixed and the stage records it (``StageResult.blocked_by_hold``).  The
        mechanism is ``Entry.held``, which :meth:`set_vary` already declines
        to free, so every plan, verb and package lift gets the same answer and
        no call site has to remember it.  A tied or locked row is left alone:
        a tie or a lock outranks the setting (clause 7), and neither moves.
        """
        for e in self.entries:
            if (self._settings.get(e.path) is False
                    and e.tie is None and not e.locked):
                e.held = True
                e.vary = False
                self._caller_held.add(e.path)
                self._setting_held.add(e.path)

    def setting(self, path: str) -> bool | None:
        """The caller's refine setting for ``path``: ``True``, ``False`` or ``None``.

        ``None`` too for a path the table does not hold.  A derived row's is
        computed from its sources (:func:`~rietx.schemas.common.combined_setting`).
        """
        return self._settings.get(path)

    def paths_with_setting(self, value: bool) -> list[str]:
        """Every row whose setting is ``value`` (``True`` or ``False``), in entry order."""
        return [e.path for e in self.entries if self._settings.get(e.path) is value]

    def held_by_setting(self, path: str) -> bool:
        """Is ``path`` held because its setting is ``False`` (WP-2341)?"""
        return path in self._setting_held

    def setting_sources(self, path: str) -> tuple[str, ...]:
        """The model paths a derived row's setting is read from and written to.

        A coordinate DOF's x, y, z, an ADP pattern's U^ij and a Stephens DOF's
        S_HKL, each where the basis moves it, and a moment DOF's three
        components.  ``()`` for every other row, which carries its own.
        """
        return self._setting_sources.get(path, ())

    def takes_setting(self, path: str, user_ties: Iterable[str] = ()) -> bool:
        """Can ``path`` carry a refine setting a caller writes (WP-2341, clause 7)?

        A locked row cannot: symmetry or the model fixes it.  A tied row cannot
        either, with one exception: a source of a derived row (x, y, z on their
        coordinate DOFs, U^ij on the ADP patterns, S_HKL on the Stephens DOFs),
        whose tie is the package's reparameterisation rather than a constraint.
        ``user_ties`` names the caller's own ties, which outrank the setting on
        such a row too.
        """
        i = self._paths.get(path)
        if i is None:
            return False
        e = self.entries[i]
        if e.locked:
            return False
        if e.tie is None:
            return True
        if path in set(user_ties):
            return False
        return any(path in s for s in self._setting_sources.values())

    def model_parameters(self, structure: Structure, instrument: Instrument, *,
                         create_absent: bool = False) -> dict[str, Parameter]:
        """Every table path that is a ``Parameter`` on the models, to that object.

        :meth:`apply_to_models`' own walk, so a write through it lands where a
        value write would (a neutron source's wavelengths).  The rows with no
        ``Parameter`` (derived DOFs, a rigid body's rotation and torsions, a
        named variable) are absent.  A texture term the block left out is
        absent too unless ``create_absent``, which inserts it into the model
        at the value the table holds, as :meth:`apply_to_models` does: a
        lookup must not add terms to a model it only reads.
        """
        out: dict[str, Parameter] = {}

        def put(p: Parameter, path: str) -> None:
            out[path] = p

        def put_row(p: Parameter, path: str) -> None:
            if not _bank_absent(instrument, path):
                out[path] = p

        self._walk_model_parameters(structure, instrument, put, put_row,
                                    create_absent=create_absent)
        return out

    def write_setting(self, structure: Structure, instrument: Instrument,
                      paths: Iterable[str], vary: bool | None, *,
                      all_or_nothing: bool = False) -> list[str]:
        """Write the refine setting ``vary`` for ``paths`` onto the models (WP-2341).

        A row with its own ``Parameter`` takes it on that field.  A derived row
        writes through to the sources it moves (:meth:`setting_sources`), one
        DOF at a time, so fixing one DOF of a site leaves another's sources
        alone.  A rigid body's rotation rows share ``rotation_vary``, and a
        torsion row writes its ``BodyTorsion.vary``.  Returns the paths it could
        not place on the models: a named variable, whose setting lives on the
        refinement, or a path the models lack.  With ``all_or_nothing`` a call
        that misses any path writes none, so a caller refusing the miss leaves
        the models as it found them.  Which paths may take a setting is the
        caller's question (:meth:`takes_setting`).
        """
        params = self.model_parameters(structure, instrument)
        missed: list[str] = []
        writes: list[Callable[[], None]] = []

        def assign(obj, attr: str) -> Callable[[], None]:
            return lambda: setattr(obj, attr, vary)

        for path in paths:
            sources = self._setting_sources.get(path)
            targets = sources if sources else (path,)
            for target in targets:
                p = params.get(target)
                if p is None and ".texture." in target:
                    # a texture term the block left out gains its entry only
                    # when it is itself the target
                    p = self.model_parameters(structure, instrument,
                                              create_absent=True).get(target)
                if p is not None:
                    writes.append(assign(p, "vary"))
                    continue
                m = _ROTATION_PATH.match(target) or _TWIST_PATH.match(target)
                if m is None:
                    missed.append(target)
                    continue
                body = structure.phases[int(m["ip"])].rigid_bodies[int(m["b"])]
                if m.re is _ROTATION_PATH:
                    writes.append(assign(body, "rotation_vary"))
                else:
                    writes.append(assign(body.torsions[int(m["t"])], "vary"))
        if missed and all_or_nothing:
            return missed
        for write in writes:
            write()
        return missed

    def change_setting(self, paths: Iterable[str], vary: bool | None) -> None:
        """Take a setting :meth:`write_setting` wrote onto this table in place.

        For a table a refinement keeps between fits (a joint fit's, whose ties
        and holds live on it).  ``Refinement`` builds a new table instead.  A
        derived row's setting is computed again from its sources, and a rigid
        body's rotation rows change together, as the models hold them.
        """
        written: set[str] = set()
        for path in paths:
            m = _ROTATION_PATH.match(path)
            written.update(
                (q for q in self._settings if q.startswith(path.rsplit(".", 1)[0] + "."))
                if m else self._setting_sources.get(path) or (path,))
        self._settings.update(dict.fromkeys(written, vary))
        for row, sources in self._setting_sources.items():
            if written.intersection(sources):
                self._settings[row] = combined_setting(
                    self._settings.get(q) for q in sources)
        for e in self.entries:
            if e.path in self._setting_held and self._settings.get(e.path) is not False:
                self._setting_held.discard(e.path)
                if e.path not in self._verb_held:
                    self._caller_held.discard(e.path)
                    e.held = False
        self._hold_fixed_settings()
        if self._origin:
            self._fix_origin()
        else:
            self._rebuild()

    def _collect(self, structure: Structure, instrument: Instrument) -> None:
        # **What a time-of-flight bank cannot use, it does not register, or
        # force-fixes** (#442, WP-1073).  The TOF forward branch
        # (``model.forward_tof``) shares the reflection list, |F|², the cell and
        # the background with the constant-wavelength one and shares no
        # *instrument* width and no *position offset* with it: the resolution
        # is ``ProfileTOF``'s polynomials in d, and the flight time comes from
        # DIFC/DIFA/TZERO/DIFB.  The Caglioti terms, the degree ``zero_shift``
        # and the two 2θ specimen aberrations have a bank-side counterpart and
        # are absent from a bank's table (``BANK_ABSENT_PATHS``); the phase-side
        # terms below that branch cannot use are force-fixed rather than
        # merely unfree — a free entry there is a dead column, one the solver
        # moves and the model ignores, and ``set_vary`` would hand it out to any
        # glob without objecting.
        tof = instrument.source.kind == "neutron_tof"
        for ip, phase in enumerate(structure.phases):
            sg = resolve_group(phase.space_group, phase.symmetry_operations)
            self._phase_groups[ip] = (phase.space_group, phase.symmetry_operations)
            base = f"phases.{ip}"
            # the two records of one parent agree, or neither can be read
            # (``model_copy`` skips the ``Phase`` validator that asks this too)
            reason = _parent_records_disagree(phase.distortion_modes, phase.parent_cell)
            if reason is not None:
                raise ValueError(f"{base}: {reason}")
            if phase.parent_cell is not None:
                self._collect_parent_cell(base, sg, phase)
            else:
                # The cell ties come from the *setting*, not from the crystal
                # system alone: a c-unique monoclinic symbol fixes β, not γ,
                # and an R group on rhombohedral axes ties c←a and α=β=γ rather
                # than leaving c free (WP-1036, symmetry.CellConstraints).
                self._collect_cell(f"{base}.cell", sg, phase.cell)
            self._add(f"{base}.scale", phase.scale)
            self._collect_modulation(base, phase)
            # **A declared extinction is refinable on both arms.**  It was
            # force-fixed on the time-of-flight arm until T-3, because
            # ``compile_tof_model`` refused a declared one; Sabine's variable x carries λ only as
            # (λ/V)², so the constant-wavelength function takes an array of
            # per-reflection wavelengths unchanged and there is nothing left to
            # refuse.  March-Dollase below is the case that still is: it
            # averages over a reflection's symmetry orbit at the *measured*
            # angle, and on a bank every reflection shares one angle, so the
            # correction has a different form here rather than a different
            # value.  A parameter the forward branch refuses is force-fixed
            # rather than merely unfree (WP-1073) — and with a second
            # consequence that made it visible: ``Refinement.suggest`` probes
            # every held-but-*refinable* row by seeding it off its softplus
            # floor, so a merely unfree one is seeded to a non-zero value and
            # the probe's own recompile is refused mid-``summary()``.
            if phase.extinction is not None:
                self._add(f"{base}.extinction", phase.extinction)
            if phase.preferred_orientation is not None:
                self._add(f"{base}.preferred_orientation.r",
                          phase.preferred_orientation.r, force_fixed=tof)
            self._collect_texture(base, sg, phase, tof=tof)
            # peak equations (WP-2107): each coefficient is an ordinary entry,
            # so bounds, holds, ties and esds need no new path
            for j, eq in enumerate(phase.peak_equations):
                for name, p in eq.coefficients.items():
                    self._add(f"{base}.peak_equations.{j}.{name}", p)
            # **The four sample widths are refinable on both arms** (T-3c).
            # They were force-fixed on the flight-time arm until then, and the
            # reason given was that the branch could not use them; it can.  A
            # crystallite size and a microstrain broaden every peak of a phase
            # on a bank exactly as they do on a scan — ΔT = DIFC·(K/L)·d² and
            # ΔT = DIFC·ε·d (``model.profiles.tof.tof_sample_gamma``) — and
            # they are properties of the *specimen*, so they are the columns a
            # joint constant-wavelength + time-of-flight fit shares.  What
            # differs between the arms is only the **unit** the size pair is
            # stored in, and only the size pair: a strain coefficient is
            # λ-free and means the same number of degrees everywhere, while a
            # size coefficient is (180/π)·K·λ/L and is a length only through a
            # wavelength, which a white beam does not have.  So on a
            # ``neutron_tof`` table ``lor_size`` holds K/L in Å⁻¹ and
            # ``gauss_size`` its square in Å⁻²
            # (``model.forward_tof.sample_broadening_terms``).  A mixed fit
            # sharing the column would convert between the two units the way
            # WP-1131's map does between two wavelengths; the joint
            # fit does it (T-5c, ``params.multi.size_value_scales``).
            # registered in the unit the bank holds, never the schema's deg
            # (#1548 review, item 12): K/L in Å⁻¹ and its square in Å⁻²
            self._add(f"{base}.lor_size", phase.lor_size,
                      unit=(BANK_SIZE_UNITS if tof else SCAN_SIZE_UNITS)["lor_size"])
            # a Stephens block owns the tanθ Lorentzian channel outright: its
            # isotropic direction is the same column, so lor_strain is locked
            # and the width law reads zero for it (the Atom.aniso ⇒ biso
            # bargain, one level up; CompiledModel.lor_strain_term, WP-1467)
            self._add(f"{base}.lor_strain", phase.lor_strain,
                      force_fixed=phase.microstrain is not None)
            self._add(f"{base}.gauss_size", phase.gauss_size,
                      unit=(BANK_SIZE_UNITS if tof else SCAN_SIZE_UNITS)["gauss_size"])
            self._add(f"{base}.gauss_strain", phase.gauss_strain)
            # **The magnetic pair exists only on a phase that has a magnetic
            # component to broaden** (WP-1343).  Registering them on every
            # phase would put two rows in every table in the package for a
            # term whose forward model is `None` there — the declared-name
            # trap — so a phase with no ``magnetic_symmetry`` carries neither
            # path at all and no stage can free what it does not have.  The
            # schema refuses a non-zero *value* there for the same reason,
            # which is the half a table cannot state.
            if phase.magnetic_symmetry is not None:
                # **Force-fixed where this pattern carries no magnetic
                # component**, the WP-1073 rule: on an X-ray source (or a
                # phase declaring no moment) the forward model never draws
                # the second family, so a free width would be a dead column —
                # and ``run_least_squares`` refuses one by name, which a plan
                # freeing ``phases.*.magnetic_lor_*`` would hit with advice
                # it cannot take.  Not in a joint table: there a neutron
                # pattern shares the entry and does see it.
                off = (not self._joint
                       and not _magnetic_component_drawn(phase, instrument))
                self._add(f"{base}.magnetic_lor_size", phase.magnetic_lor_size,
                          force_fixed=off)
                self._add(f"{base}.magnetic_lor_strain",
                          phase.magnetic_lor_strain, force_fixed=off)
            self._collect_microstrain(base, sg, phase, tof=tof)
            owner = {label: (body.name, f"{base}.rigid_bodies.{b}",
                             f", {base}.rigid_bodies.{b}.zmatrix.*" if body.zmatrix else "")
                     for b, body in enumerate(phase.rigid_bodies)
                     for label in body.atoms}
            moved = self._collect_distortion_modes(base, phase)
            for j, atom in enumerate(phase.atoms):
                site = _atom_paths.base(ip, phase.atoms, j)
                if atom.label in owner:
                    self._collect_body_atom_coords(site, atom, *owner[atom.label])
                elif j in moved:
                    self._collect_mode_atom_coords(site, sg, phase, j)
                else:
                    self._collect_atom_coords(site, sg, atom)
                self._add(f"{site}.occ", atom.occ)
                self._collect_atom_adps(site, sg, atom)
                self._collect_atom_moment(site, phase, atom)
            for b, body in enumerate(phase.rigid_bodies):
                self._collect_body(base, sg, phase, b, body)
            if phase.floating_origin is not None:
                self._declare_origin(ip, sg, phase)

        self._add_instrument_row(instrument, "instrument.zero_shift",
                                 instrument.zero_shift)
        self._collect_instrument(instrument)

    def _collect_cell(self, prefix: str, sg, cell) -> None:
        """Six cell entries under ``prefix``, tied and fixed as ``sg`` says."""
        constraints = cell_constraints(sg)
        check_cell_angles(sg, {name: getattr(cell, name).value
                               for name in ("alpha", "beta", "gamma")})
        stored = {name: getattr(cell, name).value for name in _CELL_NAMES}
        check_cell_ties(sg, stored, prefix=prefix)
        for name in _CELL_NAMES:
            p: Parameter = getattr(cell, name)
            if name in constraints.ties:
                self._add(f"{prefix}.{name}", p, tie=AffineTie.identity(
                    f"{prefix}.{constraints.ties[name]}"))
            elif name in constraints.fixed_angles:
                self._add(f"{prefix}.{name}", p, force_fixed=True)
            else:
                self._add(f"{prefix}.{name}", p)

    def _collect_modulation(self, base: str, phase) -> None:
        """qx, qy and qz of a modulated phase, as its line gives them (WP-2420).

        The shape of :meth:`_collect_cell`: a free component is an entry, a tied
        one an affine tie to its sources (``qy`` = ``qx`` on ``(α,α,0)``, ``qy``
        = 1/3 - ``qx`` on ``(α,1/3-α,0)``), and an exact one is locked at the
        line's own fraction, never at the stored float.
        """
        for path, p, rule in component_parameters(base, phase):
            if rule is None:
                self._add(path, p)
            elif rule.terms:
                self._add(path, p, tie=AffineTie(
                    terms=tuple((src, float(a)) for src, a in rule.terms),
                    const=float(rule.const)))
            else:
                self._add(path, p.model_copy(update={"value": float(rule.const)}),
                          force_fixed=True)

    def _collect_parent_cell(self, base: str, sg, phase) -> None:
        """The cell of a phase that states it through its parent (WP-1419).

        The parent's six entries go in under ``{base}.parent_cell.cell``,
        constrained by the **parent's** group, then one entry per Γ strain
        the child's group allows (``{base}.parent_cell.strain.j``), then the
        child's own six entries **locked**: a :class:`~rietx.params.
        parent_cell.ParentCellBlock`, declared after collection, is their one
        writer.  The child's own group is never asked for cell constraints,
        which is the point: its axes need not be conventional for its point
        group (a C-centred type in a primitive doubled cell), and the metric
        it allows is the parent's plus the strains.

        Refused by name: a child group that is not a subgroup of the parent's
        under the transform, a strain list of the wrong length (the message
        says the right one), and a stored child cell that is not the one the
        parent and strains give, beyond :data:`PARENT_CELL_DRIFT_TOL` — an
        edit of the child's cell would otherwise be overwritten silently, as a
        body atom's would (``_check_body_drift``).
        """

        declared = phase.parent_cell
        try:
            parent_sg = resolve_group(declared.space_group)
        except (RuntimeError, ValueError) as exc:
            raise ValueError(
                f"{base}.parent_cell.space_group {declared.space_group!r} is not "
                f"a space group this package resolves ({exc})") from exc
        self._collect_cell(f"{base}.parent_cell.cell", parent_sg, declared.cell)
        p_matrix, basis = parent_cell_basis(base, sg, declared, parent_sg)
        strains = [f"{base}.parent_cell.strain.{j}" for j in range(len(basis))]
        for path, p in zip(strains, declared.strain, strict=True):
            self._add(path, p)
        for name in _CELL_NAMES:
            self._add(f"{base}.cell.{name}", getattr(phase.cell, name),
                      force_fixed=True)
        self._guard_strain_domain(base, declared, parent_sg, strains, basis)
        block = child_cell_block(base, phase, parent_sg, p_matrix, basis, strains)
        self._cell_blocks.append(block)

    def _guard_strain_domain(self, base: str, declared, parent_sg, strains: list[str],
                             basis: np.ndarray) -> None:
        """Where the child's metric stays positive definite, by name (WP-1419).

        G′ = Pᵀ·(G + 2·L·E·L)·P with G = L·C·L (L the parent's lengths, C its
        cosine matrix) is positive definite exactly when C + 2E is, P being
        invertible.  A stored amplitude outside that is a model to refuse here
        (a negative diagonal under ``sqrt`` is a NaN mid-solve, and the
        cosine clip in ``cell_from_metric`` would hide the off-diagonal case).
        A **freed** strain is bounded in :meth:`bounds`, per amplitude, at
        (1 − PARENT_STRAIN_PD_MARGIN)·λ_min(C)/(2·n·‖Eⱼ‖₂): the sum of the n
        amplitudes' spectral norms then stays under λ_min(C), which keeps
        C + 2E positive definite for any combination (Weyl's inequality).
        A sufficient box, not the cone itself: the equal split binds first
        when one amplitude carries the strain, stopping it at 1/n of the room
        that amplitude would have alone while the metric is still far from
        singular.  On a hexagonal parent (λ_min(C) = ½) with four strains that
        is about 0.066 to 0.088 depending on ‖Eⱼ‖₂, roughly six times the real
        strains the ½ fraction was weighed against; a fit reaching it is
        reported as a bound hit.  The box is derived from the parent's
        cell at this build (re-read each stage, like every bound) rather than
        a tuned number.  A parent angle freed in the same
        stage moves λ_min within the stage; the stage's next build re-reads it.
        """
        if len(basis) == 0:
            return
        from ..crystallography.lattice import direct_metric_tensor

        cons = cell_constraints(parent_sg)
        values = {n: getattr(declared.cell, n).value for n in _CELL_NAMES}
        for name, src in cons.ties.items():
            values[name] = values[src]
        g = np.asarray(direct_metric_tensor(*(values[n] for n in _CELL_NAMES)),
                       dtype=np.float64)
        lengths = np.sqrt(np.diag(g))
        cosines = g / np.outer(lengths, lengths)
        lam_min = float(lapack.eigvalsh(cosines)[0])
        amplitudes = np.array([p.value for p in declared.strain], dtype=np.float64)
        strained = cosines + 2.0 * np.tensordot(amplitudes, basis, axes=1)
        if not float(lapack.eigvalsh(strained)[0]) > 0.0:
            raise ValueError(
                f"{base}.parent_cell.strain {amplitudes.tolist()} makes the "
                f"child's metric not positive definite (its smallest "
                f"eigenvalue is {float(lapack.eigvalsh(strained)[0])!r} "
                f"against {lam_min!r} unstrained): that is not a lattice. "
                f"Use smaller amplitudes")
        for path, e_j in zip(strains, basis, strict=True):
            # E is symmetric, so its spectral norm is its largest |eigenvalue|
            norm = float(np.max(np.abs(lapack.eigvalsh(e_j))))
            if norm > 0.0:
                self._strain_domain[path] = ((1.0 - PARENT_STRAIN_PD_MARGIN) * lam_min
                                             / (2.0 * len(basis) * norm))

    def _collect_texture(self, base: str, sg, phase, *, tof: bool = False) -> None:
        """One ``phases.i.texture.<name>`` entry per term the Laue class allows.

        The coefficients are the parameters, with no DOF indirection, because
        each basis function is symmetric by construction
        (``crystallography.spherical_harmonics``).  A term the block leaves out
        enters at C = 0, held.  Two refusals need the Laue class, so they are
        made here and not in the schema (WP-1035's rule): an order with no
        allowed term, and a name the class does not allow.  Force-fixed on a
        bank, which ``compile_tof_model`` refuses a texture on (the WP-1073
        rule the March-Dollase row above follows).
        """
        block = phase.texture
        if block is None:
            return
        names = texture_names(sg, block.order, phase.cell.lengths_angles())
        if not names:
            raise ValueError(
                f"{base}.texture: order {block.order} allows no term in the Laue "
                f"class of {phase.space_group!r}. The lowest order that allows "
                f"one is {lowest_texture_order(sg)}")
        unknown = sorted(set(block.coefficients) - set(names))
        if unknown:
            raise ValueError(
                f"{base}.texture: {', '.join(unknown)} is not a term the Laue "
                f"class of {phase.space_group!r} allows. To order {block.order} "
                f"it allows {', '.join(names)}")
        for name in names:
            p = block.coefficients.get(name) or Parameter(value=0.0)
            self._add(f"{base}.texture.{name}", p, force_fixed=tof)

    def _collect_microstrain(self, base: str, sg, phase, *,
                             tof: bool = False) -> None:
        """Stephens S_HKL enter θ through Laue-symmetry-allowed patterns.

        The rank-4 twin of :meth:`_collect_atom_adps`: the phase contributes
        ``phases.i.microstrain.dof.k`` parameters, one per allowed pattern
        (``crystallography.stephens``), and the fifteen components become
        affine rows S = Σₖ Bₖ·θₖ.  **Absolute**, like the ADP patterns — the
        basis spans the whole allowed subspace, so writing S this way enforces
        the lattice symmetry exactly and coefficients outside it are an error
        rather than something to symmetrise.  Components the symmetry forces to
        zero are locked; the DOFs are unbounded, because σ²(M) ≥ 0 couples all
        fifteen and cannot be a box (positivity is a guard — the same argument
        that keeps the ADP cone out of ``bounds``).

        An all-zero block is the exact no-broadening identity, so it is allowed
        to *exist*; refining from there is not.  Λ ∝ √Σ has unbounded slope at
        the origin, so the first Jacobian column would be enormous and TRF's
        first step garbage, and that is not something to discover from a bad
        fit.  ``Stage(seed=…)`` cannot help: it lifts a row on a floor at or
        above zero, and these DOFs are unbounded.
        """
        block = phase.microstrain
        if block is None:
            return
        basis = strain_basis(rotation_matrices(sg))  # (n_free, 15)
        s0 = np.array(block.values(), dtype=np.float64)
        coef, *_ = lapack.lstsq(basis.T.astype(np.float64), s0, rcond=None)
        residual = basis.T @ coef - s0
        scale = max(float(np.abs(s0).max()), 1.0)
        if float(np.abs(residual).max()) > 1e-6 * scale:
            raise ValueError(
                f"{base}.microstrain: the coefficients {s0.tolist()} are not "
                f"compatible with the lattice symmetry, which allows only "
                f"{basis.tolist()} in {list(S_NAMES)}; the nearest allowed set "
                f"is {(basis.T @ coef).tolist()}")
        want_vary = any(getattr(block, n).vary is True for n in S_NAMES)
        if want_vary and not np.any(s0):
            raise ValueError(
                f"{base}.microstrain: every S_HKL is zero, which is the point "
                "where the √ of the width law has unbounded slope — refining "
                "from there gives a meaningless first step.  Start from the "
                "isotropic limit instead: "
                "StephensStrain.isotropic(microstrain_ppm, phase.cell)")
        dof_paths = [f"{base}.microstrain.dof.{k}" for k in range(len(basis))]
        for v, name in enumerate(S_NAMES):
            p: Parameter = getattr(block, name)
            terms = tuple((dof_paths[k], float(basis[k][v]))
                          for k in range(len(basis)) if basis[k][v] != 0)
            if terms:
                self._add(f"{base}.microstrain.{name}", p, tie=AffineTie(terms=terms))
            else:
                # symmetry forces this monomial to vanish, so it is locked *at
                # zero* rather than at whatever the caller passed: the residual
                # check above has already bounded that to roundoff (the
                # isotropic seed goes through a matrix inverse), and carrying
                # the noise forward would break the symmetry the basis exists
                # to enforce exactly
                self.entries.append(Entry(
                    path=f"{base}.microstrain.{name}", value=0.0, vary=False,
                    lo=p.min, hi=p.max, locked=True))
                self._settings[f"{base}.microstrain.{name}"] = p.vary
        for k, path in enumerate(dof_paths):
            # ``locked`` on a time-of-flight bank: ``strain_width_deg`` returns
            # a width in deg 2θ, which is not a microsecond, so
            # ``compile_tof_model`` refuses a declared block outright — the DOF
            # rows exist for the paths' sake and cannot be freed (WP-1073).
            # Its setting is its sources' (WP-2341): the S_HKL it moves.
            setting = combined_setting(getattr(block, S_NAMES[v]).vary
                                       for v in range(len(S_NAMES))
                                       if basis[k][v] != 0)
            self.entries.append(Entry(path=path, value=float(coef[k]),
                                      vary=setting is True and not tof,
                                      lo=-np.inf, hi=np.inf,
                                      locked=tof))
            self._settings[path] = setting
            self._setting_sources[path] = tuple(
                f"{base}.microstrain.{S_NAMES[v]}" for v in range(len(S_NAMES))
                if basis[k][v] != 0)
        # S scales as microstrain², so one unit-ppm projection serves any seed
        unit, *_ = lapack.lstsq(
            basis.T.astype(np.float64),
            isotropic_coefficients(phase.cell.lengths_angles(), 1.0), rcond=None)
        self._strain_unit[base] = unit

    def _collect_atom_coords(self, base: str, sg, atom) -> None:
        """Coordinates enter θ through site-symmetry displacement DOFs.

        Each site contributes ``…dof.k`` parameters — one per site-symmetry-
        allowed direction (``crystallography.wyckoff``) — and x, y, z become
        affine rows x = x₀ + Σₖ Bₖ·θₖ anchored at the compile-time position.
        Fully fixed special positions contribute none (their coordinates are
        locked); ``vary=True`` on any coordinate of such a site is an error,
        which ``__init__`` raises for every such site before the walk
        (:func:`fixed_sites_asking_to_vary`).
        A vary request on a constrained-but-free site frees *all* of the
        site's DOFs — per-axis intent does not map onto rows such as [1,1,0].
        DOFs are unbounded displacements; bounds declared on x/y/z do not
        constrain them.
        """
        xyz = _symmetry_position(base, atom, self._site_positions)
        basis = coordinate_basis(stabilizer_rotations(sg, xyz))
        dof_paths = [f"{base}.dof.{k}" for k in range(len(basis))]
        for c_idx, c in enumerate(("x", "y", "z")):
            p: Parameter = getattr(atom, c)
            terms = tuple((dof_paths[k], float(basis[k][c_idx]))
                          for k in range(len(basis)) if basis[k][c_idx] != 0)
            if terms:
                self._add(f"{base}.{c}", p, tie=AffineTie(terms=terms, const=p.value))
            else:
                self._add(f"{base}.{c}", p, force_fixed=True)
        for k, path in enumerate(dof_paths):
            # a DOF's setting is that of the coordinates it moves (WP-2341)
            setting = combined_setting(getattr(atom, c).vary
                                       for c_idx, c in enumerate(("x", "y", "z"))
                                       if basis[k][c_idx] != 0)
            self.entries.append(Entry(path=path, value=0.0, vary=setting is True,
                                      lo=-np.inf, hi=np.inf))
            self._settings[path] = setting
            self._setting_sources[path] = tuple(
                f"{base}.{c}" for c_idx, c in enumerate(("x", "y", "z"))
                if basis[k][c_idx] != 0)
            self._anchored_dofs[path] = tuple(
                (f"{base}.{c}", float(basis[k][c_idx]))
                for c_idx, c in enumerate(("x", "y", "z")) if basis[k][c_idx] != 0)

    def _collect_distortion_modes(self, base: str, phase) -> set[int]:
        """One absolute amplitude per mode of ``Phase.distortion_modes`` (WP-1419).

        Each mode contributes ``phases.i.distortion_modes.modes.m.amplitude``
        (Å), built in one pass here rather than through ``Refinement.tie``
        (480 tie calls took 202 s on #286's kickoff; the block takes
        milliseconds).  Returns the indices of the atoms some mode moves, whose
        coordinates :meth:`_collect_mode_atom_coords` then derives from these
        entries.  The amplitudes are unbounded, like the ADP and Stephens DOFs:
        a sign is a domain label, so no box is physical.
        """
        modes = phase.distortion_modes
        if modes is None:
            return set()
        paths = []
        for m, mode in enumerate(modes.modes):
            path = f"{base}.distortion_modes.modes.{m}.amplitude"
            self._add(path, mode.amplitude)
            paths.append(path)
        strains = () if phase.parent_cell is None else tuple(
            f"{base}.parent_cell.strain.{j}" for j in range(len(phase.parent_cell.strain)))
        self._distortion[base] = (
            tuple(paths), tuple(mode.parent_invariant for mode in modes.modes),
            tuple(all(Fraction(c).denominator == 1 for c in mode.k) for mode in modes.modes),
            strains)
        return _mode_moved_atoms(phase)

    def _collect_mode_atom_coords(self, base: str, sg, phase, j: int) -> None:
        """An atom a distortion mode moves: x, y, z derived from the amplitudes.

        The rows are x = base + Σ_ν A_ν·v_ν (child fractions), one per
        coordinate, with the record's ``base`` as the constant, **never the
        stored coordinate** (WP-1419).  That is what makes the amplitude
        absolute: no anchored displacement DOF exists for the atom, so
        :attr:`anchored_dof_paths` does not list it and no re-basing
        (WP-1432) can reach it, and a rebuild reproduces the coordinate from
        the amplitudes alone.  The mode basis is complete (Σ n_modes equals the
        child's free coordinates, asserted by ``distortion_basis``), so freeing
        no coordinate DOF here loses no freedom.  A coordinate no mode moves is
        held at the stored value, as a fixed special position's is.

        Three refusals, each naming what to do.  A coordinate declared
        ``vary=True``: the amplitudes are its one writer.  A stored coordinate
        further than :data:`DISTORTION_DRIFT_TOL` from ``base + Σ A·v``: an
        edit of a derived coordinate, which a silent rewrite would undo.  A
        mode vector outside the atom's site-symmetry subspace (R·v ≠ v for a
        rotation of the base position's stabiliser, past
        :data:`DISTORTION_SITE_TOL`): the
        orbit expansion would then carry the field onto the atom's own images
        with the wrong sign, which is the case where the phase's group and the
        mode field's stabiliser differ (milestone row D).
        """
        atom = phase.atoms[j]
        modes = phase.distortion_modes
        label = f"{base} ({atom.label!r})"
        if any(getattr(atom, c).vary for c in ("x", "y", "z")):
            raise ValueError(
                f"{label} is moved by distortion modes; its coordinates are derived "
                "from the mode amplitudes — refine "
                "phases.*.distortion_modes.modes.*.amplitude and set vary=False here")
        xyz = np.array([atom.x.value, atom.y.value, atom.z.value], dtype=np.float64)
        origin = np.array(modes.base[j], dtype=np.float64)
        vectors = np.array([mode.vectors[j] for mode in modes.modes], dtype=np.float64)
        amps = np.array([mode.amplitude.value for mode in modes.modes], dtype=np.float64)
        # the site symmetry at the base: a vector the site forbids moves the
        # stored atom off its special position, where the stored coordinate's
        # own stabiliser no longer sees the operation it breaks
        rotations = stabilizer_rotations(sg, origin)
        for mode, v in zip(modes.modes, vectors, strict=True):
            size = float(np.abs(v).max())
            if size == 0.0:
                continue
            off = max(float(np.abs(np.asarray(r, dtype=np.float64) @ v - v).max())
                      for r in rotations)
            if off > DISTORTION_SITE_TOL * size:
                raise ValueError(
                    f"{label}: distortion mode {mode.irrep} #{mode.index} ({mode.site}) "
                    f"moves it by {v.tolist()} per Å, which its site symmetry does not "
                    f"allow (R·v − v up to {off:.3g}); the phase's group carries an "
                    "operation the mode field is not invariant under.  Restate the "
                    "child with displacive_statement, whose group is the field's own")
        placed = origin + amps @ vectors
        drift = np.abs(xyz - placed)
        if float(drift.max()) > DISTORTION_DRIFT_TOL:
            c = "xyz"[int(np.argmax(drift))]
            raise ValueError(
                f"{label}.{c} = {xyz['xyz'.index(c)]!r} but its distortion modes place it "
                f"at {placed['xyz'.index(c)]!r} (base + Σ amplitude·vector).  The "
                "coordinates of a mode-moved atom are derived: move it with "
                "set_values on phases.*.distortion_modes.modes.*.amplitude, or restate "
                "the child with displacive_statement")
        paths = self._distortion[f"phases.{_atom_paths.split(base).phase}"][0]
        for c_idx, c in enumerate(("x", "y", "z")):
            p: Parameter = getattr(atom, c)
            terms = tuple((paths[m], float(vectors[m, c_idx]))
                          for m in range(len(paths)) if vectors[m, c_idx] != 0.0)
            if terms:
                self._add(f"{base}.{c}", p,
                          tie=AffineTie(terms=terms, const=float(origin[c_idx])))
            else:
                self._add(f"{base}.{c}", p, force_fixed=True)

    def _refuse_unseeded_distortion(self) -> None:
        """Refuse a free distortion block sitting exactly at the parent (WP-1419).

        The block is the amplitudes outside the identity irrep and, on a phase
        whose cell is stated through its parent, the Γ strains
        (``Phase.parent_cell``).

        χ²(D(g)·A) = χ²(A) for every lost parent operation g, D(g) its action on
        the amplitude vector (it maps the child to a domain-related structure
        with the same powder pattern), so at A = 0 the gradient lies in the fixed subspace of the
        parent group's action: every amplitude outside the identity irrep has
        an **exactly** zero column there, the whole block at once (#286,
        2026-09-16: dχ²/du −2.9e-8 at 0 against −1.57e7 at 0.005; Perez-Mato,
        Orobengoa & Aroyo 2010, *Acta Cryst.* A66, 558, § 7).  A stage that
        frees such a block can move only through the finite difference's own
        step, which is not a measurement.  ``_collect_microstrain``'s all-zero
        refusal is the precedent.  A block whose free amplitudes are all
        identity-irrep (``parent_invariant``) is accepted: its column at the
        parent is not forced to zero.  Asked of what moves (C's rows), so a
        variable driving an amplitude counts as freeing it.

        **The strains share the rule** (WP-1419 C3b), and a held strain
        narrows it.  With every non-identity amplitude at zero the atoms keep
        every parent lattice translation, which acts on an amplitude at
        k ≠ Γ by a phase ≠ 1 and on a metric not at all: such an amplitude's
        column is exactly zero whatever the strains.  An amplitude at Γ and a
        strain are exactly zero only when every strain is zero too: the
        pattern is then invariant under every parent rotation's action
        Δ ↦ Rᵀ·Δ·R on the metric, and a Γ strain lies in the kernel of the
        parent's average (``crystallography.metric``).  So with the amplitudes
        at zero a stage is refused when what it frees is all k ≠ Γ, or when
        every strain is zero as well; a held non-zero strain can couple to a
        Γ mode of its own irrep, so those are let through.  The pattern need
        not be *even* in a strain (a tetragonal strain of a cubic parent is in
        no parent operation's orbit of its negative, and y(+s) ≠ y(−s) at
        third order); zero is still stationary.  An amplitude off zero lifts
        the rule: the strain's column is then not forced to zero.  A k counted
        as Γ here is any integer one, which errs toward letting a stage run.

        **The refusal is a statement about the start, not about the
        gradient** (#1533).  The arguments above act with a lost parent
        operation on the block alone, so they hold only while everything
        else in the pattern keeps that operation.  Moments, preferred
        orientation, and unequal ADPs or occupancies on a split orbit break
        it, and some of the block's columns then have a term at zero.  That
        term has not been shown to choose the sign reliably: on LaMnO₃'s Pm
        child at k = (½, ½, 0) with Mn moments on, the strain's odd term is
        2e-5 of the top at s = 1e-3, and a fit freed from zero took the strain
        to +0.00200 in 6 of 6 fits whatever the truth's sign; the strongest
        live Mn mode, freed from zero with the truth at ±0.03 Å, took the
        truth's sign in 5 of 6.  Neither is measured for preferred
        orientation, ADP or occupancy breakers.  So the block at
        the parent is not freed whatever else the phase carries, and the
        caller states the sign by seeding (Theory: *Distortion-mode
        amplitudes*, for the measured sizes).
        """
        reach = np.asarray(abs(self._reach).sum(axis=1)).ravel()
        for base, (paths, invariant, at_gamma, strains) in self._distortion.items():
            broken = [i for i, inv in enumerate(invariant) if not inv]
            block = [self._paths[paths[i]] for i in broken] + [self._paths[p] for p in strains]
            freed = [i for i in block if reach[i] > 0.0]
            if not freed or any(self.entries[self._paths[paths[i]]].value != 0.0
                                for i in broken):
                continue
            strained = any(self.entries[self._paths[p]].value != 0.0 for p in strains)
            couple = {self._paths[paths[i]] for i in broken if at_gamma[i]} | {
                self._paths[p] for p in strains}
            if strained and any(i in couple for i in freed):
                continue
            what = ("every amplitude outside the identity irrep" if not strains else
                    "every amplitude outside the identity irrep and every strain"
                    if not strained else
                    "every amplitude outside the identity irrep (the freed ones at k ≠ Γ)")
            raise ValueError(
                f"{base}.distortion_modes: {what} is exactly zero: the block "
                "starts at the parent, where it is not freed.  Its gradient there is "
                "exactly zero, or set only by what else in the pattern breaks the "
                "parent's symmetry (moments, preferred orientation, unequal ADPs or "
                "occupancies on a split orbit), which has not been shown to choose the sign reliably, so "
                "the sign is the caller's to state.  State the child with "
                "displacive_statement, which seeds it, or set_values a small "
                "non-zero amplitude (or strain) before freeing the block")

    def _declare_origin(self, ip: int, sg, phase) -> None:
        """Record where phase ``ip``'s origin floats and what could hold it (WP-1912).

        Called once per phase that sets ``Phase.floating_origin``, after its
        atoms and bodies are collected, so the displacement DOFs exist.  The
        directions are the translations that commute with every rotation of the
        group (:func:`~rietx.crystallography.wyckoff.floating_origin_basis`):
        a polar axis, a plane (Cc), or all three axes (P 1).  A non-polar group
        floats nowhere and records nothing.

        The candidates for each direction are the DOFs a shift along it
        moves.  Every site of a polar group can move along its polar axis (the
        axis is fixed by every rotation, so by every stabilizer), so the
        site's basis B, read off ``_anchored_dofs`` where its construction is
        recorded, states the shift as Bᵀa = f; a DOF with aₖ ≠ 0 is one the
        shift cannot leave still, and holding it fixes the origin.  On a
        hexagonal or tetragonal axis a is a single ±1 on the DOF running along
        it.  On rhombohedral axes (R 3 m:R, f = [1, 1, 1]) a general site has
        a = (1, 1, 1), so its x is held, which blocks the shift as well.

        The sites themselves are recorded too (``_OriginPhase.sites``): an
        atom, or a rigid body's origin with the atoms it places, which is what
        a ``"centroid"`` declaration weights (``model.origin``).
        """
        floating = floating_origin_basis(sg)
        if len(floating) == 0:
            return
        prefix = f"phases.{ip}."
        dofs = [d for d in self._anchored_dofs if d.startswith(prefix)]
        labels: dict[str, str] = {}
        for d in dofs:
            at = _atom_paths.split(d)
            labels[d] = (phase.rigid_bodies[int(d.split(".")[3])].name if at is None
                         else phase.atoms[_atom_paths.place(at.atom, phase.atoms)].label)
        directions = tuple(tuple(int(v) for v in f) for f in floating)
        sites: dict[str, list[str]] = {}
        for d in dofs:
            sites.setdefault(d.rsplit(".dof.", 1)[0], []).append(d)
        candidates: dict[tuple[int, int, int], tuple[str, ...]] = {}
        for f in directions:
            hits = []
            for site_dofs in sites.values():
                basis = np.zeros((len(site_dofs), 3))
                for k, d in enumerate(site_dofs):
                    for coord, coeff in self._anchored_dofs[d]:
                        basis[k, "xyz".index(coord[-1])] = coeff
                a, *_ = lapack.lstsq(basis.T, np.asarray(f, float), rcond=None)
                if np.abs(basis.T @ a - f).max() > 1e-9:
                    continue  # this site cannot move along f at all
                hits.extend(d for d, ak in zip(site_dofs, a, strict=True)
                            if abs(ak) > 1e-9)
            candidates[f] = tuple(hits)
        coords = tuple(dict.fromkeys(c for d in dofs
                                     for c, _ in self._anchored_dofs[d]))
        # what each site moves in the forward model: an atom itself, a body
        # every atom it places (a shift of its origin is a shift of all of them)
        index = {atom.label: j for j, atom in enumerate(phase.atoms)}
        site_info: dict[str, tuple[str, tuple[int, ...]]] = {}
        for base, site_dofs in sites.items():
            at = _atom_paths.split(base)
            members = ((_atom_paths.place(at.atom, phase.atoms),) if at is not None
                       else tuple(index[label] for label in
                                  phase.rigid_bodies[int(base.split(".")[3])].atoms))
            site_info[base] = (labels[site_dofs[0]], members)
        self._origin[ip] = _OriginPhase(
            space_group=phase.space_group, directions=directions,
            candidates=candidates, labels=labels, coords=coords,
            mode=phase.floating_origin, sites=site_info)

    def _collect_body_atom_coords(self, base: str, atom, body: str,
                                  bbase: str, zmatrix: str = "") -> None:
        """A body atom's x, y, z: locked rows its body's block writes (WP-1805).

        No displacement DOF, no affine row: the coordinates are outputs of a
        derived block (``params.bodies``), which is their one writer, as the
        space group is a fixed special position's.  They still carry esds,
        through the block's local Jacobian.  ``vary=True`` on one is refused in
        the shape of the special-position refusal, naming what does refine.
        """
        if any(getattr(atom, c).vary for c in ("x", "y", "z")):
            raise ValueError(
                f"{base} ({atom.label!r}) is placed by rigid body {body!r}; its "
                "coordinates are the body's — refine the body's origin, "
                f"rotation and torsions ({bbase}.origin.dof.*, {bbase}.rotation.*, "
                f"{bbase}.torsions.*.twist{zmatrix}) and set vary=False here")
        for c in ("x", "y", "z"):
            self._add(f"{base}.{c}", getattr(atom, c), force_fixed=True)

    def _collect_body(self, base: str, sg, phase, b: int, body) -> None:
        """A rigid body: origin DOFs, its rotation DOFs, and its block.

        The origin is collected exactly as an atom's coordinates are
        (:meth:`_collect_atom_coords`): anchored displacement DOFs on its
        site-symmetry basis.  The rotation is an **anchored increment**
        δω = E·θ about the record's R₀, zero at every build and every commit,
        bounded per component by ``RIGID_BODY_ROTATION_BOUND``; it has as many
        DOFs as E has columns (``params.bodies``): the template's inertia rank
        at a general origin, and on a special position the axial directions
        the origin's site symmetry fixes (WP-1807: 0, 1 or 3), less the axis
        of a body that is linear once its images are counted (#2602).  It is
        never in
        ``_anchored_dofs`` (:attr:`_bodies` says why).  The block
        is declared after collection, through :meth:`add_derived`.

        Refused at build, each naming the body and the atom
        (:meth:`_refuse_body_off_its_sites`, :meth:`_refuse_body_image_overlap`):
        ``RIGID_BODY_NOT_INVARIANT`` for an atom whose site symmetry its origin
        does not share, a torsion that moves an atom on a special position, or
        a site body in rhombohedral axes; ``RIGID_BODY_IMAGE_OVERLAP`` for a
        body that straddles a symmetry element.
        """
        from ..schemas.structure import RIGID_BODY_ROTATION_BOUND
        from .bodies import RigidBodyBlock, whole_body_points
        from .derived import cartesian_frame

        bbase = f"{base}.rigid_bodies.{b}"
        xyz = np.array(body.origin.values(), dtype=np.float64)
        # the site symmetry is read where the fit that left the body here began
        # (``twins.keep_body_sites``), which is its own origin for every other body
        began = _symmetry_position(f"{bbase}.origin", body.origin, self._site_positions)
        self.body_sites[f"{bbase}.origin"] = tuple(float(v) for v in began)
        origin = site_orbit(sg, began)
        index = {a.label: j for j, a in enumerate(phase.atoms)}
        # each member's rotations on its own element
        sites = self._refuse_body_off_its_sites(
            sg, phase, body, index, origin,
            left_by_a_fit=self._recorded or f"{bbase}.origin" in self._site_positions)
        # the members on a special position, which a free Z-matrix internal
        # may not move (``refuse_free_internals``, WP-1814)
        on_site = frozenset(lab for lab, rots in sites.items() if len(rots) > 1)
        self._refuse_body_image_overlap(sg, phase, body, index)
        # W, the axial directions the origin's site fixes, carried into the
        # Cartesian frame at the stored cell: cell-independent in every
        # setting the check above lets through, so fixed for the table's life
        axial = axial_basis(list(origin.stabilizer))
        m = np.asarray(cartesian_frame(phase.cell.lengths_angles()), dtype=np.float64)
        site_axes = site_points = None
        if len(axial) < 3:
            w = (m @ axial.T.astype(np.float64)).reshape(3, len(axial))
            site_axes = w / np.linalg.norm(w, axis=0) if len(axial) else w
        if len(origin.stabilizer_ops) > 1:
            snap = site_orbit(sg, xyz).position - xyz
            centre = xyz + snap - np.round(snap)
            at = np.array([[getattr(phase.atoms[index[lab]], c).value for c in "xyz"]
                           for lab in body.atoms], dtype=np.float64)
            site_points = whole_body_points(m, at - centre, origin.stabilizer,
                                            [sites[lab] for lab in body.atoms])
        member = {label: i for i, label in enumerate(body.atoms)}
        zmap = None
        if body.zmatrix:
            from .bodies import ZMatrixMap
            zmap = ZMatrixMap(
                [z.refs() for z in body.zmatrix],
                [i for i, z in enumerate(body.zmatrix) if z.atom is not None],
                body.zmatrix_origin, [z.atom or "dummy" for z in body.zmatrix],
                [tuple(p.value for _, p in z.internals()) for z in body.zmatrix])
        try:
            block = RigidBodyBlock(
                phase_base=base, body_base=bbase,
                atom_bases=[_atom_paths.base(int(base.rpartition(".")[2]), phase.atoms,
                                             index[label])
                            for label in body.atoms],
                template=np.array(body.template, dtype=np.float64),
                q0=np.array(body.orientation, dtype=np.float64),
                torsions=[(member[t.axis[0]], member[t.axis[1]],
                           [member[m] for m in t.moves]) for t in body.torsions],
                angles=[t.angle for t in body.torsions],
                names=[t.name for t in body.torsions], site_axes=site_axes,
                site_points=site_points, zmatrix=zmap)
        except ValueError as exc:
            code, sep, rest = str(exc).partition(": ")
            if sep and code.startswith("RIGID_BODY_"):
                raise ValueError(f"{code}: rigid body {body.name!r}: {rest}") from None
            raise ValueError(f"rigid body {body.name!r}: {exc}") from None
        before = set(self._anchored_dofs)
        self._collect_atom_coords(f"{bbase}.origin", sg, body.origin)
        self._body_origin_dofs[bbase] = tuple(d for d in self._anchored_dofs
                                              if d not in before)
        # the anchored-rotation kind: identity entries (radians) that a commit
        # composes into R₀ and zeroes, boxed so |δω| stays below the 2π where
        # the exponential map's Jacobian degenerates (WP-1803's handover)
        for path in block.rotation_paths(bbase):
            self.entries.append(Entry(
                path=path, value=0.0, vary=body.rotation_vary is True,
                lo=-RIGID_BODY_ROTATION_BOUND, hi=RIGID_BODY_ROTATION_BOUND))
            self._settings[path] = body.rotation_vary
        # named-bond torsions (WP-1808): the same kind about one axis each, in
        # degrees and unboxed — a turn about a fixed axis has no singular
        # chart to keep away from, and the commit wraps the record
        twists = block.twist_paths(bbase)
        for path, torsion in zip(twists, body.torsions, strict=True):
            self.entries.append(Entry(path=path, value=0.0, vary=torsion.vary is True,
                                      lo=-np.inf, hi=np.inf))
            self._settings[path] = torsion.vary
        self._anchored_torsions[bbase] = twists
        # the Z-matrix internals (WP-1814): absolute entries, each in its own
        # units (Å, degrees), boxed to the coordinate's domain as
        # ``fragments.zmatrix_points`` defines it, so no step lands on a value
        # it or the schema refuses: r above 0, the angle inside (0, 180); the
        # dihedral keeps the box its parameter declares (unboxed, it wraps at
        # commit)
        zpaths = block.zmatrix_paths(bbase)
        for path, (i, name) in zip(zpaths, () if zmap is None else zmap.columns,
                                   strict=True):
            p = getattr(body.zmatrix[i], name)
            lo, hi = p.min, p.max
            # the box stops short of the values zmatrix_points refuses
            # mid-solve: r ≤ 0 and, for a bend, an angle at the edge, where a
            # later line over this one's triple is collinear.  An anchor
            # already on the floor or the edge keeps its own value in the box.
            if name == "r":
                lo = max(lo, min(ZMATRIX_R_FLOOR, p.value))
            elif name == "angle":
                lo = max(lo, min(ZMATRIX_ANGLE_EDGE, p.value))
                hi = min(hi, max(180.0 - ZMATRIX_ANGLE_EDGE, p.value))
            self._add(path, p.model_copy(update={"min": lo, "max": hi}))
        self._zmatrix_paths[bbase] = zpaths
        if zpaths:
            self._zmatrix_bodies[bbase] = (body, on_site)
            from ..crystallography.bodies import zmatrix_image_standins
            self._zmatrix_standins[bbase] = (
                zmatrix_image_standins(phase, body)
                if len(origin.stabilizer_ops) > 1 else [])
        self._bodies.append((bbase, body.name, block))

    def _refuse_body_off_its_sites(self, sg, phase, body, index, origin, *,
                                   left_by_a_fit: bool = False) -> dict:
        """``RIGID_BODY_NOT_INVARIANT``: the invariance rule (WP-1807, D4a, D7, D8).

        Every member atom's site symmetry G_i must lie inside its origin's
        G_o, as operations of the group (mod lattice), **and** fix the atom's
        offset from the origin exactly, R(p − o) = p − o in unwrapped body
        coordinates (-1 at (0,0,0) and (½,0,0) is one operation mod the
        lattice and two elements to a turn): a turn about an axis
        G_o allows commutes with G_o, so it carries an atom on an element of
        G_o along that element, but an atom on an element G_o lacks is pushed
        off it, and the next stage counts |G_i|× its images (#840: 8 S and
        24 O in a PbSO₄ cell of 4 and 16).  With G_o = {1} this is #841's
        check exactly.  A torsion moving an on-site atom takes it off the site
        the same way.  In rhombohedral axes the 3-fold and 2-fold directions
        turn with α, so a body held to them inside a stage would leave its
        own site as the cell refines.

        **A body a fit left here is not refused** (``left_by_a_fit``, WP-2418).
        The fit's count of each site is kept for the calls after it, so the
        next stage counts what the fit did.  An atom on an element of its own
        is then general to the body, as it was when the fit began.

        Returns the rotations that hold each member atom to its place in the
        body, by label: the identity alone for a general atom.
        """
        from ..crystallography.symmetry import SITE_TOL, _group_arrays, group_key

        ops, rots, _ = _group_arrays(group_key(sg))
        g_o = {int(i) for i in origin.stabilizer_ops}
        where = tuple(float(v) for v in body.origin.values())
        sites = {}
        for label in body.atoms:
            atom = phase.atoms[index[label]]
            at = np.array([atom.x.value, atom.y.value, atom.z.value], dtype=np.float64)
            orbit = site_orbit(sg, at)
            sites[label] = orbit.stabilizer
            extra = [int(i) for i in orbit.stabilizer_ops if int(i) not in g_o]
            if left_by_a_fit:
                d = at - np.array(where, dtype=np.float64)
                sites[label] = [
                    r for g, r in zip(orbit.stabilizer_ops, orbit.stabilizer, strict=True)
                    if int(g) in g_o and float(np.abs(rots[int(g)] @ d - d).max())
                    <= _BODY_SITE_MISS_FACTOR * SITE_TOL]
                continue
            if not extra:
                # membership mod the lattice is not enough: a turn about the
                # origin keeps the atom on its element only if R(p − o) = p − o
                # in the unwrapped body coordinates, else the atom's element is
                # a lattice vector from the origin's (-1 at (0,0,0) and at
                # (½,0,0); 2-folds at x = 0 and ½).  Both positions are known
                # to SITE_TOL, and a true miss is a lattice vector, so
                # _BODY_SITE_MISS_FACTOR × it is a rounding bound
                d = at - np.array(where, dtype=np.float64)
                for g in orbit.stabilizer_ops:
                    miss = rots[int(g)] @ d - d
                    if float(np.abs(miss).max()) > _BODY_SITE_MISS_FACTOR * SITE_TOL:
                        raise ValueError(
                            f"RIGID_BODY_NOT_INVARIANT: rigid body {body.name!r} has "
                            f"its atom {label!r} at {tuple(float(v) for v in at)} on "
                            f"an element of operation {ops[int(g)].triplet()} that "
                            f"is a lattice translation away from the one the body's "
                            f"origin {where} is on: the operation holds the atom "
                            "only modulo the lattice, and a turn about the origin "
                            "takes it off — put the body's origin on that element "
                            f"(body_from_atoms(..., origin={label!r})), or refine the "
                            "atom outside the body")
            if extra:
                order = len(orbit.stabilizer_ops)
                raise ValueError(
                    f"RIGID_BODY_NOT_INVARIANT: rigid body {body.name!r} has its "
                    f"atom {label!r} at {tuple(float(v) for v in at)} on a "
                    f"special position of {phase.space_group!r} (site symmetry "
                    f"of order {order}), on the element of operation "
                    f"{ops[extra[0]].triplet()} that the body's origin {where} "
                    "is not on; a turn of the body moves it off the site and "
                    f"the next stage counts {order}× its images — put the "
                    "body's origin on that site (body_from_atoms(..., "
                    f"origin={label!r})), refine the atom outside the body, or "
                    "state the structure in a subgroup where its site is general")
        for torsion in body.torsions:
            for label in torsion.moves:
                order = len(sites[label])
                if order > 1:
                    raise ValueError(
                        f"RIGID_BODY_NOT_INVARIANT: rigid body {body.name!r} has "
                        f"its torsion {torsion.name!r} move atom {label!r}, which "
                        f"sits on a special position (site symmetry of order "
                        f"{order}); the twist takes it off the site — a torsion "
                        "on a site body may move only atoms in general positions")
        if (len(g_o) > 1 and sg.ext == "R"
                and any(abs(r).sum() != 3 or abs(np.trace(r)) != 3
                        for r in origin.stabilizer)):
            raise ValueError(
                f"RIGID_BODY_NOT_INVARIANT: rigid body {body.name!r} has its "
                f"origin {where} on a site of {phase.space_group!r} in "
                "rhombohedral axes, where the site's symmetry directions turn "
                "with the refined α and the body would leave its site inside a "
                "stage — state the phase in hexagonal axes (:H)")
        return sites

    def _refuse_body_image_overlap(self, sg, phase, body, index) -> None:
        """``RIGID_BODY_IMAGE_OVERLAP``: a body that straddles a symmetry element.

        Any space-group image of a body atom, other than the atom's own
        position on its own site, nearer than
        ``RIGID_BODY_OVERLAP_FACTOR`` × the covalent-radius sum to an atom of
        the same body means the listed atoms and their images double part of
        the molecule: #876's SO₄ moved 0.03 off the Pnma mirror built with its
        S 0.32 Å from its own image and 8 S, 32 O in a cell of 4 and 16.
        Exempt when either atom has a ``disorder_group``, which declares the
        overlap, or when the occupancies of everything in one place (the atom
        and every distinct image within the limit of it) sum to 1 or less: two
        half atoms on a mirror, or three thirds on a 3-fold axis, are a
        disorder model, while a sum over 1 is #876's double count.  Minimum image over the 27 neighbouring cells.
        """
        import gemmi

        from ..crystallography.species import element_symbol
        from ..crystallography.symmetry import _group_arrays, group_key
        from ..schemas.structure import RIGID_BODY_OVERLAP_FACTOR
        from .derived import cartesian_frame

        ops, rot, tran = _group_arrays(group_key(sg))
        m = np.asarray(cartesian_frame(phase.cell.lengths_angles()), dtype=np.float64)
        atoms = [phase.atoms[index[label]] for label in body.atoms]
        live = [i for i, a in enumerate(atoms) if a.disorder_group is None]
        if not live:
            return
        xyz = np.array([[a.x.value, a.y.value, a.z.value] for a in atoms],
                       dtype=np.float64)
        occ = [float(a.occ.value) for a in atoms]
        elements = [element_symbol(a.species) for a in atoms]
        radius = np.array([float(gemmi.Element(e).covalent_r) for e in elements])
        shifts = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1)
                           for k in (-1, 0, 1)], dtype=np.float64)
        # a place is a body atom j's position: j itself plus every distinct
        # image of a body atom landing within the limit of it; its occupancy
        # is their sum, which is what the cell counts there (a pair would let
        # three images of a 3-fold site through at 1/2 each)
        owns = {i: {int(g) for g in site_orbit(sg, xyz[i]).stabilizer_ops} for i in live}
        hits = []
        for j in live:
            members, found = {}, []
            for i in live:
                for g in range(len(ops)):
                    if g in owns[i]:
                        continue
                    image = rot[g] @ xyz[i] + tran[g]
                    d = image - xyz[j]
                    d = d - np.round(d) + shifts
                    dist = float(np.sqrt(((d @ m.T) ** 2).sum(axis=1)).min())
                    limit = RIGID_BODY_OVERLAP_FACTOR * (radius[i] + radius[j])
                    if dist < limit:
                        key = (i, *np.round(image - np.floor(image), 3) % 1.0)
                        members[key] = occ[i]
                        found.append((dist, i, j, g, limit))
            if found and occ[j] + sum(members.values()) > 1.0 + 1e-9:
                hits.extend(found)
        if not hits:
            return
        dist, i, j, g, limit = min(hits)
        involved = sorted({elements[h[1]] for h in hits} | {elements[h[2]] for h in hits})
        counts = {e: 0.0 for e in involved}
        for a in phase.atoms:
            e = element_symbol(a.species)
            if e in counts:
                counts[e] += float(a.occ.value) * site_orbit(
                    sg, np.array([a.x.value, a.y.value, a.z.value])).multiplicity
        tally = ", ".join(f"{e} {counts[e]:g}" for e in involved)
        raise ValueError(
            f"RIGID_BODY_IMAGE_OVERLAP: rigid body {body.name!r} has the image of "
            f"its atom {body.atoms[i]!r} under {ops[g].triplet()} {dist:.3g} Å "
            f"from its atom {body.atoms[j]!r} (under {limit:.3g} Å, "
            f"{RIGID_BODY_OVERLAP_FACTOR:g} × their covalent radii), so the body "
            "straddles a symmetry element and the cell counts the overlap twice: "
            f"it holds {tally} per cell — put the body's origin on that element "
            "and list one atom per image (body_from_atoms(..., origin=...)), or "
            "give the atoms a disorder_group and an occupancy of 1/|G_s| "
            "(1/2 across a mirror or a centre) if the body is disordered across it")

    def _check_body_drift(self) -> None:
        """Refuse a body whose stored atoms sit off its map (WP-1805).

        ``RIGID_BODY_TEMPLATE_DRIFT``: measured in Å through the cell, against
        :data:`~rietx.schemas.structure.RIGID_BODY_DRIFT_TOL`.  The write-back
        stores exactly what the map computed, so only an edit of an atom the
        body owns trips this — and silently moving that atom back would undo
        the edit without a word, which is the table's no-diagnostics rule.
        """
        from ..schemas.structure import RIGID_BODY_DRIFT_TOL
        from .derived import cartesian_frame

        values = np.array([e.value for e in self.entries], dtype=np.float64)
        for bbase, name, block in self._bodies:
            x = values[[self._paths[q] for q in block.inputs]]
            placed = block.evaluate(x)
            phase_base = bbase.split(".rigid_bodies.")[0]
            cell = tuple(values[self._paths[f"{phase_base}.cell.{n}"]]
                         for n in ("a", "b", "c", "alpha", "beta", "gamma"))
            m = np.asarray(cartesian_frame(cell), dtype=np.float64)
            rows = [self._paths[q] for q in block.outputs]
            diff = (values[rows] - placed).reshape(-1, 3) @ m.T
            worst = float(np.sqrt((diff * diff).sum(axis=1)).max())
            if worst > RIGID_BODY_DRIFT_TOL:
                i = int(np.argmax((diff * diff).sum(axis=1)))
                atom = block.outputs[3 * i].rsplit(".", 1)[0]
                raise ValueError(
                    f"RIGID_BODY_TEMPLATE_DRIFT: {atom} sits {worst:.3g} Å from "
                    f"where rigid body {name!r} places it.  A body owns its "
                    "atoms' coordinates: move the body (its origin and "
                    "orientation), or rewrite the atoms from it with "
                    "rietx.crystallography.bodies.place_body_atoms")

    def parent_cell_rows(self) -> dict[str, tuple[str, ...]]:
        """Every child cell row a ``Phase.parent_cell`` block derives → what carries it.

        The carriers are the globs a stage frees it through, and a row lists
        only those that move it at the table's values
        (:meth:`~rietx.params.parent_cell.ParentCellBlock.carriers`):
        ``phases.i.parent_cell.cell.*``, which ``phases.*.cell.*`` reaches,
        and ``phases.i.parent_cell.strain.*`` where the child's group allows a
        strain, freed only by naming it (WP-1419; Michael's ruling of
        2026-11-24; WP-1419 C3b, round 4 of #1533).  A parent edge tied
        outside its block (``Refinement.tie("phases.1.parent_cell.cell.a",
        "phases.0.cell.a")``) is no column of the edge glob, which leaves it
        tied: the rows it moves name the tie's source instead, the path that
        frees them (Michael's ruling of 2026-12-02; WP-1419 C3b, round 6 of
        #1533).  A row nothing moves, such as an angle the child's group
        fixes at 90 deg, maps to ``()``: it is held by symmetry, and
        ``ParameterRow.held_because`` says that.  Read off the blocks
        :meth:`_collect_parent_cell` built.
        """
        from .parent_cell import ParentCellBlock
        by_path = {e.path: e for e in self.entries}
        out: dict[str, tuple[str, ...]] = {}
        for block in self._cell_blocks:
            if not isinstance(block, ParentCellBlock):
                continue
            edges = block.inputs[0].rsplit(".", 1)[0]
            strains = f"{edges.rsplit('.', 1)[0]}.strain.*"
            index = {path: i for i, path in enumerate(block.inputs[:6])}
            ties: dict[int, int] = {}
            outside: dict[int, tuple[str, ...]] = {}
            for path in block.inputs[:6]:
                tie = by_path[path].tie
                if tie is None:
                    continue
                # a tie moves the child through its source's column when that
                # source is one of the block's own six edges.  A source
                # elsewhere (another phase's cell, a strain, a sum of terms)
                # is no column of this block's globs, but it frees the child
                # through the tied edge, so a row it moves names it (Michael's ruling of 2026-12-02)
                sources = tuple(t[0] for t in tie.terms)
                if len(sources) == 1 and sources[0] in index:
                    ties[index[path]] = index[sources[0]]
                else:
                    outside[index[path]] = sources
            held = [index[path] for path in block.inputs[:6]
                    if by_path[path].locked and by_path[path].tie is None]
            held += outside
            x = np.array([by_path[path].value for path in block.inputs], dtype=np.float64)
            for i, src in ties.items():  # a tied entry holds its source's value after the rebuild
                x[i] = x[src]
            carried = block.carriers(x, ties, held)
            # an outside-tied edge, with the in-block edges that follow it, moves
            # the rows its column reaches; the tie's source frees it
            named: list[list[str]] = [[] for _ in block.outputs]
            for j, sources in outside.items():
                alone = [k for k in range(6) if k != j]
                reached = block.carriers(x, ties, alone)[:, 0]
                for r, hit in enumerate(reached):
                    named[r] += [q for q in sources if hit and q not in named[r]]
            for i, row in enumerate(carried):
                found = tuple(g for g, moves in zip((f"{edges}.*", strains), row,
                                                    strict=True) if moves)
                out[block.outputs[i]] = found + tuple(named[i])
        return out

    def body_rows(self) -> dict[str, str]:
        """Every derived row a rigid body writes → that body's name (WP-1805)."""
        return {q: name for _, name, block in self._bodies for q in block.outputs}

    def body_row_bases(self) -> dict[str, str]:
        """Every derived row a rigid body writes → that body's base path,
        ``phases.<i>.rigid_bodies.<k>``: advice naming the owning body's own
        DOFs, where :meth:`body_rows`' name is unique only in its phase."""
        return {q: bbase for bbase, _, block in self._bodies for q in block.outputs}

    def body_dofs(self) -> dict[str, str]:
        """Every rigid body's own DOF → that body's name (WP-1805).

        Its origin's displacement DOFs, its rotation DOFs and its torsions'
        twists, read off the data :meth:`_collect_body` built.
        """
        return {p: name for p, _, name in self._body_dof_owners()}

    def body_dof_bases(self) -> dict[str, str]:
        """Every rigid body's own DOF → that body's base path,
        ``phases.<i>.rigid_bodies.<k>``: :meth:`body_dofs` keyed where a
        body's name is unique only in its phase, read off the same data."""
        return {p: bbase for p, bbase, _ in self._body_dof_owners()}

    def body_has_zmatrix(self, bbase: str) -> bool:
        """Whether the body at ``bbase`` refines a Z-matrix's internals (WP-1814)."""
        return bool(self._zmatrix_paths.get(bbase))

    def _body_dof_owners(self) -> Iterator[tuple[str, str, str]]:
        """(DOF path, body base path, body name) for every body's own DOF."""
        for bbase, name, block in self._bodies:
            for p in (*block.rotation_paths(bbase), *self._anchored_torsions[bbase],
                      *self._body_origin_dofs[bbase], *self._zmatrix_paths[bbase]):
                yield p, bbase, name

    def body_bond_errors(self) -> dict[str, float]:
        """Per body, the largest |d_ij − d_ij(template)| over its atoms (Å).

        The commit-time rigidity check (WP-1805): a body that is not rigid
        in the committed cell to 1e-9 Å means the map and the record disagree
        — WP-1803 measured a stale anchor at 2e-3 Å against 1e-15 Å.
        """
        from .derived import cartesian_frame

        out: dict[str, float] = {}
        values = {e.path: e.value for e in self.entries}
        for bbase, name, block in self._bodies:
            phase_base = bbase.split(".rigid_bodies.")[0]
            cell = tuple(values[f"{phase_base}.cell.{n}"]
                         for n in ("a", "b", "c", "alpha", "beta", "gamma"))
            m = np.asarray(cartesian_frame(cell), dtype=np.float64)
            x = np.array([values[q] for q in block.outputs]).reshape(-1, 3) @ m.T
            x_in = np.array([values[q] for q in block.inputs])
            t = block.body_points(x_in)
            d = np.linalg.norm(x[:, None, :] - x[None, :, :], axis=2)
            d0 = np.linalg.norm(t[:, None, :] - t[None, :, :], axis=2)
            out[name] = float(np.abs(d - d0).max())
        return out

    def _collect_atom_adps(self, base: str, sg, atom) -> None:
        """Displacement parameters: ``biso``, or aniso U^ij through DOFs.

        An anisotropic site contributes ``…adp.k`` parameters — one per
        site-symmetry-allowed U^ij *pattern* (``crystallography.wyckoff``) —
        and the six components become affine rows U = Σₖ Bₖ·θₖ.  Unlike the
        coordinate DOFs these are **absolute**, not displacements from an
        anchor: the pattern basis spans the whole allowed subspace, so writing
        U that way enforces the site symmetry exactly rather than only
        preserving whatever asymmetry the starting values carried.  θ₀ is
        therefore the least-squares projection of the input tensor onto the
        basis, and an input that does not lie in it is an error, not something
        to silently symmetrise.  The one exception is a tensor a fit ended with
        as it carried the atom onto a special position
        (:func:`~rietx.crystallography.twins.keep_landed_tensors`): the part
        the position forbids is carried as a constant, so the row's value is
        the fit's.

        Components the site symmetry forces to zero (empty rows) are locked;
        the DOFs are unbounded, so ``min``/``max`` on a component do not
        constrain them — positive-definiteness is a guard, not a box.
        ``biso`` is still collected (locked when aniso is present) so its
        path exists for globs and write-back either way.
        """
        if atom.aniso is None:
            self._add(f"{base}.biso", atom.biso)
            return
        xyz = _symmetry_position(base, atom, self._site_positions)
        basis = adp_basis(stabilizer_rotations(sg, xyz))  # (n_free, 6)
        u0 = np.array(atom.aniso.values(), dtype=np.float64)
        coef, nearest, compatible = adp_projection(basis, u0)
        #: the part of a fit's own tensor that its position forbids to one atom,
        #: carried as the fit left it (``keep_landed_tensors``, WP-2418)
        kept = np.zeros(len(U_NAMES))
        if not compatible and (self._recorded or keeps_landed_tensor(atom)):
            kept = u0 - nearest
        elif not compatible:
            worst = int(np.argmax(np.abs(nearest - u0)))
            raise ValueError(
                f"{base}: the anisotropic tensor of {atom.label!r}, {u0.tolist()}, "
                f"is not compatible with the site symmetry, which allows only "
                f"{basis.tolist()} in (U11, U22, U33, U12, U13, U23); the "
                f"nearest allowed tensor is {nearest.tolist()}, "
                f"{U_NAMES[worst]} furthest from it by "
                f"{abs(float(nearest[worst] - u0[worst])):.3g} A^2")
        dof_paths = [f"{base}.adp.{k}" for k in range(len(basis))]
        for v, name in enumerate(U_NAMES):
            p: Parameter = getattr(atom.aniso, name)
            terms = tuple((dof_paths[k], float(basis[k][v]))
                          for k in range(len(basis)) if basis[k][v] != 0)
            if terms:
                self._add(f"{base}.{name}", p,
                          tie=AffineTie(terms=terms, const=float(kept[v])))
            else:
                self._add(f"{base}.{name}", p, force_fixed=True)
        for k, path in enumerate(dof_paths):
            # a pattern's setting is that of the U^ij it moves (WP-2341)
            setting = combined_setting(getattr(atom.aniso, U_NAMES[v]).vary
                                       for v in range(len(U_NAMES))
                                       if basis[k][v] != 0)
            self.entries.append(Entry(path=path, value=float(coef[k]),
                                      vary=setting is True,
                                      lo=-np.inf, hi=np.inf))
            self._settings[path] = setting
            self._setting_sources[path] = tuple(
                f"{base}.{U_NAMES[v]}" for v in range(len(U_NAMES))
                if basis[k][v] != 0)
        self._add(f"{base}.biso", atom.biso, force_fixed=True)

    def _collect_atom_moment(self, base: str, phase, atom) -> None:
        """A moment enters θ as a modulus and the angles the site leaves free.

        The **one** parameterisation in the package that is not affine, and the
        reason is in ``crystallography.magnetic.moments``: a direction a powder
        average cannot determine has to be a *column* for
        :meth:`unmeasured_rows` to name it, and neither the components nor
        their coefficients on the allowed basis is one.  So the three
        ``crystalaxis_*`` components are **locked** entries — a record, carried
        for globs, exporters and write-back — and the freedom lives entirely in
        ``…moment.dof<k>``, whose value is the modulus in μ_B and then one or
        two angles in radians.

        The consequence of the non-affine map, stated so nobody looks for it:
        a component has no ``C`` row, so it has no esd.  The esd of this block
        is the modulus's, which is the quantity the data measures; an esd on a
        direction that a powder cannot determine would be a number about
        nothing, and where the powder *can* determine it the angle DOF carries
        it.

        A site whose symmetry allows no moment contributes no DOFs, so a
        ``vary`` request on it is impossible rather than silently dead — the
        schema has already refused the declaration itself.
        """
        moment = getattr(atom, "moment", None)
        if moment is None:
            return
        group = phase.magnetic_symmetry.group()
        cell = phase.cell.lengths_angles()
        xyz = (atom.x.value, atom.y.value, atom.z.value)
        frame = moment_frame(group.allowed_moment_basis(xyz), cell)
        self._moment_frames[base] = frame
        seed = dofs_from_moment(frame, cell, moment.values())
        # every DOF moves every component (the map is not affine), so each
        # takes the block's combined setting (WP-2341)
        setting = moment.vary
        for name in MOMENT_COMPONENTS:
            self._add(f"{base}.moment.{name}", getattr(moment, name),
                      force_fixed=True)
        # Unbounded, like every other DOF here: the
        # modulus is *signed* on a one-dimensional subspace (the only way two
        # independent sites can be stated antiparallel along one axis), and on
        # a larger one the antipode is an angle away.  |μ| is the magnitude,
        # and the floor that decides support is on |μ|, not a bound.
        for k, value in enumerate(seed):
            self.entries.append(Entry(
                path=f"{base}.moment.dof{k}", value=float(value),
                vary=setting is True, lo=-np.inf, hi=np.inf))
            self._settings[f"{base}.moment.dof{k}"] = setting
            self._setting_sources[f"{base}.moment.dof{k}"] = tuple(
                f"{base}.moment.{name}" for name in MOMENT_COMPONENTS)

    def _refresh_moment_components(self) -> None:
        """Write every moment block's components back from its DOFs.

        Called from :meth:`commit` and from :meth:`apply_to_models`, and from
        nowhere in the residual: the map is not affine, so it cannot ride in
        the constraint block with the ADP and coordinate rows, and running it
        per residual evaluation would put a trigonometric call on the hot path
        for a quantity only the *report* reads.  The forward model computes the
        components it needs from the DOFs directly, through the same frame.
        """
        if not self._moment_frames:
            return
        by_path = {e.path: e for e in self.entries}
        for base, frame in self._moment_frames.items():
            dofs = [by_path[f"{base}.moment.dof{k}"].value
                    for k in range(len(frame))]
            components = moment_from_dofs(frame, dofs)
            for name, value in zip(MOMENT_COMPONENTS, components, strict=True):
                by_path[f"{base}.moment.{name}"].value = float(value)

    def _canonicalise_moment_dofs(self) -> np.ndarray | None:
        """Move every moment block's DOFs into the principal chart (#604).

        :func:`~rietx.crystallography.magnetic.moments.canonical_dofs` says
        what the chart is and why every move is an identity on the moment.
        Returns the ±1 that each **free column** was multiplied by, for the
        caller to carry its outcome across
        (:func:`~rietx.optimize.least_squares.rechart_outcome`), or
        ``None`` when nothing moved.

        Only an entry that is untied, unlocked, not held by the caller and no
        tie's source is moved: a tie reads its source's *value*, so a turn
        added to a source would add a turn's multiple to its dependent, and a
        reflection would negate one that is not an angle; and a caller's
        ``hold`` (``Entry.held``) is a number they set, which the next stage
        and the next pattern of a chain start from (review of #631).  An
        entry the *stage* froze (``vary=False``, e.g. ``_hold_flat_moments``'
        flat azimuth) is moved with its block, which is exactly the entry a
        reflected polar angle needs.  A move that would touch an entry it may
        not is not made; that block's other angles still lose their whole
        turns, which touch nothing but themselves.

        A sign is recorded wherever the move negates a column, **whether or
        not its value changed**: the antipode maps θ to π − θ, which leaves
        θ = π/2 — the seed of every in-plane moment — where it was and still
        negates its column (review of #631).
        """
        if not self._moment_frames:
            return None
        sources = {path for e in self.entries if e.tie is not None
                   for path, _ in e.tie.terms}
        column = {self.entries[i].path: k for k, i in enumerate(self._free_idx)}
        by_path = {e.path: e for e in self.entries}
        signs = np.ones(len(self._free_idx), dtype=np.float64)
        moved = False
        for base, frame in self._moment_frames.items():
            block = [by_path[f"{base}.moment.dof{k}"] for k in range(len(frame))]
            movable = [e.tie is None and not e.locked and not e.held
                       and e.path not in sources for e in block]
            old = np.array([e.value for e in block], dtype=np.float64)
            new, s = canonical_dofs(old)
            changed = (new != old) | (s != 1.0)
            if not all(m for m, c in zip(movable, changed, strict=True) if c):
                # whole turns only, angle by angle
                new, s = old.copy(), np.ones(len(old))
                for k in range(1, len(old)):
                    if movable[k]:
                        new[k] = wrap_angle(old[k])
                changed = new != old
            for e, value, sign, c in zip(block, new, s, changed, strict=True):
                if c:
                    e.value = float(value)
                    if e.path in column:
                        signs[column[e.path]] = sign
                    moved = True
        return signs if moved else None

    def _canonicalise_box_sign(self) -> np.ndarray | None:
        """A stored box takes the sign its derivation gives: box_a >= 0 (WP-2324).

        ``(box_a, box_b)`` and ``(-box_a, -box_b)`` draw one width
        ``|box_a + box_b tan(theta)|``, to the bit, so a fit that frees them
        may end on either, by the route it took.  A saved instrument profile
        and a series trajectory would then carry a sign that means nothing.
        The derivation's own form has ``box_a = w`` (the monochromator's
        full angular width, a positive number: ``box.py``'s module docstring),
        so the representative is ``box_a >= 0``, and a commit flips both
        coefficients when ``box_a`` ends below zero (Yue, review of #2025,
        2026-12-07).

        It acts only on a stage that freed ``box_a``: a negative ``box_a`` the
        caller declared and held is theirs.  ``box_b`` goes with it when it is
        untied, unlocked, not held by the caller and no tie's source (the
        rule :meth:`_canonicalise_moment_dofs` uses), or when it is exactly
        zero, which a flip leaves where it was.  Where it cannot follow, the
        pair stays as the fit left it, since flipping ``box_a`` alone would
        draw another law.  ``box_a == 0`` is not flipped (both signs of
        ``box_b`` then draw one width, and the rule is silent on which).

        Returns the ±1 per free column that the flip multiplied by, for
        :func:`~rietx.optimize.least_squares.rechart_outcome`, or ``None``.
        """
        by_path = {e.path: e for e in self.entries}
        a = by_path.get(self._BOX_PATHS[0])
        b = by_path.get(self._BOX_PATHS[1])
        if a is None or b is None or not a.value < 0.0:
            return None
        column = {self.entries[i].path: k for k, i in enumerate(self._free_idx)}
        if a.path not in column:
            return None
        sources = {path for e in self.entries if e.tie is not None
                   for path, _ in e.tie.terms}

        def movable(e: Entry) -> bool:
            return e.tie is None and not e.locked and not e.held \
                and e.path not in sources

        if not movable(a) or not (movable(b) or b.value == 0.0):
            return None
        signs = np.ones(len(self._free_idx), dtype=np.float64)
        for e in (a, b):
            if e is b and not movable(b):
                continue
            e.value = -e.value
            if e.path in column:
                signs[column[e.path]] = -1.0
        return signs

    @staticmethod
    def _merge_signs(first: np.ndarray | None,
                     second: np.ndarray | None) -> np.ndarray | None:
        """Two chart moves on disjoint columns, as one ±1 vector (or ``None``)."""
        if first is None:
            return second
        return first if second is None else first * second

    def reframe_moments(self, structure: Structure) -> list[str]:
        """Rebuild every moment frame from ``structure``'s cell; keep the moment.

        A stage's start (issue #598).  The frame is Gram-Schmidt in the unit-
        vector metric, which moves with the cell *angles*, so a stage that
        refined β left the table reading the DOFs in the frame of the cell the
        fit started from while the next compile built one from the cell it had
        reached: the forward model and the write-back then meant two moments by
        the same DOFs, 9σ apart on a monoclinic β that moved 2°.  Here the
        frame is rebuilt from the cell the caller has just written back and
        each DOF block is re-seeded so that it states, in the new frame, the
        crystal-axis components it stated in the old one — the moment the data
        were fitted with is what carries across the boundary, not its numbers
        in a frame that no longer applies.  :meth:`push_moment_frames` then
        hands the compile these frames.

        Returns the atom base paths whose frame was rebuilt.
        """
        frames: dict[str, np.ndarray] = {}
        for base in self._moment_frames:
            ip, j = _atom_paths.locate(base, structure.phases)
            phase = structure.phases[ip]
            atom = phase.atoms[j]
            xyz = (atom.x.value, atom.y.value, atom.z.value)
            frames[base] = moment_frame(
                phase.magnetic_symmetry.group().allowed_moment_basis(xyz),
                phase.cell.lengths_angles())
        return self._reseed_moments(frames)

    def reframe_moments_at_values(self) -> list[str]:
        """:meth:`reframe_moments` at the cell this table's own values hold.

        A stage's answer.  The frame is frozen at the cell the stage started
        from, and a stage that moved a cell angle leaves it orthonormal in a
        metric the forward model no longer uses: the structure factor reads
        the components through the cell it is handed, which is the live one.
        A turn on the frame's coefficient sphere is then not a rigid rotation
        of the moment, so a rotation the powder cannot see reads as one it
        can, and the modulus DOF is no longer |m|.  Here each frame is rebuilt
        at the cell the decoded values give the phase, and the DOFs re-seeded
        to the same components, as at a stage start.

        Gram-Schmidt of the held frame's rows rather than of the allowed
        basis: the rows span the basis's nested subspaces in the same order
        and sense, so the result is the frame :meth:`reframe_moments` builds
        at the same cell, to rounding, and no structure is needed.  Returns
        the atom base paths whose frame was rebuilt, ``[]`` wherever no angle
        moved.
        """
        if not self._moment_frames:
            return []
        values = self.decode(self.x0())
        frames: dict[str, np.ndarray] = {}
        for base, held in self._moment_frames.items():
            phase = _atom_paths.split(base).phase
            keys = [f"phases.{phase}.cell.{k}"
                    for k in ("a", "b", "c", "alpha", "beta", "gamma")]
            if all(k in values for k in keys):
                frames[base] = moment_frame(held, [values[k] for k in keys])
        return self._reseed_moments(frames)

    def restore_stage_start(self, values: Mapping[str, float], paths: Iterable[str],
                            frames: Mapping[str, np.ndarray]) -> list[str]:
        """Put ``paths`` back at ``values``, a stage's start, read in ``frames``.

        ``values`` and ``frames`` are what the stage started from
        (``decode(x0())`` and :meth:`moment_frames`, kept together).  A moment
        DOF is a number in its frame, so once :meth:`reframe_moments_at_values`
        has rebuilt a frame at the answer, a start value written into it
        states another moment.  So each site with a DOF in ``paths`` is first
        restated in its start frame (the moment it holds now, in the frame its
        start values were taken in), the values are written, and then every
        frame is rebuilt at the cell the values now hold: a site whose DOFs
        and cell all went back keeps its start frame, one whose cell alone
        went back gets a frame at the restored cell, the same moment.

        Where every frame is still the start's, nothing but the write runs, so
        a stage that rebuilt no frame restores exactly as before.  The body
        anchors and the ties are put back with the values, as every restore
        at a stage's answer does.  Returns the atom base paths whose frame
        changed, for the caller to push to the model.
        """
        paths = list(paths)
        changed = {b: f for b, f in frames.items()
                   if b in self._moment_frames
                   and not np.array_equal(f, self._moment_frames[b])}
        touched = [b for b in changed
                   if any(p.startswith(f"{b}.moment.") for p in paths)]
        restated = self._reseed_moments({b: changed[b] for b in touched})
        by_path = {e.path: e for e in self.entries}
        for path in paths:
            by_path[path].value = values[path]
        self.restore_body_anchors(paths)
        self.refresh_ties()
        if not changed:
            return []
        moved = self.reframe_moments_at_values()
        self._refresh_moment_components()
        return list(dict.fromkeys([*restated, *moved]))

    def pull_moment_frames(self, model) -> list[str]:
        """Seat this table's moment DOFs in ``model``'s frames (#598).

        For a table built *after* a fit from the written-back structure and
        evaluated on the fit's own model (``predict()``, ``report()``, the
        reflection table, a series' moment rows): the table seeds its DOFs in a
        frame built at the fitted cell, the model reads them in the last
        stage's, and where that stage moved an angle the pair would describe a
        moment neither of them holds.  The components are what the two agree
        on, so the DOFs are re-seeded to state them in the model's frames.
        Returns the atom base paths re-seeded.
        """
        frames: dict[str, np.ndarray] = {}
        for base in self._moment_frames:
            own = self._model_frame(model, base)
            if own is not None:
                frames[base] = own
        return self._reseed_moments(frames)

    def push_moment_frames(self, model) -> None:
        """Make ``model`` read the moment DOFs in this table's frames (#598).

        A compile builds each site's frame from the cell it is given, which is
        the right frame only when that is the cell the DOFs were seeded in.
        After a stage start's :meth:`reframe_moments` it is, and this changes
        nothing a compile did not already hold to roundoff.  The result's own
        compile (``Refinement._final_compile``) is the case it exists for: it
        is built at the *fitted* cell, so where the last stage moved an angle
        its frames are a third frame for the DOFs the solve refined in the
        stage's, and ``y_calc`` described a moment neither the solve nor the
        write-back had.
        """
        for base, frame in self._moment_frames.items():
            if self._model_frame(model, base) is None:
                continue
            at = _atom_paths.split(base)
            cp = model.phases[at.phase]
            cp.magnetic.frames[cp.atom_places[at.atom]] = frame

    def _model_frame(self, model, base: str) -> np.ndarray | None:
        """``model``'s frame for the site at ``base``, checked against ours."""
        at = _atom_paths.split(base)
        msites = getattr(model.phases[at.phase], "magnetic", None)
        if msites is None:
            return None
        own = msites.frames[model.phases[at.phase].atom_places[at.atom]]
        mine = self._moment_frames[base]
        if own is None or own.shape != mine.shape:
            raise ValueError(
                f"{base}: the compiled model has a "
                f"{0 if own is None else len(own)}-dimensional moment subspace "
                f"and the parameter table a {len(mine)}-dimensional one; they "
                f"were built from different structures")
        return own

    def _reseed_moments(self, frames: Mapping[str, np.ndarray]) -> list[str]:
        """Swap in ``frames`` and re-seed each DOF block to the same moment.

        A frame within ``_MOMENT_REFRAME_TOL`` of the one held is left as it
        was, DOFs and all: every orthogonal or hexagonal cell, whose angles are
        fixed by symmetry, and every boundary the cell did not move across, so
        those fits are bit-identical to what they were.  A zero moment keeps
        its DOFs too, because its angles are not recoverable from components
        that are all zero and they are what a later stage grows the moment
        along.  The coefficients are solved on the frame's rows
        (:func:`~rietx.crystallography.magnetic.moments.dofs_in_frame`), so a
        frame need not have been built at the cell this table holds.
        """
        if not frames:
            return []
        self._refresh_moment_components()
        by_path = {e.path: e for e in self.entries}
        moved: list[str] = []
        for base, frame in frames.items():
            old = self._moment_frames[base]
            if (frame.shape == old.shape
                    and float(np.max(np.abs(frame - old), initial=0.0))
                    <= _MOMENT_REFRAME_TOL):
                continue
            components = [by_path[f"{base}.moment.{name}"].value
                          for name in MOMENT_COMPONENTS]
            self._moment_frames[base] = np.array(frame, dtype=np.float64)
            moved.append(base)
            if not any(components):
                continue
            for k, value in enumerate(dofs_in_frame(frame, components)):
                entry = by_path[f"{base}.moment.dof{k}"]
                # a tied entry's own value is never read: decoding takes its
                # source's.  Writing one here would give the write-back a
                # moment (this entry's re-seed) that the compile (the
                # source's) does not hold, #598's mismatch again (review of
                # #615).  Its source is re-seeded in its own frame; the tied
                # entry follows it, as a tie means.
                if entry.tie is None:
                    entry.value = float(value)
        if moved:
            self._rebuild()
            # bring each tied entry's stored value to what decoding gives it,
            # so the components below are the ones the compile will build
            decoded = self.decode(self.x0())
            for e in self.entries:
                if e.tie is not None and e.path.endswith(
                        tuple(f".moment.dof{k}" for k in range(3))):
                    e.value = decoded[e.path]
            self._refresh_moment_components()
        return moved

    def moment_frames(self) -> dict[str, np.ndarray]:
        """The per-site frames of the current stage, for a caller that has to
        reproduce them — the forward model takes these, not its own."""
        return dict(self._moment_frames)

    def _collect_instrument(self, instrument: Instrument) -> None:
        # K is a fact about the radiation, not about this instrument, wherever
        # the radiation pins it.  A neutron beam is not polarised the way the
        # Thomson cross-section polarises X-rays, so Lp collapses to the bare
        # Lorentz factor at K = 1 — and a *free* entry there is worse than a
        # dead column: Lp(2θ, K) does move the pattern, so the solver would buy
        # Rwp by refining a term whose value the physics already knows.
        # Force-fixed rather than merely unfree, the WP-1073 rule — a parameter
        # the forward branch cannot legitimately use must be locked, or
        # ``set_vary`` frees it and nothing objects.
        self._add("instrument.polarization", instrument.source.polarization,
                  force_fixed=instrument.source.kind != "xray_cw")
        tof = instrument.source.kind == "neutron_tof"
        if tof:
            # A white beam is a continuum, so there is no line list and no
            # wavelength to register: ``TOFSource`` carries neither.  What it
            # carries instead is the bank's calibration, its d-polynomial
            # profile and its incident spectrum — **fixed by default**, because
            # a DIFC read from a `.iparm` is a calibration refined against a
            # standard.  Not force-fixed: freeing one constant against a *held*
            # certified cell is exactly how a bank is calibrated, so "can never
            # legitimately move" would be false — the distinction line 0's
            # wavelength draws below.
            for sub, cp in tof_source_parameters(instrument.source):
                self._add(f"instrument.source.{sub}", cp)
        else:
            self._collect_cw_source(instrument.source)
        geom = instrument.geometry
        for name in ("sample_displacement", "sample_transparency",
                     "axial_sl", "axial_hl"):
            self._add_instrument_row(
                instrument, f"instrument.geometry.{name}", getattr(geom, name),
                force_fixed=(tof or (geom.kind != "bragg_brentano"
                                     and name.startswith("sample_"))))
        for name in CAPILLARY_OFFSETS:
            offset = getattr(geom, name)
            # eq (4) divides by R.  Geometry's validator refuses a *stored*
            # free offset without one, but ``vary`` set after construction
            # re-runs no validator, and this is the last gate before a solve —
            # so refuse here too, naming the field rather than quietly holding
            # the parameter (a held aberration reads as "measured zero").
            usable = bool(not tof and geom.kind == "debye_scherrer"
                          and geom.goniometer_radius_mm)
            if offset.vary and not usable:
                raise ValueError(
                    f"instrument.geometry.{name} cannot vary without "
                    f"goniometer_radius_mm: eq (4) is "
                    f"Δ2θ = (−a·sin2θ + b·cos2θ)/R and R is unset"
                    if not tof else
                    f"instrument.geometry.{name} cannot vary on a neutron_tof "
                    f"bank: eq (4) is Δ2θ = (−a·sin2θ + b·cos2θ)/R, a shift in "
                    f"degrees 2θ, and this pattern's abscissa is a flight "
                    f"time in microseconds. A bank's position calibration is "
                    f"instrument.source.difc/difa/tzero/difb")
            # force-fixed rather than merely unfree when R is missing, because
            # ``_position_shift_deg`` skips the term without one: a free entry
            # there would be a dead column — a parameter the solver moves and
            # the model does not read.
            self._add(f"instrument.geometry.{name}", offset,
                      force_fixed=not usable)
        # surface roughness is opt-in, so it is *skipped* when absent rather
        # than added locked: a table built from an instrument without the block
        # is byte-for-byte the pre-WP-0502 table.  No geometry gate needed —
        # Geometry's validator already refuses the block on non-flat specimens.
        for sub, cp in roughness_parameters(geom.surface_roughness):
            self._add(f"instrument.geometry.surface_roughness.{sub}", cp)
        for name in ("u", "v", "w", "x", "y"):
            self._add_instrument_row(instrument, f"instrument.profile.{name}",
                                     getattr(instrument.profile, name))
        # the monochromator box: skipped when undeclared, the roughness idiom
        for name, cp in box_parameters(instrument.profile):
            self._add_instrument_row(instrument, f"instrument.profile.{name}", cp)
        for sub, cp in background_parameters(instrument.background):
            self._add(f"instrument.background.{sub}", cp)
        # Additive broad peaks: skipped when none is declared rather than added
        # locked, the surface-roughness idiom one loop up.  No gate — a peak
        # composes with every background model and every geometry, which is the
        # whole reason it lives beside ``background`` rather than inside its
        # union.
        for sub, cp in extra_component_parameters(instrument.extra_components):
            self._add(f"instrument.extra_components.{sub}", cp)
        for j, eq in enumerate(instrument.peak_equations):
            for name, p in eq.coefficients.items():
                self._add(f"instrument.peak_equations.{j}.{name}", p)

    def _add_instrument_row(self, instrument: Instrument, path: str,
                            p: Parameter, *, force_fixed: bool = False) -> None:
        """``_add``, except for a :data:`BANK_ABSENT_PATHS` row on a bank.

        That row is not registered, and a *declared* ``vary=True`` on it is
        refused by name rather than quietly dropped, because it is a claim the
        caller made about a parameter the bank does not have.
        """
        if not _bank_absent(instrument, path):
            self._add(path, p, force_fixed=force_fixed)
            return
        if p.vary:
            raise ValueError(
                f"{path} cannot vary on a neutron_tof bank: it is a "
                f"constant-wavelength parameter, and a bank carries its role "
                f"under its own name ({BANK_ROLES}). A bank's table "
                f"has no {path} row (issue #442)")

    def _collect_cw_source(self, source) -> None:
        """The emission lines and their wavelengths — constant-wavelength only.

        Split out of :meth:`_collect_instrument` unchanged when the
        time-of-flight arm arrived: a white beam has neither list, and the
        reasoning below is entirely about a *line*.
        """
        for il, line in enumerate(source.lines):
            # line 0 defines the intensity scale: its weight is degenerate with
            # the phase scale factors, so it is always held fixed
            self._add(f"instrument.source.lines.{il}.weight", line.weight,
                      force_fixed=(il == 0))
        # The wavelength, and the mirror image of the weight rule above it.  A
        # line weight's scale lives inside this source, so **line 0** is the one
        # that must be held; a wavelength's scale lives in the *cell*, which may
        # be shared across patterns this table cannot see, so line 0 is the
        # one that may be *free* — and only when somebody else is counting.
        #
        # Two locks and one refusal, in the shape ``CAPILLARY_OFFSETS`` uses
        # just below.  Lines 1+ are force-fixed unconditionally: within one
        # source the lines' wavelength *ratio* is atomic physics (the NIST
        # column in ``schemas.instrument._KA_DOUBLETS`` is quoted for exactly
        # this reason, ~20 ppm), so a free secondary line is a second flat
        # direction beside the first — the WP-1073 rule that a parameter which
        # cannot legitimately move is force-fixed rather than merely unfree.  In
        # a single-pattern table *every* line is force-fixed, because there λ
        # is exactly degenerate with the cell whatever the data; that is what
        # lets ``ParameterRow.held_because`` tell the truth about it without a
        # fourth held-reason, and what stops a glob freeing it by accident.  And
        # a *declared* ``vary=True`` there is refused by name rather than
        # quietly swallowed, because it is a claim the caller made.
        wl_params = list(source.wavelength_parameters)
        # No single-pattern check here: ``_rebuild`` runs at the end of
        # ``__init__`` and at every stage boundary, and it is the only place
        # that sees both free sets at once.  Checking here as well would be a
        # second authority for one fact, and the weaker of the two — it cannot
        # see a cell freed by a later stage.
        for il, wl in enumerate(wl_params):
            # Line 0 is NOT force-fixed even in a single-pattern table.  A
            # free λ there is admissible whenever the *cell* is held — which is
            # what a certified standard is for — so "can never legitimately
            # move", which is what force_fixed asserts, would be false.  The
            # λ-versus-cell condition is dynamic (stages call ``set_vary``), so
            # it is enforced in ``_rebuild`` where the free set is known rather
            # than frozen here.  Line > 0 keeps it: a Kα2 wavelength is a
            # physical constant, not a calibration target.
            self._add(f"instrument.source.lines.{il}.wavelength", wl,
                      force_fixed=il > 0)

    # -- the affine constraint block -----------------------------------
    def _flatten(self, tie: AffineTie, _seen: tuple[str, ...] = ()
                 ) -> tuple[list[tuple[int, float]], float]:
        """Resolve a tie onto untied entries: chains collapse, cycles raise."""
        terms: list[tuple[int, float]] = []
        const = tie.const
        for path, coeff in tie.terms:
            if path in _seen:
                raise ValueError(f"cyclic parameter tie through {path!r}")
            i = self._paths.get(path)
            if i is None:
                raise ValueError(f"tie references unknown parameter {path!r}")
            src = self.entries[i]
            if src.tie is None:
                terms.append((i, coeff))
            else:
                sub_terms, sub_const = self._flatten(src.tie, _seen + (path,))
                terms.extend((j, coeff * c) for j, c in sub_terms)
                const += coeff * sub_const
        return terms, const

    def _rebuild(self) -> None:
        """Recompile p_phys = C·p_free + d from the current entries.

        Free entries get unit rows, held entries put their value in ``d``,
        tied entries scatter flattened coefficients into ``C`` (free
        sources) and ``d`` (held sources + constants).  Rebuilds happen
        only at stage boundaries (``set_vary`` / ``commit`` / ``set_tie``),
        never inside a least-squares run, so the map is a constant matmul
        while the optimiser looks at it.

        **The derived rows follow, here** (WP-1805, the #773 follow-up).  Every
        writer that moves a value outside a solve ends in a rebuild — the
        seeds, the anchored-DOF rebase, re-anchor and displacement, the tie
        refresh — and any of them can move a block input (a seeded cell
        length, a body origin), so the refresh is made where they all pass
        rather than remembered by each.
        """
        self._paths = {e.path: i for i, e in enumerate(self.entries)}
        self._free_idx = [i for i, e in enumerate(self.entries) if e.vary and e.tie is None]
        col = {i: k for k, i in enumerate(self._free_idx)}
        n, m = len(self.entries), len(self._free_idx)
        c_rows: list[int] = []
        c_cols: list[int] = []
        c_vals: list[float] = []
        tied: list[tuple[int, list[tuple[int, float]]]] = []
        d = np.zeros(n, dtype=np.float64)
        for i, e in enumerate(self.entries):
            if e.tie is None:
                if i in col:
                    c_rows.append(i)
                    c_cols.append(col[i])
                    c_vals.append(self._value_scale.get(e.path, 1.0))
                else:
                    d[i] = e.value
            else:
                terms, const = self._flatten(e.tie, (e.path,))
                d[i] = const
                for j, coeff in terms:
                    if j in col:
                        c_rows.append(i)
                        c_cols.append(col[j])
                        c_vals.append(coeff)
                    else:
                        d[i] += coeff * self.entries[j].value
                tied.append((i, [(j, c) for j, c in terms
                                 if j in col and c != 0.0]))
        self._C = sparse.csr_matrix((c_vals, (c_rows, c_cols)), shape=(n, m))
        self._d = d
        self._tie_windows = self._derive_tie_windows(tied, d)
        self._rebuild_derived()
        if self._derived_idx:
            self._refresh_derived()

    # -- the derived blocks (WP-1804) ------------------------------------
    def _rebuild_derived(self) -> None:
        """Index every block's inputs/outputs and build the declared reach.

        ``_reach`` has C's shape: an affine row carries C's own pattern, and a
        derived row the union of the rows its declared inputs reach — so a
        body atom row reaches the origin, rotation and cell columns whether or
        not the rotation happens to leave it still at this θ.  Built once per
        rebuild, like C, and read by every pattern reader instead of C.
        """
        blocks = getattr(self, "derived", [])
        self._derived_idx: list[tuple[np.ndarray, np.ndarray]] = []
        if not blocks:
            self._reach = self._C
            return
        for block in blocks:
            ins = np.array([self._paths[q] for q in block.inputs], dtype=np.intp)
            outs = np.array([self._paths[q] for q in block.outputs], dtype=np.intp)
            self._derived_idx.append((ins, outs))
        # One sparse product a block (WP-2355): the outputs' rows are the
        # pattern times the inputs' rows, nonzero where any input reaches.
        # Every factor is 0 or 1, so a sum is positive exactly where the
        # union of the row-by-row additions was.  In declaration order, since
        # a later block may read an earlier one's output.
        n = self._C.shape[0]
        reach = (abs(self._C) > 0.0).astype(np.float64).tocsr()
        for block, (ins, outs) in zip(blocks, self._derived_idx, strict=True):
            pattern = sparse.csr_matrix(np.asarray(block.reach_pattern(),
                                                   dtype=np.float64))
            rows = ((pattern @ reach[ins]) > 0.0).astype(np.float64)
            keep = np.ones(n)
            keep[outs] = 0.0
            place = sparse.csr_matrix(
                (np.ones(len(outs)), (outs, np.arange(len(outs)))),
                shape=(n, len(outs)))
            reach = (sparse.diags(keep) @ reach + place @ rows).tocsr()
        reach.eliminate_zeros()
        self._reach = reach

    def add_derived(self, block: DerivedBlock) -> None:
        """Declare a nonlinear block after the affine one (WP-1804).

        Every output must be an existing **locked** entry no earlier block
        writes: the block is that row's only writer, as the space group is a
        locked coordinate's.  Every input must exist and must not be written
        by this block or a later one, so the blocks apply in one pass in
        declaration order.  Every frame input must be an input.  The outputs'
        values are written from the map at once, so the table never holds a
        derived row that disagrees with it.
        """
        for q in (*block.inputs, *block.outputs):
            if q not in self._paths:
                raise ValueError(f"derived block names unknown parameter {q!r}")
        # the shapes are checked before anything is registered: the rebuild
        # below reads the reach pattern, and a block that failed there would
        # be left half-declared (the #773 follow-up)
        shape = (len(block.outputs), len(block.inputs))
        pattern = np.asarray(block.reach_pattern())
        if pattern.shape != shape or pattern.dtype != bool:
            raise ValueError(
                f"derived block's reach_pattern() is {pattern.dtype} "
                f"{pattern.shape}; it must be bool {shape} (outputs × inputs)")
        written = {q for b in self.derived for q in b.outputs}
        for q in block.outputs:
            e = self.entries[self._paths[q]]
            if not e.locked or e.tie is not None:
                raise ValueError(
                    f"{q!r} cannot be a derived row: a block's output must be "
                    "a locked entry with no tie, which only the block writes")
            if q in written:
                raise ValueError(f"{q!r} is already written by another derived block")
        own = set(block.outputs)
        for q in block.inputs:
            if q in own:
                raise ValueError(f"derived block reads its own output {q!r}")
        # the data-support count drops a frame input from the atoms it reaches
        # (statistics.structural_free_paths); a name outside the inputs would
        # drop nothing and read as declared (WP-2067)
        for q in block.frame_inputs:
            if q not in block.inputs:
                raise ValueError(
                    f"derived block's frame input {q!r} is not one of its inputs")
        # an earlier block has already been evaluated on its inputs, so a later
        # block may not write one of them: the earlier block would hold a value
        # computed from the input's state before this write
        earlier_inputs = {q for b in self.derived for q in b.inputs}
        for q in block.outputs:
            if q in earlier_inputs:
                raise ValueError(
                    f"{q!r} is an input of an earlier derived block, so this "
                    "block cannot write it: blocks apply in declaration order "
                    "and the earlier one would evaluate on a stale value")
        self.derived.append(block)
        self._rebuild()            # which refreshes the derived rows too

    def derived_paths(self) -> frozenset[str]:
        """Every entry a derived block writes."""
        return frozenset(q for b in self.derived for q in b.outputs)

    def _apply_derived(self, p: np.ndarray) -> None:
        """Overwrite the derived rows of the physical vector ``p``, in order."""
        for block, (ins, outs) in zip(self.derived, self._derived_idx, strict=True):
            p[outs] = block.evaluate(p[ins])

    def _refresh_derived(self) -> None:
        """Write every derived row's entry value from its block.

        Where a value changes outside a solve (a build, ``set_values``, a
        commit) the derived rows follow it here — the slot
        :meth:`_refresh_moment_components` holds for the moment.
        """
        if not self.derived:
            return
        p = np.array([e.value for e in self.entries], dtype=np.float64)
        self._apply_derived(p)
        for block, (ins, outs) in zip(self.derived, self._derived_idx, strict=True):
            for k, i in enumerate(outs):
                e, v = self.entries[int(i)], float(p[int(i)])
                if not e.lo <= v <= e.hi and math.isfinite(v):
                    # to first order the terms a formula adds are ∂f/∂x·x
                    with np.errstate(invalid="ignore"):
                        size = float(np.abs(block.jacobian(p[ins])[k]) @ np.abs(p[ins]))
                    v = p[int(i)] = landed(v, e.lo, e.hi, size)
                e.value = v
            # a derived row is held in the affine block, so ``d`` carries it
            self._d[outs] = p[outs]

    def local_jacobian(self, theta: np.ndarray) -> sparse.csr_matrix:
        """∂p_phys/∂p_free at θ (n_entries × n_free): C, with derived rows exact.

        With no block this **is** C (the same object), so every reader that
        switched from C to this is bit-identical on a table without a body.
        With blocks, each derived row is its block's Jacobian chained through
        the rows of its inputs — C's rows, or an earlier block's — so a body
        atom's row carries the origin, rotation and cell columns at θ, where
        the anchor rows of a linearisation would be 2.3–2.9 % off after a 3°
        solve (WP-1803's record).
        """
        if not self.derived:
            return self._C
        p_free = np.asarray(theta, dtype=np.float64)
        p = self._C @ p_free + self._d if len(p_free) else self._d.copy()
        jac = self._C.toarray()
        for block, (ins, outs) in zip(self.derived, self._derived_idx, strict=True):
            x = p[ins]
            jac[outs] = block.jacobian(x) @ jac[ins]
            p[outs] = block.evaluate(x)
        return sparse.csr_matrix(jac)

    def finite_slopes(self, theta: np.ndarray) -> sparse.csr_matrix:
        """:meth:`local_jacobian`, for a reader that factorises it at one θ.

        A formula can have no finite slope where a stage starts: ``sqrt(a)`` at
        a = 0, whose row is then inf in its own column and nan in the others.
        The row moves all the same, so it is read as its declared reach
        (:meth:`reach_block`), 1.0 in every column that moves it.  C itself on
        a table without a block.
        """
        if not self.derived:
            return self._C
        with np.errstate(invalid="ignore"):
            jac = self.local_jacobian(theta).toarray()
        bad = np.flatnonzero(~np.isfinite(jac).all(axis=1))
        jac[bad] = self._reach[bad].toarray()
        return sparse.csr_matrix(jac)

    def reach_block(self) -> sparse.csr_matrix:
        """C's sparsity with each derived row's **declared** reach (WP-1804).

        What the pattern readers ask instead of C: :attr:`moving_paths`,
        :meth:`column_reach`, :meth:`unmeasured_rows` and
        ``optimize.least_squares._column_extras``.  Only the pattern is a
        claim: on a table with a block every stored value is 1.0, so a
        coefficient is read off :meth:`constraint_block`, never here (#801).
        ``C`` itself on a table without a block.
        """
        return self._reach

    def _derive_tie_windows(self, tied: list[tuple[int, list[tuple[int, float]]]],
                            d: np.ndarray) -> dict[int, tuple[float, float]]:
        """Each free source's window, intersected over every dependent it drives.

        The derivation and its prior art are :func:`tie_window`'s; this is the
        bookkeeping around it.  Two rules the arithmetic does not state.

        A dependent claiming nothing on either side constrains nothing, so an
        entry with two infinite bounds is skipped rather than contributing a
        ±inf window — measured on this tree, that is **every tie the package
        derives**: 52 of them across four real structures (68 with anisotropic
        ADPs), all single-term, and not one with a finite bound, because cell
        lengths, angles and fractional coordinates all carry the
        :class:`~rietx.schemas.common.Parameter` default of ±inf.  So this
        narrows a *user's* tie and provably nothing else, which is what made it
        safe to apply unconditionally rather than behind a freeze.

        Co-source ranges are read from the entries' own **declared** bounds and
        never from another window computed here, so the result does not depend
        on the order dependents are visited in.  Using the wider input keeps
        every window an outer box, which is the direction :func:`tie_window`
        needs.

        An empty intersection is **refused, not clipped**: two declarations that
        cannot both hold is the caller contradicting themselves, and this table
        has no diagnostics channel to say so in (the rule that puts a CIF's
        angle repair in the reader instead).  Limits that meet at the value the
        source is at contradict nothing, though their arithmetic can cross by a
        rounding (0.1 against 1 − 0.9): the row has no room, which is the
        solve's to refuse if it is still free then (:meth:`no_room`).
        """
        # each side carries the dependent that set it, because the fix for a
        # window is almost never on the parameter the window is *on*
        acc: dict[int, tuple[float, str, float, str]] = {}
        for i, free_terms in tied:
            e = self.entries[i]
            if not (math.isfinite(e.lo) or math.isfinite(e.hi)):
                continue
            spans = [(j, c, min(c * self.entries[j].lo, c * self.entries[j].hi),
                      max(c * self.entries[j].lo, c * self.entries[j].hi))
                     for j, c in free_terms]
            for j, coeff, _, _ in spans:
                off_lo = float(d[i]) + sum(s for k, _, s, _ in spans if k != j)
                off_hi = float(d[i]) + sum(s for k, _, _, s in spans if k != j)
                if math.isnan(off_lo) or math.isnan(off_hi):
                    continue          # ±inf cancelling: nothing is claimed
                lo, hi = tie_window(e.lo, e.hi, coeff, off_lo, off_hi)
                if math.isnan(lo) or math.isnan(hi):
                    continue          # …and again once the bound is subtracted
                w_lo, from_lo, w_hi, from_hi = acc.get(
                    j, (-math.inf, e.path, math.inf, e.path))
                if lo > w_lo:
                    w_lo, from_lo = lo, e.path
                if hi < w_hi:
                    w_hi, from_hi = hi, e.path
                acc[j] = (w_lo, from_lo, w_hi, from_hi)
        out: dict[int, tuple[float, float]] = {}
        for j, (lo, from_lo, hi, from_hi) in acc.items():
            e = self.entries[j]
            if max(lo, e.lo) > min(hi, e.hi) and not (
                    e.lo <= e.value <= e.hi
                    and all(self._keeps_its_bounds(p) for p in (from_lo, from_hi))):
                blame = from_lo if lo > e.lo else from_hi
                raise ValueError(
                    f"{blame!r} follows {e.path!r}, and staying inside its own "
                    f"bounds needs {e.path} in [{lo:g}, {hi:g}] — which cannot "
                    f"be reconciled with {e.path}'s own [{e.lo:g}, {e.hi:g}]. "
                    f"Widen one of the two, or change the tie's coefficient")
            # **Never hand the solver an x0 it has already left.**  A window
            # says where a source may *go*, and the value it is *at* is a
            # separate fact — one that ``commit`` can put an ulp the wrong side
            # of, since a stage that stops on a window writes its answer back
            # through ``decode`` and ``_rebuild`` recomputes the window from it.
            # Widening to admit the value costs an ulp there and needs no
            # tolerance to tune, where the alternative is ``least_squares``
            # refusing the *next* stage with "x0 is infeasible" about a
            # parameter nobody tied.
            #
            # It also decides what happens to a state that was inconsistent
            # before any window existed.  Those are caught earlier now — the
            # write-back in ``apply_to_models`` refuses at declaration, naming
            # the path, the value, the bound and the tie — but "earlier" is not
            # "always", and this is deliberately not the place to raise: the
            # refusal WP-1337 § #246 wants belongs in its own voice beside
            # ``tie()``'s other six, and reaching a DOF target's coordinates is
            # that WP's task 4.  The computation it needs is right here, on the
            # *flattened* ties; only the refusal is missing.
            v = e.value
            out[j] = (min(lo, v), max(hi, v))
        return out

    #: Paths whose freedom λ trades against.  A cell *angle* is included: a
    #: monoclinic β scales no length on its own, but the metric it enters is
    #: what d is computed from, so freeing it alongside λ is the same family.
    _CELL_SUFFIXES = ("a", "b", "c", "alpha", "beta", "gamma")

    def check_wavelength_against_cell(self) -> None:
        """Refuse a free λ that nothing pins.  Called once per **solve**.

        Pinned means :meth:`wavelength_pin` finds a cell that fixes the d
        scale (:meth:`cell_pins`): beside a free cell, only one the caller
        fixed, a certified standard in the mixture, against which λ then refines
        beside the other phases' cells, each free or fixed by the caller too
        (:meth:`cell_blocks`, WP-2148).  With every length free, λ
        and the cells scale together, an exactly flat direction.

        A plan's stage asks it too, once its free set has settled and before
        it takes its own holds (``Refinement._solve_stage``).  At the solve
        those holds are on the table, and a cell the *support* hold froze,
        of a phase the data cannot see, would read here as a standard and
        admit the flat direction (review of PR #1575).

        The condition is *dynamic* — a cumulative plan can free the cell in one
        stage and λ in a later one — so it cannot be frozen at construction,
        and ``force_fixed`` (which asserts a parameter can *never* legitimately
        move) is the wrong mechanism for it.

        **Why the solve entry and not** ``_rebuild``.  ``_rebuild`` sees every
        vary change, which makes it the tempting seam, but not every vary
        change is a request to fit: ``identifiability.exchangeability_scan``
        frees candidate parameters temporarily to measure whether the data can
        tell them apart, and *that* probe is exactly how a caller finds out λ
        and the cell are exchangeable.  Refusing it there would break the
        diagnostic that diagnoses this very degeneracy.  A raise belongs where
        an answer would otherwise be produced from a flat direction, which is
        the solve.

        Single-pattern only.  The joint case is ``MultiParameterTable``'s,
        which asks the same rule over every pattern at once; this one must
        not second-guess it.
        """
        if getattr(self, "_joint", False):
            return
        free = {self.entries[i].path for i in self._free_idx}
        lam = sorted(p for p in free if _is_wavelength(p))
        if not lam or self.wavelength_pin() is not None:
            return
        cell = sorted(p for p in free
                      if ".cell." in p and p.rsplit(".", 1)[-1] in self._CELL_SUFFIXES)
        raise ValueError(self.wavelength_refusal(lam[0], cell[0] if cell else None))

    def wavelength_refusal(self, lam: str, cell: str | None, *,
                           moving: Collection[str] = ()) -> str:
        """The refusal of a free λ that nothing pins, in this table's facts.

        One text for the solve and for the check before a fit starts
        (``Refinement._unfreed_settings``).  ``cell`` is a free cell row to
        name, ``moving`` as in :meth:`cell_pins`.
        """
        beside = (f"{lam} and {cell} cannot both be free" if cell
                  else f"{lam} cannot be free")
        notes = "".join(f"{n}  " for n in self.unpinned_notes(moving=moving))
        if self.wavelength_blocked(moving=moving):
            return (f"{lam} cannot be free here.  {notes}"
                    f"{_BESIDE_A_STANDARD[0].upper()}{_BESIDE_A_STANDARD[1:]}.  Or fix λ")
        why = ("d = λ/(2 sin θ) fixes only the product, so scaling λ and every "
               "reciprocal lattice length together leaves every computed "
               "position unchanged — an exactly flat direction no amount of "
               "data removes" if self._scale_is_flat(moving=moving) else
               "d = λ/(2 sin θ) fixes only the product of λ and the reciprocal "
               "cell, so λ would take on the error of whatever cell value "
               "it is measured against")
        # a standard whose scale is fixed at 0 has its call in the notes
        fix = ("" if self._absent_standards(moving=moving) else
               "Fix the cell of a standard in the pattern "
               '(hold("phases.<i>.cell.*"), or vary=False on its lengths; what '
               "a certified standard is for, and how a wavelength is calibrated: "
               "one fixed cell pins the scale for the other phases, each free or "
               "fixed by you too), or fix λ.  ")
        # the fix first, with the calls the notes give (an absent standard's
        # is only there), then the reason
        return (
            f"{beside}. {fix}{notes}No phase in the pattern has its whole "
            f"cell fixed by you, and {why}.  "
            "Across several patterns of one specimen sharing a cell, N − 1 "
            "wavelengths are measurable: rietx.refine_joint")

    def _scale_is_flat(self, *, moving: Collection[str] = ()) -> bool:
        """Whether every cell length in the pattern can move.  One that stays
        put breaks the scaling with λ, whoever left it there."""
        return not any(self._cell_fixed(ip, moving=moving) for ip in self._cell_rows()
                       if not self._phase_absent(ip, moving=moving))

    def _absent_standards(self, *, moving: Collection[str] = ()) -> list[str]:
        """The phases whose whole cell the caller fixed but whose scale is
        fixed at 0, by index: no standard until that scale refines."""
        return [ip for ip, rows in self._cell_rows().items()
                if self._phase_absent(ip, moving=moving)
                and not any(self._row_moves(e, moving=moving) for e in rows)
                and all(map(self._fixed_by_caller, rows))]

    def _declined_because(self) -> tuple[str, str]:
        """``WAVELENGTH_NOT_FREED``'s reason and remedy on this table now."""
        if self.wavelength_blocked():
            return _BESIDE_A_STANDARD, (
                "If you meant to calibrate the wavelength, have every cell beside "
                "the standard either free in the wavelength's own stage or fixed "
                "at a value you know, and fix nothing there that an earlier stage "
                "refined.")
        because = (
            "no phase in the pattern has its whole cell (a, b and c) fixed by you, "
            "and d = lambda/(2 sin theta) fixes only the ratio of the wavelength to "
            "the cell, so " + (
                "the two could scale together without moving a peak"
                if self._scale_is_flat() else
                "the wavelength would take on the error of whatever cell value it "
                "is measured against"))
        absent = self._absent_standards()
        if absent:
            return because, (
                "If you meant to calibrate the wavelength, refine the scale of phase "
                f"{absent[0]}, whose cell you fixed; the other phases' cells then "
                "refine beside it.")
        return because, (
            "Fix the cell of a standard in the pattern if you meant to calibrate the "
            "wavelength; the other phases' cells then refine beside it.")

    def wavelength_blocked(self, *, moving: Collection[str] = ()) -> bool:
        """Whether a standard is in the pattern and :meth:`wavelength_blocks`
        alone keeps λ from refining against it."""
        return (any(self.cell_pins(moving=moving).values())
                and self.wavelength_blocks(moving=moving))

    def _cell_rows(self) -> dict[str, list[Entry]]:
        """Phase index → its cell-length rows (a, b, c), in entry order."""
        rows: dict[str, list[Entry]] = {}
        for e in self.entries:
            ip = _cell_length_phase(e.path)
            if ip is not None:
                rows.setdefault(ip, []).append(e)
        return rows

    def _whole_cells(self) -> dict[str, list[Entry]]:
        """Phase index → its six cell rows, lengths and angles, in entry order."""
        rows: dict[str, list[Entry]] = {}
        for e in self.entries:
            parts = e.path.split(".")
            if (len(parts) == 4 and parts[0] == "phases" and parts[2] == "cell"
                    and parts[3] in self._CELL_SUFFIXES):
                rows.setdefault(parts[1], []).append(e)
        return rows

    def _cell_fixed(self, ip: str, *, moving: Collection[str] = ()) -> list[str]:
        """The cell lengths of phase ``ip`` that cannot move now, by path."""
        return [e.path for e in self._cell_rows().get(ip, ())
                if not self._row_moves(e, moving=moving)]

    def _fixed_by_caller(self, e: Entry,
                         _seen: frozenset[str] = frozenset()) -> bool:
        """Whether the caller fixed the value this row takes (WP-2148).

        ``vary=False`` on the model, ``hold`` or a declaration's ``held``.  A
        setting of ``None`` is undecided: the row may sit still, and nobody
        said it should.  A row that follows others is asked through them, by
        its tie or its derived block, as :meth:`_row_moves` asks it; a tie
        onto a constant alone is the caller's own statement of a value.
        """
        if e.path in _seen:
            return False
        seen = _seen | {e.path}
        if e.tie is not None:
            terms, _ = self._flatten(e.tie, (e.path,))
            return all(self._fixed_by_caller(self.entries[j], seen)
                       for j, c in terms if c != 0.0)
        for block in self.derived:
            if e.path in block.outputs:
                return all(self._fixed_by_caller(self.entries[self._paths[q]], seen)
                           for q in block.inputs if q in self._paths)
        # a joint call's Declaration(held=...) marks the row and not a setting
        return (self.setting(e.path) is False
                or (getattr(self, "_joint", False) and e.path in self._verb_held))

    def _not_fixed_by_caller(self, e: Entry,
                             _seen: frozenset[str] = frozenset()) -> list[str]:
        """The rows to fix for ``e`` to be the caller's (:meth:`_fixed_by_caller`):
        ``e`` itself, or what its tie or its derived block reads."""
        if e.path in _seen or self._fixed_by_caller(e):
            return []
        seen = _seen | {e.path}
        if e.tie is not None:
            terms, _ = self._flatten(e.tie, (e.path,))
            sources = [self.entries[j] for j, c in terms if c != 0.0]
        else:
            sources = [self.entries[self._paths[q]] for block in self.derived
                       if e.path in block.outputs
                       for q in block.inputs if q in self._paths]
        if not sources:
            return [e.path]
        return list(dict.fromkeys(p for q in sources
                                  for p in self._not_fixed_by_caller(q, seen)))

    def forget_stages(self) -> None:
        """Start a fit: no stage has moved a cell, held one or read a phase."""
        self._stage_moved, self._settled_free = set(), set()
        self._unseen, self._unseen_now = set(), set()
        self.let_go, self._on_standard = set(), False
        self.wavelength_measured = {}

    def judge_cells(self, phases: Iterable[str] | None = None) -> None:
        """Ask nothing of the cells of ``phases`` (by index; ``None``, of every
        phase) in :meth:`cell_blocks`.

        For a replay, or a refit of an answer's own free set: the run that made
        that set asked.  A refit on other patterns names only the phases the
        answer could not see, since the pattern it drops may hold the
        wavelength that let a cell stay undecided."""
        self._judged = set(self._whole_cells() if phases is None else phases)

    def settle_cells(self) -> None:
        """Forget which rows the last stage's own holds fixed.

        Called once a stage's frees, its lift of those holds and its fixes are
        applied: a cell row that is not free now is one the stage leaves fixed."""
        self._settled_free = set()

    def note_moving_rows(self) -> None:
        """Remember the rows free now, once a stage's free set settles.

        A row one stage refined and a later one fixed carries the fit's own
        answer, and with it the error of the λ it was refined with.  So a cell
        pins no scale for the rest of the fit, and any such row keeps λ from
        refining beside a standard (:meth:`wavelength_blocks`)."""
        moving = {e.path: ip for ip, rows in self._whole_cells().items()
                  for e in rows if self._row_moves(e)}
        self._settled_free = {*moving, *(e.path for e in self.entries
                                         if e.tie is None and self._row_moves(e))}
        self._stage_moved |= self._settled_free
        if any(_is_wavelength(e.path) and self._row_moves(e) for e in self.entries):
            self._on_standard = (
                any(self.cell_pins(undecided_pins=False).values())
                and not self.wavelength_blocks(undecided_pins=False))
        if self._on_standard:
            # refined together with a λ the standard decides, a row is measured
            self._stage_moved -= {p for p in self._stage_moved & self._settled_free
                                  if ".cell." not in p}
        # and what was said of a cell that stayed put is untrue once it moves
        now = self._unpinned() if self.unpinned_said else {}
        for ip in set(moving.values()) & set(self.unpinned_said):
            if now.get(ip) != self.unpinned_said[ip]:
                if ip in self._said_later:
                    self.unpinned_said[ip] = self._said_later[ip]
                else:
                    del self.unpinned_said[ip]

    def note_unseen(self, phases: Iterable[int | str]) -> None:
        """Remember the phases the last answer could not see, by index.

        Such a phase adds nothing to the pattern, so its cell blocks no λ
        (:meth:`cell_blocks`).  One read as unseen before stays so while λ is
        free: the λ was admitted on that reading.  :meth:`wavelength_doubts` asks
        this answer alone, since a phase whose lines a wrong λ put off their peaks is
        seen once λ is right, and pulls it: 23 ppm at an esd of 2 on made data.
        """
        lam = any(_is_wavelength(e.path) and self._row_moves(e) for e in self.entries)
        self._unseen_now = {*map(str, phases)}
        self._unseen = self._unseen_now | (self._unseen if lam else set())

    def seat_unseen(self, phases: Iterable[str]) -> None:
        """Take over :meth:`unseen_phases` from the table a stage before used."""
        self._unseen, self._unseen_now = set(phases), set(phases)

    def unseen_phases(self) -> set[str]:
        """The phase indices :meth:`note_unseen` holds."""
        return set(self._unseen)

    def _adds_nothing(self, ip: str, *, moving: Collection[str] = (),
                      now: bool = False) -> bool:
        """Whether phase ``ip`` draws nothing λ could be measured against.

        Its scale is fixed at 0, or the last answer could not see it.  The
        second only while its scale refines: a scale left fixed at a value the
        data do not support draws peaks all the same.  ``now`` leaves out a phase
        that only an earlier answer could not see (:meth:`note_unseen`)."""
        if self._phase_absent(ip, moving=moving):
            return True
        i = self._paths.get(f"phases.{ip}.scale")
        return ip in (self._unseen_now if now else self._unseen) and i is not None and (
            self.entries[i].path in self._settled_free
            or self._row_moves(self.entries[i], moving=moving))

    def _undecided_cells_pin(self, moving: Collection[str]) -> bool:
        """Whether a cell nobody fixed pins this table's scale: a single
        pattern with no cell free, and none a stage of this fit moved."""
        return (not getattr(self, "_joint", False)
                and not any(".cell." in p and not self._adds_nothing(
                    p.split(".")[1], moving=moving) for p in self._stage_moved)
                and not self.any_cell_moves(moving=moving))

    def cell_pins(self, *, moving: Collection[str] = (),
                  undecided_pins: bool | None = None) -> dict[str, str | None]:
        """Per phase index, its first length path if its cell pins, or ``None``.

        :func:`wavelength_pin_sets`' input for this table, beside
        :meth:`cell_blocks`.  A phase pins the d scale when **none** of its
        cell lengths can move and **the caller fixed** them
        (:meth:`_fixed_by_caller`): a certified standard.  A cell
        that merely stays put pins nothing beside a free one.  Its value is
        whatever the model was built with, and λ refined against it takes that
        value's error over and passes it to every free cell: on a synthetic
        Si + CeO₂ pattern an undecided Si cell 1000 ppm off gave a λ 995 ppm
        off at 461 esd, at a GoF of 1.009.

        Where no cell of this table is free, no stage of this fit has moved one
        (:meth:`note_moving_rows`) and none is fixed by the caller, an undecided
        cell does pin, as
        a single-pattern fit of a standard alone has always read it.  A joint
        table sees one pattern and cannot tell, so ``undecided_pins`` is the
        joint fit's answer (``MultiParameterTable._undecided_cells_pin``);
        without it an undecided cell pins nothing there, and links the
        patterns that share it as a free one does.

        One fixed length of an otherwise free cell would break the flat
        direction too (Bragg's law needs every length to scale), but the fence
        asks for the whole cell its messages name, the WP's rule and the
        stricter one; a partly fixed cell pins nothing here.
        Read from the **entries**, not ``_free_idx``, for :meth:`set_vary`'s
        reason (see :meth:`wavelength_pin`).  A length tied to a free one
        moves with it, so a cubic ``b`` follows ``a``.

        A phase that is not in the pattern has no entry at all
        (:meth:`_phase_absent`): no peak of it is there to measure λ against,
        and none carries a scale to another pattern.  That is what a joint fit
        of a standard and a sample declares by fixing the absent one's scale
        at zero, and the time-of-flight form of this rule reads it the same
        way (``params.multi._present``).  A phase that is declared present and
        that the data cannot see is a different question, a reading of the
        data (issue #1581), and still pins here.

        ``moving`` names columns to read as free although the table holds
        them: the run's own holds (the support hold, a collapse), which froze
        a cell the caller never fixed.  The fence settles before those holds,
        so a report worded after them passes them here to name the pin the
        fence admitted λ against (review of PR #1575, finding 1).
        """
        if undecided_pins is None:
            undecided_pins = self._undecided_cells_pin(moving)
        put = {ip: rows for ip, rows in self._cell_rows().items()
               if not self._phase_absent(ip, moving=moving)}
        fixed = {ip for ip, rows in put.items()
                 if not any(self._row_moves(e, moving=moving) for e in rows)}
        # a cell the caller fixed is the standard, and no undecided one beside it
        stated = {ip for ip in fixed if all(map(self._fixed_by_caller, put[ip]))}
        pins = stated or (fixed if undecided_pins else stated)
        return {ip: rows[0].path if ip in pins else None for ip, rows in put.items()}

    def cell_blocks(self, *, moving: Collection[str] = (),
                    undecided_pins: bool | None = None,
                    now: bool = False) -> dict[str, list[Entry]]:
        """The cells that keep λ fixed beside a standard: phase index → the
        rows, lengths and angles, that stay put and that the caller did not fix.

        λ refines beside a fixed standard only where every other cell in the
        pattern is free or was fixed by the caller too.  A cell that stays put
        for no stated reason is measured against as the standard is, and pulls
        λ to its own error: 1000 ppm off beside a true Si cell gave a λ 920 ppm
        off at an esd of 20, and one an earlier stage refined, which has taken
        up the error of the λ it was refined with, pulled λ back to within 22
        ppm of its start, 500 ppm off.  A row that symmetry fixes or ties is decided.

        A phase that adds nothing to the pattern blocks nothing
        (:meth:`_adds_nothing`, which reads ``now``).  Neither does a row the package fixed for
        the time being, the run's own hold of a free cell or a trial's pin.

        Empty where undecided cells pin (``undecided_pins``, as in
        :meth:`cell_pins`): there they are the standard.
        """
        if undecided_pins is None:
            undecided_pins = self._undecided_cells_pin(moving)
        if undecided_pins:
            return {}
        out: dict[str, list[Entry]] = {}
        for ip, rows in self._whole_cells().items():
            if ip in self._judged or self._adds_nothing(ip, moving=moving, now=now):
                continue
            loose = [e for e in rows if not self._row_decided(e, moving=moving)]
            if loose:
                out[ip] = loose
        return out

    def fitted_then_fixed(self, *, moving: Collection[str] = (),
                          now: bool = False) -> list[str]:
        """The rows an earlier stage of this fit refined and that are fixed now,
        each with the error of the λ it was refined with.

        Any row by any name, but a cell, which :meth:`cell_blocks` asks about, and
        a wavelength, which :meth:`undecided_wavelengths` does.  On synthetic Si + CeO₂ with λ started
        500 ppm off, a zero shift refined first and then fixed left λ 569 ppm
        off at an esd of 92, and a microstrain, which moves no line, 76 at 12.
        One refined beside a λ the standard decides is measured and not in it.
        """
        out = []
        for e in self.entries:
            if (e.path not in self._stage_moved or e.path in self._settled_free
                    or ".cell." in e.path or _is_wavelength(e.path)
                    or self._row_moves(e, moving=moving)):
                continue
            parts = e.path.split(".")
            if parts[0] != "phases" or not self._adds_nothing(
                    parts[1], moving=moving, now=now):
                out.append(e.path)
        return out

    def wavelength_blocks(self, *, moving: Collection[str] = (),
                          undecided_pins: bool | None = None) -> bool:
        """Whether something here stays put at a value nobody vouches for: a
        cell the caller neither freed nor fixed (:meth:`cell_blocks`), or a row
        this fit refined and then fixed (:meth:`fitted_then_fixed`).

        λ measured beside it takes on its error, whichever free row carries it
        over, so what counts is where a fixed value came from and never which
        rows could pass it on.  A rank test cannot see it: λ is well determined
        there, and wrong.  Nothing blocks where undecided cells pin, as in
        :meth:`cell_blocks`."""
        if undecided_pins is None:
            undecided_pins = self._undecided_cells_pin(moving)
        return not undecided_pins and bool(
            self.cell_blocks(moving=moving, undecided_pins=False)
            or self.fitted_then_fixed(moving=moving))

    def wavelength_doubts(self, *, moving: Collection[str] = (),
                          beside: bool = False) -> dict[str, str]:
        """What a λ that did refine was measured beside and nobody vouches for.

        :meth:`wavelength_blocks` said aloud where the fence lets λ refine all
        the same: with no cell free, against another pattern's held λ
        (``beside``), or beside a phase no answer had seen yet.  A cell nobody fixed is in doubt only beside a pin
        somebody did state; alone, it is the standard.  Asked of this answer: a
        phase it sees counts, though the fence let λ refine while it was unseen."""
        rows = self._whole_cells()
        cells = (self.cell_blocks(moving=moving, undecided_pins=False, now=True) if beside or
                 any(self.cell_pins(moving=moving, undecided_pins=False).values()) else {})
        return {ip: self._blocks_because(ip, rows[ip], loose, True, moving=moving)
                for ip, loose in cells.items()} | self._then_fixed_because(
                    moving=moving, now=True)

    def undecided_wavelengths(self, *, moving: Collection[str] = ()) -> list[Entry]:
        """The wavelengths that stay put here, that the caller did not fix and that
        no stage of this fit measured (:attr:`wavelength_measured`).

        In a joint fit such a λ pulls the λ of another pattern through whatever
        free row the two share (``MultiParameterTable.wavelength_doubts``).  A
        secondary line is left out: it is locked, so no call frees or fixes it."""
        return [e for e in self.entries if _is_wavelength(e.path) and not e.locked
                and e.path not in self._settled_free
                and not self._row_moves(e, moving=moving)
                and not self._fixed_by_caller(e)
                and not self.wavelength_measured.get(e.path)]

    def _then_fixed_because(self, *, moving: Collection[str] = (),
                            now: bool = False) -> dict[str, str]:
        """:meth:`_unpinned`'s sentence for :meth:`fitted_then_fixed`'s rows."""
        rows = self.fitted_then_fixed(moving=moving, now=now)
        if not rows:
            return {}
        one = len(rows) == 1
        return {"rows": f"{' and '.join(rows)} {'was' if one else 'were'} refined by an earlier "
                f"stage of this fit and then fixed, so {'it carries' if one else 'they carry'} "
                "the error of the wavelength used there: leave "
                f"{'it' if one else 'them'} free in the wavelength's stage (out of its "
                "turn_off), or free in no stage."}

    def _row_decided(self, e: Entry, _seen: frozenset[str] = frozenset(), *,
                     moving: Collection[str] = ()) -> bool:
        """Whether a cell row is free, fixed by the caller, or fixed by
        symmetry, read through its tie or its derived block as
        :meth:`_row_moves` and :meth:`_fixed_by_caller` read it."""
        if (e.path in _seen or e.path in self._settled_free
                or self._row_moves(e, moving=moving)):
            return True
        seen = _seen | {e.path}
        if e.tie is not None:
            terms, _ = self._flatten(e.tie, (e.path,))
            return all(self._row_decided(self.entries[j], seen, moving=moving)
                       for j, c in terms if c != 0.0)
        for block in self.derived:
            if e.path in block.outputs:
                return all(self._row_decided(self.entries[self._paths[q]], seen,
                                             moving=moving)
                           for q in block.inputs if q in self._paths)
        return e.locked or e.held or self._fixed_by_caller(e)

    def any_cell_moves(self, *, moving: Collection[str] = ()) -> bool:
        """Is any cell parameter free, a length or an angle?"""
        return any(self._row_moves(e, moving=moving) for e in self.entries
                   if ".cell." in e.path
                   and e.path.rsplit(".", 1)[-1] in self._CELL_SUFFIXES)

    def pin_text(self, pin: str, *, scope: str = "",
                 only: Collection[str] | None = None) -> str:
        """A cell in words: its lengths with their values, the ones that follow
        another left out (cubic ``b`` follows ``a``)."""
        ip = pin.split(".")[1]
        rows = (self._cell_rows()[ip] if only is None else
                [e for e in self._whole_cells()[ip] if e.path in only])
        rows = [e for e in rows if e.tie is None] or rows[:1]
        return ", ".join(
            f"{scope}{e.path} = {e.value:.6f} "
            f"{'deg' if _cell_length_phase(e.path) is None else 'A'}" for e in rows)

    def pin_is_stated(self, pin: str) -> bool:
        """Whether the caller fixed the cell ``pin`` names, or it only stayed put."""
        return all(map(self._fixed_by_caller, self._cell_rows()[pin.split(".")[1]]))

    def note_unpinned(self) -> None:
        """Keep :meth:`unpinned_notes` as they stand while a stage declines λ."""
        self.unpinned_said = self._unpinned()
        self.declined_because = self._declined_because()
        # what to say of a cell that blocks λ now, should a later stage free it
        blocks = self.cell_blocks(undecided_pins=False)
        standard = any(self.cell_pins(undecided_pins=False).values())
        self._said_later = {
            ip: (f"Phase {ip}'s cell was fixed when the wavelength was to refine "
                 f"({self.pin_text(loose[0].path, only=[e.path for e in loose])}) and "
                 f"was freed after that: {self._decide_call(ip, loose, standard)}")
            for ip, loose in blocks.items()}

    def wavelength_lets_go(self) -> bool:
        """Whether a free λ is to be fixed where it stands, a value measured
        against a standard, because something beside that standard now stays put.

        No for a λ refined while some cell nobody fixed was its standard too:
        its value may carry that cell's error, so the solve refuses it."""
        return self._on_standard and self.wavelength_blocked()

    def unpinned_notes(self, *, moving: Collection[str] = ()) -> list[str]:
        """:meth:`_unpinned`'s sentences, in phase order."""
        return list(self._unpinned(moving=moving).values())

    def _unpinned(self, *, moving: Collection[str] = ()) -> dict[str, str]:
        """What keeps λ fixed here, a sentence per phase and one for ``"rows"``.

        Every cell that blocks it (:meth:`cell_blocks`) says who left it where
        it is, nobody or an earlier stage, and gives the call, and so do the
        other rows this fit refined and then fixed.  Where no
        standard is in the pattern, so does a cell the caller fixed that cannot
        be one: fixed in part, or of a phase whose scale is fixed at 0.
        """
        out: dict[str, str] = {}
        standard = any(self.cell_pins(moving=moving, undecided_pins=False).values())
        blocks = self.cell_blocks(moving=moving, undecided_pins=False)
        for ip, rows in self._whole_cells().items():
            if ip in blocks:
                out[ip] = self._blocks_because(ip, rows, blocks[ip], standard,
                                               moving=moving)
                continue
            fixed = [e for e in rows if _cell_length_phase(e.path) is not None
                     and not self._row_moves(e, moving=moving)]
            if standard or not fixed or not all(map(self._fixed_by_caller, fixed)):
                continue
            if self._phase_absent(ip, moving=moving):
                out[ip] = (f"Phase {ip}'s cell is fixed but its scale is fixed at 0, so it "
                           "is not in the pattern: to use it as the standard, call "
                           f'set_vary("phases.{ip}.scale", True).')
            else:
                where = self.pin_text(fixed[0].path, only=[e.path for e in fixed])
                out[ip] = (f"Phase {ip} has only part of its cell fixed ({where}), "
                           "and the whole cell is asked for.")
        return out | self._then_fixed_because(moving=moving) if standard else out

    def _blocks_because(self, ip: str, rows: list[Entry], loose: list[Entry],
                        standard: bool, *, moving: Collection[str] = ()) -> str:
        """:meth:`_unpinned`'s sentence for a cell that blocks λ.

        Freeing it is a remedy only beside a ``standard``; with none, it leaves
        every cell free and λ with nothing to be measured against."""
        where = self.pin_text(loose[0].path, only=[e.path for e in loose])
        call = self._decide_call(ip, loose, standard)
        if any(e.path in self._stage_moved for e in loose):
            return (f"Phase {ip}'s cell ({where}) was refined by an earlier stage of "
                    "this fit and is fixed now, so it carries the error of the "
                    f"wavelength it was refined with: {call}")
        decided = [e for e in rows if e not in loose and not e.locked and e.tie is None]
        who = ("nobody fixed it" if not decided else
               "only part of it is free" if any(self._row_moves(e, moving=moving)
                                                for e in decided) else
               "you fixed only part of it")
        to_fix = self._to_fix(loose)
        follows = ("" if all(p.startswith(f"phases.{ip}.cell.") for p in to_fix)
                   else f", follows {' and '.join(to_fix)}")
        return (f"Phase {ip}'s cell stays where it is ({where}{follows}) and {who}: "
                f"{call}")

    def _to_fix(self, loose: list[Entry]) -> list[str]:
        """The rows to fix for ``loose`` to be the caller's: a cell that
        follows a variable is fixed at the variable."""
        return list(dict.fromkeys(p for e in loose for p in self._not_fixed_by_caller(e)))

    def _decide_call(self, ip: str, loose: list[Entry], standard: bool) -> str:
        """The calls that decide a cell that blocks λ (:meth:`_blocks_because`)."""
        to_fix = self._to_fix(loose)
        it = " and ".join(to_fix)
        if all(p.startswith(f"phases.{ip}.cell.") for p in to_fix):
            it, to_fix = "it", [f"phases.{ip}.cell.*"]
        holds = " and ".join(f'hold("{p}")' for p in to_fix)
        return ((f"free {it} in the same stage as the wavelength, or, " if standard else "")
                + "if you know its value, set it with set_values(...) and then call "
                f"{holds}.")

    def _phase_absent(self, ip: str, *, moving: Collection[str] = ()) -> bool:
        """Whether phase ``ip`` is declared out of the pattern: its scale is a
        plain row fixed at exactly zero.  A structure-free phase's intensities
        do not carry the scale, so no phase of a Le Bail or Pawley fit, nor one
        declared ``intensities="pawley"``, is absent by it.  Nor is any phase
        of a table no fit has given its mode: the scale may be zero because a
        Le Bail fit comes next, and the solve, which knows, asks again."""
        i = self._paths.get(f"phases.{ip}.scale")
        if i is None or self._fit_mode != "rietveld" or ip in self._declared_pawley:
            return False
        e = self.entries[i]
        return e.value == 0.0 and e.tie is None and not self._row_moves(e, moving=moving)

    def set_fit_mode(self, mode: str | None) -> None:
        """Tell the table which intensity mode the fit runs in, or ``None``
        for not known yet.

        The table freezes no intensities itself; the one rule here that depends
        on them is whether a scale of zero takes a phase out of the pattern."""
        self._fit_mode = mode

    def _row_moves(self, e: Entry, _seen: frozenset[str] = frozenset(), *,
                   moving: Collection[str] = ()) -> bool:
        """Whether a row can move under the entries' current ``vary`` flags:
        it is free, tied with a nonzero coefficient on a free row, or the
        output of a derived block (a parent cell's child cell, a formula) one
        of whose inputs moves.  A derived output is a locked row with no tie,
        so without the last clause it would read as held (review of WP-2148).
        A row in ``moving`` counts as free (:meth:`cell_pins`)."""
        if e.vary or e.path in moving:
            return True
        if e.tie is not None:
            terms, _ = self._flatten(e.tie, (e.path,))
            return any(c != 0.0 and self._row_moves(self.entries[j], _seen | {e.path},
                                                    moving=moving)
                       for j, c in terms)
        if e.path in _seen:
            return False
        for block in self.derived:
            if e.path in block.outputs:
                return any(self._row_moves(self.entries[self._paths[q]],
                                           _seen | {e.path}, moving=moving)
                           for q in block.inputs if q in self._paths)
        return False

    def wavelength_pin(self, *, moving: Collection[str] = ()) -> str | None:
        """What pins this pattern's d scale: a cell's length path, or ``None``.

        The one predicate the single-pattern fence reads, at four seats:
        :meth:`check_wavelength_against_cell` (the refusal at the solve), the
        refusal before a fit starts (``Refinement._unfreed_settings``), the
        glob skip in :meth:`set_vary`, and ``ParameterRow.needs_held_cell``
        (``Refinement.parameters``).  Four readers of one answer, so a plan
        cannot free what the solve refuses, nor skip what it would admit
        (WP-2148: the skip asked "is any cell free?", and a stage freeing the
        sample's cell beside λ dropped λ in silence although a held standard
        pinned it).

        The pattern's own wavelength is never a pin here: it is the row being
        asked about, and a secondary line's is locked to line 0 by atomic
        physics, so it carries line 0's scale rather than fixing one.

        **Order.**  Read from the entries rather than ``_free_idx``, which is
        rebuilt only at the end of ``set_vary`` and so is one call stale inside
        it; ``set_vary`` asks it once, after every other row of the call is
        applied, so the answer does not depend on where λ sits in ``entries``
        (a ``vars.X`` driving a cell sits after it).
        ``test_a_glob_skips_it_while_the_cell_is_free_but_not_when_held``'s
        ``WL not in hits`` assertion on the held-cell table pins it.

        ``moving`` is :meth:`cell_pins`' (the run's own holds, read as free).
        """
        return next(iter(self.wavelength_pin_set(moving=moving)), None)

    def wavelength_pin_set(self, *, moving: Collection[str] = ()) -> tuple[str, ...]:
        """Every cell :meth:`wavelength_pin` could name, one path a phase."""
        return wavelength_pin_sets([False], [self.cell_pins(moving=moving)],
                                   blocked=[self.wavelength_blocks(moving=moving)])[0]

    def constraint_block(self) -> tuple[sparse.csr_matrix, np.ndarray]:
        """The current (C, d) with rows in entry order, columns in θ order."""
        return self._C, self._d

    # -- table surgery (used by Wyckoff constraint wiring) -------------
    def add_parameter(self, path: str, value: float, *, vary: bool | None = None,
                      lo: float = -np.inf, hi: float = np.inf,
                      unit: str | None = None) -> None:
        """Append a synthetic parameter (e.g. a Wyckoff displacement DOF).

        Synthetic paths must not collide with existing entries; pick names
        outside the model tree, e.g. ``phases.0.atoms.O3.dof.0``.  ``unit`` is
        recorded as :meth:`_add` records a model parameter's, so a named
        variable sized like the width it replaces gets that width's floor seed.
        """
        if path in self._paths:
            raise ValueError(f"parameter {path!r} already exists")
        self.entries.append(Entry(path=path, value=value, vary=vary is True,
                                  lo=lo, hi=hi))
        self._settings[path] = vary
        if vary is False:
            # fixed, as :meth:`_hold_fixed_settings` holds a model row
            self.entries[-1].held = True
            self._caller_held.add(path)
            self._setting_held.add(path)
        self._units[path] = unit
        self._rebuild()

    def remove_parameter(self, path: str) -> None:
        """Take back :meth:`add_parameter`.  Refused while another row reads it."""
        if path not in self._paths:
            raise ValueError(f"unknown parameter {path!r}")
        readers = [e.path for e in self.entries if e.path != path and e.tie is not None
                   and any(src == path for src, _ in e.tie.terms)]
        readers += [q for b in self.derived if path in b.inputs for q in b.outputs]
        if readers or path in self.derived_paths():
            raise ValueError(f"cannot remove {path!r}: "
                             + (f"{readers[0]!r} follows it" if readers
                                else "an expression sets it"))
        del self.entries[self._paths[path]]
        for record in (self._settings, self._units):
            record.pop(path, None)
        for marks in (self._caller_held, self._setting_held, self._verb_held,
                      self._caller_tied):
            marks.discard(path)
        self._rebuild()

    def tie_source_refusal(self, tie: AffineTie) -> tuple[str, str] | None:
        """The first source of ``tie`` the affine block cannot carry, or ``None``.

        A source that is locked or derived is flattened into d at its value of
        the moment and never moves again: a locked row holds no column, and a
        derived row is written after the matmul.  Measured before this refusal
        (WP-1803): the dependent's C row emptied and it left ``moving_paths``
        with no error.  The mirror of ``apply_value_scale``'s refusal of a
        scaled source.  A tied source is read through its chain, as
        :meth:`_flatten` will read it, so one resting on a locked or derived
        row is refused too (the #773 round-2 gap).  Returns ``(path, what)``,
        ``what`` naming the row — ``"derived row"``, ``"locked row"``, or the
        chain; one authority for :meth:`set_tie`, which raises, and
        ``Refinement._apply_ties``, which drops the tie and says so (a model
        edit never stops a build).
        """
        derived = self.derived_paths()
        for src, _ in tie.terms:
            if src not in self._paths:
                continue
            # an untied source is its own one leaf
            leaves, _ = self._flatten(AffineTie.identity(src))
            for i, _ in leaves:
                e = self.entries[i]
                k = ("derived" if e.path in derived
                     else "locked" if e.locked else None)
                if k is not None:
                    return src, (f"{k} row" if e.path == src
                                 else f"row tied to the {k} row {e.path!r}")
        return None

    def set_tie(self, path: str, tie: AffineTie | None) -> None:
        """(Re)declare an entry as an affine function of other entries.

        Tying forces ``vary=False`` (the entry leaves θ; its sources carry
        the freedom).  Locked entries cannot be retied.  ``None`` unties.
        """
        i = self._paths.get(path)
        if i is None:
            raise ValueError(f"unknown parameter {path!r}")
        e = self.entries[i]
        if e.locked:
            raise ValueError(f"cannot tie structurally locked parameter {path!r}")
        if tie is not None:
            reason = self.tie_source_refusal(tie)
            if reason is not None:
                src, what = reason
                raise ValueError(
                    f"cannot tie {path!r} to {src!r}: the source is a "
                    f"{what}, which the affine block cannot carry, so "
                    f"{path!r} would be frozen at its present value")
        if tie is not None:
            self._refuse_body_increment_tie(path, tie)
        e.tie = tie
        if tie is not None:
            e.vary = False
            self._caller_tied.add(path)
        else:
            self._caller_tied.discard(path)
        if self._origin:
            # a tie can fix the origin itself, or tie away the entry holding
            # it; the fix ends in the rebuild, so one is enough
            self._fix_origin()
        else:
            self._rebuild()

    def _body_increment_kind(self, path: str) -> str | None:
        """``"rotation"``/``"torsion"``/``"origin"`` for a body increment, else ``None``.

        Read off each body's block, :attr:`_anchored_torsions` and
        :attr:`_body_origin_dofs`, the data built where each increment is
        anchored, never off the name.
        """
        if any(path in block.rotation_paths(bbase) for bbase, _, block in self._bodies):
            return "rotation"
        if any(path in paths for paths in self._anchored_torsions.values()):
            return "torsion"
        if any(path in dofs for dofs in self._body_origin_dofs.values()):
            return "origin"
        return None

    def _refuse_body_increment_tie(self, path: str, tie: AffineTie) -> None:
        """A body increment ties only to an increment of its own kind (WP-1805).

        δω and δo restart at zero at every table build while the record moves,
        so a dependent that does not restart with them reads the increment of
        one build against the anchor of the next: WP-1803 measured the
        dependent at 0.07 after the commit and back at 0.02 on the next build.
        Both directions are refused, naming the pair; a body DOF may follow
        another body DOF of the same kind, since both reset together.
        """
        target = self._body_increment_kind(path)
        for src, _ in tie.terms:
            kind = self._body_increment_kind(src)
            if kind == target:
                continue
            if kind is not None or target in ("rotation", "torsion"):
                raise ValueError(
                    f"cannot tie {path!r} to {src!r}: a rigid body's rotation, "
                    "torsion and origin increments restart at zero at every build "
                    "while its record moves, so only an increment of the same "
                    "kind can follow one (or be followed by one)")

    def add_expression(self, target: str, expression, *,
                       variables: Mapping[str, str],
                       constants: Mapping[str, float] | None = None):
        """Set ``target`` by an expression the user wrote (WP-1964).

        ``expression`` is text in the grammar of ``params.expression`` (or a
        parsed :class:`~rietx.params.expression.Expression`).  Each of its names
        is a **variable**, ``variables`` mapping it to an entry of this table
        (``"zero_a" → "vars.zero_a"``), or a **constant**, ``constants`` giving
        its number here (a pattern's coordinate).  A name in neither, or in
        both, is refused, and so is a variable or constant the expression does
        not use.

        The target becomes a derived row (:class:`~rietx.params.derived.
        ExpressionBlock`), locked with no tie.  So does every entry whose tie
        reads the target alone, such as a cubic ``b`` and ``c``: the block
        writes it from the same tie, after the target, where an affine row
        would read the target's stale value.  An entry tied to the target
        *and* to something else is refused by name, since the block cannot
        carry the other half.  Returns the block.
        """
        from .derived import ExpressionBlock
        from .expression import RESERVED, Expression, ExpressionError

        expr = expression if isinstance(expression, Expression) else Expression(expression)
        constants = dict(constants or {})
        variables = dict(variables)
        both = sorted(set(variables) & set(constants))
        if both:
            raise ValueError(f"{both[0]!r} is both a variable and a constant; "
                             "a name has one meaning")
        for name in (*variables, *constants):
            if name in RESERVED:
                raise ValueError(f"{name!r} is a reserved word of the expression "
                                 "grammar; rename it")
        known = {**variables, **constants}
        for name in expr.names:
            if name not in known:
                from .._nearmiss import did_you_mean
                hint = did_you_mean(name, known)
                raise ExpressionError(
                    "unbound", f"{target}: the expression names {name!r}, which is "
                    "neither a variable nor a coordinate" + (f"; {hint}" if hint else ""))
        unused = sorted(set(known) - set(expr.names))
        if unused:
            raise ValueError(f"{target}: {unused[0]!r} is declared but the expression "
                             f"{expr.text!r} does not use it")
        i = self._paths.get(target)
        if i is None:
            raise ValueError(f"unknown parameter {target!r}")
        e = self.entries[i]
        if e.tie is not None:
            sources = ", ".join(src for src, _ in e.tie.terms)
            raise ValueError(f"{target!r} is tied to {sources}, so an expression "
                             f"cannot set it; set {sources} instead")
        # a refine setting of False is outranked by the caller's own formula
        # (WP-2341, clause 7), so only the origin fix's hold refuses here
        if e.locked or (e.held and target not in self._setting_held):
            raise ValueError(f"{target!r} is {'locked' if e.locked else 'held'}, "
                             "so an expression cannot set it")
        for name, path in variables.items():
            if path not in self._paths:
                raise ValueError(f"variable {name!r} names unknown parameter {path!r}")
            if path == target:
                raise ValueError(f"{target!r} cannot be a variable of its own expression")
        followers: list[tuple[str, float, float]] = []
        for f in self.entries:
            if f.tie is None or f.path == target:
                continue
            terms, const = self._flatten(f.tie, (f.path,))
            if not any(j == i for j, _ in terms):
                continue
            coeff = sum(c for j, c in terms if j == i)
            if any(j != i and c != 0.0 for j, c in terms):
                raise ValueError(
                    f"{f.path!r} is tied to {target!r} and to another parameter "
                    f"(= {f.tie}); an expression's block can carry a follower of "
                    "the target alone")
            followers.append((f.path, coeff, const))
        e.vary = False
        e.locked = True
        ties = {path: self.entries[self._paths[path]].tie for path, _, _ in followers}
        for path, _, _ in followers:
            fe = self.entries[self._paths[path]]
            fe.tie = None
            fe.vary = False
            fe.locked = True
        block = ExpressionBlock(expr, target, {n: variables[n] for n in expr.names
                                               if n in variables},
                                {n: constants[n] for n in expr.names if n in constants},
                                followers)
        self.add_derived(block)
        self._formula_ties[target] = ties
        return block

    def remove_expression(self, target: str) -> None:
        """Take back :meth:`add_expression`: ``target`` is a row of its own again.

        It comes back fixed, at the value the formula gave it and with the hold
        it had.  Every row the block wrote for the target (a cubic ``b`` and
        ``c``) gets back the tie it had, so the symmetry never lets go.
        """
        block = next((b for b in self.derived if getattr(b, "target", None) == target),
                     None)
        if block is None:
            raise ValueError(f"no expression sets {target!r}")
        self.derived.remove(block)
        self.entries[self._paths[target]].locked = False
        for path, tie in self._formula_ties.pop(target).items():
            e = self.entries[self._paths[path]]
            e.locked = False
            e.tie = tie
        self._rebuild()

    def set_held(self, paths: str | Iterable[str], held: bool) -> list[str]:
        """Mark entries as the caller's declared hold.  Returns the ones that exist.

        Holding forces ``vary=False``, for the reason tying does: the caller
        has said this parameter does not move, and leaving it free would mean
        the very next solve moved it.  A locked or tied entry is marked anyway
        and the mark changes nothing about it, so a hold declared over a broad
        glob does not have to know which rows the space group had already
        taken; ``ParameterRow.held_because`` reports the structural reason
        first, because that is the one a caller cannot lift.

        It takes **several paths in one call**, and that is not a
        convenience.  The whole register is re-applied on every table build,
        and :meth:`_rebuild` walks every entry, so one rebuild per path made
        that re-application quadratic in the size of the hold: at 41 entries a
        ``hold("*")`` put a build from 1.13 ms to 2.10 ms, and the term grows
        as N².

        Unlike :meth:`set_tie` this returns rather than raising on an unknown
        path.  The register is re-applied on every build, and a path can
        vanish between two of them (a phase removed by ``edit``), which is
        the register owner's warning to give rather than this
        method's crash.
        """
        if isinstance(paths, str):
            paths = [paths]
        hits = []
        for path in paths:
            i = self._paths.get(path)
            if i is None:
                continue
            e = self.entries[i]
            if held:
                self._verb_held.add(path)
            else:
                self._verb_held.discard(path)
            if not held and path in self._setting_held:
                # the model fixed it (WP-2341); only the model releases it
                hits.append(path)
                continue
            e.held = held
            if held:
                e.vary = False
                self._caller_held.add(path)
            else:
                self._caller_held.discard(path)
            hits.append(path)
        if self._origin:
            # a caller's hold can fix the origin, making the table's
            # redundant; the fix ends in the rebuild, so one is enough
            self._fix_origin()
        else:
            self._rebuild()
        return hits

    # -- the floating origin of a polar group (WP-1912) -----------------
    def _fix_origin(self) -> None:
        """Hold one entry per direction the origin can still float in.

        For each phase declaring ``Phase.floating_origin = "hold"`` and each
        direction its origin floats in, the question is whether the columns
        that *could* be freed can shift every position of the phase along it
        and move nothing else (:meth:`_origin_floats`).  Where they can, the
        first candidate DOF (atom order, then body origins) that is a column
        is held: ``Entry.held``, which :meth:`set_vary` already refuses to
        free, so every plan and every caller of the table gets the same answer
        and no call site has to remember it.  Where they cannot, a tie or a
        hold of the caller's has fixed the origin already, and holding
        another coordinate would remove a real degree of freedom, so nothing
        is added.  A direction that floats with no candidate a column is
        recorded in :attr:`origin_unfixed`.

        Re-run on every build, tie and hold, because each can change the
        answer, and from scratch: the previous choice is taken back first,
        leaving a caller's own hold on the same entry (``_caller_held``) in
        place.  A taken-back entry gets back the ``vary`` its caller asked for
        while it was held (``_origin_wanted``), so moving the fix off an atom
        frees it again if a glob had asked for that.

        Which atom is held is the decision recorded on WP-1912 (2026-10-06):
        the first whose DOF moves it along the direction, the common powder
        practice.  A phase declaring ``"centroid"`` holds nothing here where
        two or more sites can move along the direction: each stage restrains
        their weighted centroid instead (Flack & Schwarzenbach 1988, Acta
        Cryst. A44, 499-506; :meth:`origin_slides`, ``model.origin``).  With
        one such site there is no centroid to restrain, so that direction is
        held exactly as ``"hold"`` holds it.

        A cross-phase tie can make the phase slide only **together with**
        another phase it is tied to (``phase=`` in :meth:`_origin_floats`,
        WP-2029).  That joint shift is flat too, so a ``"hold"`` phase is held
        for it, and the partner, whose tie now reaches a held DOF, gets no
        second hold.  A ``"centroid"`` phase is not held along a direction
        two or more of its sites move along (one site's is held as above): its
        restraint is one phase's centroid, which cannot fix a shift of two.
        Where such a phase slides only together with a tied phase, once
        every hold is placed, the direction is recorded in
        :attr:`origin_tied` instead, and ``model.origin.check_origin_ties``
        refuses it (the maintainer's ruling on WP-2029, 2026-12-15).
        """
        for path in self._origin_held:
            i = self._paths.get(path)
            wanted = self._origin_wanted.pop(path, None)
            if i is None or path in self._caller_held:
                continue
            self.entries[i].held = False
            if wanted is not None:
                self.entries[i].vary = wanted
        self._origin_held = {}
        self._origin_unfixed = {}
        # the equations are the tied rows, which no hold below changes, so
        # they are flattened once for every phase and direction
        rows = self._origin_rows()
        for ip, rec in self._origin.items():
            for f in rec.directions:
                if rec.mode == "centroid" and len(_candidate_sites(rec, f)) > 1:
                    continue  # the stage's restraint, never a hold
                if not self._origin_floats(rec, f, rows, phase=ip):
                    continue
                path = next((p for p in rec.candidates[f]
                             if self._holdable(p)), None)
                if path is None:
                    self._origin_unfixed.setdefault(ip, []).append(f)
                    continue
                e = self.entries[self._paths[path]]
                self._origin_wanted[path] = e.vary
                e.held = True
                e.vary = False
                self._origin_held[path] = (ip, f)
        # asked after every hold is placed, since a "hold" partner's hold can
        # fix the joint shift whichever phase comes first
        self._origin_tied = {}
        for ip, rec in self._origin.items():
            if rec.mode != "centroid":
                continue
            for f in rec.directions:
                if len(_candidate_sites(rec, f)) > 1:
                    partners = self._float_partners(rec, f, rows, phase=ip)
                    if partners:
                        hold = next((p for p in rec.candidates[f]
                                     if self._holdable(p)), None)
                        self._origin_tied.setdefault(ip, []).append(
                            (f, partners, hold))
        self._rebuild()

    def _holdable(self, path: str) -> bool:
        """Is ``path`` a column the origin fix may hold: untied, unlocked, not held?"""
        i = self._paths.get(path)
        if i is None:
            return False
        e = self.entries[i]
        return e.tie is None and not e.locked and not e.held

    def _origin_rows(self) -> list[tuple[str, list[tuple[int, float]]]]:
        """Every tied row :meth:`_origin_floats` reads, flattened onto untied entries.

        A displacement DOF's and a variable's own rows are left out, the
        forward model reading neither.
        """
        return [(e.path, self._flatten(e.tie, (e.path,))[0])
                for e in self.entries
                if e.tie is not None and e.path not in self._anchored_dofs
                and not is_variable_path(e.path)]

    def _origin_floats(self, rec: _OriginPhase, f: tuple[int, int, int],
                       tied: list[tuple[str, list[tuple[int, float]]]], *,
                       free_only: bool = False, phase: int | None = None) -> bool:
        """Can the columns a stage could free shift the phase along ``f`` alone?

        ``free_only`` asks it of the columns that **are** free now (``vary``
        and untied, the columns of θ) rather than of those a stage could free:
        :meth:`origin_slides`'s question, one solve for both callers.

        ``phase`` (the phase's own index) widens "alone" to "with the phases
        tied to it" (WP-2029): another phase whose coordinate rows a tie
        couples to this one may move too, by any shift of its own floating
        origin (:meth:`_phase_floats`), since that shift changes none of its
        intensities either.  Asked only where the phase cannot slide alone
        and a tied row of another phase shares its equations, so a table
        without cross-phase ties solves once, as it always did.  The partners
        grow along a chain of ties until the solve reaches no new phase.

        Exact linear algebra on the affine block, never a reading of names
        (WP-1342's rule): find Δθ over the columns that could be freed with
        every coordinate row of the phase moving by ``f`` and every other row
        the forward model reads not moving at all.  Only a displacement DOF
        or a named variable can take a nonzero step in such a Δθ, because
        every other column's own row is a model parameter that must stay
        still; so those are the unknowns, and the tied rows are the equations
        (a DOF's and a variable's own rows are left out, the forward model
        reading neither).  A held, locked or tied DOF is no column, so an atom
        the caller holds, or ties to a constant, makes a shift impossible and
        this returns ``False``: the origin is fixed already.

        Solved per connected component of the row-column graph, so a
        structure with no cross ties is one small block per atom and a large
        cell costs what its atoms do.
        """
        return self._float_partners(rec, f, tied, free_only=free_only,
                                    phase=phase) is not None

    def _float_partners(self, rec: _OriginPhase, f: tuple[int, int, int],
                        tied: list[tuple[str, list[tuple[int, float]]]], *,
                        free_only: bool = False, phase: int | None = None
                        ) -> tuple[int, ...] | None:
        """:meth:`_origin_floats`' solve, saying which phases the shift needs.

        ``None`` where the phase cannot slide along ``f``; ``()`` where it
        slides alone; otherwise the indices of the tied phases that must
        slide with it, which only a ``phase=`` call asks for.
        """
        cols = [i for i, e in enumerate(self.entries)
                if e.tie is None and not e.locked and not e.held
                and (e.vary or not free_only)
                and (e.path in self._anchored_dofs or is_variable_path(e.path))]
        targets = {c: float(f["xyz".index(c[-1])]) for c in rec.coords}
        ok, coupled = self._shift_solves(cols, targets, tied, {})
        if ok:
            return ()
        if phase is None:
            return None
        partners: dict[int, tuple[tuple, tuple[str, ...]]] = {}
        asked = {phase}
        # a partner's own shift can reach a third phase through another tie,
        # so the set grows until the solve reaches no phase not yet asked
        while new := coupled - asked:
            asked |= new
            for q in sorted(new):
                directions, coords = self._phase_floats(q)
                if directions:
                    partners[q] = (directions, coords)
            if not partners:
                return None
            ok, coupled = self._shift_solves(cols, targets, tied, partners)
            if ok:
                return tuple(sorted(partners))
        return None

    def _shift_solves(self, cols: list[int], targets: dict[str, float],
                      tied: list[tuple[str, list[tuple[int, float]]]],
                      partners: dict[int, tuple[tuple, tuple[str, ...]]]
                      ) -> tuple[bool, set[int]]:
        """:meth:`_origin_floats`' solve, and the other phases its equations reach.

        ``targets`` is each coordinate row's step along the shift; every
        other tied row must not move, except a ``partners`` phase's
        coordinate rows, which may move by any combination of that phase's
        floating directions (one extra unknown per direction).  Returns
        whether some Δθ meets every equation in the components the targets
        reach, and the phase indices of the tied rows in those components.
        """
        from scipy.sparse.csgraph import connected_components

        col = {i: k for k, i in enumerate(cols)}
        extra = {}  # partner coordinate row → [(extra column, coefficient)]
        n_c = len(cols)
        for _q, (directions, coords) in sorted(partners.items()):
            for g in directions:
                for c in coords:
                    v = float(g["xyz".index(c[-1])])
                    if v != 0.0:
                        extra.setdefault(c, []).append((n_c, -v))
                n_c += 1
        r_idx: list[int] = []
        c_idx: list[int] = []
        vals: list[float] = []
        rhs: list[float] = []
        paths: list[str] = []
        for path, terms in tied:
            row = {}
            for j, coeff in terms:
                k = col.get(j)
                if k is not None and coeff != 0.0:
                    row[k] = row.get(k, 0.0) + coeff
            for k, v in extra.get(path, ()):
                row[k] = row.get(k, 0.0) + v
            t = targets.get(path, 0.0)
            if not row and t == 0.0:
                continue
            for k, v in row.items():
                r_idx.append(len(rhs))
                c_idx.append(k)
                vals.append(v)
            rhs.append(t)
            paths.append(path)
        b = np.array(rhs, dtype=np.float64)
        if not b.any() or not cols:
            # no position of this phase to shift, or nothing that could shift it
            return False, set()
        n_r = len(rhs)
        a = sparse.csr_matrix((vals, (r_idx, c_idx)), shape=(n_r, n_c))
        graph = sparse.bmat([[None, a], [a.T, None]], format="csr")
        _, label = connected_components(graph, directed=False)
        reached = np.unique(label[:n_r][b != 0.0])
        coupled = {int(paths[r].split(".")[1]) for r in
                   np.flatnonzero(np.isin(label[:n_r], reached))
                   if paths[r].startswith("phases.")}
        for comp in reached:
            rows = np.flatnonzero(label[:n_r] == comp)
            cs = np.flatnonzero(label[n_r:] == comp)
            if cs.size == 0:
                return False, coupled
            block = a[rows][:, cs].toarray()
            step, *_ = lapack.lstsq(block, b[rows], rcond=None)
            if float(np.abs(block @ step - b[rows]).max()) > 1e-9:
                return False, coupled
        return True, coupled

    def _phase_floats(self, ip: int) -> tuple[tuple, tuple[str, ...]]:
        """Phase ``ip``'s floating directions and the coordinate rows its
        DOFs drive, declared or not (WP-2029).

        A declaring phase's are its record's; any other phase's are resolved
        here on first ask and kept, since :func:`floating_origin_basis` is
        the costly half and only a cross-phase tie asks.
        """
        rec = self._origin.get(ip)
        if rec is not None:
            return rec.directions, rec.coords
        if ip not in self._phase_floating:
            sg = resolve_group(*self._phase_groups[ip])
            directions = tuple(tuple(int(v) for v in f)
                               for f in floating_origin_basis(sg))
            prefix = f"phases.{ip}."
            coords = tuple(dict.fromkeys(
                c for d, terms in self._anchored_dofs.items()
                if d.startswith(prefix) for c, _ in terms))
            self._phase_floating[ip] = (directions, coords)
        return self._phase_floating[ip]

    def held_by(self, path: str) -> Literal["caller", "origin"] | None:
        """Who holds ``path`` on this table: the caller, the origin fix, or nobody.

        ``Entry.held`` has two writers (its docstring), and a verb that answers
        differently for the two reads this rather than its own register, so the
        answer is the table's, as the hold itself is.  ``"caller"`` wins where
        both could apply: the origin fix never holds a row the caller holds.
        """
        if path in self._caller_held:
            return "caller"
        if path in self._origin_held:
            return "origin"
        return None

    @property
    def origin_holds(self) -> dict[str, tuple[int, tuple[int, int, int]]]:
        """Path → (phase index, direction) of every entry held to fix an origin.

        Empty unless a phase declares ``Phase.floating_origin``.  The one
        authority for ``ParameterRow.origin_axis`` and for the
        ``ORIGIN_FIXED_ON_POLAR_AXIS`` diagnostic (WP-1912).
        """
        return dict(self._origin_held)

    @property
    def origin_unfixed(self) -> dict[int, list[tuple[int, int, int]]]:
        """Phase index → the floating directions no candidate could be held for.

        A direction lands here when the columns can still walk it and no DOF
        the shift moves is a column: every candidate tied (to a variable, say)
        or held.  The fit then keeps a flat direction, which
        ``ORIGIN_NOT_FIXED`` says.
        """
        return {ip: list(fs) for ip, fs in self._origin_unfixed.items()}

    @property
    def origin_tied(self) -> dict[int, list[tuple[tuple[int, int, int],
                                                  tuple[int, ...], str | None]]]:
        """Phase index → (direction, tied phases, a DOF a hold could fix it
        with) for each direction a ``"centroid"`` phase can slide along only
        together with the phases a tie couples to it.

        Asked of the columns a stage *could* free, so a verb can refuse
        before any stage runs.  One phase's centroid row cannot fix a shift
        of two phases, so no row is built for it (:meth:`origin_slides`) and
        ``model.origin.check_origin_ties`` refuses the table (WP-2029).
        """
        return {ip: list(v) for ip, v in self._origin_tied.items()}

    @property
    def origin_phases(self) -> dict[int, _OriginPhase]:
        """Phase index → its floating-origin record, for every declaring phase."""
        return dict(self._origin)

    def origin_slides(self) -> dict[int, list[tuple[int, int, int]]]:
        """Phase index → the directions the **free** columns slide it along.

        Asked per stage, of every phase declaring ``"centroid"``, by whoever
        builds that stage's origin restraint (``model.origin``): a direction
        is listed only where the columns free now can shift every coordinate
        of the phase along it and move nothing else, the
        :meth:`_origin_floats` solve over the free set.  Where they cannot (a
        stage that frees one atom's DOF, the caller's hold, a mode that
        force-fixes coordinates) the origin is fixed by what stays still, and
        a restraint row there would be a *structural* restraint, the hybrid
        Flack & Schwarzenbach (1988) warn against.  A direction this table
        holds (one site along it) is never free, so never listed.
        """
        rows = None
        out: dict[int, list[tuple[int, int, int]]] = {}
        for ip, rec in self._origin.items():
            if rec.mode != "centroid":
                continue
            for f in rec.directions:
                if rows is None:
                    rows = self._origin_rows()
                if self._origin_floats(rec, f, rows, free_only=True):
                    out.setdefault(ip, []).append(f)
        return out

    def undeclared_slides(self, paths: Iterable[str]
                          ) -> list[tuple[int, str, tuple[int, int, int]]]:
        """``(phase, space group, direction)`` for each floating origin the
        **free** columns walk and nobody declared, among ``paths``' phases.

        :meth:`origin_slides`' question of the other phases, those whose
        ``floating_origin`` is ``None``: asked where a finding names a set the
        data do not fix, so its advice can say when that set is the origin of
        a polar group.  A phase is listed only where one of ``paths`` is a DOF
        moving it along the direction and the free columns can shift the whole
        phase, alone or with the phases tied to it (:meth:`_origin_floats`).
        """
        asked = [p for p in paths if p in self._anchored_dofs]
        rows = None
        out: list[tuple[int, str, tuple[int, int, int]]] = []
        for ip in sorted({int(p.split(".")[1]) for p in asked}):
            if ip in self._origin:
                continue
            directions, coords = self._phase_floats(ip)
            for f in directions:
                if not any(coeff != 0.0 and f["xyz".index(c[-1])]
                           for p in asked if p.startswith(f"phases.{ip}.")
                           for c, coeff in self._anchored_dofs[p]):
                    continue
                if rows is None:
                    rows = self._origin_rows()
                rec = _OriginPhase(space_group=self._phase_groups[ip][0],
                                   directions=directions, candidates={},
                                   labels={}, coords=coords)
                if self._origin_floats(rec, f, rows, free_only=True, phase=ip):
                    out.append((ip, rec.space_group, f))
        return out

    def refresh_ties(self) -> None:
        """Recompute every tied entry's value from its sources.

        :meth:`commit` does this as a side effect of decoding θ, which is the
        only way values change *during* a refinement.  A direct edit of a source
        value — ``Refinement.set_values`` — has no θ to decode, and without this
        the dependents would keep the values they were collected with: setting
        ``a`` on a cubic phase would leave ``b`` and ``c`` behind, silently
        breaking the symmetry the tie exists to enforce.

        One pass suffices: :meth:`_flatten` resolves each tie onto *untied*
        entries, so no dependent is read before it is written.
        """
        self._rebuild()
        for e in self.entries:
            if e.tie is not None:
                e.value = self._implied(e.tie, e.path)
        self._rebuild()  # held tied entries contribute to d through their values
        self._refresh_derived()

    def rebase_anchored_dofs(self, paths: Iterable[str]) -> list[str]:
        """Take a user-tied displacement DOF back out of its coordinates' anchor.

        A coordinate DOF is a displacement *from the stored coordinate*: the
        row is ``x = x_stored + Σ Bₖ·θₖ`` and the DOF is rederived to zero on
        every build, so a rebuild reproduces ``x`` exactly.  That holds only
        while the DOF comes back at zero.  Tie one to a source that does
        **not** reset — a named variable, re-declared from its register at the
        value it holds — and the rebuild anchors at a coordinate that has
        already absorbed the displacement and then adds it again, once per
        table build, for as long as the tie is declared (WP-1432, issue #293).

        So the anchor is corrected here, where the tie is known: ``x_stored``
        less what the tie is about to contribute.  The rebuild then preserves
        the coordinate, which is the invariant the free case already had, and
        the DOF reads the displacement its tie says it is rather than zero.
        The anchor stops moving after the first rebuild and the coordinate is
        *derived* from the variable rather than accumulated, which is what
        makes a second ``fit()`` report what the first one did.

        Takes the paths just declared and returns the ones it rebased, so a
        caller can say that it happened.  A DOF whose source is another
        coordinate DOF contributes zero (both ends reset together) and is
        rebased by exactly nothing — that arm stays bit-identical.  An ADP or
        Stephens DOF is **absolute** and never appears in
        :attr:`_anchored_dofs`, so it is not reachable from here at all.

        Values are recomputed for the rows this touches rather than through
        :meth:`refresh_ties`, which would recompute every tied entry in the
        table for a repair that reaches two of them.

        **A path is rebased once per table, and the table is what remembers
        it.**  The correction subtracts from a stored constant, so a second
        application walks the coordinate the other way by the same amount.
        That is the defect mirrored, and it is just as silent.  A repeat call
        therefore skips what the first one did and rebases only what is new,
        which lets a caller hand the whole register over after declaring one
        more tie.  The guard is in the table rather than in a calling
        convention, for the reason :attr:`Entry.held` is: a convention is
        honoured only by the callers that remembered it, and the register
        gains consumers.
        """
        hits = [p for p in paths
                if p in self._anchored_dofs and p in self._paths
                and p not in self._rebased
                and self.entries[self._paths[p]].tie is not None]
        if not hits:
            return []
        for path in hits:
            dof = self.entries[self._paths[path]]
            dof.value = self._implied(dof.tie, path)
            # a row symmetry took over is skipped there; _apply_ties says so
            self._shift_anchor(path, dof.value)
        self._rebased.update(hits)
        self._rebuild()
        return hits

    @property
    def anchored_dof_paths(self) -> frozenset[str]:
        """The displacement DOFs, whose values are relative to where a fit began.

        A coordinate DOF reads the displacement from the coordinate this table
        was built on, so a fit reports how far it moved the atom, and two fits
        of one pattern started from different coordinates report different
        values for the same answer.  A reader comparing that value *across*
        fits is comparing their starting points, and should compare the
        coordinate rows, which are absolute and carry the same esd.  Read off
        :attr:`_anchored_dofs`, the data built where the anchor is, never off
        the path's name: the ADP and Stephens DOFs spell theirs the same way
        and are absolute.
        """
        return frozenset(self._anchored_dofs)

    @property
    def anchored_rotation_paths(self) -> frozenset[str]:
        """Every rigid body's rotation DOFs, the anchored-rotation kind (WP-1805).

        Zero at every build and every commit, which composes them into the
        body's stored orientation, so the value a fit reports is the step its
        last stage took and never an orientation; a reader comparing it across
        fits compares nothing.  The quaternion record and the body atoms' rows
        are what carry the answer.  A torsion's twist is the same kind about
        one axis (WP-1808), its record the torsion's ``angle``.  Read off
        each body's block and :attr:`_anchored_torsions`.
        """
        return frozenset((*(p for bbase, _, block in self._bodies
                            for p in block.rotation_paths(bbase)),
                          *(p for paths in self._anchored_torsions.values()
                            for p in paths)))

    def turns_since(self, start: ParameterTable) -> dict[str, float]:
        """How far each body turned between ``start``'s record and this table's.

        One number per :attr:`anchored_rotation_paths` row, in that row's unit:
        a rotation DOF's component of Log(R·R_startᵀ) (rad) on this table's
        increment axes, or a torsion's angle difference taken into
        (−180, 180] (degrees).  Every commit zeroes those rows, so a fit from
        ``start``'s answer has to be read off the anchors: by value both fits
        read 0 whatever the body did (WP-2418).  A linear body's is the turn of
        its axis alone, since a turn about that axis moves no atom and the two
        records may differ by one.  A body only one of the two tables has gets
        no row.
        """
        from ..crystallography import rotation
        from .bodies import wrap_degrees

        blocks = {bbase: block for bbase, _, block in self._bodies}
        out: dict[str, float] = {}
        for bbase, _, was in start._bodies:
            now = blocks.get(bbase)
            if now is None:
                continue
            if now.n_rot and now.body_axes.shape[1] == was.body_axes.shape[1] == 2:
                a, b = (k.r0 @ np.cross(k.body_axes[:, 0], k.body_axes[:, 1])
                        for k in (was, now))
                omega = _axis_turn(a, b, now.axes[:, 0])
            else:
                omega = np.asarray(rotation.vector_from_matrix(now.r0 @ was.r0.T))
            out.update(zip(now.rotation_paths(bbase),
                           (float(v) for v in now.axes.T @ omega), strict=True))
            out.update((q, wrap_degrees(b - a)) for q, a, b in zip(
                start._anchored_torsions[bbase], was.phi0, now.phi0))
        return out

    @property
    def dihedral_paths(self) -> frozenset[str]:
        """Every Z-matrix dihedral (degrees, WP-1814): compared across fits
        modulo 360°, the sibling of :attr:`angle_dof_paths`' 2π."""
        return frozenset(q for paths in self._zmatrix_paths.values() for q in paths
                         if q.endswith(".dihedral"))

    @property
    def angle_dof_paths(self) -> frozenset[str]:
        """The moment DOFs that are angles, compared across fits modulo a turn.

        Every ``…moment.dof<k>`` past the modulus of a block with two or three
        DOFs (:data:`~rietx.crystallography.magnetic.moments.DOF_NAMES`).  A
        commit leaves them in the principal chart
        (:meth:`_canonicalise_moment_dofs`), and that chart still has a cut:
        a moment along −a is φ = π − ε in one fit and −π + ε in the next, the
        same direction 2π apart in value (#604).  A reader comparing them
        across fits takes the difference into (−π, π] first; for the polar
        angle, which the chart keeps in [0, π], that changes nothing.  Read off
        the frames, the data built where the block is, never off the path's
        name.
        """
        return frozenset(f"{base}.moment.dof{k}"
                         for base, frame in self._moment_frames.items()
                         for k in range(1, len(frame)))

    def displace_anchored_dofs(self, coordinates: Mapping[str, float],
                               named: Callable[[str], bool],
                               orientations: Mapping[str, Iterable[float]] | None = None,
                               torsions: Mapping[str, Iterable[float]] | None = None
                               ) -> list[str]:
        """Set displacement DOFs so their coordinates reach ``coordinates``.

        The inverse of what a build does.  A build anchors each coordinate row
        at the stored value and rederives its DOF to zero, so the DOF of a
        table built from a *fitted* model reads zero however far the fit moved
        the atom: the displacement lives in the anchor, and copying the DOF
        from one table to another copies nothing.  A series did exactly that,
        and restarted every pattern's refined coordinates from the initial
        model while ``carry=["*"]`` said they crossed (WP-1333).  So the
        displacement is recovered from the coordinates themselves: the DOF
        values θ solving ``anchor + B·θ = target`` over a site's rows.

        **A site moves as a site.**  A DOF moves when ``named`` admits its own
        path or any coordinate row it reaches, and then every row it reaches
        follows, since a row is a tie and ``named`` is a caller's policy, not
        the site's.  θ is solved over all of a site's rows present in
        ``coordinates``, so a target that is not on the site is *projected*
        onto the site's own directions: nothing here can move an atom off the
        special position this table's model puts it on.  A DOF already tied
        by the caller follows its source and is left alone, as is a row
        symmetry has taken over.

        Sites are grouped by the rows their DOFs share, read off
        :attr:`_anchored_dofs` rather than off the path names, for the reason
        that attribute gives.  Returns the DOF paths set.

        **A rigid body moves as a body** (WP-1805).  Its origin is a site like
        any other, δo = o_target − o₀ through the rule above, exact for a
        translation.  Its rotation is not: the subtraction rule is wrong by
        O(δω²), 0.0147° at 3° (WP-1803's record), so the increment is set from
        the record instead, δω = Log(R_target·R₀ᵀ), with R_target the unit
        quaternion ``orientations`` gives for the body's base path
        (``phases.i.rigid_bodies.b``).  A linear body's two DOFs take the
        smallest turn carrying its axis R₀·u onto R_target·u, which lies in
        their plane exactly (a spin about the axis moves no atom).  The body
        moves when ``named`` admits one of its rotation DOFs or one of its
        atoms' rows; a rotation DOF the caller tied is left alone.  A body's
        torsions (WP-1808) follow the same rule from their record:
        ``torsions`` gives the target angles per body base path, and each
        twist is set to the target less its anchor, taken into (−180, 180] —
        exact, since turns about one axis add.
        """
        groups: list[tuple[list[str], set[str]]] = []
        for dof, rows in self._anchored_dofs.items():
            if dof not in self._paths:
                continue
            reach = {p for p, _ in rows}
            dofs = [dof]
            for group in [g for g in groups if g[1] & reach]:
                groups.remove(group)
                dofs = group[0] + dofs
                reach |= group[1]
            groups.append((dofs, reach))
        moved: list[str] = []
        for dofs, reach in groups:
            chosen = [d for d in dofs
                      if self.entries[self._paths[d]].tie is None
                      and (named(d) or any(named(p) for p, _ in self._anchored_dofs[d]))]
            rows = sorted(p for p in reach
                          if p in coordinates and self.entries[self._paths[p]].tie is not None)
            if not chosen or not rows:
                continue
            row_of = {p: i for i, p in enumerate(rows)}
            basis = np.zeros((len(rows), len(dofs)), dtype=np.float64)
            for k, d in enumerate(dofs):
                for p, coeff in self._anchored_dofs[d]:
                    if p in row_of:
                        basis[row_of[p], k] = coeff
            gap = np.array([coordinates[p] - self.entries[self._paths[p]].tie.const
                            for p in rows], dtype=np.float64)
            # a DOF of the group that is not chosen stays where it is, so its
            # contribution is taken out of the gap and θ is solved over the
            # chosen columns alone — solving jointly and then writing only the
            # chosen half would leave the rows short of their targets
            cols = [k for k, d in enumerate(dofs) if d in chosen]
            held = [k for k, d in enumerate(dofs) if d not in chosen]
            if held:
                gap -= basis[:, held] @ np.array(
                    [self.entries[self._paths[dofs[k]]].value for k in held],
                    dtype=np.float64)
            theta, *_ = lapack.lstsq(basis[:, cols], gap, rcond=None)
            for k, value in zip(cols, theta):
                self.entries[self._paths[dofs[k]]].value = float(value)
                moved.append(dofs[k])
        for d in moved:
            for p, _ in self._anchored_dofs[d]:
                e = self.entries[self._paths[p]]
                if e.tie is not None:
                    e.value = self._implied(e.tie, p)
        moved += self._displace_body_rotations(orientations or {}, named)
        moved += self._displace_body_torsions(torsions or {}, named)
        if moved:
            self._rebuild()
        return moved

    def turn_bodies_onto(self, coordinates: Mapping[str, float],
                         named: Callable[[str], bool]) -> list[str]:
        """Turn each body, and its torsions, so its atoms reach ``coordinates``.

        For a reader that has a fit's answer as rows and no structure.  A
        body's rotation and twist rows read zero after every commit, so they
        say nothing of where it points, and its atoms' rows do
        (:meth:`RigidBodyBlock.pose_at <rietx.params.bodies.RigidBodyBlock.pose_at>`).
        The pose is read under ``coordinates``' own cell, origin and Z-matrix,
        each input it lacks taken from this table, then set as
        :meth:`displace_anchored_dofs` sets a series' (its docstring).  A body
        is left alone where ``named`` admits none of its rotation or twist
        rows, and where ``coordinates`` holds none of its atoms.

        Raises where the body cannot stand where the rows put it, to
        :data:`~rietx.schemas.structure.RIGID_BODY_DRIFT_TOL` (Å): it is not
        the body those rows were fitted with.  Returns the DOF paths set.
        """
        from ..schemas.structure import RIGID_BODY_DRIFT_TOL

        orientations: dict[str, np.ndarray] = {}
        torsions: dict[str, np.ndarray] = {}

        def read(paths) -> np.ndarray:
            return np.array([coordinates.get(p, self.entries[self._paths[p]].value)
                             for p in paths], dtype=np.float64)

        for bbase, name, block in self._bodies:
            own = (*block.rotation_paths(bbase), *self._anchored_torsions[bbase])
            if not any(map(named, own)) or not any(q in coordinates for q in block.outputs):
                continue
            q, angles, worst = block.pose_at(read(block.inputs),
                                             read(block.outputs).reshape(-1, 3))
            if worst > RIGID_BODY_DRIFT_TOL:
                # a row held in the last fit is in no result, whatever an
                # earlier one made of it, and is read from this table
                absent = [p for p in block.inputs if p not in coordinates and p not in own
                          and not (e := self.entries[self._paths[p]]).locked
                          and (e.tie is None or e.tie.terms)]
                raise ValueError(
                    f"rigid body {name!r} cannot stand where these rows put its atoms: "
                    f"the nearest pose leaves one {worst:.3g} Å away, so they were "
                    "fitted with another template or other torsions" + (
                        "" if not absent else
                        f", or with other values of {', '.join(absent)}, which these rows "
                        "do not hold (set those to the fit's own first)"))
            orientations[bbase], torsions[bbase] = q, angles
        moved = self._displace_body_rotations(orientations, named)
        moved += self._displace_body_torsions(torsions, named)
        if moved:
            self._rebuild()
        return moved

    def _displace_body_rotations(self, orientations: Mapping[str, Iterable[float]],
                                 named: Callable[[str], bool]) -> list[str]:
        """The rotation half of :meth:`displace_anchored_dofs` (its docstring)."""
        from ..crystallography import rotation
        from ..crystallography.symmetry import SITE_TOL

        moved: list[str] = []
        for bbase, name, block in self._bodies:
            target = orientations.get(bbase)
            paths = block.rotation_paths(bbase)
            if target is None or not (any(named(p) for p in paths)
                                      or any(named(q) for q in block.outputs)):
                continue
            r_t = np.asarray(rotation.matrix_from_quaternion(
                np.asarray(tuple(target), dtype=np.float64)), dtype=np.float64)
            if block.site_axes is not None:
                # a site body turns only about W (WP-1807): a target off it
                # would leave the site, and θ cannot reach it anyway
                omega = np.asarray(rotation.vector_from_matrix(r_t @ block.r0.T),
                                   dtype=np.float64)
                w = block.site_axes
                off = float(np.linalg.norm(omega - w @ (w.T @ omega)))
                if off > SITE_TOL:
                    allowed = ("no turn at all" if not w.shape[1] else
                               "turns about "
                               f"{tuple(round(float(v), 6) for v in w[:, 0])} only")
                    raise ValueError(
                        f"RIGID_BODY_NOT_INVARIANT: the target orientation of rigid "
                        f"body {name!r} turns it {math.degrees(off):.3g}° about a "
                        "direction its origin's site symmetry does not allow, which "
                        f"would take it off its site; on this site it {allowed} "
                        "(Cartesian)")
                if not paths:
                    continue
            elif block.n_rot == 3:
                omega = np.asarray(rotation.vector_from_matrix(r_t @ block.r0.T),
                                   dtype=np.float64)
            else:
                u = np.cross(block.body_axes[:, 0], block.body_axes[:, 1])
                omega = _axis_turn(block.r0 @ u, r_t @ u, block.axes[:, 0])
            theta, *_ = lapack.lstsq(block.axes, omega, rcond=None)
            for path, value in zip(paths, theta, strict=True):
                e = self.entries[self._paths[path]]
                if e.tie is None:
                    e.value = float(value)
                    moved.append(path)
        return moved

    def _displace_body_torsions(self, torsions: Mapping[str, Iterable[float]],
                                named: Callable[[str], bool]) -> list[str]:
        """The torsion half of :meth:`displace_anchored_dofs` (its docstring)."""
        from .bodies import wrap_degrees

        moved: list[str] = []
        for bbase, _, block in self._bodies:
            target = torsions.get(bbase)
            paths = self._anchored_torsions[bbase]
            if target is None or not paths or not (
                    any(named(p) for p in paths)
                    or any(named(q) for q in block.outputs)):
                continue
            for path, want, phi0 in zip(paths, tuple(target), block.phi0, strict=True):
                e = self.entries[self._paths[path]]
                if e.tie is None:
                    e.value = wrap_degrees(float(want) - float(phi0))
                    moved.append(path)
        return moved

    def reanchor_dofs(self, paths: Iterable[str],
                      absorbed: Mapping[str, float]) -> list[str]:
        """Re-anchor tied DOFs whose coordinates absorbed the tie elsewhere.

        :meth:`rebase_anchored_dofs` takes a tie's contribution at its sources'
        *current* values out of the anchor, which is right while the stored
        coordinate was written by this table's own sources.  A coordinate
        carried in from another model was written by *that* model's: a
        series' previous pattern, whose variable held its fitted value, while
        this pattern's ``constrain`` hook re-declares the variable at its
        start.  The anchor is then short by ``B·(f(absorbed) − f(now))``, and
        warming the variable adds that displacement a second time, once per
        pattern (WP-1333, the chain form of WP-1432).

        ``absorbed`` maps source paths to the values they held when the
        coordinate was written; a source it does not name is taken to have
        held its current value, so contributes nothing.  The tie is read as
        declared *here*: a caller whose sources were tied differently when the
        coordinate was written has no correct answer to ask this for.  So is
        its flattening: a source that is another atom's coordinate row
        flattens onto *this* table's anchor for it, so a DOF tied to a
        coordinate whose own carry differed is not corrected for the
        difference.

        Guarded once per path per table, like :attr:`_rebased` and for its
        reason: the correction subtracts from a stored constant, so a repeat
        walks the coordinate back.  Only a move is remembered, so a call that
        found nothing to correct does not stand in the way of one that does.
        Returns the paths whose anchor moved.
        """
        moved: list[str] = []
        for path in paths:
            if (path not in self._anchored_dofs or path not in self._paths
                    or path in self._reanchored):
                continue
            dof = self.entries[self._paths[path]]
            if dof.tie is None:
                continue
            terms, const = self._flatten(dof.tie, (path,))
            then = const + sum(
                c * absorbed.get(self.entries[j].path, self.entries[j].value)
                for j, c in terms)
            shift = then - self._implied(dof.tie, path)
            if shift == 0.0:
                continue
            self._reanchored.add(path)
            self._shift_anchor(path, shift)
            moved.append(path)
        if moved:
            self._rebuild()
        return moved

    def _shift_anchor(self, dof: str, shift: float) -> None:
        """Move the anchor of every coordinate row ``dof`` reaches by ``−B·shift``.

        The one subtraction :meth:`rebase_anchored_dofs` and
        :meth:`reanchor_dofs` both make; each caller owns its own guard, since
        the subtraction is not idempotent.  A row symmetry has taken over (no
        tie) is left alone.
        """
        for coord, coeff in self._anchored_dofs[dof]:
            e = self.entries[self._paths[coord]]
            if e.tie is None:   # symmetry took the row over
                continue
            e.tie = replace(e.tie, const=e.tie.const - coeff * shift)
            e.value = self._implied(e.tie, coord)

    def _implied(self, tie: AffineTie, path: str) -> float:
        """The value a tie implies right now, chains flattened onto free rows."""
        terms, const = self._flatten(tie, (path,))
        parts = [c * self.entries[j].value for j, c in terms]
        e = self.entries[self._paths[path]]
        return landed(const + sum(parts), e.lo, e.hi,
                      abs(const) + sum(map(abs, parts)))

    def _keeps_its_bounds(self, path: str) -> bool:
        """Whether the tied row ``path`` is inside its bounds at the values the
        table holds, a rounding past one counting as on it (:func:`landed`)."""
        e = self.entries[self._paths[path]]
        return e.lo <= self._implied(e.tie, path) <= e.hi

    def linear_row(self, path: str, moving: Collection[int]
                   ) -> tuple[dict[int, float], float] | None:
        """``path`` as Σ c·entry + const over the entries ``moving``, the
        others at the values the table holds, or ``None`` where it is not
        linear in them.

        A tie always is.  A formula is where its text says so
        (:func:`~rietx.params.expression.affine_in`), and then the row is
        exact wherever the solver goes, so the default driver can hold the
        formula's own limits as it holds a tie's (WP-2156).
        """
        i = self._paths[path]
        e = self.entries[i]
        block = next((b for b in self.derived if path in b.outputs), None)
        if e.tie is None and block is None:
            return ({i: 1.0}, 0.0) if i in moving else ({}, e.value)
        out: dict[int, float] = {}
        if e.tie is not None:
            const, parts = e.tie.const, e.tie.terms
        else:
            x = np.array([self.entries[self._paths[q]].value for q in block.inputs])
            k = block.outputs.index(path)
            const = float(block.evaluate(x)[k])
            slopes = block.jacobian(x)[k]
            parts, live = [], set()
            for q, slope, at in zip(block.inputs, slopes, x, strict=True):
                row = self.linear_row(q, moving)
                if row is None:
                    return None
                if row[0]:
                    live.add(q)
                    parts.append((q, float(slope)))
                    const -= float(slope) * float(at)
            if not (block.affine_in(live) and math.isfinite(const)):
                return None
        for q, coeff in parts:
            row = self.linear_row(q, moving)
            if row is None:
                return None
            const += coeff * row[1]
            for j, c in row[0].items():
                out[j] = out.get(j, 0.0) + coeff * c
        return out, const

    def past_limits(self) -> list[Entry]:
        """The rows a caller's tie or formula puts outside their own limits,
        and the rows that follow one of those alone.

        The solver's box holds a free row and the window of a one-source tie,
        and the default driver holds every limit that is linear in the free
        columns (:func:`~rietx.optimize.least_squares.tied_bound_inequalities`).
        What is left is a formula that is not linear, a tie to several sources
        under ``solver="trf"``, and a row that started outside.  A row the
        package itself places is none of these (:meth:`crossed_limits`).
        """
        out = [e for e in self.entries if e.value < e.lo or e.value > e.hi]
        if not out:
            return out
        alone = self._follow_alone()
        return [e for e in out if self._head(e.path, alone)[0] in self._declared()]

    def crossed_limits(self) -> list[Entry]:
        """The rows the package places that a solve took outside their limits.

        A rigid body places its atoms, a parent cell its child's cell, the
        distortion modes the coordinates they move, the moment's directions
        its components, and several site directions one coordinate or U^ij.
        The model states what places such a row, so it cannot hold the limit
        beside it as it does for a caller's tie (:meth:`past_limits`): an atom
        moved off its body is a model the next table refuses.  So
        :meth:`apply_to_models` writes the answer and opens the side of the
        limit it crossed.  Empty until a solve has answered: an edit that
        moves such a row past its limit is refused.
        """
        return self._placed_past() if self.holds_answer else []

    def _placed_past(self) -> list[Entry]:
        """The rows the package places that are outside their limits."""
        out = [e for e in self.entries
               if (e.value < e.lo or e.value > e.hi) and math.isfinite(e.value)]
        if not out:
            return out
        alone, declared = self._follow_alone(), self._declared()
        return [e for e in out
                if (head := self._head(e.path, alone)[0]) not in declared
                and self._is_placed(head)]

    def _is_placed(self, path: str) -> bool:
        """Whether several parameters give ``path``, and no one free row."""
        tie = self.entries[self._paths[path]].tie
        base, _, name = path.rpartition(".moment.")
        return (len(tie.terms) > 1 if tie is not None
                else path in self.derived_paths()
                or (base in self._moment_frames and name in MOMENT_COMPONENTS))

    def reopen_limits(self, limits: Mapping[str, tuple[float, float]]) -> None:
        """Give rows an earlier answer opened their ``limits`` back.

        The models hold an answer past them (a series' warm start), so the
        table reads as that answer's: a fit that ends past one says so, and
        one that ends inside writes the limit back.  A row whose own limits
        are no longer as :meth:`apply_to_models` left them (a hook set one, a
        restore brought one back) keeps what it has.
        """
        for path, (lo, hi) in limits.items():
            if path not in self._paths:
                continue
            e = self.entries[self._paths[path]]
            if e.lo in (lo, -math.inf) and e.hi in (hi, math.inf):
                e.lo, e.hi = lo, hi
                self._opened.add(path)
                self.holds_answer = True

    def opened_limits(self) -> dict[str, tuple[float, float]]:
        """``{path: (min, max)}`` of the rows whose limit the models lost."""
        return {p: (e.lo, e.hi) for p in sorted(self._opened)
                for e in (self.entries[self._paths[p]],)}

    def what_places(self, path: str) -> tuple[str, str]:
        """What places ``path``, and the parameters a limit belongs on instead."""
        path = self._head(path, self._follow_alone())[0]
        phase = ".".join(path.split(".")[:2])
        for base, name, block in self._bodies:
            if path in block.outputs:
                return f"rigid body {name!r}", f"{base}.origin.x, y and z"
        if path in self.derived_paths():
            return "its parent's cell", (f"{phase}.parent_cell.cell and "
                                         f"{phase}.parent_cell.strain")
        tie = self.entries[self._paths[path]].tie
        if tie is not None and any(".distortion_modes." in q for q, _ in tie.terms):
            return ("the distortion modes",
                    f"{phase}.distortion_modes.modes.*.amplitude")
        if ".moment." in path:
            return "the moment's size and direction", ""
        return "its site's directions", ""

    def _declared(self) -> set[str]:
        """The rows a caller's tie or formula sets."""
        return self._caller_tied | {
            t for b in self.derived if (t := getattr(b, "target", None)) is not None}

    def _follow_alone(self) -> dict[str, tuple[str, float, float]]:
        """row → (the one computed row it follows, coefficient, constant)."""
        derived = self.derived_paths()
        alone = {p: (b.target, c, k) for b in self.derived
                 for p, c, k in getattr(b, "followers", ())}
        for e in self.entries:
            if e.tie is not None and len(e.tie.terms) == 1:
                (source, coeff), = e.tie.terms
                if (coeff != 0.0 and (source in derived or
                                      self.entries[self._paths[source]].tie is not None)):
                    alone[e.path] = (source, coeff, e.tie.const)
        return alone

    @staticmethod
    def _head(path: str, alone: dict) -> tuple[str, float, float]:
        """The row at the top of ``path``'s chain, and ``path`` = c·head + k."""
        c, k = 1.0, 0.0
        while path in alone:
            path, c1, k1 = alone[path]
            c, k = c * c1, c * k1 + k
        return path, c, k

    def model_values(self) -> dict[str, float]:
        """Every row's value as a model can hold it: the table's own, but a
        row a caller's tie or formula put past a limit (:meth:`past_limits`)
        at that limit.

        What follows it moves with it.  A cubic ``b`` follows ``a``, and a
        cell whose ``a`` stopped at a limit ``b`` passed is one the space group
        refuses.  So the clamp is made on the row the others follow alone,
        inside the limits of all of them, and any other row that reads one of
        them is computed again from what the model holds.
        """
        values = {e.path: e.value for e in self.entries}
        past = self.past_limits()
        if not past:
            return values
        alone = self._follow_alone()
        at = [(e, *self._head(e.path, alone)) for e in self.entries]
        done: set[str] = set()
        for top in {self._head(e.path, alone)[0] for e in past}:
            rows = [(e, c, k) for e, head, c, k in at if head == top]
            ends = [sorted(((e.lo - k) / c, (e.hi - k) / c)) for e, c, k in rows]
            value = min(max(values[top], max(lo for lo, _ in ends)),
                        min(hi for _, hi in ends))
            for e, c, k in rows:
                values[e.path] = min(max(c * value + k, e.lo), e.hi)
                done.add(e.path)

        blocks = {p: (b, k) for b in self.derived for k, p in enumerate(b.outputs)}
        seen: set[str] = set()

        def follow(path: str) -> None:
            if path in done or path in seen:
                return
            seen.add(path)
            e = self.entries[self._paths[path]]
            sources = ([p for p, _ in e.tie.terms] if e.tie is not None
                       else blocks[path][0].inputs if path in blocks else ())
            for p in sources:
                follow(p)
            if all(values[p] == self.entries[self._paths[p]].value for p in sources):
                return
            if e.tie is not None:
                values[path] = self._landed(e, e.tie.const + sum(
                    c * values[p] for p, c in e.tie.terms), values)
            else:
                block, k = blocks[path]
                values[path] = float(block.evaluate(
                    np.array([values[p] for p in sources]))[k])

        for e in self.entries:
            follow(e.path)
        return values

    def refuse_past_limits(self, before: Mapping[str, float]) -> None:
        """Refuse an edit that leaves a computed row it moved outside its limits.

        ``before`` holds each row's value before the edit.  A row an earlier
        fit left past a limit, which this edit did not move, is no reason to
        refuse it (WP-2156).
        """
        for e in [*self.past_limits(), *self._placed_past()]:
            if e.value != before[e.path]:
                raise ValueError(self._breaks_its_bounds(e))

    def follows_text(self, path: str) -> str:
        """What a computed row is written from, as its caller wrote it: the
        tie or the formula, and ``""`` for any other row."""
        tie = self.entries[self._paths[path]].tie
        if tie is not None:
            return _tie_text(tie)
        return next((b.follows_text(path) for b in self.derived
                     if path in b.outputs), "")

    def _breaks_its_bounds(self, e: Entry) -> str:
        follows = self.follows_text(e.path)
        tie = f"; it follows {follows}" if follows else ""
        return (f"writing {e.path}={e.value:g} back to the model breaks "
                f"its own bounds [{e.lo:g}, {e.hi:g}]{tie}")

    def no_room(self, path: str) -> str:
        """Why the free row ``path``, whose solver bounds meet, cannot move.

        Its own limits, then each tied row that follows it and has a limit,
        with the rows beside it in that tie: the usual way in is to free one
        species of a full site and leave the one it trades with fixed.
        """
        i = self._paths[path]
        e = self.entries[i]
        said, beside = [f"it is at {e.value:g}, with bounds [{e.lo:g}, {e.hi:g}]"], {}
        for t in self.entries:
            if t.tie is None or not (math.isfinite(t.lo) or math.isfinite(t.hi)):
                continue
            terms = [j for j, c in self._flatten(t.tie, (t.path,))[0] if c]
            if i in terms:
                said.append(f"{t.path} follows {_tie_text(t.tie)} and is at "
                            f"{t.value:g}, with bounds [{t.lo:g}, {t.hi:g}]")
                beside.update((self.entries[j].path, None) for j in terms
                              if j != i and not self.entries[j].vary
                              and not self.entries[j].locked)
        free = "Widen"
        if beside:
            # fixed by the caller, the plan or one of the stage's own holds
            said.append(f"{', '.join(beside)} is fixed in this stage")
            free = f"Free {', '.join(beside)} too, widen"
        return f"{'; '.join(said)}. {free} one of these bounds, or fix {path}"

    def _landed(self, e: Entry, value: float, values: Mapping[str, float]) -> float:
        """``value``, which the decoded ``values`` give ``e``, on the bound it
        crossed by rounding alone (:func:`landed`).  A row with no tie is the
        solver's own number, which its box holds, and comes back as it is."""
        if e.tie is None or e.lo <= value <= e.hi:
            return value
        terms, const = self._flatten(e.tie, (e.path,))
        return landed(value, e.lo, e.hi, abs(const) + sum(
            abs(c * values[self.entries[j].path]) for j, c in terms))

    # -- vary control (used by the staged strategy) --------------------
    def set_vary(self, path_globs: list[str], vary: bool) -> list[str]:
        """Glob-match entry paths (fnmatch semantics on dot paths); returns hits.

        Tied and locked entries never match: symmetry-fixed cell angles and
        the line-0 emission weight cannot be freed even by a broad glob such
        as ``phases.*.cell.*``.

        Nor does a **held** entry, the caller's own declaration that this
        parameter does not move (WP-1435).  It is skipped here rather than
        checked by each caller because a stage's ``turn_on`` arrives through
        this method, and a hold that only ``Refinement.set_vary`` honoured
        would be silently overridden by every plan.  Whether a caller is told
        about the skip is that caller's question: a plan records it on
        ``StageResult.blocked_by_hold``, and ``Refinement.set_vary`` refuses a
        literal path outright.
        """
        # A wavelength is freeable only while a held cell pins the scale
        # (:meth:`wavelength_pin`, WP-2148), and that is a *dynamic* fact, so
        # it cannot be an ``Entry.locked`` flag.  Skipping it
        # by glob rather than raising is the same treatment a symmetry-fixed
        # cell angle gets, and for the reason this method's docstring gives: a
        # staged plan frees by glob, and turning a broad plan into an error
        # would be worse than declining one row of it.  A *declared*
        # ``vary=True`` is a claim rather than a broad sweep, and is refused
        # loudly instead — at the solve, by
        # :meth:`check_wavelength_against_cell`.  A plan learns what was
        # declined from :meth:`would_free`, which does not replay the skip.
        self.refuse_numbered(path_globs)
        lam_paths = self._wavelength_paths()
        globs = _split_globs(path_globs)
        if self._origin_held:
            # a row the origin fix holds is not freed, but what the glob asked
            # is kept, for the moment the fix moves off it (``_fix_origin``)
            for path in self._origin_held:
                e = self.entries[self._paths[path]]
                if (e.tie is None and not e.locked
                        and _matches(path, globs)):
                    self._origin_wanted[path] = vary
        hits = []
        asked_lam: list[Entry] = []
        for e in self._reachable_rows(globs):
            if self._glob_reaches(e, globs, vary):
                # Asked after every other row of the call is applied, never
                # in entry order.  Asked once before the loop, the contract was
                # order-dependent: two calls freeing the cell then λ skipped λ,
                # while ONE call carrying both globs froze the skip set before
                # the cell was free and so freed both.  Asked per row, a
                # ``vars.X`` driving a cell sat after λ in ``entries`` and was
                # not yet free when λ was tested (review of WP-2148).  A
                # contract that reads differently depending on how a caller
                # batched its globs is not one.
                if (vary and e.path in lam_paths
                        and not getattr(self, "_joint", False)):
                    asked_lam.append(e)
                    continue
                if vary and self._box_glob_skip(e, path_globs):
                    continue
                e.vary = vary
                hits.append(e.path)
        if asked_lam and self.wavelength_pin() is not None:
            for e in asked_lam:
                e.vary = True
                hits.append(e.path)
            order = self._paths
            hits.sort(key=order.__getitem__)
        self._rebuild()
        if vary and self._distortion:
            self._refuse_unseeded_distortion()
        return hits

    def refuse_numbered(self, path_globs: Iterable[str], *, past_end: bool = False) -> None:
        """Refuse a path or glob that names an atom by its place (WP-2140).

        A verb and a plan ask before any work.  Asked again here, since every
        plan frees through this table and a place would match nothing without a
        word.  A place past the end is a path the model lacks, for a plan's
        ``STAGE_PATH_UNKNOWN`` to report.
        """
        _atom_paths.refuse_numbered(
            path_globs, [p[2] for p in self.numbered_from.phases], past_end=past_end)

    @staticmethod
    def _glob_reaches(e: Entry, globs: _Globs, vary: bool) -> bool:
        """``set_vary``'s matching rule for one row, and nothing else.

        Tied and locked rows never match, and a held one never matches a
        *freeing* call.  One predicate, so :meth:`would_free` cannot drift
        from what ``set_vary`` does (WP-1343: a restated copy at a call site
        left the hold out).  ``globs`` is :func:`_split_globs`' answer, made
        once a call: a literal is a set lookup, never an ``fnmatch`` per row
        (WP-2355).
        """
        return (_matches(e.path, globs)
                and e.tie is None and not e.locked
                and not (vary and e.held))

    def _reachable_rows(self, globs: _Globs) -> list[Entry]:
        """The rows a call can match, in entry order.

        Every row when a pattern is among the globs.  When all are literals,
        only the rows they name, found through ``_paths`` (WP-2355): a restore
        of p free paths then costs p lookups rather than p × E matches.  Entry
        order either way, which the cell-before-λ skip in :meth:`set_vary`
        rests on.  Only a narrowing: :meth:`_glob_reaches` still decides.
        """
        literal, patterns = globs
        if patterns or len(self._paths) != len(self.entries):
            # a pattern sweeps every row, and so does an index the entries
            # have outgrown, which a lookup could not trust
            return self.entries
        found = []
        for g in literal:
            i = self._paths.get(g)
            if i is None:
                continue
            if self.entries[i].path != g:
                return self.entries
            found.append(i)
        return [self.entries[i] for i in sorted(found)]

    def _lift_holds(self, paths: set[str]) -> list[Entry]:
        """Clear the hold on each held entry at ``paths``, returning them.

        For a measurement that frees a held row and fixes it again before it
        returns: the support test's (WP-2320) and the exchange scan's;
        :meth:`_restore_holds` puts each hold back.  Nothing is rebuilt, since
        only ``set_vary`` reads the flag.
        """
        lifted = [e for e in self.entries if e.path in paths and e.held]
        for e in lifted:
            e.held = False
        return lifted

    @staticmethod
    def _restore_holds(lifted: list[Entry]) -> None:
        """Put back the holds :meth:`_lift_holds` cleared."""
        for e in lifted:
            e.held = True

    def would_free(self, path_globs: list[str]) -> list[str]:
        """The paths ``set_vary(path_globs, True)`` would match — a dry run.

        Entry order, and the table is not touched.  The one thing it does not
        replay is ``set_vary``'s wavelength skip, which asks
        :meth:`wavelength_pin` once, after every other row of the call is
        applied, so it depends on the free set the call leaves rather than on
        any order (WP-2148); ``_run_stage``'s fence replays it on the set the
        stage leaves free, after its ``turn_off``.  A caller asking about any
        other family gets exactly ``set_vary``'s answer (WP-1343, for a plan
        check that runs before the stage does).
        """
        self.refuse_numbered(path_globs)
        globs = _split_globs(path_globs)
        return [e.path for e in self._reachable_rows(globs)
                if self._glob_reaches(e, globs, True)
                and not self._box_glob_skip(e, path_globs)]

    _BOX_PATHS = ("instrument.profile.box_a", "instrument.profile.box_b")

    def _box_glob_skip(self, e: Entry, path_globs: list[str]) -> bool:
        """A box coefficient a *wildcard* glob reaches while both sit at 0.

        Every box column is exactly zero at box_a = box_b = 0 (a centred box
        is even in its width), so freeing one there is refused at the stage's
        compile (``forward._box_switch``).  A broad glob such as
        ``instrument.profile.*`` declines the row instead, the wavelength
        skip's treatment above, so a plan that frees the profile does not die
        at the stage that reaches a box declared at zero (WP-2324).  A literal
        path is a claim and still reaches the refusal.  Read from the entries,
        not the schema, so a value set since the build is seen.
        """
        if e.path not in self._BOX_PATHS:
            return False
        import fnmatch

        if any(g == e.path for g in path_globs):
            return False
        if not any(fnmatch.fnmatchcase(e.path, g) for g in path_globs):
            return False
        return all(x.value == 0.0 for x in self.entries if x.path in self._BOX_PATHS)

    def unknown_paths(self, path_globs: list[str]) -> list[str]:
        """The paths among ``path_globs`` that name no entry (WP-1414).

        The half of a ``set_vary`` call its return cannot carry.  ``hits``
        answers "what did this free", and an empty list is the same answer for
        a pattern that legitimately matched nothing, for a row declined as
        locked, tied or held, and for a path that does not exist.  Only the
        last is the caller's mistake, and only a literal, a retired spelling
        or a picked phase or atom can be seen to make it (:func:`unknown_paths_among`), so this reports
        exactly those: a declined row *was* found, and
        ``ParameterRow.held_because`` says why.

        A question about the table's paths and nothing else, so it is asked
        separately rather than folded into ``set_vary``'s return, which a
        dozen callers read as a list of freed paths.  Order kept, repeats
        dropped.
        """
        return unknown_paths_among(path_globs, {e.path for e in self.entries})

    def _wavelength_paths(self) -> frozenset[str]:
        return frozenset(e.path for e in self.entries
                         if e.path.startswith("instrument.source.lines.")
                         and e.path.endswith(".wavelength"))

    def seed_floored(self, paths: list[str], value: float) -> list[str]:
        """Lift each free row sitting on a floor at or above 0 to ``value``.

        ``Stage.seed``'s writer, and ``Refinement.suggest``'s probe.  A row
        qualifies by its **bounds**, never by a transform word: it is free,
        its lower bound is at least 0, its value is on that bound, and the
        seed is above it.  Only a row on its floor is touched (issue #499), so
        a start a caller chose is never overwritten: Pitschke ``tau`` at its
        0.05 default stays there under the roughness stage's 0.3.  Some
        corrections are the identity at their floor, and a plan says where
        their solve starts: Suortti surface roughness at b = 0 leaves every
        intensity unchanged, and b → ∞ does too, so the roughness stage
        starts b at 0.3, near the band where the data can see it
        (``strategy.staged._ROUGHNESS_STAGE``).  A row that can go negative
        (an offset, a Stephens DOF, a background coefficient) is left alone,
        since its zero is not a floor.  So is a row whose upper bound lies
        under the seed: written there, the value would leave its own box, and
        the model write-back refuses it.  Returns the paths seeded.

        Until WP-1938 this selected softplus rows, whose column at the floor
        was twelve orders below its neighbours in the internal coordinate.
        Every row is now refined in its own units, where that column is the
        physical one, so the bounds are what is left of that reading.

        **The seed is in column units, not this table's** (WP-1131): a scaled
        entry (:meth:`apply_value_scale`) is seeded to ``value`` times its
        scale, so the shared column lands on ``value`` in every pattern.
        Seeding the physical value instead would give the patterns
        different internal coordinates for one shared column, and the joint
        table's *identical values from each pattern* would quietly stop
        being true -- nothing raises, the last write simply wins.
        """
        seeded = []
        for path in paths:
            target = self._floor_seed_target(path, value)
            if target is not None:
                self.entries[self._paths[path]].value = target
                seeded.append(path)
        if seeded:
            # a tied row follows here, so the compile sizes the pair's tail (WP-2012)
            self.refresh_ties()
        return seeded

    def on_floor(self, paths: list[str]) -> list[str]:
        """The rows of ``paths`` that are free and on a floor at or above 0:
        the ones :meth:`seed_floored` lifts, its seed permitting."""
        rows = [self.entries[self._paths[p]] for p in paths if p in self._paths]
        return [e.path for e in rows if e.vary and 0.0 <= e.lo and e.value <= e.lo]

    def _floor_seed_target(self, path: str, value: float) -> float | None:
        """What :meth:`seed_floored` would write at ``path``, or None."""
        i = self._paths.get(path)
        if i is None:
            return None
        e = self.entries[i]
        target = value * self._value_scale.get(path, 1.0)
        if e.vary and 0.0 <= e.lo and e.value <= e.lo < target <= e.hi:
            return target
        return None

    def seed_stephens(self, paths: list[str], microstrain: float, *,
                      ray_from: ParameterTable | None = None) -> list[str]:
        """Put a freed but still all-zero Stephens block on the isotropic ray.

        The counterpart of :meth:`seed_floored` for the anisotropic-strain
        DOFs, and needed for the opposite reason: they are unbounded below,
        so ``seed_floored`` skips them, and their pathology at zero is an
        *exploding* rather than a dead gradient (Λ ∝ √Σ).  The seed is the
        isotropic limit — S = microstrain²·[M²], the one point of the allowed
        subspace that is guaranteed to give σ²(M) > 0 for every reflection.

        Only phases whose *whole* block is still zero are touched, so a
        deliberate starting model is never overwritten here.  The runner
        moves one that starts outside the cone under the LM driver, a
        separate act with its own record (:meth:`move_stephens_onto_ray`).
        Returns the paths actually seeded.

        ``ray_from`` reads the ray off another table's cell, for a joint fit
        sharing one block across patterns whose cells differ
        (:meth:`MultiParameterTable.seed_stephens`).  Any point of one cell's
        ray is inside every pattern's cone, since σ²(M) is the literal
        monomial sum and the ray makes it (hᵀG*h)², positive for any metric.
        """
        if microstrain <= 0.0:
            return []
        return list(self._put_on_stephens_ray(self._stephens_seedable(paths),
                                              microstrain, ray_from=ray_from))

    def move_stephens_onto_ray(self, bases: list[str], microstrain: float, *,
                               ray_from: ParameterTable | None = None
                               ) -> dict[str, float]:
        """Put each named Stephens block on the isotropic ray at
        ``microstrain`` (ppm), whatever its values, and return every DOF it
        wrote at the value it held before.

        The runner's move for a block whose start lies outside the cone under
        the LM driver (WP-2018 C12, ruled by the maintainer 2026-11-17): the
        driver holds the cone only from a start inside it, and the ray is the
        one point of the block guaranteed inside.  ``bases`` are
        ``phases.i`` paths; unlike :meth:`seed_stephens` it overwrites a
        nonzero block, so the caller of this decides which blocks are outside.
        ``ray_from`` is :meth:`seed_stephens`' (a joint fit's shared block).
        """
        before = {f"{base}.microstrain.dof.{k}":
                  self.entries[self._paths[f"{base}.microstrain.dof.{k}"]].value
                  for base in bases if base in self._strain_unit
                  for k in range(len(self._strain_unit[base]))}
        written = self._put_on_stephens_ray(bases, microstrain, ray_from=ray_from)
        return {p: before[p] for p in written}

    def _put_on_stephens_ray(self, bases: list[str], microstrain: float, *,
                             ray_from: ParameterTable | None = None) -> dict[str, float]:
        """Write S = microstrain²·[M²] into each base's DOFs, read off
        ``ray_from``'s cell (default this table's); every DOF written, at its
        new value."""
        if microstrain <= 0.0:
            return {}
        rays = (self if ray_from is None else ray_from)._strain_unit
        written: dict[str, float] = {}
        for base in bases:
            unit = rays.get(base)
            if (unit is None or base not in self._strain_unit
                    or len(unit) != len(self._strain_unit[base])):
                continue
            for k, u in enumerate(unit):
                i = self._paths[f"{base}.microstrain.dof.{k}"]
                self.entries[i].value = float(microstrain) ** 2 * float(u)
                written[self.entries[i].path] = self.entries[i].value
        if written:
            self._rebuild()
        return written

    def _stephens_seedable(self, paths: list[str]) -> list[str]:
        """The phase bases :meth:`seed_stephens` would seed from ``paths``:
        each named by a ``.microstrain.dof.k`` path, with its whole block
        still zero."""
        out: list[str] = []
        for path in paths:
            base, _, tail = path.rpartition(".microstrain.dof.")
            if not (base and tail.isdigit()) or base in out:
                continue
            unit = self._strain_unit.get(base)
            if unit is None:
                continue
            if all(self.entries[self._paths[f"{base}.microstrain.dof.{k}"]].value
                   == 0.0 for k in range(len(unit))):
                out.append(base)
        return out

    # -- optimiser interface -------------------------------------------
    @property
    def free_paths(self) -> list[str]:
        return [self.entries[i].path for i in self._free_idx]

    @property
    def moving_paths(self) -> list[str]:
        """Every path this table can move — the free entries *and* their ties.

        ``free_paths`` answers "which entries are columns of θ"; this answers
        "which physical values can change while θ moves", and the two differ by
        exactly the tied rows: a tie carries its coefficient on the free
        column it follows (p = C·p_free + d), so a tied entry has a nonzero row
        of C while a held one lives entirely in ``d``.

        A consumer freezing a *structural* decision on "this cannot change
        during the stage" — window sizing, or a correction gated at its off
        state — must ask this rather than ``free_paths``, or a user tie
        (:meth:`Refinement.tie`) silently invalidates the freeze.  Read in
        entry order, so the answer does not depend on how θ was assembled.
        """
        reach = np.asarray(abs(self._reach).sum(axis=1)).ravel()
        return [e.path for i, e in enumerate(self.entries) if reach[i] > 0.0]

    def column_reach(self) -> dict[str, list[str]]:
        """Per free column, every entry path it moves — itself and its ties.

        :attr:`moving_paths` answers "does this entry move"; this answers
        "*which column* moves it", which is the question a freeze resting on
        flatness has to ask.  A column is a flat direction only when everything
        it reaches is flat, and the entry that is flat is rarely the one
        carrying the freedom: since WP-1119 a caller's ``vars.X`` can drive a
        phase's cell, and the only free *name* is then the variable's.

        One column-wise read of the same **C** that :attr:`moving_paths` reads
        row-wise and that ``optimize.least_squares._column_extras`` reads for the Jacobian's
        own reach gate — never a second derivation, which could disagree with
        the matrix the residual is actually built from.  An explicitly stored
        zero coefficient is not reach, matching ``moving_paths``' test rather
        than the sparsity pattern, since a tie may flatten to a zero term.

        **With no tie every column reaches exactly itself**, so a consumer
        replacing a test on ``free_paths`` with a test on this is bit-identical
        on every model that declared none — which is what made it safe to apply
        unconditionally rather than behind a freeze.  Keyed and ordered by
        :attr:`free_paths`; the values are in entry order, so neither answer
        depends on how θ was assembled.
        """
        csc = self._reach.tocsc()
        out: dict[str, list[str]] = {}
        for j, path in enumerate(self.free_paths):
            sl = slice(csc.indptr[j], csc.indptr[j + 1])
            rows = csc.indices[sl][csc.data[sl] != 0.0]
            out[path] = [self.entries[i].path for i in sorted(rows)]
        return out

    def entry_reach(self) -> dict[str, list[str]]:
        """The same question asked of **every** entry, free or not.

        :meth:`column_reach` reads **C**, which has a column only for a free
        entry — so it cannot answer for one that is fixed, and a consumer that
        must give the same answer either way (a *report* about what a mode
        would force-fix, say) has nothing to ask.  This reads the declarations
        C is compiled from instead: each tied entry's flattened sources, which
        ``_flatten`` has already resolved through chains, transposed.

        **One declaration, two readings, and a test holds them equal** on every
        free path — ``column_reach()[p] == entry_reach()[p]`` there — so this
        is not a second opinion about the constraint block.  It is the wider
        one: a fixed source's dependents are still its dependents, and C simply
        has no room to say so.

        Every entry is a key, including one nothing follows, whose value is
        itself.  Ordered by entry for the same reason ``column_reach`` is.

        A source's coefficients are **summed before the zero test**, because
        ``_rebuild`` scatters them into one C entry and the sparse constructor
        sums duplicates there too.  Per term, the two readings come apart:
        ``dep = p - q`` with ``p`` and ``q`` both following one source is a
        cancelled dependency C does not carry, and ``entry_reach`` called it
        reach while ``moving_paths`` did not.
        """
        deps: dict[int, set[int]] = {}
        for i, e in enumerate(self.entries):
            if e.tie is None:
                continue
            summed: dict[int, float] = {}
            for j, coeff in self._flatten(e.tie, (e.path,))[0]:
                summed[j] = summed.get(j, 0.0) + coeff
            for j, coeff in summed.items():
                if coeff != 0.0:
                    deps.setdefault(j, set()).add(i)
        # a derived row is reached by whatever reaches one of its declared
        # inputs (the input itself, or anything the input follows), in block
        # order so a later block reading an earlier one's output chains
        for block, (ins, outs) in zip(self.derived, self._derived_idx, strict=True):
            pattern = block.reach_pattern()
            for r, out in enumerate(outs):
                for k in np.flatnonzero(pattern[r]):
                    src = int(ins[k])
                    for j in range(len(self.entries)):
                        if j == src or src in deps.get(j, ()):
                            deps.setdefault(j, set()).add(int(out))
        return {e.path: [self.entries[k].path
                         for k in sorted({i, *deps.get(i, ())})]
                for i, e in enumerate(self.entries)}

    def x0(self) -> np.ndarray:
        return np.array([self._unscaled(self.entries[i]) for i in self._free_idx],
                        dtype=np.float64)

    def _unscaled(self, e: Entry) -> float:
        """``e.value`` in the units the free column carries (see
        :meth:`apply_value_scale`); identical to ``e.value`` unscaled."""
        s = self._value_scale.get(e.path)
        return e.value if s is None else e.value / s

    def freeze_strain_cap(self, cap: float | None) -> None:
        """Declare the sample-strain cap (a width, deg 2θ) for this stage.

        ``None`` means **no claim made** and caps nothing — the
        ``moving_paths`` convention.  The number comes from the fitted
        2θ range (:func:`strain_cap`), which is a property of the *data*, so it
        is frozen where every other per-stage decision is and held on the table
        rather than passed to :meth:`bounds`, so that every reader agrees:
        ``run_least_squares`` solves
        against these bounds and ``staged.check_guards`` calls ``bounds()``
        again afterwards to decide ``at_bounds``, and a cap the solver used but
        the guard did not see would be a bound hit nothing could report.
        """
        self._strain_cap = cap

    def freeze_size_cap(self, cap: float | None) -> None:
        """Declare the sample-size cap (a width, deg 2θ) for this stage.

        ``None`` means **no claim made** and caps nothing — the
        ``freeze_strain_cap`` convention.  The width
        comes from :func:`size_cap` (the fitted 2θ range, a property of the
        *data*), and is held on the table
        for the same reason the strain cap is: the solver used it and
        ``staged.check_guards`` must see the same bound to report ``BOUND_HIT``.
        """
        self._size_cap = cap

    def apply_value_scale(self, scale: dict[str, float]) -> None:
        """Declare a fixed factor between a path's physical value and its column.

        For every ``path: s`` here this table's physical value is ``s`` times
        what the free column carries — :meth:`decode` multiplies (the factor is
        that path's row of C), :meth:`x0` divides, :meth:`bounds` divides the
        physical window, and an esd comes back multiplied because it goes
        through the same C.  The derivative chain needs no edit at all:
        ``_peak_chain_column`` finite-differences θ *through* :meth:`decode`, so
        an analytic column picks the factor up exactly where the whole-model FD
        column does, and the two cannot disagree about it.

        **What it is for** (WP-1131).  A joint fit shares a column between
        patterns by giving them the same internal coordinate, which is right
        only for a quantity that is the same number in every pattern.  A
        crystallite-size coefficient is not: it is (180/π)·K·λ/L, so one
        specimen needs coefficients in the ratio of the wavelengths
        (:func:`~rietx.model.profiles.caglioti.apparent_size_from_size_coefficient`).
        :class:`~rietx.params.multi.MultiParameterTable` therefore hands each
        pattern the factor λ_h/λ_ref, and the shared column becomes the
        coefficient at λ_ref — one specimen, one number, with each pattern's
        structure copy still carrying the coefficient *it* needs.

        Three rules, enforced rather than commented:

        * a factor is **finite and positive** — it divides;
        * a **tied** path may not be scaled, and a scaled path may not be a
          tie's source: a tie's coefficients are written against physical
          values, so neither the row nor its sources would still mean what the
          tie says.  Nothing in the package ties a size coefficient, so this is
          a refusal a caller has to go looking for;
        * an **unknown** path is a caller's typo, not a silent no-op.

        ``{}`` (or a map of exact ``1.0``\\ s) restores the unscaled table bit
        for bit, and no single-pattern fit ever sets one.
        """
        cleaned: dict[str, float] = {}
        for path, factor in scale.items():
            if path not in self._paths:
                raise KeyError(f"no such parameter: {path!r}")
            if not (factor > 0.0 and math.isfinite(factor)):
                raise ValueError(
                    f"value scale for {path!r} must be finite and positive, "
                    f"got {factor!r}")
            e = self.entries[self._paths[path]]
            if e.tie is not None:
                raise ValueError(
                    f"{path!r} is tied and cannot carry a value scale; a tie's "
                    "coefficients are written against physical values")
            if factor != 1.0:
                cleaned[path] = float(factor)
        if cleaned:
            for e in self.entries:
                if e.tie is None:
                    continue
                for src, _ in e.tie.terms:
                    if src in cleaned:
                        raise ValueError(
                            f"{e.path!r} is tied to {src!r}, which carries a "
                            "value scale; a tie's sources must be unscaled")
        self._value_scale = cleaned
        self._rebuild()

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        """Internal-space bounds for the free vector, in ``free_paths`` order.

        This is where :func:`strain_cap_hi`,
        :func:`size_cap_hi` and :func:`tie_window` are applied, rather than on
        the :class:`Entry`, and the distinction is the point: all three are
        **solver** bounds for the stage about to run, not facts about the
        stored parameter.  Putting any of them on the entry would surface it
        through ``ParameterRow`` and the ``.rxt`` document, both of which tell a
        reader that bounds come from the schema — and there it would read as a
        claim the caller never made.
        ``bound_findings`` is fed from here, so a strain/size term held at its cap, or a tie source held where its
        dependent's own limits put it (:func:`tie_window`) is still reported.

        **They do not commute, and a new one goes last.**  Each cap
        reads an *infinite* side as the side nobody claimed and applies its
        default only there, so anything that makes a side finite ahead
        of it passes as a claim the caller never made and disarms it.
        Each of the three only ever
        narrows, so appending a fourth is always safe and inserting one is not
        (WP-1119).
        """
        cap = getattr(self, "_strain_cap", None)
        size_cap_width = getattr(self, "_size_cap", None)
        lo, hi = [], []
        for i in self._free_idx:
            e = self.entries[i]
            e_lo, e_hi = e.lo, e.hi
            if cap is not None:
                strain_name = _strain_parameter_name(e.path)
                if strain_name is not None:
                    e_hi = strain_cap_hi(strain_name, e.value, e_hi, cap)
            if size_cap_width is not None:
                size_name = _size_parameter_name(e.path)
                if size_name is not None:
                    e_hi = size_cap_hi(size_name, e.value, e_hi, size_cap_width)
            tied_window = self._tie_windows.get(i)
            if tied_window is not None:
                # **last of the three, and the order is load-bearing.**  Each
                # cap branches on whether a side is infinite — an infinite one
                # being the side nobody claimed — so a tie window applied ahead
                # of it would hand it a finite bound the caller never wrote and
                # switch it off.  Narrowing afterwards cannot.
                e_lo, e_hi = max(e_lo, tied_window[0]), min(e_hi, tied_window[1])
            domain = self._strain_domain.get(e.path)
            if domain is not None:
                # a freed Γ strain stays where the child's metric is positive
                # definite (WP-1419, ``_guard_strain_domain``); only narrows
                e_lo, e_hi = max(e_lo, -domain), min(e_hi, domain)
            scale = self._value_scale.get(e.path)
            if scale is not None:
                # every bound above is a *physical* limit on this table's own
                # value; the column carries value/scale, so the window it sees
                # is that limit divided.  Applied here rather than in each
                # branch, so a new bound kind inherits it.
                e_lo, e_hi = e_lo / scale, e_hi / scale
            lo.append(e_lo)
            hi.append(e_hi)
        return np.asarray(lo), np.asarray(hi)

    def free_bounds(self) -> dict[str, tuple[float, float]]:
        """:meth:`bounds` by path and in physical units, whatever
        :meth:`apply_value_scale` did to the free columns."""
        lo, hi = self.bounds()
        out = {}
        for path, a, b in zip(self.free_paths, lo, hi, strict=True):
            s = self._value_scale.get(path, 1.0)
            out[path] = (float(a * s), float(b * s))
        return out

    def decode(self, theta: np.ndarray) -> dict[str, float]:
        """Free vector → full physical value dict, via C·θ + d."""
        p_free = np.asarray(theta, dtype=np.float64)
        p = self._C @ p_free + self._d if len(p_free) else self._d
        if self.derived:
            p = np.array(p, dtype=np.float64)   # never write into ``_d``
            self._apply_derived(p)
        return {e.path: float(p[i]) for i, e in enumerate(self.entries)}

    def free_values(self, theta: np.ndarray) -> list[float]:
        """Physical values of :attr:`free_paths` at ``theta``, in that order.

        The ``values`` of an ``eval`` event.  A longer ``theta`` is sliced, so
        an appended Pawley intensity block is dropped: it refines outside the
        table, and its per-hkl values are serialized per history node.
        """
        values = self.decode(np.asarray(theta[:len(self.free_paths)],
                                        dtype=np.float64))
        return [float(values[p]) for p in self.free_paths]

    def commit(self, theta: np.ndarray) -> np.ndarray | None:
        """Write refined values back into the table (used between stages).

        A moment block lands in its principal chart
        (:meth:`_canonicalise_moment_dofs`, #604), so the committed values can
        differ from ``decode(theta)`` there — the same moment, never a
        different one.  A monochromator box lands with ``box_a >= 0``
        (:meth:`_canonicalise_box_sign`, WP-2324): both coefficients flip
        together, the same width, never a different one.  A rigid body's
        rotation composes (WP-1805): R₀ ←
        Exp(δω)·R₀ and δω ← 0, the same pose in a new chart; a torsion's twist
        composes by addition, φ₀ ← φ₀ + δφ and δφ ← 0 (WP-1808).

        The return says how the chart moved, for a caller still holding the
        solver's outcome to pass to
        :func:`~rietx.optimize.least_squares.rechart_outcome` with ``x0()``
        so its ``theta``, Jacobian and correlations describe these values:
        ``None`` when nothing moved; the ±1 per free column when only a
        moment or a box flipped; all ones when only a torsion twist moved (composing
        about one axis is addition, so the chart moves by a translation); the
        square matrix ∂θ_old/∂θ_new over the free columns
        (:meth:`_chart_matrix`) when a body turned.

        A body that fails the commit-time guard (:meth:`_check_committed_bodies`)
        raises ``ValueError`` with the table as it was before the call: the
        guard can only run on the composed anchors, so the commit is undone
        rather than left half-written for a caller that catches it (#801).
        """
        values = self.decode(theta)
        if self._bodies:
            before = self._commit_state()
        self.holds_answer = True
        for e in self.entries:
            e.value = self._landed(e, values[e.path], values)
        signs = self._canonicalise_moment_dofs()
        signs = self._merge_signs(signs, self._canonicalise_box_sign())
        # the moment components are locked entries fed by a *non-affine* map,
        # so the constraint block cannot carry them and they are derived here
        self._refresh_moment_components()
        charts = self._compose_bodies(values) if self._bodies else {}
        twisted = self._compose_torsions(values) if self._bodies else False
        # an unboxed Z-matrix dihedral wraps into (−180, 180] as a torsion's
        # record does (WP-1814): a whole turn, so the chart moves by a translation
        twisted = self._wrap_dihedrals() or twisted
        # held-source contributions to d follow the new values, and the
        # derived rows the composed anchors
        self._rebuild()
        if self._bodies:
            try:
                self._check_committed_bodies(values)
            except ValueError:
                self._restore_commit_state(before)
                raise
        if not charts:
            if twisted and signs is None:
                # a twist composes by a translation of its chart: the outcome
                # keeps every number and takes the committed θ (WP-1808)
                return np.ones(len(self._free_idx))
            return signs
        for bbase, _, block in self._bodies:
            if bbase in charts:
                block.settle_anchor()
        self._refresh_derived()
        return self._chart_matrix(signs, charts)

    def _commit_state(self) -> tuple:
        """What :meth:`commit` changes, for :meth:`_restore_commit_state`.

        The entries' values, each body's anchor and torsion anchors (WP-1808),
        and the anchors a later :meth:`restore_body_anchors` steps back to.  An
        anchor is rebound at a commit, never written in place, so holding the
        arrays is enough.
        """
        return ([e.value for e in self.entries],
                [(b.q0, b.r0, b.axes) for _, _, b in self._bodies],
                dict(self._precommit_anchor),
                [b.phi0 for _, _, b in self._bodies],
                dict(self._precommit_torsions))

    def _restore_commit_state(self, state: tuple) -> None:
        """Put the table back as :meth:`_commit_state` found it.

        Undoes a commit this table refused (#801), or one it made inside a
        joint commit that another pattern's table refused
        (:meth:`MultiParameterTable.commit`).
        """
        old_values, anchors, precommit, phi0s, precommit_torsions = state
        self._precommit_anchor = dict(precommit)
        self._precommit_torsions = dict(precommit_torsions)
        for e, v in zip(self.entries, old_values, strict=True):
            e.value = v
        for (_, _, block), anchor, phi0 in zip(self._bodies, anchors, phi0s,
                                               strict=True):
            block.restore_anchor(*anchor)
            block.restore_torsions(phi0)
        self._rebuild()

    def _compose_bodies(self, values: Mapping[str, float]) -> dict[str, np.ndarray]:
        """R₀ ← Exp(δω)·R₀ and δω ← 0 for every body, at a commit (WP-1805).

        The record (``docs/DESIGN.md`` § Parameter system, "An anchored
        rotation composes"): every stage starts at the identity of the
        exponential map.  Returns, per body that turned, the k × k matrix
        ∂θ_old/∂θ_new of :meth:`RigidBodyBlock.commit_rotation`.  The previous
        anchor is kept for :meth:`restore_body_anchors`.
        """
        charts: dict[str, np.ndarray] = {}
        self._precommit_anchor = {}
        for bbase, _, block in self._bodies:
            paths = block.rotation_paths(bbase)
            anchor = (block.q0, block.r0, block.axes)
            chart = block.commit_rotation([values[q] for q in paths])
            if chart is None:
                continue
            self._precommit_anchor[bbase] = anchor
            charts[bbase] = chart
            for q in paths:
                self.entries[self._paths[q]].value = 0.0
        return charts

    def _wrap_dihedrals(self) -> bool:
        """Each unboxed Z-matrix dihedral taken into (−180, 180], at a commit (WP-1814).

        ``bodies.wrap_degrees``, the rule a torsion's record follows: a value
        inside is kept bit for bit, one outside moves by whole turns, which
        moves no atom beyond rounding.  A dihedral with a box of its own is
        stored as the solver left it (a box straddling ±180 included).
        Returns whether any value moved.
        """
        from .bodies import wrap_degrees

        moved = False
        for paths in self._zmatrix_paths.values():
            for q in paths:
                e = self.entries[self._paths[q]]
                if not q.endswith(".dihedral") or np.isfinite(e.lo) or np.isfinite(e.hi):
                    continue
                v = wrap_degrees(e.value)
                if v != e.value:
                    e.value, moved = v, True
        return moved

    def _compose_torsions(self, values: Mapping[str, float]) -> bool:
        """φ₀ ← φ₀ + δφ and δφ ← 0 for every torsion, at a commit (WP-1808).

        The body's rotation rule about one axis
        (:meth:`RigidBodyBlock.commit_torsions`), where composing is addition,
        so no chart matrix: ∂θ_old/∂θ_new is the identity on the twist
        columns.  Returns whether any torsion turned; the previous anchors are
        kept for :meth:`restore_body_anchors`.
        """
        self._precommit_torsions = {}
        turned = False
        for bbase, _, block in self._bodies:
            paths = self._anchored_torsions[bbase]
            before = block.phi0.copy()
            if not block.commit_torsions([values[q] for q in paths]):
                continue
            self._precommit_torsions[bbase] = before
            turned = True
            for q in paths:
                self.entries[self._paths[q]].value = 0.0
        return turned

    def _check_committed_bodies(self, answer: Mapping[str, float]) -> None:
        """The commit-time guard: each body rigid, and where the solve put it.

        Two failures, one test each, both to 1e-9 Å.  A body that is not rigid
        in the committed cell means its anchor is not a rotation (WP-1803
        measured a stale linearised anchor at 2e-3 Å against 1e-15 Å); atoms
        that are rigid but no longer at the solver's answer mean the increment
        was zeroed without being composed.  Either way the commit would make a
        model that is not the stage's answer, so it refuses: ``ValueError``,
        the error :meth:`__init__`'s drift check raises, which :meth:`commit`
        turns into a no-op before re-raising.
        """
        from .derived import cartesian_frame

        bad = {n: e for n, e in self.body_bond_errors().items() if e > 1e-9}
        moved: dict[str, float] = {}
        for bbase, name, block in self._bodies:
            phase_base = bbase.split(".rigid_bodies.")[0]
            cell = tuple(answer[f"{phase_base}.cell.{n}"]
                         for n in ("a", "b", "c", "alpha", "beta", "gamma"))
            m = np.asarray(cartesian_frame(cell), dtype=np.float64)
            gap = np.array([self.entries[self._paths[q]].value - answer[q]
                            for q in block.outputs]).reshape(-1, 3) @ m.T
            worst = float(np.sqrt((gap * gap).sum(axis=1)).max())
            if worst > 1e-9:
                moved[name] = worst
        if bad or moved:
            raise ValueError(
                "RIGID_BODY_TEMPLATE_DRIFT at commit: "
                + (f"rigid bodies {bad} are not rigid (largest |d − d_template| "
                   "in Å)" if bad else "")
                + ("; " if bad and moved else "")
                + (f"rigid bodies {moved} left the solver's answer (largest "
                   "atom shift in Å)" if moved else ""))

    def _chart_matrix(self, signs: np.ndarray | None,
                      charts: Mapping[str, np.ndarray]) -> np.ndarray:
        """∂θ_old/∂θ_new over the free columns, for ``rechart_outcome``.

        The moment signs on the diagonal and each composed body's block on
        its rotation columns (disjoint sets).  A rotation entry's free column
        is its value or an affine image of another's, so with A the rows of
        the body's rotation entries over the columns that reach them, δω = A·θ
        and the block is A⁻¹·chart·A.  Exact in the three shapes a stage
        allows (:meth:`refuse_partial_turns`): no free direction, nothing to
        carry; every direction free, A square and invertible; one, a turn
        about one fixed axis a, where composing is addition — J_l(t·a)·a = a,
        so the chart is the identity on that column and the block is left so.
        Bodies sharing columns write their blocks in turn onto the same ones,
        so a stage admits only the two shapes where those blocks agree
        (:meth:`_refuse_shared_turns`, WP-2114).

        Two free directions of three are refused at stage start rather than
        approximated: two turns compose into the third, so no matrix maps the
        old family onto the new one (the maintainer's answer (c) on #801,
        replacing a pinv(A)·chart·A projection the 2026-10-08 probe measured
        no closer to a fresh solve than no re-chart at all).  A caller driving
        the table by hand into that shape gets no re-chart for the body.
        """
        n = len(self._free_idx)
        out = np.diag(np.ones(n) if signs is None else np.asarray(signs, dtype=np.float64))
        for bbase, _, block in self._bodies:
            if (chart := charts.get(bbase)) is None:
                continue
            a = self._C[[self._paths[q] for q in block.rotation_paths(bbase)]].toarray()
            cols = np.flatnonzero(np.abs(a).sum(axis=0) > 0.0)
            a = a[:, cols]
            if len(cols) == len(a) and lapack.matrix_rank(a) == len(cols):
                out[np.ix_(cols, cols)] = np.linalg.solve(a, chart @ a)
        return out

    def free_turn_directions(self, without: Iterable[str] = ()
                             ) -> dict[str, tuple[str, int, int]]:
        """Each body's free turn directions: base path → (name, free, of).

        ``free`` is the rank of the body's rotation rows of C over the free
        columns, so it counts what holds and ties leave: three rotation DOFs
        tied to one free column are one direction, a turn about one fixed
        axis.  ``of`` is the block's k, the directions the body has.  A free
        path in ``without`` is counted as held, so advice can ask what a hold
        would leave before recommending it (``RIGID_BODY_UNSUPPORTED``).
        """
        drop = set(without)
        keep = [c for c, p in enumerate(self.free_paths) if p not in drop]
        out: dict[str, tuple[str, int, int]] = {}
        for bbase, name, block in self._bodies:
            rows = [self._paths[q] for q in block.rotation_paths(bbase)]
            a = self._C[rows][:, keep].toarray() if rows and keep else np.zeros((0, 0))
            out[bbase] = (name, lapack.matrix_rank(a), len(rows))
        return out

    def refuse_partial_turns(self, *, joint: bool = False) -> None:
        """``RIGID_BODY_PARTIAL_TURN``: a body's turn is free in some directions only.

        Raised at stage start (``Refinement._run_stage`` and the joint runner),
        once the stage's globs, the caller's holds and ties and the mode's
        force-fix have settled the free set, so a hold, a tie and a plan glob
        reach it alike.  A body's free turn directions
        (:meth:`free_turn_directions`) must number 0, 1 or all of them:
        a commit composes R₀ ← Exp(δω)·R₀, and two turns of a three-direction
        body compose into the third, so the next stage's two directions are
        not this one's and :meth:`_chart_matrix` has no exact re-chart to give
        (the maintainer's answer (c) on #801).  A linear body has two
        directions, and one of them free is a turn about a fixed axis.

        ``joint`` words the remedies for ``JointRefinement``, whose
        ``hold``, ``tie_equal`` and ``tie`` are the single fit's (WP-2103).
        Then, at the same point, bodies whose turns share a free column
        (:meth:`_refuse_shared_turns`, ``RIGID_BODY_SHARED_TURN``, WP-2114).
        """
        turns = self.free_turn_directions()
        for bbase, _, block in self._bodies:
            name, free, k = turns[bbase]
            if free in (0, 1, k):
                continue
            state, pinned = [], False
            for q in block.rotation_paths(bbase):
                e = self.entries[self._paths[q]]
                pinned |= e.tie is not None or e.held
                state.append(f"{q.rsplit('.', 1)[1]} "
                             + ("tied" if e.tie is not None
                                else "free" if e.vary else "held"))
            glob = f"{bbase}.rotation.*"
            who = "JointRefinement" if joint else "Refinement"
            remedy = (f"Free all {k} ({glob}), hold all {k} "
                      f"({who}.hold({glob!r})), or tie the turn to one axis "
                      f"({who}.tie_equal({glob!r}), or {who}.tie with "
                      "scales for another axis)")
            if pinned:
                remedy += (f"; a held or tied DOF first needs {who}.unhold "
                           f"or {who}.untie")
            raise ValueError(
                f"RIGID_BODY_PARTIAL_TURN: rigid body {name!r} has {free} free turn "
                f"directions of its {k} ({bbase}.rotation: {', '.join(state)}). "
                "A commit composes the turn into the body's orientation, and two "
                "turns compose into the third, so the stage cannot keep the "
                f"directions it was given. {remedy}")
        self._refuse_shared_turns("JointRefinement" if joint else "Refinement")

    def _is_straight_arm(self, bbase, block, values, k: int) -> bool:
        """Whether Z-matrix line ``k`` ≥ 2 lies on one line with its two references,
        on a body whose listed atoms lie on one line."""
        from ..crystallography.fragments import zmatrix_points
        from .bodies import rotation_axes

        if rotation_axes(block.template).shape[1] != 2:
            return False
        refs = block.zmatrix.refs
        at = zmatrix_points(refs, block.zmatrix._values(
            [values[q] for q in self._zmatrix_paths[bbase]]))
        return rotation_axes(at[[k, refs[k][0], refs[k][1]]]).shape[1] == 2

    def _refuse_shared_turns(self, who: str) -> None:
        """``RIGID_BODY_SHARED_TURN``: bodies share a turn no commit can carry (WP-2114).

        A rotation DOF may follow another body's (:meth:`_refuse_body_increment_tie`),
        so one free column can turn two bodies.  A commit composes each body's
        turn into its own orientation and restarts it at zero, so the tie then
        relates the next stage's turns about the new orientations.  Bodies
        joined by shared columns keep one family of poses through that in two
        shapes, and :meth:`_chart_matrix` re-charts both exactly:

        * every body turns about one axis (one free direction each): composing
          about a fixed axis is addition, so each column's chart is the
          identity, whatever the tie's scales;
        * every body is a three-direction body off a special position, with
          rows of C identical over the shared columns (each rotation DOF tied
          at scale 1 to the same column): one turn applied to each, and each
          body's block is the same J_l(ω)⁻¹.

        Any other sharing is refused: a scale other than 1, a sign, a body
        following one direction of a three-direction turn, a linear body
        (its E moves with its anchor).  WP-2114 measured the re-charted esds
        1.5 % to 13 % off a fresh solve after a 10° turn, against 3e-7 in the
        two shapes kept.  A tie mapping one turn onto the other by a proper
        rotation R is exact too, since J_l(R·ω) = R·J_l(ω)·Rᵀ (3e-7 measured),
        and is refused with the rest: telling R from a near-rotation needs a
        rounding bound on the tie's coefficients.  Both shapes survive a later support hold (WP-1301),
        which holds a column only when nothing it moves is seen: in the second
        every column moves every body, so all three go or none does.
        """
        rows: dict[str, tuple[str, object, np.ndarray, set[int]]] = {}
        for bbase, name, block in self._bodies:
            paths = block.rotation_paths(bbase)
            if not paths:
                continue
            a = self._C[[self._paths[q] for q in paths]].toarray()
            cols = set(np.flatnonzero(np.abs(a).sum(axis=0) > 0.0).tolist())
            if cols:
                rows[bbase] = (name, block, a, cols)
        groups: list[list[str]] = []
        for bbase in rows:
            joined = [g for g in groups if any(rows[b][3] & rows[bbase][3] for b in g)]
            groups = [g for g in groups if g not in joined]
            groups.append([b for g in joined for b in g] + [bbase])
        for group in groups:
            if len(group) < 2:
                continue
            mats = [rows[b][2] for b in group]
            if all(lapack.matrix_rank(a) == 1 for a in mats):
                continue
            if all(rows[b][1].n_rot == 3 and rows[b][1].site_axes is None
                   and np.array_equal(a, mats[0]) for b, a in zip(group, mats)):
                continue
            group = sorted(group)
            names = ", ".join(repr(rows[b][0]) for b in group)
            shared = sorted(set.intersection(*(rows[b][3] for b in group))
                            or set.union(*(rows[b][3] for b in group)))
            tied = [q for b in group for q in rows[b][1].rotation_paths(b)
                    if self.entries[self._paths[q]].tie is not None]
            each = [f"{b}.rotation.0" for b in group]
            raise ValueError(
                f"RIGID_BODY_SHARED_TURN: rigid bodies {names} share free turn "
                f"columns ({', '.join(self.free_paths[c] for c in shared)}) in a "
                "form a commit cannot carry. A commit composes each body's turn "
                "into its own orientation, so after it the tie no longer holds "
                "about the orientations it was declared on, and the turn's esds "
                f"cannot be restated. Release the ties with {who}.untie({tied!r}) "
                "to refine the turns apart. Or, after that, tie them in one of "
                "the two shared turns a stage accepts. One turn on every body, "
                "for bodies off a special position with all three directions "
                f"free: {who}.tie_equal({each!r}), and the same for rotation.1 "
                "and rotation.2. Or one axis per body: "
                + " and ".join(f"{who}.tie_equal('{b}.rotation.*')" for b in group)
                + ".")

    def refuse_free_internals(self, *, joint: bool = False,
                              live: set[str] | None = None,
                              scoped: Callable[[str], str] = str) -> None:
        """The refusals of a free Z-matrix internal, at stage start (WP-1814).

        Read where :meth:`refuse_partial_turns` is, once the stage's globs, the
        caller's holds and ties and the mode's force-fix have settled what
        moves (:meth:`moving_paths`, so a tie freeing an internal counts).
        Each states a fact about the construction, and names the body, the
        line and the path:

        * ``RIGID_BODY_RIDING_INTERNAL``: an internal of a riding H's own line.
          A riding H adds no parameter: its point is fixed relative to its
          parent (``crystallography.riding``), and the CIF flags it ``R``.
        * ``RIGID_BODY_LINEAR_BEND``: an angle or a dihedral of a linear body
          (inertia rank 2).  Bent, it lies in the half-plane the Z-matrix's
          frame fixes, and the body has no third turn to choose that plane.
          On a special position the same holds of a line on one straight line
          with its references, where the listed atoms lie on one line too: the
          images may take the whole body off a line (Ni–C≡N of Ni(CN)₄ on a
          4-fold), but no turn of it chooses the plane of that bend.
        * ``RIGID_BODY_INERT_DIHEDRAL``: a dihedral on a line whose angle is
          exactly 0° or 180°, where it moves nothing.
        * ``RIGID_BODY_TORSION_REACH``: a dihedral beside a free
          ``BodyTorsion`` about the same bond.  Equal reach does not make the
          two columns independent (a dihedral does not turn its atoms as one
          rigid set), so both free is refused whatever atoms each reaches.
        * ``RIGID_BODY_NOT_INVARIANT``: on a body whose origin sits on a
          special position, an internal that moves a member on a special
          position (1807's rule for a torsion); or a free column (an internal,
          or a tie driving several) that parts a dummy line standing in for a
          site image from the image itself, where a member is placed from that
          dummy (:func:`~rietx.crystallography.bodies.zmatrix_image_standins`).
          Read on the column's exact tangent, so a tie that moves the two
          together is not refused.
        * ``RIGID_BODY_COLLINEAR_ANGLE``: a free angle over a collinear
          reference triple (above).
        * ``RIGID_BODY_INERT_INTERNAL``: an internal that moves no atom: its
          exact tangent on the body's atoms is zero at the anchor.  Either
          every line it reaches is a dummy, or the atoms it reaches take a
          dummy it moves only as a direction it does not turn (a dummy's ``r``
          along the ray from its ``b``, when later lines use the dummy only as
          a ``c`` or a ``d`` from that same ``b``; #1665's round 3; or, in a
          flat group, any in-plane move of a dummy used only as a ``d``).  The
          reach pattern sees the second kind as reached, so the test reads the
          tangent.  Judged once per free column that drives an internal (the
          internal's own, or a variable it is tied to): refused where the
          column moves no atom of any body and nothing else.  An internal tied
          to a column that moves something is not inert; a column that moves
          nothing is refused whatever else drives the internal.

        ``live`` is the columns that move something
        (:meth:`columns_that_move`, this table's by default) and ``scoped``
        spells a path of this table as ``live`` and the messages name it.  A
        joint fit passes the union over its patterns' tables, under the joint
        names: a column is shared or one pattern's own, and may move something
        in one pattern only.
        """
        if not self._zmatrix_bodies:
            return
        moving = set(self.moving_paths)
        if live is None:
            live = {scoped(p) for p in self.columns_that_move()}
        verb = "JointRefinement" if joint else "Refinement"
        for bbase, (body, on_site) in self._zmatrix_bodies.items():
            free = [q for q in self._zmatrix_paths[bbase] if q in moving]
            if not free:
                continue
            block = next(b for base, _, b in self._bodies if base == bbase)
            values = {q: self.entries[self._paths[q]].value
                      for q in self._zmatrix_paths[bbase]}
            pattern = block.reach_pattern()
            tan = self._zmatrix_tangents(bbase, body, values)
            columns = self._zmatrix_columns(bbase)
            zpaths = self._zmatrix_paths[bbase]

            def reach(path):
                col = block.inputs.index(path)
                return {body.atoms[i] for i in np.flatnonzero(pattern[0::3, col])}

            for q in free:
                k, name = int(q.split(".")[-2]), q.rsplit(".", 1)[1]
                line = body.zmatrix[k]
                who = (f"rigid body {body.name!r}: Z-matrix line {k} "
                       f"({line.atom or 'dummy'})'s {name} ({scoped(q)}) is free")
                if q in self.free_paths:
                    fix = f"hold it ({verb}.hold({scoped(q)!r}))"
                else:
                    # hold() on a tied row leaves its variable free where a
                    # stage names the variable, so name what drives it
                    driving = [path for path, terms in columns.items()
                               if any(c == zpaths.index(q) for c, _ in terms)]
                    fix = ("hold what drives it ("
                           + ", ".join(f"{verb}.hold({scoped(path)!r})" for path in driving)
                           + f"), or untie it ({verb}.untie({scoped(q)!r}))")
                if line.atom in body.riding:
                    raise ValueError(
                        f"RIGID_BODY_RIDING_INTERNAL: {who}, and line {k} places "
                        f"riding H {line.atom!r}. A riding H adds no parameter: its "
                        "point is fixed relative to its parent atom, and the CIF "
                        f"flags it calculated. Set its length with "
                        f"crystallography.riding.set_riding_lengths, and {fix}")
                if name != "r" and block.body_axes.shape[1] == 2:
                    raise ValueError(
                        f"RIGID_BODY_LINEAR_BEND: {who}, and the body is linear. A "
                        "bend puts it in the half-plane the Z-matrix's frame fixes, "
                        "and a linear body has no third turn to choose that plane; "
                        f"free only its lengths, and {fix}")
                if name != "r" and self._is_straight_arm(bbase, block, values, k):
                    raise ValueError(
                        f"RIGID_BODY_LINEAR_BEND: {who}, and the line is straight: its "
                        "atom and its references lie on one line, as the body's listed "
                        "atoms do. A bend puts it in the half-plane the Z-matrix's "
                        "frame fixes, and no turn the site allows chooses that plane; "
                        f"{fix}")
                angle = values.get(f"{bbase}.zmatrix.{k}.angle")
                if name == "dihedral" and angle in (0.0, 180.0):
                    raise ValueError(
                        f"RIGID_BODY_INERT_DIHEDRAL: {who}, and its angle is "
                        f"exactly {angle:g}°, where the dihedral moves nothing; "
                        f"{fix}")
                if name == "angle" and k in block.zmatrix.on_line:
                    raise ValueError(
                        f"RIGID_BODY_COLLINEAR_ANGLE: {who}, but its reference atoms (lines "
                        f"{', '.join(map(str, line.refs()))}) are collinear, so no "
                        f"angle but {angle:g}° places line {k}; place it from a "
                        f"dummy atom off the line, or {fix}")
                if name == "dihedral":
                    pair = {body.zmatrix[line.b].atom, body.zmatrix[line.c].atom}
                    for t, torsion in enumerate(body.torsions):
                        twist = f"{bbase}.torsions.{t}.twist"
                        if set(torsion.axis) != pair or twist not in moving:
                            continue
                        mine, theirs = reach(q), reach(twist)
                        diff = sorted(mine ^ theirs)
                        raise ValueError(
                            f"RIGID_BODY_TORSION_REACH: {who}, and so is torsion "
                            f"{torsion.name!r} ({twist}) about the same bond "
                            f"{'–'.join(torsion.axis)}. "
                            + (f"They reach different atoms ({', '.join(diff)} in one "
                               "and not the other)" if diff else
                               "They reach the same atoms, but a dihedral does not "
                               "turn them as one rigid set")
                            + ", so the two columns are not two directions the "
                            "data can tell apart. Free one of them: hold the "
                            f"torsion's twist or the dihedral ({fix})")
                reached = reach(q)
                if reached & on_site:
                    raise ValueError(
                        f"RIGID_BODY_NOT_INVARIANT: {who}, and it moves "
                        f"{sorted(reached & on_site)[0]!r}, which sits on a special "
                        "position; the internal takes it off the site. An internal "
                        "of a site body may move only atoms in general positions; "
                        f"{fix}")
            for path, terms in columns.items():
                if scoped(path) in live:
                    continue
                driven = [zpaths[c] for c, _ in sorted(terms)]
                q = driven[0]
                k, name = int(q.split(".")[-2]), q.rsplit(".", 1)[1]
                through = "" if path == q else f", and {scoped(path)}, which drives it,"
                who = (f"rigid body {body.name!r}: Z-matrix line {k} "
                       f"({body.zmatrix[k].atom or 'dummy'})'s {name} ({scoped(q)}) is free"
                       f"{through or ', and it'} moves nothing")
                fix = f"hold it ({verb}.hold({scoped(path)!r}))"
                # the reach is a pattern: a dummy the atoms take only as a
                # direction is reached and still moves none of them
                reached = set().union(*(reach(p) for p in driven))
                if not reached:
                    raise ValueError(
                        f"RIGID_BODY_INERT_INTERNAL: {who}: every line it places is a "
                        f"dummy, so its column is zero; {fix}")
                if len(driven) > 1:
                    # several internals on one column may also cancel
                    raise ValueError(
                        f"RIGID_BODY_INERT_INTERNAL: {who}: the internals it drives "
                        f"move none of {', '.join(sorted(reached))} at this geometry, "
                        f"so its column is zero; {fix}")
                raise ValueError(
                    f"RIGID_BODY_INERT_INTERNAL: {who}: the atoms it reaches "
                    f"({', '.join(sorted(reached))}) take the dummy it moves only as a direction, "
                    f"which it does not turn at this geometry, so its column is zero; {fix}")
            self._refuse_standin_drift(bbase, body, tan, joint=joint, scoped=scoped)

    def columns_that_move(self) -> set[str]:
        """Free columns that move something: an atom of a Z-matrix body, or
        anything besides Z-matrix internals.  Answered by a table with no
        Z-matrix body too: in a joint fit its pattern may be what a column
        moves."""
        return self._columns_moving_elsewhere() | self._columns_moving_atoms()

    def _columns_moving_elsewhere(self) -> set[str]:
        """Free columns that move something besides Z-matrix internals.

        A variable's own row is not something: the forward model never reads it
        (:func:`is_variable_path`).  A row another derived block reads is, since
        that block's outputs are not in **C** (an expression tie, WP-1334)."""
        internals = {q for base in self._zmatrix_bodies for q in self._zmatrix_paths[base]}
        bodies = {id(b) for _, _, b in self._bodies}
        read = {q for b in self.derived if id(b) not in bodies for q in b.inputs}
        csc = self._C.tocsc()
        out = set()
        for t, path in enumerate(self.free_paths):
            sl = slice(csc.indptr[t], csc.indptr[t + 1])
            rows = (self.entries[i].path for i, v in
                    zip(csc.indices[sl], csc.data[sl], strict=True) if v != 0.0)
            if any(p in read or not (p in internals or is_variable_path(p)) for p in rows):
                out.add(path)
        return out

    def _columns_moving_atoms(self) -> set[str]:
        """Free columns whose exact tangent through the internals moves an atom
        of some Z-matrix body."""
        out = set()
        for bbase, (body, _) in self._zmatrix_bodies.items():
            values = {q: self.entries[self._paths[q]].value
                      for q in self._zmatrix_paths[bbase]}
            tan = self._zmatrix_tangents(bbase, body, values)
            member = [i for i, z in enumerate(body.zmatrix) if z.atom is not None]
            for path, terms in self._zmatrix_columns(bbase).items():
                d = sum(v * tan[c] for c, v in terms)
                scale = max(1.0, float(np.linalg.norm(d)))
                if float(np.linalg.norm(d[member])) > 1e-9 * scale:
                    out.add(path)
        return out

    def _zmatrix_columns(self, bbase) -> dict[str, list[tuple[int, float]]]:
        """Each free column that drives an internal of the body: its path → the
        internals it moves, as (index in ``_zmatrix_paths``, coefficient of
        **C**)."""
        col = {q: c for c, q in enumerate(self._zmatrix_paths[bbase])}
        # **C**'s coefficients, not ``_reach``'s 0/1 pattern: a tie of slope 2 moves the
        # stand-in twice as far as the image, which a pattern reads as the same
        csc = self._C.tocsc()
        out = {}
        for t, path in enumerate(self.free_paths):
            sl = slice(csc.indptr[t], csc.indptr[t + 1])
            terms = [(col[p], float(v)) for i, v in zip(csc.indices[sl], csc.data[sl], strict=True)
                     if v != 0.0 and (p := self.entries[i].path) in col]
            if terms:
                out[path] = terms
        return out

    def _zmatrix_tangents(self, bbase, body, values) -> np.ndarray:
        """The body's Z-matrix tangent at the anchor, (m, n, 3) over every line,
        dummies included (``fragments.zmatrix_points``; per Å for r, per degree
        for an angle or a dihedral), its columns in ``_zmatrix_paths`` order."""
        from ..crystallography.fragments import zmatrix_points

        zpaths = self._zmatrix_paths[bbase]
        refs = [z.refs() for z in body.zmatrix]
        vals, c = [], 0
        for i in range(len(refs)):
            w = min(i, 3)
            vals.append(tuple(values[q] for q in zpaths[c:c + w]))
            c += w
        return zmatrix_points(refs, vals, tangents=True)[1]

    def _refuse_standin_drift(self, bbase, body, tan, *, joint, scoped) -> None:
        """``RIGID_BODY_NOT_INVARIANT`` for a free column that parts a stand-in
        from its site image (:meth:`refuse_free_internals`, #1665).

        Each free column's tangent on the Z-matrix lines is the internals'
        exact tangents (``fragments.zmatrix_points``) weighted by that column's
        row of **C**, so a tie carrying both internals counts as the one
        direction it is.  The stand-in j stays on the image of member line k
        under the body-frame operation W exactly when ∂z_j = W·∂z_k.
        """
        standins = self._zmatrix_standins.get(bbase)
        if not standins:
            return
        for path, terms in self._zmatrix_columns(bbase).items():
            d = sum(v * tan[k] for k, v in terms)
            for j, k, m, w in standins:
                miss = float(np.linalg.norm(d[j] - w @ d[k]))
                scale = max(1.0, float(np.linalg.norm(d[j])), float(np.linalg.norm(d[k])))
                if miss <= 1e-9 * scale:
                    continue
                kept = body.zmatrix[k].atom
                verb = "JointRefinement.hold" if joint else "Refinement.hold"
                fix = f"hold it ({verb}({scoped(path)!r}))"
                raise ValueError(
                    f"RIGID_BODY_NOT_INVARIANT: rigid body {body.name!r}: {scoped(path)} is "
                    f"free, and it parts Z-matrix line {j} (dummy), which stands in "
                    f"for the site image of line {k} ({kept}), from that image. Line "
                    f"{m} ({body.zmatrix[m].atom}) is placed from line {j}, so it "
                    "would follow a point that is no longer an atom while its held "
                    f"internals still read as if it were; {fix}, tie the internals "
                    f"of lines {j} and {k} so that line {j} follows the image, or "
                    f"place line {m} from lines the body lists as atoms")

    def restore_body_anchors(self, paths: Iterable[str]) -> list[str]:
        """Put back the anchor the last commit replaced, for bodies in ``paths``.

        A stage that restores a collapsed phase to the values it started from
        (``refine``'s support hold, WP-1301) sets each rotation DOF back to
        its start, zero; after a commit composed the increment that is no
        restore at all, since the turn now lives in R₀.  So the anchor is put
        back with it.  Returns the body base paths restored.
        """
        wanted = set(paths)
        done = []
        for bbase, _, block in self._bodies:
            restored = False
            if (bbase in self._precommit_anchor
                    and wanted & set(block.rotation_paths(bbase))):
                block.restore_anchor(*self._precommit_anchor.pop(bbase))
                restored = True
            # a torsion's twist is the same kind (WP-1808): each one restored
            # gets its own anchor back, the others keep what the commit made
            if bbase in self._precommit_torsions:
                phi0 = block.phi0.copy()
                old = self._precommit_torsions[bbase]
                for t, q in enumerate(self._anchored_torsions[bbase]):
                    if q in wanted:
                        phi0[t] = old[t]
                        restored = True
                block.restore_torsions(phi0)
            if restored:
                done.append(bbase)
        if done:
            self._refresh_derived()
        return done

    def body_anchors(self) -> list[tuple]:
        """Every body's rotation and torsion anchors, for :meth:`seat_body_anchors`.

        An anchor is rebound at a commit, never written in place, so holding
        the arrays is enough (:meth:`_commit_state`).
        """
        return [(b.q0, b.r0, b.axes, b.phi0) for _, _, b in self._bodies]

    def seat_body_anchors(self, anchors: Iterable[tuple]) -> None:
        """Put every body back on ``anchors``, however many commits ago.

        :meth:`restore_body_anchors` steps back one commit, and a stage that
        re-solved after a hold or a release has made two.  So a caller going
        back to the stage's start keeps :meth:`body_anchors` from there, seats
        them here, and then restores the values.  The one-commit record is
        dropped, or that restore would step off the anchors seated here.
        """
        for (_, _, block), (q0, r0, axes, phi0) in zip(self._bodies, anchors,
                                                       strict=True):
            block.restore_anchor(q0, r0, axes)
            block.restore_torsions(phi0)
        self._precommit_anchor = {}
        self._precommit_torsions = {}

    def fit_start(self) -> tuple[dict[str, float], dict[str, np.ndarray], list[tuple]]:
        """The values, moment frames and body anchors now, for :meth:`put_back`."""
        return self.decode(self.x0()), self.moment_frames(), self.body_anchors()

    def put_back(self, start: tuple[dict[str, float], dict[str, np.ndarray], list[tuple]],
                 paths: Iterable[str]) -> list[str]:
        """Put ``paths`` back at ``start``, an earlier :meth:`fit_start`.

        :meth:`restore_stage_start` across any number of commits: a body among
        ``paths`` gets the anchor it had at ``start``, where that method steps
        back over the last commit alone.  Returns the paths that had moved;
        where none had, nothing is written.
        """
        values, frames, anchors = start
        wanted = set(paths)
        moved = {p for p in wanted
                 if self.entries[self._paths[p]].value != values[p]}
        for (bbase, _, block), (q0, r0, axes, phi0) in zip(
                self._bodies, anchors, strict=True):
            # a commit composes a turn into the anchor and zeroes the DOF, so
            # the DOF's own value never says that the body turned
            turned = wanted & set(block.rotation_paths(bbase))
            if turned and not np.array_equal(block.q0, q0):
                block.restore_anchor(q0, r0, axes)
                self._precommit_anchor.pop(bbase, None)
                moved |= turned
            twists = self._anchored_torsions.get(bbase, [])
            back = [t for t, q in enumerate(twists)
                    if q in wanted and block.phi0[t] != phi0[t]]
            if back:
                now = block.phi0.copy()
                now[back] = phi0[back]
                block.restore_torsions(now)
                self._precommit_torsions.pop(bbase, None)
                moved |= {twists[t] for t in back}
        if not moved:
            return []
        self.restore_stage_start(values, sorted(wanted), frames)
        return sorted(moved)

    def stderr_physical(self, theta: np.ndarray, stderr_internal: np.ndarray,
                        correlation: np.ndarray | None = None, *,
                        discarded: DiscardedSubspace | None = None
                        ) -> dict[str, float]:
        """Physical esds for every free or tied parameter.

        σ²_phys = diag(C · Cov_free · Cᵀ), where Cov_free is the covariance
        of the free parameters: the solver's esds, correlated by
        ``correlation`` when given (diagonal otherwise — the pre-v0.3
        behaviour).  Identity ties
        thereby report exactly the source esd; general rows get full linear
        propagation including cross terms.  Held parameters are omitted.

        **A row drawing on a column that measured nothing is omitted too**, so
        the caller's ``.get(path)`` gives ``None`` (WP-1110 item 14).  Such a
        column comes back from the covariance solve with infinite variance, and
        WP-1072's rule is that a derived quantity which cannot be measured is
        *absent* rather than zero — this is that rule one rank down, and it
        reaches the tied rows as well, since a tie whose source measured
        nothing measured nothing.

        **Except where the row is a combination the data determine**
        (WP-2230).  With ``discarded``, the solve's
        :class:`~rietx.optimize.statistics.DiscardedSubspace`, and a
        ``correlation``, a row drawing on a column a discarded direction
        touched is kept when :func:`~rietx.optimize.statistics.estimable`
        says so, at the variance the pseudo-inverse gives it: a tie
        ``zero_shift = za + zb + zc`` over three columns on one discarded
        direction reports the sum's esd while each term reports none.  A
        gradient-free source still empties every row it reaches.
        """
        # C itself without a derived block; with one, each derived row is the
        # block's local Jacobian at θ chained through its inputs (WP-1804)
        jac = self.local_jacobian(theta)
        if correlation is None:
            # stays on the diagonal *vector*: this branch is the cheap one, and
            # a Pawley table's dense n×n would be tens of MB for a number that
            # never leaves the diagonal
            s = self._sigma_free_measured(theta, stderr_internal)
            with np.errstate(over="ignore", invalid="ignore"):
                var = np.asarray(jac.multiply(jac) @ (s * s)).ravel()
        else:
            cov = self._cov_free(theta, stderr_internal, correlation)
            with np.errstate(over="ignore", invalid="ignore"):
                var = np.asarray(jac.multiply(jac @ cov).sum(axis=1)).ravel()
        var = np.maximum(var, 0.0)
        # rows with any free source, read off the declared reach: a derived
        # row whose Jacobian is zero at this θ still has its sources
        touched = np.diff(self._reach.indptr) > 0
        blind = self.unmeasured_rows(theta, stderr_internal)
        kept = np.zeros_like(blind)
        if discarded is not None and correlation is not None and blind.any():
            # only the blind rows are asked, each as its own function
            idx = np.flatnonzero(blind)
            still = self.unmeasured_functions(
                theta, stderr_internal, idx,
                sparse.identity(len(idx), format="csr"),
                correlation=correlation, discarded=discarded)
            kept[idx] = ~still
            blind = blind & ~kept
        if kept.any():
            # only those rows re-read, through the pseudo-inverse's own esds:
            # every other row keeps its bits
            cov = self._cov_free(theta, discarded.stderr, correlation)
            sub = jac[kept]
            with np.errstate(over="ignore", invalid="ignore"):
                var[kept] = np.maximum(np.asarray(
                    sub.multiply(sub @ cov).sum(axis=1)).ravel(), 0.0)
        # a propagated variance past the double range is an infinite one, and
        # absent for the same reason (WP-1463; ``_phys_sigma_free``)
        blind = blind | ~np.isfinite(var)
        return {e.path: float(np.sqrt(var[i]))
                for i, e in enumerate(self.entries) if touched[i] and not blind[i]}

    def _phys_sigma_free(self, theta: np.ndarray, stderr_internal: np.ndarray
                         ) -> np.ndarray:
        """Physical esd of each free parameter (θ-column order).

        **An esd whose variance has no double is returned as ``inf``**, the
        value every consumer already reads as unmeasured (WP-1463).  Since the
        covariance takes a tiny column's esd without forming its variance, a
        free cell of a phase whose scale sits at 1e-160 comes back with an esd
        near 1e+160 Å.  Squared in :meth:`_cov_free` that is ``inf`` again, and
        a row would then report an infinite esd where WP-1072 wants an absent
        one.  Nothing measured sits within a hundred orders of this cap.
        """
        s = np.array(stderr_internal, dtype=np.float64)
        return np.where(np.isnan(s) | (s < _SIGMA_MAX), s, np.inf)

    def _cov_free(self, theta: np.ndarray, stderr_internal: np.ndarray,
                  correlation: np.ndarray | None) -> np.ndarray:
        """Covariance of the *physical* free parameters (Cov_free).

        Diagonal from the solver's esds; off-diagonal from ``correlation``
        when given.  This is the construction :meth:`stderr_physical` uses —
        it calls this method rather than repeating it — so any block extracted
        from it carries the same Bérar-Lelann conditioning as the reported
        per-parameter esds.

        **A column the data carries no gradient in is left out of the matrix,
        not written into it** (WP-1110 item 14).
        :func:`~rietx.optimize.statistics.normal_covariance` reports such a
        direction as infinite variance, which is the true value and an
        unusable one to propagate with: every product against a zero
        coefficient — an off-diagonal correlation of exactly 0, a ``C`` row
        that does not use the column — is ``0 × inf``, a NaN, and one NaN in
        ``Cov_free`` reaches every row of ``C @ Cov_free`` that shares any
        source with it.  A rutile geometry table lost all six Ti-O bond esds
        that way while the offender was ``instrument.profile.y``, a parameter
        no bond depends on.

        So the infinite entries are zeroed here and reported through
        :meth:`unmeasured_free`, which names the columns.  A consumer marks the
        rows that *use* one absent and propagates the rest exactly — a bond
        length is not made unmeasurable by an unrelated profile term, and it is
        made unmeasurable by a coordinate that measured nothing.
        """
        s = self._sigma_free_measured(theta, stderr_internal)
        if correlation is None:
            return np.diag(s * s)
        return np.asarray(correlation, dtype=np.float64) * np.outer(s, s)

    def _sigma_free_measured(self, theta: np.ndarray, stderr_internal: np.ndarray
                             ) -> np.ndarray:
        """:meth:`_phys_sigma_free` with the unmeasured columns zeroed.

        The one place the infinities leave the arithmetic, so no consumer can
        forget: :meth:`unmeasured_free` is where they are *reported*.
        """
        s = self._phys_sigma_free(theta, stderr_internal)
        return np.where(np.isfinite(s), s, 0.0)

    def unmeasured_free(self, theta: np.ndarray, stderr_internal: np.ndarray
                        ) -> np.ndarray:
        """Boolean over the free columns: which of them measured nothing.

        A free column with no gradient anywhere in the residual comes back from
        the covariance solve with infinite variance (WP-1110 item 14).  This is
        the mask of those, in θ-column order, so a caller propagating through
        ``C`` can tell "no free source" — the all-zero ``C`` row WP-1072
        already reports as ``None`` — from "a free source that measured
        nothing", which needs the same answer for the same reason.
        """
        return ~np.isfinite(self._phys_sigma_free(theta, stderr_internal))

    def unmeasured_rows(self, theta: np.ndarray, stderr_internal: np.ndarray,
                        rows: np.ndarray | None = None, *,
                        correlation: np.ndarray | None = None,
                        discarded: DiscardedSubspace | None = None
                        ) -> np.ndarray:
        """Boolean over ``C``'s rows (or ``rows`` of it): which are unmeasured.

        A row is unmeasured when it draws on any column
        :meth:`unmeasured_free` names — the propagated variance would be
        infinite, and an infinite esd is the absent one, not a large one.
        With ``discarded`` and ``correlation``, a row whose only such sources
        are columns a discarded direction touched is measured when its
        combination is estimable (:meth:`unmeasured_functions`, WP-2230).
        """
        n = self._C.shape[0] if rows is None else len(rows)
        bad = self.unmeasured_free(theta, stderr_internal)
        if not bad.any():
            return np.zeros(n, dtype=bool)
        c = self._reach if rows is None else self._reach[rows, :]
        blind = np.asarray(abs(c) @ bad.astype(np.float64)).ravel() > 0.0
        if discarded is None or correlation is None or not blind.any():
            return blind
        idx = np.arange(n) if rows is None else np.asarray(rows)
        return self.unmeasured_functions(
            theta, stderr_internal, idx, sparse.identity(len(idx), format="csr"),
            correlation=correlation, discarded=discarded)

    def unmeasured_functions(self, theta: np.ndarray, stderr_internal: np.ndarray,
                             rows, grad, *,
                             correlation: np.ndarray | None = None,
                             discarded: DiscardedSubspace | None = None
                             ) -> np.ndarray:
        """Boolean over the functions ``grad`` (``(m, len(rows))``, each row a
        gradient over the entries ``rows``): which have no measured esd.

        One reading for a table row (``grad`` the identity) and a geometry
        row (its partials).  A function is unmeasured when its reach
        includes a column :meth:`unmeasured_free` names, read off the
        declared reach so a source whose partial happens to vanish at this θ
        still counts.  The exception is WP-2230's: with ``discarded`` and
        ``correlation``, a function whose only such sources are columns a
        discarded direction touched (none gradient-free) keeps its esd when
        :func:`~rietx.optimize.statistics.estimable` says the data
        determine it.  A function that moves one unmeasured column alone is
        that column, and stays unmeasured as the solve marked it.  One that
        moves a measured column alone is measured: a bond angle's partials
        over a cubic cell sum to exactly 0 or to a rounding, and it had an esd
        only in the second case (WP-2018).
        """
        g = grad.tocsr() if sparse.issparse(grad) else sparse.csr_matrix(grad)
        bad = self.unmeasured_free(theta, stderr_internal)
        if not bad.any():
            return np.zeros(g.shape[0], dtype=bool)
        reach = abs(g) @ abs(self._reach[np.asarray(rows), :])
        blind = np.asarray(reach @ bad.astype(np.float64)).ravel() > 0.0
        if discarded is None or correlation is None or not blind.any():
            return blind
        dead = self.unmeasured_free(theta, discarded.stderr)
        cand = blind & ~(np.asarray(reach @ dead.astype(np.float64)).ravel() > 0.0)
        if not cand.any():
            return blind
        from ..optimize.statistics import estimable

        c = (g[np.flatnonzero(cand)]
             @ self.local_jacobian(theta)[np.asarray(rows), :]).toarray()
        cov = self._cov_free(theta, discarded.stderr, correlation)
        moved = c != 0.0
        alone = (moved.sum(axis=1) == 1) & (moved & bad).any(axis=1)
        ok = estimable(c, cov, discarded.lost) & moved.any(axis=1) & ~alone
        blind[np.flatnonzero(cand)[ok]] = False
        return blind

    def physical_covariance(self, theta: np.ndarray, stderr_internal: np.ndarray,
                            correlation: np.ndarray | None,
                            paths: list[str], *,
                            discarded: DiscardedSubspace | None = None
                            ) -> np.ndarray:
        """Physical covariance sub-block for ``paths`` (free or tied entries).

        Generalises :meth:`stderr_physical` (which returns only the diagonal)
        to the full block ``Cov = C_rows · Cov_free · C_rowsᵀ``, so callers can
        propagate correlated functions of several parameters — e.g. QPA weight
        fractions from the phase scales.  A parameter that was never freed has
        an all-zero ``C`` row, hence a zero covariance row/column (no
        uncertainty), which the caller handles naturally.

        With ``discarded`` (and a ``correlation``) a column a discarded
        direction touched enters at its pseudo-inverse esd rather than as
        zero (WP-2230).  That block is only meaningful for a function the
        data determine, so a caller pairs it with
        :meth:`unmeasured_functions` and quotes nothing else from it.
        """
        rows = [self._paths[p] for p in paths]
        if not self._free_idx:
            return np.zeros((len(paths), len(paths)), dtype=np.float64)
        if discarded is not None and correlation is not None:
            stderr_internal = discarded.stderr
        cov_free = self._cov_free(theta, stderr_internal, correlation)
        c_rows = self.local_jacobian(theta)[rows, :].toarray()
        return c_rows @ cov_free @ c_rows.T

    def apply_to_models(self, structure: Structure, instrument: Instrument,
                        stderr: dict[str, float] | None = None) -> None:
        """Write current table values back into (copies of) the pydantic models.

        With ``stderr`` (a path → esd map, e.g. from
        :meth:`stderr_physical`) every parameter touched here also gets its
        ``stderr`` set — to ``None`` where the map has no entry, so a stale
        esd from an earlier stage can never survive.  That is what lets the
        CIF exporter write standard uncertainties.

        **A computed row past its own limits is written at the limit it crossed**
        (:meth:`model_values`).  A ``Parameter`` validates its bounds, so the
        model cannot hold the value a tie or a formula gives there.  This table
        and the result's rows keep it, and ``PARAMETRIC_OUT_OF_RANGE`` names
        it, so a fit that ends there finishes (WP-1325 for a joint fit's
        equations, WP-2156 for every computed row).  An edit that would put a
        row there is refused by its verb, before this is called
        (:meth:`refuse_past_limits`).

        **A row the package places is written at the answer, and the side of
        its limit that the solve crossed is opened** (:meth:`crossed_limits`).
        A later write from this table that finds the row inside again gives the
        limit back.  Any other row past its limits is refused here.
        """
        self._refresh_moment_components()
        self._refresh_derived()
        values = self.model_values()
        crossed = {e.path: e for e in self.crossed_limits()}
        #: Every (parameter, path) the walk below reaches, written only once the
        #: walk is complete.  **The write is all-or-nothing**: the bound refusal
        #: under ``_write`` raises part-way through a tree of hundreds of
        #: parameters, and assigning as we go left ``structure`` holding some of
        #: the stage's answer and some of the previous one — a model nothing
        #: reports as damaged.  Assignment order is unchanged, and no parent
        #: model is revalidated by a write to a ``Parameter``, so deferring the
        #: writes cannot change what any of them sees.
        pending: list[tuple[Parameter, str]] = []

        def put(p: Parameter, path: str) -> None:
            pending.append((p, path))

        def put_row(p: Parameter, path: str) -> None:
            # the registration's own exception, asked of the same predicate
            if not _bank_absent(instrument, path):
                put(p, path)

        def _refuse(path: str, exc: Exception | None = None):
            # A row the solver's box holds, so none is expected here.  Named,
            # where pydantic's own error names no path (``ValueError``, which
            # a ``ValidationError`` is too).
            raise ValueError(
                self._breaks_its_bounds(self.entries[self._paths[path]])) from exc

        def _write(p: Parameter, path: str) -> None:
            before = p.value
            if (e := crossed.get(path)) is not None:
                p.min = -math.inf if e.value < e.lo else e.lo
                p.max = math.inf if e.value > e.hi else e.hi
                self._opened.add(path)
            try:
                p.value = values[path]
            except ValidationError as exc:
                _refuse(path, exc)
            if path in self._opened and path not in crossed:
                e = self.entries[self._paths[path]]
                p.min, p.max = e.lo, e.hi
                self._opened.discard(path)
            if stderr is not None:
                # an esd belongs to the value the table holds, so a model
                # that holds a limit instead gets none
                p.stderr = (stderr.get(path) if values[path]
                            == self.entries[self._paths[path]].value else None)
            # A size refined on a bank is K/L, and the parameter says so: the
            # unit the table registered it in goes back with the value, so the
            # model a bank fit returns is refused on a scan rather than read
            # there as degrees (#1548's follow-up, ruled 2026-11-26).  Each
            # arm registers its own unit, so the same relabel runs both ways:
            # a scan fit that started a size at zero in K/L (the scan's
            # refusal offers zero as the remedy) comes back in degrees.
            # **Only a size that was zero is relabelled**, since zero is no
            # width in any unit: a non-zero size stored in degrees is the
            # caller's contradiction, left as stored for compile_tof_model to
            # refuse, never a label this table corrects in silence.
            if path.rpartition(".")[2] in BANK_SIZE_UNITS:
                unit = self._units.get(path)
                if unit is not None and p.unit != unit and before == 0.0:
                    p.unit = unit

        self._walk_model_parameters(structure, instrument, put, put_row)
        # the walk is over.  Check every value against the schema *before*
        # assigning any of them, so the refusal below leaves the models exactly
        # as it found them; the assignment pass keeps the guard as a backstop
        # for anything the check does not model.
        for p, path in pending:
            if path not in crossed and not (p.min <= values[path] <= p.max):
                _refuse(path)
        for p, path in pending:
            _write(p, path)
        # a Z body's template is the record of its internals, Z(ζ) − c₀
        # (WP-1814), written after them and before any other body field, since
        # an assignment re-runs the body's validator, which compares the two
        for bbase in self._zmatrix_bodies:
            ip, b = (int(t) for t in bbase.split(".")[1::2][:2])
            rb = structure.phases[ip].rigid_bodies[b]
            rb.template = zmatrix_template(rb.zmatrix, rb.zmatrix_origin)
        # a body's orientation record: R₀ as the commit composed it, which is
        # the record itself, since a commit leaves δω = 0 (WP-1805).  A value
        # set by hand and not committed (``set_values``, a series carry) is a
        # pose Exp(δω)·R₀ not yet composed, written as the pose it describes
        for bbase, _, block in self._bodies:
            ip, b = (int(t) for t in bbase.split(".")[1::2][:2])
            q = block.orientation([values[p] for p in block.rotation_paths(bbase)])
            structure.phases[ip].rigid_bodies[b].orientation = tuple(
                float(v) for v in np.asarray(q))
            # its torsions' records the same way (WP-1808): φ₀ + δφ, which is
            # φ₀ wherever a commit left δφ = 0
            angles = block.angles([values[p] for p in self._anchored_torsions[bbase]])
            for torsion, angle in zip(structure.phases[ip].rigid_bodies[b].torsions,
                                      angles, strict=True):
                torsion.angle = float(angle)

    def _walk_model_parameters(self, structure: Structure, instrument: Instrument,
                               put, put_row, *, create_absent: bool = True) -> None:
        """Hand every ``(Parameter, path)`` the models hold to ``put``.

        The one walk from a table path to the model field it reads, shared by
        :meth:`apply_to_models` (values) and :meth:`model_parameters` (the
        refine setting, WP-2341), so the two cannot disagree about where a
        path lives.  ``put_row`` takes the rows a time-of-flight bank does
        not register.  ``create_absent`` inserts a texture term the block
        left out; without it such a term is not handed on.
        """
        for ip, phase in enumerate(structure.phases):
            base = f"phases.{ip}"
            for name in ("a", "b", "c", "alpha", "beta", "gamma"):
                put(getattr(phase.cell, name), f"{base}.cell.{name}")
            if phase.parent_cell is not None:
                for name in ("a", "b", "c", "alpha", "beta", "gamma"):
                    put(getattr(phase.parent_cell.cell, name),
                        f"{base}.parent_cell.cell.{name}")
                for j, p in enumerate(phase.parent_cell.strain):
                    put(p, f"{base}.parent_cell.strain.{j}")
            put(phase.scale, f"{base}.scale")
            for path, p, _rule in component_parameters(base, phase):
                put(p, path)
            if phase.extinction is not None:
                put(phase.extinction, f"{base}.extinction")
            if phase.preferred_orientation is not None:
                put(phase.preferred_orientation.r, f"{base}.preferred_orientation.r")
            if phase.texture is not None:
                # a term the block left out gains its entry here, at the value
                # the table holds, so a refined term is never dropped
                prefix = f"{base}.texture."
                for e in self.entries:
                    if e.path.startswith(prefix):
                        name = e.path[len(prefix):]
                        if not create_absent and name not in phase.texture.coefficients:
                            continue
                        put(phase.texture.coefficients.setdefault(
                            name, Parameter(value=0.0)), e.path)
            put(phase.lor_size, f"{base}.lor_size")
            put(phase.lor_strain, f"{base}.lor_strain")
            put(phase.gauss_size, f"{base}.gauss_size")
            put(phase.gauss_strain, f"{base}.gauss_strain")
            for j, eq in enumerate(phase.peak_equations):
                for name, p in eq.coefficients.items():
                    put(p, f"{base}.peak_equations.{j}.{name}")
            if phase.magnetic_symmetry is not None:
                put(phase.magnetic_lor_size, f"{base}.magnetic_lor_size")
                put(phase.magnetic_lor_strain, f"{base}.magnetic_lor_strain")
            if phase.microstrain is not None:
                for name in S_NAMES:
                    put(getattr(phase.microstrain, name), f"{base}.microstrain.{name}")
            for b, body in enumerate(phase.rigid_bodies):
                for c in ("x", "y", "z"):
                    put(getattr(body.origin, c), f"{base}.rigid_bodies.{b}.origin.{c}")
                # the Z-matrix internals (WP-1814), absolute entries; the
                # template they build is rewritten once every value is written
                for k, line in enumerate(body.zmatrix):
                    for name, p in line.internals():
                        put(p, f"{base}.rigid_bodies.{b}.zmatrix.{k}.{name}")
            if phase.distortion_modes is not None:
                # the amplitudes; the coordinates they derive are written with
                # the atoms below, from their rows
                for m, mode in enumerate(phase.distortion_modes.modes):
                    put(mode.amplitude, f"{base}.distortion_modes.modes.{m}.amplitude")
            for site, atom in zip(_atom_paths.bases(ip, phase.atoms), phase.atoms,
                                  strict=True):
                # coordinates too — without this, refined positions vanish at
                # the next stage's recompile (models feed compile_phase_sites)
                for name in ("x", "y", "z", "occ", "biso"):
                    put(getattr(atom, name), f"{site}.{name}")
                if atom.aniso is not None:
                    for name in U_NAMES:
                        put(getattr(atom.aniso, name), f"{site}.{name}")
                if atom.moment is not None:
                    # derived from the DOFs above, never refined directly; the
                    # esd map has no entry for them, so ``stderr`` is cleared
                    # rather than left holding a previous stage's number
                    for name in MOMENT_COMPONENTS:
                        put(getattr(atom.moment, name), f"{site}.moment.{name}")
        put_row(instrument.zero_shift, "instrument.zero_shift")
        put(instrument.source.polarization, "instrument.polarization")
        # The mirror of ``_collect_instrument``'s source branch: a
        # ``TOFSource`` has no ``lines`` and no ``wavelength_parameters``, and
        # ``tof_source_parameters`` is the one list both walk.
        tof_pairs = tof_source_parameters(instrument.source)
        for sub, cp in tof_pairs:
            put(cp, f"instrument.source.{sub}")
        if not tof_pairs:
            for il, line in enumerate(instrument.source.lines):
                put(line.weight, f"instrument.source.lines.{il}.weight")
            # …and the wavelength through ``wavelength_parameters``, never
            # through ``lines``: a neutron source's ``lines`` is a *property*
            # that builds a fresh EmissionLine per access, so a write there
            # lands on a throwaway and the refined λ is silently lost at the
            # next recompile — exactly the half-wired-parameter failure this
            # file's docstring warns about.
            for il, wl in enumerate(instrument.source.wavelength_parameters):
                put(wl, f"instrument.source.lines.{il}.wavelength")
        for name in ("sample_displacement", "sample_transparency",
                     "axial_sl", "axial_hl", *CAPILLARY_OFFSETS):
            put_row(getattr(instrument.geometry, name),
                    f"instrument.geometry.{name}")
        for sub, cp in roughness_parameters(instrument.geometry.surface_roughness):
            put(cp, f"instrument.geometry.surface_roughness.{sub}")
        for name in ("u", "v", "w", "x", "y"):
            put_row(getattr(instrument.profile, name), f"instrument.profile.{name}")
        for name, cp in box_parameters(instrument.profile):
            put_row(cp, f"instrument.profile.{name}")
        for sub, cp in background_parameters(instrument.background):
            put(cp, f"instrument.background.{sub}")
        # the other half of the pair the helper exists for (see
        # extra_component_parameters): registered in _collect_instrument and
        # written back here, or a refined hump silently reverts at the next
        # stage's recompile
        for sub, cp in extra_component_parameters(instrument.extra_components):
            put(cp, f"instrument.extra_components.{sub}")
        for j, eq in enumerate(instrument.peak_equations):
            for name, p in eq.coefficients.items():
                put(p, f"instrument.peak_equations.{j}.{name}")
