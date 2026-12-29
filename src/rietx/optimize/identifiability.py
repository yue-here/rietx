"""Parameter-space identifiability evidence off the final Jacobian (WP-1056).

Three measurements screened at fit time onto
:class:`~rietx.schemas.results.Identifiability` (the Jacobian is never
serialized, so anything read off it is measured here or lost):

* :func:`top_correlations` — the worst |ρ| pairs with their paths, from the
  same correlation matrix the ``HIGH_CORRELATION`` guard reads, in the same
  ``check_guards`` call, so a fired guard and the quoted evidence can never
  disagree.
* :func:`soft_modes` — the softest eigenvectors of the unit-column normal
  matrix, the object Watkin (2008, J. Appl. Cryst. 41, 491, §3.8) shows the
  pairwise table cannot see.  The covariance these describe is **undamped**:
  both drivers evaluate the returned Jacobian at the accepted solution, never
  inside a damped step (Watkin's Marquardt-λ caveat; asserted by test against
  a fresh evaluation at ``outcome.theta``).
* :func:`exchangeability_scan` — for each *held* candidate in
  :data:`EXCHANGE_CANDIDATE_GLOBS`, the block projection R² of its column
  onto the fitted span, with the partner loadings that name who absorbs it.
  Prince (*Mathematical Techniques in Crystallography and Materials Science*,
  3rd ed., ch. 8) is the textbook statement of why the fitted state cannot
  show this by itself: omitting a correlated variable leaves no bias, only
  survivor esds whose "apparent precision will be illusory".

**The measured fact that shapes the whole design** (spike, 2026-08-12, WP-1056
handover): projection R² is a property of the design matrix over the sampled
range, *not* of the fit.  On the E2 fixture (planted −0.02 mm displacement,
never freed, absorbed by a compensating zero_shift at 128 σ) and on its clean
reference (zero_shift at 1.6 σ from 0) the held-displacement R² is 0.999945
on **both**.  So this module reports numbers only, and
:mod:`rietx.report`, where the nulls are known, puts the partner's distance
from its null beside the R².  Neither passes a verdict.

The scan's extra cost is one Jacobian evaluation at the converged point
(candidates freed all at once, never one at a time), on the numpy reference
path whatever backend ran the fit — an evaluate-only measurement, and the
conformance matrix pins the backends to per-column agreement anyway.
"""

from __future__ import annotations

import fnmatch

import numpy as np

from ..crystallography.symmetry import _order_with_ties
from ..schemas.results import CorrelationPair, ExchangeRow, SoftMode
from . import lapack
from .statistics import (
    FD_COLUMN_ERROR,
    _is_blocked,
    block_projection_r2,
    column_norms,
)

#: how many worst-|ρ| pairs the carrier keeps — a size cap, not a judgment
#: threshold
TOP_CORRELATIONS_K = 5

#: how many of the softest modes the carrier keeps.  A listing cap: a mode left
#: out has a larger eigenvalue than the last one listed, and there are as many
#: modes as free parameters with a nonzero column
SOFT_MODES_K = 3

#: eigenvector components below this magnitude are omitted from a mode's
#: ``loadings`` — display floor for a unit vector.  The share left out is
#: 1 − Σ loading², which a reader has.  ``RefinementResult.for_pattern`` keeps
#: or drops a mode by its listed loadings, so there the floor decides
SOFT_MODE_MIN_LOADING = 0.10

#: partner loadings below this magnitude are omitted from an exchange row.  It
#: also decides whom the report may name as the partner, and which rows the
#: summary's cell deliverable prints
EXCHANGE_MIN_LOADING = 0.05

#: The held-parameter families the scan projects — the aberration and scale
#: families the Layer-2 template map names (zero, displacement, transparency,
#: cell; scale, biso; the instrument-profile terms).  A held path outside
#: these families has no template the report could hand an agent, so a row
#: for it would be a number with no reading.  Locked, tied and
#: ``mode_fixed``-held paths are excluded by the scan itself: a mode-fixed
#: path (Le Bail/Pawley scale, atoms) is held because the mode's own
#: intensity machinery replaces it, and that machinery lives outside θ where
#: the projection cannot see it — its row would show a low R²
#: on a designed-in degeneracy, the confident wrong singleton this WP
#: exists to prevent.  Pinned by test.
EXCHANGE_CANDIDATE_GLOBS = [
    "instrument.zero_shift",
    "instrument.geometry.sample_displacement",
    "instrument.geometry.sample_transparency",
    "instrument.geometry.capillary_offset_along_beam",
    "instrument.geometry.capillary_offset_across_beam",
    "phases.*.cell.*",
    "phases.*.scale",
    "phases.*.atoms.*.biso",
    "instrument.profile.u",
    "instrument.profile.v",
    "instrument.profile.w",
    "instrument.profile.x",
    "instrument.profile.y",
]

#: Parameters whose *identity value* is a physically meaningful null: the
#: aberration corrections, exactly zero when the instrument is ideal.  The
#: report's ``partner_significance`` needs a null to ask "is the fitted
#: partner significantly away from it" — a partner without one (a cell edge,
#: a scale) has no such significance, and its row reports ``None``.  Kept
#: beside the family list so the two cannot drift apart.
NULL_IDENTITY: dict[str, float] = {
    "instrument.zero_shift": 0.0,
    "instrument.geometry.sample_displacement": 0.0,
    "instrument.geometry.sample_transparency": 0.0,
    # eq (4)'s pair: zero exactly when the capillary is on the 2θ circle's
    # centre, which is the aberration's own null — and the reason they belong
    # here is the trio {1, sin2θ, cos2θ} they form with the zero shift, which
    # is what a capillary fit has to separate and this scan is for
    "instrument.geometry.capillary_offset_along_beam": 0.0,
    "instrument.geometry.capillary_offset_across_beam": 0.0,
}


def _column_accuracy() -> float:
    """The relative accuracy of a Jacobian column, the error
    :func:`~.statistics.resolved_correlation` rests its cut on."""
    from .least_squares import FD_STEP

    return FD_COLUMN_ERROR * FD_STEP


def top_correlations(correlation: np.ndarray, free_paths: list[str],
                     k: int = TOP_CORRELATIONS_K) -> list[CorrelationPair]:
    """The ``k`` worst |ρ| pairs, worst first, keyed by path.

    ``correlation`` is the matrix the ``HIGH_CORRELATION`` guard thresholds:
    the solver's final one (normalised on the raw diagonal, so every guard
    threshold means what it says — see ``covariance_estimates``), with any
    direction the Jacobian cannot resolve projected out by
    :func:`~.statistics.resolved_correlation`, in a joint fit too, so its
    resolved pairs can differ from the solver's.  A ``nan`` pair is one whose ρ
    the data does not determine (:func:`~.statistics.resolved_correlation`)
    and is not quoted.

    **Equal |ρ| come out in (i, j) order**, and |ρ| = 1 ties are common.
    Equal is to the Jacobian's accuracy (:func:`_column_accuracy`): two
    histograms of one specimen carry one ρ each, and their last digits
    differ (WP-2018).  The pairs are read in array time (WP-2356, at a joint
    fit's thousands of free paths): every pair within ``k`` such steps of the
    ``k``-th is kept before the cut, and the flat upper-triangle index orders
    the ties.
    """
    corr = np.asarray(correlation)
    n = len(free_paths)
    # a flat index is decoded with stride n below, so fewer columns than
    # paths would name the wrong pairs rather than fail
    if corr.ndim != 2 or corr.shape[0] != n or corr.shape[1] < n or n < 2 or k < 1:
        return []
    tol = _column_accuracy()
    mag = np.abs(corr[:n, :n].astype(np.float64))
    flat = np.flatnonzero(np.triu(np.isfinite(mag), 1))    # row-major: (i, j)
    vals = mag.ravel()[flat]
    if len(vals) > k:
        kth = np.partition(vals, len(vals) - k)[len(vals) - k]
        tied = np.flatnonzero(vals >= kth - k * tol)
        flat, vals = flat[tied], vals[tied]
    order = _order_with_ties(-vals, tol)[:k]
    out = []
    for f in flat[order]:
        i, j = divmod(int(f), n)
        out.append(CorrelationPair(path_a=free_paths[i], path_b=free_paths[j],
                                   rho=float(corr[i, j])))
    return out


def soft_modes(jac: np.ndarray, free_paths: list[str],
               k: int = SOFT_MODES_K,
               min_loading: float = SOFT_MODE_MIN_LOADING) -> list[SoftMode]:
    """The ``k`` softest modes of the unit-column normal matrix.

    Columns are normalised to unit length before forming ĴᵀĴ, so an
    eigenvalue is dimensionless and independent of every parameter transform:
    for a pair it is 1 − |ρ|, and 0 is exact degeneracy.  Zero-norm columns
    (a parameter with no leverage at this state) are dropped rather than
    carried as spurious null directions.  The eigenvector sign is
    canonicalised (largest component positive) so serialized loadings are
    stable run to run.  A pair's mode loads ±0.7071 on both, equal to
    rounding, so the first of the components that share the largest size to
    :func:`_column_accuracy` is the one made positive (WP-2018).

    A joint fit's :class:`~rietx.optimize.blocked.BlockJacobian` (WP-1325) is
    read block by block, never made dense: its columns are normalised in
    every block, and the Gram is the blocks' products scattered onto θ's
    columns, the matrix the dense branch forms (WP-2028, the joint screens).
    """
    if _is_blocked(jac):
        from .blocked import column_norms as blocked_column_norms

        if jac.shape[1] != len(free_paths):
            return []
        norms = blocked_column_norms(jac)
        keep = np.nonzero(norms > 0.0)[0]
        if len(keep) < 2:
            return []
        unit = np.zeros(jac.shape[1], dtype=np.float64)
        unit[keep] = 1.0 / norms[keep]
        full, _ = jac.scaled_columns(unit).normal_equations(
            np.zeros(jac.shape[0], dtype=np.float64))
        gram = full[np.ix_(keep, keep)]
    else:
        J = np.asarray(jac, dtype=np.float64)
        if J.ndim != 2 or J.shape[1] != len(free_paths):
            return []
        # a tiny column is live, and squaring it would call it zero (WP-1463)
        norms = column_norms(J)
        keep = np.nonzero(norms > 0.0)[0]
        if len(keep) < 2:
            return []
        Jn = J[:, keep] / norms[keep]
        gram = lapack.gram(Jn.T)
    gram = 0.5 * (gram + gram.T)
    eigvals, eigvecs = lapack.eigh(gram)
    out = []
    for m in range(min(k, len(keep))):
        vec = eigvecs[:, m]
        size = np.abs(vec)
        if vec[np.argmax(size >= size.max() - _column_accuracy())] < 0:
            vec = -vec
        loadings = {free_paths[keep[i]]: float(vec[i])
                    for i in range(len(keep)) if abs(vec[i]) >= min_loading}
        out.append(SoftMode(eigenvalue=float(max(eigvals[m], 0.0)),
                            loadings=loadings))
    return out


def _without_intensity_block(J: np.ndarray, n_table: int,
                             cols: list[int]) -> np.ndarray:
    """Columns ``cols`` of a Pawley Jacobian, less their projection on the
    intensity block (every column from ``n_table`` on).

    The block is banded, each intensity reaching only its own peak's window,
    so its normal matrix is factored sparse; a dense least squares on
    1 668 columns (11-BM NAC) would cost more than the solve's last step.
    The restraint rows are part of the block's columns, as in the solve.
    They do not reach a split between two phases' coincident lines, which
    carries no rows, nor a phase given none for the stage; a split near
    exact coincidence leaves the matrix near-singular there, and only an
    exactly singular one falls back to the dense least squares.
    """
    import scipy.sparse as sp
    from scipy.sparse.linalg import splu

    block = sp.csc_matrix(J[:, n_table:])
    C = J[:, cols]
    rhs = np.asarray(block.T @ C)
    try:
        beta = splu((block.T @ block).tocsc()).solve(rhs)
    except RuntimeError:                      # an exactly singular block
        beta, *_ = lapack.lstsq(block.toarray(), C, rcond=None)
    return C - np.asarray(block @ beta)


def exchangeability_scan(model, table) -> list[ExchangeRow]:
    """Project every held candidate's column onto the fitted span.

    One evaluate-only Jacobian at the converged values with all candidates
    freed at once: vary flags do not enter :func:`compile_model`, so the
    stage's compiled model serves as is, and frozen-per-stage discreteness is
    untouched because nothing is refined (the candidates are freed on the
    live table and restored under ``finally`` — the solve is over and the
    vary set is about to be rebuilt by the next stage anyway, but a scan must
    not be the thing that leaves state behind).  A candidate whose analytic
    column is unsupported falls back per column inside ``_make_jacobian``,
    which is the FD fallback the WP names.

    **In Pawley mode the fitted span includes the intensity block** (WP-2062).
    θ is ``[table | per-hkl intensities]``, so the Jacobian is evaluated at
    the converged intensities too, and each candidate is projected onto the
    free table columns *and* every intensity column, the span the solve
    actually moved in.  A candidate the intensities can imitate (a profile
    width against a block that rescales every peak) reads a high R²
    there, rightly.  ``partners`` names table paths only: an intensity
    column has no path, and its loading is a nuisance the projection absorbs.

    **Where free columns are one to rounding, the loadings are the
    minimum-norm split between them and no measurement** (WP-2018).  The
    columns' sum is what the data fix, and the least squares shares it evenly.
    R² does not depend on the split.
    """
    from ..refine import mode_fixed_path
    from .least_squares import _make_jacobian

    free_before = list(table.free_paths)
    pawley = model.pawley
    if not free_before and pawley is None:
        return []
    # an hkl phase (PONKCS) compiles as "rietveld" with a held |F|² table;
    # its force-fix is the "extracted" one (``schemas.common.phase_modes``)
    pmodes = tuple("extracted" if getattr(cp, "f2_table", None) is not None
                   else cp.mode for cp in model.phases)
    candidates = [
        e.path for e in table.entries
        if not e.vary and e.tie is None and not e.locked
        and not mode_fixed_path(e.path, pmodes)
        and any(fnmatch.fnmatchcase(e.path, g)
                for g in EXCHANGE_CANDIDATE_GLOBS)
    ]
    if not candidates:
        return []
    # a row the caller fixed (its setting ``False``, WP-2341) is the held row
    # the scan is about, and ``set_vary`` declines it, so its hold is lifted
    # for this one evaluation and put back below
    lifted = table._lift_holds(set(candidates))
    try:
        # the paths ``set_vary`` **took**, never the ones it was offered.  It
        # declines a row for reasons this list cannot enumerate and should not
        # try to: a wavelength the free cell makes degenerate, and whatever is
        # added next.  Asking for the requested set back is an index error on
        # the first one it declines, which is what a held cell produced.
        candidates = table.set_vary(candidates, True)
        if not candidates:
            return []
        paths = list(table.free_paths)
        x = table.x0()
        if pawley is not None:
            x = np.concatenate([x, model.pawley_x0()])
        J = np.asarray(_make_jacobian(model, table)(x))
        free_idx = [paths.index(p) for p in free_before]
        cand_idx = [paths.index(c) for c in candidates]
        f_norms = column_norms(J[:, free_idx])
        if pawley is None:
            Jt, t_free, t_cand = J, free_idx, cand_idx
        else:
            # the intensity block, projected out of every column the scan
            # reads (Frisch-Waugh): the regression on the whole fitted span
            # is then the regression of what is left on the free table columns
            Jt = _without_intensity_block(J, len(paths), free_idx + cand_idx)
            t_free = list(range(len(free_idx)))
            t_cand = list(range(len(free_idx), len(free_idx) + len(cand_idx)))
        targets = [(t_cand[i], c) for i, c in enumerate(candidates)]
        # a non-finite target is skipped, as ``block_projection_r2`` skips one
        r2 = (block_projection_r2(Jt, t_free, targets) if t_free
              else {c: 0.0 for (j, c) in targets
                    if np.any(Jt[:, j]) and np.all(np.isfinite(Jt[:, j]))})
        if pawley is not None:
            # R² on the whole span = 1 − (1 − R²_left)·|left|²/|column|²
            left = column_norms(Jt[:, t_cand]) ** 2
            whole = column_norms(J[:, cand_idx]) ** 2
            r2 = {c: float(1.0 - (1.0 - r2[c]) * left[i] / whole[i])
                  for i, c in enumerate(candidates)
                  if c in r2 and np.isfinite(whole[i]) and whole[i] > 0
                  and np.isfinite(left[i])}
        # a zero-norm or non-finite column carries no information either way,
        # and is kept out of the solve: one nan right-hand side can poison
        # LAPACK's scaling of all of them
        kept = [i for i, c in enumerate(candidates) if c in r2]
        if t_free and kept:
            # every candidate against one factorisation of the fitted span
            # (WP-2356): the same β per column as one solve each, to rounding.
            # Each column is divided by its own whole norm, and a direction
            # is cut where ``resolved_correlation`` cuts it, at a singular
            # value of √p times a column's accuracy (p columns).  Two absent
            # phases' scales are one column to rounding, and the split between
            # them was partners of ±7 or none by a start's last digit (WP-2018).
            # The norm is the one before a Pawley block is projected out, so a
            # small column is scaled up and one the block absorbs is not
            span = Jt[:, t_free] / np.where(f_norms > 0.0, f_norms, 1.0)
            longest = np.sqrt(max(lapack.eigvalsh(lapack.gram(span.T))[-1], 0.0))
            cut = np.sqrt(len(t_free)) * _column_accuracy()
            betas, *_ = lapack.lstsq(
                span, Jt[:, [t_cand[i] for i in kept]],
                rcond=cut / longest if longest > cut else 1.0)
        # ``block_projection_r2`` keeps a tiny target column (WP-1463), so its
        # norm must not square to zero here either, or the loading divides by 0
        rows = []
        for col, i in enumerate(kept):
            c = candidates[i]
            partners = {}
            if t_free:
                c_norm = float(column_norms(J[:, cand_idx[i]][:, None])[0])
                loading = betas[:, col] / c_norm
                partners = {free_before[k]: float(loading[k])
                            for k in range(len(free_before))
                            if abs(loading[k]) >= EXCHANGE_MIN_LOADING}
            rows.append(ExchangeRow(held=c, r2=r2[c], partners=partners))
        return rows
    finally:
        table.set_vary(candidates, False)
        table._restore_holds(lifted)
