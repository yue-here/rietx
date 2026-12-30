"""FitReport identifiability section — is the converged answer the only one?

Everything here is read from the stored result (statistics, parameter values
and esds, the residual arrays for δR) plus the parameter-space evidence the
fit screened onto :class:`~rietx.schemas.results.Identifiability` (the
Jacobian is never serialized).  Nothing is linearised and no region is
consulted, so the section speaks on an abstained report too.

The contract, the reading and the citations are the
:class:`~rietx.report.schemas.IdentifiabilityEvidence` and
:class:`~rietx.report.schemas.ExchangeFinding` docstrings; this module is
how the numbers are computed.

**Measured values** (LaB₆ fixtures, 2026-08-12; the spike table in the
WP-1056 handover):

=====================================  ========  =============  ==========
state                                  R²(disp)   partner σ      softest λ
=====================================  ========  =============  ==========
E2 (planted displacement, held)        0.999945   zero: 127.7    1.21e-02
clean reference, full window           0.999945   zero: 1.6      1.21e-02
20-56° window (E8-shaped, converged)   1.000000   zero: 1.2      6.68e-04
=====================================  ========  =============  ==========

R² and the soft spectrum are *identical* between E2 and clean — both are
design-matrix properties of the sampled range.  Only the partner's distance
from its null tells the two apart, so an exchange is read from both numbers.
The section gives them for every row and passes no verdict: the limits that
did (R² 0.90, 5σ) rested on these simulated fits alone (WP-2004).
"""

from __future__ import annotations

import numpy as np
from scipy.special import ndtri

from ..optimize import lapack
from ..optimize.identifiability import NULL_IDENTITY
from ..schemas.results import ExchangeRow, RefinementResult, one_pattern
from .schemas import (
    ExchangeFinding,
    IdentifiabilityEvidence,
)


def _delta_r(result: RefinementResult) -> tuple[float, float] | None:
    """Slope and intercept of the δR normal-probability plot.

    Sorted Δ/σ against normal order-statistic quantiles (Blom's plotting
    positions, (i − 3/8)/(n + 1/4)), least-squares line.  Abrahams & Keve
    (1971): Gaussian residuals on honest σ read slope 1, intercept 0.
    """
    if len(result.y_obs) < 8 or len(result.y_calc) != len(result.y_obs):
        return None
    delta = ((np.asarray(result.y_obs, dtype=np.float64)
              - np.asarray(result.y_calc, dtype=np.float64)) / result.sig())
    n = delta.size
    q = ndtri((np.arange(1, n + 1) - 0.375) / (n + 0.25))
    slope, intercept = lapack.polyfit(q, np.sort(delta), 1)
    return float(slope), float(intercept)


def _assess_exchange(row: ExchangeRow,
                     fitted: dict[str, tuple[float, float | None]],
                     ) -> ExchangeFinding:
    """One carrier row + the significance half from the stored parameters.

    The partner is the most-loaded one with a defined null; loadings are the
    fit-time reconstruction coefficients, so no re-measurement happens here —
    only a lookup of the partner's fitted value and esd.
    """
    partner = None
    for path in sorted(row.partners, key=lambda p: -abs(row.partners[p])):
        if path in NULL_IDENTITY and path in fitted:
            partner = path
            break
    if partner is None:
        return ExchangeFinding(held=row.held, r2=row.r2,
                               partners=dict(row.partners))
    null = NULL_IDENTITY[partner]
    value, esd = fitted[partner]
    significance = abs(value - null) / esd if esd else None
    return ExchangeFinding(
        held=row.held, r2=row.r2, partners=dict(row.partners),
        partner=partner, partner_null=null, partner_value=value,
        partner_esd=esd, partner_significance=significance)


def assess_identifiability(result: RefinementResult
                           ) -> IdentifiabilityEvidence | None:
    """Assemble the section; ``None`` only for a result with no channels."""
    result = one_pattern(result, "assess_identifiability()")
    if not result.y_obs:
        return None
    dr = _delta_r(result)
    carrier = result.identifiability
    exchanges = None
    top = None
    modes = None
    if carrier is not None:
        top = list(carrier.top_correlations) or None
        modes = list(carrier.soft_modes) or None
        if carrier.exchangeability:
            fitted = {p.path: (p.value, p.stderr) for p in result.parameters}
            exchanges = [_assess_exchange(row, fitted)
                         for row in carrier.exchangeability]
    return IdentifiabilityEvidence(
        chi2_reduced=result.statistics.chi2,
        esd_inflation=result.statistics.esd_inflation,
        durbin_watson=result.statistics.durbin_watson,
        delta_r_slope=dr[0] if dr else None,
        delta_r_intercept=dr[1] if dr else None,
        top_correlations=top, soft_modes=modes, exchanges=exchanges)
