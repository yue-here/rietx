"""What the fit says about a moment, and what the powder could not see.

Three statements, per magnetic site, and each of them is a thing a moment
model can get wrong in a way Rwp does not show:

1. **The magnitude, with its esd.**  |m| is the refined modulus DOF, so it is
   a column of the least-squares problem and its esd comes from the same
   covariance every other parameter's does — Bérar-Lelann inflation included
   (``Statistics.esd_inflation`` divides it back out).  The crystal-axis
   components beside it are *derived*: they carry no esd, because the direction
   they encode is either undeterminable (in which case an esd would be a number
   about nothing) or determined, in which case the angle DOF carries it.

2. **The direction the powder cannot determine.**  A cubic collinear structure
   measures |m| and nothing about its direction; a uniaxial one measures the
   angle to the unique axis and nothing about the azimuth (Shirane, 1959,
   *Acta Cryst.* **12**, 282).  Those directions come back **held**, with the
   DOF named, rather than as a small number with a small esd.

3. **Which approximation is in force.**  f(s) = ⟨j₀⟩ for a spin-only 3d ion,
   f(s) = ⟨j₀⟩ + (2/g − 1)⟨j₂⟩ for a rare earth — the difference FullProf's
   table names apart as ``MHO3`` and ``JHO3`` for the same ion.  A report that
   does not say which one it used cannot be checked.

And the fourth statement, which is a refusal rather than a number: a moment
whose modulus sits at its floor is **unsupported**, not small.  |F_m|² ∝ m², so
the column vanishes with the moment; a paramagnetic pattern drives the modulus
to nothing and every direction flat with it, and the honest report of that is
"the data does not support a moment here", not "0.02(1) μ_B".
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .. import _atom_paths
from ..schemas.common import Diagnostic
from ..schemas.pattern import is_tof_model
from ..schemas.structure import MOMENT_FLOOR_MU_B
from .schemas import (
    COSITED_SUPPORT_DELTA_CHI2,
    MAGNETIC_WIDTH_MIN_REFLECTIONS,
    MAGNETIC_WIDTH_PURITY,
    MAGNETIC_WIDTH_ROUNDOFF_F2,
    MAGNETIC_WIDTH_SIGMA,
    MAGNETIC_WIDTH_TAIL_FWHM,
    MIN_COEF_SIGNIFICANCE,
    MOMENT_PAIR_RHO_MIN,
    MOMENT_SUPPORT_SIGMA,
    VALIDITY_RADIUS_FWHM,
    MomentEvidence,
)


def analyse_moments(model, values, structure=None, *,
                    held: list[str] | None = None,
                    esd: dict[str, float] | None = None,
                    correlations: list | None = None,
                    flat_axes: dict[str, list[float]] | None = None,
                    turned: list[str] | None = None,
                    covariance: tuple | None = None,
                    nulls: dict | None = None,
                    conditional: dict | None = None,
                    held_reach: dict[str, list[str]] | None = None,
                    pair_phase: int | None = None,
                    ) -> list[MomentEvidence]:
    """One row per magnetic site of the compiled model, or an empty list.

    Empty is the honest state on three counts and none of them is "no moment
    was found": no compiled model was supplied, no phase declares one, or the
    pattern carries no magnetic term at all — an X-ray one, where it is
    identically zero and the moment was never observed.  The test is
    ``cp.magnetic``, the frozen block the compile attaches exactly when
    ``forward.magnetic_wanted`` says so, so this function needs no opinion
    about radiations of its own.

    **Nothing here reads the abscissa**: the
    modulus, its esd, the crystal-axis components, the approximation in force
    and the free and unmeasured directions are all functions of the moment
    DOFs, the cell and the operator list, and no field of a
    :class:`~rietx.report.schemas.MomentEvidence` names an angle or a flight
    time.  :func:`rietx.build_report` therefore calls this above its axis
    gate.

    ``correlations`` (Q5) is the fit's own worst-|ρ| list —
    ``RefinementResult.identifiability.top_correlations`` — the one place a
    completed fit's covariance survives past fit time (WP-1055/-1056; the raw
    Jacobian itself is never serialized).  Two rows whose ``dof0`` paths
    appear there with |ρ| >= :data:`~.schemas.MOMENT_PAIR_RHO_MIN` are a
    powder-degenerate pair (S2(a,b)-shaped: ``isotropy.determinable_amplitudes``
    would have called this the same rank deficiency, pre-fit, on the
    candidate's own amplitude Jacobian) — see :func:`_pair_degenerate_moments`.
    A row with no esd has no ρ there (WP-1990).  Its pairs are read from
    ``covariance`` instead (:func:`_with_unmeasured_pairs`), and two rows that
    both lack an esd pair at any ρ, when ``covariance`` determines their
    quadrature sum.  ``pair_phase`` keeps that reading to one phase's rows:
    ``solve_magnetic`` judges one phase, and a carried phase's moment is no
    evidence for its class.  ``None`` reads every phase.
    With neither argument (the default) each modulus is reported on its own,
    which is the honest state when nothing said otherwise — never "these are
    not paired".

    ``flat_axes`` and ``turned`` are the last stage's
    ``StageResult.moment_flat_axes`` and ``.moment_turned`` (issue #599): the
    sites whose azimuth was held as a flat *combination* of two angles, with
    the axis, and which of them the fit turned onto that axis's meridian
    first.  The note for such a site is a projection of that record, so it
    says the moment was turned only where the fit says it turned it.
    ``None`` reads as "no such site", the state of every result stored
    before the fields.

    ``covariance`` is the live covariance of the fit that produced the
    result, :attr:`~rietx.Refinement._answer_covariance`'s tuple (in a joint
    fit one pattern's columns of the joint solve, issue #2710), or
    ``None``; it is never serialized, so a result read back without its fit
    has none.  Two readings are made through it.  A pair whose moduli lie on
    a direction the solve discarded has no esd on either (WP-2219), and only
    that covariance can say whether their quadrature sum is determined
    (WP-2230, :func:`_estimable_pair_esd`).  The esd of a co-sited group's
    moment per position (:func:`cosited_moments`, issue #1692) is propagated
    through it; without it the group is still named on every row and the
    combination carries no esd.

    ``nulls`` is the fit's zero-moment refit of each co-sited position
    (:class:`PositionNull`, keyed by the group's ``dof0`` paths;
    :func:`~rietx.strategy.cosited_support.attach_position_support`), which
    a co-sited row's ``supported`` is read on (:func:`position_supported`).
    It is never serialized either: without it a co-sited row says not tested.
    """
    if model is None:
        return []
    # a held column's reach is held with it (WP-1342): a ``vars.X`` driving
    # an azimuth names no moment DOF itself (#1576 Q6's hold fix)
    held_set = set(held or ())
    for column in list(held_set):
        held_set.update((held_reach or {}).get(column, ()))
    out: list[MomentEvidence] = []
    for ip, cp in enumerate(model.phases):
        msites = getattr(cp, "magnetic", None)
        if msites is None:
            continue
        phase_name = (_phase_label(structure.phases[ip]) if structure is not None
                      else f"phases.{ip}")
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        for j in range(msites.n_asym):
            if not msites.carries[j]:
                continue
            out.append(_row(model, values, ip, j, cp, msites, phase_name,
                            cell, held_set, structure, esd or {},
                            flat_axes or {}, set(turned or ()),
                            conditional or {}))
    cosited = cosited_moments(model, values, esd or {}, covariance,
                              nulls=nulls)
    if cosited:
        out = _fold_cosited(out, cosited, conditional or {}, structure)
    pairs = _with_unmeasured_pairs(
        correlations or [],
        [r for r in out if pair_phase is None
         or r.path.startswith(f"phases.{pair_phase}.")], covariance)
    if pairs:
        out = _pair_degenerate_moments(
            out, pairs, {r.path: float(values[r.path]) for r in out},
            skip={p for c in cosited for p in c.paths}, covariance=covariance)
    return out


@dataclass(frozen=True)
class CositedMoment:
    """One mixed-occupancy position's measured moment (issue #1692).

    ``paths`` are the group's modulus DOFs (``…moment.dof0``) in atom order,
    ``magnitude`` |Σ occ_j·m_j| in μ_B and ``esd`` its esd, ``None`` where it
    could not be propagated (:func:`cosited_moments`).  ``null`` is the fit's
    zero-moment refit of the position (:class:`PositionNull`), ``None`` where
    none was run.  ``excludes`` are the group's moment angles that ``esd``
    leaves out, at their fitted values: those the stage's covariance left out
    at a symmetry-fixed direction (``MOMENT_ANGLE_STATIONARY``); empty where
    there is no ``esd`` or no such angle.
    """

    paths: tuple[str, ...]
    magnitude: float
    esd: float | None
    null: PositionNull | None = None
    excludes: tuple[str, ...] = ()

    @property
    def supported(self) -> bool | None:
        """The position's verdict, :func:`position_supported`: read on the
        rise of χ² when its moment is held at zero, never on the esd ratio."""
        return position_supported(self.magnitude, self.null)


@dataclass(frozen=True)
class PositionNull:
    """One co-sited position's moment held at zero, everything else refitted.

    Written by :func:`~rietx.strategy.cosited_support.attach_position_support`
    after the fit, on copies of the fitted model (the #1725 review's card 1,
    issue #1692).  ``chi2_fit`` is the fit's data χ² and ``scale`` its
    χ²_red·f², the scale every esd and every profile cut is read in;
    ``chi2_zero`` the lowest data χ² the zero-moment refits reached and
    ``delta`` = (``chi2_zero`` − ``chi2_fit``)/``scale``, negative where the
    refit found a lower χ² than the fit.  ``cut`` is the profile interval's
    two-sided χ²₁ point (3.84 at 95 %): a refit ``cut`` or more below the fit
    says the fit did not reach its minimum (D2 condition 2), and the verdict is
    withheld (:attr:`withheld`).  ``start`` is the moment DOFs of the group's
    first atom where that refit ended (the second follows by the constraint),
    which the pointer quotes.  ``reason`` says why nothing was measured, with
    ``chi2_zero`` ``None``.  ``interval`` is the position's profile interval
    on |M| where the fit computed one (card 2), and ``interval_withheld`` the
    one D2 condition 2 held back.
    """

    paths: tuple[str, ...]
    chi2_fit: float
    scale: float
    cut: float
    chi2_zero: float | None = None
    start: dict = field(default_factory=dict)
    n_refits: int = 0
    reason: str | None = None
    interval: object = None
    interval_withheld: object = None

    @property
    def delta(self) -> float | None:
        """Δχ²(0) in units of ``scale``, or ``None`` where nothing was measured."""
        if self.chi2_zero is None:
            return None
        return (self.chi2_zero - self.chi2_fit) / self.scale

    @property
    def withheld(self) -> bool:
        """Whether the zero-moment refit landed a full ``cut`` below the fit."""
        d = self.delta
        return d is not None and d <= -self.cut


def position_supported(magnitude: float, null: PositionNull | None) -> bool | None:
    """Whether the data support a moment on a mixed-occupancy position.

    The verdict for every co-sited position (issue #1692; the #1725 review's
    cards 1 and 4, ruled 2026-12-10; a single site keeps the esd ratio
    for now, a follow-up): ``True`` where holding the
    position's moment at zero and refitting everything else raises the data
    χ² by more than :data:`~rietx.report.schemas.COSITED_SUPPORT_DELTA_CHI2`
    times the fit's χ²_red·f², measured from the fit's own χ²
    (:attr:`PositionNull.delta`).  ``False`` at
    :data:`~rietx.schemas.structure.MOMENT_FLOOR_MU_B` or under that rise.
    ``None``, not tested, where no zero-moment refit was run or it could not
    be, and where it landed a full profile cut below the fit, which says the
    fit stopped above its minimum (D2 condition 2): then the verdict is
    withheld and the row points to a refit, and nothing here re-minimises.

    Not the esd ratio :func:`moment_supported` reads on a single site: on a
    co-sited position the linearised esd read a position with no moment as
    supported on 2.5-7 % of synthetic fits, and up to 197 of 200 where the
    fit stopped in a flat valley (a synthetic study and its review, 2026-12-09).  Both
    numbers travel on the row (``MomentEvidence.cosited_magnitude_esd`` and
    ``cosited_delta_chi2_zero``).

    The likelihood-ratio statistic is Hamilton (1965, Acta Cryst. 18, 502);
    at |M| = 0 its null is a boundary case, a chi-bar-squared mixture (Self &
    Liang, 1987, J. Am. Statist. Assoc. 82, 605), which is why the cut is
    :data:`~rietx.report.schemas.COSITED_SUPPORT_DELTA_CHI2`'s own row and
    not a quantile.
    """
    if magnitude <= MOMENT_FLOOR_MU_B:
        return False
    if null is None or null.delta is None or null.withheld:
        return None
    return null.delta > COSITED_SUPPORT_DELTA_CHI2


def cosited_moments(model, values, esd: dict[str, float],
                    covariance=None, *, stationary=None,
                    nulls: dict | None = None) -> list[CositedMoment]:
    """The moment per position of every mixed-occupancy magnetic site.

    Ruled by Mike on issue #1692 (2026-11-18): where magnetic atoms share one
    position, the support test reads the combination the powder measures
    there.  At a position the magnetic structure factor's atom sum reads
    Σ_j occ_j·f_j(s)·T_j·m_j through one set of axial matrices
    (:func:`~rietx.crystallography.magnetic.scattering.cosited_groups`), so
    each modulus alone rides a direction the pattern does not see and its esd
    is the length of that valley, while the sum is measured.  Taken at
    Q → 0 (f_j = 1, T_j = 1), the combination is the moment per position,
    M = Σ occ_j·m_j.  Unequal form factors or Debye-Waller factors leave a
    weak Q-dependence that could in principle split the group; it is not
    tested here.  Not the quadrature sum √(Σ m_j²) a powder-degenerate pair
    of *distinct* sites is read by (:func:`_pair_degenerate_moments`): only
    the linear sum scatters from one position.

    The group shares one orthonormal frame, so in its coefficients
    c_j = μ_j·u_j(angles) the modulus is |M| = ‖Σ occ_j·c_j‖, and its esd is
    the linearised gᵀ·Cov·g over every modulus, angle and occupancy of the
    group, Cov read off the fit's own answer covariance, ``covariance``
    (:attr:`~rietx.Refinement._answer_covariance`'s tuple; a held angle or
    occupancy has a zero row there and adds nothing).  The esd is ``None``
    without ``covariance``, and where a modulus of the group has no esd of its
    own (stated and held, or left out of the covariance as unmeasured): a
    combination over a modulus nothing measured is not tested, never
    certified.  **One exception, WP-2230's:** a modulus with no esd only
    because a discarded direction touched it (the exactly degenerate pair at
    equal form factors puts both moduli there) keeps the position's esd where
    the data determine the combination, read through the pseudo-inverse's
    covariance (:func:`_cosited_sigma`).

    **A moment angle the covariance left out at a symmetry-fixed direction**
    (WP-1929, ``MOMENT_ANGLE_STATIONARY``) is left out of the position's
    gradient too, as it is out of each modulus's own esd (WP-2060, ruled by
    Mike on #1075: the esd assumes the angles sit on the direction).  On that
    direction ∂|M|/∂angle is zero for every atom of a collinear group, so the
    position's esd is the same reading, not a looser one.  ``stationary`` is
    those paths; ``None`` reads them off ``covariance``'s result, when it is
    the one whose answer stage recorded them (round 2 of #1725).

    ``nulls`` maps a group's ``dof0`` paths to its zero-moment refit
    (:class:`PositionNull`), which decides :attr:`CositedMoment.supported`.

    Source: the atom sum of the magnetic structure factor, F_m(Q) = Σ_j occ_j·f_j(Q)·T_j·m_j
    (Halpern & Johnson, 1939, *Phys. Rev.* **55**, 898, the same F_m
    :mod:`~rietx.crystallography.magnetic.scattering` evaluates); the
    linearised esd is the standard propagation gᵀ·Cov·g.
    """
    from ..crystallography.magnetic.moments import _coefficients

    out: list[CositedMoment] = []
    if model is None:
        return out
    if stationary is None:
        stages = getattr(covariance[0], "stages", None) if covariance else None
        stationary = stationary_angle_paths(stages[-1]) if stages else ()
    stationary = set(stationary)
    for ip, cp in enumerate(model.phases):
        msites = getattr(cp, "magnetic", None)
        for group in getattr(msites, "cosited", ()) if msites is not None else ():
            n = msites.n_dofs(group[0])
            if n == 0:
                continue
            total = np.zeros(n)
            parts = []
            for j in group:
                site = cp.atom_bases[j]
                d = np.array([float(values[f"{site}.moment.dof{k}"])
                              for k in range(n)])
                occ = float(values[f"{site}.occ"])
                c = _coefficients(d)
                total += occ * c
                parts.append((site, d, occ, c))
            magnitude = float(np.linalg.norm(total))
            dof0 = [f"{site}.moment.dof0" for site, *_ in parts]
            sigma = None
            excluded: list[str] = []
            if covariance is not None and magnitude > 0.0:
                unit = total / magnitude
                paths: list[str] = []
                grad: list[float] = []
                for site, d, occ, c in parts:
                    jac = _coefficient_jacobian(d)
                    for k in range(n):
                        if f"{site}.moment.dof{k}" in stationary:
                            excluded.append(f"{site}.moment.dof{k}")
                            continue
                        paths.append(f"{site}.moment.dof{k}")
                        grad.append(occ * float(unit @ jac[:, k]))
                    paths.append(f"{site}.occ")
                    grad.append(float(unit @ c))
                sigma = _cosited_sigma(covariance, esd, dof0, paths,
                                       np.asarray(grad))
            out.append(CositedMoment(tuple(dof0), magnitude, sigma,
                                     (nulls or {}).get(tuple(dof0)),
                                     tuple(excluded) if sigma is not None else ()))
    return out


def stationary_angle_paths(stage) -> tuple[str, ...]:
    """The moment angles ``stage``'s covariance left out at a symmetry-fixed
    direction (``stage.moment_angle_tests``, the solve's own record, WP-1929)."""
    tests = getattr(stage, "moment_angle_tests", None) or []
    return tuple(dict.fromkeys(p for t in tests if t.zeroed for p in t.paths))


def _cosited_sigma(covariance, esd: dict[str, float], dof0: list[str],
                   paths: list[str], g: np.ndarray) -> float | None:
    """σ of one position's |Σ occ·m| (gradient ``g`` over ``paths``) through
    the live covariance, or ``None`` where it is not measured.

    Without a discarded direction this is gᵀ·Cov·g on the answer's own block.
    A modulus with no esd that is *free* was left out by a discarded direction
    (WP-2219): the combination is then read through the pseudo-inverse's
    covariance only if ``unmeasured_functions`` says the data determine it
    (WP-2230), and rows no discarded direction touched keep the covariance
    they were always read through.  A modulus with no esd that is not free
    (stated and held) is a combination over something nothing measured:
    ``None``.
    """
    _result, table, theta, stderr_internal, correlation, *rest = covariance
    discarded = rest[0] if rest else None
    if stderr_internal is None or any(q not in table._paths for q in paths):
        return None
    free = set(getattr(table, "free_paths", ()) or ())
    if any(p not in esd and not (discarded is not None and p in free)
           for p in dof0):
        return None
    rows = [table._paths[q] for q in paths]
    grad = g.reshape(1, -1)
    extra = {}
    if table.unmeasured_functions(theta, stderr_internal, rows, grad,
                                  correlation=correlation)[0]:
        if discarded is None or table.unmeasured_functions(
                theta, stderr_internal, rows, grad, correlation=correlation,
                discarded=discarded)[0]:
            return None
        extra = {"discarded": discarded}
    cov = table.physical_covariance(theta, stderr_internal, correlation, paths,
                                    **extra)
    return math.sqrt(max(float(g @ np.asarray(cov) @ g), 0.0))


def _coefficient_jacobian(d: np.ndarray) -> np.ndarray:
    """∂c/∂d, ``(n, n)``, of the frame coefficients
    (:func:`~rietx.crystallography.magnetic.moments.moment_from_dofs`'s
    (μ, angles…) chart: c = μ for one DOF, μ(cos φ, sin φ) for two,
    μ(sin θ cos φ, sin θ sin φ, cos θ) for three)."""
    mu = float(d[0])
    if len(d) == 1:
        return np.array([[1.0]])
    if len(d) == 2:
        cp, sp = math.cos(d[1]), math.sin(d[1])
        return np.array([[cp, -mu * sp], [sp, mu * cp]])
    st, ct = math.sin(d[1]), math.cos(d[1])
    cp, sp = math.cos(d[2]), math.sin(d[2])
    return np.array([[st * cp, mu * ct * cp, -mu * st * sp],
                     [st * sp, mu * ct * sp, mu * st * cp],
                     [ct, -mu * st, 0.0]])


def _fold_cosited(rows: list[MomentEvidence],
                  cosited: list[CositedMoment],
                  conditional: dict, structure=None) -> list[MomentEvidence]:
    """Mark each co-sited row with its group and the moment per position.

    Each atom's own modulus stays on its row (still what a magCIF writes per
    atom) and is named as not separately determined, never dropped (issue
    #1692's ruling).  The note replaces the per-site reading, as a degenerate
    pair's does, and ``supported`` becomes the position's verdict
    (:attr:`CositedMoment.supported`, :func:`position_supported`): the per-site
    ratio is a reading along a direction the pattern does not see, and it can
    pass on a position with no moment at all (measured on two co-sited Mn at
    m = 0: each modulus 4.6 of its own esd, the position's moment 0.69), so no
    consumer of ``supported`` may read it here.  The note quotes the
    statistic the verdict rests on, the position's profile interval where the
    fit computed one, and the pointer to refit where either was withheld.  On
    a supported position, a site of ``conditional`` keeps what that says of its
    angles and intervals (:func:`_conditional_note`): the position's rest on
    the same choice.
    """
    by_path = {r.path: i for i, r in enumerate(rows) if r.path}
    updated = list(rows)
    for c in cosited:
        members = [p for p in c.paths if p in by_path]
        names = {p: updated[by_path[p]].atom for p in members}
        number = (f"{c.magnitude:.3f} +/- {c.esd:.3f}" if c.esd is not None
                  else f"{c.magnitude:.3f} (no esd)")
        tail = _position_note(c)
        for p in members:
            others = [q for q in members if q != p]
            note = (f"not separately determined: this atom shares its position "
                    f"with {', '.join(f'{names[q]} ({q})' for q in others)}, and "
                    f"the powder measures the moment per position, "
                    f"|sum occ*m| = {number} μ_B (form factors at Q -> 0), "
                    f"not each modulus on its own.{tail}")
            site = p.rsplit(".moment.", 1)[0]
            check = conditional.get(site)
            if check is not None and c.supported:   # no moment, no direction
                axis = _site_axis_phrase(check.axis, structure, site)
                note += f" Of its direction: {_conditional_note(check, axis)}."
            i = by_path[p]
            updated[i] = updated[i].model_copy(update={
                "cosited_with": others, "cosited_magnitude": c.magnitude,
                "cosited_magnitude_esd": c.esd,
                "cosited_esd_excludes": list(c.excludes), "supported": c.supported,
                "cosited_delta_chi2_zero": (None if c.null is None
                                            else c.null.delta),
                "note": note})
    return updated


def _position_note(c: CositedMoment) -> str:
    """The sentences a co-sited row's note adds about its verdict."""
    null = c.null
    if c.magnitude <= MOMENT_FLOOR_MU_B:
        return f" The moment per position is at the floor of {MOMENT_FLOOR_MU_B:g} μ_B."
    if null is None:
        return (" No zero-moment refit was run for this position (a reopened "
                "result, a joint or cancelled fit, or a fit the package ran for "
                "itself), so its support is not tested.")
    if null.delta is None:
        return f" Its support is not tested: {null.reason}."
    if null.withheld:
        start = ", ".join(f"{p} = {v:.4g}" for p, v in null.start.items())
        return (f" Holding the position's moment at zero and refitting the rest "
                f"found the data chi2 {-null.delta:.3g} x chi2_red x f^2 below "
                f"the fit, a full cut of {null.cut:.3g} or more: the fit did not "
                f"reach its minimum, so neither the moment nor its support is "
                f"measured here (supported is None). Refit from that point"
                + (f" ({start})" if start else "") + " before reading either.")
    verdict = ("supported" if null.delta > COSITED_SUPPORT_DELTA_CHI2
               else "not supported")
    line = (f" Holding the position's moment at zero and refitting the rest "
            f"raises the data chi2 by {null.delta:.3g} x chi2_red x f^2 "
            f"(cut {COSITED_SUPPORT_DELTA_CHI2:g}), so the moment is {verdict}.")
    interval, withheld = null.interval, null.interval_withheld
    if withheld is not None:
        low = _lowest_point(withheld)
        line += (f" Its profile on |sum occ*m| found the data chi2 "
                 f"{withheld.chi2_fit - withheld.chi2_lowest:.3g} below the fit, at "
                 f"{low.value:.4g} μ_B, a full cut of {withheld.delta_chi2_cut:.3g} "
                 f"or more, so no interval is quoted and the esd is not its "
                 f"uncertainty either. Refit from that point before quoting it.")
    elif interval is not None:
        if interval.lower is None or interval.upper is None:
            line += (f" Its {100 * interval.level:g} % profile interval on "
                     f"|sum occ*m| has {' and '.join(_missing_ends(interval))}.")
        else:
            line += (f" Its {100 * interval.level:g} % profile interval on "
                     f"|sum occ*m| is {interval.lower:.4g} to {interval.upper:.4g} μ_B"
                     + (" (its lower end is 0, a bound: quote the upper end as a "
                        "limit)" if interval.lower_stop == "bound" else "")
                     + "; quote it rather than the esd.")
    return line


def _estimable_pair_esd(covariance, path_a: str, path_b: str,
                        d_a: float, d_b: float) -> float | None:
    """σ of √(d_a² + d_b²) through the live covariance, when the data
    determine it, else ``None`` (WP-2230).

    Used where a modulus has no esd because a discarded direction touched
    it.  The gradient g = (d_a, d_b)/m is asked
    :meth:`~rietx.params.vector.ParameterTable.unmeasured_functions`: on the
    powder-degenerate pair the discarded direction is the tangent
    (d_b, −d_a), g is orthogonal to it, and gᵀ·Cov·g through the
    pseudo-inverse is the esd a fit on the sum alone would give (Searle
    1971, p. 169).  ``None`` when the tuple carries no discarded subspace or
    no correlation, or when the sum is not estimable.

    The test is first-order: it asks whether g, taken *at the answer*, is
    orthogonal to the discarded direction.  Linearising a nonlinear function
    is Prince's variance of a derived function (Prince, E., 2004,
    *Mathematical Techniques in Crystallography and Materials Science*, 3rd
    ed., Springer, p. 120), exact for a linear one.  We add, not Prince, that
    it is also exact for a function of the determined combinations.  √(d_a² + d_b²) is neither on a
    straight valley: two collinear moduli started equal stop at d_a = d_b,
    where g = (1, 1)/√2 is the determined direction, so the test passes and
    the number returned is (d_a + d_b)/√2, at a point the data do not single
    out.  Atoms sharing a position never reach this function
    (:func:`cosited_moments`).
    """
    _result, table, theta, stderr_internal, correlation, discarded = covariance
    if stderr_internal is None or correlation is None or discarded is None:
        return None
    m = math.hypot(d_a, d_b)
    paths = [path_a, path_b]
    if m <= 0.0 or any(p not in table._paths for p in paths):
        return None
    g = np.array([[d_a / m, d_b / m]])
    rows = [table._paths[p] for p in paths]
    if table.unmeasured_functions(theta, stderr_internal, rows, g,
                                  correlation=correlation, discarded=discarded)[0]:
        return None
    cov = table.physical_covariance(theta, stderr_internal, correlation, paths,
                                    discarded=discarded)
    return math.sqrt(max(float(g[0] @ cov @ g[0]), 0.0))


def _if_equal(m: float, esd_m: float) -> str:
    """What a pair's quadrature sum gives each site *if* the two are equal.

    √2 below the sum, with its esd: the per-site number of a refinement that
    ties the two moduli equal, as Maier et al. (2021), Phys. Rev. B 103, 054115,
    do for the two Fe orbits of Ba2FeSbSe5.  Stated as a condition, because a bare per-site
    figure reads as each site's moment, which the data do not determine.
    """
    return (f"If the two were equal each would be {m / math.sqrt(2.0):.3f} "
            f"+/- {esd_m / math.sqrt(2.0):.3f}, the number to compare with a "
            f"refinement that ties them; the data do not say that they are "
            f"equal.")


def _with_unmeasured_pairs(correlations: list, rows: list[MomentEvidence],
                           covariance: tuple | None) -> list:
    """``correlations`` and every pair of free moduli of which one has no esd,
    read from the live covariance.

    The result quotes no ρ for a parameter with no esd (WP-1990), so
    ``correlations`` cannot name these pairs, and ``covariance`` is what says
    whether their quadrature sum is measured (:func:`_estimable_pair_esd`).
    The ρ given here is the pseudo-inverse's.  It ranks the candidates and is
    never quoted, since it says nothing about the data.  A pair ``correlations``
    already lists is not repeated, which is the solver's case
    (``strategy.magnetic._moment_correlations`` reads every pair this way).
    Without ``covariance``, or where it holds no discarded direction, nothing
    is added.
    """
    from ..schemas.results import CorrelationPair

    discarded = (covariance[5] if covariance is not None and len(covariance) > 5
                 else None)
    if discarded is None:
        return list(correlations)
    _result, table, theta, stderr_internal, correlation = covariance[:5]
    if stderr_internal is None or correlation is None:
        return list(correlations)
    free = set(table.free_paths)
    moduli = [r for r in rows if r.path in free]
    if not any(r.magnitude_esd is None for r in moduli) or len(moduli) < 2:
        return list(correlations)
    listed = {frozenset((c.path_a, c.path_b)) for c in correlations}
    cov = table.physical_covariance(theta, stderr_internal, correlation,
                                    [r.path for r in moduli],
                                    discarded=discarded)
    out = list(correlations)
    for i, a in enumerate(moduli):
        for j, b in enumerate(moduli[i + 1:], i + 1):
            if a.magnitude_esd is not None and b.magnitude_esd is not None:
                continue
            if frozenset((a.path, b.path)) in listed:
                continue
            if cov[i, i] > 0.0 and cov[j, j] > 0.0:
                out.append(CorrelationPair(
                    path_a=a.path, path_b=b.path,
                    rho=float(cov[i, j] / math.sqrt(cov[i, i] * cov[j, j]))))
    return out


def _pair_degenerate_moments(rows: list[MomentEvidence], correlations: list,
                             signed: dict[str, float], *,
                             skip: set[str] = frozenset(),
                             covariance: tuple | None = None
                             ) -> list[MomentEvidence]:
    """Q5: fold a powder-degenerate pair into one measured number.

    ``isotropy.analyse`` computes, pre-fit, how many of a candidate's free
    amplitudes a powder can determine at all (``determinable_amplitudes``'s
    SVD rank); when that count is short of the free count, two sites' moduli
    are not separately measured, only their combination is.  The signature of
    exactly that at *fit* time is |rho| -> 1 between the two ``dof0`` columns
    of the covariance — a rank-1 direction where 2 were free is what a
    correlation of 1 *is* — so ``correlations`` (the fit's own worst-|rho|
    list, the one place the covariance survives past fit time) is read
    instead of re-deriving the candidate.

    Only pairs (never a larger group: ``CorrelationPair`` is inherently
    two-wide, and "moment pair" is what WP-1327's own vocabulary for this
    names).  A row already claimed by an earlier, more strongly correlated
    pair is not claimed twice — the greedy match by |rho|, worst first, is
    what keeps this well-defined when more than one pair in a phase crosses
    the bar.

    ``signed`` is each row's **signed** modulus DOF, ``{path: dof0}``.  The
    esd is the linearised gᵀCg with g = ∂m/∂d = d/m, and ``rho`` is the
    correlation of the two *signed* columns, so g needs the signs too: two
    sites stated antiparallel (d_a = +2, d_b = −2) have their degenerate
    direction along (1, 1), ρ → +1, and a cross term of −σ² that cancels the
    diagonal.  ``MomentEvidence.magnitude`` is |dof0|, and building g from it
    flipped that cross term and reported √2·σ for a sum the data determines
    well (review of #433, finding 4).  Required rather than defaulted, so no
    caller can reach the unsigned form by leaving it out.

    ``skip`` is the co-sited rows (:func:`cosited_moments`): their moduli
    correlate because they share a position, and the number measured there
    is the linear sum, so a quadrature-sum pair is never formed with one of
    them (issue #1692).

    A row with no esd (its modulus on a discarded direction, WP-2219) folds
    only through ``covariance`` (:func:`_estimable_pair_esd`), and only when
    the sum is estimable; the two rows keep their absent esds.  Two such rows
    are a pair on that test alone, whatever their ρ.  The solve has already
    found that neither modulus is measured on its own, and what is left to
    ask is whether their sum is, which ``estimable`` answers.  A |ρ| bar adds
    nothing there and misses the case it is for.  On a site with a 3-dim
    moment the discarded direction runs through both moduli *and* their
    angles, so the two modulus columns of the pseudo-inverse correlate far
    from ±1.  Measured on a synthetic trirutile P-1 truth (two Cr
    sublattices along generic directions, k = (0, 1/2, 1/2)): ρ = −0.153,
    with the quadrature sum determined to 0.005 μ_B.  Under the bar the true
    class had no supported moment and a nested class solved.
    """
    by_path = {r.path: i for i, r in enumerate(rows)
               if r.path and r.path not in skip}

    def _no_esd(path: str) -> bool:
        return rows[by_path[path]].magnitude_esd is None

    claimed: set[str] = set()
    updated = list(rows)
    ranked = sorted(
        (c for c in correlations
         if c.path_a in by_path and c.path_b in by_path
         and (abs(getattr(c, "rho", 0.0)) >= MOMENT_PAIR_RHO_MIN
              or (covariance is not None
                  and _no_esd(c.path_a) and _no_esd(c.path_b)))),
        key=lambda c: -abs(c.rho))
    for c in ranked:
        if c.path_a in claimed or c.path_b in claimed:
            continue
        ia, ib = by_path[c.path_a], by_path[c.path_b]
        a, b = updated[ia], updated[ib]
        d_a, d_b = signed[a.path], signed[b.path]
        m = math.sqrt(d_a ** 2 + d_b ** 2)
        if m <= 0.0:
            continue
        if a.magnitude_esd is None or b.magnitude_esd is None:
            esd_m = (None if covariance is None else
                     _estimable_pair_esd(covariance, a.path, b.path, d_a, d_b))
            if esd_m is None:
                continue
        else:
            # rho belongs to (path_a, path_b); the rows are in that order here
            cov_ab = c.rho * a.magnitude_esd * b.magnitude_esd
            g_a, g_b = d_a / m, d_b / m
            var_m = (g_a ** 2 * a.magnitude_esd ** 2
                     + g_b ** 2 * b.magnitude_esd ** 2
                     + 2.0 * g_a * g_b * cov_ab)
            esd_m = math.sqrt(max(var_m, 0.0))
        # no ρ is quoted for a modulus with no esd (WP-1990)
        bare = [r.path for r in (a, b) if r.magnitude_esd is None]
        why = (f"are correlated at rho={c.rho:.3f}" if not bare else
               "have no esd of their own (a direction the solve discarded "
               "runs through both)" if len(bare) == 2 else
               f"are not measured apart ({bare[0]} has no esd of its own: it "
               f"lies on a direction the solve discarded)")
        tail = (f"the powder measures their quadrature sum, sqrt(m_a^2 + "
                f"m_b^2) = {m:.3f} +/- {esd_m:.3f}, and not each on its own "
                f"(MOMENT_PAIR_DEGENERATE). {_if_equal(m, esd_m)}")
        note = (f"not separately determined: this modulus and {b.atom}'s "
                f"({b.path}) {why} — {tail}")
        note_b = (f"not separately determined: this modulus and {a.atom}'s "
                  f"({a.path}) {why} — {tail}")
        updated[ia] = a.model_copy(update={
            "paired_with": [b.path], "paired_magnitude": m,
            "paired_magnitude_esd": esd_m, "note": note})
        updated[ib] = b.model_copy(update={
            "paired_with": [a.path], "paired_magnitude": m,
            "paired_magnitude_esd": esd_m, "note": note_b})
        claimed.add(c.path_a)
        claimed.add(c.path_b)
    return updated


def moment_pair_diagnostics(rows: list[MomentEvidence]) -> list[Diagnostic]:
    """``MOMENT_PAIR_DEGENERATE`` (info), one per pair :func:`analyse_moments`
    folded (Q5) — never twice, and never for an ordinary row."""
    out: list[Diagnostic] = []
    seen: set[frozenset] = set()
    for r in rows:
        if not r.paired_with:
            continue
        pair = frozenset([r.path, *r.paired_with])
        if pair in seen or len(pair) != 2:
            continue
        seen.add(pair)
        other = next(p for p in r.paired_with)
        out.append(Diagnostic(
            level="info", code="MOMENT_PAIR_DEGENERATE",
            message=(f"{r.path} and {other} are a powder-degenerate moment "
                     f"pair. Only their quadrature sum is determined: "
                     f"sqrt(m_a^2 + m_b^2) = {r.paired_magnitude:.3f} +/- "
                     f"{r.paired_magnitude_esd:.3f}. "
                     f"{_if_equal(r.paired_magnitude, r.paired_magnitude_esd)}"),
            where=[r.path, other], value=r.paired_magnitude))
    return out


#: Why an interval side has no end, in the words the finding prints
#: (:data:`~rietx.schemas.interval.IntervalStop`).
_STOP_WORDS = {
    "period": "still inside the threshold half a turn away, so not determined",
    "refits": "its refit budget ran out",
    "error": "a refit failed",
}


def flagged_moduli(paths) -> list[str]:
    """The modulus of each site with an angle among ``paths``, in their order.

    A moment block's DOFs are ``…moment.dof0`` (the modulus) and
    ``…moment.dof1``/``dof2`` (the angles).  The one list the stationary
    finding and :func:`~rietx.strategy.parameter_interval.attach_stationary_intervals`
    read, so the moduli profiled are the moduli quoted (WP-2060).
    """
    return list(dict.fromkeys(_modulus_of(p) for p in paths))


def _modulus_of(path: str) -> str:
    """The modulus DOF of the moment block ``path`` belongs to."""
    return path.rsplit(".dof", 1)[0] + ".dof0"


def _missing_ends(interval) -> list[str]:
    """Each side of ``interval`` with no end, in the words the finding prints."""
    return [f"no {side} end ({_STOP_WORDS.get(stop, stop)})"
            for side, end, stop in (
                ("lower", interval.lower, interval.lower_stop),
                ("upper", interval.upper, interval.upper_stop)) if end is None]


def modulus_profile_withheld(interval) -> bool:
    """Whether a flagged site's modulus profile is withheld (WP-2060).

    Ruled by Mike on #1075 (2026-11-04, condition 2): a profile that found the
    data χ² below the fit is still quoted, unless the drop reaches the
    interval's own cut, ``delta_chi2_cut``.  Then the fit is not at its
    minimum, and an interval measured from it is not the modulus's
    uncertainty.  A drop under the cut changed little: such intervals covered
    the truth on 31 of 32 two-site fits.  Withheld, the reader gets the lowest
    point and the pointer to refit, never the esd (the 2026-11-05 amendment:
    near zero that esd covered 3 of 20).  A test of the magnetic path, never of
    :func:`~rietx.strategy.parameter_interval.profile_interval`, which every
    fit shares (condition 4).
    """
    return interval.chi2_fit - interval.chi2_lowest >= interval.delta_chi2_cut


def _lowest_point(interval):
    """The probe that reached ``interval.chi2_lowest``."""
    return min((p for p in interval.points if p.chi2 is not None),
               key=lambda p: p.chi2)


def _modulus_line(path: str, row, withheld) -> str | None:
    """A flagged site's modulus in the finding, or ``None`` without a profile.

    Quoted by its interval, withheld with the pointer to refit, and never by
    its esd, which assumes the angles sit on the direction (WP-2060).
    """
    if withheld is not None:
        low = _lowest_point(withheld)
        return (f" The profile of {path} found the data chi2 "
                f"{withheld.chi2_fit - withheld.chi2_lowest:.3g} below the fit, at "
                f"{low.value:.4g} μ_B, a full cut of {withheld.delta_chi2_cut:.3g} or "
                f"more. The fit did not reach its minimum, so no interval is quoted "
                f"for {path}, and its esd is not its uncertainty either. Refit with "
                f"it started at {low.value:.4g} μ_B before quoting it.")
    interval = row.interval if row is not None else None
    if interval is None:
        return None
    level = f"{100 * interval.level:g} %"
    if interval.lower is None or interval.upper is None:
        found = [f"its {side} end is {end:.4g} μ_B" for side, end in (
            ("lower", interval.lower), ("upper", interval.upper)) if end is not None]
        line = (f" {path} is {row.value:.4g} μ_B. Its {level} profile interval has "
                f"{' and '.join(_missing_ends(interval))}"
                + (f", and {found[0]}." if found else "."))
    else:
        # to three figures of the interval's width, so its ends read apart
        width = interval.upper - interval.lower
        places = max(0, 2 - math.floor(math.log10(width))) if width > 0.0 else 4
        line = (f" {path} is {row.value:.{places}f} μ_B, with the {level} profile "
                f"interval {interval.lower:.{places}f} to {interval.upper:.{places}f} μ_B.")
        # a modulus on 0 (or on a declared limit) is one-sided: that end is
        # the bound, not a measurement, so the other end reads as a limit
        bounded = [side for side, stop in (("lower", interval.lower_stop),
                                           ("upper", interval.upper_stop))
                   if stop == "bound"]
        if interval.one_sided and bounded:
            other = "upper" if bounded[0] == "lower" else "lower"
            line += (f" Its {bounded[0]} end is a bound, so the interval is "
                     f"one-sided: quote its {other} end as a limit.")
    if not interval.fit_is_minimum:
        line += (f" The profile found the data chi2 "
                 f"{interval.chi2_fit - interval.chi2_lowest:.3g} below the fit, under "
                 f"the cut of {interval.delta_chi2_cut:.3g}, so the interval is "
                 f"measured from the fit.")
    return line


def _conditional_note(check, axis: str) -> str:
    """What a flat rotation the caller left free makes of a row's angles and of
    the numbers beside them (#1576 Q6), off the round's own record.  ``axis`` is
    the rotation's axis as :func:`_axis_phrase` states it."""
    psi = math.degrees(math.asin(min(max(check.sin_psi, 0.0), 1.0)))
    return (f"the powder average does not determine the rotation of the "
            f"moment about {axis} on this "
            f"site, and the fit left it free as the caller set the angles, "
            f"so the angle the stationary-angle test left out ended where "
            f"sliding along that rotation stops, {psi:.2f}° from the axis, "
            f"not at a direction the symmetry fixes; its interval and the "
            f"modulus's are conditional on that choice "
            f"(MOMENT_ANGLE_FLAT_ROTATION)")


def _axis_text(axis) -> str:
    """A crystal-axis direction scaled so its largest component is 1, as the
    moment's note prints the flat axis."""
    u = np.asarray(axis, dtype=np.float64)
    shown = u / float(u[int(np.argmax(np.abs(u)))])
    return f"[{', '.join(f'{c:.3g}' for c in shown)}]"


def _axis_phrase(axis, cell=None, parent=None) -> str:
    """The direction a magnetic text names, with the frame it is stated in.

    A phase without a ``parent_cell`` keeps its own unit axes.  One with it is
    stated as the parent's lattice direction first and this cell's beside it
    (ruled by Mike on #1688, (a) 2 and 3: one rule for the moment's note,
    ``MOMENT_ANGLE_STATIONARY`` and ``MOMENT_ANGLE_FLAT_ROTATION``).  The two
    vectors keep one sense, the parent's largest entry positive.
    """
    if parent is None:
        return f"{_axis_text(axis)} (crystal axes)"
    child = _lattice_direction(axis, cell)
    in_parent = _parent_direction(child, parent.transform)
    lead = _largest(in_parent)
    child = child * math.copysign(1.0, lead)
    return (f"{_uvw(in_parent / lead)} of the {parent.space_group} parent "
            f"({_uvw(child / abs(_largest(child)))} in this cell)")


def _site_phase(structure, site: str):
    """The phase holding ``site`` (``phases.i.atoms.j``), or ``None``."""
    head, _, rest = site.partition(".")
    index = rest.split(".", 1)[0]
    if structure is None or head != "phases" or not index.isdigit():
        return None
    return structure.phases[int(index)] if int(index) < len(structure.phases) else None


def _site_axis_phrase(axis, structure, site: str) -> str:
    """:func:`_axis_phrase` with the frame read off the site's own phase."""
    phase = _site_phase(structure, site)
    parent = getattr(phase, "parent_cell", None)
    return _axis_phrase(axis, None if parent is None else phase.cell.lengths_angles(),
                        parent)


def _stationary_direction(structure, site: str, passed, rows, held) -> str | None:
    """Where a passing round put ``site``'s moment, as a sentence, or ``None``.

    Only for a phase with a ``parent_cell``: elsewhere the finding names the
    direction by its angle's value alone, as it always has (#1688, (a) 3).
    The direction is the moment at the round's ``stationary_at``, with an angle
    the round did not move where the fit left it.  The sentence says which that
    is: held (in ``held``) because the data cannot see it, fitted (it has a
    row), or not refined by the stage at all (it has none).  ``structure``
    holds the fit's moments, so the frame and the angles are rebuilt from it,
    and each angle then moves by the round's own step, ``stationary_at`` less
    the fitted value.  The rebuilt angles may be another image of the same
    moment, (θ, φ) against (−θ, φ + π): the azimuth's step is the same in every
    image and the polar step changes sign with θ.  ``None`` too where the round moved a
    variable, or where the site's other angle is tied: the round's record does
    not say which angles follow the columns it moved.
    """
    from ..crystallography.magnetic.moments import (
        dofs_from_moment,
        moment_frame,
        moment_from_dofs,
    )
    from ..params.vector import is_variable_path

    phase = _site_phase(structure, site)
    if getattr(phase, "parent_cell", None) is None:
        return None
    if any(is_variable_path(p) for p in passed.paths):
        return None
    atom = phase.atoms[_atom_paths.locate(site, structure.phases)[1]]
    if atom.moment is None:
        return None
    cell = phase.cell.lengths_angles()
    frame = moment_frame(phase.magnetic_symmetry.group().allowed_moment_basis(
        (atom.x.value, atom.y.value, atom.z.value)), cell)
    dofs = dofs_from_moment(frame, cell, atom.moment.values())
    if len(dofs) < 2 or not dofs[0]:
        return None
    dofs[0] = 1.0
    other_angle = ""
    for k in range(1, len(dofs)):
        path = f"{site}.moment.dof{k}"
        row, at = rows.get(path), passed.stationary_at.get(path)
        if path not in passed.paths:
            if row is not None and not row.vary:
                return None  # tied, so it may have moved with the round
            other_angle = (", the other angle held and not measured" if path in held
                           else ", the other angle at its fitted value"
                           if row is not None
                           else ", the other angle not refined by this stage")
            continue
        if row is None or at is None:
            return None
        step = at - row.value
        if len(dofs) == 3 and k == 1:
            # the same image has θ equal modulo π, the other −θ modulo π
            same, other = (abs(math.remainder(row.value - t, math.pi))
                           for t in (dofs[1], -dofs[1]))
            step = step if same <= other else -step
        dofs[k] += step
    text = _axis_phrase(moment_from_dofs(frame, dofs), cell, phase.parent_cell)
    return f" On {site} that direction is {text}{other_angle}."


def _caller_action(stage, path: str, mover: str | None) -> str:
    """What left one angle of a flat rotation's site as the stage had it,
    read off the stage's record: a variable driving it, the stage's own hold
    (``held``, the column itself or one whose ``held_reach`` names it), the
    caller's hold (``blocked_by_hold``), the stage's ``turn_off``
    (``fixed``), or a plan that never freed it."""
    from ..params.vector import is_variable_path

    if mover is not None:
        if is_variable_path(mover):
            return f"{path} is driven by {mover}"
        return f"{path} is free"
    held = getattr(stage, "held", None) or []
    reach = getattr(stage, "held_reach", None) or {}
    by = next((c for c in held if c == path or path in reach.get(c, [])), None)
    if by is not None:
        site = path.rsplit(".moment.", 1)[0]
        hold = ("the flat-moment hold"
                if site in (getattr(stage, "moment_flat_axes", None) or {})
                else "the stage's own hold")
        through = "" if by == path else f" through {by}"
        return f"{path} is held by {hold}{through} (StageResult.held)"
    if path in (getattr(stage, "blocked_by_hold", None) or []):
        return f"{path} is held by Refinement.hold"
    if path in (getattr(stage, "fixed", None) or []):
        return f"{path} is fixed by the stage's turn_off"
    return f"{path} is not freed by the stage's plan"


def _fired_paths(passed, fired) -> list[str]:
    """The round's columns that move a firing site's angles: the angle
    itself, or the column :class:`~rietx.schemas.results.FlatRotationCheck`
    names as moving it (review of #2271, item 1).  A round over two sites,
    one at a real even direction, blames only the other."""
    sites = {c.site for c in fired}
    movers = {m for c in fired for m in c.angles.values() if m is not None}
    return [p for p in passed.paths
            if p in movers or p.rsplit(".moment.", 1)[0] in sites]


def conditional_angles(passed) -> list[str]:
    """The passing round's angles that carry an interval unasked: the ones on
    a site whose flat rotation the caller left free.

    Empty on a round with no such site, whose angles are the caller's to ask
    for (WP-2354, ruled by Mike on #1075, 2026-12-10).  His ruling on #1576
    (2026-11-18) keeps the interval where :class:`FlatRotationCheck` fired,
    called conditional: the angle is at no direction the pattern is even
    about, and quoting it by its interval is one of the two readings
    ``MOMENT_ANGLE_FLAT_ROTATION`` offers.
    """
    fired = [c for c in (passed.flat_rotation or []) if c.fired]
    return (_fired_paths(passed, fired) or list(passed.paths)) if fired else []


def _flat_rotation_head(stage, passed, fired, structure=None, *,
                        declined: bool = False) -> str:
    """``MOMENT_ANGLE_FLAT_ROTATION``'s opening (#1576 Q6, ruled by Mike
    2026-11-18): the passing round's angles on the firing sites did not
    reach a direction the pattern is even about, because a rotation the
    powder cannot see (Shirane, G., 1959, *Acta Cryst.* **12**, 282) lay in
    the free angles' span.  Names, per firing site, the axis, ψ to it, the
    overlap, the round's Δχ² against its cut and the caller action that left
    the rotation free, all read off :class:`~rietx.schemas.results.FlatRotationCheck`.
    The claim covers only the firing sites' angles (:func:`_fired_paths`);
    the round's other angles keep ``MOMENT_ANGLE_STATIONARY``'s reading.
    """
    k = len(passed.paths)
    blamed = _fired_paths(passed, fired) or list(passed.paths)
    rest = [p for p in passed.paths if p not in blamed]
    b = len(blamed)
    parts = []
    for c in fired:
        psi = math.degrees(math.asin(min(max(c.sin_psi, 0.0), 1.0)))
        actions = "; ".join(_caller_action(stage, p, m) for p, m in c.angles.items())
        parts.append(
            f"on {c.site} the rotation of the moment about "
            f"{_site_axis_phrase(c.axis, structure, c.site)}, which the powder "
            f"average cannot see (Shirane 1959, Acta Cryst. 12, 282), lies in the span of the free angles "
            f"(overlap {c.overlap:.6f}) and moves the moment there (psi "
            f"{psi:.2f} deg from the axis, sin psi {c.sin_psi:.3g}): {actions}")
    others = ""
    if rest:
        others = (
            f"{', '.join(rest)} {'sits' if len(rest) == 1 else 'sit'} at a "
            f"direction the pattern is even about: one the site symmetry "
            f"fixes, or one the powder average cannot tell from its mirror "
            f"image. ")
    return (
        f"{', '.join(blamed)} {'sits' if b == 1 else 'sit'} where "
        f"{'its column vanishes' if b == 1 else 'their columns vanish'}, but "
        f"not at a direction the site symmetry fixes or the powder average "
        f"cannot tell from its mirror image: {'; '.join(parts)}. "
        f"Along that rotation a free angle's column vanishes where its path "
        f"touches the cone about the axis, and the stationary-angle test reads "
        f"that point as such a direction. {others}The test's statistic is "
        f"{passed.statistic:.3g} x chi2_red x f^2 against the cut of "
        f"{passed.cut:.3g} for {k} one-sided "
        f"{'direction' if k == 1 else 'directions'} at "
        f"{100 * _stationary_level():g} %. "
        f"{'Its column' if k == 1 else 'Their columns'} left the covariance, "
        f"so {'it carries' if k == 1 else 'they carry'} no esd. The values "
        f"are kept. {'Any profile interval' if declined else 'Each profile interval quoted here'}"
        f"{' for ' + ', '.join(blamed) if rest else ''} is conditional on the "
        f"rotation being left where the caller left it: below, the direction "
        f"is that point.")


def _stationary_level() -> float:
    from ..optimize.least_squares import STATIONARY_ANGLE_LEVEL
    return STATIONARY_ANGLE_LEVEL


def moment_angle_stationary_diagnostics(stage, parameters=None, *,
                                        withheld=None,
                                        positions=None,
                                        structure=None,
                                        declined=False) -> list[Diagnostic]:
    """``MOMENT_ANGLE_STATIONARY`` (info): the moment angles a stage's
    covariance left out at a direction the pattern is even about (WP-1929):
    one the site symmetry fixes, or one the powder average cannot tell from
    its mirror image (Shirane 1959).  The test sees only the vanishing column,
    so the message names both and claims neither: on a site whose symmetry is
    1 or -1, which fixes no direction, the second is the only one there is.

    Built from ``stage.moment_angle_tests``, the solve's own record, and never
    re-derived: the test needs the residual closure and the solve's stop, and
    the record is what survives the fit.  ``stage`` is the answer-producing
    stage, whose covariance every reported esd is read off.  Silent where no
    round passed, including where no test ran.  ``value`` is the passing
    round's statistic, and ``where`` its angles.

    ``parameters`` is the result's rows.  Each left-out angle is quoted with
    its distance from the direction, the fitted value against the round's
    ``stationary_at``, and with its profile interval where its row carries one
    (``RefinedParameter.interval``): the ends, and whether they include the
    direction.  A fit profiles no angle unasked but :func:`conditional_angles`,
    so an angle with no interval on its row says so and names
    :meth:`~rietx.refine.Refinement.profile_interval`, the call that computes
    one (WP-2354).  A joint fit, an internal trial and a cancelled run compute
    none at all.

    **Each of these sites' moduli is quoted by its interval** (WP-2060, ruled
    by Mike on #1075).  Its esd assumes the angles sit on the direction, and
    the modulus printed is the moment's length at the tilt where the fit
    stopped, so the finding no longer tells a reader to quote the moment
    along the direction.  ``withheld`` maps a modulus to the profile
    :func:`modulus_profile_withheld` held back, which the finding quotes by
    its lowest point and a pointer to refit, never by the esd.  An angle on a
    site whose modulus is unsupported (:func:`moment_supported`) is not read
    as a direction: with no moment, an angle points nowhere the data see.

    ``positions`` maps each co-sited modulus to its position
    (:class:`CositedMoment`, issue #1692).  Such a modulus is not separately
    determined, so it is quoted by its position, once per group, with the
    position's verdict, profile interval or pointer (:func:`_position_note`),
    and its angles are no direction where the position is not supported.

    ``structure`` is the fitted structure.  With it, a phase that states its
    cell through a parent (``Phase.parent_cell``) has each direction named as
    the parent's lattice direction first and this cell's beside it
    (:func:`_axis_phrase`, :func:`_stationary_direction`).

    ``declined`` is a series fitted with ``moment_intervals=False`` (#1075).
    The finding then says that this argument is why the intervals a fit computes
    unasked are missing, that the check for a fit short of its minimum
    (:func:`modulus_profile_withheld`) did not run with them, and that a fit of
    the pattern alone computes them.  A shared position's moment is quoted as
    before, said to have no interval, and never sent to a profile of one modulus.
    """
    from ..optimize.least_squares import STATIONARY_ANGLE_LEVEL

    tests = getattr(stage, "moment_angle_tests", None) or []
    passed = next((t for t in tests if t.zeroed), None)
    if passed is None:
        return []
    withheld = withheld or {}
    k = len(passed.paths)
    kept = [p for p in dict.fromkeys(q for t in tests for q in t.paths)
            if p not in passed.paths]
    fired = [c for c in (passed.flat_rotation or []) if c.fired]
    if fired:
        message = _flat_rotation_head(stage, passed, fired, structure,
                                      declined=declined)
    else:
        message = (
            f"{', '.join(passed.paths)} {'sits' if k == 1 else 'sit'} at a "
            f"direction the pattern is even about: one the site symmetry fixes, "
            f"or one the powder average cannot tell from its mirror image (a "
            f"moment at 90 deg to a uniaxial structure's axis, Shirane 1959). "
            f"The test finds the direction, not which of the two it is. "
            f"Moving {'it' if k == 1 else 'them'} "
            f"onto that direction, the other parameters refitted, changes the data "
            f"chi2 by {passed.statistic:.3g} x chi2_red x f^2, within the cut of "
            f"{passed.cut:.3g} for {k} one-sided "
            f"{'direction' if k == 1 else 'directions'} at "
            f"{100 * STATIONARY_ANGLE_LEVEL:g} %. "
            f"{'Its column' if k == 1 else 'Their columns'} left the covariance, "
            f"so {'it carries' if k == 1 else 'they carry'} no esd. "
            f"The values are kept.")
    rows = {r.path: r for r in (parameters or [])}
    positions = positions or {}
    moduli = [m for m in flagged_moduli(passed.paths) if m in rows or m in withheld]
    unsupported = {m for m in moduli if m in rows and (
        positions[m].supported is False if m in positions
        else moment_supported(abs(rows[m].value), rows[m].stderr) is False)}
    without = []
    # what ``moment_intervals=False`` skipped: the profiles a fit runs unasked
    skipped = []
    unasked = ({p for p in conditional_angles(passed) if p in passed.half_widths}
               if declined else set())
    for path in passed.paths:
        row, at = rows.get(path), passed.stationary_at.get(path)
        if row is None or at is None:
            without.append(path)
            continue
        distance = row.value - at
        line = (f" {path} is {_rad(abs(distance))} rad "
                f"({abs(math.degrees(distance)):.2f} deg) from the direction "
                f"at {_rad(at)}.")
        interval = row.interval
        if interval is None:
            (skipped if path in unasked else without).append(path)
        elif interval.lower is None or interval.upper is None:
            line += (f" Its {100 * interval.level:g} % profile interval has "
                     f"{' and '.join(_missing_ends(interval))}.")
        elif _modulus_of(path) in unsupported:
            # condition 1: no moment, so no direction to include or exclude
            line += (f" Its {100 * interval.level:g} % profile interval is "
                     f"{_rad(interval.lower)} to {_rad(interval.upper)}.")
        else:
            inside = interval.lower <= at <= interval.upper
            line += (f" Its {100 * interval.level:g} % profile interval, "
                     f"{_rad(interval.lower)} to {_rad(interval.upper)}, "
                     f"{'includes' if inside else 'excludes'} the direction.")
        message += line
    # a held ``vars.X`` stops the angle it drives, which only the reach names
    held = set(getattr(stage, "held", None) or []).union(
        *(getattr(stage, "held_reach", None) or {}).values())
    for site in dict.fromkeys(p.rsplit(".moment.", 1)[0] for p in passed.paths
                              if ".moment." in p):
        if f"{site}.moment.dof0" not in unsupported:
            message += _stationary_direction(structure, site, passed, rows, held) or ""
    if unsupported:
        names = ", ".join(m for m in moduli if m in unsupported)
        message += (f" The data do not support the moment of {names} "
                    f"(MOMENT_UNSUPPORTED), so its angles give no direction.")
    # the moduli beside them (WP-2060, ruled by Mike on #1075): their esds
    # are read with these angle columns out, so they hold only if the angles
    # sit on the direction, and a weak one covered 0.82 at a nominal 0.95
    quoted = False
    unprofiled = []
    said = set()
    for m in moduli:
        if m in positions:
            c = positions[m]
            if c.paths in said:
                continue
            said.add(c.paths)
            number = (f"{c.magnitude:.4g} ± {c.esd:.3g}" if c.esd is not None
                      else f"{c.magnitude:.4g}")
            message += (f" {' and '.join(c.paths)} share one position, whose "
                        f"moment |sum occ*m| is {number} μ_B; neither modulus "
                        f"is separately determined.{_position_note(c)}")
            if declined:
                if c.esd is not None:
                    message += " Its esd assumes the angles sit on the direction."
                message += " This moment has no profile interval."
                # a position the zero-moment refit could not pin has none either way
                if c.null is not None and c.null.delta is not None:
                    skipped.append(f"the moment that {' and '.join(c.paths)} share")
            continue
        line = _modulus_line(m, rows.get(m), withheld.get(m))
        if line is None:
            if rows[m].stderr is not None:
                unprofiled.append(m)
                # a tied modulus has no profile of its own: profile_interval
                # refuses it, so the pointer below would send a reader to a
                # call that raises
                if rows[m].vary:
                    (skipped if declined else without).append(m)
            continue
        quoted = quoted or m not in withheld
        message += line
    if quoted:
        message += (" A modulus keeps its esd, which assumes the angles sit on "
                    "the direction. Its interval does not assume it.")
    if unprofiled:
        message += (f" The esd of {', '.join(unprofiled)} assumes the angles sit "
                    f"on the direction.")
    if without:
        message += (f" No profile interval was computed for "
                    f"{', '.join(without)}. On a single fit, "
                    f"Refinement.profile_interval(data, path) computes one.")
    lead = ""
    if skipped:
        message += (f" moment_intervals=False skipped the profile interval of "
                    f"{', '.join(skipped)}. That profile also checks that the fit "
                    f"reached its minimum, so the check did not run. A fit of this "
                    f"pattern alone computes both.")
        lead = ("This series ran with moment_intervals=False. Before you quote a "
                "moment, fit its pattern alone, or run the series with "
                "moment_intervals=True. ")
    if kept:
        message += (f" Tested and kept with an esd, as determined: "
                    f"{', '.join(kept)}.")
    if fired:
        return [Diagnostic(
            level="warning", code="MOMENT_ANGLE_FLAT_ROTATION",
            where=_fired_paths(passed, fired) or list(passed.paths),
            value=passed.statistic, message=message,
            suggestion=(
                "Do not read these angles as a direction the symmetry or the "
                "powder average fixes. To measure the angle to the axis, free "
                "both angles of the site in one stage, with no hold, turn_off "
                "or variable on either, so the flat-moment hold turns the "
                "moment onto the axis's meridian and holds the azimuth "
                "(StageResult.moment_turned). To keep your choice, quote each "
                "angle and modulus by its profile interval and say that it is "
                "conditional on the rotation being left where you left it."))]
    return [Diagnostic(
        level="info", code="MOMENT_ANGLE_STATIONARY", where=list(passed.paths),
        value=passed.statistic, message=message,
        suggestion=(lead + "Quote each of these sites' moduli by its profile interval "
                    "(RefinedParameter.interval), not by its esd. Where the "
                    "message withholds a modulus's interval, refit from the "
                    "value it gives before quoting the modulus. To quote one of "
                    "these angles, give its profile interval, which the fit does "
                    "not compute because each costs tens of refits. On a single "
                    "fit, Refinement.profile_interval(data, path) computes it. "
                    "Where the "
                    "interval includes that direction, the data cannot "
                    "tell the moment from one along it. One angle tested alone "
                    "nearly always lands here, because it passed the test below "
                    "the interval's cut. Where an interval excludes the "
                    "direction, the data measure that tilt, so quote the angle "
                    "with its interval."))]


def moment_supported(modulus: float, sigma: float | None) -> bool | None:
    """Whether the data support a moment of this modulus (WP-1327).

    ``False`` at :data:`~rietx.schemas.structure.MOMENT_FLOOR_MU_B` or under
    :data:`~rietx.report.schemas.MOMENT_SUPPORT_SIGMA` times the esd, ``None``
    without an esd or where either number is NaN, which no comparison can
    test.  The one authority for
    :attr:`~rietx.report.schemas.MomentEvidence.supported` and for
    ``MOMENT_UNSUPPORTED`` (WP-2060), so the report and the result cannot
    disagree about a site.
    """
    if sigma is None or math.isnan(sigma) or math.isnan(modulus):
        return None
    return not (modulus <= MOMENT_FLOOR_MU_B or modulus <= MOMENT_SUPPORT_SIGMA * sigma)


def _unsupported_suggestion(lone: bool, shared: bool) -> str:
    """The ``MOMENT_UNSUPPORTED`` pointer to a limit, by what the finding holds.

    A lone modulus is profiled on its own, ``Refinement.profile_interval``.  A
    shared position's moduli are not determined one by one, so a profile of one
    is no limit on the moment: its limit is the interval on |Σ occ·m| that each
    of the group's rows already carries (``RefinedParameter.interval``).
    """
    text = "Read the moment as unsupported, not as a small moment."
    if lone:
        text += (" For a lone modulus, a limit is the likelihood interval from "
                 "Refinement.profile_interval(data, path), which stays at m ≥ 0 "
                 "where the data cannot see the moment's sign.")
    if shared:
        text += (" For a shared position, a limit is the upper end of the "
                 "profile interval on |Σ occ·m| on each of its moduli's rows "
                 "(RefinedParameter.interval), which also stays at m ≥ 0. "
                 "A profile of one modulus is no limit on the position's "
                 "moment. A row with no interval has none to quote: none was computed "
                 "for it.")
    return text


def moment_unsupported_diagnostics(parameters, cosited=()) -> list[Diagnostic]:
    """``MOMENT_UNSUPPORTED`` (warning): the moduli the data do not support (WP-2060).

    The same verdict as the FitReport's moment rows (:func:`moment_supported`),
    on the result, where a caller reading only ``result.diagnostics`` sees it.
    The magnetic intensity goes as m², so the modulus's column vanishes at
    m = 0, and the linearisation an esd rests on fails near it (Hamilton,
    1965, Acta Cryst. 18, 502): issue #1075 measured value ± 1.96 esd
    covering a zero moment 74.5 % of the time at a nominal 95 %, and esds of
    1e4-1e6 μ_B on the fits that ended on m = 0.  ``where`` is the moduli,
    ``value`` the smallest |m|/esd among them.  Silent where every free
    modulus is supported, and where none has an esd.

    ``cosited`` is :func:`cosited_moments`' list.  A modulus on a
    mixed-occupancy position is judged by its position's combination, never
    by itself (issue #1692): its own ratio is the length of a direction the
    powder does not see.  A group whose combination passes is silent here; one
    that fails (:func:`position_supported` ``False``) is named as a group,
    with the combination's numbers and the rise of χ² its verdict rests on.
    A position not tested (``None``) is silent too: its row's note says why.
    """
    grouped = {p for c in cosited for p in c.paths}
    rows = [r for r in parameters
            if r.path.endswith(".moment.dof0") and r.path not in grouped
            and moment_supported(abs(r.value), r.stderr) is False]
    groups = [c for c in cosited if c.supported is False]
    if not rows and not groups:
        return []
    parts = []
    ratios = []
    for r in rows:
        modulus = abs(r.value)
        why = (f"at the floor of {MOMENT_FLOOR_MU_B:g} μ_B" if modulus <= MOMENT_FLOOR_MU_B
               else f"{modulus / r.stderr:.2g}× its esd")
        parts.append(f"{r.path} is {r.value:.3g} ± {r.stderr:.3g} μ_B, {why}")
        if r.stderr > 0.0:
            ratios.append(modulus / r.stderr)
    for c in groups:
        number = (f"{c.magnitude:.3g} ± {c.esd:.3g} μ_B" if c.esd is not None
                  else f"{c.magnitude:.3g} μ_B")
        if c.magnitude <= MOMENT_FLOOR_MU_B:
            why = f"at the floor of {MOMENT_FLOOR_MU_B:g} μ_B"
        elif c.null is not None and c.null.delta is not None:
            why = (f"and holding it at zero raises chi2 by only "
                   f"{c.null.delta:.3g} × chi2_red × f^2, not past "
                   f"{COSITED_SUPPORT_DELTA_CHI2:g}")
        else:   # a verdict not read on a refit (none is built so); say what it is
            why = "not supported"
        parts.append(f"{' and '.join(c.paths)} share one position, whose moment "
                     f"|Σ occ·m| is {number}, {why}")
        if c.esd is not None and c.esd > 0.0:
            ratios.append(c.magnitude / c.esd)
    where = [r.path for r in rows] + [p for c in groups for p in c.paths]
    one = len(rows) + len(groups) == 1
    return [Diagnostic(
        level="warning", code="MOMENT_UNSUPPORTED", where=where,
        value=min(ratios, default=None),
        message=(f"{'; '.join(parts)}. The data do not support "
                 f"{'this moment' if one else 'these moments'}: "
                 + (f"under {MOMENT_SUPPORT_SIGMA:g} esd or at the floor"
                    if rows else "")
                 + (" and " if rows and groups else "")
                 + (f"holding the position's moment at zero raises chi2 by no more than "
                    f"{COSITED_SUPPORT_DELTA_CHI2:g} × chi2_red × f^2"
                    if groups else "")
                 + ". The magnetic "
                 "intensity goes as m², so where the moment's sign changes no "
                 "intensity its column vanishes at m = 0, and near it the esd "
                 "is no interval."),
        suggestion=_unsupported_suggestion(bool(rows), bool(groups)))]


def _parent_of(structure, ip: int):
    """The phase's ``parent_cell`` record, or ``None``."""
    if structure is None or ip >= len(structure.phases):
        return None
    return getattr(structure.phases[ip], "parent_cell", None)


def _system_of_bns(bns) -> str | None:
    """The crystal system of the type a BNS number leads with, or ``None``.

    ``bns_number`` is metadata a magCIF states as text, so a value that does
    not lead with an IT number (1-230) names no system rather than raising.
    """
    import gemmi

    try:
        number = int(str(bns).split(".")[0])
    except ValueError:
        return None
    sg = gemmi.find_spacegroup_by_number(number) if 1 <= number <= 230 else None
    return sg.crystal_system_str() if sg is not None else None


def _phase_label(phase) -> str:
    """The phase as a moment row names it (ruled by Mike on #1688, (a) 1).

    A phase stating its cell through a parent is named by the parent's
    tabulated setting and the transform, and its magnetic group by the BNS
    number, each with its own crystal system: the system read from the child's
    operators is the parent's, and the magnetic group's can differ (BNS 2.7,
    P_S-1, is triclinic under a trigonal parent).  The magnetic group's system
    is that of the space-group type its BNS number leads with.  A phase without
    ``parent_cell`` keeps its own name.
    """
    parent = getattr(phase, "parent_cell", None)
    if parent is None:
        return phase.name
    from ..crystallography.symmetry import get_spacegroup

    text = (f"{phase.name}: child of {parent.space_group} "
            f"({get_spacegroup(parent.space_group).crystal_system_str()}) by "
            f"({parent.transform})")
    block = getattr(phase, "magnetic_symmetry", None)
    bns = getattr(block, "bns_number", None) if block is not None else None
    if bns:
        system = _system_of_bns(bns)
        text += (f", magnetic group BNS {bns}"
                 + (f" ({system})" if system else ""))
    return text


def _lattice_direction(unit_axis, cell) -> np.ndarray:
    """A direction in magCIF unit-axis components as a lattice direction [uvw].

    The components multiply a/|a|, b/|b|, c/|c|, so the lattice coordinates
    are each divided by its edge.  :func:`_axis_phrase` scales it.
    """
    return np.asarray(unit_axis, dtype=np.float64) / np.asarray(cell[:3], dtype=np.float64)


def _parent_direction(child_uvw, transform: str) -> np.ndarray:
    """The child's lattice direction [uvw] in the parent's axes: x = P·x′.

    The transform's columns are the child's axes in the parent's, so a direct
    lattice vector's coordinates go back through P itself (International
    Tables for Crystallography, Vol. A (2016), §1.5.1.2).
    """
    from ..crystallography.magnetic.operators import parse_transform

    p_matrix, _ = parse_transform(transform)
    return np.array([[float(c) for c in row] for row in p_matrix]) @ np.asarray(
        child_uvw, dtype=np.float64)


def _largest(x: np.ndarray) -> float:
    """The entry of largest magnitude, the first of any equal to rounding, so
    the sense of [1, -1, 0] does not turn on the last bit."""
    size = np.abs(x)
    return float(x[int(np.argmax(size >= size.max() * (1.0 - 1e-6)))])


def _uvw(x) -> str:
    """``[1, 1, 1]``: four decimals on a vector scaled to 1, no negative zero
    and no rounding residue printed as an entry."""
    return "[" + ", ".join(f"{round(float(c), 4) + 0.0:.4g}" for c in x) + "]"


def _rad(x: float) -> str:
    """An angle in radians to four decimals, with no negative zero."""
    return f"{round(x, 4) + 0.0:.4f}"


def flat_rotation_fired(stage) -> dict:
    """``{site: FlatRotationCheck}`` for the sites whose passing
    stationary-angle round the flat-rotation guard flagged (#1576 Q6), read
    off ``stage.moment_angle_tests``; empty where none fired, no round passed
    or the check did not run."""
    tests = getattr(stage, "moment_angle_tests", None) or []
    passed = next((t for t in tests if t.zeroed), None)
    if passed is None:
        return {}
    return {c.site: c for c in (passed.flat_rotation or []) if c.fired}


def _row(model, values, ip, j, cp, msites, phase_name, cell, held_set,
         structure, esd, flat_axes, turned, conditional=None) -> MomentEvidence:
    from ..crystallography.magnetic.moments import (
        DOF_NAMES,
        moment_from_dofs,
        unit_metric,
    )
    from ..crystallography.magnetic.operators import moment_magnitude

    site = cp.atom_bases[j]
    base = f"{site}.moment"
    n = msites.n_dofs(j)
    dofs = np.array([values[f"{base}.dof{k}"] for k in range(n)])
    components = moment_from_dofs(msites.frames[j], dofs)
    modulus = abs(float(dofs[0])) if n else 0.0
    names = DOF_NAMES[n]
    unmeasured = [names[k] for k in range(1, n) if f"{base}.dof{k}" in held_set]
    label = (structure.phases[ip].atoms[j].label if structure is not None
             else site.partition(f"phases.{ip}.")[2])
    sigma = esd.get(f"{base}.dof0")
    at_floor = modulus <= MOMENT_FLOOR_MU_B
    # ``None`` where there is no esd: the modulus was stated and held, or it
    # left the covariance as unmeasured, and in neither case did anything test
    # it — the honest empty state, which a defaulted ``True`` read as an
    # answer (review of #433, finding 5; WP-1076's first shape)
    supported = moment_supported(modulus, sigma)
    note = ""
    if supported is None:
        note = ("the modulus has no esd — it was stated and held, or the fit "
                "left it out of the covariance as unmeasured — so whether the "
                "data supports a moment here was not tested")
    elif not supported:
        # the reason is quoted, because the two are different readings: a
        # modulus driven to the floor is a fit that removed the magnetic
        # intensity outright, while one that is merely inside its own esd is
        # a fit that could not tell it from none.  Both are "unsupported";
        # only the second has a ratio worth printing.
        why = (f"is at its floor ({MOMENT_FLOOR_MU_B:g} μ_B)" if at_floor
               else f"is {modulus:.3g} μ_B, only {modulus / sigma:.2g}× its "
                    f"own esd of {sigma:.3g}")
        note = (f"the modulus {why}: |F_m|² is proportional to m², so a "
                f"moment the data cannot see is a flat direction of the "
                f"least-squares problem and the fit leaves it at nothing. "
                f"Read this as unsupported, not as a small moment")
    elif unmeasured and f"{base}.dof2" in held_set and site in flat_axes:
        # #599: the flat rotation was a combination of the two angles.  Read
        # off the stage's own record (review of #624, item 2), never probed
        # again here: whether the moment was turned is a fact about the fit,
        # and only the turned case makes the polar esd an esd of the angle
        # to the axis.
        u = np.asarray(flat_axes[site], dtype=np.float64)
        g = unit_metric(cell)
        m = np.asarray(components, dtype=np.float64)
        denom = math.sqrt(max(float(u @ g @ u) * float(m @ g @ m), 0.0))
        psi = (math.degrees(math.acos(min(abs(float(u @ g @ m)) / denom, 1.0)))
               if denom > 0.0 else float("nan"))
        axis_text = (f"the rotation of the moment about "
                     f"{_axis_phrase(u, cell, _parent_of(structure, ip))} on this "
                     f"site, which this frame splits across polar and azimuth")
        if site in turned:
            note = (f"the powder average does not determine {axis_text}; the "
                    f"moment was turned about that axis — a move the data "
                    f"cannot see — until the rotation is the azimuth, which "
                    f"is held; the polar angle now moves the moment straight "
                    f"towards or away from the axis, so its esd is the esd of "
                    f"the angle to it ({psi:.2f}°), and the direction "
                    f"reported is one of a cone of equally good ones")
        else:
            note = (f"the powder average does not determine {axis_text}; the "
                    f"azimuth is held where the stage found it, because "
                    f"turning the moment about the axis did not reproduce the "
                    f"pattern to the flat-direction floor, so the polar "
                    f"angle's esd is *not* the esd of the angle to the axis "
                    f"({psi:.2f}° at the answer)")
    elif site in (conditional or {}):
        # #1576 Q6: the flat rotation was left free by the caller, so the
        # stationary-angle test's point is not a symmetry direction; read
        # off the round's own record, in the shape of the "held where the
        # stage found it" branch above
        note = _conditional_note(
            conditional[site],
            _axis_phrase(conditional[site].axis, cell, _parent_of(structure, ip)))
    elif unmeasured:
        note = (f"the powder average does not determine "
                f"{', '.join(unmeasured)} on this site; "
                f"{'it is' if len(unmeasured) == 1 else 'they are'} held, and "
                f"the direction reported is the one it was stated with")
    return MomentEvidence(
        phase=phase_name, atom=label, ion=msites.ions[j] or "",
        path=f"{base}.dof0",
        magnitude=modulus, magnitude_esd=sigma,
        magnitude_from_components=float(moment_magnitude(components, cell)),
        crystalaxis=[float(c) for c in components],
        approximation=msites.approximations[j] or "",
        free_directions=list(names[1:]),
        unmeasured_directions=unmeasured,
        supported=supported,
        note=note,
    )


# ---------------------------------------------------------------------------
# WP-1343 — the magnetic peaks are broader and nothing said so
# ---------------------------------------------------------------------------
def _magnetic_fraction(model, values, ip: int):
    """(⟨|F_N|²⟩, p²⟨|F_⊥|²⟩, magnetic fraction) per reflection of phase ``ip``.

    The fraction is p²⟨|F_⊥|²⟩ / (⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩), 0 where both vanish,
    and **exactly 1 on a row the stated magnetic group gives no nuclear
    structure factor** (``CompiledPhase.nuclear_absent``), whatever the
    moments.  That row can only be magnetic, and the moments do not decide
    it: in a Le Bail or Pawley fit with the moments at zero, the usual first
    check of k, the intensity is extracted anyway and the line is still
    seen, so a fraction read at the current moments (0/0, taken as 0) put
    the magnetic (0 0 1) of a k ≠ 0 child on the nuclear side (Yue's review
    of #1493).  :func:`_classified_reflections` says why the fraction, and
    not ``CompiledPhase.nuclear_mask`` alone, is what classifies a
    reflection.  A row whose nuclear and magnetic structure factors both
    survive (a k = 0 line carrying both) still reads 0 at zero moments.
    """
    cp = model.phases[ip]
    cell = tuple(values[f"phases.{ip}.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    d = np.asarray(cp.reflections.d, dtype=np.float64)
    f_nuc = np.asarray(model._nuclear_f2(ip, d, values, cell), dtype=np.float64)
    f_mag = np.asarray(model._magnetic_f2(ip, d, values, cell), dtype=np.float64)
    total = f_nuc + f_mag
    with np.errstate(invalid="ignore", divide="ignore"):
        # both vanish where the total is the round-off of a zero too, and
        # there the ratio put a line on a tick row at random (WP-2018)
        some = total > MAGNETIC_WIDTH_ROUNDOFF_F2 * np.max(total, initial=0.0)
        frac = np.where(some, f_mag / total, 0.0)
    if cp.nuclear_absent is not None:
        frac = np.where(cp.nuclear_absent, 1.0, frac)
    return f_nuc, f_mag, frac


def _classified_reflections(model, values):
    """Per phase, the magnetic-only and nuclear-only reflections (WP-1343).

    Yields ``(ip, magnetic_rows, nuclear_rows, positions, fwhm)`` for every
    phase carrying a magnetic component, with the row index sets over that
    phase's merged reflection list and the positions and widths read off
    :meth:`~rietx.model.forward.CompiledModel.phase_peaks` — **the width the
    fit actually drew**, at the primary emission line, exactly as the
    satellite arm reads it.

    Both classes are **purity cuts** (:data:`MAGNETIC_WIDTH_PURITY`) on the
    magnetic fraction p²⟨|F_⊥|²⟩ / (⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩), and that is a
    correction to the obvious reading of ``CompiledPhase.nuclear_mask``.  The
    mask is exact where it applies — a k = 0 magnetic space group drops the
    parent's glide and screw operations, and the rows ``magnetic_reflections``
    adds for that carry an identically zero nuclear structure factor — but it
    marks only *those* rows.  On a **k ≠ 0 supercell** the strong magnetic
    reflections are in the child group's own reflection list with the mask set
    to 1.0, and their nuclear |F|² is zero because the nuclear atoms still
    carry the parent's translation: measured on a Pnma → P2₁/m
    ``2a,b,a+c`` supercell, 3 rows have ``nuclear_mask == 0`` while the twelve
    strongest magnetic reflections — (1 0 ±1), (1 2 ±1), (1 2 3), … all with
    ⟨|F_N|²⟩ exactly 0 — do not.  A classifier reading the mask would have
    measured the statistic on the wrong three reflections in the very case the
    term exists for.  The fraction covers both: it is exactly 1.0 on a masked
    row and on a supercell-extinct one alike.

    A reflection that is *half* magnetic belongs to neither set, which is what
    the cut is for on the nuclear side.  Nor does one whose own term is the
    round-off of a zero (:data:`MAGNETIC_WIDTH_ROUNDOFF_F2`): a child lattice
    lists rows its parent forbids, and there the fraction is a ratio of two
    round-offs, often exactly 1 (#1831).
    """
    for ip, cp in enumerate(model.phases):
        if cp.magnetic is None:
            continue
        f_nuc, f_mag, frac = _magnetic_fraction(model, values, ip)
        peaks = model.phase_peaks(ip, values)
        pos = np.asarray(peaks[0][0], dtype=np.float64)
        fwhm = np.asarray(model.peak_fwhm(peaks[0][1], peaks[0][2]),
                          dtype=np.float64)
        live = np.isfinite(pos) & (cp.win[0, :, 1] > cp.win[0, :, 0])
        mag_rows = np.nonzero(live & (frac >= 1.0 - MAGNETIC_WIDTH_PURITY)
                              & (f_mag > MAGNETIC_WIDTH_ROUNDOFF_F2
                                 * f_mag.max(initial=0.0)))[0]
        nuc_rows = np.nonzero(live & (frac <= MAGNETIC_WIDTH_PURITY)
                              & (f_nuc > MAGNETIC_WIDTH_ROUNDOFF_F2
                                 * f_nuc.max(initial=0.0)))[0]
        yield ip, mag_rows, nuc_rows, pos, fwhm


def _sign_split(r: np.ndarray, tt: np.ndarray, rows, pos, fwhm,
                exclude) -> tuple[float, float, int, int, list[int]]:
    """(Σr_centre, Σr_tails, n_centre, n_tails, rows used) for one set.

    The centre is ``|2θ − pos| ≤`` :data:`~.schemas.VALIDITY_RADIUS_FWHM`
    ``· FWHM`` — the report's own linearisation radius, reused rather than
    chosen again — and the tails the ring out to
    :data:`MAGNETIC_WIDTH_TAIL_FWHM` ``· FWHM``.  A reflection whose ring
    reaches a reflection of the *other* class is dropped (``exclude``): the
    whole safety of the statistic is that the two sets are read on disjoint
    channels, and an overlapped pair would put one set's misfit into the
    other's control.
    """
    c_sum = t_sum = 0.0
    c_n = t_n = 0
    used: list[int] = []
    for k in rows:
        p, w = float(pos[k]), float(fwhm[k])
        if not np.isfinite(w) or w <= 0.0:
            continue
        outer = MAGNETIC_WIDTH_TAIL_FWHM * w
        if exclude.size and np.min(np.abs(exclude - p)) <= outer:
            continue
        off = np.abs(tt - p)
        centre = off <= VALIDITY_RADIUS_FWHM * w
        tails = (off > VALIDITY_RADIUS_FWHM * w) & (off <= outer)
        if not centre.any() or not tails.any():
            continue
        c_sum += float(np.sum(r[centre]))
        t_sum += float(np.sum(r[tails]))
        c_n += int(centre.sum())
        t_n += int(tails.sum())
        used.append(int(k))
    return c_sum, t_sum, c_n, t_n, used


#: A magnetic width at or below this (deg 2θ) is on its zero floor, so a
#: column dropped as gradient-free with the value this small is put down to
#: the floor.  Before WP-1938 the slope there was ≈ the value itself.
_MAGNETIC_WIDTH_FLOOR_DEG = 1e-12


def _magnetic_intensity(model, ip: int, values) -> float:
    """Σ p²⟨|F_⊥|²⟩ over phase ``ip``'s reflections — zero exactly when the
    magnetic component has nothing for a width to broaden (WP-1343)."""
    cp = model.phases[ip]
    cell = tuple(values[f"phases.{ip}.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    d = np.asarray(cp.reflections.d, dtype=np.float64)
    return float(np.sum(np.asarray(model._magnetic_f2(ip, d, values, cell),
                                   dtype=np.float64)))


def _width_support_findings(model, values, esds, free) -> list[Diagnostic]:
    """``MAGNETIC_WIDTH_UNMEASURED`` — the freed width the data cannot see.

    The three identifiability regimes of WP-1343 are not a choice the arm
    makes; they are what the normal matrix says.  The two width terms enter
    the *magnetic* component alone, so they are identifiable exactly to the
    extent that the magnetic/nuclear intensity ratio **differs across
    reflections**: a k ≠ 0 structure with magnetic-only satellites measures
    them, a k = 0 collinear structure whose magnetic and nuclear intensities
    track each other does not, and a paramagnetic pattern has no magnetic
    component for them to broaden at all.

    **No new threshold**: "supported" is the same |value| ≥
    :data:`~rietx.report.schemas.MOMENT_SUPPORT_SIGMA` × esd ratio WP-1327
    uses for a moment's modulus, so the report cannot say a width is measured
    and a moment of the same size is not.

    **The row says nothing about which moment to quote.**  A width at 1.3 of
    its own esd can still be correlated with the moment, so the moment with
    the widths held and the moment with them free can differ; both are on
    ``RefinementResult.magnetic_width_rungs`` when the plan fitted both, and
    the advice names that field and the comparison that decides, never
    "hold the width" or "quote the released moment" (the maintainer's ruling
    on #1075, 2026-11-25).

    And a correction to the WP's own expectation, measured rather than
    assumed.  It expects an unmeasurable width back as an **absent** esd and a
    named ``ParameterTable.unmeasured_rows`` entry.  That is not what happens,
    for the reason WP-1327 already recorded one rank down: ``unmeasured_rows``
    fires on an **exactly zero** column, and a magnetic width's column is not
    zero on a k = 0 structure — the magnetic component really is broadened,
    the pattern really does change, and what fails is only the *separation*
    from everything else that broadens a peak there.  So on a k = 0 structure
    the term comes back with an esd larger than its value, no held row and no
    zero column (``tests/test_magnetic_width.py`` asserts it on MnF₂).  The
    honest report is a **ratio**, exactly as WP-1327's "unsupported" is, and this
    diagnostic is what names the path instead of leaving a reader to divide.
    """
    out: list[Diagnostic] = []
    if not esds:
        return out
    for ip, cp in enumerate(model.phases):
        if cp.magnetic is None:
            continue
        for name in ("magnetic_lor_size", "magnetic_lor_strain"):
            path = f"phases.{ip}.{name}"
            if path not in free:
                continue
            val = float(values.get(path, 0.0))
            esd = esds.get(path)
            if esd is None:
                # freed, and back with no esd at all: the covariance dropped
                # its column as gradient-free.  Two causes do that and they
                # need different advice, so each is **checked** before it is
                # named (WP-1118): the component the term broadens carrying no
                # intensity (a zero moment zeroes the column at any width),
                # and the width sitting on its floor.  Neither checked
                # true, the message names no cause rather than guess one
                if _magnetic_intensity(model, ip, values) <= 0.0:
                    cause = ("The magnetic component carries no intensity "
                             "here, so the width broadens nothing at any "
                             "value.")
                    advice = (f"Report {path} as not measured. Refine the "
                              f"moment first (plan=\"magnetic_width\"), since "
                              f"a width needs a nonzero moment to broaden.")
                elif val <= _MAGNETIC_WIDTH_FLOOR_DEG:
                    cause = "This term sits on its zero floor."
                    advice = (f"Report {path} as not measured. Hold it at "
                              f"zero if the partner term carries the "
                              f"broadening.")
                else:
                    cause = ("The magnetic component carries intensity and "
                             "the value is off its floor, so the data is "
                             "flat in this direction for a reason this "
                             "report has not identified.")
                    advice = f"Report {path} as not measured."
                out.append(Diagnostic(
                    level="info", code="MAGNETIC_WIDTH_UNMEASURED",
                    where=[path], value=None,
                    message=(
                        f"{path} was free and came back at {val:.3g} deg with "
                        f"no esd, because its column carried no gradient at "
                        f"the answer. {cause} The width is not measured, and "
                        f"that does not make it zero."),
                    suggestion=advice))
                continue
            if esd <= 0.0 or val >= MOMENT_SUPPORT_SIGMA * esd:
                continue
            head = (f"{path} refined to {val:.4g} deg with an esd of "
                    f"{esd:.4g}. That is {val / esd:.2f}x its own uncertainty, "
                    f"below the {MOMENT_SUPPORT_SIGMA:g}-sigma bar this "
                    f"package uses for a moment. ")
            tail = ("The number above is where the solver stopped in a "
                    "direction the data is flat in.")
            suggestion = (
                "Settle the low-angle asymmetry, then compare the lowest "
                "magnetic line's shape with the widths held and free; "
                "RefinementResult.magnetic_width_rungs holds the moment from "
                "both fits when the plan ran them. If the shape does not "
                "decide, quote both moments, with the difference as a "
                "systematic.")
            out.append(Diagnostic(
                level="info", code="MAGNETIC_WIDTH_UNMEASURED",
                where=[path], value=float(val / esd),
                message=head + tail, suggestion=suggestion))
    return out


def magnetic_width_findings(model, values, *, esds=None,
                            free=()) -> list[Diagnostic]:
    """``MAGNETIC_WIDTH_UNMODELLED`` — the residual's *shape*, not a width.

    Issue #277 asks for observed FWHM ÷ calculated FWHM per reflection.  This
    package cannot compute the numerator: there is no observed-peak-width
    measurement in it, and the one that is coming is v1.4's ``fit_peaks``
    (WP-1101), which this arm deliberately neither waits on nor duplicates.

    The signature is available without it.  A calculated peak that is too
    narrow under a broad observed one leaves a **sign-structured** residual:
    negative in the middle, positive in both tails.  The low moment the fit
    has already taken does not erase that, it only moves where the two cross
    — least squares trades centre against tails and cannot make both zero
    with the wrong width.  So the statistic is the centre-versus-tails split
    of the *weighted* residual, and it is read off the converged residual the
    report already holds rather than from a trial solve.

    **Differencing the two sets is what makes it safe.**  The split is
    evaluated at the magnetic-only reflections and at the nuclear-only ones,
    and only the difference is judged: a wrong instrument profile, a wrong
    ``lor_size``, a wrong background and an unmodelled specimen aberration all
    move the two sets together and cancel, and only a *component-specific*
    width difference survives.  Its noise is the sample s.d. of the weighted
    residual over the **nuclear-only** channels read, so a fit whose GoF is 3
    is judged against its own scatter and not against an assumed unit
    variance.  The magnetic channels are left out of that scatter because the
    misfit under test lives there: on the synthetic CrSBr arm of
    ``tests/test_magnetic_width_k_half.py`` a held width put the scatter over
    all channels read at 2.57 against 0.99 over the nuclear-only ones, so the
    statistic was divided by its own evidence and stayed at z = 2.99 with the
    moment 25 % low.  The rule is the F test's: the error variance comes from
    residuals the tested effect does not enter (Hamilton, W. C. (1965). *Acta
    Cryst.* 18, 502, eq. (20), where it is the unrestricted model's
    G₀/(n − m)).  The width terms enter the magnetic component alone, and
    under the null the two sets differ in nothing component-specific, the
    assumption the differencing already rests on.

    Fires only where **both magnetic width terms are held at zero** — which
    the compiled model states structurally: the second frozen family exists
    exactly when they can differ from the nuclear widths
    (:meth:`~rietx.model.forward.CompiledModel.mag_split`), so a stage that
    freed the term is a stage this arm has nothing to say about.  The evidence
    for a freed term is the trajectory instead — the stage that freed it is a
    rung on ``stage_reports_`` and the moment before and after is a record the
    plan already produces (WP-1058, WP-1073).

    It never quotes an Rwp comparison as its evidence (root ``CLAUDE.md``),
    and it says which way the moment would move: **up**, because |F_m|² ∝ m²
    and the only way a too-narrow calculated peak can match a broad observed
    one's height is by taking the moment down.
    """
    out: list[Diagnostic] = []
    # a bank draws no magnetic component (``forward.magnetic_wanted`` refuses
    # a moment there), and its ``tt`` raises rather than answering None
    if is_tof_model(model):
        return out
    if getattr(model, "phases", None) is None or getattr(model, "tt", None) is None:
        return out
    # every result build calls this, so a fit with no magnetic component must
    # not pay the forward evaluation below for an arm with nothing to read
    if not any(cp.magnetic is not None for cp in model.phases):
        return out
    out.extend(_width_support_findings(model, values, esds or {}, set(free)))
    tt = np.asarray(model.tt, dtype=np.float64)
    r = ((np.asarray(model.y_obs, dtype=np.float64)
          - np.asarray(model.evaluate(values), dtype=np.float64))
         / np.asarray(model.sigma, dtype=np.float64))
    for ip, mag_rows, nuc_rows, pos, fwhm in _classified_reflections(model, values):
        if model.mag_split(ip):
            continue  # the term is free this stage; the trajectory is the evidence
        if len(mag_rows) < MAGNETIC_WIDTH_MIN_REFLECTIONS or not len(nuc_rows):
            continue
        c_m, t_m, n_cm, n_tm, used_m = _sign_split(
            r, tt, mag_rows, pos, fwhm, pos[nuc_rows])
        c_n, t_n, n_cn, n_tn, used_n = _sign_split(
            r, tt, nuc_rows, pos, fwhm, pos[mag_rows])
        if (len(used_m) < MAGNETIC_WIDTH_MIN_REFLECTIONS or not used_n
                or min(n_cm, n_tm, n_cn, n_tn) < 2):
            continue
        split_m = t_m / n_tm - c_m / n_cm
        split_n = t_n / n_tn - c_n / n_cn
        # the scatter of the nuclear-only channels that were read: measured,
        # not assumed, and on channels the misfit under test cannot inflate
        chan = np.zeros(len(tt), dtype=bool)
        for k in used_n:
            chan |= np.abs(tt - pos[k]) <= MAGNETIC_WIDTH_TAIL_FWHM * fwhm[k]
        s = float(np.std(r[chan], ddof=1)) if int(chan.sum()) > 2 else 0.0
        noise = s * float(np.sqrt(1.0 / n_tm + 1.0 / n_cm
                                  + 1.0 / n_tn + 1.0 / n_cn))
        if noise <= 0.0:
            continue
        z = (split_m - split_n) / noise
        if z <= MAGNETIC_WIDTH_SIGMA:
            continue
        cp = model.phases[ip]
        names = ", ".join(
            f"({' '.join(str(int(h)) for h in cp.reflections.hkl[k])})"
            f" at {float(pos[k]):.2f} deg" for k in used_m[:6])
        more = "" if len(used_m) <= 6 else f" and {len(used_m) - 6} more"
        out.append(Diagnostic(
            level="warning", code="MAGNETIC_WIDTH_UNMODELLED",
            where=[f"phases.{ip}.magnetic_lor_size",
                   f"phases.{ip}.magnetic_lor_strain"],
            value=float(z),
            message=(
                f"The magnetic reflections of phase {ip} are fitted by "
                f"peaks that are too narrow, so the refined moment is biased "
                f"low. "
                f"The weighted residual under {names}{more} is negative at "
                f"the centre and positive in both tails "
                f"(centre-vs-tails split {split_m:+.3f}), while the same "
                f"statistic at this phase's {len(used_n)} nuclear-only "
                f"reflection(s) is {split_n:+.3f}. The difference is "
                f"{z:.1f}x its noise, measured as the residual's scatter at "
                f"the nuclear-only reflections."),
            suggestion=(
                f"Run fit(data, plan=\"magnetic_width\"). It frees "
                f"phases.{ip}.magnetic_lor_size from its zero floor after the "
                f"moment has converged."),
        ))
    return out


# ---------------------------------------------------------------------------
# WP-2056 — the lowest lines are magnetic, so no nuclear line checks the
# low-angle asymmetry
# ---------------------------------------------------------------------------
#: The central-difference step for a line's position derivative, as a
#: fraction of its drawn FWHM.  Small enough that the truncation error is far
#: below the counting noise, large enough to stay clear of round-off; the
#: shift it feeds is a report, so the step moves no fitted value.
_SHIFT_STEP_FWHM = 1e-4


def _line_profile(model, values, cp, comps, rows, sl: float, hl: float,
                  shift: float = 0.0):
    """``(i0, y)``: the drawn counts of the reflections ``rows`` together,
    every component, on the union of their frozen windows (primary line).

    ``shift`` moves every position by that many degrees with the windows
    held, which is what the position derivative below needs.  ``None`` when
    no row has a window.
    """
    spans = []
    for component, peaks in comps:
        pos, gamma, eta, inten = peaks[0]
        win = cp.win if component == 0 else cp.win_mag
        # a live monochromator box or instrument tail is drawn at the
        # unshifted position, the kernel the fit drew (WP-2324, WP-2351)
        boxes = model.box_widths(values, peaks)
        tails = model.tail_extents(values, peaks)
        for k in rows:
            if not (np.isfinite(pos[k]) and inten[k] > 0.0):
                continue
            prof = model._reflection_profile(
                cp, 0, k, float(pos[k]) + shift, gamma[k], eta[k], sl, hl,
                component=component,
                box=None if boxes is None else boxes[0][k],
                tail=None if tails is None else tails[0][k])
            if prof is None:
                continue
            spans.append((int(win[0, k, 0]),
                          float(inten[k]) * np.asarray(prof, dtype=np.float64)))
    if not spans:
        return None
    i0 = min(a for a, _ in spans)
    y = np.zeros(max(a + len(p) for a, p in spans) - i0)
    for a, p in spans:
        y[a - i0:a - i0 + len(p)] += p
    return i0, y


def _one_line_groups(pos, fwhm, order) -> list[list[int]]:
    """``order`` (indices in ascending position) split into lines the data
    cannot tell apart: each index joins the current group while its position
    lies within :data:`~.schemas.VALIDITY_RADIUS_FWHM` · FWHM of the group's
    first member, at that member's FWHM.  It groups one phase's reflections
    into a line (:func:`_phase_lines`); lines of different phases are
    grouped by :func:`_coinciding_groups`, which has no first member.
    """
    groups: list[list[int]] = []
    for k in order:
        if groups and (pos[k] - pos[groups[-1][0]]
                       <= VALIDITY_RADIUS_FWHM * fwhm[groups[-1][0]]):
            groups[-1].append(k)
        else:
            groups.append([k])
    return groups


def _coinciding_groups(pos, fwhm, phase, t) -> list[list[int]]:
    """Lines of different phases the data cannot tell apart, grouped without
    an order.  ``t`` is each line's own :func:`_line_t`.

    Two lines of different phases are a pair when they lie within
    :data:`~.schemas.VALIDITY_RADIUS_FWHM` times the **narrower** of their
    two FWHM of each other.  The narrower width is the one the data resolve
    the pair by: a sharp line beside a broad one is measured apart from it
    once their gap is past 0.4 of the sharp line's width, whichever sorts
    first.

    A line **seen** on its own (``t`` at
    :data:`~.schemas.MIN_COEF_SIGNIFICANCE` or above) joins its pairs: seen
    lines group as connected sets.  A line too weak to see joins nothing.  It
    is part of every seen group it is a pair of, so two seen lines the data
    resolve stay two.  Weak lines with no seen line in reach group among
    themselves, each with lines it and every other member are pairs of,
    starting from the strongest, so two lines each just under the bar count
    by their sum and none is counted twice.  Two lines of one phase are never
    a pair (that phase's reflections were grouped by :func:`_phase_lines`),
    though a seen third line can still connect them.

    Neither the order of the phases nor the sign of a tiny shift decides
    anything.  A line right at the radius's edge, or at the bar, can change
    group with a very small shift: both bound where a first-order description
    holds, and neither is a sharp edge in the data.  Groups come back as
    sorted index lists, sorted.
    """
    n = len(pos)
    pos = np.asarray(pos, dtype=np.float64)
    fwhm = np.asarray(fwhm, dtype=np.float64)
    near: list[set[int]] = [set() for _ in range(n)]
    order = np.argsort(pos, kind="stable")
    sp = pos[order]
    reach = VALIDITY_RADIUS_FWHM * float(np.max(fwhm)) if n else 0.0
    for a in range(n):
        i = int(order[a])
        stop = int(np.searchsorted(sp, sp[a] + reach, side="right"))
        for b in range(a + 1, stop):
            j = int(order[b])
            if phase[i] != phase[j] and abs(pos[j] - pos[i]) <= (
                    VALIDITY_RADIUS_FWHM * min(fwhm[i], fwhm[j])):
                near[i].add(j)
                near[j].add(i)
    seen = [v >= MIN_COEF_SIGNIFICANCE for v in t]

    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in near[i]:
            if seen[i] and seen[j]:
                parent[find(j)] = find(i)
    groups: dict[int, set[int]] = {}
    for i in range(n):
        if seen[i]:
            g = groups.setdefault(find(i), set())
            g.add(i)
            g.update(j for j in near[i] if not seen[j])

    out = list(groups.values())
    free = set(range(n)).difference(*out)
    # strongest first; position breaks a tie, so no order of the phases does
    rank = sorted(free, key=lambda i: (-t[i], pos[i]))
    for seed in rank:
        if seed not in free:
            continue
        g = {seed}
        for j in rank:
            if j in free and g <= near[j]:
                g.add(j)
        free -= g
        out.append(g)
    return sorted(sorted(g) for g in out)


def _line_t(line: dict, sigma: np.ndarray) -> float:
    """The t of the line's drawn profile's scale against the counting noise,
    √Σ(P/σ)²; 0 for an empty line, which draws nothing."""
    if line["empty"]:
        return 0.0
    y = line["y"]
    return float(np.sqrt(np.sum(
        (y / sigma[line["i0"]:line["i0"] + len(y)]) ** 2)))


def _derivative(line: dict) -> np.ndarray:
    """A drawn line's position derivative, the central difference of its two
    shifted profiles, drawn on first use and kept (the windows are frozen,
    so all three profiles start at ``i0``)."""
    if "dy" not in line:
        if "parts" in line:
            i0, dy = line["i0"], np.zeros(len(line["y"]))
            for m in line["parts"]:
                d = _derivative(m)
                dy[m["i0"] - i0:m["i0"] - i0 + len(d)] += d
            line["dy"] = dy
        else:
            h = _SHIFT_STEP_FWHM * line["fwhm"]
            line["dy"] = (line["shifted"](h) - line["shifted"](-h)) / (2.0 * h)
    return line["dy"]


def _classes(frac: float) -> set[str]:
    """What a line of magnetic fraction ``frac`` carries, by
    :data:`~.schemas.MAGNETIC_WIDTH_PURITY`'s cut: ``"nuclear"``,
    ``"magnetic"`` or, for a half-magnetic line, both."""
    out = set()
    if frac < 1.0 - MAGNETIC_WIDTH_PURITY:
        out.add("nuclear")
    if frac > MAGNETIC_WIDTH_PURITY:
        out.add("magnetic")
    return out


def _in_range(line: dict, lo: float, hi: float) -> bool:
    """Whether the line's ± :data:`~.schemas.MAGNETIC_WIDTH_TAIL_FWHM` · FWHM
    window lies inside the fitted range ``lo``-``hi``; a line centred off the
    data is read by its tail alone."""
    reach = MAGNETIC_WIDTH_TAIL_FWHM * line["fwhm"]
    return line["pos"] - reach >= lo and line["pos"] + reach <= hi


def _own_lines(groups: list[list[dict]], sigma: np.ndarray, lo: float,
               hi: float) -> dict[int, set]:
    """For each phase, the classes of the lines it has to itself: a seen group
    whose members are all of that phase, nuclear-only or magnetic-only by
    :data:`~.schemas.MAGNETIC_WIDTH_PURITY`'s cut.  A half-magnetic line
    counts for neither, since it fixes neither the scale nor the moment
    alone, and so does a line whose window leaves the fitted range ``lo``-``hi``."""
    own: dict[int, set] = {}
    for members in groups:
        phases = {m["phase"] for m in members}
        if len(phases) != 1 or all(m["empty"] for m in members):
            continue
        line = _merged_line(members)
        kinds = _classes(line["frac"])
        if (len(kinds) == 1 and _in_range(line, lo, hi)
                and _line_t(line, sigma) >= MIN_COEF_SIGNIFICANCE):
            own.setdefault(phases.pop(), set()).update(kinds)
    return own


def _split_is_fixed(members: list[dict], own: dict[int, set]) -> bool:
    """Whether the data fix how the members of a group share its intensity
    although one of them is extracted: exactly one phase of the group is in
    Pawley mode, and every other member's phase is a Rietveld phase with a line
    of its own (:func:`_own_lines`) of each class the member brings here.  The
    Rietveld members are then set by their structure and what their own lines
    measure, and the Pawley phase takes the rest.  A nuclear line of its own
    fixes a phase's scale and not its moment, so a member drawing magnetic
    intensity needs a magnetic-only line of its own.  Le Bail is never fixed:
    it has no esd and every phase of the fit is extracted."""
    extracted = [m for m in members if m["indeterminate"]]
    if len({m["phase"] for m in extracted}) != 1:
        return False
    if not all(m.get("pawley") for m in extracted):
        return False
    return all(_classes(m["frac"]) <= own.get(m["phase"], set())
               for m in members if not m["indeterminate"])


def _merged_line(members: list[dict], own: dict[int, set] | None = None) -> dict:
    """Lines of different phases the data cannot tell apart, as one line.

    Its drawn profile is the members' sum; its position and FWHM are their
    averages weighted by each member's drawn intensity.  No member owns it:
    ``mag`` is every phase whose member draws any magnetic intensity (a shift
    solved on the summed profile lands on each of their moments), and
    ``hkl`` keeps each reflection's phase, in phase order, so nothing read
    off the line depends on which member sorts first.  Nuclear-only members
    carry no moment and are not in ``mag``.

    A member can be **empty**: a Le Bail or Pawley fit puts the whole of two
    coinciding lines' intensity on one phase and none on the other, which
    the data cannot tell from the reverse.  An empty member draws nothing
    and adds no weight, but it stays in the line, in ``hkl`` and ``mag``,
    because what the line is made of is a fact of the model and not of the
    split.

    ``frac``, the line's magnetic share, is the members' average weighted by
    drawn intensity, **unless the share is not known**: a member of a phase
    that is not in Rietveld mode puts its intensity where the data and the
    partition leave it, so the share of the sum can fall anywhere between the
    smallest and the largest member fraction.  When that range holds more
    than one class of line (nuclear-only, half-magnetic, magnetic-only, by
    :data:`~.schemas.MAGNETIC_WIDTH_PURITY`'s cut) the class depends on a
    split nothing determines: ``frac`` is ``nan`` and ``unknown`` is true.
    Members that are all nuclear-only, all magnetic-only or all half-magnetic
    have a known class however the split falls.

    The share is also known where the split itself is fixed
    (:func:`_split_is_fixed`, which needs ``own``, :func:`_own_lines` of the
    whole pattern): one Pawley phase beside Rietveld phases that each have
    lines of their own.  ``frac`` is then the drawn-intensity average.
    """
    if len(members) == 1:
        return members[0]
    drawn = [m for m in members if not m["empty"]]
    # the share is free between the extracted members' own fractions and what
    # the Rietveld members fix (their drawn intensity does not move with the split)
    fixed = [m for m in drawn if not m["indeterminate"]]
    reach = [m["frac"] for m in members if m["indeterminate"]]
    if fixed:
        reach.append(float(np.average([m["frac"] for m in fixed],
                                      weights=[m["inten"] for m in fixed])))
    classes = {0 if f <= MAGNETIC_WIDTH_PURITY
               else 2 if f >= 1.0 - MAGNETIC_WIDTH_PURITY else 1 for f in reach}
    unknown = (any(m["indeterminate"] for m in members) and len(classes) > 1
               and not _split_is_fixed(members, own or {}))
    w = np.array([m["inten"] for m in drawn])
    i0 = min(m["i0"] for m in drawn)
    y = np.zeros(max(m["i0"] + len(m["y"]) for m in drawn) - i0)
    for m in drawn:
        a = m["i0"] - i0
        y[a:a + len(m["y"])] += m["y"]
    return {"mag": tuple(sorted({p for m in members for p in m["mag"]})),
            "pos": float(np.average([m["pos"] for m in drawn], weights=w)),
            "fwhm": float(np.average([m["fwhm"] for m in drawn], weights=w)),
            "frac": (float("nan") if unknown
                     else float(np.average([m["frac"] for m in drawn], weights=w))),
            "unknown": unknown, "empty": False, "indeterminate": False,
            "inten": float(np.sum(w)), "i0": i0, "y": y, "parts": drawn,
            "hkl": sorted((h for m in members for h in m["hkl"]),
                          key=lambda h: h[0])}


def _phase_lines(model, values, ip: int, sigma: np.ndarray) -> list[dict]:
    """The lines of phase ``ip``, each with its drawn profile, before any is
    judged: whether a line is seen is :func:`_line_shifts`' to say, of the
    group it belongs to.

    A *line* is the reflections drawn within
    :data:`~.schemas.VALIDITY_RADIUS_FWHM` · FWHM of each other, which the
    data cannot tell apart (a k ≠ 0 supercell puts pairs such as (1 0 1) and
    (1 0 0) on one position).  Its width is the intensity-weighted FWHM of
    the components that draw it, so a magnetic-only line under a freed
    magnetic width is read at the width the fit drew.  ``mag`` is ``(ip,)``
    when the line draws any magnetic intensity and ``()`` otherwise,
    round-off not counted: a nuclear line of a magnetic phase sums its |F_⊥|²
    to 1e-25 or below and rarely to 0.  Each ``hkl`` is ``(ip, (h, k, l))``.
    ``shifted(h)`` draws the line ``h`` degrees away, for its position
    derivative (:func:`_derivative`).

    A phase in Le Bail or Pawley mode may hold a reflection the partition has
    left at no intensity.  It has no profile and is returned as an **empty**
    line, with its structural magnetic fraction and its width at the model's
    own peak shape: the line it coincides with in another phase is not
    determined by the data, and :func:`_merged_line` must know it is there.
    ``indeterminate`` marks every line of such a phase, and ``pawley`` those
    of a Pawley one.
    """
    cp = model.phases[ip]
    sl = values["instrument.geometry.axial_sl"]
    hl = values["instrument.geometry.axial_hl"]
    comps = [(0, model.phase_peaks(ip, values, component=0))]
    if model.mag_split(ip):
        comps.append((1, model.phase_peaks(ip, values, component=1)))
    pos = np.asarray(comps[0][1][0][0], dtype=np.float64)
    n_refl = len(pos)
    inten = np.zeros(n_refl)
    width = np.zeros(n_refl)
    plain = np.zeros(n_refl)
    for _, peaks in comps:
        i_c = np.asarray(peaks[0][3], dtype=np.float64)
        w_c = np.asarray(model.peak_fwhm(peaks[0][1], peaks[0][2]),
                         dtype=np.float64)
        inten = inten + i_c
        width = width + np.where(i_c > 0.0, i_c * w_c, 0.0)
        plain = plain + w_c / len(comps)
    with np.errstate(invalid="ignore", divide="ignore"):
        fwhm = np.where(inten > 0.0, width / inten, np.nan)
    frac = (_magnetic_fraction(model, values, ip)[2]
            if cp.magnetic is not None else np.zeros(n_refl))
    indeterminate = cp.mode != "rietveld"
    pawley = cp.mode == "pawley"
    eps = np.finfo(np.float64).eps
    window = cp.win[0, :, 1] > cp.win[0, :, 0]
    live = [int(k) for k in np.argsort(pos)
            if np.isfinite(pos[k]) and np.isfinite(fwhm[k]) and fwhm[k] > 0.0
            and inten[k] > 0.0 and window[k]]
    lines = []
    for g in _one_line_groups(pos, fwhm, live):
        w = float(np.average(fwhm[g], weights=inten[g]))
        centre = float(np.average(pos[g], weights=inten[g]))
        drawn = _line_profile(model, values, cp, comps, g, sl, hl)
        if drawn is None:
            continue
        i0, y = drawn
        f = float(np.average(frac[g], weights=inten[g]))

        def shifted(h, g=g):
            return _line_profile(model, values, cp, comps, g, sl, hl, shift=h)[1]
        # above double precision's round-off of the sum the fraction divides by
        lines.append({"phase": ip, "empty": False, "unknown": False,
                      "indeterminate": indeterminate, "pawley": pawley,
                      "mag": (ip,) if f > eps else (),
                      "pos": centre, "fwhm": w, "frac": f,
                      "inten": float(np.sum(inten[g])), "i0": i0, "y": y,
                      "shifted": shifted,
                      "hkl": [(ip, tuple(int(x) for x in cp.reflections.hkl[k]))
                              for k in g]})
    if indeterminate:
        spare = [int(k) for k in np.argsort(pos)
                 if np.isfinite(pos[k]) and np.isfinite(plain[k])
                 and plain[k] > 0.0 and not inten[k] > 0.0 and window[k]]
        for g in _one_line_groups(pos, plain, spare):
            f = float(np.mean(frac[g]))
            lines.append({"phase": ip, "empty": True, "unknown": False,
                          "indeterminate": True, "pawley": pawley,
                          "mag": (ip,) if f > eps else (),
                          "pos": float(np.mean(pos[g])),
                          "fwhm": float(np.mean(plain[g])), "frac": f,
                          "inten": 0.0,
                          "hkl": [(ip, tuple(int(x) for x in cp.reflections.hkl[k]))
                                  for k in g]})
    return lines


def _solve_shifts(tt: np.ndarray, r: np.ndarray, sigma: np.ndarray,
                  block: list[dict], lo: float, hi: float) -> list[tuple]:
    """``(line, shift, esd)`` for one block of overlapping lines.

    The residual on the channels ``lo``-``hi`` is regressed, under weights
    1/σ², on every line's ∂P/∂(2θ) **and** its own drawn profile P: the
    second column takes a line's intensity misfit, which an asymmetric drawn
    line would otherwise leak into its shift.  Only the shift coefficients
    are reported, each with its counting-noise esd and no serial-correlation
    factor, since that factor is measured on the residual holding the misfit
    under test.  A singular block is solved one line at a time, and so is a
    near-singular one: two near-coincident lines of different phases give a
    block ``inv`` returns without raising, with a covariance diagonal that is
    not positive, and the filter on it would otherwise drop a line unseen
    (a nuclear impurity line under a magnetic one among them).
    :func:`_line_shifts` merges lines within
    :data:`~.schemas.VALIDITY_RADIUS_FWHM` times the narrower FWHM before
    they get here, so the fallback guards a block the merge leaves
    ill-conditioned.
    """
    chan = np.nonzero((tt >= lo) & (tt <= hi))[0]
    if not len(chan):
        return []
    c0, c1 = int(chan[0]), int(chan[-1]) + 1

    def column(ln, key):
        col = np.zeros(c1 - c0)
        a, v = ln["i0"], ln[key]
        s0, s1 = max(a, c0), min(a + len(v), c1)
        if s1 > s0:
            col[s0 - c0:s1 - c0] = v[s0 - a:s1 - a]
        return col / sigma[c0:c1]

    b = r[c0:c1] / sigma[c0:c1]

    def solve(lines):
        a = np.column_stack([column(ln, key) for ln in lines
                             for key in ("dy", "y")])
        cov = np.linalg.inv(a.T @ a)
        diag = np.diag(cov)
        if len(lines) > 1 and not np.all(np.isfinite(diag) & (diag > 0.0)):
            # near-singular without raising: two lines of different phases
            # nearly coincide, and the filter below would drop one of them
            # with no word (#1493 review, follow-up 6)
            raise np.linalg.LinAlgError("near-singular block")
        coef = cov @ (a.T @ b)
        return [(ln, float(coef[2 * i]), float(cov[2 * i, 2 * i]))
                for i, ln in enumerate(lines)]

    try:
        rows = solve(block)
    except np.linalg.LinAlgError:
        rows = []
        for ln in block:
            try:
                rows += solve([ln])
            except np.linalg.LinAlgError:
                continue
    return [(ln, c, math.sqrt(v)) for ln, c, v in rows
            if math.isfinite(c) and v > 0.0]


def _line_shifts(model, values, r: np.ndarray, sigma: np.ndarray):
    """Every seen line of every phase, with its position shift.

    Rows ``(phases, position, fwhm, magnetic fraction, shift, esd, hkl)``,
    sorted by position, shift and esd in degrees; negative means the observed
    line sits at lower angle than the drawn one.  ``phases`` is every phase
    drawing nonzero magnetic intensity in the line (empty for a nuclear-only
    one), and each ``hkl`` is ``(phase, (h, k, l))``.  The magnetic fraction
    is ``nan`` for a line whose share is not known (:func:`_merged_line`).

    The lines of all phases are **grouped first and judged after**.  Two
    lines of different phases are one when they lie within
    :data:`~.schemas.VALIDITY_RADIUS_FWHM` times the narrower one's FWHM of
    each other; only a line seen on its own chains such pairs, and the groups
    are built in no order (:func:`_coinciding_groups`), so which phase is
    listed first, or which of two lines sorts first, decides nothing.  The
    group is then the unit: it is **seen** when the t of its summed profile's
    scale against the counting noise (:func:`_line_t`) reaches the bar, so two
    lines each just under it count by their sum, and only when its ±
    :data:`~.schemas.MAGNETIC_WIDTH_TAIL_FWHM` · FWHM window lies inside the
    fitted range; a line centred off the data is read by its tail alone.  A
    group is solved as one line, its summed profile and its intensity-weighted
    magnetic fraction deciding whether it anchors (:func:`_merged_line`).
    Overlapping groups are solved together (:func:`_solve_shifts`), so the
    lowest line that could check the asymmetry is found in any phase.
    """
    pooled = sorted((ln for ip in range(len(model.phases))
                     for ln in _phase_lines(model, values, ip, sigma)),
                    key=lambda ln: ln["pos"])
    lo_data, hi_data = float(model.tt[0]), float(model.tt[-1])
    lines = []
    groups = [[pooled[k] for k in g] for g in _coinciding_groups(
        [ln["pos"] for ln in pooled], [ln["fwhm"] for ln in pooled],
        [ln["phase"] for ln in pooled],
        [_line_t(ln, sigma) for ln in pooled])]
    own = _own_lines(groups, sigma, lo_data, hi_data)
    for members in groups:
        if all(m["empty"] for m in members):
            continue
        line = _merged_line(members, own)
        if not _in_range(line, lo_data, hi_data):
            continue
        if _line_t(line, sigma) < MIN_COEF_SIGNIFICANCE:
            continue
        _derivative(line)
        lines.append(line)
    lines.sort(key=lambda ln: ln["pos"])
    tt = np.asarray(model.tt, dtype=np.float64)
    out = []
    j = 0
    while j < len(lines):
        block = [lines[j]]
        lo = lines[j]["pos"] - MAGNETIC_WIDTH_TAIL_FWHM * lines[j]["fwhm"]
        reach = lines[j]["pos"] + MAGNETIC_WIDTH_TAIL_FWHM * lines[j]["fwhm"]
        j += 1
        while (j < len(lines) and lines[j]["pos"]
               - MAGNETIC_WIDTH_TAIL_FWHM * lines[j]["fwhm"] <= reach):
            block.append(lines[j])
            reach = max(reach, lines[j]["pos"]
                        + MAGNETIC_WIDTH_TAIL_FWHM * lines[j]["fwhm"])
            j += 1
        for ln, shift, esd in _solve_shifts(tt, r, sigma, block, lo, reach):
            out.append((ln["mag"], ln["pos"], ln["fwhm"], ln["frac"],
                        shift, esd, ln["hkl"]))
    return sorted(out, key=lambda row: row[1])


def _cot_through(lines):
    """``(A, esd)`` of the one-term shape shift = A·cot 2θ through ``lines``.

    Weighted least squares on the lines' own esds, with no intercept: the
    question is how a shift that is largest at the lowest line carries to
    the next one.  cot 2θ is the small-aperture shape of the axial-divergence
    model rietx draws (Finger, Cox & Jephcoat, 1994, *J. Appl. Cryst.* **27**,
    892): a ray at ξ = u/L lands at 2φ with cos 2φ = cos 2θ·√(1 + ξ²)
    (:mod:`rietx.model.profiles.fcj`), which is ½ξ²·cot 2θ below 2θ to first
    order, so every point of the smear, and any shift it makes, scales as
    cot 2θ while the smear is small.  It is also the shape issue #1090
    measured on Ba₂FeSbSe₅ (about −50 mdeg at 9.35°, falling to a few mdeg
    by 21-22°).  It is a reporting shape, not a model of the instrument.
    """
    c = np.array([1.0 / math.tan(math.radians(ln[1])) for ln in lines])
    s = np.array([ln[4] for ln in lines])
    w = 1.0 / np.array([ln[5] for ln in lines]) ** 2
    info = float(np.sum(w * c * c))
    if not info > 0.0:
        return None
    return float(np.sum(w * c * s) / info), float(1.0 / math.sqrt(info))


def low_angle_asymmetry_findings(model, values, y_calc=None, *,
                                 moving=()) -> list[Diagnostic]:
    """``LOW_ANGLE_ASYMMETRY_UNCALIBRATED`` — the lowest lines are magnetic.

    On a constant-wavelength pattern the axial-divergence asymmetry is
    largest at low angle (Finger, Cox & Jephcoat, 1994, *J. Appl. Cryst.*
    **27**, 892; the cot 2θ shape of :func:`_cot_through`), and the lines
    there are the ones that say how much
    of it the instrument has.  When every line the data sees below some angle
    is **magnetic-only**, nothing in this sample checks that number: a
    magnetic line's shape carries the moment's form factor and any magnetic
    broadening as well as the instrument, so an asymmetry refined against it
    (or left at a value that misses it) lands on the magnetic parameters
    unseen.  Issue #1090 has the two measured cases: Ba₂FeSbSe₅ on G4.1,
    where one tied ratio draws a tail the 9.35° line lacks, and LaMnO₃ on
    BT-1, where it matches the 11.5° line.  The same geometry needs opposite
    treatment, so this finding decides nothing and reports.

    **What fires it is geometry**: at least one seen magnetic-only line (a
    magnetic fraction at or above 1 − :data:`~.schemas.MAGNETIC_WIDTH_PURITY`)
    below the lowest seen nuclear-only line of any phase (a fraction at or
    below it: WP-1343's control side), or with no nuclear-only line seen at
    all.  A half-magnetic line neither fires it nor silences it; one below
    the anchor is partly nuclear, so the message names it rather than say no
    nuclear line lies there.  Lines of different phases that coincide (within
    :data:`~.schemas.VALIDITY_RADIUS_FWHM` times the narrower line's FWHM)
    are one line, grouped first and judged as a whole (:func:`_line_shifts`):
    its intensity-weighted fraction decides, so a nuclear impurity line 1e-5°
    either side of a magnetic one gives the same answer.  Such a line names
    every phase drawing magnetic intensity in it, and the message says it is
    read as one line and how magnetic it is.  Where a phase's intensities are
    extracted (Le Bail or Pawley), a line whose members' magnetic fractions
    span more than one class of line (nuclear-only, half-magnetic,
    magnetic-only) has **no known share**, since the fit puts their intensity
    where the data and its partition leave it, unless the split is fixed
    (:func:`_split_is_fixed`: one Pawley phase beside Rietveld phases that
    each have lines of their own):
    the line is neither called magnetic nor taken as the nuclear-only
    anchor, the message says that the share is not known, and when it is the
    lowest line of all the finding still comes.  The message gives each
    reflection its phase when the lines it names are of several.  **What it says is arithmetic**:
    each such line's position shift with its counting-noise esd
    (:func:`_line_shifts`), the shift at the first line that could check it,
    and what a cot 2θ shape through the magnetic-only lines predicts there
    (:func:`_cot_through`), so a reader sees whether that line follows them.
    No threshold is applied to any of the numbers.  A **position shift** is
    the best-fit rigid shift of the drawn profile (the 1/σ² regression of
    :func:`_solve_shifts`, with the line's own profile as a nuisance
    column), not the centroid of obs − calc: on an asymmetric line the two
    differ, and a centroid also depends on the window it is taken over.
    ``y_calc`` is the drawn
    pattern where the caller already holds it.

    ``moving`` is every path the answer stage could move (that stage's
    ``ParameterTable.moving_paths``: the free ones *and* their ties, so both
    halves of a tied S/L = H/L read as refined).  It is the answer stage's
    alone, so a plan that freed the apertures in an earlier stage and held
    them in the last would print "held at"; under cumulative staging no
    shipped preset does this (#1493 review, round 2).  The closing sentence
    and the
    suggestion branch three ways on the axial apertures — held at 0 (nothing
    was set), **refined in this fit** (then on these lines, since nothing
    below them is nuclear-only; "refined to 0" where one ended on its bound),
    or set and held (from somewhere this finding cannot see).  Each
    suggestion carries the same test: one tied S/L = H/L, judged on the lowest
    line's drawn and observed FWHM, pseudo-Voigt η and position, adopted where
    the three agree and otherwise kept out with the shift quoted as a
    systematic on the moment.

    **One level, ``warning``, in every state in which it fires**: the reader
    owes that comparison before quoting the moment, whatever the apertures'
    state, and a level that followed the state would be one code at two
    levels (``tests/test_audit_table.py``; ``docs/milestones/generality.md``
    § The rule, clause 2).  ``where`` names the axial apertures and the
    moment of every site of the phases whose magnetic-only lines are listed,
    every phase drawing magnetic intensity in a merged line among them,
    since the moment is the number the shift lands on: with the apertures
    alone, :func:`~rietx.schemas.results.level_under` would read it ``info``
    under ``deliverable="magnetic"``, whose result numbers name no aperture.
    A line-shape check that passes out of sample would stop the finding
    firing; it would not lower its level.
    """
    out: list[Diagnostic] = []
    # constant-wavelength data only: a bank's tt raises rather than
    # answering None, so the model's kind is asked first (PR #1493 round 3)
    if is_tof_model(model):
        return out
    if getattr(model, "phases", None) is None or getattr(model, "tt", None) is None:
        return out
    if not any(cp.magnetic is not None for cp in model.phases):
        return out
    sigma = np.asarray(model.sigma, dtype=np.float64)
    if y_calc is None:
        y_calc = model.evaluate(values)
    r = (np.asarray(model.y_obs, dtype=np.float64)
         - np.asarray(y_calc, dtype=np.float64))
    lines = _line_shifts(model, values, r, sigma)
    # the anchor is a nuclear-only line (WP-1343's control side of the
    # cut); a half-magnetic line neither anchors nor is listed
    first = next((i for i, ln in enumerate(lines)
                  if ln[3] <= MAGNETIC_WIDTH_PURITY), len(lines))
    low = [ln for ln in lines[:first] if ln[3] >= 1.0 - MAGNETIC_WIDTH_PURITY]
    # a line whose magnetic share is not known (nan) is neither: it is a
    # nuclear-only anchor in no case and magnetic-only in none.  Below the
    # anchor it is named; as the lowest line of all it still brings the
    # finding, since nothing nuclear-only lies below it and it may be magnetic
    unsure = [ln for ln in lines[:first] if math.isnan(ln[3])]
    if not low and not (lines and math.isnan(lines[0][3])):
        return out
    anchor = lines[first] if first < len(lines) else None
    # half-magnetic lines below the anchor are partly nuclear, so the message
    # names them rather than deny a nuclear line is there (#1493 review,
    # follow-up 5); they still neither anchor nor fire
    mixed = [ln for ln in lines[:first]
             if MAGNETIC_WIDTH_PURITY < ln[3] < 1.0 - MAGNETIC_WIDTH_PURITY]
    sl = float(values["instrument.geometry.axial_sl"])
    hl = float(values["instrument.geometry.axial_hl"])
    # every phase drawing magnetic intensity in a listed line: a merged line
    # names all of them, whichever member sorts first
    phases = sorted({ip for ln in low + unsure for ip in ln[0]})
    low_phases = sorted({ip for ln in low for ip in ln[0]})
    # a line's hkl, each with its phase when the lines named are of several (a
    # nuclear impurity's reflection under a magnetic line is not one of the
    # magnetic phase's, and two phases can each have a (0 0 1) in the list)
    several = len({ip for ln in low + mixed + unsure for ip, _ in ln[6]}) > 1

    def name(ln):
        by: dict[int, list] = {}
        for ip, h in ln[6]:
            by.setdefault(ip, []).append(h)

        def hkl(hs):
            return "/".join(f"({' '.join(str(x) for x in h)})" for h in hs[:2])
        if not several:
            return hkl(next(iter(by.values())))
        return " + ".join(f"phase {ip} {hkl(hs)}" for ip, hs in sorted(by.items()))

    def share(ln):
        # never "100 %" for a line that holds a nuclear reflection
        pct = f"{100 * ln[3]:.0f}"
        return "over 99 %" if pct == "100" and ln[3] < 1.0 else f"{pct} %"

    one = len(low) == 1
    shown = ", ".join(
        f"{1e3 * ln[4]:+.1f}({1e3 * ln[5]:.1f}) mdeg at {ln[1]:.2f} deg "
        f"{name(ln)}" for ln in low[:4])
    more = "" if len(low) <= 4 else f" and {len(low) - 4} more"
    where_from = (f"below {anchor[1]:.2f} deg" if anchor is not None
                  else "in the fitted range")
    owner = (f"phase {low_phases[0]}" if len(low_phases) == 1
             else "phases " + ", ".join(str(p) for p in low_phases))
    if low:
        message = (
            f"No nuclear-only line the data sees lies {where_from}, where "
            f"{len(low)} magnetic-only line{' of ' if one else 's of '}{owner} "
            f"{'does' if one else 'do'}, so the axial asymmetry is not "
            f"determinable from this sample's nuclear-only lines where it is "
            f"largest. "
            f"The best-fit rigid {'position shift' if one else 'position shifts'} "
            f"of the drawn {'profile' if one else 'profiles'} "
            f"{'is' if one else 'are'} {shown}{more} "
            f"(negative: observed at lower angle).")
    else:
        message = (
            f"No nuclear-only line the data sees lies {where_from}, and the "
            f"lowest line the data sees cannot be counted as one, so the axial "
            f"asymmetry is not determinable from this sample's nuclear-only "
            f"lines where it is largest.")
    # a line whose share is not known says so, and why: it is lines of several
    # phases on one position whose magnetic fractions differ, and a Le Bail or
    # Pawley phase puts its intensity where the data and the partition leave it
    for i, ln in enumerate(unsure[:4]):
        members = [str(p) for p in sorted({ip for ip, _ in ln[6]})]
        joined = f"{', '.join(members[:-1])} and {members[-1]}"
        sign = " (negative: observed at lower angle)" if not (low or i) else ""
        message += (
            f" Lines of phases {joined} meet at {ln[1]:.2f} deg, too close to "
            f"tell apart: {name(ln)}. Where a phase's intensities are "
            f"extracted (Le Bail or Pawley), the data here do not fix how "
            f"their intensity is shared, so the line's magnetic share is not "
            f"known: it is "
            f"neither called magnetic nor taken as a nuclear-only line. Its "
            f"best-fit rigid position shift is "
            f"{1e3 * ln[4]:+.1f}({1e3 * ln[5]:.1f}) mdeg{sign}.")
    if len(unsure) > 4:
        more_n = len(unsure) - 4
        message += (f" {more_n} more line{'s' if more_n > 1 else ''} of unknown "
                    f"magnetic share also lie{'' if more_n > 1 else 's'} there.")
    # a line below the anchor may hold another phase's nuclear reflection, which
    # "no nuclear-only line" above would otherwise seem to deny: every such line
    # says so, the ones past the four quoted too
    for ln in sorted(low + mixed, key=lambda ln: ln[1]):
        members = sorted({ip for ip, _ in ln[6]})
        if len(members) > 1:
            message += (
                f" The line at {ln[1]:.2f} deg is lines of phases "
                f"{', '.join(map(str, members))} too close to tell apart, read as "
                f"one line, {share(ln)} magnetic.")
    if mixed:
        single = len(mixed) == 1
        lead = ("A half-magnetic line also lies" if single
                else f"{len(mixed)} half-magnetic lines also lie")
        listed = ", ".join(
            f"{ln[1]:.2f} deg {name(ln)}, {share(ln)} magnetic"
            for ln in mixed[:4])
        extra = "" if len(mixed) <= 4 else f" and {len(mixed) - 4} more"
        message += (
            f" {lead} there, partly nuclear: {listed}{extra}; "
            f"{'its' if single else 'their'} shape also carries the moment, "
            f"so {'it is' if single else 'they are'} neither the anchor nor "
            f"listed.")
    if anchor is not None:
        message += (
            f" The first nuclear-only line, at {anchor[1]:.2f} "
            f"deg, sits {1e3 * anchor[4]:+.1f}({1e3 * anchor[5]:.1f}) mdeg.")
        shape = _cot_through(low) if low else None
        if shape is not None:
            cot = 1.0 / math.tan(math.radians(anchor[1]))
            # an esd is a magnitude: cot 2theta turns negative above 90 deg,
            # which flips the predicted value (rightly) but not its esd
            message += (
                f" A cot 2theta shape through the magnetic-only line"
                f"{'' if one else 's'} (shift = A cot 2theta, A = "
                f"{1e3 * shape[0]:+.1f}({1e3 * shape[1]:.1f}) mdeg) predicts "
                f"{1e3 * shape[0] * cot:+.1f}({1e3 * abs(shape[1] * cot):.1f}) mdeg "
                f"there.")
    paths = ("instrument.geometry.axial_sl", "instrument.geometry.axial_hl")
    refined = [p in set(moving) for p in paths]
    if any(refined):
        # refined here: say so per aperture, and print the bound a free one
        # ended on as "refined to 0", never "held at 0"
        said = [f"{name} was {'refined to' if r else 'held at'} {v:.4g}"
                for name, r, v in zip(("S/L", "H/L"), refined, (sl, hl))]
        message += f" In this fit the axial aperture {said[0]} and {said[1]}."
        suggestion = (
            "Before quoting the moment, refine the asymmetry as one tied "
            "S/L = H/L and compare the lowest line's drawn and observed "
            "FWHM, pseudo-Voigt eta and position (not Rwp): adopt the "
            "refined value where all three agree; otherwise hold the value "
            "you started from and quote the shift above as a systematic on "
            "the moment. The asymmetry is largest on the lowest lines, and "
            + ("here those are the magnetic-only lines listed, whose shape also "
               "carries the moment's form factor and any magnetic broadening."
               if low else
               "here the lowest line is the one listed, whose magnetic share "
               "is not known, so its shape may carry the moment's form factor "
               "and any magnetic broadening."))
    elif sl == 0.0 and hl == 0.0:
        # the name says what the geometry denies, not what the reader did:
        # with the apertures held at 0 nothing was set
        message += " The axial apertures are held at 0."
        suggestion = (
            "Take the axial asymmetry from a standard measured on this "
            "instrument at this wavelength, in the same container and fill, "
            "or refine it here as one tied S/L = H/L. Whatever the source, "
            "before quoting the moment compare the lowest line's drawn and "
            "observed FWHM, pseudo-Voigt eta and position under it (not "
            "Rwp): adopt the value where all three agree; otherwise keep it "
            "out and quote the shift above as a systematic on the moment.")
    else:
        # set and held: something was set, and this fit cannot tell from
        # where, so the advice is to check it on the lowest line
        message += f" The axial apertures are held at S/L {sl:.4g}, H/L {hl:.4g}."
        suggestion = (
            "Before quoting the moment, refine one tied S/L = H/L and "
            "compare the lowest line's drawn and observed FWHM, pseudo-Voigt "
            "eta and position (not Rwp): adopt the refined value where all "
            "three agree; otherwise keep the held values and quote the shift "
            "above as a systematic on the moment. The fit cannot tell whether "
            "the held values came from a standard, an instrument file or an "
            "earlier fit on these magnetic lines.")
    # the moment is the number the shift lands on, so ``where`` names it:
    # every moment-carrying site of the phases whose magnetic-only lines are
    # listed (the apertures alone read ``info`` under the magnetic purpose)
    moments = [f"{model.phases[ip].atom_bases[j]}.moment" for ip in phases
               for j in range(model.phases[ip].sites.n_asym)
               if model.phases[ip].magnetic is not None
               and model.phases[ip].magnetic.n_dofs(j) > 0]
    out.append(Diagnostic(
        level="warning", code="LOW_ANGLE_ASYMMETRY_UNCALIBRATED",
        where=[*paths, *moments],
        value=float((low or unsure)[0][4]),
        message=message,
        suggestion=suggestion,
    ))
    return out
