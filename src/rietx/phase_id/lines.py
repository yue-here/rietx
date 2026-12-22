"""A phase's calculated line list under an instrument, with no pattern and no fit.

:func:`calculated_lines` answers "where would this phase put lines, and how
strong, on this instrument?"  It is slice 1 of the search-match plan on issue
#990, and on its own a candidate's ticks over a pattern.

**There is no second intensity model here.**  The rows are
:func:`rietx.io.exporters.reflection_table`'s, read off a model compiled on a
throwaway grid spanning the limits, so each line's position and intensity are
exactly what :meth:`rietx.Refinement.reflection_table` reports for the same
phase and instrument and what the forward model draws: apparent 2θ (zero shift
and displacement included), multiplicity, ⟨|F|²⟩ with dispersion or neutron
scattering lengths, Lorentz-polarisation, emission-line weights, and any
preferred orientation, extinction or absorption the phase and instrument
declare.  The grid fixes nothing a row reads: intensities are integrated, and
a 0.01°, 0.1° or 1° grid gave bit-identical rows on three COD structures
(measured 2026-12-17, issue #990 slice 1).

**A line is a set of reflections at one position, never one reflection.**  Two
merges, in this order:

1. *Exact coincidences*, always.  Reflections whose d agree in every cell the
   space group allows (cubic 333 and 511, hkl and khl under 4/m) are one line
   on every instrument, so they are joined whatever ``merge_width`` is; the test
   is :func:`rietx.crystallography.symmetry.lattice_coincidences`, exact in
   integers, with no tolerance.  **Except where the model can draw them
   apart:** a ``shift`` peak equation on the phase or the instrument may read
   h, k, l (a cubic-invariant shift puts 333 and 511 0.1° apart), so on such a
   model no reflections are joined here and each keeps its own line, at its
   own drawn 2θ.  That mirrors the Pawley merge,
   ``model.forward._lattice_merge_groups``, which declines the same
   join for a phase whose model can tell the members apart (ruled 2026-12-21,
   PR #2350).  Rows of one reflection that differ only in ``component`` (a
   magnetic phase's nuclear and magnetic shares) are one line always.  Each
   emission line keeps its own lines here: a Kα₂ line is a line.
2. *Unresolved lines*, only when the caller passes ``merge_width`` (degrees
   2θ).  Strongest first: the strongest line not yet taken takes every untaken
   line within ``merge_width`` of it, ties broken toward lower 2θ, across
   emission lines.  So every member sits within ``merge_width`` of its group's
   strongest line, a group spans at most twice the width, and a weak line never
   starts a group a strong neighbour would have joined.  That is the order a
   peak search meets them in: the strong line is found and its weak neighbour
   hides in it.  The width is the caller's, since it is a fact about their
   instrument and sample.

A merged line's position is its members' intensity-weighted mean 2θ (the plain
mean when every member is zero), its intensity their sum, and its
``relative_intensity`` 100 × that over the strongest line in the limits.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from ..crystallography.symmetry import lattice_coincidences, resolve_group
from ..io.exporters import ReflectionRow, reflection_table
from ..schemas.instrument import Instrument
from ..schemas.pattern import PatternData
from ..schemas.structure import Phase, Structure, is_scaffold_phase


@dataclass(frozen=True)
class CalculatedLine:
    """One line: the reflections an instrument would draw at one position.

    ``members`` are the forward model's own rows
    (:class:`~rietx.ReflectionRow`), in ascending 2θ, each carrying its
    emission ``line``, hkl, d, multiplicity and |F|².  A line holds one member
    unless reflections coincide exactly or a ``merge_width`` joined them.
    """

    two_theta: float            # deg, intensity-weighted mean of the members
    intensity: float            # summed members' integrated intensity
    relative_intensity: float   # 100 × intensity / the strongest line's
    members: tuple[ReflectionRow, ...]

    @property
    def strongest(self) -> ReflectionRow:
        """The strongest reflection's row (lowest 2θ on a tie).

        Reflections are compared, not rows: a magnetic phase draws one
        reflection as a nuclear and a magnetic row, and the reflection's
        intensity is their sum.  Of that reflection, its larger row.
        """
        total: dict[tuple, float] = {}
        for r in self.members:
            k = _reflection(r)
            total[k] = total.get(k, 0.0) + r.intensity
        return max(self.members,
                   key=lambda r: (total[_reflection(r)], -r.two_theta, r.intensity))

    @property
    def d(self) -> float:
        """The strongest member's d (Å).  A merged line spanning two emission
        lines has no single d, so this is the member that sets its position."""
        return self.strongest.d

    @property
    def hkl(self) -> tuple[int, int, int]:
        """The strongest member's Miller indices."""
        r = self.strongest
        return (r.h, r.k, r.l)


@dataclass(frozen=True)
class CalculatedLines:
    """:func:`calculated_lines`'s answer: a phase's lines in ascending 2θ.

    Iterates over its :class:`CalculatedLine` s.  ``two_theta`` and
    ``relative_intensity`` give the two columns a stick plot or a line search
    reads, as arrays.  ``merge_width`` is what was asked, ``None`` when only
    exact coincidences were joined.
    """

    phase: str
    wavelengths: tuple[float, ...]   # Å, emission line 0 first
    two_theta_limits: tuple[float, float]
    merge_width: float | None
    lines: tuple[CalculatedLine, ...]

    def __len__(self) -> int:
        return len(self.lines)

    def __iter__(self) -> Iterator[CalculatedLine]:
        return iter(self.lines)

    def __getitem__(self, i: int) -> CalculatedLine:
        return self.lines[i]

    @property
    def two_theta(self) -> np.ndarray:
        """Each line's 2θ (deg), ascending."""
        return np.array([ln.two_theta for ln in self.lines], dtype=np.float64)

    @property
    def relative_intensity(self) -> np.ndarray:
        """Each line's intensity, strongest = 100."""
        return np.array([ln.relative_intensity for ln in self.lines],
                        dtype=np.float64)


def calculated_lines(phase: Phase | Structure, instrument: Instrument,
                     two_theta_limits: tuple[float, float], *,
                     merge_width: float | None = None) -> CalculatedLines:
    """A phase's lines on ``instrument`` between ``two_theta_limits``, without a pattern.

    ``phase`` is a :class:`~rietx.Phase`, or a :class:`~rietx.Structure`
    holding exactly one (what ``Structure.from_cif`` returns for a one-phase
    file).  ``two_theta_limits`` are degrees, ``0 < low < high < 180``, and a
    line is kept when its apparent 2θ lies inside them, ends included.

    **Every emission line gets its own lines**, as in
    :attr:`~rietx.RefinementResult.ticks`: under a Cu Kα doublet each
    reflection appears at its Kα₁ and its Kα₂ position, so a Kα₂ peak in the
    data is not an unexplained line.  An instrument declaring one wavelength
    gives one.

    ``merge_width`` (degrees 2θ, > 0) joins lines an instrument of that
    resolution would not separate, strongest first (module docstring).  Leave
    it ``None`` for the reflections as drawn; exact coincidences are joined
    either way, except on a model with a ``shift`` peak equation (module
    docstring).

    Raises ``ValueError`` before any work on a time-of-flight instrument, a
    phase with no intensity of its own (``intensities="pawley"``, or the
    placeholder atom of a cell-only phase), a structure with other than one
    phase, limits outside (0, 180) or not increasing, or a ``merge_width`` that
    is not a positive number; and after the compile on a phase whose every line
    in the limits has zero intensity, which has no strongest line to scale to,
    and on one holding extracted intensities whose table lacks a reflection in
    the limits (the range it was extracted over is narrower).
    A phase with no line in the limits returns an empty list.
    """
    structure = _one_phase(phase)
    _refuse_no_intensity_model(structure.phases[0])
    if instrument.source.kind == "neutron_tof":
        raise ValueError(
            "calculated_lines() takes a constant-wavelength instrument: a "
            "time-of-flight bank has no 2θ line list. Pass the bank's "
            "constant-wavelength equivalent, or read the lines off "
            "Refinement.reflection_table(data) on the bank.")
    lo, hi = _limits(two_theta_limits)
    if merge_width is not None:
        try:
            mw = float(merge_width)
        except (TypeError, ValueError):
            mw = float("nan")
        if isinstance(merge_width, bool) or not (np.isfinite(mw) and mw > 0.0):
            raise ValueError(
                f"merge_width is a resolution in degrees 2θ and must be a "
                f"positive number, not {merge_width!r}; pass None to join only "
                f"exact coincidences.")
        merge_width = mw

    rows, wavelengths = _rows(structure, instrument, lo, hi)
    groups = _exact_groups(structure.phases[0], rows,
                           lattice=not _draws_shift(structure.phases[0], instrument))
    if merge_width is not None:
        groups = _merge_within(rows, groups, merge_width)
    lines = _lines(rows, groups, structure.phases[0].name)
    return CalculatedLines(phase=structure.phases[0].name,
                           wavelengths=wavelengths,
                           two_theta_limits=(lo, hi),
                           merge_width=merge_width, lines=lines)


# ----------------------------------------------------------------------


def _reflection(r: ReflectionRow) -> tuple:
    """One reflection on one emission line: its rows differ only in component."""
    return (r.line, r.h, r.k, r.l, r.satellite_order)


def _one_phase(phase: Phase | Structure) -> Structure:
    if isinstance(phase, Structure):
        if len(phase.phases) != 1:
            raise ValueError(
                f"calculated_lines() lists one phase's lines, and this "
                f"structure holds {len(phase.phases)}: pass one of them, "
                f"structure.phases[i].")
        return phase
    if isinstance(phase, Phase):
        return Structure(phases=[phase])
    raise TypeError(
        f"calculated_lines() takes a Phase or a one-phase Structure, not "
        f"{type(phase).__name__}.")


def _refuse_no_intensity_model(phase: Phase) -> None:
    """Refuse a phase whose drawn intensities would be a placeholder's: a cell
    with the scaffold's dummy atom, or one a Pawley fit gives them to."""
    if phase.intensities != "extracted" and is_scaffold_phase(phase):
        raise ValueError(
            f"phase {phase.name!r} is a cell with a placeholder atom "
            f"(lebail_scaffold), so it has no intensities to calculate. Pass a "
            f"phase with its atoms, or, once a fit has given it intensities, "
            f"read them off reflection_table(data) of the Refinement that ran it.")
    if phase.intensities == "pawley":
        raise ValueError(
            f"phase {phase.name!r} has intensities='pawley': a fit refines one "
            f"intensity per reflection, so without a fit there is none to list. "
            f"To list what its atoms give, set the phase's intensities to "
            f"'structure'.")


def _limits(limits) -> tuple[float, float]:
    try:
        lo, hi = (float(x) for x in limits)
    except (TypeError, ValueError):
        raise ValueError(
            f"two_theta_limits is a (low, high) pair of degrees, not "
            f"{limits!r}.") from None
    if not (0.0 < lo < hi < 180.0):
        raise ValueError(
            f"two_theta_limits must satisfy 0 < low < high < 180 degrees, "
            f"not ({lo:g}, {hi:g}).")
    return lo, hi


def _rows(structure: Structure, instrument: Instrument, lo: float, hi: float
          ) -> tuple[list[ReflectionRow], tuple[float, ...]]:
    """The forward model's rows inside [lo, hi], in ascending 2θ, and its
    emission-line wavelengths."""
    from ..model.forward import compile_model
    from ..params.vector import ParameterTable

    # A grid spanning the limits: no row depends on it (module docstring).
    # compile_model refuses a range under ten points, hence sixteen.
    grid = np.linspace(lo, hi, 16).tolist()
    pattern = PatternData(two_theta=grid, intensity=[0.0] * len(grid))
    model = compile_model(structure, instrument, pattern, mode="rietveld")
    table = ParameterTable(structure, instrument)
    rows = reflection_table(model, table.decode(table.x0()), structure)
    kept = [r for r in rows if lo <= r.two_theta <= hi]
    kept.sort(key=lambda r: (r.two_theta, r.line))
    return kept, tuple(float(w) for w in model.line_wavelengths)


def _draws_shift(phase: Phase, instrument: Instrument) -> bool:
    """Whether a ``shift`` peak equation (phase or instrument) moves peaks.

    Such an equation may read h, k, l, so two reflections of one d can be
    drawn at two positions; :func:`_exact_groups` then joins no reflections,
    as ``model.forward._lattice_merge_groups`` declines its merge.
    """
    return any(eq.target == "shift"
               for eq in (*phase.peak_equations, *instrument.peak_equations))


def _exact_groups(phase: Phase, rows: list[ReflectionRow], *,
                  lattice: bool = True) -> list[list[int]]:
    """Row indices grouped into lines that coincide on every instrument.

    Within one emission line, rows of one reflection (its components) are one
    line, and, when ``lattice``, reflections the space group's metric cannot
    separate are one line.  A satellite carries its parent's hkl, so it only
    joins its own reflection's rows.
    """
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    out: list[list[int]] = []
    for line in sorted({r.line for r in rows}):
        idx = [i for i, r in enumerate(rows) if r.line == line]
        # one key per reflection (hkl + satellite order)
        keys: dict[tuple, list[int]] = {}
        for i in idx:
            r = rows[i]
            keys.setdefault((r.h, r.k, r.l, r.satellite_order), []).append(i)
        refl = list(keys)
        parent = list(range(len(refl)))
        main = [j for j, k in enumerate(refl) if k[3] == 0]
        if lattice and len(main) > 1:
            hkl = np.array([refl[j][:3] for j in main], dtype=np.int64)
            for members in lattice_coincidences(group, hkl):
                root = main[members[0]]
                for m in members[1:]:
                    parent[main[m]] = root
        joined: dict[int, list[int]] = {}
        for j, k in enumerate(refl):
            joined.setdefault(parent[j], []).extend(keys[k])
        out.extend(sorted(g) for g in joined.values())
    return out


def _merge_within(rows: list[ReflectionRow], groups: list[list[int]],
                  width: float) -> list[list[int]]:
    """Strongest first: each untaken line takes every untaken line within
    ``width`` of it (module docstring)."""
    if len(groups) < 2:
        return groups
    tt = np.array([_centroid(rows, g) for g in groups])
    inten = np.array([sum(rows[i].intensity for i in g) for g in groups])
    order = np.argsort(tt, kind="stable")
    tt_sorted = tt[order]
    free = np.ones(len(groups), dtype=bool)
    merged: list[list[int]] = []
    for s in sorted(range(len(groups)), key=lambda k: (-inten[k], tt[k])):
        if not free[s]:
            continue
        a = np.searchsorted(tt_sorted, tt[s] - width, side="left")
        b = np.searchsorted(tt_sorted, tt[s] + width, side="right")
        taken = [int(order[k]) for k in range(a, b) if free[order[k]]]
        free[taken] = False
        merged.append(sorted(i for k in taken for i in groups[k]))
    return merged


def _centroid(rows: list[ReflectionRow], g: list[int]) -> float:
    w = np.array([rows[i].intensity for i in g], dtype=np.float64)
    tt = np.array([rows[i].two_theta for i in g], dtype=np.float64)
    total = float(w.sum())
    return float((tt * w).sum() / total) if total > 0.0 else float(tt.mean())


def _lines(rows: list[ReflectionRow], groups: list[list[int]], name: str
           ) -> tuple[CalculatedLine, ...]:
    if not groups:
        return ()
    inten = [float(sum(rows[i].intensity for i in g)) for g in groups]
    strongest = max(inten)
    if not strongest > 0.0:
        raise ValueError(
            f"phase {name!r} puts {len(groups)} lines in the limits and every "
            f"one has zero intensity, so none can be scaled to 100: check its "
            f"occupancies and scale.")
    lines = [CalculatedLine(
        two_theta=_centroid(rows, g), intensity=inten[k],
        relative_intensity=100.0 * (inten[k] / strongest),
        members=tuple(rows[i] for i in sorted(g, key=lambda i: rows[i].two_theta)))
        for k, g in enumerate(groups)]
    lines.sort(key=lambda ln: ln.two_theta)
    return tuple(lines)
