"""Quantitative phase analysis (QPA) from refined Rietveld scales.

Weight fractions follow the scale-factor relation of Hill & Howard (1987),
J. Appl. Cryst. 20, 467 (see also Bish & Howard 1988, J. Appl. Cryst. 21, 86):
for phase ``p`` with refined scale ``S_p``,

    W_p = S_p·(Z·M·V)_p / Σ_q S_q·(Z·M·V)_q

with Z the formula units per cell, M the formula mass, V the cell volume.  All
three are derived from the refined model — the point of this package is to
remove the GUI-era ritual of typing Z·M·V by hand.  Occupancies enter the mass
(a partly-occupied site weighs less), so the cell mass Z·M is computed from the
*refined* occupancies, not a formula string.

The load-bearing, unambiguous quantity is the **cell mass** Z·M =
Σ_atoms occ·multiplicity·atomic_weight; the Z/M split is a display convenience
recovered by reducing the cell composition to integer formula units, and QPA
never depends on it (weight fractions use Z·M·V directly).

**Mole fractions** (WP-1340) come from the same scales.  W_p ∝ S_p·(Z·M)_p·V_p,
so W_p/(Z·M)_p ∝ S_p·V_p: the number of unit cells needs no mass at all, and
``mole_fraction`` is that, renormalised.  A mole fraction *per formula unit*
multiplies by Z, and Z is exactly the split above that is a convenience: under
a solid solution or a partial occupancy it falls back to 1, the whole cell, so
dividing W by the reported molar mass mixes a per-cell basis into a
per-formula-unit column, and the column still sums to 1.  So
``mole_fraction_formula_unit`` is reported only when every measured phase's Z
is established, from its composition or declared by the caller
(``Phase.formula_units``), and is otherwise withheld for every phase, the
comparison being between phases.

A phase holding extracted intensities (``Phase.intensities ==
"extracted"``) has no atoms to sum, so its Z·M is the calibrated cell mass its
table carries (PONKCS: Scarlett & Madsen 2006, Powder Diffr. 21, 278, eq. 9),
with V from its refined cell; without one it leaves the sum, as a Pawley phase
does.  :func:`calibrated_cell_mass` is eq. 9.

Scope: these are fractions of the **modelled crystalline** content.  An
unmodelled amorphous fraction or a missing phase still makes them sum to 1.
Internal-standard / amorphous quantification is fenced to v2 — that is
O'Connor & Raven (1988), Powder Diffr. 3, 2, whose calibration constant
is what ``K`` means in this field, which is why nothing here spells a
Z·M·V with that letter.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import gemmi
import numpy as np

from .. import _atom_paths
from ..crystallography.attenuation import (
    linear_attenuation,
    packed_mu_r,
    packed_mu_t,
)
from ..crystallography.lattice import cell_volume
from ..crystallography.neutron import linear_attenuation_neutron
from ..crystallography.species import _parse_species, element_symbol
from ..crystallography.symmetry import (
    as_group,
    expand_positions,
    resolve_group,
)
from ..crystallography.twins import applied_twin_merges
from ..model.geometry import VARIANCE_CANCELLATION_FLOOR
from ..schemas.common import Diagnostic
from ..schemas.results import (
    MicroabsorptionCorrection,
    PhaseQuantity,
    QuantitativePhaseAnalysis,
)
from ..schemas.structure import Structure, is_scaffold_phase
from . import lapack


def atomic_weight(species: str) -> float:
    """Atomic weight (g/mol) for a scattering species, via gemmi.

    An element takes gemmi's IUPAC standard atomic weight.
    :func:`element_symbol` has already rejected any symbol gemmi maps to its
    placeholder element "X" (atomic number 0, weight 1.0), so a wrong-mass
    phase can never silently poison the QPA ratio.

    A **nuclide** is not the natural-abundance mixture, so it takes its own
    mass: deuterium (``"D"``, ``"2H"``) gemmi's 2.0141, and every other
    nuclide its mass number A.  gemmi carries no other nuclide mass.  A differs
    from the nuclide's atomic mass by its mass excess: against the NIST masses
    (``periodictable`` 2.1.0), over the 275 mass-numbered nuclides of the
    Sears table the error is at most 0.78 % (¹H), 0.53 % (³H) and 0.26 %
    (⁶Li) above A = 4, and at most 0.098 u (¹¹⁸Sn).  The natural-abundance
    weight would be wrong by far more on exactly the nuclides a neutron
    structure is written with: 1.008 for ²H, 6.94 for ⁷Li.
    """
    element, mass_number = _parse_species(species)
    if mass_number is None:
        return float(gemmi.Element(element).weight)
    if element == "H" and mass_number == 2:
        return float(gemmi.Element("D").weight)
    return float(mass_number)


@dataclass(frozen=True)
class ZMV:
    """Cell-mass / volume factors for one phase.

    ``cell_mass`` (= Z·M) and ``cell_volume`` are unambiguous; ``z`` and
    ``molar_mass`` are the best-effort integer-formula-unit split (``z`` = 1,
    ``molar_mass`` = ``cell_mass`` when the composition does not reduce to
    integers, e.g. under refined partial occupancy).  ``z_resolved`` says
    whether that ``z`` is a formula unit (WP-1340): ``False`` when the counts
    do not reduce (``z`` = 1 is then the whole cell) **or** when any site is
    mixed or partly occupied (``partial_sites``).  The second case catches a
    solid solution whose counts happen to be whole numbers: La0.5Sr0.5FeO3 in
    a Z = 4 cell counts La 2, Sr 2, Fe 4, O 12, whose GCD 2 is no ABO3 unit.
    """

    cell_mass: float      # Z·M, g/mol per unit cell (occupancy-weighted)
    cell_volume: float    # V, Å³
    zmv: float            # cell_mass · V
    z: int                # formula units per cell (>= 1)
    molar_mass: float     # M = cell_mass / z, g/mol per formula unit
    # occupancy-weighted atom counts per cell, keyed by element symbol — the
    # composition an element's question reads (the formula units, and the
    # X-ray attenuation: crystallography.attenuation.linear_attenuation)
    element_counts: dict[str, float] = field(default_factory=dict)
    # the same counts keyed by the species *as written* ("D", "7Li", "Fe3+"),
    # for a table that tells nuclides apart: the neutron attenuation reads
    # these, where ²H scatters incoherently 2.05 barn against ¹H's 80.26
    species_counts: dict[str, float] = field(default_factory=dict)
    # False: the counts did not reduce (``z`` = 1 is the fallback), or a site
    # is mixed or partly occupied, so ``z`` is no formula unit (WP-1340)
    z_resolved: bool = True
    # (species, occupancy) of each asymmetric-unit atom whose occupancy is
    # neither empty nor full (to the counts' tolerance): a mixed or partly
    # occupied site, which leaves the formula unit unresolved whatever the
    # per-cell totals do
    partial_sites: tuple[tuple[str, float], ...] = ()

    @property
    def density(self) -> float:
        """X-ray density rho = cell_mass / (N_A · V), g/cm³."""
        return self.cell_mass / (0.602214076 * self.cell_volume)


def unreduced_counts(element_counts: dict[str, float], *,
                     tol: float = 0.02) -> dict[str, float]:
    """The per-cell element counts that are not within ``tol`` of a positive
    integer — the ones that stop :func:`_formula_units` reducing the cell.

    Empty when the composition reduces.  A count off an integer is a mixed or
    partially occupied site (a solid solution, a vacancy), which the counts
    cannot tell apart; QPA's abstention names the elements and their counts
    rather than guessing which (WP-1340).
    """
    return {el: count for el, count in element_counts.items()
            if round(count) <= 0 or abs(count - round(count)) > tol}


def partial_occupancy_sites(atoms, *, tol: float = 0.02
                            ) -> tuple[tuple[str, float], ...]:
    """The ``(species, occ)`` of each atom on a mixed or partly occupied site.

    An occupancy within ``tol`` of 1 is a full site and one within ``tol`` of
    0 an empty one; anything else (a share of a mixed site, a vacancy, an
    overfull refined value) means the cell's contents are not whole formula
    units, even when the per-cell totals happen to be integers (WP-1340).
    """
    return tuple((species, float(occ)) for species, _x, _y, _z, occ in atoms
                 if abs(float(occ)) > tol and abs(float(occ) - 1.0) > tol)


def _formula_units(element_counts: dict[str, float], *, tol: float = 0.02) -> int:
    """Formula units per cell = GCD of the integer per-element cell counts.

    Returns 1 when any element count is not within ``tol`` of a positive
    integer (partial occupancy / solid solution), i.e. the composition does
    not reduce and the whole cell is treated as one formula unit
    (:func:`unreduced_counts` names those counts).
    """
    if unreduced_counts(element_counts, tol=tol):
        return 1
    integers = [round(count) for count in element_counts.values()]
    if not integers:
        return 1
    z = integers[0]
    for n in integers[1:]:
        z = math.gcd(z, n)
    return max(z, 1)


def phase_zmv(space_group, cell: tuple[float, float, float, float, float, float],
              atoms, multiplicities=None) -> ZMV:
    """Z·M·V factors for one phase.

    ``atoms`` is an iterable of ``(species, x, y, z, occ)`` for the
    asymmetric-unit atoms; each atom's cell contribution is
    ``occ · multiplicity``.

    ``multiplicities`` (one per atom, in order) supplies the site
    multiplicities directly — pass the counts frozen on the compiled model
    (``len(PhaseSites.ops[j][0])``) so QPA uses exactly the orbit the forward
    model used.  When omitted they are recomputed from the coordinates via
    :func:`crystallography.symmetry.expand_positions`; that path must only be
    fed coordinates that are genuinely on their site, because an atom refined
    to within the dedup tolerance of a special position would otherwise
    collapse its orbit and mis-weigh the cell.  A site whose own images sit
    within :data:`~rietx.crystallography.symmetry.TWIN_COORD_TOL` of a special position counts
    at the special position they collapse to, as ``Phase`` construction
    moves it there (issue #1007).
    """
    sg = as_group(space_group) if multiplicities is None else None
    atoms = list(atoms)
    applied: dict = {}
    if sg is not None:
        applied, _ = applied_twin_merges(
            sg, cell, [np.array([x, y, z], dtype=np.float64)
                       for _, x, y, z, _ in atoms],
            [float(occ) for *_, occ in atoms])
    volume = cell_volume(*cell)
    cell_mass = 0.0
    element_counts: dict[str, float] = {}
    species_counts: dict[str, float] = {}
    for idx, (species, x, y, z, occ) in enumerate(atoms):
        if multiplicities is not None:
            multiplicity = int(multiplicities[idx])
        else:
            # a site whose own images coincide counts once, on the special
            # position its orbit collapses to — what a ``Phase`` holding
            # these coordinates would be moved to at construction (#1007)
            merge = applied.get(idx)
            multiplicity = (merge.after if merge is not None
                            else len(expand_positions(
                                sg, np.array([x, y, z], dtype=np.float64))))
        count = float(occ) * multiplicity
        cell_mass += count * atomic_weight(species)
        sym = element_symbol(species)
        element_counts[sym] = element_counts.get(sym, 0.0) + count
        species_counts[species] = species_counts.get(species, 0.0) + count
    z_units = _formula_units(element_counts)
    molar_mass = cell_mass / z_units if z_units else cell_mass
    partial = partial_occupancy_sites(atoms)
    return ZMV(cell_mass=cell_mass, cell_volume=volume, zmv=cell_mass * volume,
               z=z_units, molar_mass=molar_mass, element_counts=element_counts,
               species_counts=species_counts,
               z_resolved=bool(element_counts)
               and not unreduced_counts(element_counts) and not partial,
               partial_sites=partial)


def calibrated_cell_mass(weight_ratio: float, scale_standard: float,
                         zmv_standard: float, scale_unknown: float,
                         volume_unknown: float) -> float:
    """The calibrated cell mass of an hkl phase: Scarlett & Madsen (2006),
    Powder Diffr. 21, 278, eq. 9,

        (ZM)_α = (W_α/W_s) · (S_s/S_α) · (ZMV)_s / V_α,

    for a mixture holding the unknown α and a standard s of known structure at
    weighed fractions W_α and W_s (``weight_ratio`` = W_α/W_s).  It is Hill &
    Howard's W_α/W_s = S_α(ZMV)_α / S_s(ZMV)_s (eq. 5) solved for (ZM)_α with
    V_α taken from the unknown's refined cell, so it carries over to a
    specimen whose cell differs.  The value has no physical meaning: it is on
    the scale of the intensity table the fit held (p. 280).
    """
    if not (weight_ratio > 0.0 and scale_unknown > 0.0 and volume_unknown > 0.0):
        raise ValueError(
            "a cell-mass calibration needs a positive weight ratio, unknown "
            f"scale and cell volume; got W_a/W_s = {weight_ratio}, S_a = "
            f"{scale_unknown}, V_a = {volume_unknown}")
    return (weight_ratio * scale_standard * zmv_standard
            / (scale_unknown * volume_unknown))


def weight_fractions(zmv, scales, scale_cov=None, *, with_covariance=False):
    """Weight fractions and their esds from refined scales.

    ``zmv`` is the per-phase Z·M·V, ``scales`` the refined phase scales; W_p =
    S_p·ZMV_p / Σ_q S_q·ZMV_q.  Hill & Howard (1987) give the product no
    letter of its own, and ``K`` in quantitative phase analysis is O'Connor &
    Raven's calibration constant, whose method this module fences to v2 (see
    the module docstring) — so the argument is spelled out.  When
    ``scale_cov`` (the physical covariance of the scales, in phase order) is
    given, propagate it through the ratio:

        ∂W_p/∂S_j = (ZMV_p·δ_pj − W_p·ZMV_j) / D,   D = Σ_q S_q·ZMV_q
        Cov(W) = J · Cov(S) · Jᵀ

    Returns ``(W, sigma_corr, sigma_indep)`` where ``sigma_indep`` uses only
    the covariance diagonal — the naïve independent-scale propagation, returned
    so callers can show that the correlated path genuinely differs.  Both esds
    are ``None`` when ``scale_cov`` is ``None`` or carries no variance (no scale
    was freed) — an all-zero block is absence of information, not σ(W) = 0.

    **A fraction the model sets by definition has no esd either** (#1600): a
    lone phase is 100 % whatever its scale does, and phases whose scales are
    tied in a fixed ratio have the fractions it gives.  The scales
    have variance there and J·Cov(S)·Jᵀ cancels, to zero or to roundoff (σ up
    to 3e-11 over fifteen tied fits), which would read as a fraction known
    exactly.  The test is the one :mod:`~rietx.model.geometry` puts on a
    symmetry-fixed angle: a variance within
    :data:`~rietx.model.geometry.VARIANCE_CANCELLATION_FLOOR` of its own
    quadratic form's absolute terms, |J|·|Cov(S)|·|J|ᵀ, or an esd under the
    last digit of a fraction of one.  Both esds are then ``None`` where every
    fraction is so; where only some are, those read ``nan`` in both, and in
    their row and column of ``Cov(W)``.

    ``with_covariance=True`` appends a fourth element, the full correlated
    ``Cov(W)`` (``None`` exactly when the esds are), whose diagonal is
    ``sigma_corr²``; its rows sum to zero because W sums to one.  The first
    three elements are the same either way.
    """
    zmv = np.asarray(zmv, dtype=np.float64)
    scales = np.asarray(scales, dtype=np.float64)
    a = scales * zmv
    total = a.sum()
    if total <= 0.0:
        raise ValueError("phase scales give a non-positive scaled total "
                         f"(Σ S·ZMV = {total}); cannot form weight fractions")
    w = a / total
    none = (w, None, None, None) if with_covariance else (w, None, None)
    if scale_cov is None:
        return none
    cov = np.asarray(scale_cov, dtype=np.float64)
    if not np.any(cov):
        return none
    jac = (np.diag(zmv) - np.outer(w, zmv)) / total
    cov_w = jac @ cov @ jac.T
    terms = lapack.quadratic_forms(np.abs(jac), np.abs(cov))
    defined = np.diag(cov_w) <= np.maximum(VARIANCE_CANCELLATION_FLOOR * terms,
                                           np.finfo(np.float64).eps ** 2)
    if defined.all():
        return none
    sigma_corr = np.sqrt(np.maximum(np.diag(cov_w), 0.0))
    cov_w_indep = jac @ np.diag(np.diag(cov)) @ jac.T
    sigma_indep = np.sqrt(np.maximum(np.diag(cov_w_indep), 0.0))
    if defined.any():
        sigma_corr[defined] = sigma_indep[defined] = np.nan
        cov_w[defined, :] = cov_w[:, defined] = np.nan
    if with_covariance:
        return w, sigma_corr, sigma_indep, cov_w
    return w, sigma_corr, sigma_indep


def mole_fractions(per_cell, scales, scale_cov=None):
    """Mole fractions and their esds from refined scales (WP-1340).

    W_p ∝ S_p·(Z·M)_p·V_p (Hill & Howard 1987), so the moles of unit cells
    are n_p ∝ W_p/(Z·M)_p ∝ S_p·V_p and the moles of formula units are
    Z_p·S_p·V_p.  ``per_cell`` is V_p for the first and Z_p·V_p for the
    second; x_p = S_p·per_cell_p / Σ_q S_q·per_cell_q is the same ratio
    :func:`weight_fractions` takes with Z·M·V in that place, so its Jacobian
    and its ``(x, sigma_corr, sigma_indep)`` return carry over unchanged:
    J·Cov(S)·Jᵀ over the correlated scale block, and both esds ``None``
    where that block carries no variance or the fractions are set by
    definition.  The cell volume enters as a
    constant, as the cell mass and volume do for W.
    """
    return weight_fractions(per_cell, scales, scale_cov)


def calibration_shares(w_of: dict[int, float],
                       rel: dict[int, float | None]) -> dict[int, float]:
    """The esd each weight fraction takes from calibrated cell masses (PONKCS).

    Scarlett & Madsen (2006), Powder Diffr. 21, 278: a calibrated phase α
    enters Hill & Howard's W_p = S_p·ZMV_p / Σ_q S_q·ZMV_q through
    ZMV_α = c_α·V_α, with c_α the cell mass of eq. 9.  Differentiating,

        ∂W_p/∂c_α = (W_α / c_α)·(δ_pα − W_p),

    so a constant's relative esd r_α = σ(c_α)/c_α moves the phase's own
    fraction by W_α(1 − W_α)·r_α and every other measured phase's by
    W_α·W_p·r_α: the sum in the denominator carries it to all of them.
    Constants from separate calibration fits are independent, so their shares
    add in quadrature.  Two phases calibrated in one fit, or against one
    standard's scale, share that fit's esds, so their constants correlate
    and the quadrature sum is then an approximation.  This is the part of σ(W) that ``weight_fraction_stderr``
    leaves out: that esd is conditional on the constant, which is an input
    every mixture measured with it shares.

    ``w_of`` maps each measured phase's index to its fraction; ``rel`` maps
    each measured calibrated phase's index to r_α, ``None`` where its
    calibration recorded no esd.  Returns a share for every measured phase,
    or an empty dict when no calibrated phase is measured, or when one has no
    esd, since a share that left a constant out would read as the whole of it.
    """
    if not rel or any(r is None for r in rel.values()):
        return {}
    return {p: math.sqrt(sum((w_of[a] * ((p == a) - wp) * r) ** 2
                             for a, r in rel.items()))
            for p, wp in w_of.items()}


def brindley_tau(x: float) -> float:
    """Brindley particle-absorption factor for a spherical particle.

    Brindley (1945), Phil. Mag. 36, 347: a particle of phase ``p`` embedded in
    a powder of mean linear attenuation mu_bar diffracts with its intensity
    scaled by tau_p = (1/V) integral exp(-(mu_p - mu_bar) * path) dV.  Here the
    integral is evaluated in the parallel-path approximation (incident and
    diffracted beams traverse the same chord), which for a sphere of radius R
    has the closed form

        tau(x) = 3 [2 - e^(-u) (u^2 + 2u + 2)] / u^3,   u = 2x,
        x = (mu_p - mu_bar) * R   (dimensionless, signed)

    with the Taylor series 1 - 3u/4 + 3u^2/10 - u^3/12 + u^4/56 used near
    u = 0 where the closed form cancels catastrophically.  Brindley's own
    tabulation averages over reflection geometry instead; inside the validity
    domain |x| <= 0.1 the two agree to <1 % — the tests pin this against two
    independently published representations of his table (the quadratic
    1 - 1.450 x + 1.426 x^2 used by FullProf, Rodriguez-Carvajal's QPA notes,
    and the exponential fit used by MAUD, Lutterotti's QPA course notes),
    which themselves scatter by ~1 %.  Unlike either fit this form is exact
    at tau(0) = 1 (zero contrast, no correction) and stays positive and
    monotone when a user pushes past the fence, instead of going polynomial-
    wild.  tau > 1 for a phase less absorbing than the matrix (x < 0).
    """
    u = 2.0 * x
    if abs(u) < 0.05:
        return 1.0 + u * (-0.75 + u * (0.3 + u * (-1.0 / 12.0 + u / 56.0)))
    return 3.0 * (2.0 - math.exp(-u) * (u * u + 2.0 * u + 2.0)) / u ** 3


def brindley_correction(w_measured, densities, mus, radii_um, *,
                        tol: float = 1e-12, max_iter: int = 100):
    """Brindley-corrected weight fractions for spherical particles.

    The measured (Hill-Howard) fraction of phase ``p`` overweights it by its
    particle-absorption factor tau_p, so the true fractions are the fixed
    point of

        W'_p = (W_p / tau_p) / sum_q (W_q / tau_q),
        tau_p = brindley_tau((mu_p - mu_bar) * R_p),
        mu_bar = sum_q v_q * mu_q,   v_q = (W'_q / rho_q) / sum (W'_q / rho_q)

    iterated from tau = 1 (Brindley 1945; iteration scheme as in the FullProf
    QPA formulation, Rodriguez-Carvajal).  mu_bar is the volume-weighted mean
    over the *solid* crystalline mixture — powder porosity, which dilutes the
    matrix attenuation, is not modelled; with porosity the true correction is
    slightly larger, so the solid-average choice is the conservative one.

    ``mus`` in 1/cm, ``radii_um`` in micrometres.  Returns
    ``(w_corrected, taus, mu_bar)``.
    """
    w0 = np.asarray(w_measured, dtype=np.float64)
    rho = np.asarray(densities, dtype=np.float64)
    mu = np.asarray(mus, dtype=np.float64)
    r_cm = np.asarray(radii_um, dtype=np.float64) * 1e-4
    w = w0.copy()
    mu_bar = 0.0
    for _ in range(max_iter):
        v = (w / rho) / np.sum(w / rho)
        mu_bar = float(np.dot(v, mu))
        taus = np.array([brindley_tau(x) for x in (mu - mu_bar) * r_cm])
        w_new = (w0 / taus) / np.sum(w0 / taus)
        if np.max(np.abs(w_new - w)) < tol:
            w = w_new
            break
        w = w_new
    return w, taus, mu_bar


#: Applicability fence for the Brindley correction, in µ·R (R = particle
#: radius).  Brindley (1945) derives the treatment for his fine/medium powder
#: regimes, bounded by µ·D ≤ 0.1 with D = 2R the particle *diameter* (the
#: classification restated in Rodríguez-Carvajal's FullProf QPA notes), i.e.
#: µ·R ≤ 0.05.  Past it a particle no longer diffracts from its bulk and τ is
#: applied outside its derivation.
BRINDLEY_MU_R_FENCE = 0.05


def microabsorption_diagnostics(qpa: QuantitativePhaseAnalysis,
                                structure: Structure | None = None,
                                ) -> list[Diagnostic]:
    """Structured diagnostics for the Brindley correction's applicability.

    Two things are worth saying loudly (Taylor & Matulis 1991, J. Appl.
    Cryst. 24, 14, on how routinely this correction is over-trusted): a phase
    whose µ·R exceeds :data:`BRINDLEY_MU_R_FENCE` is outside the fine/medium
    powder regime the correction is derived for — beyond it the "corrected"
    fractions can be *worse* than the uncorrected ones while looking more
    authoritative — and a correction the user asked for (radii supplied) that
    could not run must not stay quiet.

    ``structure`` is the model the QPA was computed from.  A skipped
    correction leaves every row's radius empty (:class:`PhaseQuantity` fills
    its microabsorption fields only when the correction ran), so the
    structure is what says, for a skip with a phase unmeasured, whether the
    radii were all supplied or which phases still lack one.  ``None`` makes
    neither claim.
    """
    out: list[Diagnostic] = []
    if qpa.microabsorption_skipped is not None:
        out.append(Diagnostic(
            level="warning", code="MICROABSORPTION_SKIPPED",
            where=[r.name for r in qpa.phases],
            message=qpa.microabsorption_skipped,
            suggestion=(
                unmeasured_advice(qpa) + _radius_advice(structure)
                if qpa.unmeasured_phases else
                "A phase's cell mass is calibrated and it carries no "
                "composition, so it has no attenuation coefficient: quote the "
                "fractions uncorrected, with that caveat."
                if any(r.cell_mass_calibration for r in qpa.phases) else
                _fallback_advice(structure)),
        ))
        return out
    offenders = [r for r in qpa.phases
                 if r.mu_r is not None and r.mu_r > BRINDLEY_MU_R_FENCE]
    if offenders:
        listing = ", ".join(f"{r.name} (µR = {r.mu_r:.3f})" for r in offenders)
        out.append(Diagnostic(
            level="warning", code="BRINDLEY_OUTSIDE_REGIME",
            where=[r.name for r in offenders],
            message=(f"µ·R exceeds Brindley's medium-powder limit of "
                     f"{BRINDLEY_MU_R_FENCE} (= µ·D of 0.1) for {listing}."),
            suggestion="Grind the sample finer, use a shorter wavelength, or "
                       "quote the uncorrected fractions with microabsorption "
                       "named as an unquantified systematic.",
        ))
    return out


def _radius_advice(structure: Structure | None) -> str:
    """The radius half of a skip's advice when a phase is unmeasured: "the
    radii were supplied" only when every phase carries one (#1103's review:
    one radius is enough to record the skip, so the sentence was said of a
    model with a phase still missing its radius)."""
    if structure is None:
        return ""
    bare = _phases_without_radius(structure)
    if bare:
        return f" Supply particle_radius_um on {', '.join(bare)} too."
    return " The radii were supplied."


def _fallback_advice(structure: Structure | None) -> str:
    """The advice for a skip in :func:`_apply_microabsorption`, keyed on the
    model rather than on the message (WP-2350).

    Its first test is the radii, so a phase without one is that skip, and the
    advice names the phase.  With every radius given, the skip is one of the
    other three: no wavelength (a time-of-flight bank), no attenuation table
    for the source, or no entry at this wavelength.  No act of the caller's
    supplies the coefficient in any of them, so the advice is to quote the
    fractions uncorrected.  ``None`` cannot tell the two apart, so it says
    both.
    """
    if structure is None:
        return ("Supply particle_radius_um on any phase without one. If every "
                "phase has one, quote the fractions uncorrected, with that "
                "caveat.")
    if _phases_without_radius(structure):
        return _radius_advice(structure).strip()
    return "Quote the fractions uncorrected, with that caveat."


def _phases_without_radius(structure: Structure) -> list[str]:
    return [p.name for p in structure.phases if p.particle_radius_um is None]


def unmeasured_causes(qpa: QuantitativePhaseAnalysis
                      ) -> tuple[list[str], list[str], list[str]]:
    """``qpa.unmeasured_phases`` split by cause: ``(no reflection in the
    fitted range, scale held by a stage, structure-free)`` (#1103, WP-2321).
    Every text saying why a phase has no fraction reads this, so none claims
    a cause the record does not hold."""
    free = [n for n in qpa.unmeasured_phases if n in qpa.structure_free_phases]
    held = [n for n in qpa.unmeasured_phases
            if n in qpa.unmeasured_held and n not in free]
    return ([n for n in qpa.unmeasured_phases if n not in held and n not in free],
            held, free)


def unmeasured_reason(qpa: QuantitativePhaseAnalysis, name: str) -> str:
    """Why phase ``name`` has no weight fraction, as one clause."""
    if any(q.name == name and q.cell_mass is None for q in qpa.phases):
        return "it states a cell and no atoms, so it has no Z·M·V"
    if name in qpa.structure_free_phases:
        return ("its intensities are fitted by Pawley or held extracted with no "
                "calibrated cell mass, so it has no Z·M·V")
    return ("its scale was held at the value handed in"
            if name in qpa.unmeasured_held
            else "no reflection in the fitted range")


def unmeasured_advice(qpa: QuantitativePhaseAnalysis) -> str:
    """What helps, per cause: only a phase with no line wants a wider range."""
    lineless, held, free = unmeasured_causes(qpa)
    parts = []
    if lineless:
        parts.append("Widen the fitted range to reach a reflection of "
                     f"{', '.join(lineless)}, or remove the phase.")
    if held:
        parts.append(f"{', '.join(held)} already has a reflection in range "
                     "but its scale was held; start where a reflection is in "
                     "range (or free the zero shift first) so the scale "
                     "refines, or remove the phase.")
    if free:
        parts.append(f"The other fractions are relative among the phases with a "
                     f"Z·M·V. For a fraction of {', '.join(free)}, fit it from a "
                     "structure, or hold its extracted intensities and calibrate "
                     "their cell mass on a mixture of known composition "
                     "(Refinement.extracted_phase, then "
                     "Refinement.calibrate_cell_mass; PONKCS).")
    return " ".join(parts)


def compute_qpa(structure: Structure, values: dict[str, float],
                scale_cov=None, multiplicities=None,
                wavelength: float | None = None, *,
                source_kind: str = "xray_cw",
                unmeasured=(), held=(), structure_free=(),
                support_sigma=None, conditional_on=None,
                ) -> QuantitativePhaseAnalysis | None:
    """Assemble the per-phase QPA rows from a decoded parameter dict.

    ``values`` is the physical value dict from ``ParameterTable.decode`` (refined
    cell, occupancies and scales); ``scale_cov`` is the physical covariance of
    the measured phases' scales in phase order (``None`` when no esds were
    estimated); it is kept on the record as ``scale_cov`` with its
    ``scale_cov_paths``, the shape :meth:`rietx.Refinement.qpa` takes.

    ``unmeasured`` are the indices of phases with no reflection in the fitted
    range, or whose scale a stage held (WP-1958); ``held`` is the subset held
    rather than lineless, recorded as ``unmeasured_held`` (#1103).  Each keeps its row, with ``weight_fraction`` ``None``
    rather than a number read off a scale the data never touched; the other
    fractions are normalised over the measured phases alone, and
    ``unmeasured_phases`` names the ones left out, so a reader knows the
    fractions are relative to the phases seen in range.  A lone phase seen
    is 100 % of them by definition and carries no esd, and the Brindley
    correction is skipped with its reason, since its mixture-average µ̄
    needs the unmeasured phase's fraction too.
    ``support_sigma`` (one number per phase) and ``conditional_on`` (one list of
    paths per phase) are what each fraction rests on (WP-2073), copied onto the
    rows by the caller that measured them (``refine._build_result``) and read
    nowhere here; ``None`` leaves each row's field unmeasured.
    ``multiplicities`` (one list per phase, one entry per atom) should be the
    site multiplicities frozen on the compiled model, so QPA counts the same
    orbits the forward model did rather than re-deriving them from refined
    coordinates that may have drifted near a special position.

    ``wavelength`` (Å, primary emission line) enables the Brindley
    microabsorption correction for phases carrying ``particle_radius_um``,
    with µ from the table ``source_kind`` (the pattern's ``Source.kind``)
    names in :data:`LINEAR_ATTENUATION_BY_SOURCE`.
    The correction needs *every* phase's radius (τ compares each phase to the
    mixture average µ̄, which a phase of unknown size would corrupt); partial
    input or an unavailable µ records ``microabsorption_skipped`` instead of
    guessing, and the uncorrected fractions are always reported either way.

    Returns ``None`` when there is no composition to report — a phase-free
    model (WP-1207) — and when the scales cannot form fractions at all (WP-1028
    §(f)).  This used to raise from inside ``_build_result``, which meant one
    pattern whose scale hit zero destroyed **all 157 refinements** of a
    ``refine_sequential`` run — a fit that produced a bad number took down
    fits that had produced good ones.  A refinement that converged badly is a
    result; QPA is one *field* of it, and a field that cannot be computed is
    absent, not fatal.  The caller turns the ``None`` into a
    ``QPA_UNAVAILABLE`` diagnostic naming the phases.  A **single-phase**
    model never reaches that path: its answer is 100 % by definition, so the
    scale — a brightness, not a composition — cannot make it unanswerable.
    """
    if not structure.phases:
        # Zero phases is neither case the test below tells apart (WP-1207).
        # Σ zmv·s is 0 there, so a phase-free model fell through `> 1` into the
        # *single-phase* branch — "one phase is 100 % whatever its scale did" —
        # and returned an empty table, which reads as "QPA was done, the
        # specimen holds no crystalline phase".  There is no composition to
        # report and none was measured, so the answer is the absence.
        return None
    zmvs, scales = [], []
    calibrated: dict[int, str] = {}
    # σ(c)/c of each calibrated constant, None where the calibration gave none
    calibration_rel: dict[int, float | None] = {}
    for ip, phase in enumerate(structure.phases):
        base = f"phases.{ip}"
        cell = tuple(values[f"{base}.cell.{n}"]
                     for n in ("a", "b", "c", "alpha", "beta", "gamma"))
        table = getattr(phase, "extracted_intensities", None)
        if table is not None and table.cell_mass is not None:
            # PONKCS: the calibrated (ZM)_α in place of the atoms' sum, V from
            # the refined cell (eq. 9).  No composition, so no Z, M or µ.
            volume = cell_volume(*cell)
            zmvs.append(ZMV(cell_mass=float(table.cell_mass),
                            cell_volume=volume,
                            zmv=float(table.cell_mass) * volume, z=1,
                            molar_mass=float(table.cell_mass)))
            calibrated[ip] = table.calibration or "calibrated cell mass"
            calibration_rel[ip] = (
                None if table.cell_mass_stderr is None
                else float(table.cell_mass_stderr) / float(table.cell_mass))
            scales.append(values[f"{base}.scale"])
            continue
        atoms = _atoms_at(ip, phase, values)
        mult = multiplicities[ip] if multiplicities is not None else None
        zmvs.append(phase_zmv(
            resolve_group(phase.space_group, phase.symmetry_operations),
            cell, atoms, multiplicities=mult))
        scales.append(values[f"{base}.scale"])

    # a phase fitted by Pawley (WP-2321) has no Z·M·V from a structure, so it
    # leaves the sum as an unmeasured phase does, under its own cause
    free = {int(ip) for ip in structure_free}
    skip = {int(ip) for ip in unmeasured} | free
    measured = [ip for ip in range(len(structure.phases)) if ip not in skip]
    w_of: dict[int, float] = {}
    sigma_of: dict[int, float] = {}
    # Cov(W) in phase order; stays None where every esd does (no scale esds,
    # a blind scale, or a fraction that is a definition, not a measurement)
    covariance: list[list[float | None]] | None = None
    definitional = False     # W = 1 by definition, not from the scales
    share_of: dict[int, float] = {}
    if not measured:
        pass   # no phase seen in range: every fraction is absent
    elif skip and len(measured) == 1:
        # the one phase seen is 100 % of the phases seen by definition, so
        # it carries no esd (a zero one would read as a measurement)
        w_of = {measured[0]: 1.0}
        definitional = True
    elif sum(zmvs[ip].zmv * scales[ip] for ip in measured) <= 0.0:
        if len(measured) > 1:
            return None
        # one phase is 100 % whatever its scale did; σ(W) is meaningless here
        # (the fraction is a definition, not a measurement), so it stays None
        w_of = {measured[0]: 1.0}
        definitional = True
    else:
        w, sigma_corr, _, cov_w = weight_fractions(
            [zmvs[ip].zmv for ip in measured], [scales[ip] for ip in measured],
            scale_cov, with_covariance=True)
        w_of = {ip: float(w[k]) for k, ip in enumerate(measured)}
        if sigma_corr is not None:
            # a fraction set by definition is left out (nan there, #1600)
            sigma_of = {ip: float(sigma_corr[k]) for k, ip in enumerate(measured)
                        if not math.isnan(sigma_corr[k])}
            # a phase with no fraction, or none with an esd, carries no number
            # in its row and column (None), never a zero that would read as a
            # fraction known exactly
            slot = {ip: k for k, ip in enumerate(measured) if ip in sigma_of}
            covariance = [
                [float(cov_w[slot[ip], slot[jp]])
                 if ip in slot and jp in slot else None
                 for jp in range(len(structure.phases))]
                for ip in range(len(structure.phases))]
        # no constant moves a fraction of 1 or 0, so it takes no share of one
        share_of = {ip: share for ip, share in calibration_shares(
                        w_of, {ip: calibration_rel[ip] for ip in measured
                               if ip in calibration_rel}).items() if share > 0.0}

    # Mole fractions (WP-1340): the same partition of the same scales, per
    # unit cell always, per formula unit only where every measured phase's Z
    # is established.  A declared Z (Phase.formula_units) is the caller's.
    z_of: dict[int, int] = {}
    z_source: dict[int, str] = {}
    for ip, phase in enumerate(structure.phases):
        if phase.formula_units is not None:
            z_of[ip], z_source[ip] = int(phase.formula_units), "declared"
        else:
            z_of[ip] = zmvs[ip].z
            z_source[ip] = ("composition" if zmvs[ip].z_resolved
                            else "unresolved")
    # A phase with no mass in its cell (every site empty) has W = 0 for any
    # scale, but its cell count S·V does not: its scale is blind there (the
    # zero column of refine._quantify_phases), so the count is unmeasured.
    # It leaves both sums, its own mole fractions are None, and its basis
    # withholds nothing.
    massive = {ip for ip in measured if zmvs[ip].cell_mass > 0.0}
    unresolved = [ip for ip in measured
                  if z_source[ip] == "unresolved" and ip in massive]
    withheld = unresolved if len(massive) > 1 else []
    # a calibrated phase (PONKCS) has no Z, and its scale rides a table on an
    # arbitrary scale, so S·V counts none of its cells: no mole fraction on
    # either basis for any phase, said in formula_unit_withheld (Rule 1: the
    # data cannot settle it, so the record reports and stops)
    # (a lone measured phase is 100 % of the phases seen on either basis, with
    # no cell count to compare, so a calibrated phase alone withholds nothing,
    # as a lone ordinary phase does)
    calibrated_measured = ([ip for ip in measured if ip in calibrated]
                           if len(measured) > 1 else [])
    x_cell: dict[int, float] = {}
    x_cell_sigma: dict[int, float] = {}
    x_fu: dict[int, float] = {}
    x_fu_sigma: dict[int, float] = {}
    if definitional:
        # the 1.0 of the branches above holds on either basis
        x_cell = dict.fromkeys(w_of, 1.0)
        x_fu = dict.fromkeys(w_of, 1.0)
    elif w_of and not calibrated_measured:
        def partition(per_cell):
            s_m = [scales[ip] for ip in measured]
            if sum(s * c for s, c in zip(s_m, per_cell, strict=True)) <= 0.0:
                # a negative scale can leave Σ S·ZMV positive and this sum
                # not: the basis is absent, never a raise (WP-1028 §(f))
                return {}, {}
            x, sx, _ = mole_fractions(per_cell, s_m, scale_cov)
            return ({ip: float(x[k]) for k, ip in enumerate(measured)
                     if ip in massive},
                    {} if sx is None
                    else {ip: float(sx[k]) for k, ip in enumerate(measured)
                          if ip in massive and not math.isnan(sx[k])})
        x_cell, x_cell_sigma = partition(
            [zmvs[ip].cell_volume if ip in massive else 0.0 for ip in measured])
        if not withheld:
            x_fu, x_fu_sigma = partition(
                [z_of[ip] * zmvs[ip].cell_volume if ip in massive else 0.0
                 for ip in measured])
    # a cell-only phase's one atom is a placeholder, and weighs nothing real
    bare = {ip for ip, phase in enumerate(structure.phases)
            if ip not in calibrated and is_scaffold_phase(phase)}
    rows = [
        PhaseQuantity(
            name=phase.name,
            weight_fraction=w_of.get(ip),
            weight_fraction_stderr=sigma_of.get(ip),
            mole_fraction=x_cell.get(ip),
            mole_fraction_stderr=x_cell_sigma.get(ip),
            mole_fraction_formula_unit=x_fu.get(ip),
            mole_fraction_formula_unit_stderr=x_fu_sigma.get(ip),
            weight_fraction_calibration_stderr=share_of.get(ip),
            scale=float(scales[ip]),
            z=None if ip in calibrated or ip in bare else z_of[ip],
            z_source=None if ip in calibrated or ip in bare else z_source[ip],
            molar_mass=(None if ip in calibrated or ip in bare
                        else zmvs[ip].cell_mass / z_of[ip]),
            cell_mass=None if ip in bare else zmvs[ip].cell_mass,
            cell_volume=zmvs[ip].cell_volume,
            zmv=None if ip in bare else zmvs[ip].zmv,
            element_counts=(None if ip in bare
                            else dict(zmvs[ip].element_counts)),
            support_sigma=(None if support_sigma is None
                           else float(support_sigma[ip])),
            conditional_on=(None if conditional_on is None
                            else list(conditional_on[ip])),
            cell_mass_calibration=calibrated.get(ip),
        )
        for ip, phase in enumerate(structure.phases)
    ]
    qpa = QuantitativePhaseAnalysis(
        phases=rows,
        weight_fraction_covariance=covariance,
        unmeasured_phases=[structure.phases[ip].name for ip in sorted(skip)
                           if 0 <= ip < len(structure.phases)],
        unmeasured_held=[structure.phases[ip].name for ip in sorted(skip)
                         if ip in {int(h) for h in held}
                         and 0 <= ip < len(structure.phases)],
        structure_free_phases=[structure.phases[ip].name for ip in sorted(free)
                               if 0 <= ip < len(structure.phases)],
        formula_unit_withheld=(
            _calibrated_withheld_reason([structure.phases[ip].name
                                         for ip in calibrated_measured])
            if calibrated_measured else
            None if not withheld else _formula_unit_withheld_reason(
                [(structure.phases[ip].name, zmvs[ip]) for ip in withheld])))
    if scale_cov is not None:
        # the covariance the fractions were formed from travels with them, in
        # the shape Refinement.qpa takes, so a caller can hand it back
        # (WP-2073, the follow-up on #1477)
        cov = np.asarray(scale_cov, dtype=np.float64)
        if cov.shape == (len(measured), len(measured)):
            qpa.scale_cov = cov.tolist()
            qpa.scale_cov_paths = [f"phases.{ip}.scale" for ip in measured]
    if skip:
        # Brindley's τ compares each phase's µ with the mixture's volume-mean
        # µ̄, which needs every phase's fraction, the unmeasured one's too
        if any(p.particle_radius_um is not None for p in structure.phases):
            qpa.microabsorption_skipped = (
                "Brindley correction skipped: the mixture's mean attenuation "
                "needs every phase's fraction, and "
                + "; ".join(f"{n} has none ({unmeasured_reason(qpa, n)})"
                            for n in qpa.unmeasured_phases) + "."
                + (f" No particle_radius_um on phase(s) {', '.join(bare)} "
                   "either." if (bare := _phases_without_radius(structure))
                   else ""))
    elif calibrated and any(p.particle_radius_um is not None
                            for p in structure.phases):
        # a calibrated cell mass carries no composition, so the phase has no
        # attenuation coefficient for Brindley's τ to compare
        qpa.microabsorption_skipped = (
            "Brindley correction skipped: phase(s) "
            f"{', '.join(structure.phases[ip].name for ip in calibrated)} carry "
            "a calibrated cell mass and no composition, so their attenuation "
            "is unknown.")
    else:
        _apply_microabsorption(qpa, structure, zmvs, [w_of[ip] for ip in measured],
                               wavelength, source_kind)
    return qpa


def _calibrated_withheld_reason(names: list[str]) -> str:
    """Why no mole fraction is reported on either basis (WP-1340 beside PONKCS).

    A phase holding a calibrated cell mass has no Z and a scale on its table's
    arbitrary scale, so no count of its cells: the molar bases are withheld for
    every phase, since dropping it would make the others relative to a subset
    that the weight fractions do not share.
    """
    return (f"{', '.join(names)} holds a calibrated cell mass (PONKCS): it has "
            "no Z, and its scale rides a table on an arbitrary scale, so S·V "
            "counts none of its cells. No mole fraction is reported on either "
            "basis, for any phase")


def _formula_unit_withheld_reason(phases: list[tuple[str, ZMV]]) -> str:
    """Why ``mole_fraction_formula_unit`` is withheld, naming each phase.

    The text :attr:`QuantitativePhaseAnalysis.formula_unit_withheld` stores
    (WP-1340).
    """
    named = []
    for name, zmv in phases:
        odd = unreduced_counts(zmv.element_counts)
        if odd:
            counts = " and ".join(f"{el} {count:.4g}" for el, count in odd.items())
            named.append(
                f"{name}, whose occupancy-weighted counts per cell ({counts}) "
                "are not whole numbers (a mixed or partially occupied site), "
                "so its z = 1 and molar_mass are the whole cell's")
        else:
            sites = ", ".join(f"{sp} {occ:.4g}" for sp, occ in zmv.partial_sites)
            named.append(
                f"{name}, which has a mixed or partially occupied site "
                f"(occupancies {sites}), so its z = {zmv.z} is the greatest "
                "common divisor of its counts per cell, not a formula unit")
    return ("Mole fractions are given per unit cell only: the formula unit is "
            "not established for " + "; ".join(named)
            + ". A per-formula-unit column would mix two bases.")


def _phase_mu_xray(zmv: ZMV, wavelength: float) -> float:
    """X-ray µ (1/cm) of one phase: McMaster, read by element."""
    return linear_attenuation(zmv.element_counts, zmv.cell_volume, wavelength)


def _phase_mu_neutron(zmv: ZMV, wavelength: float) -> float:
    """Neutron µ (1/cm) of one phase: Sears (1992), read by nuclide."""
    return linear_attenuation_neutron(zmv.species_counts, zmv.cell_volume,
                                      wavelength)


#: The per-phase linear attenuation µ (1/cm) that answers for each
#: ``Source.kind`` — the **one** place radiation enters the specimen-absorption
#: estimates (WP-1132) and the Brindley microabsorption correction (#543).
#: Everything around it — the composition, the volume fractions from the
#: refined scales, the packing fraction, which length µ_bulk multiplies, and
#: Brindley's τ(µR) — is radiation-blind and shared.  Each entry also picks
#: which identity its table reads: X-ray µ is an electron-cloud property and
#: reads the composition by element, neutron µ is a nuclear one and reads it
#: by nuclide (²H and ¹H differ forty-fold in σ_inc).  A kind missing here has
#: no table, and every caller declines for it with a reason rather than borrow
#: another radiation's: X-ray and neutron µ are different quantities, not
#: coarse and fine versions of one.
#: A kind missing from this table also skips the Brindley correction in phase
#: quantification.
#: ``capabilities.RadiationCapability.absorption_estimable`` reads membership
#: here (``kind in`` this dict) for a constant-wavelength source, so the arm a
#: client reads cannot disagree with what the estimators do; the
#: time-of-flight arm estimates µR(λ) outside this table
#: (``model.forward_tof.compile_tof_model``) and the flag reads it there.
LINEAR_ATTENUATION_BY_SOURCE = {
    "xray_cw": _phase_mu_xray,
    "neutron_cw": _phase_mu_neutron,
}


def estimate_capillary_mu_r(structure: Structure, values: dict[str, float],
                            wavelength: float, radius_mm: float,
                            packing_fraction: float,
                            multiplicities=None, *,
                            source_kind: str = "xray_cw",
                            ) -> tuple[float | None, str | None]:
    """(µR estimate, reason it was skipped) for a packed capillary.

    Composition → per-phase linear attenuation → volume-fraction-weighted bulk
    µ → µR, reusing exactly the machinery WP-0305 built for Brindley.  µ per
    phase comes from the table ``source_kind`` names
    (:data:`LINEAR_ATTENUATION_BY_SOURCE`): McMaster for X-rays, Sears (1992)
    for constant-wavelength neutrons.  Volume
    fractions come from the refined phase scales via the Hill-Howard weight
    fractions and the X-ray densities; when the scales are not yet meaningful
    every phase contributes equally, which is stated in the reason string
    rather than hidden.

    **Never raises.**  The attenuation tables refuse a wavelength whose grid
    interval straddles an absorption edge, refuse outside 2-120 keV, and have
    gaps at seven elements — all of which are ordinary situations for a real
    specimen, not programming errors, so they come back as a reason string the
    caller can surface as a diagnostic.  The neutron table refuses a species it
    does not tabulate and a resonant absorber the same way.  Same contract as
    :func:`_apply_microabsorption`.
    """
    mus_vols, note = _specimen_mu_and_volumes(structure, values, wavelength,
                                              multiplicities, source_kind)
    if mus_vols is None:
        return None, note
    mus, vols = mus_vols
    try:
        mu_r = packed_mu_r(mus, vols, radius_mm, packing_fraction)
    except ValueError as exc:
        return None, str(exc)
    return float(mu_r), note


def estimate_flat_plate_mu_t(structure: Structure, values: dict[str, float],
                             wavelength: float, thickness_mm: float,
                             packing_fraction: float,
                             multiplicities=None, *,
                             source_kind: str = "xray_cw",
                             ) -> tuple[float | None, str | None]:
    """(µt estimate, reason it was skipped) for a packed flat specimen.

    The flat-plate twin of :func:`estimate_capillary_mu_r`, sharing everything
    but the length the bulk µ multiplies (WP-0508).  Same never-raises
    contract: an absorption edge inside a tabulation interval, an element
    outside the McMaster compilation or an energy outside 2-120 keV are all
    ordinary properties of a real specimen, so they come back as a reason
    string the caller surfaces as a diagnostic.  ``source_kind`` selects the
    table exactly as it does there.
    """
    mus_vols, note = _specimen_mu_and_volumes(structure, values, wavelength,
                                              multiplicities, source_kind)
    if mus_vols is None:
        return None, note
    mus, vols = mus_vols
    try:
        mu_t = packed_mu_t(mus, vols, thickness_mm, packing_fraction)
    except ValueError as exc:
        return None, str(exc)
    return float(mu_t), note


def _atoms_at(ip: int, phase, values: dict[str, float]) -> list[tuple]:
    """``(species, x, y, z, occ)`` of each atom of a phase, read from ``values``."""
    return [(atom.species, *(values[f"{base}.{name}"] for name in ("x", "y", "z", "occ")))
            for base, atom in zip(_atom_paths.bases(ip, phase.atoms), phase.atoms,
                                  strict=True)]


def _specimen_mu_and_volumes(structure: Structure, values: dict[str, float],
                             wavelength: float, multiplicities,
                             source_kind: str = "xray_cw",
                             ) -> tuple[tuple[list[float], list[float]] | None,
                                        str | None]:
    """((per-phase µ, volume fractions), note) or (None, reason it failed).

    Composition → per-phase linear attenuation → volume fractions from the
    refined scales via the Hill-Howard weight fractions and the X-ray densities.
    When the scales are not yet meaningful every phase contributes equally,
    which is stated in the note rather than hidden.  Shape-independent: what the
    two estimators above add is only which length µ_bulk multiplies.  The
    densities are mass densities and radiation-blind; only µ per phase reads
    ``source_kind``.
    """
    unknown = [p.name for p in structure.phases if is_scaffold_phase(p)]
    if unknown:
        return None, (f"attenuation unavailable — {', '.join(unknown)} "
                      f"state{'s' if len(unknown) == 1 else ''} a cell and no "
                      "atoms, so the specimen's composition is unknown")
    attenuation = LINEAR_ATTENUATION_BY_SOURCE.get(source_kind)
    if attenuation is None:
        return None, (f"attenuation unavailable — no attenuation table for a "
                      f"{source_kind!r} source")
    try:
        zmvs, scales = [], []
        for ip, phase in enumerate(structure.phases):
            base = f"phases.{ip}"
            cell = tuple(values[f"{base}.cell.{n}"]
                         for n in ("a", "b", "c", "alpha", "beta", "gamma"))
            atoms = _atoms_at(ip, phase, values)
            mult = multiplicities[ip] if multiplicities is not None else None
            zmvs.append(phase_zmv(
                resolve_group(phase.space_group, phase.symmetry_operations),
                cell, atoms, multiplicities=mult))
            scales.append(values[f"{base}.scale"])
        mus = [attenuation(z, wavelength) for z in zmvs]
    except (KeyError, ValueError) as exc:
        return None, f"attenuation unavailable — {exc}"

    if any(s > 0.0 for s in scales):
        w, _, _ = weight_fractions([z.zmv for z in zmvs], scales, None)
        return (mus, [wi / z.density for wi, z in zip(w, zmvs)]), None
    return (mus, [1.0] * len(zmvs)), \
        "phase scales are all zero; assumed equal volume fractions"


def _apply_microabsorption(qpa: QuantitativePhaseAnalysis, structure: Structure,
                           zmvs: list[ZMV], w, wavelength: float | None,
                           source_kind: str = "xray_cw") -> None:
    """Attach the Brindley correction to assembled QPA rows, in place.

    Fills the per-phase τ / µ / µR / corrected-fraction fields and the
    mixture-level :class:`MicroabsorptionCorrection`, or records the reason in
    ``microabsorption_skipped`` — silence is reserved for "nobody asked"
    (no phase has a radius).  µ comes from the table ``source_kind`` names
    (:data:`LINEAR_ATTENUATION_BY_SOURCE`), and a kind with none skips with
    that reason.  Until #543 this path read the X-ray table on every source,
    so on a neutron pattern a correction of well under 1 % rewrote the
    fractions by the X-ray µ, two to four orders of magnitude too large.
    """
    radii = [phase.particle_radius_um for phase in structure.phases]
    if all(r is None for r in radii):
        return
    missing = [structure.phases[ip].name for ip, r in enumerate(radii) if r is None]
    if missing:
        qpa.microabsorption_skipped = (
            "Brindley correction skipped: no particle_radius_um on phase(s) "
            f"{', '.join(missing)}.")
        return
    if wavelength is None:
        qpa.microabsorption_skipped = (
            "Brindley correction skipped: no wavelength available to evaluate "
            "attenuation coefficients.")
        return
    attenuation = LINEAR_ATTENUATION_BY_SOURCE.get(source_kind)
    if attenuation is None:
        qpa.microabsorption_skipped = (
            f"Brindley correction skipped: no attenuation table for a "
            f"{source_kind!r} source.")
        return
    try:
        mus = [attenuation(z, wavelength) for z in zmvs]
    except (KeyError, ValueError) as exc:
        qpa.microabsorption_skipped = (
            f"Brindley correction skipped: attenuation unavailable ({exc}).")
        return
    w_corr, taus, mu_bar = brindley_correction(
        w, [z.density for z in zmvs], mus, radii)
    for ip, row in enumerate(qpa.phases):
        row.weight_fraction_corrected = float(w_corr[ip])
        row.brindley_tau = float(taus[ip])
        row.mu_cm = float(mus[ip])
        row.mu_r = float(mus[ip] * radii[ip] * 1e-4)   # µm → cm
        row.particle_radius_um = float(radii[ip])
    qpa.microabsorption = MicroabsorptionCorrection(
        wavelength=float(wavelength), mu_mean_cm=float(mu_bar))
