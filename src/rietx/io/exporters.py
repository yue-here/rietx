"""Export a finished refinement in the forms other codes and people consume.

Four artefacts, all built from state the refinement already computed and would
otherwise discard:

- a **reflection table** — one row per (emission line, reflection): hkl, d, 2θ,
  |F|², integrated intensity, multiplicity, phase, line.  Every emission line
  gets its own rows (never only λ₁): the calculated pattern really has a peak at
  each Kα₂ position, and a λ₁-only table would misrepresent the model — the same
  reasoning that makes ``RefinementResult.ticks`` carry every line.
- a **refinement CIF** — the structure with refined values *and* standard
  uncertainties, plus R-factors, wavelength and a profile/background
  description, and the observed/calculated pattern as a pdCIF loop.  The pattern
  loop uses the tags ``io.readers.read_pdcif`` reads, so the package round-trips
  against itself (export → re-read is the cheapest correctness test).
- a **QPA table** — the Hill-Howard weight fractions, carrying the
  "crystalline modelled content only" caveat into the file, not just the API.
- a **correlation table** — the full parameter correlation matrix at the
  answer, labelled by dot-path on both axes (WP-1990): the numbers
  ``Identifiability.correlation`` carries, of which ``top_correlations`` and
  the ``HIGH_CORRELATION`` rows are the worst few.

References
----------
- Hall, Allen & Brown (1991) Acta Cryst. A47, 655 — CIF.
- Toby (2003) J. Appl. Cryst. 36, 1285 — pdCIF / powder diffraction tags.
- Toby (2006) Powder Diffraction 21, 67 — R-factor definitions.
- Hill & Howard (1987) J. Appl. Cryst. 20, 467 — ZMV weight fractions.
"""

from __future__ import annotations

import csv
import functools
import math
import re
from dataclasses import dataclass, replace
from fnmatch import fnmatchcase
from pathlib import Path

import gemmi
import numpy as np

# format_su is imported from here by the manual's export chapter
from .. import _atom_paths
from ..crystallography.cif import format_su  # noqa: F401
from ..crystallography.lattice import d_spacings
from ..crystallography.one_atom import OneAtomSite, as_one_atom, images_of_findings, said
from ..crystallography.stephens import S_NAMES
from ..model.components import COMPONENT_AGGREGATE
from ..model.forward import CompiledModel
from ..model.geometry import _room_notes
from ..optimize.qpa import unmeasured_reason
from ..params.vector import BANK_SIZE_UNITS
from ..schemas.common import Parameter
from ..schemas.instrument import (
    CAPILLARY_OFFSETS,
    NEUTRON_SOURCE_KINDS,
    TOF_CONSTANTS,
    BackgroundChebyshev,
    BackgroundFixedPlusChebyshev,
    BackgroundManual,
    BackgroundPSpline,
    Instrument,
)
from ..schemas.pattern import PatternData, require_matched_axis
from ..schemas.results import (
    CorrelationMatrix,
    PhaseAgreement,
    QuantitativePhaseAnalysis,
    RefinementResult,
    one_pattern,
)
from ..schemas.structure import Structure, needs_atoms
from .cif.blocks import _hill, block_name, write_document, write_structure_block
from .cif.numbers import LINE_MAX, number, text
from .cif.powder import write_pattern_block, write_reflection_loop

_CELL_KEYS = ("a", "b", "c", "alpha", "beta", "gamma")


def _cell(values: dict[str, float], ip: int) -> tuple[float, ...]:
    return tuple(values[f"phases.{ip}.cell.{k}"] for k in _CELL_KEYS)


def _g(x: float) -> str:
    """A compact float string for the CSV tables; a CIF's numbers go through
    :func:`rietx.io.cif.numbers.number` instead."""
    return f"{x:.8g}"


# ======================================================================
# reflection table
# ======================================================================


@dataclass(frozen=True)
class ReflectionRow:
    """One (emission line, reflection) row of a reflection table.

    ``two_theta`` is the *apparent* position the model places the peak at
    (Bragg angle + zero shift + sample-displacement/transparency), matching the
    tick list — not the ideal Bragg angle.  ``f_squared`` is ``None`` in Le
    Bail/Pawley mode, where the per-reflection intensity is extracted or refined
    rather than computed from the structure.  ``intensity`` is the modelled
    integrated intensity of this (line, reflection): in Rietveld mode
    scale·multiplicity·|F|²·P·(line weight)·Lp·extinction·absorption·roughness.
    Both are ``None`` on a phase that states a cell and no atoms
    (:func:`~rietx.schemas.structure.lebail_scaffold`), except where a Le Bail
    or Pawley fit supplied the intensity: its positions are right and nothing
    says how strong its lines are.  ``intensity`` is ``None`` too where a Le
    Bail or Pawley fit has no emission line of the reflection centred between
    the ends of its data, or no fitted point under any of its lines, as inside
    an excluded region (:attr:`CompiledPhase.unmeasured`): what the fit holds
    there is its start, a tail's share or the restraint's pull, and no
    measurement.  A reflection an excluded region covers in part keeps its
    number.  The share of the peak left on the data is divided out, and its
    noise with it: with every line centred over about one FWHM inside the
    region it can be many times the true intensity, and a Le Bail fit gives no
    esd that says so.  On a phase holding an extracted |F|² table both are
    ``None`` for a reflection the table lacks.

    **On a phase carrying moments, ``f_squared`` is not that |F|²** (issue
    #613).  The intensity is built from ⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩, and on a
    ``"total"`` row — every row of a phase whose magnetic width is at its off
    state — ``f_squared`` is the **nuclear** ⟨|F_N|²⟩ alone.  A magnetic-only
    reflection (a nuclear absence the magnetic group allows: MnF₂'s (1 0 0) under
    136.499) therefore carries ``f_squared == 0`` beside one of the pattern's
    largest intensities.  The magnetic share is in ``intensity``; it gets its
    own row, ``component == "magnetic"`` with ``f_squared`` = p²⟨|F_⊥|²⟩, only
    where the phase's magnetic width is active.

    With anomalous scattering on, ``f_squared`` is the **Friedel-averaged**
    ⟨|F|²⟩ = ½(|F(h)|² + |F(−h)|²) that the powder peak actually contains, not
    the representative reflection's own |F(h)|² — the two differ in a
    non-centrosymmetric group, and only the average is observable in a powder
    (see ``crystallography.structure_factor``).

    **On a time-of-flight bank** (issue #1985) a row is one reflection in the
    bank's own terms, as :class:`~rietx.RefinementResult` is: ``tof`` is the
    flight time in µs the model draws the peak at (the four-term calibration,
    TZERO included, matching the tick list), and ``wavelength`` and
    ``two_theta`` are ``None``, since a white beam has no emission line and
    every reflection reaches the bank's one angle.  ``line`` is 0, the one
    "line" :meth:`CompiledTOFModel.phase_peaks` returns.  ``intensity`` is
    scale·multiplicity·|F|²·L·absorption·extinction, the factor the unit-area
    profile is multiplied by.  The incident spectrum and the channel-width
    factor are per *channel* rather than per reflection
    (:meth:`CompiledTOFModel.phase_component`), so they are not in it: on a
    bank declared ``"density"`` with no spectrum, the common reduced case, it
    is the peak's area in the pattern, and otherwise it is that area before
    the two channel factors.

    Attributes
    ----------
    phase
        The name of the phase.
    line
        The place of the emission line in the source's list. 0 is the primary line,
        and every row of a time-of-flight bank.
    wavelength
        The wavelength of that line in Å. ``None`` on a time-of-flight bank.
    h, k, l
        The Miller indices. A satellite of a propagation vector has those of its
        parent reflection.
    d
        The d-spacing in Å. A satellite's is its own.
    two_theta
        Where the model draws the peak, in degrees. The zero shift and the
        specimen's displacement and transparency are in it. ``None`` on a
        time-of-flight bank.
    multiplicity
        How many symmetry-equivalent reflections make up the peak.
    f_squared
        The squared structure factor, averaged over the reflection and its Friedel
        mate. In a phase with moments it is the nuclear part alone, unless
        ``component`` is ``magnetic``. ``None`` where the fit was Le Bail or Pawley,
        where the phase has no atoms, or where a table of fixed values lacks the
        reflection.
    intensity
        The integrated intensity of the peak in the model: its area in the pattern's
        intensity units times degrees, or times µs on a time-of-flight bank.
        Multiplicity and every correction are in it, except a bank's incident
        spectrum and channel width. ``None`` where the model has no value, or a Le
        Bail or Pawley fit could not measure one.
    satellite_order
        How many times the propagation vector is added to the parent reflection,
        with its sign. 0 on every other reflection.
    component
        What the row counts: ``total``, or ``nuclear`` and ``magnetic`` as two rows
        for a phase whose magnetic peaks have a width of their own.
    phase_index
        The phase's place in ``Structure.phases``. It tells apart two phases with
        one name.
    merged_group
        A number shared by the reflections of a phase that a Pawley fit refined as
        one intensity, because their d-spacings always agree. Only the sum over the
        group is measured. ``None`` on every other row.
    tof
        Where the model draws the peak on a time-of-flight bank, in µs. ``None``
        elsewhere.
    relative_intensity
        ``intensity`` as a percentage of the phase's strongest row. ``None`` where
        ``intensity`` is, and where every row of the phase is zero.
    """

    phase: str
    line: int
    wavelength: float | None
    h: int
    k: int
    l: int  # noqa: E741 - the crystallographic Miller index
    d: float
    two_theta: float | None
    multiplicity: int
    f_squared: float | None
    intensity: float | None
    #: m of Q = H + m·k (WP-1326).  A satellite row is read as H and m
    #: together, the (3+1)-index spelling.
    satellite_order: int = 0
    #: ``"total"`` where :meth:`CompiledModel.mag_split` is false, and two rows
    #: where the second frozen family is built, rather than one row
    #: silently carrying the nuclear share alone (WP-1343).
    component: str = "total"
    #: the refinement CIF's ``_pd_refln_phase_id`` (WP-1933)
    phase_index: int = 0
    #: WP-2315, ruling R5 (b).  Each row's own ``intensity`` is its share by
    #: multiplicity (equal F²) and is **not** a measurement.
    merged_group: int | None = None
    #: written by :func:`reflection_table`'s bank branch (issue #1985)
    tof: float | None = None
    #: Rows are compared as they stand (#990): coincident reflections
    #: are not summed, nor a reflection's nuclear and magnetic rows.
    relative_intensity: float | None = None


REFLECTION_COLUMNS = (
    "phase", "line", "wavelength", "h", "k", "l", "d",
    "two_theta", "multiplicity", "f_squared", "intensity", "satellite_order",
    "component", "merged_group", "relative_intensity",
)

#: A bank's table: the flight time where a scan has its line, wavelength and
#: 2θ, which a bank has none of (issue #1985).  Every other column is
#: :data:`REFLECTION_COLUMNS`', in its order.
BANK_REFLECTION_COLUMNS = (
    "phase", "h", "k", "l", "d", "tof", "multiplicity", "f_squared",
    "intensity", "satellite_order", "component", "merged_group",
    "relative_intensity",
)


def reflection_table(model: CompiledModel, values: dict[str, float],
                     structure: Structure) -> list[ReflectionRow]:
    """Reflection rows for every (emission line, reflection) of every phase.

    Parameters
    ----------
    model
        The ``CompiledModel`` of the fit. :meth:`Refinement.reflection_table` supplies
        all three arguments itself.
    values
        The refined value of every parameter, by dot-path, in the parameter's own unit.
    structure
        The structure the model was compiled from. It gives the phases their names.

    Notes
    -----
    On a time-of-flight bank, one row per reflection placed by its flight
    time, with no wavelength or 2θ (:class:`ReflectionRow`, issue #1985).

    ``model`` is the compiled model of the finished refinement,
    ``values = ParameterTable(structure, instrument).decode(x0())`` its refined
    parameter dict (see :meth:`rietx.Refinement.reflection_table`, which wires
    this up).  Reflections whose 2θ is non-physical at a given line's wavelength
    (``sinθ > 1``) are dropped for that line only.

    A phase whose magnetic width is active (:meth:`CompiledModel.mag_split`,
    WP-1343) draws its nuclear and magnetic contributions on two separate
    frozen families with, in general, different widths — so this emits one
    row of each, labelled by :attr:`ReflectionRow.component`, rather than a
    single row that would read only the nuclear share — the component-0
    default of :meth:`CompiledModel.phase_peaks`, which is the nuclear
    component alone wherever the magnetic one is drawn separately.  A
    phase with no second family — every phase before WP-1343 — still gets
    exactly one ``"total"`` row per (line, reflection), unchanged.
    """
    rows: list[ReflectionRow] = []
    for ip, cp in enumerate(model.phases):
        name = structure.phases[ip].name
        cell = _cell(values, ip)
        hkl = cp.reflections.hkl
        mult = cp.reflections.multiplicity
        # the parent H labels the row; the *position* is the satellite index
        # H + m·k (WP-1326), which is what the d-spacing and every angle below
        # must be computed from
        order = cp.reflections.satellite_order
        d = d_spacings(model._row_index(cp, values), *cell)
        if model.axis == "tof":
            # a bank (#1985): one row per reflection, placed in µs.  Rietveld
            # with structure intensities is the only mode a bank compiles, and
            # it refuses a propagation vector and a moment, so every row is a
            # "total" row carrying |F|² and no satellite order or group.
            (pos, *_widths, intensity), = model.phase_peaks(ip, values)
            f2 = model._nuclear_f2(ip, d, values, cell)
            rows.extend(ReflectionRow(
                phase=name, line=0, wavelength=None,
                h=int(hkl[j][0]), k=int(hkl[j][1]), l=int(hkl[j][2]),
                d=float(d[j]), two_theta=None, multiplicity=int(mult[j]),
                f_squared=float(f2[j]), intensity=float(intensity[j]),
                phase_index=ip, tof=float(pos[j]),
            ) for j in range(len(hkl)))
            continue
        group_of = _merged_group_numbers(model, ip, len(hkl))
        # computed from the placeholder atom of a cell-only phase, |F|² and the
        # intensity say nothing about any substance
        unknown = np.full(len(hkl), cp.mode == "rietveld"
                          and needs_atoms(structure.phases[ip]))
        if cp.unmeasured is not None:
            unknown |= cp.unmeasured
        # a held table's |F|² is unknown on the rows it lacks, not zero
        no_f2 = cp.f2_table is not None and cp.unmeasured is not None

        def _emit(peaks, f2, component: str) -> None:
            # ``f2`` is a list, one array per line, where the lines each have
            # their own (WP-2416)
            for il, (pos, _gamma, _eta, intensity) in enumerate(peaks):
                own = f2[il] if isinstance(f2, list) else f2
                lam = float(model.line_wavelengths[il])
                for j in range(len(hkl)):
                    if not np.isfinite(pos[j]):
                        continue
                    rows.append(ReflectionRow(
                        phase=name, line=il, wavelength=lam,
                        h=int(hkl[j][0]), k=int(hkl[j][1]), l=int(hkl[j][2]),
                        d=float(d[j]), two_theta=float(pos[j]),
                        multiplicity=int(mult[j]),
                        f_squared=(None if own is None or no_f2 and unknown[j]
                                   else float(own[j])),
                        intensity=None if unknown[j] else float(intensity[j]),
                        satellite_order=0 if order is None else int(order[j]),
                        component=component, phase_index=ip,
                        merged_group=group_of[j],
                    ))

        if model.mag_split(ip):
            # WP-1343: two frozen families, one ``base`` each — the same
            # split ``phase_peaks`` itself draws (component 0 = nuclear
            # alone, component 1 = magnetic alone); a single default-argument
            # call here is exactly the bug, silently keeping the nuclear share
            # only.
            f2_nuc = model._nuclear_f2(ip, d, values, cell)
            f2_mag = model._magnetic_f2(ip, d, values, cell)
            _emit(model.phase_peaks(ip, values, component=0), f2_nuc, "nuclear")
            _emit(model.phase_peaks(ip, values, component=1), f2_mag, "magnetic")
        else:
            # per phase: a Pawley phase beside Rietveld ones has no |F|² of
            # its own (WP-2321)
            if cp.mode == "rietveld":
                # a satellite carries no nuclear structure factor, and this is
                # the same masked quantity the forward model folded into the
                # intensity
                f2 = (None if needs_atoms(structure.phases[ip])
                      else model._nuclear_f2(ip, d, values, cell)
                      if cp.line_sites is None
                      else model._line_f2(ip, d, values, cell))
            else:  # Le Bail / Pawley: intensity is extracted/refined, not from |F|²
                f2 = None
            _emit(model.phase_peaks(ip, values), f2, "total")
    return _with_relative_intensity(rows)


def _with_relative_intensity(rows: list[ReflectionRow]) -> list[ReflectionRow]:
    """``rows`` with each one's :attr:`ReflectionRow.relative_intensity` set
    against the strongest row of its phase among them."""
    strongest: dict[int, float] = {}
    for r in rows:
        if r.intensity is not None:
            strongest[r.phase_index] = max(strongest.get(r.phase_index, 0.0),
                                           r.intensity)
    out = []
    for r in rows:
        top = strongest.get(r.phase_index, 0.0)
        # divide first: 100 * x / x is not 100.0 for every x
        out.append(replace(r, relative_intensity=None if r.intensity is None
                           or not top > 0.0 else 100.0 * (r.intensity / top)))
    return out


def _merged_group_numbers(model: CompiledModel, ip: int, n: int) -> list[int | None]:
    """Each reflection's lattice-merged group number in phase ``ip``, 0-based
    in the order of the groups' first members, or ``None`` (WP-2315)."""
    out: list[int | None] = [None] * n
    pb = model.pawley
    if pb is None or not pb.merged:
        return out
    r0, r1 = pb.refl_slices[ip]
    number = 0
    for g in pb.merged:
        if r0 <= g[0] < r1:
            for r in g:
                out[r - r0] = number
            number += 1
    return out


def write_reflection_table(rows: list[ReflectionRow], path: str | Path, *,
                           delimiter: str | None = None) -> None:
    """Write reflection rows to CSV/TSV (delimiter inferred from suffix).

    Parameters
    ----------
    rows
        The rows, from :meth:`Refinement.reflection_table`. Rows of a scan and of a
        time-of-flight bank cannot share a file.
    path
        The file to write. An existing file is replaced.
    delimiter
        The character between columns. ``None`` is a tab for a ``.tsv`` or ``.tab`` file
        and a comma for any other.

    Notes
    -----
    A bank's rows are written under :data:`BANK_REFLECTION_COLUMNS`, with the
    flight time where a scan's table has its line, wavelength and 2θ."""
    p = Path(path)
    if delimiter is None:
        delimiter = "\t" if p.suffix.lower() in (".tsv", ".tab") else ","
    bank = bool(rows) and rows[0].tof is not None
    if any((r.tof is not None) != bank for r in rows):
        raise ValueError(
            "write_reflection_table(): the rows mix a time-of-flight bank's "
            "(placed by tof) with a scan's (placed by two_theta), and one file "
            "has one set of columns. Write each refinement's rows to its own "
            "file.")
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=delimiter)
        w.writerow(BANK_REFLECTION_COLUMNS if bank else REFLECTION_COLUMNS)
        for r in rows:
            if bank:
                w.writerow([
                    r.phase, r.h, r.k, r.l, _g(r.d), _g(r.tof), r.multiplicity,
                    "" if r.f_squared is None else _g(r.f_squared),
                    "" if r.intensity is None else _g(r.intensity),
                    r.satellite_order, r.component,
                    "" if r.merged_group is None else r.merged_group,
                    "" if r.relative_intensity is None else _g(r.relative_intensity),
                ])
                continue
            w.writerow([
                r.phase, r.line, _g(r.wavelength), r.h, r.k, r.l, _g(r.d),
                _g(r.two_theta), r.multiplicity,
                "" if r.f_squared is None else _g(r.f_squared),
                "" if r.intensity is None else _g(r.intensity),
                r.satellite_order, r.component,
                "" if r.merged_group is None else r.merged_group,
                "" if r.relative_intensity is None else _g(r.relative_intensity),
            ])


# ======================================================================
# QPA table
# ======================================================================


QPA_COLUMNS = (
    "phase", "weight_fraction", "weight_fraction_esd",
    "weight_fraction_corrected", "scale", "cell_mass", "cell_volume", "zmv",
    "mu_r", "brindley_tau", "particle_radius_um",
    # appended, so a reader of the eleven columns above finds them in place
    # (WP-2073, #1653)
    "mole_fraction", "mole_fraction_esd",
    "mole_fraction_formula_unit", "mole_fraction_formula_unit_esd",
    "weight_fraction_calibration_esd", "cell_mass_calibration",
    "element_counts",
)


def _cell_contents(counts: dict[str, float] | None) -> str:
    """``PhaseQuantity.element_counts`` as one cell of the table: the atoms per
    unit cell in the ``_chemical_formula_sum`` form (``Fe4 La2.4 O12 Sr1.6``),
    empty where the row has none."""
    return "" if counts is None else _hill(counts, 1, reduced=False)


def _rests_on_scale(row) -> bool:
    """Whether a row's ``conditional_on`` names its phase's own scale."""
    return any(re.search(r"(^|\.)phases\.\d+\.scale$", p)
               for p in row.conditional_on or ())


def _qpa_caveats(qpa: QuantitativePhaseAnalysis) -> list[str]:
    lines = [
        "Quantitative phase analysis — Hill & Howard (1987) ZMV weight "
        "fractions.",
        "SCOPE: fractions of the modelled CRYSTALLINE content only. An "
        "unmodelled amorphous fraction or a missing phase still makes these "
        "sum to 1.",
        f"method={qpa.method} crystalline_only={qpa.crystalline_only}",
    ]
    if qpa.unmeasured_phases:
        lines.append(
            "Fractions are relative to the phases measured; "
            + "; ".join(f"{n} not measured ({unmeasured_reason(qpa, n)}, so "
                        "no weight_fraction)" for n in qpa.unmeasured_phases)
            + ".")
    if qpa.esd_basis is not None:
        lines.append(f"weight_fraction_esd: {qpa.esd_basis}")
    # a lone phase is 100 % by definition and correlated with nothing
    if (qpa.weight_fraction_covariance is not None
            and sum(q.weight_fraction is not None for q in qpa.phases) > 1):
        lines.append(
            "The fractions are correlated, because they sum to 1: the esd of a "
            "sum or a ratio of them does not follow from the esd columns alone. "
            "The result's weight_fraction_covariance holds the correlations.")
    if qpa.formula_unit_withheld is not None:
        # the record's own sentence; one of its two spellings has no stop
        lines.append(qpa.formula_unit_withheld.rstrip(".") + ".")
    # a row with no fraction has nothing to be conditional: its cause is above
    resting = [q for q in qpa.phases
               if q.conditional_on and q.weight_fraction is not None]
    if resting:
        # WP-2073: what the fraction rests on, from the record (never a
        # threshold: the number is stated and the reader judges it).  A phase's
        # own scale on the list is a value nobody measured or one on its
        # bound, so the support is quoted there by its field name, never as
        # that value's distance from zero
        lines.append(
            "Fractions conditional on paths the last stage did not refine or "
            "left on a bound, so not measured there: "
            + "; ".join(f"{q.name} ({', '.join(q.conditional_on)}"
                        + ("" if q.support_sigma is None else
                           f"; support_sigma={q.support_sigma:.2g}"
                           if _rests_on_scale(q) else
                           f"; scale at most {q.support_sigma:.2g} sigma from zero")
                        + ")" for q in resting) + "."
            + (" The fractions sum to 1, so a scale named here "
               "enters every phase's fraction." if any(map(_rests_on_scale, resting)) else ""))
    if qpa.microabsorption is not None:
        m = qpa.microabsorption
        lines.append(
            f"Brindley spherical microabsorption correction applied "
            f"(mu_mean={m.mu_mean_cm:.4g} 1/cm at lambda={m.wavelength:.6g} A); "
            "weight_fraction stays the UNCORRECTED Hill-Howard value, "
            "weight_fraction_corrected reported alongside. The corrected value "
            "inherits the (systematic, non-statistical) uncertainty of the "
            "supplied particle radii; the esd column belongs to the "
            "uncorrected fraction. Brindley's treatment is valid for mu_r <= "
            "0.05 — check the mu_r column.")
    elif qpa.microabsorption_skipped is not None:
        lines.append("Microabsorption correction skipped: "
                     f"{qpa.microabsorption_skipped}")
    return lines


def qpa_table_csv(qpa: QuantitativePhaseAnalysis, *, delimiter: str = ",") -> str:
    """The QPA table as CSV text, caveats carried in leading ``#`` comments.

    The crystalline-only scope and any microabsorption status are written into
    the file itself — a weight fraction quoted without them is misleading, so
    they travel with the artefact, not only the API docstring.
    """
    import io as _io

    buf = _io.StringIO()
    for line in _qpa_caveats(qpa):
        buf.write(f"# {line}\n")
    w = csv.writer(buf, delimiter=delimiter)
    w.writerow(QPA_COLUMNS)
    for q in qpa.phases:
        w.writerow([
            q.name, "" if q.weight_fraction is None else _g(q.weight_fraction),
            "" if q.weight_fraction_stderr is None else _g(q.weight_fraction_stderr),
            "" if q.weight_fraction_corrected is None else _g(q.weight_fraction_corrected),
            _g(q.scale), "" if q.cell_mass is None else _g(q.cell_mass),
            _g(q.cell_volume), "" if q.zmv is None else _g(q.zmv),
            "" if q.mu_r is None else _g(q.mu_r),
            "" if q.brindley_tau is None else _g(q.brindley_tau),
            "" if q.particle_radius_um is None else _g(q.particle_radius_um),
            *("" if v is None else _g(v) for v in (
                q.mole_fraction, q.mole_fraction_stderr,
                q.mole_fraction_formula_unit, q.mole_fraction_formula_unit_stderr,
                q.weight_fraction_calibration_stderr)),
            q.cell_mass_calibration or "", _cell_contents(q.element_counts),
        ])
    return buf.getvalue()


def write_qpa_table(qpa: QuantitativePhaseAnalysis, path: str | Path, *,
                    delimiter: str | None = None) -> None:
    """Write the QPA table to CSV/TSV (delimiter inferred from suffix).

    Parameters
    ----------
    qpa
        The phase fractions, from ``result.qpa``.
    path
        The file to write. An existing file is replaced.
    delimiter
        The character between columns. ``None`` is a tab for a ``.tsv`` or ``.tab`` file
        and a comma for any other.
    """
    p = Path(path)
    if delimiter is None:
        delimiter = "\t" if p.suffix.lower() in (".tsv", ".tab") else ","
    # newline="" is not optional and not cosmetic: qpa_table_csv builds its rows
    # with csv.writer, which emits \r\n per the CSV spec, so writing that string
    # through text mode translates each \n again and every line ends \r\r\n —
    # a file with a blank line between every row.  Invisible on POSIX, corrupt
    # on Windows, and measured there (WP-1002).  write_reflection_table above
    # already opens this way; this one did not.
    with p.open("w", newline="", encoding="utf-8") as fh:
        fh.write(qpa_table_csv(qpa, delimiter=delimiter))


# ======================================================================
# correlation table
# ======================================================================


def _correlation_of(source: RefinementResult | CorrelationMatrix) -> CorrelationMatrix:
    """The matrix a result carries, or a refusal saying why it carries none."""
    if isinstance(source, CorrelationMatrix):
        return source
    ident = source.identifiability
    if ident is None or ident.correlation is None:
        raise ValueError(
            "this result carries no correlation matrix: it was not measured "
            "(fewer than two free parameters, a covariance that could not be "
            "computed, a history step whose esds could not be computed again, "
            "a result from rietx.replay, or one stored before the matrix was "
            "kept)")
    return ident.correlation


def correlation_table_csv(source: RefinementResult | CorrelationMatrix, *,
                          delimiter: str = ",") -> str:
    """The correlation matrix as CSV text: a labelled square, one row and one
    column per free parameter in table order.

    The first row is ``path`` followed by every dot-path; each later row is a
    path followed by its ρ against each.  The matrix is written whole, both
    halves and the unit diagonal, so a spreadsheet or a plotting call reads
    it as it stands.  An empty cell is a pair the data does not determine
    (:class:`~rietx.schemas.results.CorrelationMatrix`), never a zero.
    """
    import io as _io

    corr = _correlation_of(source)
    m = corr.matrix()
    buf = _io.StringIO()
    w = csv.writer(buf, delimiter=delimiter)
    w.writerow(["path", *corr.paths])
    for path, row in zip(corr.paths, m):
        w.writerow([path, *("" if not np.isfinite(v) else _g(v) for v in row)])
    return buf.getvalue()


def write_correlation_table(source: RefinementResult | CorrelationMatrix,
                            path: str | Path, *, delimiter: str | None = None) -> None:
    """Write the correlation matrix to CSV/TSV (delimiter inferred from suffix).

    ``source`` is a result or its ``identifiability.correlation``.  Raises
    ``ValueError`` when the result carries none, saying why one may be absent.
    """
    p = Path(path)
    if delimiter is None:
        delimiter = "\t" if p.suffix.lower() in (".tsv", ".tab") else ","
    # built before the file is opened, so a refusal leaves an earlier file alone
    text = correlation_table_csv(source, delimiter=delimiter)
    # newline="": the csv writer's own \r\n must not be translated again
    # (write_qpa_table's comment, WP-1002)
    with p.open("w", newline="", encoding="utf-8") as fh:
        fh.write(text)


# ======================================================================
# refinement CIF
# ======================================================================


#: Each per-phase sample-broadening parameter the profile text names; its
#: unit is the parameter's own (the Gaussian pair are variances, deg²).
_SAMPLE_BROADENING = (("gauss_size", "Gaussian size"), ("gauss_strain", "Gaussian strain"),
                      ("lor_size", "Lorentzian size"), ("lor_strain", "Lorentzian strain"))

#: Refined rows an item of :func:`refinement_cif_doc` states with its su, as
#: path globs.  :func:`_special_details` lists every other refined row by path,
#: so a new parameter is in the file from the day it can refine.  A row goes
#: here with the code that writes it, and ``tests/test_exporters.py`` looks for
#: the value.  A ``.dof.`` or ``.adp.`` row is stated by the coordinate, tensor
#: or S_HKL it moves.
_STATED_BY_AN_ITEM = (
    "phases.*.cell.*", "phases.*.extinction",
    *(f"phases.*.atoms.*.{x}" for x in ("x", "y", "z", "occ", "biso", "u[1-3][1-3]",
                                        "dof.*", "adp.*", "moment.crystalaxis_*",
                                        "moment.dof0")),
    *(f"phases.*.{name}" for name, _ in _SAMPLE_BROADENING),
    "phases.*.microstrain.*", "phases.*.preferred_orientation.r", "phases.*.texture.*",
    "*.peak_equations.*", "*.rigid_bodies.*.origin.dof.*",
    "instrument.zero_shift", "instrument.source.lines.*",
    "instrument.source.wavelength",
    *(f"instrument.source.{name}" for name in TOF_CONSTANTS),
    "instrument.source.profile_tof.*", "instrument.profile.[uvwxy]",
    "instrument.geometry.axial_*", "instrument.geometry.sample_*",
    "instrument.geometry.capillary_offset_*", "instrument.geometry.surface_roughness.*",
    "instrument.background.*", "instrument.extra_components.*",
)


def _wrapped(paragraphs: list[str]) -> str:
    """CIF text lines no longer than 80 characters with the field's ";" (PLAT802)."""
    import textwrap

    return "\n".join(textwrap.fill(p, width=LINE_MAX - 1, break_long_words=False)
                     for p in paragraphs)


def _value(p, tag: str = "_pd_proc_ls_profile_function", *,
           unknown: bool = False) -> str:
    """A parameter's value with its su in parentheses where it has one, and
    ``(su unknown)`` after a refined one whose su the fit could not determine
    (WP-2219): in text a bare number reads as a fixed one."""
    out = number(tag, p.value, p.stderr)
    return f"{out} (su unknown)" if unknown and p.stderr is None else out


def _in_model(p, path: str, no_su: frozenset[str], off: float = 0.0) -> bool:
    """Whether a term belongs in the file: the fit refined it, or it is not off.

    A refined row that ended on its off value has an su, or its path is in
    ``no_su``.
    """
    return bool(p.vary) or p.value != off or p.stderr is not None or path in no_su


def _profile_description(instrument: Instrument, structure: Structure | None = None,
                         no_su: frozenset[str] = frozenset()) -> str:
    """The profile function as CIF text, every value with its su.

    The shape is the one the fit computed (``ProfileTCHZ.shape``), and each
    phase's sample broadening is stated beside the instrument's, since the
    widths add (Gaussian variances, Lorentzian FWHMs).  ``no_su`` holds the
    paths of refined values with no esd (:func:`_value`).

    **Per source arm.**  A time-of-flight bank shares no width law with the
    constant-wavelength model: its shape is the back-to-back exponential pair
    and every coefficient is a polynomial in d, so quoting Caglioti terms for
    it would describe a model that did not run (and, a bank's table carrying
    no such rows, would quote five zeros as if they had been refined).  Its
    size pair is K/L in Å⁻¹ and its square, so those two are stated in that
    unit rather than in the parameter's degree default.
    """
    units: dict[str, str] = {}

    def v(p, path: str) -> str:
        return _value(p, unknown=path in no_su)

    if instrument.source.kind == "neutron_tof":
        p = instrument.source.profile_tof
        t = "instrument.source.profile_tof."
        kind = ("Peak shape: back-to-back exponentials convolved with a "
                "pseudo-Voigt (GSAS TOF type 3)."
                if any(getattr(p, g).value for g in ("gam0", "gam1", "gam2"))
                else "Peak shape: back-to-back exponentials convolved with a "
                     "Gaussian (GSAS TOF type 1).")
        lines = [
            kind,
            f"alpha = {v(p.alpha0, t + 'alpha0')} + {v(p.alpha1, t + 'alpha1')}/d "
            f"in 1/us; beta = {v(p.beta0, t + 'beta0')} + "
            f"{v(p.beta1, t + 'beta1')}/d^4 in 1/us.",
            f"sigma^2 = {v(p.sig0, t + 'sig0')} + {v(p.sig1, t + 'sig1')} d^2 + "
            f"{v(p.sig2, t + 'sig2')} d^4 in us^2.",
            f"gamma = {v(p.gam0, t + 'gam0')} + {v(p.gam1, t + 'gam1')} d + "
            f"{v(p.gam2, t + 'gam2')} d^2 in us.",
        ]
        units = dict(BANK_SIZE_UNITS)
    else:
        prof, geom = instrument.profile, instrument.geometry
        shape = ("Voigt (exact convolution)" if prof.shape == "voigt" else
                 "TCHZ pseudo-Voigt (Thompson, Cox & Hastings 1987)")
        lines = [
            f"{shape} with Finger, Cox & Jephcoat (1994) axial divergence.",
            f"Caglioti Gaussian FWHM^2 in deg^2: U={v(prof.u, 'instrument.profile.u')}, "
            f"V={v(prof.v, 'instrument.profile.v')}, W={v(prof.w, 'instrument.profile.w')}.",
            f"Lorentzian FWHM in deg: X={v(prof.x, 'instrument.profile.x')}, "
            f"Y={v(prof.y, 'instrument.profile.y')}.",
            f"Axial divergence: S/L={v(geom.axial_sl, 'instrument.geometry.axial_sl')}, "
            f"H/L={v(geom.axial_hl, 'instrument.geometry.axial_hl')}.",
        ]
    for ip, phase in enumerate(structure.phases if structure is not None else []):
        # a Stephens block replaces lor_strain (WP-1467,
        # CompiledModel.lor_strain_term): its stored value is no width the
        # fit drew, so stating it would describe a broadening that is not there
        terms = [f"{label}={v(getattr(phase, name), f'phases.{ip}.{name}')} "
                 f"{units.get(name, getattr(phase, name).unit)}"
                 for name, label in _SAMPLE_BROADENING
                 if not (name == "lor_strain" and phase.microstrain is not None)
                 and _in_model(getattr(phase, name), f'phases.{ip}.{name}', no_su)]
        if terms:
            lines.append(f"Phase {phase.name}, sample broadening: "
                         + ", ".join(terms) + ".")
        if phase.microstrain is not None:
            shkl = [f"{name.upper()}={v(c, f'phases.{ip}.microstrain.{name}')}"
                    for name in S_NAMES
                    for c in (getattr(phase.microstrain, name),)
                    if _in_model(c, f'phases.{ip}.microstrain.{name}', no_su)]
            if shkl:
                lines.append(
                    f"Phase {phase.name}, anisotropic strain broadening (Stephens 1999): "
                    "Lorentzian FWHM in deg = (180/pi) 10^-6 d^2 "
                    "sqrt(sum S_HKL h^H k^K l^L) tan(theta), S_HKL in 10^-12 "
                    f"Angstrom^-4 on the bare monomials: {', '.join(shkl)}.")
        # peak equations (WP-2107) state their own term, as written
        for eq in phase.peak_equations:
            lines.append(f"Phase {phase.name}, peak equation {_peak_equation_text(eq)}.")
    for eq in instrument.peak_equations:
        lines.append(f"Instrument peak equation {_peak_equation_text(eq)}.")
    return _wrapped(lines)


def _peak_equation_text(eq) -> str:
    """``target = expression`` with each coefficient's value (WP-2107)."""
    coefs = ", ".join(f"{name}={_value(p)}" for name, p in eq.coefficients.items())
    tables = eq.table_names()
    return (f"{eq.target} = {eq.expression}" + (f", with {coefs}" if coefs else "")
            + (f", reading the table{'s' if len(tables) > 1 else ''} "
               + ", ".join(tables) + " interpolated linearly" if tables else ""))


def _manual_refined(instrument: Instrument, result) -> frozenset[str] | None:
    """A manual background's heights the fit did not hold, read off the one
    authority that says which it held, ``BACKGROUND_POINTS_HELD``'s ``where``."""
    bkg = instrument.background
    if getattr(bkg, "kind", None) != "manual":
        return None
    held = {p for d in result.diagnostics if d.code == "BACKGROUND_POINTS_HELD"
            for p in d.where}
    return frozenset(f"instrument.background.h{k}" for k in range(len(bkg.heights))
                     if f"instrument.background.h{k}" not in held)


def _peak_position_details(instrument: Instrument, no_su: frozenset[str]) -> str | None:
    """The zero shift and the specimen's offsets, as the equation the fit drew.

    Text, in the item the time-of-flight calibration uses: the dictionary's
    ``_pd_calib.2theta_offset`` is deprecated, and what replaces it is a value
    per channel.  A term is written where it was refined or is not zero.
    """
    geom = instrument.geometry
    tag = "_pd_calibration_special_details"

    def v(p, path: str) -> str:
        return _value(p, tag, unknown=path in no_su)

    terms, where = [], []
    if _in_model(instrument.zero_shift, "instrument.zero_shift", no_su):
        terms.append("zero")
        where.append(f"zero={v(instrument.zero_shift, 'instrument.zero_shift')} deg")
    s, t = geom.sample_displacement, geom.sample_transparency
    a, b = (getattr(geom, name) for name in CAPILLARY_OFFSETS)
    if _in_model(s, "instrument.geometry.sample_displacement", no_su):
        terms.append("- (180/pi) (2 s/R) cos(theta)")
        where.append("specimen displacement s="
                     f"{v(s, 'instrument.geometry.sample_displacement')} mm")
    if _in_model(t, "instrument.geometry.sample_transparency", no_su):
        terms.append("- (180/pi) t sin(2theta)")
        where.append("specimen transparency t="
                     f"{v(t, 'instrument.geometry.sample_transparency')}")
    if any(_in_model(p, f"instrument.geometry.{name}", no_su)
           for name, p in zip(CAPILLARY_OFFSETS, (a, b), strict=True)):
        terms.append("+ (180/pi) (b cos(2theta) - a sin(2theta))/R")
        for name, p, letter in zip(CAPILLARY_OFFSETS, (a, b), "ab", strict=True):
            where.append(f"capillary offset {letter}={v(p, f'instrument.geometry.{name}')}"
                         f" mm {'along' if letter == 'a' else 'across'} the beam")
    if not terms:
        return None
    if geom.goniometer_radius_mm and len(where) > ("zero" in terms):
        where.append(f"R={geom.goniometer_radius_mm:.6g} mm")
    return (f"2theta(observed) = 2theta(Bragg) {'+ ' if terms[0] == 'zero' else ''}"
            f"{' '.join(terms)}, in deg: {', '.join(where)}.")


def _background_values(instrument: Instrument, no_su: frozenset[str]) -> list[str]:
    """The background's coefficients and its explicit peaks, with their su.

    ``cif_pd.dic`` asks for the coefficients in this item, so a P-spline's are
    listed too, with the knots they belong to.
    """
    def v(p, path: str) -> str:
        return _value(p, "_pd_proc_ls_background_function", unknown=path in no_su)

    bkg, out = instrument.background, []
    root = "instrument.background."
    cheb = (bkg if isinstance(bkg, BackgroundChebyshev)
            else getattr(bkg, "chebyshev", None))
    if cheb is not None and cheb.coefficients:
        out.append("Coefficients from order 0, on x from -1 to 1 over the fitted range: "
                   + ", ".join(v(c, f"{root}c{k}")
                               for k, c in enumerate(cheb.coefficients)) + ".")
    if isinstance(bkg, BackgroundFixedPlusChebyshev) and bkg.scale.vary:
        out.append(f"Scale of the curve: {v(bkg.scale, root + 'scale')}.")
    if isinstance(bkg, BackgroundManual):
        out.append("Points as position: height, " + ", ".join(
            f"{x:.6g}: {v(h, f'{root}h{k}')}"
            for k, (x, h) in enumerate(zip(bkg.two_theta, bkg.heights, strict=True)))
            + ".")
    if isinstance(bkg, BackgroundPSpline):
        out.append("Knots in 2theta: " + ", ".join(f"{t:.6g}" for t in bkg.breakpoints)
                   + ".")
        out.append("Cubic B-spline coefficients in order: " + ", ".join(
            v(c, f"{root}c{k}") for k, c in enumerate(bkg.coefficients)) + ".")
        if bkg.air_scatter is not None:
            out.append(f"Air scatter, a/(2theta): a={v(bkg.air_scatter, root + 'air')}.")
    return out


def _component_details(instrument: Instrument, aggregate: str,
                       no_su: frozenset[str]) -> list[str]:
    """One sentence per declared component landing in ``aggregate``."""
    names = {"hump": "Gaussian background peak",
             "peak": "Peak of no phase, a pseudo-Voigt"}
    out = []
    for k, c in enumerate(instrument.extra_components):
        if COMPONENT_AGGREGATE[c.kind] != aggregate:
            continue
        tag = ("_pd_proc_ls_background_function" if aggregate == "background"
               else "_pd_proc_ls_special_details")
        values = ", ".join(
            f"{name}=" + _value(p, tag, unknown=(
                f"instrument.extra_components.{k}.{name}" in no_su))
            + (f" {p.unit}" if p.unit else "")
            for name in type(c).model_fields
            for p in (getattr(c, name),) if isinstance(p, Parameter))
        out.append(f"{names[c.kind]}: {values}.")
    return out


def _background_description(instrument: Instrument,
                            refined: frozenset[str] | None = None) -> str:
    """The background model as a CIF phrase, **including any explicit peaks**.

    A declared background peak is part of the background this fit used, so the
    deposited file has to say so — "4 terms" and "4 terms + 1 explicit Gaussian
    background peak" are different models, and one of them carries three more
    free parameters with an unconstrained position.

    Only the **background-landing** members are counted, read from
    ``model.components.COMPONENT_AGGREGATE`` rather than off the list's length
    (the member contract's clause 2).  Since v1.4 the same list may also hold a
    :class:`~rietx.schemas.instrument.PeakComponent`, which is a declared sharp
    reflection and not background at all; counting it here would deposit a
    sentence saying this fit granted background flexibility it never granted.

    ``refined`` names a manual background's heights the fit did not hold
    (:func:`_manual_refined`), so the phrase says which it left where the user
    placed them, since the hold that kept them is not on the schema.
    """
    bkg = instrument.background
    if isinstance(bkg, BackgroundChebyshev):
        base = f"shifted-Chebyshev polynomial, {len(bkg.coefficients)} terms"
    elif isinstance(bkg, BackgroundFixedPlusChebyshev):
        # The curve is an estimate or a measurement, and only the model can say
        # which: ``fixed_source`` is the claim, so the word "measured" appears
        # here exactly when somebody named the measurement (WP-1309).  Saying
        # "estimated" of a blank capillary scan would put an assertion nobody
        # made into a file other people read.
        curve = (f"measured curve ({bkg.fixed_source})" if bkg.fixed_source
                 else "fixed estimated curve")
        scale = ("refined scale" if bkg.scale.vary
                 else f"scale held at {bkg.scale.value:.6g}")
        base = (f"{curve}, {scale} + shifted-Chebyshev, "
                f"{len(bkg.chebyshev.coefficients)} terms")
    elif isinstance(bkg, BackgroundPSpline):
        # the unit travels with the number: an intensity-unit λ and a
        # dimensionless one are different stiffnesses (WP-1454)
        base = (f"penalized cubic P-spline, {len(bkg.breakpoints)} knots, "
                f"lambda_smooth={bkg.lambda_smooth:.4g} ({bkg.lambda_units})")
    elif isinstance(bkg, BackgroundManual):
        # A placed point's height is an estimate, never a measurement, so a
        # held one is called that (WP-2382, the ruling of 2026-12-17); which
        # heights the fit moved is the result's to say, through ``refined``
        curve = ("natural cubic spline" if bkg.curve == "cubic"
                 else "straight lines")
        n_pt = len(bkg.heights)
        base = f"manual background: {curve} through {n_pt} user-placed points"
        if refined is not None:
            held = sum(1 for k in range(n_pt)
                       if f"instrument.background.h{k}" not in refined)
            base += ("; every height refined" if held == 0 else
                     "; an estimate held at the user-placed heights" if held == n_pt
                     else f"; {held} of {n_pt} heights an estimate held where "
                          "the user placed them, the rest refined")
    else:
        base = type(bkg).__name__
    n = sum(1 for c in instrument.extra_components
            if COMPONENT_AGGREGATE[c.kind] == "background")
    if n:
        base += f" + {n} explicit Gaussian background peak{'s' if n > 1 else ''}"
    return base


#: ``_pd_calc_method`` per fit mode (``cif_pd.dic`` gives it as free text).
_CALC_METHOD = {"rietveld": "Rietveld Refinement",
                "lebail": "Le Bail profile decomposition",
                "pawley": "Pawley profile decomposition"}

#: ``_pd_instr_geometry`` per ``Geometry.kind``.
_INSTR_GEOMETRY = {"bragg_brentano": "Bragg-Brentano, flat-plate reflection",
                   "debye_scherrer": "Debye-Scherrer, capillary transmission",
                   "flat_plate_transmission": "flat-plate transmission"}

#: ``_exptl_absorpt_correction_type`` per ``AbsorptionCorrection.method``: the
#: dictionary's enumeration, and the source of each expression.
_ABSORPTION = {
    "rouse_cylinder": ("cylinder", "Rouse, Cooper, York & Chakera (1970) cylinder"),
    "flat_plate_reflection": ("analytical", "flat plate in reflection, ITC C Table "
                              "6.3.3.1 case (2)"),
    "flat_plate_transmission": ("analytical", "flat plate in transmission, ITC C "
                                "Table 6.3.3.1 case (3a)"),
}


def _wavelengths(instrument: Instrument) -> list[tuple[str, str]]:
    """Each line's wavelength and relative weight, through the number rule.

    None on a time-of-flight bank: a white beam states no wavelength."""
    source = instrument.source
    if source.kind == "neutron_tof":
        return []
    if source.kind == "neutron_cw":
        return [(_value(source.wavelength, "_diffrn_radiation_wavelength"),
                 "1.0")]
    return [(_value(line.wavelength, "_diffrn_radiation_wavelength"),
             _value(line.weight, "_diffrn_radiation_wavelength_wt"))
            for line in source.lines]


def _not_held(result: RefinementResult, structure: Structure,
              instrument: Instrument) -> dict[str, float]:
    """``{path: refined value}`` where a tie or a formula ended past a limit and
    the models hold the limit instead, the rows that follow it included
    (WP-2156).  Such a row's esd is the refined value's, never the limit's.

    Read off the two values, so a joint result's per-pattern view, whose
    finding is spelled by pattern, answers for its own pattern."""
    if not any(d.code == "PARAMETRIC_OUT_OF_RANGE" for d in result.diagnostics):
        return {}
    from ..params.vector import ParameterTable

    held = {e.path: e.value for e in ParameterTable(structure, instrument).entries}
    # a coordinate's direction is a step from where its fit began, not a value
    return {p.path: p.value for p in result.parameters
            if p.path in held and ".dof." not in p.path
            and not math.isclose(p.value, held[p.path], rel_tol=1e-12, abs_tol=1e-15)}


def _special_details(result: RefinementResult, structure: Structure,
                     instrument: Instrument,
                     not_held: dict[str, float]) -> list[str]:
    """``_pd_proc_ls_special_details``: what no item states, one sentence each.

    The esd method, McCusker et al. (1999) § 10: "In any publication, the
    method used to calculate the e.s.d.'s should be stated."  The inflation
    factor alone does not state it, so the base estimator is named first and
    the factor second.  Written only when the result carries esds: describing
    a method nothing used is a claim.  A March-Dollase correction, whose items
    ``cif_pd.dic`` 2.5 defines only in dotted form (``_pd_pref_orient_March_
    Dollase.*``) and whose flat ``_pd_proc_ls_pref_orient_corr`` it deprecates
    (issue #756 § 3).  A surface-roughness correction and a declared peak of no
    phase.  The Rwp with the background removed, which no item holds.  Last,
    every refined row no item states (:data:`_STATED_BY_AN_ITEM`), by its path.
    """
    st = result.statistics
    out = []
    if any(p.stderr is not None for p in result.parameters):
        esd = ("Standard uncertainties are the square roots of the diagonal of "
               "chi^2_red (J^T J)^-1, J the Jacobian of the weighted residual at "
               "convergence")
        # the factor the written su carry, read off the rows: it can differ
        # from ``Statistics.esd_inflation`` (0.07-4 %, WP-2002), and a reader
        # dividing by the quoted factor must land on the uncorrected su
        # (one solve's rows share one factor to an ulp, so compare unrounded:
        # rounding first split a factor on a 3-digit boundary into a range)
        carried = [p.stderr / p.stderr_uncorrected for p in result.parameters
                   if p.stderr is not None and p.stderr_uncorrected]
        if carried:
            lo, hi = min(carried), max(carried)
            factor = (f"{lo:.3g}" if hi - lo <= 1e-9 * hi
                      or f"{lo:.3g}" == f"{hi:.3g}" else f"{lo:.3g} to {hi:.3g}")
        else:
            factor = (None if st.esd_inflation is None
                      else f"{st.esd_inflation:.3g}")
        if factor is not None:
            esd += (", multiplied by the Berar-Lelann serial-correlation factor "
                    f"{factor} (Berar & Lelann 1991, J. Appl. Cryst. 24, 1, eqs "
                    "10-12). Divided by it, they are the uncorrected su, as "
                    "GSAS-II prints them and FullProf prints them beside its "
                    "SCOR; the TOPAS Technical Reference describes no such "
                    "factor")
        out.append(esd + ".")
    if result._derived_esds_lost:
        out.append("This model was taken back from the refinement's history, which "
                   "keeps the su of each parameter. The correlations between them "
                   "could not all be computed again, so the su of a cell volume, a "
                   "distance or an angle written without one is not known.")
    if not_held:
        out.append(
            "A tie or a formula gave "
            + ", ".join(f"{path} = {value:.6g}" for path, value in not_held.items())
            + " in this refinement, past a limit set on it. The structure "
            "holds the limit instead, so this file states the limit, with no su. The "
            "R factors, the calculated pattern and the distances and angles "
            "are those of the value past the limit.")
    # a refined value with no esd says so, as the profile text does (WP-2219)
    no_su = {p.path for p in result.parameters if p.stderr is None}
    tag = "_pd_proc_ls_special_details"
    for ip, phase in enumerate(structure.phases):
        po = phase.preferred_orientation
        if po is not None and _in_model(
                po.r, f"phases.{ip}.preferred_orientation.r", no_su, off=1.0):
            hkl = " ".join(str(i) for i in po.axis)
            r = _value(po.r, tag,
                       unknown=f"phases.{ip}.preferred_orientation.r" in no_su)
            out.append(f"Preferred orientation of {phase.name}: March-Dollase "
                       f"(Dollase 1986), axis the normal to ({hkl}), r={r}.")
        tex = phase.texture
        terms = [name + "=" + _value(c, tag,
                                     unknown=f"phases.{ip}.texture.{name}" in no_su)
                 for name, c in (tex.coefficients.items() if tex else ())
                 if _in_model(c, f"phases.{ip}.texture.{name}", no_su)]
        if terms:
            out.append(f"Preferred orientation of {phase.name}: spherical "
                       f"harmonics (Von Dreele 1997) to order {tex.order}, "
                       f"cylindrical sample symmetry, {', '.join(terms)}.")
    rough = instrument.geometry.surface_roughness
    if rough is not None:
        law, names = (
            ("Suortti 1972): the intensity times [a + (1-a) exp(-b/sin(theta))]/"
             "[a + (1-a) exp(-b)]", "ab") if rough.kind == "suortti" else
            ("Pitschke, Hermann & Mattern 1993): the intensity times "
             "1 - c u (1-u), u = tau/sin(theta)", ("c", "tau")))
        out.append(f"Surface roughness ({law}, " + ", ".join(
            f"{n}=" + _value(getattr(rough, n), tag, unknown=(
                f"instrument.geometry.surface_roughness.{n}" in no_su))
            for n in names) + ".")
    out += _component_details(instrument, "ticks", no_su)
    if st.rwp_background_subtracted is not None:
        out.append("Rwp with the background subtracted: "
                   f"{st.rwp_background_subtracted:.4f}.")
    rest = [p for p in result.parameters if p.path not in not_held
            and not any(fnmatchcase(p.path, g) for g in _STATED_BY_AN_ITEM)]
    if rest:
        out.append("Refined parameters that no item of this file states, by their "
                   "names in the program: " + ", ".join(
                       f"{p.path}={_value(p, tag, unknown=True)}" for p in rest) + ".")
    return out


def _write_refinement_metadata(block, result: RefinementResult,
                               instrument: Instrument,
                               structure: Structure,
                               restated: list[OneAtomSite]) -> None:
    """The refinement's scalars and the experiment's, on the pattern block.

    R factors per Toby (2006), the pdCIF profile tags so a powder reader finds
    them.  Every value is formatted before the first is set, so a refused value
    leaves the block as it was.
    """
    from .._about import DIST_NAME
    from ..refine import _VERSION

    st = result.statistics
    pairs = [(tag, number(tag, value)) for tag, value in (
        ("_pd_proc_ls_prof_wR_factor", st.rwp),
        ("_pd_proc_ls_prof_R_factor", st.rp),
        ("_pd_proc_ls_prof_wR_expected", st.rexp),
        ("_refine_ls_goodness_of_fit_all", st.gof))]
    pairs += [
        ("_refine_ls_number_parameters", str(st.n_free_parameters)),
        ("_refine_ls_number_restraints",
         str(result.restraints.n_restraints
             if result.restraints is not None and result.restraints.n_restraints
             else 0)),
    ]
    if st.max_shift_over_esd is not None:
        pairs.append(("_refine_ls_shift/su_max",
                      number("_refine_ls_shift/su_max", st.max_shift_over_esd)))
    pairs += [
        ("_computing_structure_refinement",
         text("_computing_structure_refinement", f"{DIST_NAME} {_VERSION}")),
        ("_pd_calc_method", text("_pd_calc_method", _CALC_METHOD[result.mode])),
        # an unstated geometry (WP-2015) is CIF's unknown value, never a guess
        ("_pd_instr_geometry",
         "?" if instrument.geometry.kind not in _INSTR_GEOMETRY
         else text("_pd_instr_geometry", _INSTR_GEOMETRY[instrument.geometry.kind])),
        ("_diffrn_radiation_probe", "neutron"
         if instrument.source.kind in NEUTRON_SOURCE_KINDS else "x-ray"),
    ]
    if instrument.geometry.divergence_slit == "automatic":
        # the intensities stay as measured; "fixed" is a default, so not stated
        pairs.append(("_pd_instr_cons_illum_flag", "yes"))
    absorption = result.absorption
    if absorption is not None and absorption.skipped is None:
        kind, source = _ABSORPTION[absorption.method]
        pairs += [("_exptl_absorpt_correction_type", kind),
                  ("_exptl_absorpt_process_details", text(
                      "_exptl_absorpt_process_details",
                      f"{source}, mu*length = {absorption.mu_r:.4g} "
                      f"({absorption.mu_r_source})"))]
    else:
        pairs.append(("_exptl_absorpt_correction_type", "none"))
    details = _special_details(
        result, structure, instrument, _not_held(result, structure, instrument))
    details += [said(site) for site in restated]
    no_su = frozenset(p.path for p in result.parameters if p.stderr is None)
    if details:
        pairs.append(("_pd_proc_ls_special_details",
                      text("_pd_proc_ls_special_details", _wrapped(details))))
    pairs += [
        ("_pd_proc_ls_profile_function",
         text("_pd_proc_ls_profile_function",
              _profile_description(instrument, structure, no_su))),
        ("_pd_proc_ls_background_function",
         text("_pd_proc_ls_background_function",
              _wrapped([_background_description(
                            instrument, _manual_refined(instrument, result)),
                        *_background_values(instrument, no_su),
                        *_component_details(instrument, "background", no_su)]))),
    ]
    positions = _peak_position_details(instrument, no_su)
    if positions and instrument.source.kind != "neutron_tof":
        pairs.append(("_pd_calibration_special_details",
                      text("_pd_calibration_special_details", _wrapped([positions]))))
    lines = _wavelengths(instrument)
    for tag, value in pairs:
        block.set_pair(tag, value)
    if instrument.source.kind == "neutron_tof":
        # A white beam states no wavelength (λ is a property of the channel),
        # so the tag is omitted rather than filled with a number nobody
        # measured.  What plays its part is the bank calibration, written in
        # the one free-text item cif_pd.dic defines for a calibration a reader
        # has to be told about in words (``_pd_calibration.special_details``,
        # held to the dictionary by ``io/cif/registry.py``).
        src = instrument.source
        tag = "_pd_calibration_special_details"
        block.set_pair(tag, text(tag, _wrapped([
            f"A time-of-flight bank at 2theta = {src.two_theta_bank_deg:.4g} deg; "
            f"TOF/us = {_value(src.difc, tag)} d + {_value(src.difa, tag)} d^2 + "
            f"{_value(src.tzero, tag)} + {_value(src.difb, tag)}/d, d in "
            f"Angstrom."])))
    elif len(lines) == 1:
        block.set_pair("_diffrn_radiation_wavelength", lines[0][0])
    else:
        loop = block.init_loop("_diffrn_radiation_wavelength", ["", "_id", "_wt"])
        for i, (lam, wt) in enumerate(lines, start=1):
            loop.add_row([lam, str(i), wt])


def _write_extinction(block, phase) -> None:
    """``_refine_ls_extinction_*`` on a phase's block, when its fit used one.

    The coefficient is :attr:`~rietx.schemas.structure.Phase.extinction`, the
    squared mosaic-block size in µm² of Sabine's (1988) primary-extinction
    model (``model/extinction.py``), and the method text says so, since the
    dictionary leaves a coefficient's meaning to its method.  Nothing is
    written for a phase that neither refined it nor set it off zero.
    """
    ext = phase.extinction
    if ext is None or not (ext.vary or ext.value != 0.0 or ext.stderr is not None):
        return
    pairs = [("_refine_ls_extinction_method", text(
                 "_refine_ls_extinction_method",
                 "Sabine (1988) primary extinction; coefficient D^2 in um^2")),
             ("_refine_ls_extinction_coef",
              _value(ext, "_refine_ls_extinction_coef"))]
    for tag, value in pairs:
        block.set_pair(tag, value)


def _write_phase_agreement(block, row: PhaseAgreement | None) -> None:
    """R_Bragg and R_F under their dictionary tags, on one phase's block.

    Tag names checked against the COMCIFS core dictionary rather than
    remembered.  ``_refine_ls_R_I_factor`` is the one whose own definition
    names it — "most often calculated in Rietveld refinements of powder data,
    where it is referred to as R~B~ or R~Bragg~"; ``_refine_ls_R_factor_all``
    is "the conventional R factor", sum|F(meas) − F(calc)| / sum|F(meas)|,
    which is McCusker eq (13) exactly.  ``_all`` rather than ``_gt`` because
    every partitionable reflection is summed: there is no intensity threshold
    (no ``_reflns_threshold_expression`` to point at).  For the same reason
    ``_refine_ls_number_reflns`` — "number of unique reflections used in the
    least-squares refinement" — is the count that entered the sums: unique
    (one per hkl orbit; GSAS's ``NFOBS`` counts (line, reflection) pairs
    instead, measured 654 against our 329 orbits on the same FAP pattern) and
    short of the phase's list by the reflections the fitted channels hold no
    top of (:func:`~rietx.optimize.statistics.primary_line_measured`).

    Nothing is written outside Rietveld mode, where the row is absent for
    cause — an omitted tag says "not measured", a zero would be a claim.
    """
    if row is None:
        return
    if row.r_bragg is not None:
        block.set_pair("_refine_ls_R_I_factor",
                       number("_refine_ls_R_I_factor", row.r_bragg))
    if row.r_f is not None:
        block.set_pair("_refine_ls_R_factor_all",
                       number("_refine_ls_R_factor_all", row.r_f))
    if row.n_reflections:
        block.set_pair("_refine_ls_number_reflns", str(row.n_reflections))


def _one_atom_geometry(geometry, structure: Structure, sites: list[OneAtomSite]):
    """``geometry`` for a file that states each of ``sites`` as one atom (#2716).

    The table lists every image the fit counted, and the images of such a site
    coincide in groups on its position.  A row is kept once for each set of
    distinct atoms, and a row from an atom to its own coincident image is left
    out.  A kept row that names such a site loses its esd, which holds the
    fitted distance off the position.
    """
    from ..crystallography.symmetry import _group_arrays, group_key, resolve_group

    landed = {(s.phase_index, s.atom_index): np.array(s.position) for s in sites}

    @functools.cache
    def operations(ip: int):
        phase = structure.phases[ip]
        return _group_arrays(group_key(
            resolve_group(phase.space_group, phase.symmetry_operations)))[1:3]

    @functools.cache
    def atom_at(ip: int, j: int, code: str | None):
        """One key per distinct atom: the first operation that reaches it, and
        the lattice translation from there."""
        if code is None or (ip, j) not in landed:
            return j, code
        rot, tran = operations(ip)
        op, _, cell = ("1", "", "555") if code == "." else code.partition("_")
        images = rot @ landed[ip, j] + tran
        off = images[int(op) - 1] - images
        first = int(np.argmax(np.all(np.abs(off - np.round(off)) < 1e-6, axis=1)))
        shift = np.round(off[first]).astype(int) + [int(c) - 5 for c in cell or "555"]
        return j, first, *shift.tolist()

    def rows(table, n: int):
        seen, out = set(), []
        for row in table or ():
            index = [getattr(row, f"atom_index_{k}") for k in range(1, n + 1)]
            if not any((row.phase_index, j) in landed for j in index):
                out.append(row)
                continue
            atoms = tuple(atom_at(row.phase_index, j, getattr(row, f"symmetry_{k}"))
                          for k, j in enumerate(index, start=1))
            ends = (row.phase_index, *(min(atoms, atoms[::-1], key=repr)
                                       if n > 2 else atoms))
            if len(set(atoms)) == n and ends not in seen:
                seen.add(ends)
                out.append(row.model_copy(update={"stderr": None}))
        return out

    return geometry.model_copy(update={
        "distances": rows(geometry.distances, 2), "angles": rows(geometry.angles, 3),
        "torsions": None if geometry.torsions is None else rows(geometry.torsions, 4)})


def _write_geometry_loops(block, result: RefinementResult, ip: int, name: str,
                          restated: list[OneAtomSite]) -> None:
    """``_geom_bond`` / ``_geom_contact`` / ``_geom_angle`` / ``_geom_torsion``.

    Tag names are the COMCIFS core dictionary's, checked rather than
    remembered (as WP-1069 did for the R factors): the ``_geom_bond.*``,
    ``_geom_contact.*`` and ``_geom_angle.*`` categories, written in the flat
    DDL1 alias spelling the rest of this block uses.  McCusker §11 asks for
    "both bonding and nonbonding" distances, which is exactly the split
    between the first two categories; ``_geom_angle`` carries only the bonded
    ones, because an angle between two contacts is not a shape anybody reads.
    A bonded row and an angle carry ``publ_flag yes`` and a contact ``no``,
    the dictionary's default (ITC Vol. G ch. 4.1, pp. 236-238).

    ``_geom_torsion`` (WP-1815) writes
    :attr:`~rietx.schemas.results.GeometryTable.torsions` as the table holds
    them: each torsion once, over a bonded chain, in Klyne and Prelog's sign
    and the dictionary's own range (``_enumeration.range -180.0:180.0``).
    A torsion carries ``publ_flag no``, the dictionary's default: the table
    lists every bonded chain up to a cap, coordination contacts of an ionic
    solid included, and a paper tabulates the few torsions its argument
    needs (SHELXL lists torsions only on request, ``CONF``).  Its value tag is the bare ``_geom_torsion``, the
    alias of ``_geom_torsion.angle``, for the reason the angle's is.  A table
    from before schema 0.60 holds ``None`` there and writes no loop.

    :class:`~rietx.schemas.results.GeometryTable` lists every atom's whole
    environment, so a bond between two sites is in it twice, once from each
    end.  **One direction is dropped here**: the CIF convention is that a bond
    appears once, and a consumer summing rows per atom (bond valences, say)
    would double-count otherwise.  Which direction survives is the atoms'
    order in the phase, and a same-site pair keeps both rows because they are
    two different bonds rather than one bond twice.

    A ``_geom_*_site_symmetry_*`` code is an index into a **listed** operation
    order.  The structure block (:func:`rietx.io.cif.blocks.write_structure_block`)
    writes that list on every block, in
    :func:`~rietx.model.geometry.symmetry_operations`' order over the group
    :func:`~rietx.crystallography.symmetry.resolve_group` returns, which is the
    order the bond search indexed.  So this writes no second loop.  The codes
    are part of each category's key in ``cif_core.dic``, and a key cannot be
    unknown, so a row whose image needs a lattice shift the one-digit code
    cannot express is left out of the loop and counted in
    ``_geom_special_details`` (issue #756 § 6), where it was ``?`` before.

    Standard uncertainties ride in the value as ``1.8548(12)``, the notation
    :func:`~rietx.crystallography.cif.format_su` writes for every other
    refined number here — never a separate ``_su`` column that a reader may or
    may not pick up.  A row whose esd is ``None`` (nothing it depends on was
    refined, or symmetry fixes it) is written as a plain number rather than an
    invented zero, its shortest ``repr`` (:func:`rietx.io.cif.numbers.number`),
    and ``_geom_special_details`` says so with the method (McCusker et al. 1999
    § 10).  It also says where the table had no room for a listing
    (:func:`~rietx.model.geometry._room_notes`), since a cut loop reads as a
    whole one.
    """
    geometry = result.geometry
    if geometry is None:
        return
    distances = [d for d in geometry.distances
                 if d.phase_index == ip and d.atom_index_1 <= d.atom_index_2]
    angles = [a for a in geometry.angles if a.phase_index == ip]
    torsions = [t for t in geometry.torsions or () if t.phase_index == ip]
    no_room = _room_notes(geometry, name)
    if not distances and not angles and not torsions and not no_room:
        return

    def coded(rows, n: int):
        return [r for r in rows
                if all(getattr(r, f"symmetry_{k}") for k in range(1, n + 1))]

    codable = coded(distances, 2)
    angles_codable = coded(angles, 3)
    torsions_codable = coded(torsions, 4)
    dropped = (len(distances) - len(codable) + len(angles) - len(angles_codable)
               + len(torsions) - len(torsions_codable))
    loops = []
    for tag, rows, flag in (("_geom_bond_", [d for d in codable if d.bonded], "yes"),
                            ("_geom_contact_", [d for d in codable if not d.bonded],
                             "no")):
        if rows:
            loops.append((tag, ["atom_site_label_1", "atom_site_label_2", "distance",
                                "site_symmetry_1", "site_symmetry_2", "publ_flag"],
                          [[text(f"{tag}atom_site_label_1", d.atom_1),
                            text(f"{tag}atom_site_label_2", d.atom_2),
                            number(f"{tag}distance", d.distance, d.stderr),
                            d.symmetry_1, d.symmetry_2, flag] for d in rows]))
    # the angle *value* is the one tag here whose flat DDL1 alias is not
    # ``<category>_<object>``: ``_geom_angle.value`` aliases to a bare
    # ``_geom_angle`` and ``_geom_torsion.angle`` to a bare ``_geom_torsion``,
    # so neither loop can share a prefix with its columns
    for cat, n, rows, flag in (("_geom_angle", 3, angles_codable, "yes"),
                               ("_geom_torsion", 4, torsions_codable, "no")):
        if rows:
            loops.append(("", [
                *(f"{cat}_atom_site_label_{k}" for k in range(1, n + 1)), cat,
                *(f"{cat}_site_symmetry_{k}" for k in range(1, n + 1)),
                f"{cat}_publ_flag"],
                [[*(text(f"{cat}_atom_site_label_{k}", getattr(r, f"atom_{k}"))
                    for k in range(1, n + 1)),
                  # degrees carry roundoff at 1e-14, so a planar chain's
                  # torsion prints 0.0 (the sum turns a -0.0 round to it)
                  number(cat, round(r.angle, 10) + 0.0, r.stderr),
                  *(getattr(r, f"symmetry_{k}") for k in range(1, n + 1)), flag]
                 for r in rows]))
    # each sentence only where a written row is what it describes: stating
    # a method no row used is a claim (_special_details' rule), so the su
    # sentence names only the kinds a written su belongs to
    kinds = [(name, [r.stderr for r in rows]) for name, rows in (
        ("distances", codable), ("angles", angles_codable),
        ("torsion angles", torsions_codable))]
    sus = [su for _, column in kinds for su in column]
    with_su = [name for name, column in kinds
               if any(su is not None for su in column)]
    details = []
    if with_su:
        named = (with_su[0] if len(with_su) == 1
                 else ", ".join(with_su[:-1]) + " and " + with_su[-1])
        details.append(
            f"Standard uncertainties of {named} are propagated "
            "through the full covariance of the refined parameters, cell "
            "included (McCusker et al. 1999, J. Appl. Cryst. 32, 36, section 10)"
            + (", with the Berar-Lelann factor" if result.statistics.esd_inflation
               is not None else "") + ".")
    if any(su is None for su in sus):
        details.append(
            "A value written without su depends on nothing refined, is fixed by "
            "symmetry, or has an su that is not known "
            "(_pd_proc_ls_special_details)." if result._derived_esds_lost else
            "A value written without su depends on nothing refined, "
            "or is fixed by symmetry.")
    here = [site.label for site in restated if site.phase_index == ip]
    if here:
        details.append(
            f"A distance or an angle to {', '.join(here)} has no su here. The refined "
            "one holds the uncertainty of a coordinate that the special position fixes "
            "(_pd_proc_ls_special_details).")
    details.extend(f"{note[0].upper()}{note[1:]}." for note in no_room)
    if dropped:
        details.append(f"{dropped} row{'s' if dropped > 1 else ''} whose image "
                       "needs a lattice translation beyond the one-digit symmetry "
                       f"code {'are' if dropped > 1 else 'is'} left out.")
    special = text("_geom_special_details", _wrapped(details)) if details else None
    for tag, columns, rows in loops:
        loop = block.init_loop(tag, columns)
        for row in rows:
            loop.add_row(row)
    if special is not None:
        block.set_pair("_geom_special_details", special)


#: ``_atom_type_scat_dispersion_source`` for a caller's measured pair
#: (``Dispersion.overrides``).  Short, for
#: :data:`~rietx.io.cif.blocks.SCAT_SOURCE_MAX`'s reason.
_DISPERSION_GIVEN = "given (Dispersion.overrides)"


def _dispersion(instrument: Instrument, phase) -> dict[str, tuple[float, float, str]] | None:
    """{species: (f′, f″, source)} at the primary line, as the fit used them.

    :func:`~rietx.crystallography.dispersion.resolve` is the forward model's own
    call, so the file states the numbers the fit computed with.  The CIF
    dictionary holds one pair per atom type, so a line whose pair differs (a Kβ
    line, WP-2416) is on ``RefinementResult.radiation`` and not in the file.  ``None`` where
    the fit applied no dispersion: a neutron source, or ``dispersion=None``.
    Rounded to the four decimals the table states, and
    :func:`~rietx.crystallography.dispersion.table_source` names the table.
    """
    from ..crystallography.dispersion import normalize_element, resolve, table_source

    source = instrument.source
    if (source.kind in NEUTRON_SOURCE_KINDS or source.dispersion is None
            or not phase.atoms):
        return None
    overrides = source.dispersion.overrides or {}
    species = [a.species for a in phase.atoms]
    wavelength = source.lines[0].wavelength.value
    values = resolve(species, wavelength, overrides)
    # four decimals, the table's own precision: an interpolation has no su to
    # state, and its seventeen-digit repr pushed a type row past 80 columns
    return {sp: (round(f.real, 4), round(f.imag, 4),
                 _DISPERSION_GIVEN if normalize_element(sp) in overrides
                 else table_source(sp, wavelength))
            for sp, f in values.items()}


def _moment_esds(result: RefinementResult, ip: int,
                 phase) -> dict[str, float]:
    """A refined moment's esd, per site label, for the magCIF ``magnitude_su``.

    A moment's uncertainty lives on the **modulus** DOF and nowhere else
    (WP-1327): the three crystal-axis components are written back from the DOFs
    at the end of a stage and their ``stderr`` stays ``None``, because the
    quantity the powder measures is |m| and a direction the powder cannot
    determine is *held* rather than given a small esd.  So the number that
    belongs in ``_atom_site_moment.magnitude_su`` is the esd of
    ``phases.i.atoms.j.moment.dof0``, read from
    :attr:`~rietx.schemas.results.RefinementResult.parameters` — the one writer
    (WP-1076), never recomputed here.

    A site whose moment did not refine is simply absent, and the writer puts a
    CIF ``.`` there rather than a zero.
    """
    esds: dict[str, float] = {}
    if not getattr(phase, "magnetic_symmetry", None):
        return esds
    by_path = {p.path: p for p in result.parameters}
    for j, atom in enumerate(phase.atoms):
        if atom.moment is None:
            continue
        row = by_path.get(f"{_atom_paths.base(ip, phase.atoms, j)}.moment.dof0")
        if row is not None and row.stderr is not None:
            esds[atom.label] = float(row.stderr)
    return esds


def _cif_pattern(result: RefinementResult, where: str) -> RefinementResult:
    """:func:`one_pattern`, naming the models each pattern's file takes."""
    return one_pattern(result, where, also=(
        " with ref.fitted_structures[h] and ref.fitted_instruments[h]"))


def refinement_cif_doc(result: RefinementResult, structure: Structure,
                       instrument: Instrument, *,
                       pattern: PatternData | None = None,
                       reflections: list[ReflectionRow] | None = None,
                       phase_index: int | None = None,
                       verify: bool = True) -> gemmi.cif.Document:
    """Build the refinement CIF as a gemmi document (see :func:`write_refinement_cif`).

    ``phase_index`` writes that phase's block alone, the fit and the pattern
    on it; ``None`` writes every phase's.
    """
    from ..crystallography.magnetic.validate import check_verify

    check_verify(verify)
    if phase_index is not None and phase_index not in range(len(structure.phases)):
        raise ValueError(f"refinement_cif_doc(): phase_index={phase_index} names no "
                         f"phase; the structure has {len(structure.phases)}, "
                         f"numbered from 0")
    from ..crystallography.symmetry import refuse_modulation

    for ip, phase in enumerate(structure.phases):
        if phase_index in (None, ip):
            refuse_modulation(phase, "a refinement CIF")
    result = _cif_pattern(result, "refinement_cif_doc()")
    if pattern is not None:
        require_matched_axis(pattern, "refinement_cif_doc()", instrument=instrument)
    doc = gemmi.cif.Document()
    agreement = {row.name: row for row in result.phase_agreement}
    probe = "neutron" if instrument.source.kind in NEUTRON_SOURCE_KINDS else "xray"
    taken: set[str] = set()
    volume_su = {row.phase_index: row.stderr for row in result.cell_volumes or []}
    # every row of ``parameters`` refined (WP-1999), so one with no esd is a
    # refined value whose su is unknown, never a fixed one (WP-2219)
    not_held = _not_held(result, structure, instrument)
    no_su = [p.path for p in result.parameters
             if p.stderr is None or p.path in not_held]
    # a site the fit left on a special position with more images than one atom
    # has there: the file states one atom that holds the same content (#2716)
    images = {path: m for path, m in images_of_findings(
        structure, result.diagnostics, not_held).items()
        if phase_index is None or path.startswith(f"phases.{phase_index}.")}
    stated, restated = as_one_atom(structure, images)
    no_su = [p for p in no_su if not any(p in site.fixed for site in restated)]
    no_su += [p for site in restated for p in site.unknown]
    fitted = result
    if restated and result.geometry is not None:
        fitted = result.model_copy(update={
            "geometry": _one_atom_geometry(result.geometry, stated, restated)})
    for ip, phase in enumerate(stated.phases):
        if phase_index not in (None, ip):
            continue
        block = doc.add_new_block(block_name(phase.name, ip, taken))
        # the structure block, its operation loop included: the geometry
        # loops' symmetry codes below index it
        # outside rietveld the atoms are a scaffold, so the block states no
        # composition read off them
        write_structure_block(block, phase, kind="refinement", probe=probe,
                              moment_magnitude_esds=_moment_esds(result, ip, phase),
                              # a Pawley or an extracted phase's atoms are a
                              # scaffold too (WP-2321)
                              composition=(result.mode == "rietveld"
                                           and phase.intensities == "structure"),
                              # the volume written is the stated cell's
                              cell_volume_su=(
                                  None if any(p.startswith(f"phases.{ip}.cell.")
                                              for p in not_held)
                                  else volume_su.get(ip)),
                              # none entered those intensities either (WP-2416)
                              dispersion=(_dispersion(instrument, phase)
                                          if result.mode == "rietveld"
                                          and phase.intensities == "structure"
                                          else None),
                              undetermined=frozenset(
                                  p.removeprefix(f"phases.{ip}.") for p in no_su
                                  if p.startswith(f"phases.{ip}.")),
                              verify=verify)
        # Structure-sensitive R factors, on the phase's *own* block: both tags
        # are core-dictionary `_refine_ls` items, whose scope is the structure
        # in the block, not the pattern.  So a multi-phase export gives each
        # phase its own pair, which is how they are read.
        _write_phase_agreement(block, agreement.get(phase.name))
        _write_extinction(block, phase)
        # Bonding geometry, on the phase's own block for the same reason the R
        # factors are: the labels a _geom_ loop names are that block's
        # _atom_site labels, and a code is resolved against that block's symop
        # loop.  Nothing is written when the fit produced no table.
        _write_geometry_loops(block, fitted, ip, phase.name, restated)
        if len(doc) == 1:
            # refinement scalars + the pattern loop live on the first block, so
            # a single-phase export is one self-contained block that both
            # read_pdcif (pattern) and structure_from_cif (structure) re-read
            _write_refinement_metadata(block, result, instrument, structure, restated)
            # a bank's result carries no 2θ curve and its source no
            # wavelength, so it has no angular pattern loop to write
            if result.two_theta is not None:
                write_pattern_block(block, result,
                                    instrument.source.primary_wavelength, pattern)
            if reflections:
                write_reflection_loop(block, reflections, structure)
    return doc


def write_refinement_cif(result: RefinementResult, structure: Structure,
                         instrument: Instrument, path: str | Path, *,
                         pattern: PatternData | None = None,
                         verify: bool = True) -> None:
    """Write a refinement CIF.

    Parameters
    ----------
    result
        The fit's result. A joint result of several patterns is refused.
    structure
        The refined phases with their esds: ``Refinement.fitted_structure``.
    instrument
        The refined instrument: ``Refinement.fitted_instrument``.
    path
        The file to write. An existing file is replaced.
    pattern
        The pattern the fit was given. With it the file lists every measured point, and
        marks those the fit left out with a weight of 0. ``None`` lists only the fitted
        points.
    verify
        ``True`` checks each phase carrying moments with
        :func:`~rietx.crystallography.magnetic.validate.validate_magnetic_phase` and
        refuses one it finds in error (``MAGNETIC_P1_MISMATCH``) before anything is
        written. ``False`` writes it anyway.

    Notes
    -----
    The file holds the structure, the fit and the pattern.  The structure carries
    its esds.  The fit is its R factors, wavelength, and profile and
    background models.

    ``structure`` must carry the refined values and their ``stderr`` (a fit
    leaves them on ``Refinement.fitted_structure``).  The pattern loop uses the
    pdCIF tags :func:`rietx.read_pdcif` reads and the structure block the tags
    :func:`rietx.Structure.from_cif` reads, so a **single-phase** file
    round-trips through the package's own readers — the claim is narrowed to
    single-phase on purpose (WP-1003, ratifying 0309): a multi-phase export
    writes one block per phase and each re-reads as a structure, but the
    pattern loop and refinement scalars live on the first block only, and
    nothing reassembles N blocks into one refinement.

    A joint result of several patterns is refused, because the file states one
    pattern and one set of R factors.  Write one file per pattern, from
    ``result.for_pattern(h)`` with that pattern's
    ``JointRefinement.fitted_structures[h]`` and ``fitted_instruments[h]``.

    :mod:`rietx.io.cif.powder` writes the profile loop.
    :meth:`~rietx.Refinement.write_cif` also writes the ``_refln`` loop, from
    the reflection table only a fit's compiled model can build
    (:func:`refinement_cif_doc`'s ``reflections``).
    """
    result = _cif_pattern(result, "write_refinement_cif()")
    if pattern is not None:
        require_matched_axis(pattern, "write_refinement_cif()", instrument=instrument)
    write_document(refinement_cif_doc(result, structure, instrument,
                                      pattern=pattern, verify=verify), path)
