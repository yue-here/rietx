"""Joint parameter bookkeeping (WP-0308).

A joint refinement fits one **shared** :class:`~rietx.schemas.structure.Structure`
against several patterns, each measured on its **own**
:class:`~rietx.schemas.instrument.Instrument` (different wavelength, geometry,
resolution, background).  Physically the split is instrument-vs-sample: the
crystal (cell, coordinates, occupancies, ADPs, size/strain, extinction)
is one object seen by every pattern, while the instrument, the per-pattern
scale (incident flux × illuminated volume) and the preferred orientation (how
the powder sits in its holder) differ.

:class:`MultiParameterTable` owns one ordinary :class:`ParameterTable` per
pattern — so each keeps its crystal-system cell ties, Wyckoff DOFs and
bounds unchanged — and threads a single combined free vector θ through them
with a column map that folds *shared* columns onto one shared combined column
(fed to every pattern's model) while giving *per-pattern* columns their own.
The stacked residual/Jacobian in
:func:`~rietx.optimize.least_squares.run_multi_least_squares` scatters each
pattern's block through this map.

Per-pattern parameters are named with a ``pattern.{h}.`` scope
(``pattern.0.instrument.zero_shift``, ``pattern.1.phases.0.scale``); shared parameters
keep their bare path (``phases.0.cell.a``).  A turn-on glob frees a parameter
when it matches either form, so every existing single-pattern plan
(``phases.*.scale``, ``instrument.background.*``) frees *all* patterns' copies
unchanged, while a scoped glob (``pattern.1.*``) targets one.
"""

from __future__ import annotations

import copy
import fnmatch
import math
import re
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field

import numpy as np
from pydantic import BaseModel

from .. import _atom_paths
from ..schemas.common import Parameter, refuse_retired_scope
from ..schemas.instrument import Instrument
from ..schemas.parametric import CoordinateTable, ParametricEquation
from ..schemas.params import TieSpec
from ..schemas.structure import (
    BANK_SIZE_UNITS,
    SCAN_SIZE_UNITS,
    Atom,
    Phase,
    Structure,
    ValueRestraint,
)
from .expression import (
    RESERVED,
    Expression,
    ExpressionError,
    names_in,
    reading,
    variable_remedy,
)
from .parametric import (
    GlobExpansion,
    ResolvedParametric,
    expand_glob,
    is_glob,
    least_squares_start,
    resolve_parametric,
    subset_of,
)
from .vector import (
    AffineTie,
    ParameterTable,
    _follows_not_held,
    _is_wavelength,
    _tie_text,
    check_wavelength_freedom,
    is_literal_path,
    is_variable_path,
    landed,
    linked_patterns,
    unknown_paths_among,
    wavelength_pin_sets,
)


def _unscoped(path: str) -> str:
    """A combined path with any ``pattern.{h}.`` scope removed.

    Shared paths arrive bare and come back unchanged, so this is the inverse of
    :meth:`MultiParameterTable._canonical` for exactly the cases that have one.
    """
    if path.startswith("pattern."):
        return path.split(".", 2)[2]
    return path


#: Sample **size** terms and the power of λ each carries — the whole of what
#: WP-1131 found wrong with the sharing map, written as data so a new size term
#: joins it in one line.  ``lor_size`` is a FWHM coefficient and goes as λ
#: (Scherrer, ``(180/π)·K·λ/L``); ``gauss_size`` is a *variance* coefficient and
#: goes as λ².  Everything else a phase shares — strain (both), Stephens Λ(hkl),
#: extinction, cell, coordinates, ADPs — is λ-free and stays shared as
#: it always was, which is what makes the strain control of WP-1131 § Finding 2
#: bit-identical across this change.
#: ``magnetic_lor_size`` (WP-1343) joins in that one line and carries λ¹ for
#: exactly the reason ``lor_size`` does: it is the same Scherrer coefficient
#: (180/π)·K·λ/L with the *magnetic coherence length* in place of the
#: crystallite size, so one magnetic domain needs coefficients in the ratio
#: λ₂/λ₁ across two patterns.  Its strain partner is λ-free and is absent
#: here, as both nuclear strain terms are.
SIZE_LAMBDA_POWER = {"lor_size": 1.0, "gauss_size": 2.0,
                     "magnetic_lor_size": 1.0}

#: Size terms that a phase carries only when it declares a magnetic structure:
#: ``ParameterTable`` registers them nowhere else, so a sharing factor for one
#: of these on a non-magnetic phase would be a conversion for a column no
#: table holds.  The guard below reads this rather than the term's spelling.
MAGNETIC_SIZE_TERMS = frozenset({"magnetic_lor_size"})


def _phase_carries(phase, term: str) -> bool:
    """Whether ``phase`` has the size term ``term`` at all (WP-1343)."""
    return term not in MAGNETIC_SIZE_TERMS or phase.magnetic_symmetry is not None


def _heaviest_line(lines) -> float | None:
    """The λ of the heaviest of ``(λ, weight)`` pairs, or ``None`` for none.

    The first of equal weights, and a line of no wavelength is no line.
    """
    lines = [(lam, weight) for lam, weight in lines if lam > 0.0]
    return max(lines, key=lambda line: line[1])[0] if lines else None


def _main_wavelength(source) -> float | None:
    """The λ a size coefficient is read at: the source's main line (Å).

    A size coefficient is (180/π)·K·λ/L and one phase holds one of them,
    whatever number of lines the source has.  The width the data show is the
    width of the line that carries the intensity, so λ is that line's: the
    **heaviest**, as TOPAS's reserved ``Lam`` is the λ of the line with the
    largest ``la``.  For a Kα doublet it is Kα1.  ``None`` where the source
    declares no line, as a time-of-flight bank does (T-5): every d is measured
    at its own λ = 2d·sinθ_bank.

    Until WP-1131's log of 2026-12-26 it was the longest line, which read a
    size 0.25 % long on Cu Kα and 16 % long on a Cu tube with a declared trace
    of Co Kα.

    :func:`~rietx.optimize.least_squares._main_line_wavelength` is the same
    choice for a compiled model, since the sharing map has to answer before
    anything is compiled; both ask :func:`_heaviest_line`.
    """
    return _heaviest_line((line.wavelength.value, line.weight.value) for line
                          in getattr(source, "lines", None) or ())


#: The bank calibration term whose scale is the cell's: TOF = DIFC·d + …,
#: so DIFC·(1 + ε) against d/(1 + ε) leaves every DIFC·d position unchanged.
DIFC_PATH = "instrument.source.difc"


def _is_cell_length(path: str) -> bool:
    return ".cell." in path and path.rsplit(".", 1)[-1] in ("a", "b", "c")


def _metric_paths(k: int) -> tuple[str, str]:
    """The path prefixes that set phase ``k``'s d scale: its cell, or a parent's."""
    return (f"phases.{k}.cell.", f"phases.{k}.parent_cell.")


def _moves_d_scale(tail: str) -> bool:
    """Whether the unscoped path ``tail`` moves a phase's d scale: a length of
    its cell, or any row of a parent cell it is derived from."""
    parts = tail.split(".")
    if len(parts) < 4 or parts[0] != "phases":
        return False
    return parts[2] == "parent_cell" or (parts[2] == "cell" and _is_cell_length(tail))


def _metric_free(moving: set[str], h: int, k: int) -> bool:
    """Whether a path that can move changes phase ``k``'s d scale in pattern ``h``.

    ``moving`` is the table's :attr:`MultiParameterTable.moving_paths`, the
    free rows and the rows tied to them: a cell length moved only through a
    tie (to a variable, say) moves the scale as a free one does.  A shared
    path arrives bare and moves it in every pattern; a per-pattern one
    arrives as ``pattern.{h}.…`` and moves it in that one only.
    """
    prefixes = _metric_paths(k)
    scoped = f"pattern.{h}."
    for p in moving:
        if p.startswith("pattern.") and not p.startswith(scoped):
            continue
        tail = _unscoped(p)
        if tail.startswith(prefixes) and _moves_d_scale(tail):
            return True
    return False


def _metric_held(table: ParameterTable, k: int) -> bool:
    """Whether phase ``k``'s cell lengths are **held** in ``table``: its d scale is known.

    Every cell-length row is fixed, and none is set from outside the cell: a
    tie to anything but the phase's own cell (a cubic b ← a stays inside it),
    or a derived block's output (a parent cell, a formula), leaves the scale to
    something else, which this function does not chase and so does not count.
    A row that can move (:attr:`ParameterTable.moving_paths`, so a row moved
    through a tie as well as a free one) is not held.
    """
    own = f"phases.{k}.cell."
    derived = {p for block in table.derived for p in block.outputs}
    moving = set(table.moving_paths)
    rows = [e for e in table.entries
            if e.path.startswith(own) and _is_cell_length(e.path)]
    if not rows:
        return False
    for e in rows:
        if e.path in moving or e.path in derived:
            return False
        if e.tie is not None and not all(src.startswith(own) for src, _ in e.tie.terms):
            return False
    return True


def _driving_columns(mtable: "MultiParameterTable", h: int, k: int) -> list[str]:
    """The free columns of pattern ``h``'s table that move phase ``k``'s d scale,
    named as :attr:`MultiParameterTable.free_paths` names them.

    A cell length moved through a tie has no column of its own: the column is
    the one it follows, which may move another phase's cell as well.
    """
    prefixes = _metric_paths(k)
    out = []
    for col, reached in mtable.tables[h].column_reach().items():
        if any(q.startswith(prefixes) and _moves_d_scale(q) for q in reached):
            out.append(col if mtable.sharing.is_shared(col) else f"pattern.{h}.{col}")
    return out


def _present(mtable: "MultiParameterTable", free: set[str], h: int, k: int) -> bool:
    """Whether phase ``k`` contributes to pattern ``h``: a non-zero or a free scale.

    A joint fit of a standard and a sample lists every phase in every
    pattern and holds the absent one's scale at zero.
    """
    phase = mtable.structures[h].phases[k]
    return (phase.scale.value != 0.0 or f"pattern.{h}.phases.{k}.scale" in free
            or f"phases.{k}.scale" in free)


def check_calibration_freedom(mtable: "MultiParameterTable",
                              combined_paths: list[str], *,
                              cell_shared: bool = True,
                              moving: set[str] | None = None) -> None:
    """Refuse a bank DIFC free when nothing in the fit holds its d scale (T-5b).

    The time-of-flight form of :func:`~rietx.params.vector.check_wavelength_freedom`.
    A bank measures TOF = DIFC·d + DIFA·d² + TZERO + DIFB/d, so on one bank
    DIFC and the d scale of every phase it sees enter as one product:
    DIFC·(1 + ε) against d/(1 + ε) leaves every position unchanged.  The scale
    is **pinned** in a bank by anything there whose d spacings are known:

    * a held DIFC, or
    * a phase present in the bank whose cell is held (a certified standard),
      whose peaks then measure the DIFC, as in a single-bank calibration.

    A free cell shared across patterns carries a pinned scale to every bank
    that phase appears in, and that bank's DIFC is then measurable against it.
    A constant-wavelength scan pins the phases it sees, because its own scale
    is pinned: its λ is held, or ``check_wavelength_freedom`` admitted it free
    against a held λ it is linked to (WP-2148).

    **The rule:** link each bank's DIFC to the free cell of every phase present
    in it (one DIFC column when the DIFC is shared, one cell column per phase
    when the cell is shared, else per pattern).  A set of linked columns that
    reaches no pinned bank and no scan can be scaled together, DIFCs by
    1/(1 + ε) and cells by 1 + ε, with every position unchanged: an exactly
    flat direction, refused by name.  Any other free DIFC is a measurement.

    Across N banks of one specimen sharing one cell, with no standard, this is
    the N − 1 rule: "allowing all diffractometer constants, except that of the
    highest-angle detectors, to vary simultaneously with the lattice
    parameters" (McCusker et al. 1999, *J. Appl. Cryst.* 32, 36, p. 45).  With
    a standard's cell held, every DIFC of a bank that sees the standard is
    free to refine beside a sample's free cell, the standard-plus-sample joint
    fit.  DIFA and DIFB break the flat direction only through the curvature of
    the calibration, which is the near-flat direction this rule exists to keep
    out of an answer, so only DIFC is counted; TZERO is an offset and no scale,
    and every bank may free one.  A phase whose cell is set by a derived block
    is neither a pin nor a link here.  One whose cell follows a tie is a link
    through the free column it follows, and two phases whose cells follow one
    column are one cell column.

    ``moving`` is the set of paths the fit can move, scoped as
    ``combined_paths`` is (:attr:`MultiParameterTable.moving_paths`): the free
    columns and the rows tied to them.  A DIFC or a cell length that moves only
    through a tie is as free here as one a column names, and read as held it
    would pin a scale that is moving.  It defaults to ``combined_paths``.
    """
    kinds = [ins.source.kind for ins in mtable.instruments]
    banks = [h for h, k in enumerate(kinds) if k == "neutron_tof"]
    if not banks:
        return
    free = set(combined_paths) if moving is None else set(moving)
    # what ``_metric_free`` counts below: a free cell length, or a free parent
    # cell, which moves a subgroup phase's d scale as its own cell would
    if not any(_moves_d_scale(_unscoped(p)) for p in free):
        return
    difc_shared = mtable.sharing.is_shared(DIFC_PATH)

    def difc_free(h: int) -> bool:
        return (DIFC_PATH in free and difc_shared) or f"pattern.{h}.{DIFC_PATH}" in free

    free_banks = [h for h in banks if difc_free(h)]
    if not free_banks:
        return

    parent: dict[tuple, tuple] = {}

    def find(x: tuple) -> tuple:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: tuple, b: tuple) -> None:
        parent[find(a)] = find(b)

    pinned = ("pinned",)

    def difc_col(h: int) -> tuple:
        return ("difc",) if difc_shared else ("difc", h)

    def cell_col(h: int, k: int) -> tuple:
        return ("cell", k) if cell_shared else ("cell", h, k)

    free_cells: set[tuple] = set()
    # phases whose d scales one free column moves together (a cell tied to
    # another phase's, or both to one variable) are one cell column
    driven: dict[str, list[tuple]] = {}
    for h, kind in enumerate(kinds):
        bank_h = kind == "neutron_tof"
        if bank_h and not difc_free(h):
            union(difc_col(h), pinned)
        for k in range(len(mtable.structures[h].phases)):
            if not _present(mtable, free, h, k):
                continue
            if _metric_free(free, h, k):
                free_cells.add(cell_col(h, k))
                union(cell_col(h, k), difc_col(h) if bank_h else pinned)
                for col in _driving_columns(mtable, h, k):
                    driven.setdefault(col, []).append(cell_col(h, k))
            elif bank_h and _metric_held(mtable.tables[h], k):
                union(difc_col(h), pinned)

    for nodes in driven.values():
        for node in nodes[1:]:
            union(nodes[0], node)

    root_pinned = find(pinned)
    flat = [h for h in free_banks if find(difc_col(h)) != root_pinned
            and any(find(c) == find(difc_col(h)) for c in free_cells)]
    if not flat:
        return
    names = {k: mtable.structures[0].phases[k].name or f"phase {k}"
             for c in free_cells for k in [c[-1]]
             if any(find(c) == find(difc_col(h)) for h in flat)}
    standard = ("or include a phase with a held cell (a certified standard) in "
                "one of these banks")
    if not cell_shared:
        raise ValueError(
            f"pattern.{flat[0]}.{DIFC_PATH} cannot vary while the cell is "
            f"per-pattern and free: TOF = DIFC·d, so a bank's DIFC beside its "
            f"own free cell is one product, an exactly flat direction. Share the "
            f"cell (SharingMap's default does), hold the DIFC, {standard}")
    angles = {h: mtable.instruments[h].source.two_theta_bank_deg for h in banks}
    ref = max(flat, key=lambda h: angles[h])
    if len(flat) == len(banks) and len(banks) == len(kinds):
        raise ValueError(
            f"{len(free_banks)} of {len(banks)} bank DIFCs are free beside a free "
            f"cell; hold one. TOF = DIFC·d, so scaling every DIFC and the cell "
            f"together leaves every position unchanged: across banks sharing one "
            f"cell, one held DIFC pins the scale and the other N − 1 are measurable "
            f"against it. Hold pattern.{ref}.{DIFC_PATH} (the highest-angle bank, "
            f"2θ = {angles[ref]:g}°, least sensitive to the sample position: "
            f"McCusker et al. 1999, p. 45) and leave the others free, hold the "
            f"cell, {standard}.")
    paths = ", ".join(f"pattern.{h}.{DIFC_PATH}" for h in flat)
    raise ValueError(
        f"{paths} {'is' if len(flat) == 1 else 'are'} free beside the free cell "
        f"of {', '.join(sorted(names.values()))}, and no held DIFC, held cell or "
        f"held-wavelength scan shares a phase with "
        f"{'that bank' if len(flat) == 1 else 'those banks'}: TOF = DIFC·d, so "
        f"scaling {'it' if len(flat) == 1 else 'them'} and that cell together "
        f"leaves every position unchanged. Hold pattern.{ref}.{DIFC_PATH}, hold the "
        f"cell, {standard}.")


def size_value_scales(structure: Structure, instruments: list[Instrument],
                      sharing: "SharingMap") -> list[dict[str, float]]:
    """Per-pattern factors that turn a shared size column into one specimen.

    One entry per pattern, each mapping a size path to the factor between
    **that pattern's** coefficient and the shared column's.  On a list of scans
    the column is carried in pattern 0's wavelength (so pattern 0's map is
    empty and its numbers are unchanged, and a reader of
    ``phases.0.lor_size`` is reading the coefficient at λ₀).  When a
    time-of-flight bank is listed the column is a bank's K/L in Å⁻¹
    whichever pattern comes first, and :func:`_mixed_size_scales` builds the
    map.

    **The physics, and why the Scherrer constant is not in it** (WP-1131).  A
    size coefficient is (180/π)·K·λ/L, so for one crystallite size L two
    patterns need coefficients in the ratio λ₂/λ₁ — K and the degree
    conversion cancel, which is why sharing a size across wavelengths is
    provably wrong whatever convention K follows, and why the fix needs no
    convention at all.  Microstrain is 2·(Δd/d)·tanθ with no λ in it, so it
    stays one number and is not listed here.

    Empty maps (⇒ the pre-WP-1131 behaviour, bit for bit) in three cases, and
    each is the honest answer rather than a fallback: **one** pattern, where
    there is nothing to normalise; a source with **no declared line**, where
    there is no λ to normalise by; and equal wavelengths, where every factor is
    exactly 1.0 — which is every joint fit that existed before this change.
    """
    banks = [getattr(ins.source, "kind", None) == "neutron_tof" for ins in instruments]
    if any(banks):
        return _mixed_size_scales(structure, instruments, sharing, banks)
    lams = [_main_wavelength(ins.source) for ins in instruments]
    if len(lams) < 2 or any(lam is None for lam in lams):
        return [{} for _ in instruments]
    ref = lams[0]
    scales: list[dict[str, float]] = []
    for lam in lams:
        ratio = lam / ref
        one: dict[str, float] = {}
        if ratio != 1.0:
            for ip, ph in enumerate(structure.phases):
                for term, power in SIZE_LAMBDA_POWER.items():
                    if not _phase_carries(ph, term):
                        continue
                    path = f"phases.{ip}.{term}"
                    if sharing.is_shared(path):
                        one[path] = ratio ** power
        scales.append(one)
    return scales


#: The two preferred-orientation blocks of a phase, March-Dollase and spherical
#: harmonics: per pattern by default, since they describe the powder in its
#: mount (ruled by Yue 2026-12-22, WP-2003).
_ORIENTATION = re.compile(r"phases\.\d+\.(?:preferred_orientation|texture)(?:\.|$)")


def size_unit(instrument: Instrument) -> float | None:
    """One size coefficient's unit, per specimen K/L in Å⁻¹ (T-5c).

    A time-of-flight bank holds ``lor_size`` as K/L in Å⁻¹ (T-3c,
    :func:`~rietx.model.forward_tof.sample_broadening_terms`): 1.  A
    constant-wavelength pattern holds (180/π)·K·λ/L in degrees (WP-1131): its
    unit is (180/π)·λ, at the source's main line.  ``None`` for a source
    with no declared line, which has no unit to convert by.
    """
    if getattr(instrument.source, "kind", None) == "neutron_tof":
        return 1.0
    lam = _main_wavelength(instrument.source)
    return None if lam is None else math.degrees(lam)


def _mixed_size_scales(structure, instruments, sharing, banks) -> list[dict[str, float]]:
    """:func:`size_value_scales` for a list holding a time-of-flight bank (T-5c).

    WP-1131's map with each pattern's own unit: the factor between pattern
    h's coefficient and the shared column is u_h^p with :func:`size_unit`'s u
    and ``SIZE_LAMBDA_POWER``'s p.  The column is a **bank's** unit, K/L in
    Å⁻¹, whichever pattern is listed first (#2018 round 2): a bank's copy
    is the column and a scan's at λ carries it times (180/π)·λ.  Pattern 0's
    unit, the scan-only rule, would make the printed number depend on the list
    order, about 88× at λ = 1.54 Å.  Every bank alone (all units 1) needs no
    factor, nor does a source without a line, whose size the column cannot
    convert (the pre-T-5 empty answer).
    """
    if all(banks):
        return [{} for _ in instruments]
    units = [size_unit(ins) for ins in instruments]
    if any(u is None for u in units):
        return [{} for _ in instruments]
    scales: list[dict[str, float]] = []
    for u in units:
        ratio = u            # over a bank's unit, which is 1
        one: dict[str, float] = {}
        if ratio != 1.0:
            for ip, ph in enumerate(structure.phases):
                for term, power in SIZE_LAMBDA_POWER.items():
                    if not _phase_carries(ph, term):
                        continue
                    path = f"phases.{ip}.{term}"
                    if sharing.is_shared(path):
                        one[path] = ratio ** power
        scales.append(one)
    return scales


def _name_size_units(start: Structure, structures: list[Structure],
                     instruments: list[Instrument],
                     scales: list[dict[str, float]]) -> None:
    """Each copy's shared size in its own pattern's unit **name** (T-5c).

    :func:`_mixed_size_scales` puts a shared ``lor_size``/``gauss_size`` into
    each pattern's unit by value; since #1942 the parameter also states its
    unit (``deg`` on a scan, ``1/A`` on a bank), and each compiler refuses a
    non-zero size stated in the other arm's.  So the copies a scaled path
    reaches take their own arm's name.  The column is a bank's unit whenever
    a bank is listed, and pattern 0's on a list of scans, so the
    caller states it in that unit: where the start says otherwise (non-zero),
    nothing is renamed, and the first pattern of the other arm refuses it by
    name with the conversion, the single fit's message.
    """
    scaled = sorted(set().union(*(set(sc) for sc in scales)))
    if not scaled:
        return
    arms = [BANK_SIZE_UNITS if getattr(ins.source, "kind", None) == "neutron_tof"
            else SCAN_SIZE_UNITS for ins in instruments]
    column = BANK_SIZE_UNITS if BANK_SIZE_UNITS in arms else arms[0]
    for path in scaled:
        _, ip, term = path.split(".")
        if term not in BANK_SIZE_UNITS:
            continue
        stated = getattr(start.phases[int(ip)], term)
        if stated.value != 0.0 and stated.unit != column[term]:
            continue
        for struct, arm in zip(structures, arms, strict=True):
            getattr(struct.phases[int(ip)], term).unit = arm[term]


@dataclass
class SharingMap:
    """Which parameter paths are shared across patterns vs. per-pattern.

    Default rule: a path is **per-pattern** iff it starts with ``instrument.``,
    ends with ``.scale`` or is a preferred orientation
    (``phases.N.preferred_orientation.*``, ``phases.N.texture.*``); everything
    else (cell, coordinates, occupancies, ADPs, size/strain, extinction) is
    **shared** — one specimen, one crystal.  Orientation is the mount's: the
    same powder sits differently in a flat plate and in a capillary, and an
    X-ray and a neutron pattern always come from two mounts.  GSAS-II, FullProf
    and TOPAS keep it per pattern too (``docs/practice.md``).
    ``per_histogram`` / ``shared`` are override glob
    lists (fnmatch on the bare unscoped path, no brackets), checked in that
    order before the default, so a caller can e.g. pool the orientation of
    patterns taken on one mount
    (``shared=["phases.*.preferred_orientation.*"]``)
    or tie a sample-displacement across mounts.
    """

    per_histogram: list[str] = field(default_factory=list)
    shared: list[str] = field(default_factory=list)

    def is_shared(self, path: str) -> bool:
        """Whether the parameter dot-path ``path`` is one value for every
        pattern, rather than one per pattern."""
        if any(fnmatch.fnmatchcase(path, g) for g in self.per_histogram):
            return False
        if any(fnmatch.fnmatchcase(path, g) for g in self.shared):
            return True
        return not (path.startswith("instrument.") or path.endswith(".scale")
                    or _ORIENTATION.match(path))


def row_shared(sharing: SharingMap, entry) -> bool:
    """Whether a table entry is one column of the joint fit, or a row per
    pattern.

    An entry is shared when its own path is, and a **tied** one also needs
    every source of its tie shared: ``u11`` of an anisotropic site is a
    follower of the site's ``adp.k`` columns, so under
    ``per_histogram=["phases.*.atoms.*.adp.*"]`` it is each pattern's own
    although no glob names it (WP-2028).  The one rule behind
    :meth:`MultiParameterTable.row_path`, which the joint result's rows,
    ``JointRefinement.parameters()`` and :meth:`~MultiParameterTable.known_paths`
    all spell with.
    """
    if not sharing.is_shared(entry.path):
        return False
    return entry.tie is None or all(sharing.is_shared(src)
                                    for src, _ in entry.tie.terms)


def _display_unit(path: str) -> str | None:
    """The unit a reported coefficient's target is quoted in, or ``None``.

    Read off the parameter's family in :mod:`rietx.help`, the one place what
    a name *is* is written, rather than off the table's own unit record, which
    holds only the few units a seed reads (a cell edge has none there, and a
    displacement parameter's is the raw ``A^2``).  ``None`` for a family that
    declares no unit, so a dimensionless target prints none.
    """
    from ..help import help_for

    entry = help_for(path)
    return None if entry is None else entry.unit


def _refuse_clashing_declarations(declared: list[ParametricEquation], n: int,
                                  coordinates: CoordinateTable | None = None) -> None:
    """Two declarations may share no name, nor a target on one pattern (WP-1325).

    A name is its coefficients' paths, so two of one name would be one set of
    columns claimed twice.  A target is one tie per *pattern*, so two
    declarations may drive it on disjoint subsets — one equation per phase field,
    a property varying smoothly inside a field and not across its boundary —
    but a pattern both subsets hold would have its tie silently replaced.
    """
    names: set[str] = set()
    targets: dict[str, list[tuple[str, set[int]]]] = {}
    for equation in declared:
        if equation.name in names:
            raise ValueError(
                f"two parametric equations are named {equation.name!r}: a name is its "
                f"coefficients' paths (vars.{equation.name}_0, …), so each needs its own")
        names.add(equation.name)
        if equation.target is None:          # an intermediate drives nothing
            continue
        mine = set(subset_of(equation, coordinates, n))
        for other, theirs in targets.get(equation.target, []):
            both = sorted(mine & theirs)
            if both:
                raise ValueError(
                    f"parametric equations {other!r} and {equation.name!r} both drive "
                    f"{equation.target} on pattern{'' if len(both) == 1 else 's'} "
                    f"{', '.join(map(str, both[:5]))}{' …' if len(both) > 5 else ''}: "
                    "a target follows one function per pattern. Give the two "
                    "declarations disjoint subsets (patterns=… or where=…), or "
                    "combine them "
                    "into one")
        targets.setdefault(equation.target, []).append((equation.name, mine))


@dataclass
class ResolvedExpression:
    """An ``expression`` equation resolved against its patterns (WP-1964).

    ``expression`` is the parsed text; ``variables`` the names in it the
    caller declared with ``variables=``, first use first, each the shared
    column ``vars.{name}``; ``coordinates`` the names that are coordinate
    columns; ``constants[h]`` those columns' values at pattern ``h`` of the
    subset.  Held apart from :class:`~rietx.params.parametric.ResolvedParametric`,
    whose readers assume a linear Φ.
    """

    equation: ParametricEquation
    patterns: list[int]
    expression: Expression
    variables: list[str]
    coordinates: list[str]
    constants: dict[int, dict[str, float]] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.equation.name

    @property
    def target(self) -> str | None:
        """The driven path, ``None`` for an intermediate."""
        return self.equation.target

    @property
    def paths(self) -> list[str]:
        """The ``vars.{name}`` columns this equation reads."""
        return [f"vars.{n}" for n in self.variables]


@dataclass
class EquationPreview:
    """One equation evaluated at the start, before any fit (WP-1964).

    ``values[k]`` is the target's value at ``patterns[k]``.  ``variables``
    are the shared columns the equation reads (a linear equation's
    coefficients, an expression's ``vars.*``), ``coordinates`` the coordinate
    columns, ``intermediates`` the earlier equations an expression named and
    had inlined.  ``nonfinite`` and ``out_of_bounds`` list the patterns whose
    value is NaN or ±inf, or outside the target's own bounds; empty when none.
    """

    name: str
    target: str
    patterns: list[int]
    values: list[float]
    variables: list[str]
    coordinates: list[str]
    intermediates: list[str]
    nonfinite: list[int]
    out_of_bounds: list[int]

    @property
    def span(self) -> tuple[float, float] | None:
        """The lowest and highest finite value, ``None`` when none is finite."""
        finite = [v for v in self.values if math.isfinite(v)]
        return (min(finite), max(finite)) if finite else None


def _target_refusal(table: ParameterTable, e) -> str | None:
    """Why ``e`` cannot be a parametric target, in ``held_because``'s order.

    The structural reasons first, because no verb lifts them; a hold next.
    Then the two kinds of parameter whose value is not one quantity across
    patterns: a rigid body's increment, which restarts at zero at every commit
    while its record moves (WP-1805), and a moment DOF, read in a frame rebuilt
    from the cell at every stage start (#598).  The intensity modes'
    force-fix is refused at fit, where the mode is known
    (``joint._refuse_joint_mode``, WP-2104).
    """
    if e.locked:
        return ("is structurally fixed by symmetry or by the model (locked), so "
                "no parametric equation can drive it")
    if e.tie is not None:
        sources = ", ".join(src for src, _ in e.tie.terms)
        return (f"is tied: = {_tie_text(e.tie)}. A target must be a parameter "
                f"that moves itself; declare the equation on {sources} instead")
    # a refine setting of False is outranked by the caller's own equation
    # (WP-2341, clause 7), so only the origin fix's hold refuses here
    if e.held and not table.held_by_setting(e.path):
        return ("is held (Phase.floating_origin fixes it), so no stage frees it; "
                "declare the equation on another coordinate of the phase")
    if table._body_increment_kind(e.path) is not None:
        return ("is a rigid body's increment, which restarts at zero at every "
                "commit while the body's record moves, so it is not one "
                "quantity across patterns")
    if any(e.path.startswith(f"{base}.moment.") for base in table.moment_frames()):
        return ("is a moment DOF, read in a frame rebuilt from the cell at every "
                "stage start, so it is not one quantity across patterns")
    return None


#: :class:`~rietx.schemas.structure.Phase` fields a per-pattern start may
#: change although they are not parameters: ``name`` labels the phase (a CIF
#: takes it from its data block, which per-temperature files spell
#: differently), and ``particle_radius_um`` never enters the least-squares fit
#: (its schema docstring; only QPA's Brindley correction and the exporters read it)
_PHASE_FIELDS_FREE_PER_PATTERN = frozenset({"name", "particle_radius_um"})


def _model_differences(a, b, path: str = ""):
    """Every place two starting structures differ outside a parameter's
    value, as ``(dotted path, a's, b's)``, in field order.

    A :class:`~rietx.schemas.common.Parameter` is skipped whole: its value is
    what a per-pattern start may change, and its bounds and vary flag are
    either per-pattern or intersected and replaced by a plan.  So are
    :data:`_PHASE_FIELDS_FREE_PER_PATTERN`.  Everything else is compared
    exactly, recursing through models, lists and dicts.  A list of another
    length is one difference at the list.  A dict is compared by key, never by
    key order, and a key one side leaves out is no difference where the other
    side's value is a parameter: a texture term the block leaves out enters
    the table at 0, held (``ParameterTable._collect_texture``), so ``{}`` and a
    fitted coefficient set are one model with different values.
    """
    if isinstance(a, Parameter) and isinstance(b, Parameter):
        return
    if isinstance(a, BaseModel) and isinstance(b, BaseModel) and type(a) is type(b):
        for name in type(a).model_fields:
            if isinstance(a, Phase) and name in _PHASE_FIELDS_FREE_PER_PATTERN:
                continue
            yield from _model_differences(getattr(a, name), getattr(b, name),
                                          f"{path}.{name}" if path else name)
        return
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            yield path, a, b
            return
        for k, (x, y) in enumerate(zip(a, b, strict=True)):
            at = _atom_paths.segment(a, k) if isinstance(x, Atom) else k
            yield from _model_differences(x, y, f"{path}.{at}")
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in {**a, **b}:
            if k not in a or k not in b:
                if not isinstance(a.get(k, b.get(k)), Parameter):
                    yield f"{path}.{k}", a.get(k), b.get(k)
                continue
            yield from _model_differences(a[k], b[k], f"{path}.{k}")
        return
    if type(a) is not type(b) or a != b:
        yield path, a, b


def _enclosed_paths(where: str, paths: set[str]) -> set[str]:
    """The table paths under the nearest enclosing part of the model, from
    ``where`` up, that holds any: what a field at ``where`` shapes."""
    parts = where.split(".")
    while parts:
        prefix = ".".join(parts)
        found = {q for q in paths if q == prefix or q.startswith(prefix + ".")}
        if found:
            return found
        parts.pop()
    return set()


def _short(value: object, limit: int = 60) -> str:
    text = repr(value)
    return text if len(text) <= limit else text[:limit - 3] + "..."


def _starting_structures(structure: Structure | list[Structure],
                         n: int) -> list[Structure]:
    """One starting structure per pattern: the one given, or each its own.

    A list is the per-pattern form (WP-1325): a library's specimens start from
    their own cells, occupancies and widths.  It must describe **one model**,
    so the topology is checked here (phase count, space groups, atoms); every
    other field, and the shared values, are checked by
    :meth:`MultiParameterTable._check_starts_agree` once the tables exist,
    the table being the authority on which paths a model has and the sharing
    map on which of them are shared.
    """
    if isinstance(structure, Structure):
        return [structure] * n
    starts = list(structure)
    if len(starts) != n:
        raise ValueError(
            f"{len(starts)} starting structures for {n} instruments: pass one "
            "Structure for every pattern, or one per pattern")
    ref = starts[0]
    for h, s in enumerate(starts[1:], start=1):
        if len(s.phases) != len(ref.phases):
            raise ValueError(
                f"starting structure {h} has {len(s.phases)} phase(s) and "
                f"structure 0 has {len(ref.phases)}: per-pattern starting "
                "structures are one model with different values, so their "
                "phases must match")
        for ip, (p0, p) in enumerate(zip(ref.phases, s.phases, strict=True)):
            if p.space_group != p0.space_group:
                raise ValueError(
                    f"phase {ip} is {p0.space_group!r} in starting structure 0 "
                    f"and {p.space_group!r} in structure {h}: per-pattern "
                    "starting structures must share each phase's space group")
            a0 = [(a.label, a.species) for a in p0.atoms]
            a1 = [(a.label, a.species) for a in p.atoms]
            if a0 != a1:
                raise ValueError(
                    f"phase {ip}'s atoms differ between starting structure 0 "
                    f"{a0} and structure {h} {a1}: per-pattern starting "
                    "structures must carry the same sites, in the same order")
    return starts


class MultiParameterTable:
    """One :class:`ParameterTable` per pattern + a shared/per-pattern θ map.

    ``structure`` is one :class:`Structure` deep-copied into every pattern,
    or a list of one per pattern (WP-1325): the same model with each
    pattern's own starting values.  A list must agree on every **shared**
    path's value (a shared column has one starting value) and may differ
    anywhere a path is per-pattern — instrument, scales, a
    ``Declaration.per_pattern`` override, a parametric target.

    ``parametric`` declares targets as functions of ``coordinates``
    (:class:`~rietx.schemas.parametric.ParametricEquation`): each target becomes
    per-pattern, its coefficients ``vars.{name}_{j}`` are added to every
    table and fold onto one shared column each, and the target in each
    pattern of the subset is tied onto Σ_j Φ_kj·``vars.{name}_{j}``.  Every
    refusal is made here, before any solve.  :attr:`parametric` holds the
    linear declarations as resolved.

    An ``expression`` declaration (WP-1964) is held apart, in
    :attr:`expressions`: its target in each pattern of the subset becomes a
    derived row (``ParameterTable.add_expression``) evaluated at that
    pattern's coordinates.  Its free names are the ``variables``, each
    ``vars.{name}`` added to every table so it folds onto one shared column,
    however many equations name it, or coordinate columns.  A later expression
    may name an earlier expression equation, whose tree is inlined into it; one
    with ``target=None`` is such an intermediate alone, held in
    :attr:`intermediates`, and wires no row.
    :attr:`declared` lists every declaration, both kinds, in the order given.
    """

    def __init__(self, structure: Structure | list[Structure],
                 instruments: list[Instrument], *,
                 sharing: SharingMap | None = None,
                 parametric: list[ParametricEquation] | None = None,
                 coordinates: CoordinateTable | None = None,
                 variables: dict[str, Parameter] | None = None):
        if len(instruments) < 1:
            raise ValueError("need at least one instrument")
        starts = _starting_structures(structure, len(instruments))
        declared = list(parametric or [])
        variables = dict(variables or {})
        self.sharing = sharing or SharingMap()
        #: what each glob target expanded to, in declaration order (WP-1965);
        #: empty when no target is a glob
        self.glob_expansions: list[GlobExpansion] = []
        # before a glob is expanded: a place matches nothing, and the message
        # there could not give the path to write
        _atom_paths.refuse_numbered([e.target for e in declared if e.target is not None],
                                    starts[0].phases)
        if any(is_glob(e.target) for e in declared):
            # the names as given are checked before the expansion renames them
            _refuse_clashing_declarations(declared, len(instruments), coordinates)
            declared = self._expand_globs(declared, starts, instruments, coordinates)
        if declared:
            _refuse_clashing_declarations(declared, len(instruments), coordinates)
            # a private copy: the targets (and, below, what follows them)
            # become per-pattern, which is the caller's map plus this fit's
            # declarations and never an edit of the caller's object
            self.sharing = SharingMap(
                per_histogram=[*self.sharing.per_histogram,
                               *(t.target for t in declared
                                 if t.target is not None)],
                shared=list(self.sharing.shared))
        #: coefficient path → (its target, j + 1): where its column sits in the
        #: combined order (:meth:`_rebuild_columns`), empty without a
        #: parametric declaration
        self._column_anchor: dict[str, tuple[str, int]] = {}
        #: the linear parametric declarations as resolved (reference and
        #: scale frozen)
        self.parametric: list[ResolvedParametric] = []
        #: the ``expression`` declarations with a target, as resolved, each
        #: tree with every earlier equation it names inlined (WP-1964)
        self.expressions: list[ResolvedExpression] = []
        #: the ``expression`` declarations with ``target=None``, which only a
        #: later expression names; they wire no block (WP-1964)
        self.intermediates: list[ResolvedExpression] = []
        #: every declaration, both kinds, in the order given, as resolved
        self.declared: list[ParametricEquation] = []
        #: ``vars.{name}`` of each variable declared ``vary=False``, which a
        #: glob reaching an equation's target does not free
        self._fixed_variables: set[str] = set()
        # (pattern, bare path) of every row ``set_values`` wrote, which
        # ``refit(result=)`` reads: a held row is the caller's value only if
        # the caller set it (WP-2103, round 2)
        self.user_set: set[tuple[int, str]] = set()
        #: the caller's ties (WP-2103), joint target name → its spec, sources
        #: spelled as the caller wrote them: the register :meth:`untie` reads
        #: and the joint ``parameters()`` marks ``user=True`` from
        self.user_ties: dict[str, TieSpec] = {}
        # a private structure copy per pattern: shared parameters are written
        # identically into every copy at each commit; only the per-pattern
        # scale (and any per-pattern override) diverges.
        self.structures: list[Structure] = [s.model_copy(deep=True)
                                             for s in starts]
        self.instruments: list[Instrument] = [ins.model_copy(deep=True)
                                              for ins in instruments]
        # ``joint=True``: a sub-table sees one instrument, so it would always
        # read the single-pattern case and refuse a wavelength this fit is
        # entitled to free.  The count is made once, over all of them, in
        # :meth:`_rebuild_columns`.
        # WP-1131: a *size* coefficient is not one number across wavelengths,
        # so before any table is built each copy is put into its own
        # pattern's units and the table is told the factor.  Empty maps
        # everywhere (one pattern, equal wavelengths, or a source with no
        # declared line) leave every table exactly as it was.
        self.value_scales = size_value_scales(starts[0], self.instruments,
                                              self.sharing)
        for struct, scale in zip(self.structures, self.value_scales, strict=True):
            for path, factor in scale.items():
                _, ip, term = path.split(".")
                param = getattr(struct.phases[int(ip)], term)
                # the declared window travels with the value: it is a limit on
                # the *specimen* quantity, so in this pattern's units it is
                # the same factor away.  Scaling the value alone would trip
                # ``Parameter``'s own min<=value<=max validator on any size
                # term carrying a finite bound, with a message that says
                # nothing about wavelengths -- and would leave the patterns
                # disagreeing about a window the caller stated once.
                lo, hi = param.min * factor, param.max * factor
                param.min, param.max = -math.inf, math.inf
                param.value = param.value * factor
                param.min, param.max = lo, hi
        _name_size_units(starts[0], self.structures, self.instruments,
                         self.value_scales)
        self.tables: list[ParameterTable] = [
            ParameterTable(s, ins, joint=True)
            for s, ins in zip(self.structures, self.instruments, strict=True)]
        for table, scale in zip(self.tables, self.value_scales, strict=True):
            if scale:
                table.apply_value_scale(scale)
        self._own_what_follows_a_pattern_row()
        if declared or variables:
            try:
                self._install_parametric(declared, coordinates, variables)
            except ValueError as exc:
                # a member's refusal names the member: say which glob made it
                text = str(exc)
                for record in self.glob_expansions:
                    hit = next((m for m in record.members
                                if f"parametric equation {m!r}" in text), None)
                    if hit is not None:
                        raise ValueError(
                            f"{text} ({hit!r} is a member of glob {record.name!r} on "
                            f"{record.glob}; narrow the glob to leave that path out)"
                        ) from exc
                raise
        if len({id(s) for s in starts}) > 1:
            self._check_starts_agree(starts)
        self._check_moment_frames_shared()
        self._refuse_clashing_settings()
        self._rebuild_columns()

    def _own_what_follows_a_pattern_row(self) -> None:
        """A derived row fed by a per-pattern one is each pattern's own.

        :func:`row_shared` reads a tied row's sources, and a derived row (an
        atom a rigid body places) has no tie to read.  Under
        ``per_histogram=["phases.*.rigid_bodies.*.rotation.*"]`` each pattern
        holds the body its own way, so its atoms' rows are named here, as a
        parametric target's followers are (:meth:`_install_linear`).
        """
        table = self.tables[0]
        derived = table.derived_paths()
        if not derived:
            return
        reach = table.entry_reach()
        follows = {q: None for e in table.entries if not self.sharing.is_shared(e.path)
                   for q in reach[e.path] if q in derived and self.sharing.is_shared(q)}
        if follows:
            # a private copy, never an edit of the caller's object
            self.sharing = SharingMap(
                per_histogram=[*self.sharing.per_histogram, *follows],
                shared=list(self.sharing.shared))

    # -- per-pattern starting values and parametric equations (WP-1325) -----
    def _expand_globs(self, declared: list[ParametricEquation], starts: list[Structure],
                      instruments: list[Instrument],
                      coordinates: CoordinateTable | None) -> list[ParametricEquation]:
        """Each glob target expanded into one declaration per path (WP-1965).

        Matched against the models of **every** pattern of the declaration's
        subset, on scratch tables built before any of this fit's own, since
        what a target is decides the sharing map those are built under.  The
        union is matched, so a path one pattern's model has and another's lacks
        (a background with more terms) becomes a member, and the bare-target
        refusal names the pattern without it, rather than the path going
        unmatched there in silence.

        A matched path that is tied, locked or held follows something else or
        nothing that any stage moves, so no equation can drive it: it is
        skipped.  Only a skip the caller could not foresee (the floating
        origin's hold) is recorded in :attr:`glob_expansions`; a symmetry tie
        or lock is silent.  A path refused for
        any other reason (a rigid body's increment, a moment DOF) is one the
        caller may have meant to drive, so the glob is refused, as a bare
        target on it would be.
        """
        n = len(instruments)
        scratch: dict[int, ParameterTable] = {}
        out: list[ParametricEquation] = []
        for equation in declared:
            if not is_glob(equation.target):
                out.append(equation)
                continue
            owner: dict[str, list[tuple[ParameterTable, object]]] = {}
            for h in subset_of(equation, coordinates, n):
                if h not in scratch:
                    scratch[h] = ParameterTable(starts[h].model_copy(deep=True),
                                                instruments[h].model_copy(deep=True),
                                                joint=True)
                for e in scratch[h].entries:
                    owner.setdefault(e.path, []).append((scratch[h], e))

            def skip_reason(path: str, eq=equation, owner=owner) -> str | None:
                # judged over every table of the subset that has the path: a
                # path is skipped only where every one refuses it.  A lock on
                # some patterns only (a capillary's sample displacement) is a
                # path the caller can drive on the others, so it stays a
                # member and the per-pattern refusal names the pattern.
                # Pattern order must not decide between skipping and refusing
                # (the review of #1619, round 2).
                whys = [(e, _target_refusal(table, e)) for table, e in owner[path]]
                refused = [(e, why) for e, why in whys if why is not None]
                if len(refused) < len(whys):
                    return None
                for e, why in refused:
                    if not (e.locked or e.held or e.tie is not None):
                        raise ValueError(
                            f"parametric equation {eq.name!r}: target glob "
                            f"{eq.target!r} matches {path}, which {why}. "
                            "Narrow the glob to leave it out")
                return refused[0][1]

            members, record = expand_glob(equation, list(owner), skip_reason)
            # Only a skip the caller could not foresee is kept on the record
            # (the maintainer's ruling on #1619, 2026-11-17): a symmetry tie or
            # lock is not news to whoever wrote the glob, and a cubic
            # ``phases.0.cell.*`` would say the same five lines on every fit.
            # The joint fit's tie and hold verbs act on the built table, after
            # this expansion, and its mode is not known here, so the one skip
            # left is the floating origin's hold, which the package puts on a
            # path the caller did not name.
            record.skipped = [
                (path, "is held (Phase.floating_origin fixes it)")
                for path, _ in record.skipped if any(e.held for _, e in owner[path])]
            out.extend(members)
            self.glob_expansions.append(record)
        return out

    def _check_starts_agree(self, starts: list[Structure]) -> None:
        """Refuse per-pattern starts that are not one model, or that disagree
        on a shared path.

        **A field that is not a parameter** (:func:`_model_differences`) may
        differ only where nothing it shapes is shared.  What it shapes is read
        off the nearest enclosing part of the model that holds table paths
        (:func:`_enclosed_paths`): a preferred-orientation axis shapes
        ``phases.i.preferred_orientation.r``; a magnetic symmetry or a
        restraint, holding none of their own, shapes the phase.  By default each
        pattern has its own ``r``, so the axes may differ, and one pattern may
        declare the correction where another does not.  Two axes under one
        ``r`` the caller shared are two models under one column, refused naming
        the field.

        A shared path is one column, so it has one starting value: the column
        map writes each pattern's into it and keeps the last, which would
        hand every other pattern a value it never declared.  Compared on the
        tables, the authority on which paths a model has, except where WP-1131
        rescaled a shared size term into a pattern's own units, which is
        compared as the caller wrote it.
        """
        for h, start in enumerate(starts[1:], start=1):
            paths = {e.path for t in (self.tables[0], self.tables[h]) for e in t.entries}
            for where, v0, v in _model_differences(starts[0], start):
                shaped = _enclosed_paths(where, paths)
                if any(self.sharing.is_shared(q) for q in shaped):
                    raise ValueError(
                        f"starting structure {h} differs from structure 0 at {where} "
                        f"({_short(v)} against {_short(v0)}), which is not a "
                        f"parameter and shapes the shared {sorted(shaped)[0]}: "
                        "per-pattern starting structures are one model with "
                        "different values. Give every structure the same "
                        f"{where}, or make what it shapes per-pattern")
        scaled = set().union(*(set(s) for s in self.value_scales))
        shared0 = {e.path: e.value for e in self.tables[0].entries
                   if self.sharing.is_shared(e.path)}
        disagree: dict[str, list[int]] = {}
        for h, table in enumerate(self.tables[1:], start=1):
            mine = {e.path: e.value for e in table.entries
                    if self.sharing.is_shared(e.path)}
            if set(mine) != set(shared0):
                odd = sorted(set(mine) ^ set(shared0))
                raise ValueError(
                    f"starting structure {h} and structure 0 do not have the same "
                    f"shared parameters ({odd[0]} is in one only): per-pattern "
                    "starting structures are one model with different values")
            for path, v0 in shared0.items():
                if path in scaled:
                    _, ip, term = path.split(".")
                    v0 = getattr(starts[0].phases[int(ip)], term).value
                    v = getattr(starts[h].phases[int(ip)], term).value
                else:
                    v = mine[path]
                if v != v0:
                    disagree.setdefault(path, []).append(h)
        if disagree:
            path, hs = next(iter(disagree.items()))
            more = (f" (and {len(disagree) - 1} other shared path"
                    f"{'' if len(disagree) == 2 else 's'})" if len(disagree) > 1 else "")
            raise ValueError(
                f"the starting structures disagree on {path}, which is shared: "
                f"pattern{'' if len(hs) == 1 else 's'} {', '.join(map(str, hs))} "
                f"differ from pattern 0{more}. A shared parameter is one column "
                f"with one starting value; start every structure at one value, "
                f"make it per-pattern (Declaration(per_pattern=['{path}'])), "
                f"or declare it a ParametricEquation target")

    def _install_parametric(self, declared: list[ParametricEquation],
                            coordinates: CoordinateTable | None,
                            variables: dict[str, Parameter] | None = None) -> None:
        """Both kinds of declaration: every refusal first, then the wiring.

        The ``expression`` declarations and the variables are resolved and
        refused first (:meth:`_resolve_expressions`), then the linear ones go
        through :meth:`_install_linear` as they always have, refusing before
        they wire, and the expressions are wired last.
        """
        variables = dict(variables or {})
        linear = [e for e in declared if e.basis != "expression"]
        expressions = self._resolve_expressions(
            [e for e in declared if e.basis == "expression"], coordinates, variables,
            taken={p for e in linear for p in e.coefficient_paths()},
            linear_names=[e.name for e in linear])
        if linear:
            self._install_linear(linear, coordinates)
        if expressions or variables:
            self._install_expressions(expressions, variables)
        resolved = {r.name: r.equation
                    for r in (*self.parametric, *self.expressions, *self.intermediates)}
        self.declared = [resolved[e.name] for e in declared]

    def _resolve_expressions(self, declared: list[ParametricEquation],
                             coordinates: CoordinateTable | None,
                             variables: dict[str, Parameter], *,
                             taken: set[str],
                             linear_names: list[str] | None = None
                             ) -> list[ResolvedExpression]:
        """Resolve each ``expression`` declaration and refuse, before any wiring.

        Refused, each naming its fix: a variable that is not a ``Parameter``,
        whose name is not an identifier or is a reserved word of the grammar,
        that a coordinate column shadows, whose ``vars.{name}`` already exists
        (in the model or as a linear equation's coefficient), or that no
        expression names; an expression
        naming something that is neither a variable nor a coordinate; a
        coordinate it names with no value at a pattern of its subset; and
        every target refusal the linear path makes (:meth:`_install_linear`).

        An expression equation's name may be used by a **later** expression
        equation.  Each tree is inlined in declaration order
        (:meth:`Expression.inline`), so a resolved tree names variables and
        coordinates alone and its block needs nothing new.  Refused: naming an
        equation declared later, or the equation itself (a cycle); naming a
        linear equation; an equation name that is a variable, a coordinate
        column or a reserved word; and an intermediate (``target=None``) no
        later equation names.  A variable is used when an inlined tree names
        it.  The intermediates go to :attr:`intermediates`; the equations with
        a target are returned.
        """
        n = self.n_patterns
        linear_names = list(linear_names or [])
        if coordinates is not None and coordinates.n_patterns != n:
            raise ValueError(
                f"the coordinate table has {coordinates.n_patterns} rows for "
                f"{n} patterns: one row per pattern, in the order passed")
        columns = coordinates.columns if coordinates is not None else {}
        for name, param in variables.items():
            if not isinstance(param, Parameter):
                raise ValueError(
                    f"variable {name!r} is a {type(param).__name__}: declare it as "
                    f"rx.Parameter(value=…)")
            if not name.isidentifier():
                raise ValueError(
                    f"variable name {name!r} must be a single identifier, so an "
                    "expression can name it")
            if name in RESERVED:
                raise ValueError(
                    f"variable name {name!r} is a reserved word of the expression "
                    "grammar (a function, a constant or a keyword); rename it")
            if name in columns:
                raise ValueError(
                    f"variable {name!r} is also a coordinate column: a coordinate "
                    "may not shadow a variable, since an expression naming it "
                    "would be ambiguous; rename one of the two")
            path = f"vars.{name}"
            if path in taken or any(path in t._paths for t in self.tables):
                raise ValueError(
                    f"variable {name!r}: {path} already exists (a parametric "
                    "equation's coefficient or a model parameter); rename the variable")
        own = [e.name for e in declared]
        # a linear equation's name can collide only where an expression exists
        for nm in (*own, *(linear_names if declared else [])):
            if nm in RESERVED:
                raise ValueError(
                    f"parametric equation name {nm!r} is a reserved word of the "
                    "expression grammar (a function, a constant or a keyword); "
                    "rename the equation")
            if nm in variables:
                raise ValueError(
                    f"parametric equation {nm!r} has the name of a variable, so an "
                    "expression naming it would be ambiguous; rename one of the two")
            if nm in columns:
                raise ValueError(
                    f"parametric equation {nm!r} has the name of a coordinate column, "
                    "so an expression naming it would be ambiguous; rename one of "
                    "the two")
        resolved: list[ResolvedExpression] = []
        intermediates: list[ResolvedExpression] = []
        defined: dict[str, Expression] = {}   # each earlier equation's inlined tree
        named: set[str] = set()               # the equations a later one names
        used: set[str] = set()
        for equation in declared:
            name = equation.name
            written = Expression(equation.expression)
            for nm in written.names:
                if nm == name:
                    raise ValueError(
                        f"parametric equation {name!r}: its expression "
                        f"{equation.expression!r} names {name!r}, the equation "
                        "itself; an equation cannot use itself")
                if nm in own and nm not in defined:
                    raise ValueError(
                        f"parametric equation {name!r}: its expression names {nm!r}, "
                        f"which is declared after {name!r}; declare it first, and an "
                        "equation cannot use itself")
                if nm in linear_names:
                    raise ValueError(
                        f"parametric equation {name!r}: its expression names {nm!r}, "
                        "a parametric equation with a linear basis; only expression "
                        "equations can be named in an expression (write that one as "
                        "an expression too)")
            feeds = {nm: defined[nm] for nm in written.names if nm in defined}
            named.update(feeds)
            try:
                expr = written.inline(feeds) if feeds else written
            except ExpressionError as exc:
                # each equation passed alone; the inlined tree is the one too
                # long or too deep, so the message names the equations, never
                # text the user did not write
                raise ValueError(
                    f"parametric equation {name!r}: with {sorted(feeds)} written in, "
                    f"its formula is {exc.code.replace('_', ' ')} ({exc.reason}); "
                    "group long sums in parentheses or shorten the intermediates"
                ) from exc
            # an intermediate has no patterns of its own: it is evaluated at
            # each later equation's, whose coordinate values are checked there
            patterns = ([] if equation.target is None
                        else subset_of(equation, coordinates, n))
            names_v: list[str] = []
            names_c: list[str] = []
            for nm in expr.names:
                if nm in variables:
                    names_v.append(nm)
                elif nm in columns:
                    names_c.append(nm)
                else:
                    from .._nearmiss import did_you_mean

                    hint = did_you_mean(nm, [*variables, *columns, *defined])
                    raise ValueError(
                        f"parametric equation {name!r}: the expression "
                        f"{equation.expression!r} names {nm!r}, which is neither a "
                        "variable (variables=…) nor a coordinate column "
                        "(coordinates=…)" + (f"; {hint}" if hint else ""))
            constants: dict[int, dict[str, float]] = {}
            for h in patterns:
                row: dict[str, float] = {}
                for c in names_c:
                    v = columns[c][h]
                    if v is None:
                        via = ("" if c in written.names else " through " + ", ".join(
                            repr(k) for k, f in feeds.items() if c in f.names))
                        raise ValueError(
                            f"parametric equation {name!r}: pattern {h} has no value "
                            f"for coordinate {c!r}, which the expression uses{via}; "
                            "give it one, or leave the pattern out of the subset "
                            "(patterns=…)")
                    row[c] = float(v)
                constants[h] = row
            r = ResolvedExpression(equation=equation, patterns=patterns, expression=expr,
                                   variables=names_v, coordinates=names_c,
                                   constants=constants)
            defined[name] = expr
            if equation.target is None:
                intermediates.append(r)
                continue
            for h in patterns:
                table = self.tables[h]
                i = table._paths.get(r.target)
                if i is None:
                    raise ValueError(
                        f"parametric equation {name!r}: target {r.target!r} is not a "
                        f"parameter of pattern {h}'s model. To list them, build the "
                        "refinement without the parametric declaration and read the paths from its "
                        ".parameters(), dropping any 'pattern.<h>.' prefix")
                why = _target_refusal(table, table.entries[i])
                if why:
                    raise ValueError(f"parametric equation {name!r}: {r.target} in "
                                     f"pattern {h} {why}")
            self._refuse_unanchorable(r)
            self._refuse_size_across_wavelengths(r)
            used.update(names_v)
            resolved.append(r)
        idle = [r.name for r in intermediates if r.name not in named]
        if idle:
            raise ValueError(
                f"parametric equation {idle[0]!r} has no target and no later "
                "expression equation names it, so it would drive nothing; name it "
                "in a later equation's expression, give it a target, or leave it out")
        # a soft restraint gives a variable it reads a gradient too (WP-1995)
        used.update(p[len("vars."):] for p in self._restrained_variables())
        unused = [v for v in variables if v not in used]
        if unused:
            raise ValueError(
                f"variable {unused[0]!r} is declared but no expression equation names "
                "it: an unused variable would be a column with no gradient. Use it in "
                "an equation or a restraint, or leave it out of variables=")
        self.intermediates = intermediates
        return resolved

    def _restrained_variables(self) -> list[str]:
        """The variables the soft restraints read (WP-1995): the structure's own
        rows, and a phase's ``ValueRestraint`` rows, which name any entry."""
        paths = [p for s in self.structures for row in s.restraints
                 for p in row._pulled_paths()]
        paths += [row.path for s in self.structures for phase in s.phases
                  for row in phase.restraints if isinstance(row, ValueRestraint)]
        return [p for p in paths if is_variable_path(p)]

    def _install_expressions(self, resolved: list[ResolvedExpression],
                             variables: dict[str, Parameter]) -> None:
        """Wire the resolved ``expression`` declarations, every refusal made.

        Each variable is added to **every** table as ``vars.{name}``, fixed
        until a stage frees it, so it folds onto one shared column
        (``_rebuild_columns`` asserts the shared free sets agree), with its
        value, bounds and unit from the ``Parameter``.  A variable the sharing
        map makes per-pattern (``Declaration.per_pattern`` naming
        ``vars.{name}``, an ordinary glob) is a column per pattern, Stinton &
        Evans's (2007) ΔT, and is added only to the tables of the patterns
        whose expressions read it, or to every one where a restraint does:
        anywhere else it would be a column no residual moves.  Each starts at the ``Parameter``'s value.  What follows each
        target becomes per-pattern with it, as on the linear path, and the
        target in each subset pattern becomes the expression's derived row
        at that pattern's coordinates (``ParameterTable.add_expression``).
        """
        readers: dict[str, set[int]] = {}
        for r in resolved:
            for path in r.paths:
                readers.setdefault(path, set()).update(r.patterns)
        for path in self._restrained_variables():      # every pattern compiles the row
            readers[path] = set(range(self.n_patterns))
        for name, param in variables.items():
            path = f"vars.{name}"
            where = (range(self.n_patterns) if self.sharing.is_shared(path)
                     else sorted(readers.get(path, ())))
            for h in where:
                table = self.tables[h]
                self._add_variable(table, path, param)
            if param.vary is False:
                self._fixed_variables.add(path)
        follows: dict[str, None] = {}
        reach_of: dict[int, dict[str, list[str]]] = {}
        for r in resolved:
            for h in r.patterns:
                if h not in reach_of:
                    reach_of[h] = self.tables[h].entry_reach()
                for q in reach_of[h][r.target]:
                    if q != r.target and self.sharing.is_shared(q):
                        follows[q] = None
        self.sharing.per_histogram.extend(follows)
        for r in resolved:
            for h in r.patterns:
                try:
                    self.tables[h].add_expression(
                        r.target, r.expression,
                        variables={v: f"vars.{v}" for v in r.variables},
                        constants=r.constants[h])
                except ValueError as exc:
                    raise ValueError(f"parametric equation {r.name!r}: {exc}") from exc
        self.expressions = resolved

    def _install_linear(self, declared: list[ParametricEquation],
                        coordinates: CoordinateTable | None) -> None:
        """Resolve each linear declaration, refuse what no table can carry, wire the rest.

        Refusals first, all of them, so a declaration that cannot be built
        leaves no half-wired table behind: the target must exist in every
        subset pattern's model and be a parameter a parametric equation may drive — not
        locked, not already tied (its sources named), not held, not a rigid
        body's increment or a moment DOF, not a coordinate DOF whose
        anchor the subset's starting structures store differently, and not a
        size coefficient over patterns at different wavelengths.  A
        coefficient's path must be new and shared under the caller's map.

        Then, per declaration: what follows the target becomes per-pattern
        with it (a cubic ``b`` and ``c`` follow ``a`` in every pattern, so a
        bare row would report pattern 0's value as everyone's); the
        coefficients are added to **every** table, so they fold onto one
        shared column each (``_rebuild_columns`` asserts the shared free sets
        agree), at the least-squares start (:func:`least_squares_start`); and
        the target in each subset pattern is tied onto Σ_j Φ_kj·c_j.
        """
        n = self.n_patterns
        resolved: list[ResolvedParametric] = []
        for equation in declared:
            resolved.append(resolve_parametric(equation, coordinates, n,
                                               target_unit=_display_unit(equation.target)))
        for r in resolved:
            for h in r.patterns:
                table = self.tables[h]
                i = table._paths.get(r.target)
                if i is None:
                    raise ValueError(
                        f"parametric equation {r.name!r}: target {r.target!r} is not a "
                        f"parameter of pattern {h}'s model. To list them, build the "
                        "refinement without the parametric declaration and read the paths from its "
                        ".parameters(), dropping any 'pattern.<h>.' prefix")
                why = _target_refusal(table, table.entries[i])
                if why:
                    raise ValueError(f"parametric equation {r.name!r}: {r.target} in "
                                     f"pattern {h} {why}")
            self._refuse_unanchorable(r)
            self._refuse_size_across_wavelengths(r)
            for path in r.paths:
                if not self.sharing.is_shared(path):
                    raise ValueError(
                        f"parametric equation {r.name!r}: the declaration makes {path} "
                        "per-pattern (a per_pattern glob matches it), but a "
                        "coefficient is one number across the subset; narrow the "
                        "glob so vars.* stays shared")
                if any(path in t._paths for t in self.tables):
                    raise ValueError(
                        f"parametric equation {r.name!r}: {path} already exists; "
                        "rename the declaration")
        follows: dict[str, None] = {}
        # one transpose of each table's ties, however many declarations ask it
        reach_of: dict[int, dict[str, list[str]]] = {}
        for r in resolved:
            for h in r.patterns:
                if h not in reach_of:
                    reach_of[h] = self.tables[h].entry_reach()
                for q in reach_of[h][r.target]:
                    if q != r.target and self.sharing.is_shared(q):
                        follows[q] = None
        self.sharing.per_histogram.extend(follows)
        touched: set[int] = set()
        for r in resolved:
            targets = [self.tables[h].entries[self.tables[h]._paths[r.target]]
                       for h in r.patterns]
            start = np.array([e.value for e in targets], dtype=np.float64)
            coeffs = least_squares_start(r, start)
            lo, hi, unit = -np.inf, np.inf, None
            if r.equation.basis == "constant":
                # the one coefficient *is* the target in every pattern of the
                # subset, so it carries the target's declared box and unit —
                # WP-1119's renaming rule, which makes the column the target's
                # own to the seed (``seed_floored`` reads the row's bounds) and
                # the FD step.  A sum of terms has no such box, which is what
                # PARAMETRIC_OUT_OF_RANGE reports after the fit.
                lo = max(e.lo for e in targets)
                hi = min(e.hi for e in targets)
                if lo > hi:
                    raise ValueError(
                        f"parametric equation {r.name!r}: the subset's patterns declare "
                        f"{r.target} bounds with no common value ([{lo:g}, {hi:g}] "
                        "intersected), so no one value can be every pattern's")
                coeffs = np.clip(coeffs, lo, hi)
                unit = self.tables[r.patterns[0]]._units.get(r.target)
            for table in self.tables:
                for path, c in zip(r.paths, coeffs, strict=True):
                    table.add_parameter(path, float(c), lo=lo, hi=hi,
                                        unit=unit)
            for k, h in enumerate(r.patterns):
                tie = AffineTie(terms=tuple(
                    (path, float(r.phi[k, j])) for j, path in enumerate(r.paths)))
                try:
                    self.tables[h].set_tie(r.target, tie)
                except ValueError as exc:
                    raise ValueError(f"parametric equation {r.name!r}: {exc}") from exc
                touched.add(h)
            for j, path in enumerate(r.paths):
                self._column_anchor[path] = (r.target, j + 1)
        for h in sorted(touched):
            self.tables[h].refresh_ties()
        self.parametric = resolved

    def _refuse_unanchorable(self, r: ResolvedParametric) -> None:
        """A coordinate DOF is a step from each table's stored coordinate.

        The row is x = x_stored + Σ Bₖ·θₖ (WP-1432), so a function of the DOF
        across patterns is a function of the *coordinate* only where every
        pattern of the subset stores the same x.  Per-pattern starting
        structures that differ there would make c₀ a displacement from
        different points; refused, naming the coordinate.
        """
        t0 = self.tables[r.patterns[0]]
        anchored = t0._anchored_dofs.get(r.target)
        if not anchored:
            return
        for coord, _ in anchored:
            values = {h: self.tables[h].entries[self.tables[h]._paths[coord]].value
                      for h in r.patterns}
            if len(set(values.values())) > 1:
                raise ValueError(
                    f"parametric equation {r.name!r}: {r.target} is a displacement from "
                    f"each pattern's own stored {coord}, and the subset's starting "
                    "structures store it differently, so a function of the DOF "
                    f"would not be a function of the coordinate; start every "
                    f"pattern at one {coord}")

    def _refuse_size_across_wavelengths(self, r: ResolvedParametric) -> None:
        """A size coefficient is not one number across wavelengths (WP-1131).

        It is (180/π)·K·λ/L, so a shared size column carries the factor
        λ_h/λ_0 into each pattern (:func:`size_value_scales`).  A parametric
        target is per-pattern, so no factor reaches it, and Σ_j Φ_kj·c_j
        would state one number of *degrees* in every pattern: a different
        specimen size at each wavelength.  Refused where the subset's
        wavelengths differ; where a source declares no line there is no λ to
        normalise by, which is :func:`size_value_scales`' own empty case.
        """
        parts = r.target.split(".")
        if len(parts) != 3 or parts[0] != "phases" or parts[2] not in SIZE_LAMBDA_POWER:
            return
        lams = {h: _main_wavelength(self.instruments[h].source) for h in r.patterns}
        if any(lam is None for lam in lams.values()) or len(set(lams.values())) < 2:
            return
        shown = ", ".join(f"{lam:g}" for lam in sorted(set(lams.values())))
        raise ValueError(
            f"parametric equation {r.name!r}: {r.target} is a crystallite-size "
            f"coefficient, (180/π)·K·λ/L, and the subset's patterns are at "
            f"different wavelengths ({shown} Å), so one function of the "
            "coordinates would state one number of degrees at every λ — a "
            "different size in each pattern (WP-1131). Give the declaration a "
            "subset at one wavelength (patterns=…), or leave the size shared, "
            "which converts it per pattern")

    def parametric_targets(self, h: int) -> set[str]:
        """The bare paths pattern ``h``'s parametric equations drive (WP-1325),
        both kinds."""
        return {r.target for r in (*self.parametric, *self.expressions)
                if h in r.patterns}

    def preview_equations(self) -> list[EquationPreview]:
        """Every equation with a target, evaluated at the current values (WP-1964).

        Nothing is fitted: each table decodes at its present start, so the
        value at pattern h is what the first residual would see.  Linear and
        ``expression`` equations alike, in declaration order.  What each
        equation resolved to is listed by kind (TOPAS's ``out_dependences``).
        """
        values = self.decode(self.x0())
        names = {r.name for r in self.intermediates}
        out = []
        for r in (*self.parametric, *self.expressions):
            if isinstance(r, ResolvedExpression):
                variables, coordinates = r.paths, list(r.coordinates)
                via = [n for n in names_in(Expression(r.equation.expression).tree)
                       if n in names]
            else:
                variables = list(r.paths)
                coordinates = list(dict.fromkeys(c for t in (r.equation.terms or [])
                                                 for c in t))
                via = []
            got, nonfinite, outside = [], [], []
            for h in r.patterns:
                v = float(values[h][r.target])
                got.append(v)
                e = self.tables[h].entries[self.tables[h]._paths[r.target]]
                if not math.isfinite(v):
                    nonfinite.append(h)
                elif v < e.lo or v > e.hi:
                    outside.append(h)
            out.append(EquationPreview(
                name=r.name, target=r.target, patterns=list(r.patterns),
                values=got, variables=variables, coordinates=coordinates,
                intermediates=via, nonfinite=nonfinite, out_of_bounds=outside))
        return out

    def _parametric_reached(self, path_globs: list[str]) -> set[str]:
        """The coefficient and variable paths of every declaration a glob reaches.

        A glob reaches a declaration when it matches the target in a subset
        pattern, bare or scoped (``pattern.{h}.<target>``), under
        :meth:`set_vary`'s matching rule.  The target is a tied or derived row,
        so the glob alone would free nothing; its coefficients, or the
        variables its expression names, are what carry it.  A variable
        declared ``vary=False`` is left out: it is fixed.  Each is named as
        :meth:`_canonical` names it, so a per-pattern variable is reached in
        the patterns whose target the glob matched, and nowhere else.
        """
        out: set[str] = set()
        for r in (*self.parametric, *self.expressions):
            hit = [h for h in r.patterns
                   if any(fnmatch.fnmatchcase(name, g)
                          for name in (r.target, f"pattern.{h}.{r.target}")
                          for g in path_globs)]
            out.update(self._canonical(h, p) for h in hit for p in r.paths
                       if p not in self._fixed_variables)
        # a caller's tie onto a variable is the same shape (WP-2103): its
        # target is a tied row the glob alone would skip.  A held one frees
        # nothing: the hold is on the row, and the variable is what moves it
        for h, t, variables in self._user_tie_reach(path_globs):
            if (not self._entry(h, t).held
                    or self.tables[h].held_by_setting(t)):
                out.update(variables)
        return out

    def _reached_whatever_is_fixed(self, path_globs: list[str]) -> set[str]:
        """:meth:`_parametric_reached`, variables set ``vary=False`` included."""
        fixed, self._fixed_variables = self._fixed_variables, set()
        try:
            return self._parametric_reached(path_globs)
        finally:
            self._fixed_variables = fixed

    def _user_tie_reach(self, path_globs: list[str]):
        """``(h, path, variables)`` for each place of a caller's tie a glob reaches.

        ``variables`` are the joint names of the variables the tie reads that
        reaching it would free (bar one declared ``vary=False``); a tie that
        reads none is left out, since reaching it frees nothing.
        """
        for target, spec in self.user_ties.items():
            reads = [_unscoped(p) for p in spec.sources]
            free = [p for p in reads
                    if is_variable_path(p) and p not in self._fixed_variables]
            if not free:
                continue
            for h, t in self.places(target, every=True):
                if any(fnmatch.fnmatchcase(name, g)
                       for name in (t, f"pattern.{h}.{t}", target)
                       for g in path_globs):
                    yield h, t, [self._canonical(h, p) for p in free]

    def _user_tie_at(self, h: int, path: str) -> tuple[str, TieSpec] | None:
        """The caller's tie declared on pattern ``h``'s ``path``, under
        whichever spelling it was declared (bare or ``pattern.<h>.``), or None."""
        for name, spec in self.user_ties.items():
            if (h, path) in self.places(name, every=True):
                return name, spec
        return None

    def variable_rows(self, r) -> list[str]:
        """The joint rows of a declaration's coefficients or variables, in order.

        A shared one is its bare ``vars.`` path, once.  A per-pattern
        variable (WP-1964) is ``pattern.{h}.vars.{name}`` for each pattern of
        the subset, in pattern order, so the list is what the joint result
        prints and ``free_paths`` spells.
        """
        out: dict[str, None] = {}
        for p in r.paths:
            if self.sharing.is_shared(p):
                out[p] = None
            else:
                out.update((f"pattern.{h}.{p}", None) for h in r.patterns)
        return list(out)

    def _check_moment_frames_shared(self) -> None:
        """Refuse a shared moment DOF over a per-pattern cell or position.

        A moment's DOFs are read in a frame built from the cell angles and the
        atom's position (#598).  One shared column then states one moment only
        if every pattern builds the same frame; with a per-pattern cell
        each table would re-seed it from its own, the column would keep one
        pattern's value, and every other pattern would read a different
        moment at each stage start, silently (review of #615).  Per-pattern
        DOFs over a per-pattern cell are fine: each table re-seeds its own.
        """
        for base in self.tables[0].moment_frames():
            ip = _atom_paths.split(base).phase
            frame_paths = [f"phases.{ip}.cell.{t}" for t in
                           ("a", "b", "c", "alpha", "beta", "gamma")]
            frame_paths += [f"{base}.{t}" for t in ("x", "y", "z")]
            dofs = [e.path for e in self.tables[0].entries
                    if e.path.startswith(f"{base}.moment.dof")]
            if (any(self.sharing.is_shared(d) for d in dofs)
                    and not all(self.sharing.is_shared(f) for f in frame_paths)):
                raise ValueError(
                    f"the moment of {base} is shared across patterns but its "
                    f"cell or position is per-pattern "
                    f"(Declaration.per_pattern): a moment's DOFs are read in a "
                    f"frame built from the cell, so one shared DOF would mean a "
                    f"different moment in each pattern. Make the moment "
                    f"per-pattern too (per_pattern=['{base}.moment.*']) or "
                    f"share the cell.")

    @property
    def n_patterns(self) -> int:
        return len(self.tables)

    # -- vary control --------------------------------------------------
    def _canonical(self, h: int, path: str) -> str:
        """The scoped name of ``path`` in pattern ``h`` (bare if shared)."""
        return path if self.sharing.is_shared(path) else f"pattern.{h}.{path}"

    def row_names(self) -> list[tuple[str, str]]:
        """Every row as ``(scoped, bare)``, the two names :meth:`set_vary` matches.

        A shared row is listed once.  ``staged.fixed_at_end`` reads it for the
        closing stage of a plan that fixes (WP-2208), so that replay matches a
        glob the way this table does.
        """
        out: dict[str, str] = {}
        for h, table in enumerate(self.tables):
            for e in table.entries:
                out.setdefault(self._canonical(h, e.path), e.path)
        return list(out.items())

    def set_vary(self, path_globs: list[str], vary: bool) -> list[str]:
        """Free/fix by glob across every pattern; returns scoped hits.

        A glob matches an entry when it matches either the scoped canonical name
        or the bare path, so single-pattern plans keep working verbatim.

        A **shared** path is one column however many patterns carry it, so
        it is returned once, at its first pattern's place (WP-1312): every
        pattern's table holds its own copy of the entry and sets it, but the
        record is of what the joint fit freed, and one shared cell listed once
        per pattern claimed twice the parameters a two-pattern fit had.

        A glob reaching a **parametric target** (WP-1325) reaches its
        coefficients too, in every pattern, since they are shared columns
        every table carries: the target is a tied row a glob alone would skip,
        so a plan's ``phases.*.cell.*`` frees a parametric cell as it frees a
        plain one, and the returned list names the coefficients.  A glob
        reaching an ``expression`` target frees the variables it names, bar one
        declared ``vary=False`` (WP-1964); a glob naming ``vars.{name}`` frees
        that variable as it would any shared entry.
        """
        refuse_retired_scope(path_globs, "set_vary")
        freed: list[str] = []
        seen: set[str] = set()
        coupled = (self._parametric_reached(path_globs)
                   if self.parametric or self.expressions or self.user_ties
                   else set())
        for h, table in enumerate(self.tables):
            matched = []
            for e in table.entries:
                if e.tie is not None or e.locked:
                    continue
                canon = self._canonical(h, e.path)
                if canon in coupled or any(
                        fnmatch.fnmatchcase(canon, g)
                        or fnmatch.fnmatchcase(e.path, g) for g in path_globs):
                    matched.append(e.path)
            if matched:
                for p in table.set_vary(matched, vary):
                    canon = self._canonical(h, p)
                    if canon not in seen:
                        seen.add(canon)
                        freed.append(canon)
        self._rebuild_columns()
        return freed

    def blocked_by_hold(self, path_globs: list[str]) -> list[str]:
        """The held rows ``path_globs`` matched, scoped, sorted (WP-1435).

        ``StageResult.blocked_by_hold`` for a joint stage: the rows
        :meth:`set_vary` would have freed but for ``Entry.held``, under its
        matching rule (bare or scoped name), a shared row named once: the
        caller's own (:meth:`hold`, WP-2103) or a floating-origin hold its
        tables derive from the structure (WP-1912).  A fixed coefficient or
        variable is named where the globs reach a row it drives, since that
        would have freed it.
        """
        driven = self._reached_whatever_is_fixed(path_globs)
        blocked: dict[str, None] = {}
        for h, table in enumerate(self.tables):
            for e in table.entries:
                if not e.held or e.tie is not None or e.locked:
                    continue
                canon = self._canonical(h, e.path)
                if canon in driven or any(
                        fnmatch.fnmatchcase(canon, g)
                        or fnmatch.fnmatchcase(e.path, g) for g in path_globs):
                    blocked[canon] = None
        # a held row the caller tied onto a variable: the glob would have
        # freed the variable, and the hold kept it fixed.  Not when the
        # variable is freed another way (a glob naming it, or an unheld row
        # tied onto it), since then the held row moves with it
        held_ties = [(h, t, v) for h, t, v in self._user_tie_reach(path_globs)
                     if self._entry(h, t).held
                     and not self.tables[h].held_by_setting(t)]
        if held_ties:
            coupled = self._parametric_reached(path_globs)

            def freed(var: str) -> bool:
                where = self.places(var, every=True)
                named = any(fnmatch.fnmatchcase(var, g)
                            or fnmatch.fnmatchcase(_unscoped(var), g)
                            for g in path_globs)
                return ((var in coupled or named)
                        and not any(self._entry(k, p).held for k, p in where))

            for h, t, variables in held_ties:
                if not any(freed(v) for v in variables):
                    blocked[self._canonical(h, t)] = None
        return sorted(blocked)

    # -- the caller's steering (WP-2103) --------------------------------
    def _matches(self, path_globs: list[str]) -> dict[str, list[tuple[int, str]]]:
        """Joint name → its ``(pattern, bare path)`` places, for every row
        ``path_globs`` reach under :meth:`set_vary`'s matching rule (bare or
        scoped name), locked and tied rows included."""
        hits: dict[str, list[tuple[int, str]]] = {}
        for h, table in enumerate(self.tables):
            for e in table.entries:
                canon = self._canonical(h, e.path)
                row = self.row_path(h, e)
                if any(fnmatch.fnmatchcase(canon, g) or fnmatch.fnmatchcase(row, g)
                       or fnmatch.fnmatchcase(e.path, g) for g in path_globs):
                    # keyed by the name ``parameters()`` prints, so a row tied
                    # onto per-pattern sources is one pattern's row to hold
                    hits.setdefault(row, []).append((h, e.path))
        return hits

    def refuse_numbered(self, path_globs: Iterable[str], *, past_end: bool = False) -> None:
        """:meth:`ParameterTable.refuse_numbered`, asked of every pattern's atoms."""
        globs = list(path_globs)
        for table in self.tables:
            table.refuse_numbered(globs)
        if past_end:
            self.tables[0].refuse_numbered(globs, past_end=True)

    def _refuse_unknown_literals(self, globs: list[str]) -> None:
        """An unknown literal is a typo, refused as the single fit refuses it."""
        self.refuse_numbered(globs, past_end=True)
        known = self.known_paths()
        for glob in globs:
            if is_literal_path(glob) and glob not in known:
                raise ValueError(f"unknown parameter path {glob!r} in this joint "
                                 "fit; a row per pattern is named "
                                 "'pattern.<h>.<path>', a shared one bare")

    def places(self, name: str, *, every: bool = False) -> list[tuple[int, str]]:
        """Each ``(pattern, bare path)`` a joint row name stands for (WP-2103).

        A bare shared path is one column every table holds; ``pattern.<h>.<path>``
        is pattern ``h``'s own row.  Refuses a name that is not a row of the
        joint fit as :meth:`row_names` spells them: a scoped shared path (one
        column, never one pattern's) and, unless ``every``, a bare per-pattern
        path (one row per pattern, so which one is the caller's to say) each
        name the spelling that is.  ``every`` reads a bare per-pattern path as
        every pattern's row, which is what a tie declared once means.
        """
        self.refuse_numbered([name], past_end=True)
        if name.startswith("pattern."):
            parts = name.split(".", 2)
            h = int(parts[1]) if len(parts) == 3 and parts[1].isdigit() else -1
            if not 0 <= h < self.n_patterns or parts[2] not in self.tables[h]._paths:
                raise ValueError(f"unknown parameter path {name!r} in this joint fit")
            if row_shared(self.sharing, self._entry(h, parts[2])):
                raise ValueError(
                    f"{parts[2]!r} is one column every pattern shares, so it has "
                    f"no row of pattern {h}'s own; name it bare, or make it a row "
                    "per pattern with Declaration(per_pattern=[...])")
            return [(h, parts[2])]
        where = [(h, name) for h, t in enumerate(self.tables) if name in t._paths]
        if not where:
            raise ValueError(f"unknown parameter path {name!r} in this joint fit")
        if not every and not row_shared(self.sharing, self._entry(where[0][0], name)):
            raise ValueError(
                f"{name!r} is a row per pattern; name one, 'pattern.<h>.{name}'")
        return where

    def _entry(self, h: int, path: str):
        return self.tables[h].entries[self.tables[h]._paths[path]]

    def _scale(self, h: int, path: str) -> float:
        """Pattern ``h``'s unit factor on ``path`` (WP-1131), 1 elsewhere."""
        return self.value_scales[h].get(path, 1.0) if h < len(self.value_scales) else 1.0

    def column_scale(self, path: str) -> float:
        """Pattern 0's factor on a shared ``path``: its copy over the column.

        1 except for a shared size beside a bank with a scan listed first,
        where the column is a bank's K/L in Å⁻¹ and pattern 0's copy
        is (180/π)·λ times it.  A shared row read off pattern 0's table is
        divided by it, value and esd alike, to print the column."""
        return self._scale(0, path)

    def set_values(self, values: dict[str, float]) -> None:
        """Set values by joint row name, every refusal made before any write.

        ``Refinement.set_values``' refusals, row by row in each pattern that
        holds it: a locked row is structurally fixed, a tied one names its
        sources, a value off the row's bounds would start the solver
        infeasible.  A shared size row is written in each pattern's own
        units, as construction writes it (WP-1131).  Dependents follow.  The
        rows written are recorded in :attr:`user_set`.
        """
        self.write_values(values, record=True)

    def write_values(self, values: dict[str, float], *, record: bool) -> None:
        """:meth:`set_values`' body; ``record`` says whether the caller wrote it.

        ``refit(result=)`` writes a saved answer back with ``record=False``,
        so its values never read as ones the caller set.
        """
        writes: list[tuple[int, str, float]] = []
        for name, value in values.items():
            for h, path in self.places(name):
                e = self._entry(h, path)
                declared = self._user_tie_at(h, path)
                if declared is not None and declared[1].expression is not None:
                    raise ValueError(
                        f"{name!r} follows {declared[1].describe()} (a user tie); "
                        "set the variables it reads instead")
                if e.locked:
                    raise ValueError(
                        f"{name!r} is structurally fixed (symmetry, or a "
                        "representation that owns this channel) and cannot be set")
                if e.tie is not None:
                    sources = ", ".join(repr(p) for p, _ in e.tie.terms)
                    raise ValueError(f"{name!r} follows {sources} as an affine "
                                     "tie; set its sources instead")
                v = float(value) * self._scale(h, path)
                if not (e.lo <= v <= e.hi):
                    raise ValueError(f"{name}={value} lies outside its bounds "
                                     f"[{e.lo / self._scale(h, path)}, "
                                     f"{e.hi / self._scale(h, path)}]")
                writes.append((h, path, v))
        touched = sorted({h for h, _, _ in writes})
        before = {h: {e.path: e.value for e in self.tables[h].entries}
                  for h in touched}
        for h, path, v in writes:
            self._entry(h, path).value = v
        for h in touched:
            self.tables[h].refresh_ties()
        if record:
            try:
                for h in touched:
                    self._refuse_past_limits(h, before[h])
            except ValueError:
                # these tables are the refinement's own: a refused edit
                # leaves them as they were
                for h in touched:
                    for e in self.tables[h].entries:
                        e.value = before[h][e.path]
                    self.tables[h].refresh_ties()
                raise
            self.user_set.update((h, path) for h, path, _ in writes)
        else:
            for h in touched:
                self.tables[h].holds_answer = True
        self.apply_to_models()
        self._rebuild_columns()

    def hold(self, path_globs: list[str] | str) -> list[str]:
        """Fix rows, whatever a plan asks: :meth:`write_settings` with ``False``.

        Globs match as :meth:`set_vary` matches them, so a shared row is fixed
        in every pattern and ``pattern.<h>.…`` fixes pattern ``h``'s own, and a
        row an equation or a tie onto a variable computes passes the fix to
        what it reads.  An unknown literal raises.  So does a literal naming a
        row that follows others (cubic ``b`` follows ``a``), naming them, since
        a fix there would stop nothing.  A pattern matching nothing is an empty
        sweep here, and ``JointRefinement.hold`` warns for it, as
        ``Refinement.hold`` does.  Returns the joint names newly fixed, sorted.
        A row a rigid body places is refused, as the single fit refuses it.
        """
        globs = [path_globs] if isinstance(path_globs, str) else list(path_globs)
        self._refuse_unknown_literals(globs)
        hits = self._matches(globs)
        for name, where in hits.items():
            for h, path in where:
                owner = self.tables[h].body_rows().get(path)
                if owner is not None:
                    raise ValueError(
                        f"cannot hold {name!r}: placed by rigid body {owner!r}; "
                        "hold the body's own origin, rotation and torsions instead")
        for glob in filter(is_literal_path, globs):
            named = self._matches([glob])
            if not named:
                raise ValueError(f"{glob!r} names no row of this joint fit")
            if self.setting_rows([glob]):
                continue
            for h, path in (place for where in named.values() for place in where):
                e = self._entry(h, path)
                if e.tie is not None and not e.locked:
                    raise ValueError(_follows_not_held(
                        glob, e, [self._canonical(h, src) for src, _ in e.tie.terms]))
        return sorted(self.write_settings(globs, False))

    def held_by(self, name: str) -> str | None:
        """Who holds the joint row ``name``: ``"caller"``, ``"origin"`` or ``None``.

        :meth:`ParameterTable.held_by <rietx.params.vector.ParameterTable.held_by>`
        asked of every table the row lives in (a bare per-pattern path is
        every pattern's row), so the answer is the tables', as the hold itself
        is.  ``"caller"`` wins
        where any table says so, as it does on one table.
        """
        who = {self.tables[h].held_by(p) for h, p in self.places(name, every=True)}
        return "caller" if "caller" in who else "origin" if "origin" in who else None

    def unhold(self, path_globs: list[str] | str) -> list[str]:
        """Undo :meth:`hold`; returns the joint names released, sorted.

        Globs reach the rows set ``False`` only, by the matching :meth:`hold`
        uses, and their setting goes back to ``None``.  A literal that reaches
        none is refused with the reason.  A released row stays at its value
        until something frees it.  A floating-origin hold (WP-1912) is the
        table's, not the caller's: its literal is refused, naming
        ``Phase.floating_origin``.
        """
        globs = [path_globs] if isinstance(path_globs, str) else list(path_globs)

        def fixed(some: list[str]) -> set[str]:
            return {self._canonical(h, p) for h, rows in self.setting_rows(some).items()
                    for p in rows if self.tables[h].setting(p) is False}

        for glob in filter(is_literal_path, globs):
            self._refuse_unknown_literals([glob])
            if fixed([glob]):
                continue
            origin = any(self._canonical(h, p) == glob
                         for h, t in enumerate(self.tables) for p in t.origin_holds)
            raise ValueError(
                f"{glob!r} is held to fix a floating origin, which is the "
                "structure's declaration: set Phase.floating_origin to None"
                if origin else f"{glob!r} is not held by this refinement")
        hits = sorted(fixed(globs))
        return sorted(self.write_settings(hits, None)) if hits else []

    def _tie_place(self, target: str, source: str) -> list[tuple[int, str, str]]:
        """Where a tie of ``target`` onto ``source`` lands: ``(h, target, source)``
        bare in pattern ``h``, every refusal that is about patterns made.

        One number across patterns is ``declare=``, never a tie, so a source
        in another pattern is refused, and a shared target cannot follow a
        per-pattern source (it would be a row per pattern under a shared
        name).
        """
        spelled = ("; one number across patterns is Declaration(shared=[...]), "
                   "never a tie")
        out = []
        for h, t in self.places(target, every=True):
            if source.startswith("pattern."):
                if not target.startswith("pattern."):
                    raise ValueError(
                        f"tying every pattern's {target!r} to {source!r} ties "
                        f"each pattern to one pattern's row{spelled}")
                (k, s), = self.places(source)
                if k != h:
                    raise ValueError(f"{target!r} and {source!r} are rows of "
                                     f"different patterns{spelled}")
            else:
                s = source
                if s not in self.tables[h]._paths:
                    raise ValueError(f"unknown parameter path {source!r} in "
                                     f"pattern {h}")
            if s == t:
                raise ValueError(f"{target!r} cannot be tied to itself")
            if self.sharing.is_shared(t) and not self.sharing.is_shared(s):
                raise ValueError(
                    f"{target!r} is shared and {source!r} is a row per pattern, "
                    f"so the tie would give {target!r} a value per pattern; "
                    "make it a row per pattern too with "
                    "Declaration(per_pattern=[...])")
            out.append((h, t, s))
        return out

    def _check_target(self, name: str, h: int, path: str) -> None:
        e = self._entry(h, path)
        declared = self._user_tie_at(h, path)
        if declared is not None:
            raise ValueError(f"{name!r} already follows {declared[1].describe()} "
                             "(a user tie); untie it first")
        if e.locked:
            raise ValueError(f"{name!r} is structurally fixed (symmetry, or a "
                             "representation that owns this channel) and "
                             "cannot be a tie target")
        if e.tie is not None:
            sources = ", ".join(repr(p) for p, _ in e.tie.terms)
            raise ValueError(f"{name!r} already follows {sources} (symmetry, or "
                             "a parametric equation), which outranks a user tie")

    def tie(self, spec: dict[str, tuple[list[tuple[str, float]], float]]) -> list[str]:
        """Declare linear ties ``{target: ([(source, c), ...], const)}`` as one move.

        Every name is a joint row name (:meth:`places`).  A bare target is
        tied in every pattern that holds it, each pattern's to its own source
        when the source is a row per pattern; ``pattern.<h>.…`` ties pattern
        ``h``'s alone.  ``Refinement.tie``'s refusals, per pattern: an unknown
        or locked end, an already-tied target, a tied model source (a variable
        may follow another), a self-tie, a zero coefficient and an implied
        value off the bounds.  Validated whole before any table is written,
        and every table put back if a write raises.
        """
        writes: list[tuple[int, str, AffineTie]] = []
        for target, (terms, const) in spec.items():
            by_h: dict[int, tuple[str, list[tuple[str, float]]]] = {}
            for source, c in terms:
                if source == target:
                    raise ValueError(f"{target!r} cannot be tied to itself")
                if c == 0.0:
                    raise ValueError(
                        f"a tie with scale 0 fixes {target!r} at {const}; that "
                        "is set_values" if len(terms) == 1 else
                        f"the term on {source!r} has coefficient 0; drop the term")
                for h, t, s in self._tie_place(target, source):
                    self._check_target(target, h, t)
                    src = self._entry(h, s)
                    if src.locked or (src.tie is not None and not is_variable_path(s)):
                        raise ValueError(
                            f"{source!r} is fixed or follows another parameter, so "
                            "it carries no freedom of its own; tie to what it "
                            "follows instead, or name a variable")
                    # a size row is stored in each pattern's units (WP-1131).
                    # The tie's coefficients are written against the source's
                    # physical value but a column holds value/f_s, so a scaled
                    # source would decode short by f_s in that pattern: refuse
                    # it, as ParameterTable.apply_value_scale does.
                    if self._scale(h, s) != 1.0:
                        raise ValueError(
                            f"{source!r} carries a value scale in pattern {h} "
                            "(a size across wavelengths, WP-1131); a tie's "
                            "sources must be unscaled")
                    by_h.setdefault(h, (t, []))[1].append(
                        (s, c * self._scale(h, t)))
            for h, (t, pairs) in by_h.items():
                e = self._entry(h, t)
                k = const * self._scale(h, t)
                parts = [c * self._entry(h, s).value for s, c in pairs]
                implied = landed(k + sum(parts), e.lo, e.hi,
                                 abs(k) + sum(map(abs, parts)))
                if not (e.lo <= implied <= e.hi):
                    f = self._scale(h, t)
                    raise ValueError(f"the tie puts {target}={implied / f:g} outside "
                                     f"its bounds [{e.lo / f}, {e.hi / f}]")
                writes.append((h, t, AffineTie(terms=tuple(pairs), const=k)))
        before = [{e.path: (e.value, e.tie, e.vary) for e in t.entries}
                  for t in self.tables]
        try:
            for h, t, tie in writes:
                self.tables[h].set_tie(t, tie)
            for h in sorted({h for h, _, _ in writes}):
                self.tables[h].refresh_ties()
                broken = [e for e in self.tables[h].entries
                          if e.value != before[h][e.path][0]
                          and not (e.lo <= e.value <= e.hi)]
                if broken:
                    e = broken[0]
                    raise ValueError(f"the tie implies {e.path}={e.value:g} in "
                                     f"pattern {h}, outside its bounds "
                                     f"[{e.lo:g}, {e.hi:g}]; loosen that bound "
                                     "or change the tie")
            self._rebuild_columns()
        except BaseException:
            for h, t, _ in writes:
                old = before[h][t][1]
                self.tables[h].set_tie(t, old)
            for h, table in enumerate(self.tables):
                for e in table.entries:
                    e.value, _, e.vary = before[h][e.path]
                table.refresh_ties()
            self._rebuild_columns()
            raise
        for target, (terms, const) in spec.items():
            self.user_ties[target] = TieSpec(terms=[(s, float(c)) for s, c in terms],
                                             const=float(const), user=True)
        self.apply_to_models()
        return list(spec)

    def tie_axial_ratios(self) -> dict[str, str]:
        """Tie H/L to S/L in every pattern that declares no slit height (WP-2012).

        ``Stage.tie_axial_ratios`` for a joint stage.  Each pattern's own pair decides
        (:func:`~rietx.model.forward.axial_tie_fits`), since each instrument
        has its own slit; a ratio the patterns share is one row, so there every
        pattern must allow it.  Returns ``{tied row: the row it follows}``.
        """
        from ..model.forward import AXIAL_PATHS, axial_tie_fits

        sl, hl = AXIAL_PATHS
        fits = [h for h, table in enumerate(self.tables) if axial_tie_fits(table)]
        if self.sharing.is_shared(hl):
            whole = len(fits) == self.n_patterns and self.sharing.is_shared(sl)
            rows = {hl: sl} if whole else {}
        else:
            rows = {self._canonical(h, hl): self._canonical(h, sl) for h in fits}
        if rows:
            self.tie({t: ([(s, 1.0)], 0.0) for t, s in rows.items()})
        return rows

    def axial_ties(self) -> dict[str, str]:
        """The standing ties of H/L to S/L as one number, by joint row name.

        What :meth:`tie_axial_ratios` makes, or a caller's own of the same form.
        ``leave_one_out`` makes them again on each refit (WP-2012).
        """
        from ..model.forward import AXIAL_PATHS

        sl, hl = AXIAL_PATHS
        return {t: spec.terms[0][0] for t, spec in self.user_ties.items()
                if _unscoped(t) == hl and spec.expression is None
                and spec.const == 0.0 and len(spec.terms) == 1
                and _unscoped(spec.terms[0][0]) == sl and spec.terms[0][1] == 1.0}

    def tie_expression(self, target: str, text: str) -> str:
        """Set ``target`` by a formula over named variables (WP-2118's ``expression=``).

        ``Refinement.tie(path, expression=...)``'s grammar and refusals: the
        formula reads ``vars.<name>`` variables and numbers only, it must read
        one, and its value at the variables' present values must be finite and
        inside the target's bounds.  A target per pattern meets the formula
        once in each pattern's table, as a parametric expression is installed.
        A displacement from where the fit began (a site DOF, a rigid-body
        increment) is refused, since no formula sets it absolutely.  Checked
        whole before any table is written.
        """
        if not isinstance(text, str):
            raise TypeError(f"expression must be text, got {type(text).__name__}")
        with reading(variable_remedy):
            expr = Expression(text)
        if not expr.names:
            raise ValueError(
                f"the expression {text!r} reads no variable, so it fixes "
                f"{target!r} at a number; that is set_values")
        where = self.places(target, every=True)
        for h, t in where:
            self._check_target(target, h, t)
            table = self.tables[h]
            if t in table.anchored_dof_paths or table._body_increment_kind(t):
                raise ValueError(
                    f"{target!r} is a displacement from where the fit began (a "
                    "site DOF or a rigid-body increment), so a formula cannot "
                    "set it absolutely; tie it linearly")
            if any(self._scale(k, t) != 1.0 for k in range(self.n_patterns)):
                raise ValueError(
                    f"{target!r} is stored in each pattern's own units (a size "
                    "across wavelengths, WP-1131), which a formula cannot "
                    "follow; tie it linearly")
            # a caller's tie reading the target would become the formula's
            # locked follower, a tie neither untie nor the register could name
            i = table._paths[t]
            for f in table.entries:
                if f.tie is None or f.path == t:
                    continue
                terms, _ = table._flatten(f.tie, (f.path,))
                declared = self._user_tie_at(h, f.path)
                if declared is not None and any(j == i for j, _ in terms):
                    raise ValueError(
                        f"{declared[0]!r} follows it (a user tie), so a formula "
                        f"on {target!r} would lock that row with it; untie "
                        f"{declared[0]!r} first, or tie it to the formula too")
            missing = [n for n in expr.names if f"vars.{n}" not in table._paths]
            if missing:
                raise ValueError(
                    f"the expression for {target!r} reads {missing[0]!r}, which "
                    "is not a declared variable.  A formula reads named "
                    f"variables and numbers only: add_variable({missing[0]!r}, "
                    "value) first")
            if self.sharing.is_shared(t) and not all(
                    self.sharing.is_shared(f"vars.{n}") for n in expr.names):
                raise ValueError(
                    f"{target!r} is shared and the formula reads a variable per "
                    "pattern; make the target a row per pattern too with "
                    "Declaration(per_pattern=[...])")
            at = {n: self._entry(h, f"vars.{n}").value for n in expr.names}
            value, slopes = expr.gradient(at, list(expr.names))
            e = self._entry(h, t)
            value = landed(float(value), e.lo, e.hi, sum(
                abs(float(g) * at[n])
                for g, n in zip(slopes, expr.names, strict=True)))
            if not math.isfinite(value):
                raise ValueError(f"the expression {text!r} gives {target}={value} "
                                 "at the variables' present values; set them "
                                 "where it is defined")
            if not (e.lo <= value <= e.hi):
                raise ValueError(f"tying {target} to {text} implies "
                                 f"{target}={value:g}, outside its bounds "
                                 f"[{e.lo:g}, {e.hi:g}]; loosen that bound or set "
                                 "the variables nearer")
        # the table's own refusals (a follower reading the target beside
        # another source) are asked of a copy of every table first, so a
        # refusal leaves every table as it was
        for live in (False, True):
            for h, t in where:
                table = self.tables[h] if live else copy.deepcopy(self.tables[h])
                # ``Declaration.held``'s mark; a setting of False needs no lift
                held = self._entry(h, t).held and not table.held_by_setting(t)
                if held:
                    table.set_held([t], False)
                table.add_expression(t, expr,
                                     variables={n: f"vars.{n}" for n in expr.names})
                if held:
                    table.set_held([t], True)
        self.user_ties[target] = TieSpec(expression=text, user=True)
        self._rebuild_columns()
        self.apply_to_models()
        return target

    def untie(self, path_globs: list[str] | str) -> list[str]:
        """Release the caller's ties; returns the joint names released.

        Globs match the declared ties only, so symmetry and a parametric
        equation are never reached: a declared name by its joint name or its
        bare path, as :meth:`unhold` matches, and a bare tie of a row per
        pattern in the patterns a ``pattern.<h>.`` glob names (the others keep
        theirs, declared scoped).  A literal that is not a user tie is
        refused with the reason, and nothing is released unless all is.  An untied row comes back **fixed** at the
        value its tie last gave it.
        """
        globs = [path_globs] if isinstance(path_globs, str) else list(path_globs)
        self.refuse_numbered(globs, past_end=True)

        # a declared name matches as ``unhold`` matches one: by its joint name
        # or its bare path, so a tie declared per pattern is released by the
        # bare path too
        def reached(n: str, g: str) -> bool:
            return fnmatch.fnmatchcase(n, g) or fnmatch.fnmatchcase(_unscoped(n), g)

        hits = [n for n in self.user_ties if any(reached(n, g) for g in globs)]
        # and a bare tie of a row per pattern is released in the patterns a
        # scoped glob names, the other patterns keeping theirs, declared scoped
        part: dict[str, list[int]] = {}
        for n in self.user_ties:
            if n in hits or n.startswith("pattern."):
                continue
            hs = [h for h, t in self.places(n, every=True)
                  if not self.sharing.is_shared(t)
                  and any(fnmatch.fnmatchcase(f"pattern.{h}.{t}", g) for g in globs)]
            if hs:
                part[n] = hs
        released = [*hits, *(f"pattern.{h}.{n}" for n, hs in part.items() for h in hs)]
        for glob in globs:
            if not is_literal_path(glob) or glob in released or any(
                    reached(n, glob) for n in hits):
                continue
            self._refuse_unknown_literals([glob])
            raise ValueError(f"{glob!r} is not tied by this refinement; a tie "
                             "symmetry or a parametric equation holds is not "
                             "the caller's to release")
        where = [(n, h, t) for n in hits for h, t in self.places(n, every=True)]
        where += [(n, h, n) for n, hs in part.items() for h in hs]
        formula = {n for n in (*hits, *part) if self.user_ties[n].expression is not None}
        for n, h, t in where:
            if n not in formula and self._entry(h, t).locked:
                raise ValueError(
                    f"cannot untie {n!r}: its row in pattern {h} is structurally "
                    "fixed now, so nothing was released")
        before = {h: copy.deepcopy(self.tables[h]) for h in {h for _, h, _ in where}}
        held = {h: table.model_values() for h, table in before.items()}
        for n, h, t in where:
            if n in formula:
                self.tables[h].remove_expression(t)
            else:
                self.tables[h].set_tie(t, None)
            # what the tie left past a limit stays where the model has it
            e = self._entry(h, t)
            if e.value != held[h][t]:
                e.value = held[h][t]
                self.tables[h].refresh_ties()
        kept: dict[str, TieSpec] = {}
        for n, spec in self.user_ties.items():
            if n in hits:
                continue
            if n in part:
                kept.update((f"pattern.{h}.{t}", spec)
                            for h, t in self.places(n, every=True)
                            if h not in part[n])
            else:
                kept[n] = spec
        if released:
            try:
                self._rebuild_columns()
            except ValueError:
                # a free column of the last fit's is refused without the tie
                for h, table in before.items():
                    self.tables[h] = table
                self._rebuild_columns()
                raise
            self.apply_to_models()
        self.user_ties.clear()
        self.user_ties.update(kept)
        return released

    def remove_variable(self, name: str) -> str:
        """Drop ``vars.<name>`` from every table; returns its path.

        ``Refinement.remove_variable``'s refusals: a name never declared, and a
        variable something follows, naming what does.  Here that is a caller's
        tie or an expression equation, which holds for the life of the fit.  A
        tie whose target is the variable goes with it.
        """
        path = f"vars.{name}"
        coefficients = {p: r.name for r in self.parametric for p in r.paths}
        if path in coefficients:
            raise ValueError(f"{path!r} is a coefficient of the parametric equation "
                             f"{coefficients[path]!r}, not a variable")
        declared = sorted({e.path for t in self.tables for e in t.entries
                           if is_variable_path(e.path)} - set(coefficients))
        if path not in declared:
            raise ValueError(f"no variable named {name!r}; declared: "
                             f"{[p[len('vars.'):] for p in declared] or 'none'}")
        if equations := [r.name for r in self.expressions if path in r.paths]:
            raise ValueError(
                f"{path!r} is read by the parametric equation {equations[0]!r}, which "
                "this fit was built with; construct the JointRefinement again "
                "without that equation")
        dependents = sorted(t for t, spec in self.user_ties.items()
                            if path in map(_unscoped, spec.sources))
        if dependents:
            raise ValueError(
                f"{path!r} still has {len(dependents)} dependent(s) "
                f"({', '.join(dependents[:5])}{'…' if len(dependents) > 5 else ''}); "
                "untie them first, or the ties would be left naming a parameter "
                "that no longer exists")
        if own := [t for t in self.user_ties if _unscoped(t) == path]:
            self.untie(own)
        for table in self.tables:
            if path in table._paths:      # a variable per pattern may skip one
                table.remove_parameter(path)
        self._fixed_variables.discard(path)
        self.user_set = {place for place in self.user_set if place[1] != path}
        self._rebuild_columns()
        return path

    def add_variable(self, name: str, param: Parameter) -> str:
        """Add ``vars.<name>`` to every table, a column of the caller's own.

        One shared column, or a column per pattern when ``declare`` names the
        path per pattern.  Fixed until a stage frees it: a glob naming
        ``vars.<name>``, or (unless ``param.vary`` is ``False``) a glob
        reaching a row a user tie puts on it, as a parametric expression's
        variables are freed (:meth:`_parametric_reached`).
        """
        if not name or not name.isidentifier():
            raise ValueError(f"variable name {name!r} must be a single identifier")
        path = f"vars.{name}"
        if any(path in t._paths for t in self.tables):
            raise ValueError(f"variable {name!r} already exists in this joint fit")
        for table in self.tables:
            self._add_variable(table, path, param)
        if param.vary is False:
            self._fixed_variables.add(path)
        self._rebuild_columns()
        return path

    @staticmethod
    def _add_variable(table: ParameterTable, path: str, param: Parameter) -> None:
        """``param`` as ``path`` in one table, fixed until something frees it.

        Its ``vary`` is the refine setting.  A ``True`` is written after the
        entry, so no table holds a free column the others lack before a fit.
        """
        table.add_parameter(path, float(param.value),
                            vary=False if param.vary is False else None,
                            lo=param.min, hi=param.max, unit=param.unit)
        if param.vary:
            table.change_setting([path], True)

    # -- the refine settings (WP-2341, the joint rule) ------------------
    def _refuse_clashing_settings(self) -> None:
        """Refuse a shared column two patterns give different refine settings.

        A row per pattern takes its own pattern's.  A shared column is one
        number, so it needs one answer; the structure gives every pattern the
        same one, and a shared instrument path is where two can meet.
        """
        given: dict[str, dict[int, bool | None]] = {}
        for h, table in enumerate(self.tables):
            for e in table.entries:
                if e.tie is None and not e.locked and self.sharing.is_shared(e.path):
                    given.setdefault(e.path, {})[h] = table.setting(e.path)
        for path, by_h in given.items():
            if len(set(by_h.values())) > 1:
                said = ", ".join(f"pattern {h} {v}" for h, v in by_h.items())
                raise ValueError(
                    f"{path} is one column every pattern shares, and the patterns "
                    f"give it different refine settings ({said}). Give its vary "
                    "one value on every pattern's model, or make it a row per "
                    f"pattern with Declaration(per_pattern=[{path!r}])")

    def setting_rows(self, path_globs: list[str], *, every_variable: bool = True
                     ) -> dict[int, list[str]]:
        """Pattern → the rows a setting given to ``path_globs`` lands on.

        :meth:`set_vary`'s matching rule, and its reach: a glob matching the
        target of an equation or of a tie onto a variable names the
        coefficients or variables that carry it.  ``every_variable`` includes
        the ones declared ``vary=False``, for a caller changing that.
        """
        carried = (self._reached_whatever_is_fixed(path_globs) if every_variable
                   else self._parametric_reached(path_globs))
        rows: dict[int, list[str]] = {}
        for h, table in enumerate(self.tables):
            for e in table.entries:
                canon = self._canonical(h, e.path)
                if canon in carried or (
                        any(fnmatch.fnmatchcase(canon, g)
                            or fnmatch.fnmatchcase(e.path, g) for g in path_globs)
                        and table.takes_setting(e.path)
                        and self._user_tie_at(h, e.path) is None):
                    rows.setdefault(h, []).append(e.path)
        return rows

    def rows_with_setting(self, value: bool) -> set[str]:
        """The joint rows whose refine setting is ``value``."""
        return {self._canonical(h, p) for h, table in enumerate(self.tables)
                for p in table.paths_with_setting(value)}

    def free_rows(self) -> set[str]:
        """The joint rows free now, a tied row left out."""
        return {self._canonical(h, e.path) for h, table in enumerate(self.tables)
                for e in table.entries if e.vary and e.tie is None}

    def write_settings(self, path_globs: list[str], vary: bool | None, *,
                       undecided_only: bool = False) -> list[str]:
        """Write the refine setting ``vary``; returns the joint rows it changed.

        On each pattern's own models and table.  A variable or an equation's
        coefficient has no ``Parameter`` on a model, so its setting lives here.
        """
        self._refuse_unknown_literals(path_globs)
        rows = self.setting_rows(path_globs, every_variable=not undecided_only)
        before = [{e.path: t.setting(e.path) for e in t.entries} for t in self.tables]
        for h, paths in rows.items():
            table = self.tables[h]
            if undecided_only:
                paths = [p for p in paths if table.setting(p) is None]
            if vary is True:
                literal = {q for q in path_globs if is_literal_path(q)}
                at_zero = [e.path for e in table.entries
                           if table._box_glob_skip(e, ["*"])]
                paths = [p for p in paths if p not in at_zero or p in literal
                         or self._canonical(h, p) in literal]
            own = table.model_parameters(self.structures[h], self.instruments[h])
            missed = set(table.write_setting(
                self.structures[h], self.instruments[h],
                [p for p in paths if not (p.startswith("vars.") and p not in own)], vary))
            if missed:
                raise RuntimeError(f"set_vary found no model field for {sorted(missed)[:5]}")
            table.change_setting(paths, vary)
            for p in paths:
                if is_variable_path(p):
                    (self._fixed_variables.add if vary is False
                     else self._fixed_variables.discard)(p)
        self._rebuild_columns()
        changed: dict[str, None] = {}
        for h, table in enumerate(self.tables):
            for e in table.entries:
                if (e.tie is None and not e.locked
                        and before[h].get(e.path) != table.setting(e.path)):
                    changed[self._canonical(h, e.path)] = None
        return list(changed)

    def would_free(self, path_globs: list[str]) -> list[str]:
        """The joint rows :meth:`set_vary` would free, with nothing touched.

        ``JointRefinement.fit`` also reads it, to settle a plan's ``"auto"``
        closing window (#1854).
        """
        coupled = self._parametric_reached(path_globs)
        out: dict[str, None] = {}
        for h, table in enumerate(self.tables):
            hit = [e.path for e in table.entries
                   if e.tie is None and not e.locked and (
                       self._canonical(h, e.path) in coupled or any(
                           fnmatch.fnmatchcase(self._canonical(h, e.path), g)
                           or fnmatch.fnmatchcase(e.path, g) for g in path_globs))]
            out.update((self._canonical(h, p), None) for p in table.would_free(hit))
        return list(out)

    def row_path(self, h: int, entry) -> str:
        """The name pattern ``h``'s ``entry`` goes by in the joint result.

        Bare when the entry is one column of the joint fit, ``pattern.h.``-scoped
        when it is a row per pattern (:func:`row_shared`).  It differs from
        :meth:`_canonical` only for a tied row whose sources are per
        pattern, which ``_canonical`` names bare by its own path.
        """
        return entry.path if row_shared(self.sharing, entry) else f"pattern.{h}.{entry.path}"

    def _names(self, h: int) -> set[str]:
        """Every name a glob can match in pattern ``h``: bare and scoped.

        The scoped names include :meth:`row_path`'s, so every path the joint
        result and ``JointRefinement.parameters()`` print is a known
        one, and a literal copied from either is never ``STAGE_PATH_UNKNOWN``.
        """
        names: set[str] = set()
        for e in self.tables[h].entries:
            names.add(e.path)
            names.add(self._canonical(h, e.path))
            names.add(self.row_path(h, e))
        return names

    def known_paths(self) -> set[str]:
        """Every name a glob can match in any pattern: bare and scoped."""
        known: set[str] = set()
        for h in range(self.n_patterns):
            known |= self._names(h)
        return known

    def unknown_paths(self, path_globs: list[str]) -> list[str]:
        """The paths naming no entry in any pattern (WP-1414).

        :meth:`ParameterTable.unknown_paths` across the stack, under this
        table's matching rule: a literal is known when it is a bare path of
        some pattern or a scoped one (``pattern.1.instrument.zero_shift``), so
        ``pattern.7.…`` on a three-pattern fit is unknown however real its tail.
        """
        self.refuse_numbered(path_globs)
        return unknown_paths_among(path_globs, self.known_paths())

    def unreached_patterns(self, path_globs: list[str]) -> dict[int, list[str]]:
        """Patterns a stage's globs reached elsewhere and not here (WP-1414).

        Maps each such pattern to the globs that did reach another one, in
        plan order.  Pattern ``h`` is unreached when no glob *addressing* it
        matched any of its rows, while one of those same globs matched a row
        of another pattern.  Issue #265's joint fit is the case:
        ``instrument.profile.*`` freed four rows on the one
        constant-wavelength pattern and none on any bank, and the result
        said ``converged``.

        Three things keep this silent where silence is right. **Matched, not
        freed**: a row that exists and is locked, tied or held was reached,
        and the reason it stayed is ``ParameterRow.held_because``'s to give —
        a capillary's force-fixed ``sample_displacement`` is not a miss. A
        glob **scoped** to another pattern does not address this one, so a
        plan that targets one pattern on purpose says nothing about the
        rest. And a glob that matched **nowhere** is the single-pattern
        case, silent for the reason :func:`~rietx.params.vector.is_literal_path`
        gives.

        Scoped means one of two spellings.  A ``pattern.<seg>.`` prefix addresses
        the patterns ``<seg>`` admits, so ``pattern.*.…`` still means every
        one.  Any other glob addresses every pattern if it matched a **bare**
        path anywhere, which is how a plan written for one pattern is
        spelled, and otherwise only the patterns whose scoped names it
        matched: ``*.1.instrument.zero_shift`` reaches pattern 1 by its
        scope and is aimed there, never a miss on pattern 0.

        What it cannot tell apart, and so reports: a component one pattern
        declares and another does not (a hump, a surface roughness) is
        reached on one side only by construction. That is a true statement
        about the stage, at ``info``.
        """
        n = self.n_patterns
        names = [self._names(h) for h in range(n)]
        bare = [{e.path for e in table.entries} for table in self.tables]
        globs = list(dict.fromkeys(path_globs))
        hit = {g: [any(fnmatch.fnmatchcase(p, g) for p in names[h])
                   for h in range(n)]
               for g in globs}
        written_bare = {g: any(fnmatch.fnmatchcase(p, g)
                               for h in range(n) for p in bare[h])
                        for g in globs}

        def addresses(g: str, h: int) -> bool:
            if g.startswith("pattern."):
                return fnmatch.fnmatchcase(str(h), g.split(".", 2)[1])
            return written_bare[g] or hit[g][h]

        out: dict[int, list[str]] = {}
        for h in range(n):
            mine = [g for g in hit if addresses(g, h)]
            if any(hit[g][h] for g in mine):
                continue
            elsewhere = [g for g in mine
                         if any(hit[g][k] for k in range(n) if k != h)]
            if elsewhere:
                out[h] = elsewhere
        return out

    def seed_floored(self, scoped_paths: list[str], value: float) -> list[str]:
        """Lift free rows bounded below at 0 up to ``value`` (per pattern);
        see the single-pattern :meth:`ParameterTable.seed_floored`.

        A shared column is seeded in every pattern or in none.  Each
        pattern's box is its own (WP-1131), so a seed can fit under one
        pattern's upper bound and not another's; written in some, the
        patterns would disagree about one column and the last write would
        win ``x0``.
        """
        wants = []
        for h in range(len(self.tables)):
            want = [self._unscope(h, p) for p in scoped_paths
                    if self._owner(p) in (None, h)]
            wants.append([w for w in want if w is not None])
        declined = {p for h, table in enumerate(self.tables) for p in wants[h]
                    if self.sharing.is_shared(p)
                    and table._floor_seed_target(p, value) is None}
        seeded: list[str] = []
        for h, table in enumerate(self.tables):
            want = [p for p in wants[h] if p not in declined]
            for p in table.seed_floored(want, value):
                # once per shared column, as :meth:`set_vary` returns it
                if self._canonical(h, p) not in seeded:
                    seeded.append(self._canonical(h, p))
        if seeded:
            self._rebuild_columns()
        return seeded

    def seed_stephens(self, scoped_paths: list[str],
                      microstrain: float) -> list[str]:
        """Put each freed, all-zero Stephens block on the isotropic ray (per
        pattern); see the single-pattern :meth:`ParameterTable.seed_stephens`.

        S_HKL are λ-free, so the default sharing gives one block to every
        pattern, and :meth:`seed_floored`'s rule holds: a shared block is
        seeded in every pattern or in none.  It is declined when any
        pattern's copy is not all zero.  The ray reads the cell, so under a
        per-pattern cell (``Declaration(per_pattern=["phases.*.cell.*"])``)
        each pattern would compute its own; a shared block takes
        **pattern 0's ray** in all of them.  That start is inside every
        pattern's cone, which is all a seed needs, while seeding each
        pattern from its own cell would give one column several values and
        the last write would win ``x0``.  A block the sharing gives each
        pattern whole (every DOF of it per-pattern) is seeded from that
        pattern's own cell, as a single fit would seed it.  A block with
        any DOF shared, freed or not, takes pattern 0's ray, since its
        shared column can hold only one value.
        """
        if microstrain <= 0.0:
            return []
        wants = []
        for h in range(len(self.tables)):
            want = [self._unscope(h, p) for p in scoped_paths
                    if self._owner(p) in (None, h)]
            wants.append([w for w in want if w is not None
                          and ".microstrain.dof." in w])

        def base(p: str) -> str:
            return p.rpartition(".microstrain.dof.")[0]

        bases = {base(p) for w in wants for p in w}
        own = {b for b in bases if self._stephens_per_pattern(b)}
        shared = bases - own
        declined = {b for b in shared for h, table in enumerate(self.tables)
                    if b not in table._stephens_seedable(
                        [p for p in wants[h] if base(p) == b])}
        seeded: list[str] = []
        for h, table in enumerate(self.tables):
            joint = [p for p in wants[h] if base(p) in shared - declined]
            mine = [p for p in wants[h] if base(p) in own]
            done = (table.seed_stephens(joint, microstrain, ray_from=self.tables[0])
                    + table.seed_stephens(mine, microstrain))
            for p in done:
                if self._canonical(h, p) not in seeded:
                    seeded.append(self._canonical(h, p))
        if seeded:
            self._rebuild_columns()
        return seeded

    def _stephens_per_pattern(self, b: str) -> bool:
        """Whether every DOF of phase base ``b``'s Stephens block, freed or
        not, is each pattern's own (:meth:`seed_stephens`)."""
        n = max(len(t._strain_unit.get(b, ())) for t in self.tables)
        return n > 0 and not any(
            self.sharing.is_shared(f"{b}.microstrain.dof.{k}") for k in range(n))

    def move_stephens_onto_ray(self, outside: dict[int, list[str]],
                               microstrain: float) -> dict[str, float]:
        """Put each Stephens block that starts outside a pattern's cone on
        the isotropic ray; see the single-pattern
        :meth:`ParameterTable.move_stephens_onto_ray` (WP-2018 C12).

        ``outside`` maps a pattern to the ``phases.i`` bases whose cone its
        start violates.  :meth:`seed_stephens`' sharing rule holds: a block
        with any DOF shared moves in every pattern, on pattern 0's ray, since
        its shared column holds one value and that ray is inside every
        pattern's cone; a block each pattern has whole moves in the pattern
        whose cone it left, from that pattern's own cell.  Returns each joint
        column written, at its value before the move.
        """
        shared = sorted({b for bases in outside.values() for b in bases
                         if not self._stephens_per_pattern(b)})
        moved: dict[str, float] = {}
        for h, table in enumerate(self.tables):
            mine = [b for b in outside.get(h, ()) if self._stephens_per_pattern(b)]
            before = {**table.move_stephens_onto_ray(shared, microstrain,
                                                     ray_from=self.tables[0]),
                      **table.move_stephens_onto_ray(mine, microstrain)}
            for p, v in before.items():
                moved.setdefault(self._canonical(h, p), v)
        if moved:
            self._rebuild_columns()
        return moved

    # -- combined column layout ----------------------------------------
    def _rebuild_columns(self, *, settled: bool = False) -> None:
        """Recompute the shared/per-pattern combined column layout.

        Shared free columns come first (in pattern 0's order, and asserted
        identical across patterns — same structure copy, same globs), then
        each pattern's per-pattern free columns in turn.  ``_col_map[h][c]``
        is the combined index of pattern ``h``'s c-th free column.

        ``settled`` says a stage's free set is complete (:meth:`settle_cells`),
        and only then does what stays put keep a wavelength beside a
        standard from refining.  Before that the stage may still free the cell, or
        there is no stage yet: a wavelength set to refine is free in the table
        as it is built (review of PR #1575, round 5).
        """
        shared_order: list[str] = []
        shared_seen: set[str] = set()
        per_hist_paths: list[list[str]] = [[] for _ in self.tables]
        shared_sets: list[set[str]] = []
        for h, table in enumerate(self.tables):
            sset: set[str] = set()
            for p in table.free_paths:
                if self.sharing.is_shared(p):
                    sset.add(p)
                    if p not in shared_seen:
                        shared_seen.add(p)
                        shared_order.append(p)
                else:
                    per_hist_paths[h].append(p)
            shared_sets.append(sset)
        for h, sset in enumerate(shared_sets):
            if sset != shared_seen:
                missing = sorted(shared_seen - sset)
                extra = sorted(sset - shared_seen)
                raise ValueError(
                    f"pattern {h} disagrees on the shared free set "
                    f"(missing {missing[:3]}, extra {extra[:3]}); shared "
                    "parameters must be freed identically in every pattern")
        if self._column_anchor:
            # a parametric coefficient takes the column its target would have
            # had (WP-1325): the order is then the one a plain shared target
            # gives, which is what makes a ``constant`` declaration the same
            # solve as ``refine_joint`` bit for bit (a permuted normal matrix
            # is factorised in another order).  Every other column keeps
            # pattern 0's entry order, which is the order above.
            pos = {e.path: i for i, e in enumerate(self.tables[0].entries)}
            shared_order.sort(key=lambda p: (pos[self._column_anchor.get(p, (p, 0))[0]],
                                             self._column_anchor.get(p, (p, 0))[1]))

        shared_index = {p: k for k, p in enumerate(shared_order)}
        combined_paths = list(shared_order)
        per_hist_index: list[dict[str, int]] = [{} for _ in self.tables]
        for h in range(len(self.tables)):
            for p in per_hist_paths[h]:
                per_hist_index[h][p] = len(combined_paths)
                combined_paths.append(f"pattern.{h}.{p}")

        n = len(combined_paths)
        col_map: list[np.ndarray] = []
        x0 = np.zeros(n, dtype=np.float64)
        lo = np.full(n, -np.inf, dtype=np.float64)
        hi = np.full(n, np.inf, dtype=np.float64)
        for h, table in enumerate(self.tables):
            free = table.free_paths
            idx = np.array(
                [shared_index[p] if self.sharing.is_shared(p) else per_hist_index[h][p]
                 for p in free], dtype=np.int64)
            col_map.append(idx)
            xh = table.x0()
            loh, hih = table.bounds()
            # shared columns get identical values from each pattern (harmless
            # overwrite); per-pattern columns are written once.
            x0[idx] = xh
            # bounds are **intersected**, not overwritten.  A shared column has
            # to satisfy every pattern's bound, and since WP-1131 the
            # patterns can genuinely disagree about one: a size cap is a
            # physical limit on each pattern's own coefficient, which the
            # value scale divides by a different factor per pattern.  Identity
            # wherever they agree — which is every bound the three per-stage
            # freezes set, since each is made to agree deliberately — so this is
            # bit-identical on every joint fit that predates the scaling.
            lo[idx] = np.maximum(lo[idx], loh)
            hi[idx] = np.minimum(hi[idx], hih)

        # The wavelength fence, asked where the whole set is visible.  A
        # wavelength is per-pattern under the default sharing rule (it starts
        # with ``instrument.``), so the scoped ``pattern.h.…`` name is what a user
        # reads and what the refusal must name — the rule reads the *unscoped*
        # tail and reports the scoped path.  Asked after every column rebuild
        # rather than only at construction, because a staged plan frees its
        # globs one stage at a time and every :meth:`set_vary` ends here.
        # How many could be free: a shared λ is one, and a secondary line's
        # is locked to line 0, so neither is counted twice in the refusal.
        n_wavelengths = len({e.path if self.sharing.is_shared(e.path) else (h, e.path)
                             for h, t in enumerate(self.tables) for e in t.entries
                             if _is_wavelength(e.path) and not e.locked})
        # ``SharingMap`` decides sharing per *path*, not per (path, pattern),
        # so a per-pattern cell is per-pattern everywhere; that picks the
        # refusal's wording, while which λ is refused is the pin rule's.
        cell_shared = all(
            self.sharing.is_shared(e.path) for t in self.tables
            for e in t.entries if ".cell." in e.path)
        pins = self.wavelength_pin_sets(blocks=settled)
        unpinned = [p for p in combined_paths if _is_wavelength(_unscoped(p))
                    and not all(pins[h] for h in self._hists_of(p))]
        if unpinned:
            # with a standard in reach, a bank or what stays put refuses it
            reach = self.wavelength_pin_sets(blocks=False, bank=False)
            check_wavelength_freedom(
                unpinned, n_wavelengths, len(self.tables), cell_shared=cell_shared,
                blocked=[p for p in unpinned
                         if all(reach[h] for h in self._hists_of(p))],
                bank=self._has_bank(),
                notes=self._said((h, self.tables[h]._unpinned()) for h in sorted(
                    {h for p in unpinned for h in self._hists_of(p) if not pins[h]})))
        # its time-of-flight form, where a bank's DIFC is the d-scale (T-5b)
        check_calibration_freedom(self, combined_paths, cell_shared=cell_shared,
                                  moving=set(self._moving_scoped()))

        self.shared_paths = shared_order
        self.per_hist_paths = per_hist_paths
        self._combined_paths = combined_paths
        self._col_map = col_map
        self._x0 = x0
        self._lo = lo
        self._hi = hi
        self.n_shared = len(shared_order)

    def _hists_of(self, path: str) -> range | list[int]:
        """The patterns a combined path belongs to: its scope, or all."""
        if path.startswith("pattern."):
            return [int(path.split(".", 2)[1])]
        return range(len(self.tables))

    def wavelength_pins(self, *, freed: int | None = None,
                        moving: Collection[str] = ()) -> list[str | None]:
        """Per pattern, one thing that pins its d scale, or ``None``: the first
        of :meth:`wavelength_pin_sets`."""
        return [pins[0] if pins else None
                for pins in self.wavelength_pin_sets(freed=freed, moving=moving)]

    def wavelength_pin_sets(self, *, freed: int | None = None,
                            moving: Collection[str] = (),
                            blocks: bool = True,
                            bank: bool = True) -> list[tuple[str, ...]]:
        """Per pattern, all that pins its d scale (:func:`wavelength_pin_sets`).

        The joint fence's one predicate, read by the refusal in the column
        rebuild, by ``ParameterRow.needs_held_cell`` and by the clause of
        ``WAVELENGTH_CALIBRATION``.  A pattern's line-0 wavelength held is a
        pin; so is a cell the caller fixed of a phase in it (a standard in the
        mixture, WP-2148; :meth:`ParameterTable.cell_pins`).  A shared cell is one node across the patterns,
        so a free shared cell carries a pin from one pattern to the rest —
        the "one held, N − 1 free" count is this rule's special case.

        ``freed`` asks the question a row's ``needs_held_cell`` asks: would the
        scale stay pinned if pattern ``freed``'s wavelength were free too?

        ``moving`` is :meth:`ParameterTable.wavelength_pin`'s, in this table's
        scoped spelling: the run's own holds (a support hold, a collapse),
        read as free in each pattern that owns them, so a clause worded after
        the last stage names the pin the fence admitted λ against and not a
        phase the run froze (review of PR #1575, item 2).

        ``blocks=False`` leaves out what stays put at a value nobody vouches for
        (:meth:`ParameterTable.wavelength_blocks`), and ``bank=False`` a
        time-of-flight bank, to ask whether that is all that keeps a standard from
        pinning.  A bank's calibration and its line shape each take up an error
        and hand it on through a shared cell, so in a fit with one a λ refines only
        where the count of WP-1134 admits it (:meth:`_one_is_held`).
        """
        held, cells, columns, owned = self._scales(freed, moving)
        undecided = self._undecided_cells_pin(freed, owned)
        for h, table in enumerate(self.tables):
            for ip, path in table.cell_pins(moving=owned[h],
                                            undecided_pins=undecided).items():
                key, shared = self._cell_key(h, ip)
                cells[h][key] = (None if path is None
                                 else path if shared else f"pattern.{h}.{path}")
        bank = bank and self._has_bank() and not undecided
        return wavelength_pin_sets(held, cells, columns, [
            bank or (blocks and table.wavelength_blocks(moving=mv, undecided_pins=undecided))
            for table, mv in zip(self.tables, owned, strict=True)],
            held_despite=self._one_is_held(freed))

    def _has_bank(self) -> bool:
        return any(ins.source.kind == "neutron_tof" for ins in self.instruments)

    def _cell_key(self, h: int, ip: str) -> tuple[object, bool]:
        """The key of phase ``ip``'s cell in pattern ``h``, the same wherever it
        is shared, and whether it is."""
        shared = self.sharing.is_shared(f"phases.{ip}.cell.a")
        return (ip if shared else (h, ip)), shared

    def _scales(self, freed: int | None, moving: Collection[str]):
        """What :func:`wavelength_pin_sets` reads of each pattern: whether its λ
        is held, the cells in it, its λ column, and ``moving`` in its spelling."""
        lams = [[e for e in table.entries
                 if _is_wavelength(e.path) and not e.locked] for table in self.tables]
        # one shared λ is one column, so its patterns share one scale, and
        # freeing it in one frees it in all of them
        columns: list[object] = [
            "shared" if rows and self.sharing.is_shared(rows[0].path) else h
            for h, rows in enumerate(lams)]
        held = [bool(rows) and not (freed is not None and columns[h] == columns[freed])
                and not any(table._row_moves(e) for e in rows)
                for h, (table, rows) in enumerate(zip(self.tables, lams, strict=True))]
        owned = [{q for p in moving if (q := self._unscope(h, p)) is not None}
                 for h in range(len(self.tables))]
        cells = [{self._cell_key(h, ip)[0]: None for ip in table.cell_pins(moving=owned[h])}
                 for h, table in enumerate(self.tables)]
        return held, cells, columns, owned

    def wavelength_doubts(self, h: int, *, moving: Collection[str] = ()) -> list[str]:
        """What pattern ``h``'s refined λ was measured beside and nobody vouches
        for, in any pattern linked to it (:meth:`ParameterTable.wavelength_doubts`).

        The fence admits such a λ against another pattern's held one, as it did
        before WP-2148, and the result says so.  That held λ is itself in doubt
        where nobody fixed it (:meth:`_undecided_wavelengths`)."""
        held, cells, columns, owned = self._scales(None, moving)
        first = linked_patterns(cells, columns)
        own = [k for k, f in enumerate(first) if f == first[h]]
        beside = any(held[k] for k in own)
        return [*self._said((k, self.tables[k].wavelength_doubts(moving=owned[k], beside=beside))
                            for k in own),
                *self._undecided_wavelengths(h, columns, owned)[1]]

    def _undecided_wavelengths(self, h: int, columns: Sequence[object],
                               owned: Sequence[Collection[str]]) -> tuple[bool, list[str]]:
        """Whether somebody stated a scale that pattern ``h``'s λ is measured on,
        and a sentence per λ that stays put beside it with nobody to vouch for it.

        Two patterns pull on each other's λ through a free row they share, and
        through nothing else: a standard both hold, its cell fixed, passes no
        error on.  What states a scale is a cell the caller fixed, or a λ.  Beside
        one, a λ left at its starting value is a second standard: with Si fixed
        at the truth and CeO₂ free, one 500 ppm off put the other pattern's λ
        452 ppm off at an esd of 7, and that λ, fixed next, put the first 404 ppm
        off.  Where nothing is stated, the held λ is the standard.
        """
        free = [{p for p in table._settled_free | set(own) if self.sharing.is_shared(p)
                 and not (p.startswith("phases.")
                          and table._phase_absent(p.split(".")[1], moving=own))}
                for table, own in zip(self.tables, owned, strict=True)]
        first = linked_patterns(free, columns)
        stated, notes = False, []
        for k in (k for k, f in enumerate(first) if f == first[h]):
            table = self.tables[k]
            lam = [e for e in table.entries if _is_wavelength(e.path) and not e.locked]
            stated = stated or any(table.cell_pins(
                moving=owned[k], undecided_pins=False).values()) or (
                bool(lam) and all(map(table._fixed_by_caller, lam)))
            for e in table.undecided_wavelengths(moving=owned[k]):
                path = e.path if self.sharing.is_shared(e.path) else f"pattern.{k}.{e.path}"
                at = f"Pattern {k}'s wavelength ({path} = {e.value:.6f} A)"
                notes.append(
                    (f"{at} was refined by an earlier stage of this fit beside something "
                     "undecided and is fixed now" if e.path in table.wavelength_measured
                     else f"{at} stays where it is and nobody fixed it")
                    + ": free it in the same stage, or, if you know its value, set it with "
                    f'set_values(...) and then call hold("{path}").')
        return stated, notes if stated else []

    def note_measured(self) -> None:
        """Remember, per λ the last answer moved, whether it measured it: against a
        scale somebody stated, with nothing in doubt beside it.  A later stage
        may then fix that λ and refine another's against the same scale."""
        _, _, columns, owned = self._scales(None, ())
        for h, table in enumerate(self.tables):
            moved = [p for p in table._settled_free if _is_wavelength(p)]
            if moved:
                stated, _ = self._undecided_wavelengths(h, columns, owned)
                table.wavelength_measured.update(dict.fromkeys(
                    moved, stated and not self.wavelength_doubts(h)))

    @staticmethod
    def _said(notes: Iterable[tuple[int, dict[str, str]]]) -> list[str]:
        """Each pattern's sentences: a shared cell's once, its own rows' by pattern."""
        return list(dict.fromkeys(f"In pattern {h}: {n}" if key == "rows" else n
                                  for h, said in notes for key, n in said.items()))

    def settle_cells(self) -> None:
        """A stage's free set is settled: ask the wavelength fence of it, and
        remember the rows it moves (:meth:`ParameterTable.note_moving_rows`).

        The rebuilds before this one still counted a row the last stage's own
        hold fixed as free, since the stage may be about to lift that hold, and
        asked nothing of what stays put beside a standard."""
        for table in self.tables:
            table.settle_cells()
        self._rebuild_columns(settled=True)
        for table in self.tables:
            table.note_moving_rows()

    def _one_is_held(self, freed: int | None = None) -> bool:
        """The count this fence had before WP-2148: two patterns or more, every
        cell shared, and fewer free wavelengths than wavelength rows.  What it
        admits against a held λ still refines, whatever else stays put.

        ``freed`` is a pattern whose λ is asked about as if free."""
        if len(self.tables) < 2 or not all(
                self.sharing.is_shared(e.path) for t in self.tables
                for e in t.entries if ".cell." in e.path):
            return False
        rows = [(h, t, e) for h, t in enumerate(self.tables) for e in t.entries
                if _is_wavelength(e.path)]
        free = {e.path if self.sharing.is_shared(e.path) else (h, e.path)
                for h, t, e in rows if not e.locked and (
                    t._row_moves(e) or freed is not None and (
                        h == freed or self.sharing.is_shared(e.path)))}
        return len(free) < len(rows)

    def _undecided_cells_pin(self, freed: int | None,
                             moving: list[set[str]]) -> bool:
        """Whether cells that stay put and nobody fixed pin the scale here.

        They do where no cell of the joint fit is free, as in a single-pattern
        fit, and there :meth:`_one_is_held` still decides.  Such a fit gets the
        answer it always had, one shared λ and one standard per pattern included.

        ``moving`` is the run's own holds per pattern, in each table's spelling.
        """
        return self._one_is_held(freed) and not any(
            t.any_cell_moves(moving=own)
            for t, own in zip(self.tables, moving, strict=True))

    def any_cell_moves(self) -> bool:
        """Is a cell parameter free in any pattern?"""
        return any(table.any_cell_moves() for table in self.tables)

    def pin_text(self, pin: str) -> str:
        """:meth:`ParameterTable.pin_text` for a scoped or shared cell path."""
        if not pin.startswith("pattern."):
            return self.tables[0].pin_text(pin)
        _, h, own = pin.split(".", 2)
        return self.tables[int(h)].pin_text(own, scope=f"pattern.{h}.")

    def pin_is_stated(self, pin: str) -> bool:
        """:meth:`ParameterTable.pin_is_stated` for a scoped or shared cell path."""
        if not pin.startswith("pattern."):
            return self.tables[0].pin_is_stated(pin)
        _, h, own = pin.split(".", 2)
        return self.tables[int(h)].pin_is_stated(own)

    def set_fit_mode(self, mode: str | None) -> None:
        """Each sub-table's :meth:`ParameterTable.set_fit_mode`."""
        for table in self.tables:
            table.set_fit_mode(mode)

    def patterns_needing_a_held_cell(self, mode: str | None) -> list[bool]:
        """Per pattern, whether nothing would pin its scale were λ freed too,
        in a fit of ``mode``.  A read: the tables keep the mode they had."""
        kept = [table._fit_mode for table in self.tables]
        self.set_fit_mode(mode)
        try:
            return [self.wavelength_pins(freed=h)[h] is None
                    for h in range(len(self.tables))]
        finally:
            for table, was in zip(self.tables, kept, strict=True):
                table.set_fit_mode(was)

    def refresh_bounds(self) -> None:
        """Re-read the sub-tables' bounds after a per-stage freeze changed them.

        The constructor's "harmless overwrite" of a shared column holds only
        while every pattern reports the same bound for it, so a caller that
        freezes a cap must freeze the **same** one on every sub-table — see
        ``optimize.least_squares._freeze_strain_cap_multi``.
        """
        self._lo.fill(-np.inf)
        self._hi.fill(np.inf)
        for h, table in enumerate(self.tables):
            loh, hih = table.bounds()
            idx = self._col_map[h]
            self._lo[idx] = np.maximum(self._lo[idx], loh)
            self._hi[idx] = np.minimum(self._hi[idx], hih)

    def _moving_scoped(self) -> list[str]:
        """Every path any pattern's table can move, named as :meth:`row_path` names a row.

        A tied row is per pattern when its source is (:func:`row_shared`), so
        ``b`` of a cell whose ``a`` is declared per pattern comes out as
        ``pattern.h.…`` although no glob names it; a bare name reads as moving
        in every pattern.
        """
        out: dict[str, None] = {}
        for h, table in enumerate(self.tables):
            moving = set(table.moving_paths)
            for e in table.entries:
                if e.path in moving:
                    out[self.row_path(h, e)] = None
        return list(out)

    # -- optimiser interface -------------------------------------------
    @property
    def free_paths(self) -> list[str]:
        return list(self._combined_paths)

    @property
    def moving_paths(self) -> list[str]:
        """Every path the joint fit can move: the free columns and the rows tied to them.

        :attr:`free_paths` names the columns of θ; this names what changes
        when θ does, the way :attr:`ParameterTable.moving_paths` does for one
        pattern, spelled as :meth:`row_path` spells a row (a shared row bare, a
        per-pattern one, a tied row with a per-pattern source included, as
        ``pattern.{h}.…``).  A check that asks whether a DIFC, a cell length
        or a scale is held must ask this: a row moved only through a tie is not
        in ``free_paths`` and is not held.
        """
        return self._moving_scoped()

    def x0(self) -> np.ndarray:
        return self._x0.copy()

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        return self._lo.copy(), self._hi.copy()

    def col_map(self, h: int) -> np.ndarray:
        return self._col_map[h]

    def split(self, theta: np.ndarray) -> list[np.ndarray]:
        """Gather the per-pattern internal free vectors from combined θ."""
        return [theta[self._col_map[h]] for h in range(len(self.tables))]

    def decode(self, theta: np.ndarray) -> list[dict[str, float]]:
        thetas = self.split(theta)
        return [self.tables[h].decode(thetas[h]) for h in range(len(self.tables))]

    def free_values(self, theta: np.ndarray) -> list[float]:
        """Physical values of :attr:`free_paths` at ``theta``, in that order.

        :meth:`ParameterTable.free_values` across the stack (WP-1341).  Each
        combined path is read from the pattern that owns it, and a shared
        one from pattern 0 in the shared column's unit (:meth:`column_scale`),
        which is where the joint result reads a shared row's value too.
        """
        decoded = self.decode(np.asarray(theta, dtype=np.float64))
        out = []
        for p in self.free_paths:
            h = self._owner(p)
            if h is None:
                out.append(float(decoded[0][p]) / self.column_scale(p))
            else:
                out.append(float(decoded[h][self._unscope(h, p)]))
        return out

    def commit(self, theta: np.ndarray) -> np.ndarray | None:
        """Each pattern's table commits its slice; the re-charting
        (``ParameterTable.commit``: moment signs, #604, or a body's composed
        rotation, WP-1805) comes back on the combined columns.  A shared
        column is committed from one value by every table that holds it, and
        the chart is a function of the value, so the tables agree on it.  The
        combined form is the widest any table returned: a vector of signs, or
        the square matrix once one table's is.

        One commit, not one per pattern: a table that refuses (a rigid body
        failing the commit-time guard, #801) puts back every table, so the
        patterns never disagree on a shared column, and the error goes on."""
        thetas = self.split(theta)
        before = [table._commit_state() for table in self.tables]
        try:
            parts = [(h, chart) for h, table in enumerate(self.tables)
                     if (chart := table.commit(thetas[h])) is not None]
        except ValueError:
            for table, state in zip(self.tables, before, strict=True):
                table._restore_commit_state(state)
            raise
        if not parts:
            return None
        if all(np.ndim(chart) == 1 for _, chart in parts):
            combined = np.ones(len(theta), dtype=np.float64)
            for h, chart in parts:
                combined[self._col_map[h]] = chart
            return combined
        combined = np.eye(len(theta))
        for h, chart in parts:
            cols = self._col_map[h]
            combined[np.ix_(cols, cols)] = (np.diag(chart) if np.ndim(chart) == 1
                                            else chart)
        return combined

    def no_room(self, path: str) -> str:
        """:meth:`ParameterTable.no_room` for a joint column, read from a
        pattern whose own table leaves the row none, else from the first that
        holds it."""
        held = [(h, self._unscope(h, path)) for h in range(len(self.tables))]
        held = [(h, p) for h, p in held if p in self.tables[h].free_paths]
        for h, p in held:
            lo, hi = self.tables[h].free_bounds()[p]
            if lo >= hi:
                break
        else:
            h, p = held[0]
        return f"in pattern {h}, {self.tables[h].no_room(p)}"

    def equation_targets(self, h: int) -> set[str]:
        """The rows a declared parametric equation sets in pattern ``h``."""
        return {r.target for r in (*self.parametric, *self.expressions)
                if h in r.patterns}

    def _refuse_past_limits(self, h: int, before: dict[str, float]) -> None:
        """:meth:`ParameterTable.refuse_past_limits` for an edit of pattern
        ``h``.  A declared equation's target is taken, as its start is: an
        equation may cross a limit in some patterns, and
        ``PARAMETRIC_OUT_OF_RANGE`` names them."""
        table = self.tables[h]
        taken = self.equation_targets(h)
        for block in table.derived:
            if taken.intersection(block.outputs):
                taken.update(block.outputs)       # a cubic b and c beside a
        table.refuse_past_limits({**before, **{
            e.path: e.value for e in table.past_limits()
            if e.path in taken or (e.tie is not None and any(
                p in taken for p, _ in e.tie.terms))}})

    def apply_to_models(self) -> None:
        """Each pattern's table into its own model copies, a computed row past
        its own bounds at the bound it crossed
        (:meth:`ParameterTable.apply_to_models`)."""
        for table, structure, instrument in zip(
                self.tables, self.structures, self.instruments, strict=True):
            table.apply_to_models(structure, instrument)

    def reframe_moments(self) -> list[str]:
        """:meth:`ParameterTable.reframe_moments` per pattern, at a stage start.

        Each table against its own structure copy, which holds the cell the
        last :meth:`apply_to_models` wrote; a shared cell is one value in every
        copy, so a shared moment DOF is re-seeded to one value in every table
        and the column map stays a map of equal entries (#598).  Returns the
        scoped atom paths reframed.
        """
        moved = [f"pattern.{h}.{base}"
                 for h, (table, structure) in enumerate(
                     zip(self.tables, self.structures, strict=True))
                 for base in table.reframe_moments(structure)]
        if moved:
            self._rebuild_columns()
        return moved

    def reframe_moments_at_values(self) -> list[str]:
        """:meth:`ParameterTable.reframe_moments_at_values` per histogram, at
        a stage's answer.  A shared cell is one value in every table, so a
        shared moment DOF is re-seeded to one value in each, as at a stage
        start.  Returns the atom base paths reframed, unscoped and once each.
        """
        moved = list(dict.fromkeys(
            base for table in self.tables
            for base in table.reframe_moments_at_values()))
        if moved:
            self._rebuild_columns()
        return moved

    def push_moment_frames(self, models) -> None:
        """:meth:`ParameterTable.push_moment_frames`, pattern by pattern."""
        for table, model in zip(self.tables, models, strict=True):
            table.push_moment_frames(model)

    # -- helpers used by esd assembly ----------------------------------
    def _owner(self, scoped: str) -> int | None:
        """Pattern index of a scoped per-pattern path, or None if shared."""
        if scoped.startswith("pattern."):
            return int(scoped.split(".", 2)[1])
        return None

    def _unscope(self, h: int, scoped: str) -> str | None:
        """Bare path of ``scoped`` as seen by pattern ``h`` (None if it
        belongs to another pattern)."""
        owner = self._owner(scoped)
        if owner is None:
            return scoped
        if owner != h:
            return None
        return scoped.split(".", 2)[2]
