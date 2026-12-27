"""Layer-1 March-Dollase preferred-orientation diagnostic.

Per-region shape attribution (:mod:`.layer1`) sees *where* the intensities are
wrong; it cannot see the *hkl-direction* pattern that betrays texture, because a
March-Dollase bias is not a smooth function of 2θ — it depends on the angle
between each reflection and a preferred axis, which hops around with hkl.  This
module supplies that missing view.  Every low-index axis is tried at its own best
r, and the axes are ranked by how well each fits the pattern.

International Tables C § 2.3.3 describes the hand version: "The
preferred-orientation plane is selected by trial and error", refining each of
the first dozen allowed hkl in turn and taking the lowest R(Bragg).  It adds
that the plane found need not occur in the crystal's morphology.

Score
-----
The pattern is linear in the peak heights, so every trial is an exact solve on
one normal matrix, overlaps and σ included.  Beside the axis the trial frees
the two things an r = 1 refinement has already bent to hide the texture: the
phase scale and one overall temperature factor.  With χ² the pattern's own,

    r2 = (χ²_none − χ²_axis) / (χ²_none − χ²_free),

where *none* frees that pair alone, and *free* frees every height.  So ``r2``
reads "how much of what the heights are getting wrong does texture on this
axis explain".

**One axis is named only where it leads.**  Many axes fit alike, since platy
(r < 1) along one resembles needle-like (r > 1) along another.  The ranking
charges what a one-axis model leaves unexplained, SS = χ²_axis − χ²_free, as

    ΔBIC = n·ln(SS / SS_best)

(Schwarz 1978, *Ann. Statist.* **6**, 461, two models of equal size), n the
number of heights the data hold equally well, (ΣA_kk)²/ΣA_kk² (Kish 1965,
*Survey Sampling*).  A pattern carried by two strong lines counts as two.
``best_axis`` is filled when the next axis trails by
:data:`~.schemas.TEXTURE_DELTA_BIC` or more.  Otherwise ``candidates``
holds the ranking and no axis is named (WP-2004).

The leader answers to the same bar against no texture at all, with ln n
charged for its r.  Six to seventeen axes are tried, so on a few heights one
of them explains half of almost any misfit.  A host whose pores hold
scattering the model lacks scored r2 0.53 that way.

Deliberately independent of the maturity gate: strong uncorrected texture is a
*common cause* of an immature fit, so this diagnostic must still speak when
Layer 1 otherwise abstains.  Acting on it (freeing r on an axis) is the
strategy engine's decision.

Reference: Dollase (1986) J. Appl. Cryst. 19, 267.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache, partial

import numpy as np
from scipy import sparse
from scipy.linalg import solveh_banded
from scipy.optimize import minimize_scalar

from ..crystallography.lattice import reciprocal_metric_tensor
from ..crystallography.symmetry import reflection_orbits, resolve_group
from ..model.forward import CompiledModel
from ..model.preferred_orientation import cos2_alpha, march_term, orbit_layout
from ..optimize import lapack
from ..schemas.pattern import is_tof_model
from .schemas import (
    TEXTURE_DELTA_BIC,
    TEXTURE_MIN_REFLECTIONS,
    TEXTURE_MIN_STRENGTH,
    TextureAnalysis,
    TextureCandidate,
)
from .strain import _Drawn, drawn_phases

#: The widest March r searched per candidate axis, and its inverse the
#: narrowest: a plate or needle habit severe enough that a texture past it is
#: reported as "no r inside" the range rather than given a number.
_R_GRID_LIMIT = 4.0
#: How many r the search is read at, log-spaced.  They bracket the minimum,
#: which is then solved for.
_R_GRID_N = 121
_R_GRID = np.geomspace(1.0 / _R_GRID_LIMIT, _R_GRID_LIMIT, _R_GRID_N)

#: orbit members × r values evaluated in one block by :func:`_best_r`:
#: 2²¹ elements, 16 MB per array of that shape (a block holds a few), which
#: holds the whole grid for a pattern of up to ~17 000 orbit members
_BLOCK_ELEMENTS = 1 << 21

#: Ridge on the free heights' normal matrix, relative to its diagonal, so two
#: peaks drawn on top of each other stay solvable.  A numerical floor: the
#: gain is read at the undamped matrix, where a ridge ε costs O(ε²).
_FREE_RIDGE = 1e-10
#: Rows of one block of a product with the overlap matrix
_TILE_ROWS = 256
#: The points a polynomial in ln r goes through between two neighbours of a grid
#: r.  The March term's nearest singularity is π/3 off the real axis and the
#: interval 0.046 wide, so the error falls by 90 a point: rounding at eight
_NODES = 8


def _candidate_axes(max_index: int) -> list[tuple[int, int, int]]:
    """Distinct low-index reciprocal directions (gcd-reduced, sign-canonical).

    Symmetry-equivalent axes give identical templates and therefore identical
    scores; they are not deduplicated here (the caller reports the best-scoring
    representative), only collinear duplicates are.
    """
    seen: set[tuple[int, int, int]] = set()
    axes: list[tuple[int, int, int]] = []
    for h in range(-max_index, max_index + 1):
        for k in range(-max_index, max_index + 1):
            for lidx in range(-max_index, max_index + 1):
                if h == 0 and k == 0 and lidx == 0:
                    continue
                g = np.gcd.reduce([abs(h), abs(k), abs(lidx)])
                red = (h // g, k // g, lidx // g)
                # canonical sign: first non-zero component positive
                for comp in red:
                    if comp != 0:
                        if comp < 0:
                            red = (-red[0], -red[1], -red[2])
                        break
                if red not in seen:
                    seen.add(red)
                    axes.append(red)
    return axes


def _extracted_corrections(model: CompiledModel, values: dict[str, float]
                           ) -> list[tuple[np.ndarray, np.ndarray]]:
    """Per-phase (f, weight) arrays over the reflection list.

    ``f_k`` is the multiplicative intensity correction reflection k would need
    (Le Bail partition of the residual by calculated share, summed over emission
    lines; f_k = 1 where the fit is already right), and ``weight_k`` is its total
    calculated area — the importance the R² score weights by.  Reflections that
    never enter the fit window get weight 0.
    """
    bases = model.derivative_bases(values)
    net = model.y_obs - model.background(values)
    # total calculated Bragg intensity at every point (all phases, all lines)
    # every drawn component (WP-1343): a split phase's magnetic peaks are
    # rows of their own, and reflection k's correction sums over both
    n_phases = len(bases.planes)
    y_bragg = np.zeros_like(model.tt)
    for ip in range(n_phases):
        for rows, peaks in bases.component_entries(ip):
            for (il, k, i0, i1, omega, *_rest) in rows:
                y_bragg[i0:i1] += peaks[il][3][k] * omega

    out: list[tuple[np.ndarray, np.ndarray]] = []
    for ip in range(n_phases):
        n = len(model.phases[ip].reflections)
        num = np.zeros(n)
        den = np.zeros(n)
        for rows, peaks in bases.component_entries(ip):
            for (il, k, i0, i1, omega, *_rest) in rows:
                intensity = peaks[il][3][k]
                if intensity == 0.0:
                    continue
                denom = y_bragg[i0:i1]
                good = denom > 1e-12
                if not np.any(good):
                    continue
                share = intensity * omega[good] / denom[good]
                num[k] += float((share * net[i0:i1][good]).sum())
                den[k] += intensity * float(omega.sum())
        f = np.where(den > 0.0, num / np.where(den > 0.0, den, 1.0), 1.0)
        out.append((f, den))
    return out


class _Overlaps:
    """A peak-overlap matrix, filled only near its diagonal: the peaks stand in
    order of angle, and two of them overlap where they are close.  Products
    read a block of rows over the columns it reaches, each a dense product:
    a sparse one reads as many entries and runs on one thread (WP-1335).
    """

    def __init__(self, matrix: np.ndarray):
        self.matrix, self.tiles = matrix, []
        if not len(matrix):
            return
        filled = matrix != 0.0
        some = filled.any(axis=1)
        first = np.where(some, filled.argmax(axis=1), len(matrix))
        last = np.where(some, len(matrix) - filled[:, ::-1].argmax(axis=1), 0)
        for lo in range(0, len(matrix), _TILE_ROWS):
            rows = slice(lo, lo + _TILE_ROWS)
            a, z = int(first[rows].min()), int(last[rows].max())
            if a < z:
                self.tiles.append((rows, slice(a, z)))

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        out = np.zeros_like(x)
        for rows, cols in self.tiles:
            out[rows] = self.matrix[rows, cols] @ x[cols]
        return out

    def solve(self, rhs: np.ndarray, ridge: np.ndarray) -> np.ndarray:
        """The heights whose product is ``rhs``, with ``ridge`` on the diagonal,
        by a banded Cholesky factor; the general solve where that has none."""
        reach = max((max(rows.stop - 1 - cols.start, 0) for rows, cols in self.tiles),
                    default=0)
        reach = min(reach, max(len(rhs) - 1, 0))
        band = np.zeros((reach + 1, len(rhs)))
        for k in range(reach + 1):
            band[k, :len(rhs) - k] = np.diagonal(self.matrix, k)
        band[0] += ridge
        try:
            return solveh_banded(band, rhs, lower=True, overwrite_ab=True)
        except (np.linalg.LinAlgError, ValueError):
            return np.linalg.solve(self.matrix + np.diag(ridge), rhs)


class _Heights:
    """One phase's pattern as a quadratic in its peak heights.

    ``gain(p)`` is how far χ² falls, against no phase at all, when each
    reflection's drawn intensity is multiplied by ``p`` (one column a trial)
    and the scale and one temperature-factor shift are free beside it.
    """

    def __init__(self, drawn: _Drawn):
        ng = drawn.n_group
        matrix, rhs = drawn.heights()
        self.rhs = rhs + matrix @ drawn.start.amp
        self.matrix = _Overlaps(matrix)
        self.group = drawn.group
        # reflections at one position share one height, their factors' mean
        # weighted by the intensity each draws
        area = np.bincount(drawn.lay.k, drawn.intensity,
                           minlength=len(drawn.group))
        drawn_at = np.bincount(drawn.group, area, minlength=ng)
        self.weight = np.where(drawn_at[drawn.group] > 0.0, area, 1.0)
        self.total = np.bincount(drawn.group, self.weight, minlength=ng)
        s2 = np.zeros(ng)
        s2[drawn.group] = 1.0 / (4.0 * drawn.d ** 2)
        self.s2 = s2 - s2.mean()
        diag = np.diag(matrix)
        #: each height over its own esd, were the others known
        self.signal = np.sqrt(diag)
        self.n = float(diag.sum() ** 2 / (diag ** 2).sum()) if diag.any() else 0.0
        free = (self.matrix.solve(self.rhs, _FREE_RIDGE * np.where(diag > 0.0, diag, 1.0))
                if ng else self.rhs)
        self.free = float(2.0 * self.rhs @ free - free @ (self.matrix @ free))

    def _forms(self, p: np.ndarray) -> tuple[np.ndarray, ...]:
        """The heights ``p`` draws and their first temperature-factor shift, a
        column a trial, and the matrix's product with each."""
        q = np.zeros((len(self.total), p.shape[1]))
        np.add.at(q, self.group, p * self.weight[:, None])
        q /= self.total[:, None]
        t = q * self.s2[:, None]
        return q, t, self.matrix @ q, self.matrix @ t

    def gain(self, p: np.ndarray) -> np.ndarray:
        q, t, aq, at = self._forms(p)
        return _fall((q * aq).sum(0), (q * at).sum(0), (t * at).sum(0),
                     self.rhs @ q, self.rhs @ t)

    def gain_between(self, factor, lo: float, hi: float):
        """:meth:`gain` of ``factor([exp x])`` as a function of one x in
        [lo, hi], read off the quadratic forms of a polynomial through
        :data:`_NODES` Chebyshev points: no product with the matrix a trial.
        """
        nodes = np.cos(np.pi * (np.arange(_NODES) + 0.5) / _NODES)
        q, t, aq, at = self._forms(factor(np.exp(0.5 * (lo + hi + (hi - lo) * nodes))))
        qq, qt, tt = q.T @ aq, q.T @ at, t.T @ at
        bq, bt = self.rhs @ q, self.rhs @ t
        # the values at the nodes to Chebyshev coefficients (Trefethen 2013,
        # Approximation Theory and Approximation Practice, ch. 3)
        basis = np.polynomial.chebyshev.chebvander(nodes, _NODES - 1).T * (2.0 / _NODES)
        basis[0] *= 0.5

        def at_x(x: float) -> float:
            u = (2.0 * x - lo - hi) / (hi - lo)
            c = np.polynomial.chebyshev.chebvander(np.array([u]), _NODES - 1)[0] @ basis
            return float(_fall(c @ qq @ c, c @ qt @ c, c @ tt @ c, bq @ c, bt @ c))

        return at_x


def _fall(qq, qt, tt, bq, bt) -> np.ndarray:
    """The fall in χ² at the best scale and temperature-factor shift."""
    det = qq * tt - qt ** 2
    with np.errstate(divide="ignore", invalid="ignore"):
        two = det > 1e-9 * qq * tt
        scale = np.where(two, (bq * tt - bt * qt) / det, bq / qq)
        shift = np.where(two, (bt * qq - bq * qt) / det, 0.0)
        out = scale * bq + shift * bt
    # a negative scale would fit the anti-pattern equally well
    return np.where((scale > 0.0) & np.isfinite(out), out, 0.0)


def _best_r(heights: _Heights, factor, n_members: int) -> tuple[float | None, float]:
    """(r, gain) of one axis; r is ``None`` where the score still rises at an
    end of the range, so no r was found."""
    step = max(1, _BLOCK_ELEMENTS // max(n_members, 1))
    gains = np.concatenate([heights.gain(factor(_R_GRID[lo:lo + step]))
                            for lo in range(0, len(_R_GRID), step)])
    i = int(np.argmax(gains))
    if i in (0, len(_R_GRID) - 1):
        return None, float(gains[i])
    # off the grid, whose step would otherwise rank the axes
    lo, hi = np.log(_R_GRID[i - 1]), np.log(_R_GRID[i + 1])
    between = heights.gain_between(factor, lo, hi)
    best = minimize_scalar(lambda x: -between(x), method="bounded", bounds=(lo, hi))
    if -best.fun < gains[i]:
        return float(_R_GRID[i]), float(gains[i])
    return float(np.exp(best.x)), -float(best.fun)


def analyse_texture(model: CompiledModel, values: dict[str, float], *,
                    max_index: int = 2, min_weight_frac: float = 1e-3,
                    drawn: list[_Drawn] | None = None,
                    check: Callable[[], None] | None = None
                    ) -> list[TextureAnalysis]:
    """Rank the axes of a single-axis March-Dollase texture, one result per phase.

    Every distinct axis up to ``max_index`` is scored at its best-fit r
    (module docstring).  ``detected`` says there is texture: it requires the
    best axis's lead over no texture, the departure of its r from 1, and the
    reflection count all to clear the pinned thresholds.  ``best_axis`` says along which axis, and is
    ``None`` where several fit alike.  Rietveld mode only (Le Bail / Pawley
    intensities are empirical, so there is no calculated pattern to compare
    against): returns ``[]`` otherwise.  ``drawn`` is
    :func:`.strain.drawn_phases`'s answer for this model and these values,
    where the caller has it.  ``check`` runs before every phase and every
    axis, so a caller's stop is read between them.
    """
    # Empty on a model whose grid is not an angle, the boundary check
    # ``report.strain`` carries for the same reason: March-Dollase averages
    # over a reflection's symmetry orbit at the *measured* angle, and on a
    # time-of-flight bank every reflection shares one — the correction has a
    # different form there, not a different value, and ``compile_tof_model``
    # refuses a declared block outright.
    if model.mode != "rietveld" or is_tof_model(model):
        return []
    results: list[TextureAnalysis] = []
    if drawn is None:
        drawn = drawn_phases(model, values)
    for ip, phase in enumerate(model.phases):
        if check is not None:
            check()
        refl = phase.reflections
        heights = _Heights(drawn[ip])
        # a height the pattern hardly holds, weak or cut off by the range's
        # end, says nothing of texture
        held = heights.signal
        n_used = int((held > min_weight_frac * held.max(initial=0.0)).sum())
        if n_used < TEXTURE_MIN_REFLECTIONS:
            results.append(TextureAnalysis(phase_index=ip, n_reflections_used=n_used))
            continue
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        gstar = reciprocal_metric_tensor(*cell)
        # ``resolve_group``, not the bare ``spacegroup`` string: for a phase
        # carrying its own operation list that string is a *label* the tables
        # do not hold, and the list rides along on the frozen set for exactly
        # this (Q-17).  Found by the Ba₂FeSbSe₅ S3(a,b) acceptance fit, which
        # refined for 1268 s and then died in ``report()``.
        members, seg, counts = orbit_layout(reflection_orbits(
            resolve_group(refl.spacegroup, refl.operations), refl.hkl))

        average = sparse.csr_matrix(
            (1.0 / counts[seg], (seg, np.arange(len(seg)))),
            shape=(len(counts), len(seg)))

        # evaluated once per distinct cos²α, since an orbit repeats few
        # angles to an axis and the power is what the grid costs.  One axis is
        # read at every r before the next
        angles = lru_cache(maxsize=1)(lambda axis: np.unique(
            cos2_alpha(members, np.array(axis), gstar), return_inverse=True))

        def factor(axis, rs):
            cos2, member_of = angles(axis)
            term = march_term(cos2[:, None], np.asarray(rs)[None, :])
            return average @ term[member_of]

        none = heights.free - float(heights.gain(np.ones((len(refl), 1)))[0])
        floor = 1e-12 * max(heights.free, 1e-300)
        seen: list[np.ndarray] = []
        scored = []
        for axis in _candidate_axes(max_index):
            if check is not None:
                check()
            pattern = factor(axis, [_EQUIV_REF_R])[:, 0]
            if any(np.max(np.abs(pattern - p)) < 1e-9 for p in seen):
                continue                   # a symmetry-equivalent axis
            seen.append(pattern)
            r, gain = _best_r(heights, partial(factor, axis), len(seg))
            scored.append((max(heights.free - gain, floor), r, axis))
        scored.sort(key=lambda t: t[0])
        left = scored[0][0]
        candidates: list[TextureCandidate] = []
        for unexplained, r, axis in scored:
            candidates.append(TextureCandidate(
                axis=axis, march_coefficient=r,
                r2=1.0 - unexplained / none if none > floor else 0.0,
                delta_bic=heights.n * float(np.log(unexplained / left))))
            if candidates[-1].delta_bic >= TEXTURE_DELTA_BIC:
                break
        best = candidates[0]
        leads = (best.march_coefficient is not None
                 and (len(scored) == 1
                      or (len(candidates) == 2
                          and candidates[1].delta_bic >= TEXTURE_DELTA_BIC)))
        # an r past the range is further from 1 than any threshold
        strength = (np.inf if best.march_coefficient is None
                    else abs(best.march_coefficient - 1.0))
        # against no texture, ln n charged for the leader's r
        over_none = (heights.n * float(np.log(none / left)) - float(np.log(heights.n))
                     if none > left else -np.inf)
        results.append(TextureAnalysis(
            phase_index=ip,
            detected=bool(over_none >= TEXTURE_DELTA_BIC
                          and strength >= TEXTURE_MIN_STRENGTH),
            best_axis=best.axis if leads else None,
            march_coefficient=best.march_coefficient if leads else None,
            r2=best.r2, n_reflections_used=n_used, candidates=candidates))
    return results


#: reference r for the equivalence test — any r ≠ 1 distinguishes non-equivalent
#: axes (r = 1 makes every P ≡ 1); 0.5 gives a well-separated pattern.
_EQUIV_REF_R = 0.5


def _p_pattern(axis: tuple[int, int, int], gstar, members, seg, counts, r: float
               ) -> np.ndarray:
    term = march_term(cos2_alpha(members, np.array(axis), gstar), r)
    return np.bincount(seg, weights=term, minlength=len(counts)) / counts


def _equivalent(a: tuple[int, int, int], b: tuple[int, int, int], gstar,
                members, seg, counts, *, tol: float = 1e-9) -> bool:
    """Whether two axes give the same per-reflection March pattern.

    Compared by the *full* orbit-averaged P(r) pattern, not by ⟨cos²α⟩ — in a
    high-symmetry crystal ⟨cos²α⟩ is 1/3 for every reflection regardless of
    axis (the orbit samples all directions), yet the P patterns still differ
    because P averages a nonlinear function of the per-equivalent angle.
    Identical patterns are exactly what makes two axes indistinguishable here.
    """
    pa = _p_pattern(a, gstar, members, seg, counts, _EQUIV_REF_R)
    pb = _p_pattern(b, gstar, members, seg, counts, _EQUIV_REF_R)
    return bool(np.max(np.abs(pa - pb)) < tol)


# ------------------------------------------------------------ the order screen
# WP-1974 tasks 1-2: the spherical-harmonics order the misfit needs, scored on
# the same f_k and w_k as the axis.  A measurement hook: nothing in the report
# calls it yet, so no default output moves.  Which numbers would make it
# suggest an order is the gated Layer-2 action of the WP's task 3.


#: A design column counts towards the order screen's rank when its singular
#: value, on weight-centred columns scaled to the unit norm of their
#: *unpartitioned* values, is above this (absolute, since the scaling already
#: makes it a surviving fraction for a column orthogonal to the rest;
#: collinearity among visible terms also makes small ones).  ``tests/test_texture.py`` records the gap it
#: sits in over six Laue classes and a short-range P -1 phase at orders 2-8:
#: dropped columns at roundoff (1e-15 on arm64, above 1e-14 on one Linux
#: py3.14 leg), kept ones at least 2e-4, so any value from 1e-12 to 1e-4 gives
#: the same ranks there.  With no gap the tolerance decides.
_ORDER_RANK_TOL = 1e-8


@dataclass(frozen=True)
class _OrderFit:
    """One order's weighted linear solve on a phase's extracted corrections."""

    order: int
    n_terms: int
    rank: int                       # terms the partition leaves resolvable
    r2: float                       # same baseline as the axis score's
    names: tuple[str, ...]
    visibility: tuple[float, ...]   # ‖M·K_t‖_w / ‖K_t‖_w, centred
    coefficients: tuple[float, ...]  # C_t, in the block's own units; NaN when a = 0
    rms_p: float                    # weighted rms of P − 1 at the reflections
    min_kept_sv: float              # the rank gap, each side of _ORDER_RANK_TOL
    max_dropped_sv: float


@dataclass(frozen=True)
class _OrderStep:
    """The nested comparison of one order against the order below it.

    ``p_value`` is not calibrated: w_k are calculated areas, inverse variances
    only under counting noise, and the residual is mostly systematic.  NaN
    wherever a number was not measured.
    """

    order: int
    added_rank: int
    delta_r2: float
    f_stat: float
    p_value: float
    delta_bic: float                # n·ln(SS_hi/SS_lo) + Δp·ln n; < 0 favours hi
    delta_bic_vs_axis: float        # against the best axis; NaN when none was scored


@dataclass(frozen=True)
class _OrderScreen:
    phase_index: int
    n_reflections_used: int
    n_effective: float              # Kish: (Σw)²/Σw², beside the n the BIC charges
    axis: tuple[int, int, int] | None
    axis_r: float | None            # r polished on the best axis, not the grid's
    axis_r2: float | None           # at axis_r; the steps' ΔBIC vs axis reads this
    fits: tuple[_OrderFit, ...]
    steps: tuple[_OrderStep, ...]


def _partitioned(model: CompiledModel, values: dict[str, float], ip: int,
                 multipliers: np.ndarray) -> np.ndarray:
    """Phase ip's extraction applied to a pattern of its own peaks times g.

    ``multipliers`` is (n_reflections, m).  Column j of the answer is what
    :func:`_extracted_corrections` would read off a net intensity built from
    phase ip's calculated peaks, reflection k scaled by g_kj, partitioned over
    every phase's calculated pattern as the extraction does.  The extraction is
    linear in the net, so this is M·g, M the partition operator: a texture term
    whose values the partition averages away (hkl and khl at one position with
    opposite signs) comes back near zero here.
    """
    bases = model.derivative_bases(values)
    y_bragg = np.zeros_like(model.tt)
    for jp in range(len(bases.planes)):
        for rows, peaks in bases.component_entries(jp):
            for (il, k, i0, i1, omega, *_rest) in rows:
                y_bragg[i0:i1] += peaks[il][3][k] * omega
    g = np.asarray(multipliers, dtype=np.float64)
    net = np.zeros((len(model.tt), g.shape[1]))
    for rows, peaks in bases.component_entries(ip):
        for (il, k, i0, i1, omega, *_rest) in rows:
            net[i0:i1] += (peaks[il][3][k] * omega)[:, None] * g[k][None, :]
    num = np.zeros_like(g)
    den = np.zeros(g.shape[0])
    for rows, peaks in bases.component_entries(ip):
        for (il, k, i0, i1, omega, *_rest) in rows:
            intensity = peaks[il][3][k]
            if intensity == 0.0:
                continue
            denom = y_bragg[i0:i1]
            good = denom > 1e-12
            if not np.any(good):
                continue
            share = intensity * omega[good] / denom[good]
            num[k] += share @ net[i0:i1][good]
            den[k] += intensity * float(omega.sum())
    return np.where(den[:, None] > 0.0, num / np.where(den > 0.0, den, 1.0)[:, None], 0.0)


def _weighted_fit(f: np.ndarray, w: np.ndarray, design: np.ndarray, scale: np.ndarray
                  ) -> tuple[float, int, np.ndarray, float, float, float]:
    """(SS, rank, b, a, min kept sv, max dropped sv) of f ≈ a + design·b, weights w.

    The columns are weight-centred, so a is the free scale, and divided by
    ``scale`` before the rank is read, so for a column orthogonal to the rest
    its singular value is its surviving fraction.
    """
    sw = np.sqrt(w)
    W = float(w.sum())
    fbar = float((w * f).sum() / W)
    y = sw * (f - fbar)
    nan = float("nan")
    if design.shape[1] == 0:
        return float(y @ y), 0, np.zeros(0), fbar, nan, nan
    centre = (w @ design) / W
    x = sw[:, None] * (design - centre[None, :]) / scale[None, :]
    u, sv, vt = lapack.svd(x, full_matrices=False)
    keep = sv > _ORDER_RANK_TOL
    coef = vt[keep].T @ ((u[:, keep].T @ y) / sv[keep])
    resid = y - x @ coef
    b = coef / scale
    # a design wider than tall has columns beyond the singular values: zero
    dropped = np.concatenate([sv[~keep], np.zeros(max(design.shape[1] - len(sv), 0))])
    return (float(resid @ resid), int(keep.sum()), b, fbar - float(centre @ b),
            float(sv[keep].min()) if keep.any() else nan,
            float(dropped.max()) if dropped.size else nan)


def _order_screen(model: CompiledModel, values: dict[str, float], *,
                  orders: tuple[int, ...] = (2, 4, 6, 8), max_index: int = 2,
                  min_weight_frac: float = 1e-3) -> list[_OrderScreen]:
    """The per-order solve and the nested comparison, per phase (WP-1974).

    For each even order L the extracted corrections are fitted as
    f_k ≈ a + Σ_t b_t·(M·w_l K_t)_k, every term of the Laue class from l = 2
    to L, M the extraction's own partition (:func:`_partitioned`) and w_l the
    geometry's term weight; C_t = b_t/a.  Linear, so one solve per order, and
    its R² has the axis score's baseline (the weighted mean), so the two
    compare directly.  Each order is compared with the one below by the F
    statistic and ΔBIC on the rank it adds, and with the best March-Dollase
    axis by ΔBIC at one shape parameter.  The basis is the symmetrised
    spherical-harmonics expansion of the orientation distribution, one term
    per Laue-allowed harmonic (Von Dreele 1997, J. Appl. Cryst. 30, 517) and
    ΔBIC = n·ln(SS_hi/SS_lo) + Δp·ln n (negative favours the higher order), the
    Bayesian information criterion of Schwarz (1978, Ann. Statist. 6, 461).
    The axis's r is polished off the
    axis screen's grid (a bounded solve in ln r between the grid's neighbours
    of its best r), since the order solve is exact and the grid's step would
    otherwise charge the axis its quantisation: on a −3m1 specimen built with
    r = 0.8 the grid made order 4 win by ΔBIC −16.7 (PR #1604 review).  The
    search over axes is not charged, which leans towards the axis; the axis
    screen's own r and R² (:func:`analyse_texture`) are read off the pattern
    and not off these corrections, so they are not this fit's.  Measures,
    decides nothing.

    Three limits a consumer inherits.  The p-values are not calibrated
    (:class:`_OrderStep`).  The BIC charges n, the live reflection count, which
    can sit well above the Kish count beside it.  And the constant a stands for
    the other phases' share of an overlapped reflection, 1 − (M·1)_k, which
    holds where they fit and a = 1: on overlapped peaks of a multi-phase
    pattern whose scale absorbed the mean texture the screen carries a bias of
    (a − 1)(M·1 − 1), as does the axis score.  ``max_index`` and
    ``min_weight_frac`` are the axis screen's, so both read the same
    reflections against the same axes.
    """
    from scipy.stats import f as f_dist

    from ..crystallography.spherical_harmonics import texture_basis
    from ..model.preferred_orientation import (
        TEXTURE_SAMPLE_PSI_DEG,
        texture_term_weights,
    )

    orders = tuple(orders)
    if not orders or list(orders) != sorted(set(orders)) or any(
            o < 2 or o % 2 for o in orders):
        raise ValueError(f"orders {orders}: even, at least 2, strictly ascending")
    if model.mode != "rietveld":
        return []
    nan = float("nan")
    axes = {r.phase_index: r for r in analyse_texture(
        model, values, max_index=max_index, min_weight_frac=min_weight_frac)}
    corrections = _extracted_corrections(model, values)
    psi = TEXTURE_SAMPLE_PSI_DEG[model.geometry_kind]
    out: list[_OrderScreen] = []
    for ip, (f, w) in enumerate(corrections):
        live = w > min_weight_frac * (w.max() if w.size and w.max() > 0 else 1.0)
        n = int(live.sum())
        tex = axes.get(ip)
        scored = tex is not None and bool(tex.candidates)
        if n < 2:
            out.append(_OrderScreen(phase_index=ip, n_reflections_used=n, n_effective=0.0,
                                    axis=None, axis_r=None, axis_r2=None, fits=(),
                                    steps=()))
            continue
        refl = model.phases[ip].reflections
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        group = resolve_group(refl.spacegroup, refl.operations)
        wl = w[live]
        fl = f[live]
        W = float(wl.sum())
        base = float((wl * (fl - (wl * fl).sum() / W) ** 2).sum())
        # The highest order's terms hold every lower order's as a prefix
        # (``texture_basis`` builds l = 2 up), so one partition serves all.
        top = texture_basis(group, orders[-1], cell)
        top_w = texture_term_weights([t.degree for t in top.terms], psi)
        raw_all = (top.at_reflections(refl.hkl, cell) * top_w[None, :]
                   if top.names else np.zeros((len(f), 0)))
        part_all = _partitioned(model, values, ip, raw_all)[live]
        rawl_all = raw_all[live]
        fits: list[_OrderFit] = []
        ss: dict[int, tuple[float, int]] = {}
        for order in orders:
            names = texture_basis(group, order, cell).names
            m = len(names)
            assert names == top.names[:m], (names, top.names)
            rawl, part = rawl_all[:, :m], part_all[:, :m]
            centred = rawl - ((wl @ rawl) / W)[None, :]
            norm = np.sqrt(wl @ centred ** 2)
            norm = np.where(norm > 0.0, norm, 1.0)
            pc = part - ((wl @ part) / W)[None, :]
            vis = np.sqrt(wl @ pc ** 2) / norm
            s, rank, b, a, kept, dropped = _weighted_fit(fl, wl, part, norm)
            c = b / a if a else np.full_like(b, nan)
            dp_k = rawl @ c if c.size else np.zeros(len(fl))
            ss[order] = (s, rank)
            fits.append(_OrderFit(
                order=order, n_terms=m, rank=rank,
                r2=(1.0 - s / base) if base > 0 else 0.0, names=names,
                visibility=tuple(float(v) for v in vis),
                coefficients=tuple(float(v) for v in c),
                rms_p=float(np.sqrt((wl * dp_k ** 2).sum() / W)),
                min_kept_sv=kept, max_dropped_sv=dropped))
        axis_r = axis_r2 = None
        ss_axis = nan
        if scored and base > 0:
            members, seg, counts = orbit_layout(reflection_orbits(group, refl.hkl))
            cos2 = cos2_alpha(members, np.array(tex.candidates[0].axis, dtype=np.int64),
                              reciprocal_metric_tensor(*cell))
            w_live = np.where(live, w, 0.0)

            def axis_ss(log_r: float) -> float:
                # free-scale SS at one r, a negative scale inadmissible
                p = np.bincount(seg, weights=march_term(cos2, float(np.exp(log_r))),
                                minlength=len(counts)) / counts
                denom = float((w_live * p * p).sum())
                scale = float((w_live * f * p).sum()) / denom if denom > 0.0 else 0.0
                if scale <= 0.0:
                    return base
                return min(float((w_live * (f - scale * p) ** 2).sum()), base)

            # the axis is the screen's; its r is this score's own, since the
            # screen reads the pattern and this one the extracted corrections
            step = float(np.log(_R_GRID[1] / _R_GRID[0]))
            lo_r = min(np.log(_R_GRID).tolist(), key=axis_ss)
            bounds = (max(lo_r - step, float(np.log(_R_GRID[0]))),
                      min(lo_r + step, float(np.log(_R_GRID[-1]))))
            polished = minimize_scalar(axis_ss, bounds=bounds, method="bounded",
                                       options={"xatol": 1e-10})
            ss_axis, log_r = min((axis_ss(lo_r), lo_r),
                                 (float(polished.fun), float(polished.x)))
            axis_r, axis_r2 = float(np.exp(log_r)), 1.0 - ss_axis / base
        steps: list[_OrderStep] = []
        lo_ss, lo_rank = base, 0
        log_n = float(np.log(n))
        for order in orders:
            hi_ss, hi_rank = ss[order]
            dp = hi_rank - lo_rank
            dof = n - 1 - hi_rank
            if dp > 0 and dof > 0 and hi_ss > 0:
                fs = ((lo_ss - hi_ss) / dp) / (hi_ss / dof)
                pv = float(f_dist.sf(fs, dp, dof))
            else:
                fs, pv = nan, nan
            dbic = (n * float(np.log(hi_ss / lo_ss)) + dp * log_n
                    if hi_ss > 0 and lo_ss > 0 else nan)
            dbic_axis = (n * float(np.log(hi_ss / ss_axis)) + (hi_rank - 1) * log_n
                         if hi_ss > 0 and ss_axis > 0 else nan)
            steps.append(_OrderStep(
                order=order, added_rank=dp,
                delta_r2=(lo_ss - hi_ss) / base if base > 0 else 0.0,
                f_stat=float(fs), p_value=pv, delta_bic=dbic,
                delta_bic_vs_axis=dbic_axis))
            lo_ss, lo_rank = hi_ss, hi_rank
        out.append(_OrderScreen(
            phase_index=ip, n_reflections_used=n,
            n_effective=W * W / float((wl * wl).sum()),
            axis=tex.candidates[0].axis if scored else None, axis_r=axis_r, axis_r2=axis_r2,
            fits=tuple(fits), steps=tuple(steps)))
    return out
