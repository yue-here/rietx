"""The esd of the fitted background curve at each channel (WP-2129, WP-2368).

Two surfaces read it. A Pawley fit records it on its result
(:attr:`~rietx.schemas.results.RefinementResult.y_background_esd`), and the
GUI's Background graph draws a band at a multiple of it (``gui.background``):
the result's own on a fit with refined Pawley intensities, and on every other
fit one computed there. Both computations call :func:`background_esd`, and
differ in one argument: which rows of the residual enter the normal matrix.

The esd is that of a derived quantity, the manual's ``est-derived`` over
``est-cov`` (McCusker et al., 1999, *J. Appl. Cryst.* **32**, 36, § 10: the
whole covariance, never its diagonal). At channel 2θ, with y_b the background
curve,

    σ_b(2θ)² = f² · gᵀ Cov g,    g_k = ∂y_b(2θ)/∂θ_k,
    Cov = χ²_red · (JᵀJ)⁻¹,

where f is the Bérar-Lelann factor (Bérar & Lelann, 1991, *J. Appl. Cryst.*
**24**, 1) and χ²_red is Σr²/(N−P), both over the data rows. y_b is linear in
its coefficients, so δy_b = g·δθ to first order and Cov(δy_b) = g Cov(θ) gᵀ.
Cov is the inverse of the *whole* normal matrix, so the background block is
marginal over every other free column, Pawley intensities included.

**Which rows.** ``data_rows_only=False`` keeps every row of J, the P-spline's
penalty rows (Eilers & Marx, 1996, *Stat. Sci.* **11**, 89) and the Pawley
restraint rows among them: the GUI's band on a fit without Pawley intensities.
``data_rows_only=True`` keeps the data rows alone. The penalty is a prior on
smoothness and not a measurement, and kept it hides a fallen P-spline: 3.6 %
on a curve 85 % low (WP-2368 § Part A). The data-only number is the spread the
data allow the curve without that prior, scaled by χ²_red and f as every
esd is. Where those are near 1, for an unpenalised background, it is how far
the curve would move over a refit to fresh counting noise; for a P-spline it
is larger than a refit's spread, since the refit keeps the prior.
**It is not a check that the curve is right**: a background the data fix
in the wrong place reads small (GSAS-II's PbSO₄ X-ray tutorial pattern, 16-17 %
low at 4.5-6.3 % of the observed intensity with a Chebyshev background), and
so does one too stiff to follow the data.

**Absent rather than small.** A channel that a direction the data do not fix
reaches has no esd. Two cases: a column with no gradient that moves the curve
there (1/d = 0), and a combination the covariance's cut discards
(:func:`~.statistics.discarded_directions`), tested per channel by
:func:`~.statistics.estimable`, since y_b(2θ) is a linear function of the
columns. ``undetermined`` marks those channels. The GUI keeps its own rule,
reported as ``column_unmeasured``: any such column, and the whole band is
absent. Neither rule contains the other, since a combination the cut
discards can pass the column test.

g is a central difference of ``CompiledModel.background`` through the
table's decode, taken only on columns whose reach
(``ParameterTable.column_reach``) touches the background; every other column
has g = 0. The background is linear in its coefficients, so the difference
is exact there to rounding, and a hump component's position and width take
an ordinary second-order difference.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..model import rows as row_layout
from . import lapack
from .statistics import (
    berar_lelann_factor,
    count_free_parameters,
    discarded_directions,
    equilibrated_eigen,
    estimable,
    normal_factors,
)


@dataclass(frozen=True, eq=False)
class CurveEsd:
    """:func:`background_esd`'s answer and the facts beside it."""

    #: σ_b at every fitted channel, ``None`` where ``absent`` says why
    esd: np.ndarray | None
    #: per channel, ``True`` where a direction the data do not fix reaches it
    undetermined: np.ndarray | None
    #: ``"no free background term"``, or ``None`` where ``esd`` is measured
    absent: str | None
    #: a column moving the curve is gradient-free or touched by a discarded
    #: direction: the GUI band's whole-band rule
    column_unmeasured: bool
    chi2_red: float | None
    factor: float | None
    #: P, the Pawley block included (``statistics.count_free_parameters``)
    n_free: int
    n_background_free: int


def background_columns(model, table) -> list[int]:
    """Indices of the free columns whose reach touches the background curve."""
    reach = table.column_reach()
    # the paths ``CompiledModel.background`` reads, never a prefix test: a
    # declared *peak* component is an ``extra_components`` path the curve does
    # not contain, and counting it would draw a zero band as a measured one
    reads = set(model.bkg_paths).union(*map(set, model.component_paths))
    return [k for k, p in enumerate(table.free_paths)
            if any(q in reads for q in reach.get(p, [p]))]


def background_esd(model, table, theta: np.ndarray, jac: np.ndarray,
                   resid: np.ndarray, *, data_rows_only: bool) -> CurveEsd:
    """σ_b at every fitted channel; the module docstring has the formula.

    ``theta`` is the solve's whole vector, a Pawley tail included, and
    ``jac``/``resid`` the residual's Jacobian and residual at it, every row.
    Raises ``np.linalg.LinAlgError`` where the eigensolve fails, as the
    covariance would.
    """
    free = list(table.free_paths)
    touches = background_columns(model, table)
    if not touches:
        return CurveEsd(None, None, "no free background term", False, None,
                        None, count_free_parameters(model, table), 0)

    theta = np.asarray(theta, dtype=np.float64)
    jac = np.asarray(jac, dtype=np.float64)
    resid = np.asarray(resid, dtype=np.float64)
    n_table = len(free)
    n_data = row_layout.layout(model)[0].n
    data = resid[:n_data]
    if data_rows_only:
        jac = jac[:n_data]
    # one eigensolve for the inverse and the discard test below (WP-2315)
    eigen = equilibrated_eigen(jac)
    k, inv_d, chi2_red = normal_factors(jac, data, jac.shape[1], eigen=eigen)
    factor = berar_lelann_factor(data)

    from .least_squares import fd_step

    # g, one column per free parameter reaching the background
    g = np.zeros((n_data, len(touches)), dtype=np.float64)
    for c, col in enumerate(touches):
        h = fd_step(float(theta[col]))
        up, dn = theta[:n_table].copy(), theta[:n_table].copy()
        up[col] += h
        dn[col] -= h
        g[:, c] = (np.asarray(model.background(table.decode(up)), dtype=np.float64)
                   - np.asarray(model.background(table.decode(dn)), dtype=np.float64)
                   ) / (2.0 * h)
    scales = inv_d[touches]
    moves = np.any(g != 0.0, axis=0)
    dead = (scales == 0.0) & moves
    # a column on a direction the covariance discards has no esd either
    # (WP-2219, ``least_squares._guarded_covariance``)
    _, discarded, basis = discarded_directions(jac, basis=True, eigen=eigen)
    gone = set(discarded.tolist()) & {k for k, m in zip(touches, moves, strict=True) if m}
    a = g * scales  # g·diag(1/d)
    kb = k[np.ix_(touches, touches)]
    var = lapack.quadratic_forms(a, kb)
    undetermined = np.any(g[:, dead] != 0.0, axis=1)
    if basis.shape[1]:
        # ‖Bᵀc‖² is in the units of K before χ² (``discarded_directions``),
        # and ``var`` carries χ²_red: put the lost half in the same unit
        lost = basis[touches] * np.sqrt(chi2_red)
        cov = kb * np.outer(scales, scales)
        reached = np.any(g != 0.0, axis=1)
        undetermined |= reached & ~estimable(g, cov, lost)
    esd = factor * np.sqrt(np.maximum(var, 0.0))
    return CurveEsd(esd, undetermined, None, bool(dead.any() or gone),
                    chi2_red, factor, count_free_parameters(model, table),
                    len(touches))
