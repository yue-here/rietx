"""What a fit on mode amplitudes reports: the irrep blocks as quantities (WP-1419 C4a).

A child stated on its parent's symmetry-adapted modes
(``crystallography.representation.distortion.displacive_statement``) refines
one absolute amplitude per mode.  The unit the reporting is about is the
**irrep block**, every mode sharing one ``(irrep, k, isotropy_group)`` over
all parent sites, fixed by symmetry before the fit (#286, 2026-09-16).  This
module computes, and decides nothing:

* at fit close, one :class:`~rietx.schemas.results.DistortionTotal` per block:
  A_τ, its esd from the block's own covariance, Hotelling's T² with m and no p,
  whether the block alone has the child's group, the largest displacement, and
  the Γ1 strain between the refined parent cell and the record's reference
  (:func:`distortion_totals`);
* on call, for any blocks or sets of blocks the caller names, a refit with them
  held at 0 and the nested comparison through
  :func:`~rietx.report.compare_freed`: ΔBIC at N/f², Hamilton's Λ and its p,
  both χ², and the detectability amplitude A_det when a bar is passed
  (:func:`distortion_block_tests`);
* a restricted refit that lands below the full fit proves the full fit stopped
  short, so the full fit is refitted from there and every held set tested again
  (Kerman et al. 2012, *Acta Cryst.* A**68**, 222, p. 231: the exclusion refit
  is the profile at A_B = 0, which cannot lie below the full model's optimum);
  the rows measured before each restart stay on its record, never as evidence;
* on every row, the statuses and last shifts of the two fits it rests on, and
  how collinear the held set is with the rest of the fit
  (:func:`block_collinearity`);
* the blocks the call did not hold, each with the reason;
* by default, the reduced-child retest of every single block whose final row
  sits at ΔBIC ≤ 0 with Λ p ≥ :data:`DISTORTION_REDUCED_RETEST_P`: the child
  refitted with only the blocks that read above the tie width, and the block
  tested again there (Kerman et al. 2012 § 3.5's inclusion step).

No verdict, threshold or warning is raised here; which numbers make a block
"supported" is a heuristic built on these.
"""

from __future__ import annotations

import math
import time
from collections.abc import Iterable

import numpy as np

from ..crystallography.representation import distortion as _dist
from ..schemas.common import Diagnostic
from ..schemas.results import DistortionTotal
from .schemas import (
    DistortionAmplitudeChange,
    DistortionBlockTest,
    DistortionBlockTests,
    DistortionReducedRetest,
    DistortionRestart,
    DistortionUntested,
)

# The amplitude (Å) of the one predict per mode that A_det reads λ_j at is the
# caller's (``detectability_probe``), as the bar is: λ_j(A) ∝ A^p_j holds to
# leading order only, so the probe moves A_det by the next order, and no one
# value has been shown to hold that error under a stated bar for every block.
# ``tests/test_distortion_totals.py`` measures it at 0.1 Å on two blocks of
# LaMnO₃ (Γ and zone-boundary) at one noise seed: within 2.1 % (p = 4) and
# 3.7 % (p = 2) of the bisected crossing, the bars that test enforces.
#: λ_j's exponent for a mode the pattern has no first-order term along: χ² is
#: even in it at the current structure, so Δy ∝ A² and λ ∝ A⁴ (symmetry).
EVEN_EXPONENT = 4
#: λ_j's exponent for every other mode: Δy ∝ A, so λ ∝ A² (arithmetic).
LINEAR_EXPONENT = 2

#: Printed on every :class:`~rietx.schemas.results.DistortionTotal`: what a
#: linearised esd of a norm is, whatever the block's size (the bias of a norm
#: estimated near zero is the Rice distribution's: Rice (1944), *Bell Syst.
#: Tech. J.* **23**, 282).
ESD_LABEL = "linearised; undefined at A_τ = 0 and Rice-biased below about 2 esd"
#: Which sign the amplitudes carry.  Only relative signs are measured; a lost
#: parent operation maps the structure onto a domain with the same pattern and
#: the same A_τ (Perez-Mato, Orobengoa & Aroyo 2010, *Acta Cryst.* A**66**, 558,
#: p. 570), and no canonical domain is chosen here.
SIGN_CONVENTION = ("as fitted, unmapped: the domain is the start's (displacive_statement "
                   "seeds the first mode positive); signs relative to it are measured, and "
                   "A_tau is the same in every domain")
#: The Λ p at or above which a single block whose final row has ΔBIC ≤ 0 gets
#: the reduced-child retest by default: the 5 % level, one of the significance
#: points Hamilton's Table 1 tabulates (1965, *Acta Cryst.* **18**, 502; his
#: Ex. 1 tests at it, his other examples use 0.005 and 0.01).  It selects which blocks get two more refits
#: and gates no output and no word; it is nominal for a block of even modes,
#: where Λ is not distributed as χ²_m.
DISTORTION_REDUCED_RETEST_P = 0.05

BlockKey = tuple[str, tuple[str, str, str], str]
_AMP = "phases.{}.distortion_modes.modes.{}.amplitude"


def distortion_blocks(phase) -> dict[BlockKey, list[int]]:
    """The irrep blocks of a phase on mode amplitudes: ``(irrep, k, isotropy_group)`` → mode indices.

    In the order the record lists them (the driving irrep first, as
    ``displacive_statement`` writes it).  Empty for a phase with no
    ``distortion_modes``.
    """
    out: dict[BlockKey, list[int]] = {}
    record = getattr(phase, "distortion_modes", None)
    if record is None:
        return out
    for i, m in enumerate(record.modes):
        out.setdefault((m.irrep, tuple(m.k), m.isotropy_group), []).append(i)
    return out


def hotelling_t2(amplitudes, covariance) -> float | None:
    """Aᵀ·Cov⁻¹·A, or ``None`` where Cov is not positive definite.

    Hotelling (1931), *Ann. Math. Statist.* **2**, 360.  Reported with m and no
    p: at a block whose truth may be zero χ² is even in the amplitudes, so this
    is about 4 × the likelihood ratio there (:data:`ESD_LABEL`'s neighbour in
    ``rietx.help``).
    """
    a = np.asarray(amplitudes, dtype=np.float64)
    try:
        chol = np.linalg.cholesky(np.asarray(covariance, dtype=np.float64))
    except np.linalg.LinAlgError:
        return None
    z = np.linalg.solve(chol, a)
    return float(z @ z)


def _block_covariance(table, theta, stderr_internal, correlation, paths) -> np.ndarray:
    """The amplitudes' covariance block, as every reported esd reads it (Bérar–Lelann included)."""
    return table.physical_covariance(theta, stderr_internal, correlation, paths)


def _largest_displacement(record, modes, amplitudes) -> float:
    """The largest |Σ_ν A_ν·v_νj| over the listed atoms, Å in the reference metric.

    The figure ISODISPLACE reports (Campbell, Stokes, Tanner & Hatch 2006,
    *J. Appl. Cryst.* **39**, 607), in the record's reference cell.
    """
    metric = _dist._cell_metric_from(record.reference_cell)
    v = np.array([record.modes[i].vectors for i in modes], dtype=np.float64)
    d = np.tensordot(np.asarray(amplitudes, dtype=np.float64), v, axes=1)
    return float(np.sqrt(np.max(np.einsum("ni,ij,nj->n", d, metric, d)))) if len(d) else 0.0


def _reference_strain(table, theta, phase, ip, values, stderr_internal, correlation):
    """(ε per parent axis, its esds) between the refined parent cell and the reference.

    ε_i = a_i/a_ref,i − 1 (``distortion.reference_strain``, read at the fit's
    values), σ(ε_i) = σ(a_i)/a_ref,i through the covariance every reported esd
    comes from; an esd is ``None`` where the edge was held or its column is one
    the data cannot see.  ``(None, None)`` for a phase with no ``parent_cell``.
    """
    if phase.parent_cell is None:
        return None, None
    paths = [f"phases.{ip}.parent_cell.cell.{n}" for n in ("a", "b", "c")]
    if not all(p in table._paths for p in paths):
        return None, None
    cell = phase.parent_cell.cell.model_copy(update={
        n: getattr(phase.parent_cell.cell, n).model_copy(update={"value": float(values[p])})
        for n, p in zip(("a", "b", "c"), paths, strict=True)})
    strain = _dist.reference_strain(phase.model_copy(update={
        "parent_cell": phase.parent_cell.model_copy(update={"cell": cell})}))
    esd: list[float | None] = [None, None, None]
    if stderr_internal is not None:
        rows = [table._paths[p] for p in paths]
        blind = table.unmeasured_rows(theta, stderr_internal, rows)
        cov = table.physical_covariance(theta, stderr_internal, correlation, paths)
        for i, p in enumerate(paths):
            if not blind[i] and cov[i, i] > 0.0:
                a_ref = float(values[p]) / (1.0 + strain[i])
                esd[i] = math.sqrt(float(cov[i, i])) / a_ref
    return strain, tuple(esd)


def distortion_totals(table, theta, structure, values, *, stderr_internal=None,
                      correlation=None, discarded=None,
                      diagnostics: list | None = None) -> list[DistortionTotal] | None:
    """One :class:`~rietx.schemas.results.DistortionTotal` per irrep block, at fit close.

    ``values`` is the table's decode at ``theta``.  A_τ = ‖A_B‖ (Perez-Mato,
    Orobengoa & Aroyo 2010, eqs. 5–7); its esd is √(c·Cov·cᵀ) with c = A_B/A_τ,
    and T² = A_Bᵀ·Cov⁻¹·A_B, both on
    :meth:`~rietx.params.vector.ParameterTable.physical_covariance`, the
    covariance every reported esd is read from, which already carries the
    Bérar–Lelann factor.  Both are ``None`` without a covariance, where a
    block's column is one the data cannot see (``unmeasured_rows``), where the
    block's covariance is singular (a held amplitude), or, for the esd, at
    A_τ = 0.  ``None`` when no phase carries ``distortion_modes``.

    A block whose amplitudes a discarded direction touched still has an esd
    on A_τ where c is estimable (``discarded``, WP-2230,
    :meth:`~rietx.params.vector.ParameterTable.unmeasured_functions`); its
    T² stays ``None``, since Cov⁻¹ of a block the data do not fully
    determine does not exist.

    Each block carries its phase's Γ1 strain between the refined parent cell
    and the record's reference, with esds (:func:`_reference_strain`): A_τ is
    read in that fixed reference, never re-decomposed against the refined
    cell, so the strain is what says how far the two have come apart.  The
    strain is read off the phase's parent cell and is the same on every block,
    so the lattice-shift map below leaves it alone.

    The blocks are read off the fitted *structure*, decomposed in the
    record's frozen reference metric
    (:func:`~rietx.crystallography.representation.distortion.fitted_reading`):
    where the amplitudes put an atom a lattice translation, or onto another
    image of its species, from the structure a smaller amplitude vector
    describes, the block's A_τ, esd, T² and largest displacement are those of
    the decomposed amplitudes A' = M·A + b, the covariance carried through M
    (Cov' = M·Cov·Mᵀ over the phase's amplitudes), and one
    ``DISTORTION_LATTICE_SHIFTED`` info is appended to ``diagnostics`` (when
    given) naming each such atom.  Elsewhere the parameters are read as
    they stand.  Where a shifted reading exists but is not settled (tied
    images or pairings, or amplitudes that do not rebuild the crystal), the
    blocks are the parameters' own too and a ``DISTORTION_READING_UNDECIDED``
    warning says what was open: the caller decides.
    """
    out: list[DistortionTotal] = []
    any_modes = False
    for ip, phase in enumerate(structure.phases):
        record = getattr(phase, "distortion_modes", None)
        if record is None:
            continue
        any_modes = True
        strain, strain_esd = _reference_strain(table, theta, phase, ip, values,
                                               stderr_internal, correlation)
        action, tried = None, False
        all_paths = [_AMP.format(ip, i) for i in range(len(record.modes))]
        reading = _dist.fitted_reading(
            phase, np.array([values[p] for p in all_paths], dtype=np.float64))
        if reading.shifted and diagnostics is not None:
            diagnostics.append(_lattice_shifted(ip, phase, values, all_paths, reading))
        elif reading.unsettled is not None and diagnostics is not None:
            diagnostics.append(_reading_undecided(ip, phase, values, all_paths, reading))
        for (irrep, k, group), modes in distortion_blocks(phase).items():
            if reading.shifted:
                # the decomposed block, A' = M·A + b: its covariance goes through M's
                # rows over every amplitude of the phase
                paths, w = all_paths, reading.linear_map[modes]
                a = reading.amplitudes[modes]
            else:
                paths, w = [_AMP.format(ip, i) for i in modes], None
                a = np.array([values[p] for p in paths], dtype=np.float64)
            a_tau = float(np.linalg.norm(a))
            esd = t2 = None
            if stderr_internal is not None and (correlation is not None or len(paths) == 1):
                rows = [table._paths[p] for p in paths]
                blind = table.unmeasured_rows(theta, stderr_internal, rows)
                if not any(blind):
                    cov = _block_covariance(table, theta, stderr_internal, correlation, paths)
                    if w is not None:
                        cov = w @ cov @ w.T
                    t2 = hotelling_t2(a, cov)
                    if t2 is not None and a_tau > 0.0:
                        c = a / a_tau
                        esd = float(math.sqrt(max(float(c @ cov @ c), 0.0)))
                elif (a_tau > 0.0 and discarded is not None
                      and not table.unmeasured_functions(
                          theta, stderr_internal, rows,
                          ((a / a_tau) if w is None else (a / a_tau) @ w)[None, :],
                          correlation=correlation, discarded=discarded)[0]):
                    c = a / a_tau
                    cov = table.physical_covariance(theta, stderr_internal, correlation,
                                                    paths, discarded=discarded)
                    if w is not None:
                        cov = w @ cov @ w.T
                    esd = float(math.sqrt(max(float(c @ cov @ c), 0.0)))
            if not tried:
                # a report field never aborts the fit it describes: a record
                # whose parent operations miss the reference structure has no
                # action to read ``primary`` from, so it is unanswered
                tried = True
                try:
                    action = _dist.amplitude_action(phase)
                except RuntimeError:
                    action = None
            primary = None
            if action is not None:
                generic = np.zeros(len(record.modes))
                generic[modes] = _dist._generic_seed(len(modes))[0]
                primary = len(action.stabiliser(generic)) == action.n_child
            out.append(DistortionTotal(
                phase=ip, irrep=irrep, k=k, isotropy_group=group, modes=list(modes),
                n_modes=len(modes), a_tau=a_tau, esd=esd, esd_label=ESD_LABEL, t2=t2,
                primary=primary,
                sign_convention=SIGN_CONVENTION,
                largest_displacement=_largest_displacement(record, modes, a),
                reference_strain=strain, reference_strain_esd=strain_esd))
    return out if any_modes else None


def _lattice_shifted(ip, phase, values, paths, reading) -> Diagnostic:
    """``DISTORTION_LATTICE_SHIFTED``: the amplitudes describe their structure a lattice translation away."""
    labels = [a.label for a in phase.atoms]
    named = []
    glossed = False  # the pairing's phrase is glossed once, where it first appears
    for j, n in reading.shifted.items():
        text = f"{labels[j]} {n}"
        if j in reading.repaired:
            text += ", paired with another image of its species"
            if not glossed:
                text += (", that is, the pairing matched one of its images to a reference site "
                         "of its species other than its own")
                glossed = True
        named.append(text)
    blocks = distortion_blocks(phase)
    own = [float(np.linalg.norm([values[paths[i]] for i in m])) for m in blocks.values()]
    read = [float(np.linalg.norm(reading.amplitudes[m])) for m in blocks.values()]
    names = [f"{irrep}@{','.join(k)}" for irrep, k, _ in blocks]
    seat = {p: float(v) for p, v in zip(paths, reading.amplitudes, strict=True)}
    return Diagnostic(
        level="info", code="DISTORTION_LATTICE_SHIFTED",
        message=(f"phase {ip}'s mode amplitudes carry {len(named)} listed atom"
                 f"{'' if len(named) == 1 else 's'} a lattice translation from the structure "
                 "they describe (lattice vectors in child fractions, units of the child "
                 f"cell's edges: {'; '.join(named)}), so its distortion "
                 "totals read that structure's decomposed amplitudes, A_tau "
                 + ", ".join(f"{n} {r:.4f}" for n, r in zip(names, read))
                 + " A, where the parameters' own block norms are "
                 + ", ".join(f"{n} {o:.4f}" for n, o in zip(names, own))
                 + f" A (longest paired move {reading.largest_pair_distance:.3f} A)."),
        where=list(paths), value=float(len(named)),
        suggestion=("To start a next fit or a series step from the same structure on the "
                    f"decomposed amplitudes, ref.set_values({seat!r})."))


def _reading_undecided(ip, phase, values, paths, reading) -> Diagnostic:
    """``DISTORTION_READING_UNDECIDED``: a shifted reading exists and is not settled, so none is taken."""
    labels = [a.label for a in phase.atoms]
    opened = reading.unsettled
    why = []
    if opened.tied:
        why.append("equally near images, as lattice translations in child fractions: " + "; ".join(
            f"{labels[j]} {' or '.join(str(n) for n in images) or 'about another atom of its species'}"
            for j, images in sorted(opened.tied.items())))
    if opened.swapped:
        why.append(f"a second pairing as short for {', '.join(labels[j] for j in opened.swapped)}")
    if not opened.rebuilds:
        why.append("the nearest images, taken atom by atom, do not rebuild the crystal")
    atoms = set(opened.tied) | set(opened.swapped)
    blocks = ", ".join(
        f"{irrep}@{','.join(k)} {float(np.linalg.norm([values[paths[i]] for i in m])):.4f}"
        for (irrep, k, _), m in distortion_blocks(phase).items())
    own = float(np.linalg.norm([values[p] for p in paths]))
    if opened.amplitudes is None:
        suggestion = (f"The caller decides. Keep these amplitudes (|A| {own:.4f} A), or set a "
                      "vector of your own and rerun. None is offered: only each atom's nearest "
                      "image was tried, and a shorter vector of this crystal may exist.")
    else:
        # to 1e-12 A, so a zero prints as one
        seat = {p: round(float(v), 12) + 0.0 for p, v in zip(paths, opened.amplitudes, strict=True)}
        among = (", one of several, which can differ in length, taken by a fixed order and not "
                 "by merit"
                 if atoms else "")
        suggestion = (f"The caller decides. Keep these amplitudes (|A| {own:.4f} A), or take a "
                      f"shorter vector of the same crystal (|A| "
                      f"{float(np.linalg.norm(opened.amplitudes)):.4f} A{among}): "
                      f"ref.set_values({seat!r}), and rerun.")
    return Diagnostic(
        level="warning", code="DISTORTION_READING_UNDECIDED",
        message=(f"phase {ip}'s mode amplitudes carry atoms past their nearest reference images, "
                 f"and which smaller vector describes the structure is not settled "
                 f"({', and '.join(why)}). The structure and the pattern are the fit's in either "
                 "case. The distortion totals are the refined parameters' own, "
                 f"A_tau {blocks} A."),
        where=list(paths), value=float(len(atoms)), suggestion=suggestion)


def block_comparison(chi2_restricted: float, chi2_full: float, n_points: int, m: int, *,
                     esd_inflation_restricted: float | None,
                     esd_inflation_full: float | None,
                     chi2_red_full: float) -> tuple[float | None, float, float]:
    """(ΔBIC, Λ, Λ's p) for m parameters held at 0, from the two fits' numbers.

    Parameters
    ----------
    chi2_restricted
        χ² of the fit with the m parameters held at 0, as Σw·Δ² and not divided by the
        points.
    chi2_full
        χ² of the fit with them free, on the same points.
    n_points
        The number of points fitted.
    m
        How many parameters the first fit holds.
    esd_inflation_restricted
        ``Statistics.esd_inflation`` of the fit that holds them. ΔBIC counts the points
        divided by its square. ``None`` counts them all.
    esd_inflation_full
        ``Statistics.esd_inflation`` of the fit that frees them. Λ is divided by its
        square. ``None`` divides by 1.
    chi2_red_full
        Reduced χ² of the fit that frees them.

    Notes
    -----
    ΔBIC is :func:`~rietx.report.delta_bic` at N_eff = N/f², f the
    **restricted** fit's ``esd_inflation``, as :func:`~rietx.report.compare_freed`
    charges it (Schwarz 1978, *Ann. Statist.* **6**, 461; Kass & Raftery 1995,
    *J. Am. Stat. Assoc.* **90**, 773).  Λ = (χ²_r − χ²_f)/(χ²_red·f²) with
    χ²_red and f both of the **full** fit: Hamilton's (1965, *Acta Cryst.*
    **18**, 502) F form, the χ² difference on rietx's esd scale, read against
    χ²_m for its upper-tail p.  Both χ² are the unreduced Σw·Δ².  ΔBIC is
    ``None`` where either is not positive.
    """
    from scipy.stats import chi2 as chi2_dist

    from ..optimize.statistics import effective_sample_size
    from .layer2 import delta_bic

    n_eff = effective_sample_size(n_points, esd_inflation_restricted)
    dbic = delta_bic(chi2_restricted, chi2_full, n_points, m, n_effective=n_eff)
    f_full = 1.0 if esd_inflation_full is None else float(esd_inflation_full)
    lam = (chi2_restricted - chi2_full) / (chi2_red_full * f_full * f_full)
    return dbic, lam, float(chi2_dist.sf(lam, m))


def detectability_target(chi2_red_full: float, esd_inflation: float | None, n_points: int,
                         m: int, bar: float) -> float:
    """The λ a block of m modes needs for its ΔBIC to reach ``bar``: χ²_red·f²·(m·ln N_eff + bar).

    To first order ΔBIC ≈ λ/(χ²_red·f²) − m·ln N_eff with λ on the file's σ
    (N_eff = N/f², f the restricted fit's, as the block's ΔBIC charges it; the
    penalty is Schwarz 1978, *Ann. Statist.* **6**, 461).  Its N_eff floor of 2
    is :func:`~rietx.report.delta_bic`'s own, so target and row charge one penalty.
    """
    from ..optimize.statistics import effective_sample_size

    f = 1.0 if esd_inflation is None else float(esd_inflation)
    n_eff = effective_sample_size(n_points, esd_inflation)
    return chi2_red_full * f * f * (m * math.log(max(n_eff, 2.0)) + bar)


def detectability_amplitude(lambdas, exponents, target: float, *,
                            probe: float) -> float | None:
    """A_det = min_j probe·(target/λ_j)^(1/p_j), Å; ``None`` where no mode moves the pattern.

    Parameters
    ----------
    lambdas
        For each mode, how much χ² changes when its amplitude alone is moved to
        ``probe``. A mode at 0 is left out.
    exponents
        For each mode, the power of the amplitude that change grows with: 4 or 2. The
        order is that of ``lambdas``.
    target
        The change in χ² that counts as detected, from :func:`detectability_target`. At
        or below 0 the answer is 0.
    probe
        The amplitude ``lambdas`` was computed at, in Å.

    Notes
    -----
    ``lambdas[j]`` is Σ((y(A_j = probe) − y)/σ)² for mode j, one predict
    each, and ``exponents[j]`` is p_j, 4 (:data:`EVEN_EXPONENT`) or 2
    (:data:`LINEAR_EXPONENT`).  Since λ_j(A) = λ_j(probe)·(A/probe)^p_j to
    leading order, each term is the amplitude at which mode j alone reaches
    ``target`` (:func:`detectability_target`), and the block's is the smallest.
    A ``target`` at or below 0 is reached at 0.  No published formula is
    ported: this is arithmetic on a leading power of the amplitude, whose
    exponents come from symmetry (Perez-Mato, Orobengoa & Aroyo 2010, *Acta
    Cryst.* A**66**, 558) and whose target is the BIC penalty (Schwarz 1978).
    """
    if target <= 0.0:
        return 0.0
    terms = [probe * (target / lam) ** (1.0 / p)
             for lam, p in zip(lambdas, exponents, strict=True) if lam > 0.0]
    return min(terms) if terms else None


def block_collinearity(covariance, paths, held) -> tuple[float | None, list[tuple[str, float]]]:
    """How collinear a held set is with every other free parameter: (R²_max, partners).

    ``covariance`` is the covariance of a fit's free parameters, in the order
    of ``paths``; ``held`` names the held set's amplitudes among them.  R²_max
    is the largest squared canonical correlation between the held set B and
    the rest R (Hotelling 1936, *Biometrika* **28**, 321), the largest R² any
    combination of B's amplitudes has on R: the largest ρ² of
    S_BR·S_RR⁻¹·S_RB·w = ρ²·S_BB·w (the eigenproblem as Uurtio et al. 2017,
    *ACM Comput. Surv.* **50**, 95, § 2.2 state it), so
    λ_max(S_BB^{-1/2}·S_BR·S_RR⁻¹·S_RB·S_BB^{-1/2}), which is
    1 − λ_min(S_BB^{-1/2}·C·S_BB^{-1/2}) with C = ((S⁻¹)_BB)⁻¹, B's
    covariance given R.  The partners are the three outside parameters j with
    the largest R² on B's span, S_jB·S_BB⁻¹·S_Bj/S_jj (=
    1 − 1/(S_jj·((S on {j} ∪ B)⁻¹)_jj)), as ``(path, r2)``, largest first.

    ``collinearity`` is invariant to any invertible reparametrisation within
    B and within R.  Each partner's R² is invariant to one within B and to
    rescaling any one parameter, but the partner *list* is not invariant to a
    change of basis among the other parameters R (a rotation of two R columns
    can change which are named and their R²), so a partner that is another
    block's mode amplitude depends on that block's mode basis.  They describe the model and the data range, are
    about as high on a block whose true amplitude is zero, and are read
    against no threshold.  A free column that measured nothing (zero or
    non-finite variance: ``ParameterTable.unmeasured_free``, which a
    discarded direction marks too) has no covariance with anything and is
    left out of R; where any of B's columns is one, or S_BB is not positive
    definite, the held set is unmeasured and the answer is ``(None, [])``.
    S_RR's inverse is its pseudo-inverse, so an exact degeneracy outside B
    moves nothing.

    **Not yet validated.**  This definition (canonical R² and partner paths rather
    than a per-mode R² or a pairwise ρ) is revisited if a sealed family shows
    the named partner wrong on more than 10 % of its seeds against a held
    control.
    """
    cov = np.asarray(covariance, dtype=np.float64)
    index = {p: i for i, p in enumerate(paths)}
    if not held or any(h not in index for h in held):
        return None, []
    b = [index[h] for h in held]
    var = np.diag(cov)
    if not all(math.isfinite(var[i]) and var[i] > 0.0 for i in b):
        return None, []
    inside = set(b)
    rest = [i for i in range(len(paths))
            if i not in inside and math.isfinite(var[i]) and var[i] > 0.0]
    keep = b + rest
    d = np.sqrt(var[keep])
    corr = cov[np.ix_(keep, keep)] / np.outer(d, d)
    k = len(b)
    try:
        chol = np.linalg.cholesky(corr[:k, :k])
    except np.linalg.LinAlgError:
        return None, []
    if not rest:
        return 0.0, []
    from scipy.linalg import solve_triangular

    from ..optimize import lapack

    # W = L⁻¹·P_BR, so W·Wᵀ-type products are P_BB^{-1/2}-whitened up to a rotation
    w = solve_triangular(chol, corr[:k, k:], lower=True)
    m = w @ lapack.pinv(corr[k:, k:]) @ w.T
    r2_max = float(min(max(lapack.eigvalsh(0.5 * (m + m.T))[-1], 0.0), 1.0))
    r2_j = np.clip(np.einsum("ij,ij->j", w, w), 0.0, 1.0)
    order = np.argsort(-r2_j, kind="stable")[:3]
    return r2_max, [(paths[rest[j]], float(r2_j[j])) for j in order]


def _free_covariance(ref) -> tuple[np.ndarray, list[str]] | None:
    """The free parameters' covariance of ``ref``'s own fit, with their paths.

    Read from :attr:`~rietx.Refinement._answer_covariance`, the
    answer-producing stage's, and only where that tuple carries the result
    ``ref`` holds, so a row never reads the covariance of another fit.
    ``None`` where the fit kept none, or none with correlations.
    """
    kept = getattr(ref, "_answer_covariance", None)
    if (kept is None or kept[0] is not ref.result_ or kept[3] is None
            or kept[4] is None):
        return None
    _result, table, theta, stderr_internal, correlation = kept[:5]
    return table._cov_free(theta, stderr_internal, correlation), list(table.free_paths)


# --------------------------------------------------------------------------
# the call
# --------------------------------------------------------------------------

def _is_key(item) -> bool:
    """A block key: a tuple, or the list a ``model_dump(mode="json")`` read back gives."""
    return isinstance(item, DistortionTotal) or (
        isinstance(item, (tuple, list)) and len(item) == 3 and isinstance(item[0], str)
        and isinstance(item[1], (tuple, list)))


def _resolve(structure, item) -> tuple[int, BlockKey]:
    """(phase index, key) for one block named by key or by its DistortionTotal."""
    if isinstance(item, DistortionTotal):
        key = (item.irrep, tuple(item.k), item.isotropy_group)
        if not 0 <= item.phase < len(structure.phases):
            raise ValueError(f"the DistortionTotal names phase {item.phase}, but this "
                             f"refinement has {len(structure.phases)}; it is from another fit")
        phases = [item.phase]
    else:
        irrep, k, group = item
        key = (str(irrep), tuple(str(c) for c in k), str(group))
        phases = [ip for ip, ph in enumerate(structure.phases) if key in distortion_blocks(ph)]
        if len(phases) > 1:
            raise ValueError(
                f"block {key} is in phases {phases}; name it by its DistortionTotal, "
                "which carries the phase")
    if not phases or key not in distortion_blocks(structure.phases[phases[0]]):
        known = sorted({b for ph in structure.phases for b in distortion_blocks(ph)})
        raise ValueError(f"no irrep block {key}; the blocks are {known}")
    return phases[0], key


def held_sets(structure, hold, free=None) -> list[tuple[int, list[BlockKey]]]:
    """The held sets a ``hold`` argument names, each as (phase, keys).

    ``hold`` is ``None`` (every block of every phase that is not all
    parent-invariant and whose amplitudes all varied in the fit, i.e. every
    path of it in ``free``, each alone) or a list whose items are a block or a
    set of blocks held together; a block is a ``(irrep, k, isotropy_group)``
    key (a tuple, or the list a JSON round trip gives) or its
    :class:`~rietx.schemas.results.DistortionTotal`.  With ``free=None`` every
    amplitude counts as varied.
    """
    if hold is None:
        out = []
        for ip, ph in enumerate(structure.phases):
            for key, modes in distortion_blocks(ph).items():
                if all(ph.distortion_modes.modes[i].parent_invariant for i in modes):
                    continue
                if free is not None and not all(_AMP.format(ip, i) in free for i in modes):
                    continue
                out.append((ip, [key]))
        return out
    out = []
    for item in hold:
        members = [item] if _is_key(item) else list(item)
        if not members:
            raise ValueError("an empty set of blocks holds nothing")
        resolved = [_resolve(structure, b) for b in members]
        phases = {p for p, _ in resolved}
        if len(phases) != 1:
            raise ValueError(f"a held set spans phases {sorted(phases)}; hold one phase's blocks")
        keys = list(dict.fromkeys(k for _, k in resolved))
        out.append((phases.pop(), keys))
    return out


def _free_paths(result) -> list[str]:
    return [p.path for p in result.parameters if p.vary]


def _fit_one_stage(ref, data, free: Iterable[str], *, mode, limits, name: str):
    """Refit the trial ``ref`` in one stage freeing ``free``, measured as its fit was.

    Each χ² here is read against that fit's, so the refit takes the fit's
    windows, restraint weight and plan settings, by the route
    :meth:`~rietx.refine.Refinement.evaluate` takes.  On the default windows a
    refit of a fit at ``window_slack_deg=0.5`` counted the peak tails between
    the two as the held block's.  A stage's own ``ftol`` and
    ``lorentz_window_tol`` are not taken.  Neither enters how a χ² is
    measured, and a restart has to finish what they left short of the minimum.
    """
    from ..strategy.refit import _RestartPlan
    from ..strategy.staged import refit_stage

    # the settings of the caller's fit's last stage (``Refinement._plan_settings``,
    # WP-2317 R6), its stop included
    settings = ref._plan_settings
    plan = _RestartPlan(
        stages=[refit_stage(ref._answer_stage, name, free, to_minimum=True,
                            lorentz_window_tol=None)],
        window_tol=settings["window_area_tol"],
        correlation_guard=settings["correlation_guard"],
        phase_support_sigma=settings["phase_support_sigma"],
        shift_over_esd_tol=settings["shift_over_esd_tol"],
        fall_tol=settings["predicted_chi2_reduction_tol"])
    return ref.fit(data, mode=mode, plan=plan, two_theta_limits=limits, telemetry=False)


def _amplitudes(phase) -> np.ndarray:
    return np.array([m.amplitude.value for m in phase.distortion_modes.modes], dtype=np.float64)


def _a_det(restricted, phase: int, modes: list[int], target: float,
           probe_amplitude: float) -> float | None:
    """A_det of ``modes`` at the restricted optimum: one predict per mode at the probe."""
    from ..schemas.results import require_two_theta_grid

    result = restricted.result_
    tt = require_two_theta_grid(result, "distortion_block_tests()")
    sigma = np.asarray(result.sigma)
    even = _dist.amplitude_action(restricted.structure.phases[phase]).even(
        _amplitudes(restricted.structure.phases[phase]))
    lambdas, exponents = [], []
    probe = restricted._trial(record=False)
    # the baseline from the probe too: it has not fitted, so it compiles at
    # the default peak cut, while the fitted object compiles at its fit's
    # (WP-2235) and every λ would gain the tails between the two
    y0 = np.asarray(probe.predict(tt))
    for i in modes:
        path = _AMP.format(phase, i)
        probe.set_values({path: probe_amplitude})
        y = np.asarray(probe.predict(tt))
        probe.set_values({path: 0.0})
        lambdas.append(float(np.sum(((y - y0) / sigma) ** 2)))
        exponents.append(EVEN_EXPONENT if even[i] else LINEAR_EXPONENT)
    return detectability_amplitude(lambdas, exponents, target, probe=probe_amplitude)


def _test_one(full, data, phase: int, keys: list[BlockKey], bar: float | None,
              probe: float | None = None, covariance=False):
    """One held set's row, and the restricted refinement it came from.

    ``covariance`` is :func:`_free_covariance` of ``full``, passed in by a
    caller testing several sets against one fit; ``False`` reads it here.
    """
    from .layer2 import _freed_comparison

    result = full.result_
    blocks = distortion_blocks(full.structure.phases[phase])
    modes = sorted(i for k in keys for i in blocks[k])
    paths = [_AMP.format(phase, i) for i in modes]
    free = _free_paths(result)
    missing = [p for p in paths if p not in free]
    if missing:
        raise ValueError(
            f"the full fit did not free {missing[0]}"
            + (f" and {len(missing) - 1} more" if len(missing) > 1 else "")
            + f" of block(s) {keys}, so holding them at 0 compares nothing; free every "
            "amplitude of a block the full fit is to be compared on")
    # held at 0 by a pin on each amplitude, so a row the caller set to refine
    # stays at 0 too; one the caller fixed is not moved (WP-2341, A9)
    full._refuse_fixed_scan(paths, "a distortion block test")
    restricted = full._trial(record=False)
    restricted._pin(paths)
    restricted.set_values({p: 0.0 for p in paths})
    t0 = time.perf_counter()
    _fit_one_stage(restricted, data, [p for p in free if p not in set(paths)],
                   mode=result.mode, limits=full._limits, name="restricted")
    wall = time.perf_counter() - t0
    # a bank solved on coarse Lorentzian windows is the restart's to finish
    cmp = _freed_comparison(restricted.result_,
                            {row.path: row.value for row in restricted.parameters()},
                            full, restricted, lorentz=False)
    fs = result.statistics
    dbic, lam, p = block_comparison(
        cmp.chi2_restricted, cmp.chi2_full, cmp.n_points, cmp.n_added,
        esd_inflation_restricted=cmp.esd_inflation, esd_inflation_full=fs.esd_inflation,
        chi2_red_full=fs.chi2)
    a_det = None
    if bar is not None:
        target = detectability_target(fs.chi2, cmp.esd_inflation, cmp.n_points,
                                      len(modes), bar)
        a_det = _a_det(restricted, phase, modes, target, probe)
    if covariance is False:
        covariance = _free_covariance(full)
    r2, partners = (None, []) if covariance is None else block_collinearity(
        covariance[0], covariance[1], paths)
    row = DistortionBlockTest(
        phase=phase, held=[(i, k, g) for i, k, g in keys], m=cmp.n_added,
        n_points=cmp.n_points, chi2_restricted=cmp.chi2_restricted, chi2_full=cmp.chi2_full,
        esd_inflation_restricted=cmp.esd_inflation, esd_inflation_full=fs.esd_inflation,
        chi2_red_full=fs.chi2, delta_bic=dbic, lambda_=lam, lambda_p=p, a_det=a_det,
        wall_s=wall, status_restricted=cmp.status_restricted, status_full=cmp.status_full,
        chi2_ordered=cmp.chi2_ordered,
        max_shift_over_esd_restricted=restricted.result_.statistics.max_shift_over_esd,
        max_shift_over_esd_full=fs.max_shift_over_esd,
        collinearity=r2, collinearity_partners=partners)
    return row, restricted


def _restart(full, restricted, data, phase: int, keys: list[BlockKey]):
    """The full model refitted from ``restricted``'s optimum, the held blocks re-seeded."""
    blocks = distortion_blocks(restricted.structure.phases[phase])
    seed = {}
    for key in keys:
        modes = blocks[key]
        direction = _dist._generic_seed(len(modes))[0] * _dist.DISTORTION_SEED
        seed.update({_AMP.format(phase, i): float(v) for i, v in zip(modes, direction)})
    new = restricted._trial(record=False)
    new.set_values(seed)
    _fit_one_stage(new, data, _free_paths(full.result_), mode=full.result_.mode,
                   limits=full._limits, name="restart")
    return new


# the reasons an untested entry gives, in words
_NOT_NAMED = "not named in hold="
_INVARIANT = ("every mode of this block is invariant under the parent group, so holding it "
              "at 0 tests no lowering of the parent's symmetry; hold=None holds only blocks "
              "that lower it")
_NOT_FREED = ("the fit did not free every amplitude of this block, so a refit holding it at 0 "
              "compares nothing")
_STRAIN = "a lattice strain, not a mode-amplitude block; this call holds amplitudes only"


def _untested(structure, hold, sets) -> list[DistortionUntested]:
    """Every block of every phase the call touched that has no row, and the
    lattice strains of such a phase stated through its parent, with why."""
    tested = {(p, k) for p, keys in sets for k in keys}
    if hold is None:
        phases = [ip for ip, ph in enumerate(structure.phases) if distortion_blocks(ph)]
    else:
        phases = sorted({p for p, _ in sets})
    out = []
    for ip in phases:
        ph = structure.phases[ip]
        for key, modes in distortion_blocks(ph).items():
            if (ip, key) in tested:
                continue
            if hold is not None:
                reason = _NOT_NAMED
            elif all(ph.distortion_modes.modes[i].parent_invariant for i in modes):
                reason = _INVARIANT
            else:
                reason = _NOT_FREED
            out.append(DistortionUntested(phase=ip, block=key, reason=reason))
        cell = getattr(ph, "parent_cell", None)
        if cell is not None:
            out.extend(DistortionUntested(phase=ip, path=f"phases.{ip}.parent_cell.strain.{j}",
                                          reason=_STRAIN)
                       for j in range(len(cell.strain)))
    return out


def _candidates(full, phase: int) -> list[BlockKey]:
    """The blocks of ``phase`` that ``hold=None`` holds against ``full``."""
    return [keys[0] for p, keys in held_sets(full.structure, None, set(_free_paths(full.result_)))
            if p == phase]


def _reduce(full, data, phase: int, members: list[BlockKey]):
    """The reduced child: every block ``hold=None`` would hold in ``phase`` and
    ``members`` does not name set to 0 and held, everything else ``full``
    freed refitted from ``full``'s optimum in one stage."""
    blocks = distortion_blocks(full.structure.phases[phase])
    zero = [k for k in _candidates(full, phase) if k not in members]
    paths = {_AMP.format(phase, i) for k in zero for i in blocks[k]}
    child = full._trial(record=False)
    child._pin(sorted(paths))
    child.set_values(dict.fromkeys(sorted(paths), 0.0))
    _fit_one_stage(child, data, [p for p in _free_paths(full.result_) if p not in paths],
                   mode=full.result_.mode, limits=full._limits, name="reduced")
    return child


def _a_tau_changes(before, after, phases) -> list[DistortionAmplitudeChange]:
    """Every block's A_τ in two fits of one model, for the phases the call touched."""
    def table(result):
        return {(t.phase, (t.irrep, tuple(t.k), t.isotropy_group)): t.a_tau
                for t in (result.distortion_totals or [])}
    b, a = table(before), table(after)
    return [DistortionAmplitudeChange(phase=p, block=k, a_tau_before=v, a_tau_after=a[(p, k)])
            for (p, k), v in b.items() if p in phases and (p, k) in a]


def _retest_plan(rows, candidates, order) -> list[tuple[int, BlockKey, list[BlockKey], bool]]:
    """Which blocks the default reduced-child retest takes, and with which members.

    ``rows`` are a call's final-pass rows; ``candidates`` maps a phase to the
    blocks ``hold=None`` holds there, and ``order`` a phase to its blocks in
    record order.  A **single**-block row with ΔBIC ≤ 0 and Λ p ≥
    :data:`DISTORTION_REDUCED_RETEST_P` is taken; its members are the blocks
    of its phase whose own single-block row reads ΔBIC above
    :data:`~rietx.strategy.magnetic.SOLVE_TIE_DELTA_BIC`, the candidates with
    no row of their own (nothing measured them, so the child keeps them), and
    the block itself, in record order.  Returns ``(phase, block, members,
    same_as_stated)``, the last ``True`` where the members are every
    candidate, so the reduced child is the stated one.  Pure: no fit.
    """
    from ..strategy.magnetic import SOLVE_TIE_DELTA_BIC

    single = {(r.phase, tuple(r.held[0])): r for r in rows if len(r.held) == 1}
    out = []
    for (phase, block), row in single.items():
        if row.delta_bic is None or not (
                row.delta_bic <= 0.0 and row.lambda_p >= DISTORTION_REDUCED_RETEST_P):
            continue
        keep = {k for (p, k), r in single.items()
                if p == phase and r.delta_bic is not None
                and r.delta_bic > SOLVE_TIE_DELTA_BIC}
        keep |= {k for k in candidates[phase] if (phase, k) not in single}
        keep.add(block)
        members = [k for k in order[phase] if k in keep]
        out.append((phase, block, members, all(k in keep for k in candidates[phase])))
    return out


def _retest(full, data, rows, bar, probe) -> list[DistortionReducedRetest]:
    """The default reduced-child retests on the final pass's rows, made from ``full``."""
    phases = {r.phase for r in rows}
    candidates = {p: _candidates(full, p) for p in phases}
    order = {p: list(distortion_blocks(full.structure.phases[p])) for p in phases}
    out = []
    for phase, block, members, same in _retest_plan(rows, candidates, order):
        tests = None if same else distortion_block_tests(
            full, data, hold=[block], detectability_bar=bar, detectability_probe=probe,
            reduced_to=members)
        out.append(DistortionReducedRetest(phase=phase, block=block, members=members,
                                           same_as_stated=same, tests=tests))
    return out


def distortion_block_tests(refinement, data, *, hold=None,
                           detectability_bar: float | None = None,
                           detectability_probe: float | None = None,
                           reduced_to=None,
                           reduced_retest: bool = True) -> DistortionBlockTests:
    """Refit with blocks held at 0 and compare, for any blocks or sets the caller names.

    ``refinement`` has been fitted on ``data`` with the blocks' amplitudes
    free.  Each held set gets one restricted refit: its amplitudes set to 0,
    everything else the full fit freed free again, from the full optimum, one
    stage, on the peak windows and restraint weight that fit ended on, so both
    χ² are measured alike.  The row reads it against the full fit through
    :func:`~rietx.report.compare_freed` (:func:`block_comparison` for the
    numbers), and carries both fits' statuses and last shifts,
    ``chi2_ordered``, and the held set's collinearity with the rest of the fit
    the row stands against (:func:`block_collinearity` on that fit's own
    covariance).  With ``detectability_bar`` the row also carries A_det at that
    bar (:func:`detectability_amplitude`; λ_j at the restricted optimum, p_j
    from the symmetry of that structure, :meth:`AmplitudeAction.even
    <rietx.crystallography.representation.distortion.AmplitudeAction.even>`),
    and ``None`` computes none: the bar has no default.  ``detectability_probe``
    (Å) is the amplitude each mode's one predict is made at; it is the
    caller's, **required with a bar** and **positive** (``ValueError``
    otherwise, naming the argument), because
    λ_j ∝ A^p_j holds to leading order only and no one value has been shown to
    hold the error under a stated bar for every block.  ``hold=None`` holds
    every block that is not parent-invariant **and that the fit freed
    throughout**; a named block the fit did not free raises.  Every block of a
    phase the call touched that gets no row is listed in ``untested`` with the
    reason, and so is each lattice strain of a phase whose cell is stated
    through its parent.

    **Restart.**  If any restricted χ² lies below the full χ² by more than the
    solver's own stopping tolerance (a relative ``ftol``,
    :data:`rietx.optimize.lm.FTOL`, the scale two converged fits of one model
    agree to; on a block whose true amplitude is zero the restricted fit lands
    within it, often just below), the full fit had not reached its optimum.  The full model is refitted from the lowest such
    restricted optimum with its held blocks re-seeded (``DISTORTION_SEED``
    along a generic direction of each block, the statement's rule), and every
    held set is tested again against it.  The full χ² falls by more than that
    tolerance at each restart, so the loop ends (it has no cap); a restart that
    does not lower it is recorded and ends the loop, the rows then standing
    against the fit they were measured on.  Each restart keeps the rows of the
    pass that triggered it (``tests_before``), every block's A_τ before and
    after, and the χ² it removed in ΔBIC units.  **Misuse: reading a
    pre-restart row as evidence about a block.**  It stands against a fit the
    restart proved short of its optimum (a truth-zero block can read far above
    any bar there and below zero after); it is kept so a reader can see what
    moved, and only ``tests`` stands against the final fit.

    **The reduced child.**  ``reduced_to`` names the blocks of one phase a
    child keeps: every other block of that phase that ``hold=None`` would hold
    is set to 0 and held, the child is refitted in one stage from this fit's
    optimum with everything else this fit freed, and the call then runs as
    usual on that child (``reduced_child`` on the record; a named block the
    child does not free raises).  By default (``reduced_retest=True``), once
    the restarts end, every **single** block whose final row reads ΔBIC ≤ 0
    and Λ p ≥ :data:`DISTORTION_REDUCED_RETEST_P` is tested again in the
    child reduced to the blocks whose own final row reads ΔBIC above
    :data:`~rietx.strategy.magnetic.SOLVE_TIE_DELTA_BIC`, the blocks the call
    did not test, and itself: the same call with ``hold=[block]`` and
    ``reduced_to=`` those members, made from the final full fit (after a
    restart that lowered χ², the restarted refinement, which the caller holds
    only as ``restarted_result``: a by-hand call from the caller's own
    refinement reduces from the pre-restart optimum and differs), its whole
    result stored in ``reduced_retests``.  Where the members are every block
    ``hold=None`` would hold, the reduced child is the stated one, which is
    recorded and nothing runs.  This is the inclusion step of a mode
    determination (Kerman et al. 2012 § 3.5): other blocks can carry a real
    block's intensity, so a block can read flat in the full child and not in
    a smaller one.  It adds rows and changes none; it costs two refits per
    triggered block (a reduced child and its restricted refit, plus any
    restart), each about as long as a restricted refit, so on a low-symmetry
    child with many blocks it can multiply the call's time several fold; a
    caller who will not pay that passes ``reduced_retest=False``.  A ``reduced_to=`` call runs no retest of its
    own.  **Misuse: thresholding the final rows** ("ΔBIC ≤ 0 and p ≥ 0.05")
    to pick blocks to drop.  That is what selects the retests, and a planted
    block can sit there; a reduced row is a number too, not a ruling, and a
    block whose truth is zero can read high in a reduced child.
    """
    from ..optimize.lm import FTOL
    from ..optimize.statistics import _chi2_absolute

    if refinement.result_ is None:
        raise RuntimeError("run a fit with the blocks free before comparing them")
    if detectability_bar is not None and detectability_probe is None:
        raise ValueError("detectability_bar needs detectability_probe, the amplitude (Å) of "
                         "the one predict per mode A_det is read from; it has no default")
    if detectability_probe is not None and not (
            math.isfinite(detectability_probe) and detectability_probe > 0.0):
        raise ValueError(f"detectability_probe must be a positive amplitude in Å, got "
                         f"{detectability_probe!r}: a probe of 0 gives every λ_j = 0 "
                         "(read as 'no mode moves the pattern') and a negative one a negative A_det")
    reduced_child = None
    full = refinement
    if reduced_to is not None:
        if _is_key(reduced_to):
            reduced_to = [reduced_to]
        if len(reduced_to) == 0:
            raise ValueError("reduced_to=[] names no phase; name the blocks the reduced child "
                             "keeps, at least the one to test")
        [(phase, members)] = held_sets(refinement.structure, [list(reduced_to)])
        full = _reduce(refinement, data, phase, members)
        reduced_child = full.result_
        reduced_to = members
    sets = held_sets(full.structure, hold, set(_free_paths(full.result_)))
    restarts: list[DistortionRestart] = []
    restarted = None
    while True:
        rows, refits = [], []
        covariance = _free_covariance(full)
        for phase, keys in sets:
            row, restricted = _test_one(full, data, phase, keys, detectability_bar,
                                        detectability_probe, covariance)
            rows.append(row)
            refits.append((restricted, phase, keys))
        below = [(r, f) for r, f in zip(rows, refits)
                 if r.chi2_restricted < r.chi2_full * (1.0 - FTOL)]
        if not below:
            break
        row, (restricted, phase, keys) = min(below, key=lambda x: x[0].chi2_restricted)
        new = _restart(full, restricted, data, phase, keys)
        st = new.result_.statistics
        after = _chi2_absolute(st)
        f = 1.0 if st.esd_inflation is None else float(st.esd_inflation)
        lowered = after < row.chi2_full * (1.0 - FTOL)
        restarts.append(DistortionRestart(
            held=row.held, chi2_full_before=row.chi2_full,
            chi2_restricted=row.chi2_restricted, chi2_full_after=after, lowered=lowered,
            tests_before=rows,
            a_tau=_a_tau_changes(full.result_, new.result_, {p for p, _ in sets}),
            jump=(row.chi2_full - after) / (st.chi2 * f * f),
            status_after=new.result_.status,
            max_shift_over_esd_after=st.max_shift_over_esd))
        if not lowered:
            break
        full = new
        restarted = new.result_
    retests = (_retest(full, data, rows, detectability_bar, detectability_probe)
               if reduced_retest and reduced_to is None else [])
    return DistortionBlockTests(tests=rows, restarts=restarts,
                                detectability_bar=detectability_bar,
                                detectability_probe=detectability_probe,
                                restarted_result=restarted,
                                untested=_untested(full.structure, hold, sets),
                                reduced_retests=retests,
                                reduced_to=reduced_to, reduced_child=reduced_child)
