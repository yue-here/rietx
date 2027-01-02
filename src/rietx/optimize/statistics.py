"""Agreement indices, defined per Toby (2006), Powder Diffraction 21, 67-70.

    R_p   = Σ|y_o − y_c| / Σ y_o
    R_wp  = √[ Σ w (y_o − y_c)² / Σ w y_o² ]
    R_exp = √[ (N − P) / Σ w y_o² ]
    χ²    = Σ w (y_o − y_c)² / (N − P)        (reduced)
    GoF   = √χ² = R_wp / R_exp

``rwp_background_subtracted`` recomputes R_wp with the background removed from
both numerator-model and denominator-observed, the variant Toby recommends
when the background carries much of the raw intensity.  The Durbin-Watson
statistic d = Σ(Δᵢ−Δᵢ₋₁)²/ΣΔᵢ² on weighted residuals (Hill & Flack, 1987,
J. Appl. Cryst. 20, 356) flags serial correlation (d ≈ 2 ⇒ uncorrelated).

When residuals *are* serially correlated the χ²·(JᵀJ)⁻¹ esds are too small:
neighbouring points do not carry independent information.  Bérar & Lelann's
homogeneous correction (1991, J. Appl. Cryst. 24, 1, § IV eqs 10-12) adds a
same-sign neighbour linearly in proportion to its probability of being
correlated with its predecessor, S'' ≥ S, and multiplies every esd by √(S''/S)
— the inflation factor reported here and applied to the esds
(:func:`berar_lelann_factor`).
"""

from __future__ import annotations

import fnmatch
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from ..backend.linalg64 import require_fp64, to_host_fp64
from ..crystallography.lattice import d_spacings
from ..crystallography.symmetry import _order_by_d
from ..schemas.results import DataSupport, DataSupportShell, Statistics
from . import lapack

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..model.forward import CompiledModel
    from ..params.vector import ParameterTable

#: Which **entries** are atomic: the test :func:`structural_free_paths` reads
#: what a free column reaches against, never the free path itself (WP-2067).
#: fnmatch, so ``*`` crosses dots — the glob reaches every atom entry
#: (``…dof.k``, ``…x``, ``…occ``, ``…biso``, ``…adp.k``) and nothing else,
#: since ``atoms.`` appears in no other path.  See
#: :class:`~rietx.schemas.results.DataSupport` for why the cell, profile,
#: background and scale are outside it.
STRUCTURAL_PARAMETER_GLOB = "phases.*.atoms.*"

#: The relative cut :func:`normal_factors` hands :func:`_psd_pinv`: every
#: eigenvalue of the equilibrated normal matrix whose magnitude is at most
#: ``PINV_RCOND × |λ|max`` is discarded, and the direction it spans comes back
#: at **zero** variance.  numpy's own ``pinv`` default; named because a second
#: consumer derives a threshold from it — the scale–B hold's
#: ``refine.SCALE_B_SEPARATION_FLOOR`` is the column separation below which a
#: phase's scale and displacement pair falls under this cut (WP-1534), so the
#: hold fires exactly where the esd would otherwise be a confident zero.
PINV_RCOND = 1e-15

#: Under this share of its own length a column cannot be told from the
#: column, or from the span, it is read against: 2·√:data:`PINV_RCOND` ≈
#: 6.3e-8, where the cut above drops the pair (derived at
#: :func:`marginal_rows`).  One number with two readers, that function and
#: ``refine.SCALE_B_SEPARATION_FLOOR``.
COLUMN_SEPARATION_FLOOR = 2.0 * math.sqrt(PINV_RCOND)

#: A Jacobian column whose largest entry has a binary exponent beyond ±this is
#: rescaled by :func:`column_rescale` before anything squares it.  Inside the
#: window the arithmetic is left exactly as it was, so an ordinary fit is
#: bit-identical; outside it, 2⁻⁴⁰⁰ ≈ 4e-121 squared is still a normal double,
#: and 1/d² stays below 1e+241 (WP-1463).
COLUMN_SAFE_EXPONENT = 400

#: The forward-difference error :func:`resolved_correlation` assumes in each
#: Jacobian column, relative to the column and in units of
#: :data:`~rietx.optimize.least_squares.FD_STEP`.  It is the one free factor of
#: that function's cut, n·(this × FD_STEP)² on the unit-diagonal normal matrix
#: (WP-2050; the cut ruled 2026-11-01), n the columns whose errors can add up
#: (:func:`error_columns`: all of a single fit's, and in a joint fit the shared
#: ones plus the largest single pattern's own).  1 is what was measured on the
#: width columns, 5e-7 against jax on lab brucite.
FD_COLUMN_ERROR = 1.0


def _is_blocked(jac) -> bool:
    """Whether ``jac`` is a joint fit's :class:`~.blocked.BlockJacobian`, read
    without importing it here (it imports this module)."""
    from .blocked import BlockJacobian

    return isinstance(jac, BlockJacobian)


def column_rescale(jac: np.ndarray) -> np.ndarray | None:
    """Exact power-of-two factors bringing out-of-range columns back, or ``None``.

    A column can sit at the edge of the double range: before WP-1938 a phase
    scale at 1e-170 had one of 1e-170, its solver coordinate's slope (WP-1463).
    Squared, its entries underflow, so a norm reads it as zero and a variance
    as infinite, although the physical esd is an ordinary number.  Every
    quantity read off a normalised column is unchanged by rescaling it, and a
    power of two is the rescaling that rounds nothing: it moves the exponent
    and leaves the significand alone.

    Returns ``None`` when every column is inside
    :data:`COLUMN_SAFE_EXPONENT`, so a caller keeps its original arithmetic
    and its bits.  Otherwise the factor is 1 for the in-range columns and
    brings each far one's largest entry to [0.5, 1), capped at 2¹⁰²³ so that a
    subnormal column is lifted rather than sent to ``inf``.  A zero column has
    no scale to fix and keeps 1.

    A joint fit's :class:`~.blocked.BlockJacobian` takes the same factors,
    read block by block (WP-1325).
    """
    if _is_blocked(jac):
        from .blocked import column_rescale as blocked_rescale

        return blocked_rescale(jac)
    jac = np.asarray(jac)
    if jac.shape[0] == 0:
        return None
    # two reductions rather than ``abs``, which would copy the whole Jacobian
    # on every call (each stage's residual cosine and covariance reach here)
    m = np.maximum(np.max(jac, axis=0), -np.min(jac, axis=0))
    _, e = np.frexp(m)  # m = f·2**e with 0.5 <= f < 1; e = 0 where m = 0
    far = (m > 0.0) & (np.abs(e) > COLUMN_SAFE_EXPONENT)
    if not far.any():
        return None
    s = np.ones(len(m), dtype=np.float64)
    s[far] = np.ldexp(1.0, np.clip(-e[far], -1023, 1023))
    return s


def column_norms(jac: np.ndarray) -> np.ndarray:
    """``np.linalg.norm(jac, axis=0)`` that a column of 1e-170 does not zero.

    Bit-identical to the plain norm whenever :func:`column_rescale` has nothing
    to do.  Otherwise each far column is normed after its power-of-two rescale
    and divided back, which is exact.  Block by block for a joint fit's
    :class:`~.blocked.BlockJacobian` (WP-1325).
    """
    if _is_blocked(jac):
        from .blocked import column_norms as blocked_norms

        return blocked_norms(jac)
    s = column_rescale(jac)
    if s is None:
        return np.linalg.norm(jac, axis=0)
    return np.linalg.norm(jac * s, axis=0) / s


def _scaled_column(col: np.ndarray) -> tuple[np.ndarray, float]:
    """One column after :func:`column_rescale`, and the factor it took."""
    s = column_rescale(col[:, None])
    return (col, 1.0) if s is None else (col * s[0], float(s[0]))


def _column_in_range(col: np.ndarray) -> np.ndarray:
    """:func:`_scaled_column` for a statistic that needs no factor."""
    return _scaled_column(col)[0]


def _equilibrated_normal(jac: np.ndarray
                         ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None,
                                    np.ndarray]:
    """``(E, 1/d, s, live)``: the Jacobi-equilibrated normal matrix
    ``E = D·JᵀJ·D``, its column scales before the power-of-two factor, that
    factor, and which columns have a gradient (``d > 0``).

    The one build :func:`normal_factors`, :func:`discarded_directions` and
    :func:`equilibrated_eigen` share, so the matrix each eigensolves is the
    same matrix to the bit.  ``1/d`` is 0 on a gradient-free column, and
    ``s`` is :func:`column_rescale`'s, ``None`` where it had nothing to do.
    """
    jac = to_host_fp64(jac)
    s = column_rescale(jac)
    if s is not None:
        # exact, and only on the far columns: E = D·JᵀJ·D is unchanged by a
        # column scale, so only the returned 1/d carries it back
        jac = jac * s
    JTJ = lapack.gram(jac.T)
    JTJ = 0.5 * (JTJ + JTJ.T)  # kill the fp asymmetry before the eigensolve
    d = np.sqrt(np.diag(JTJ))
    live = d > 0.0
    inv_d = np.where(live, 1.0 / np.where(live, d, 1.0), 0.0)
    return JTJ * np.outer(inv_d, inv_d), inv_d, s, live


@dataclass(frozen=True, eq=False)
class EquilibratedEigen:
    """One eigendecomposition of :func:`_equilibrated_normal`'s ``E``, for the
    two readers of one covariance solve (WP-2315).

    :func:`normal_factors` inverts ``E`` and :func:`discarded_directions`
    asks which directions that inverse cut.  Each used to build ``E`` and
    eigensolve it again, and on a Pawley fit ``E`` is the intensity block's
    size: 1 583 columns on ``bigcell-pawley-120``, ten such ``eigh`` a fit.
    Handed this, each reads the one decomposition.  Its input is the matrix
    each would have built, through the same call, so every esd, correlation
    and discard verdict is the one the two solves gave.  ``lam``/``vec`` are
    ``eigh``'s own and are only read, never written.  ``source`` is the
    Jacobian it was built from, and a reader handed another refuses it, since
    a copy with a column zeroed (``least_squares._without_columns``) has the
    same shape and a different answer.
    """

    lam: np.ndarray
    vec: np.ndarray
    inv_d: np.ndarray            # 1/d before the power-of-two factor
    rescale: np.ndarray | None   # :func:`column_rescale`'s factor
    live: np.ndarray             # d > 0
    n_cols: int
    source: object               # the ``jac`` handed to equilibrated_eigen


def _flat_in_equilibrated(flat: np.ndarray, to_eq: np.ndarray) -> np.ndarray:
    """An orthonormal basis, in ``E``'s coordinates, of the directions whose
    θ components are ``flat``'s columns.

    θ = ``to_eq``·θ_eq, so a direction n of θ is n/``to_eq`` there.  A dead
    column's ``to_eq`` is 0 and its component is dropped: it moves nothing,
    so what is left of the direction is still flat.  A combination left with
    no live column is dropped with it, at numpy's rank tolerance.
    """
    live = to_eq > 0.0
    z = np.zeros_like(flat, dtype=np.float64)
    z[live] = flat[live] / to_eq[live, None]
    norms = np.linalg.norm(z, axis=0)
    z = z[:, norms > 0.0] / norms[norms > 0.0]
    if not z.shape[1]:
        return z
    on = np.flatnonzero(z.any(axis=1))
    u, sv, _ = lapack.svd(z[on], full_matrices=False)
    keep = sv > sv[0] * max(u.shape) * np.finfo(np.float64).eps
    out = np.zeros((len(flat), int(keep.sum())), dtype=np.float64)
    out[on] = u[:, keep]
    return out


def _complement(q: np.ndarray) -> np.ndarray:
    """An orthonormal basis of what is orthogonal to ``q``'s orthonormal columns."""
    return np.linalg.qr(q, mode="complete")[0][:, q.shape[1]:]


def _eigh_beside(e: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``eigh(e)`` with ``q``'s orthonormal columns as exact null eigenvectors.

    ``e`` is solved on the complement of ``q`` alone, and ``q`` returns at an
    eigenvalue of exactly 0.  Projecting ``e`` and solving it whole would leave
    the null eigenvalue at rounding, on either side of :data:`PINV_RCOND`'s cut.
    """
    on = np.flatnonzero(q.any(axis=1))
    off = np.setdiff1d(np.arange(len(e)), on)
    v = _complement(q[on])
    m = v.shape[1]
    cross = v.T @ e[np.ix_(on, off)]
    small = np.empty((m + len(off), m + len(off)), dtype=np.float64)
    small[:m, :m] = v.T @ e[np.ix_(on, on)] @ v
    small[:m, m:], small[m:, :m] = cross, cross.T
    small[m:, m:] = e[np.ix_(off, off)]
    lam, u = lapack.eigh(0.5 * (small + small.T))
    vec = np.zeros((len(e), len(e)), dtype=np.float64)
    k = q.shape[1]
    vec[:, :k] = q
    vec[on, k:] = v @ u[:m]
    vec[off, k:] = u[m:]
    return np.concatenate([np.zeros(k), lam]), vec


def equilibrated_eigen(jac: np.ndarray, flat: np.ndarray | None = None
                       ) -> EquilibratedEigen | None:
    """``E``'s eigendecomposition, or ``None`` where a reader takes its own
    path: a joint fit's :class:`~.blocked.BlockJacobian` (its Schur
    complement, WP-1325) and a Jacobian with no column.

    Pass the result, with the same ``jac``, to :func:`normal_factors` and
    :func:`discarded_directions` as ``eigen=``.  Raises
    ``np.linalg.LinAlgError`` where both LAPACK drivers fail
    (:mod:`.lapack`), as either reader would have.

    ``flat`` holds, as columns, directions of θ the model is known not to move
    along (``refine.width_flat_basis``).  They are taken out before the
    eigensolve and return at an eigenvalue of 0.  :func:`discarded_directions`
    alone asks for that; its docstring says why the inversion does not.
    """
    if _is_blocked(jac) or np.shape(jac)[1] == 0:
        return None
    e, inv_d, s, live = _equilibrated_normal(jac)
    q = (None if flat is None else
         _flat_in_equilibrated(flat, inv_d if s is None else inv_d * s))
    lam, vec = lapack.eigh(e) if q is None or not q.shape[1] else _eigh_beside(e, q)
    return EquilibratedEigen(lam, vec, inv_d, s, live, e.shape[0], jac)


def _check_eigen(eigen: EquilibratedEigen, jac) -> None:
    if eigen.source is not jac:
        raise ValueError(f"an eigendecomposition of {eigen.n_cols} columns was "
                         f"handed a Jacobian of {np.shape(jac)[1]} it was not "
                         f"built from; build it with equilibrated_eigen(jac) "
                         f"on this Jacobian")


def normal_factors(jac: np.ndarray, resid: np.ndarray, n_free: int, *,
                   chi2_floor: bool = False,
                   what: str = "residual entering the covariance solve",
                   eigen: EquilibratedEigen | None = None,
                   ) -> tuple[np.ndarray, np.ndarray, float]:
    """The equilibrated inverse ``K`` and the column scales ``1/d``.

    ``Cov = K · outer(1/d, 1/d)``, and :func:`normal_covariance` is exactly
    that product.  It is returned in two factors because the product can
    overflow where each factor does not (WP-1463): a live column of 1e-160
    has ``1/d ≈ 1e+160``, a variance of 1e+320 and an esd of 1e+160, so a
    caller wanting the esd forms ``(1/d)·√K`` and never the variance.
    ``1/d`` is 0 on a gradient-free column, and ``chi2_red`` is the raw
    Σr²/(N−P).  See :func:`normal_covariance` for everything else.

    A joint fit's :class:`~.blocked.BlockJacobian` takes the same contract
    through the Schur complement of its arrow (:func:`.blocked.normal_factors`,
    WP-1325), never one pseudo-inverse of the whole matrix.

    ``eigen`` is :func:`equilibrated_eigen` of this ``jac``, for a caller that
    also asks :func:`discarded_directions`: the inverse is then read off it
    rather than off a second ``eigh`` of the same matrix, to the same bits.
    """
    if _is_blocked(jac):
        from .blocked import normal_factors as blocked_factors

        return blocked_factors(jac, resid, n_free, chi2_floor=chi2_floor, what=what)
    require_fp64(resid, what)
    chi2_red = float(resid @ resid) / max(len(resid) - n_free, 1)
    scale = max(chi2_red, 1.0) if chi2_floor else chi2_red
    if eigen is None:
        e, inv_d, s, _ = _equilibrated_normal(jac)
        k = _psd_pinv(e, PINV_RCOND) * scale
    else:
        _check_eigen(eigen, jac)
        inv_d, s = eigen.inv_d, eigen.rescale
        k = _psd_pinv_of(eigen.lam, eigen.vec, PINV_RCOND) * scale
    if s is not None:
        inv_d = inv_d * s
    return k, inv_d, chi2_red


def _psd_pinv(a: np.ndarray, rcond: float) -> np.ndarray:
    """``np.linalg.pinv(a, rcond=rcond, hermitian=True)`` with every kept
    eigenvalue inverted by its magnitude, so the inverse is PSD (WP-1930).

    A normal matrix or a covariance is PSD, but ``eigh`` returns an exactly
    flat direction at a rounding-level eigenvalue of either sign: measured at
    −3.5e-15 to +3.7e-15 of the largest on the LaB₆ + cBN fit whose six
    Lorentzian widths are one quantity, against a cut of :data:`PINV_RCOND`.
    ``pinv`` keeps any of them above the cut and inverts it with its sign.  A
    positive one gives the flat direction a huge variance and ρ = ±1, which is
    the honest answer.  A negative one gives every column on it a negative
    variance, which :func:`~rietx.optimize.least_squares.covariance_estimates`
    floors to an esd of exactly 0 and a correlation of 0: six undetermined
    widths read "± 0.000" and ``HIGH_CORRELATION`` fell silent.  In a χ² the
    same eigenvalue makes the quadratic form negative.  Which of the two
    happened was decided by rounding, so it split by platform.  Inverting the
    magnitude gives the negative case the positive case's answer.

    numpy's own steps are kept, stack axes included, with only the sign left
    out: numpy multiplies ``u`` by sign(λ) to form ``vt``, and a PSD matrix
    has none to move.  The result is bit-identical to ``pinv`` whenever no
    kept eigenvalue is negative, a stacked ``(k, n, n)`` input and an empty
    matrix included (``tests/test_covariance_scaling.py``).
    """
    a = np.asarray(a)
    if a.size == 0:
        m, n = a.shape[-2:]
        return np.empty(a.shape[:-2] + (n, m), dtype=a.dtype)
    return _psd_pinv_of(*lapack.eigh(a), rcond)


def _psd_pinv_of(lam: np.ndarray, u: np.ndarray, rcond: float) -> np.ndarray:
    """:func:`_psd_pinv` from ``eigh``'s ``(lam, u)``, which it only reads."""
    s = np.abs(lam)
    order = np.argsort(s)[..., ::-1]
    s = np.take_along_axis(s, order, axis=-1)
    u = np.take_along_axis(u, order[..., None, :], axis=-1)
    cutoff = rcond * np.amax(s, axis=-1, keepdims=True)
    large = s > cutoff
    s = np.divide(1, s, where=large, out=s)
    s[~large] = 0
    uh = np.swapaxes(u, -1, -2)
    if np.iscomplexobj(uh):    # Hermitian: u·s·uᴴ, as numpy's own pinv
        uh = uh.conj()
    return np.matmul(u, np.multiply(s[..., None], uh))


def discarded_directions(jac: np.ndarray, *, basis: bool = False,
                         eigen: EquilibratedEigen | None = None,
                         flat: np.ndarray | None = None,
                         ) -> tuple[int, np.ndarray] | tuple[int, np.ndarray, np.ndarray]:
    """How many directions of the equilibrated normal matrix ``_psd_pinv`` discards
    beyond dead columns, and which columns they *touch* (WP-1535).

    One touched column is enough: a discarded direction needs two loaded
    columns to exist, but only the columns that pass the test below are named.

    :func:`normal_factors` hands :func:`_psd_pinv` a cut, and a direction under it comes
    back at **zero** variance: every parameter loading on it reports only the
    variance of the directions the data did measure.  A column with no gradient
    is handled (infinite variance, ``_cov_free``) and so is a pair whose
    |ρ| ≈ 1 (``FLAT_DIRECTION``); a combination of three or more columns has
    neither.  Returns ``(n_discarded, touched)``, ``touched`` the indices into
    the columns of ``jac``, empty when nothing live is discarded.

    **Touched is derived, not chosen.**  A discarded eigenvalue is at most
    ``PINV_RCOND·|λ|max``, so the discarded subspace adds *at least*
    ``Σ_gone v_i²/cut`` to column *i*'s equilibrated variance.  Column *i* is
    touched when that is at least the variance the solve reports,
    ``Σ_kept v_i²/|λ|``: its esd is then at least √2 short.  The sum over the
    subspace, never one eigenvector, because two discarded directions are
    defined only up to a rotation inside it and the projector is not.  Jacobi
    scaling is shared with :func:`normal_factors`, so a column's units do not
    enter.  The matrix is rebuilt here, or read off the ``eigen=`` a caller
    shared with :func:`normal_factors` (below).  A joint
    fit's :class:`~.blocked.BlockJacobian` is read on its blocked covariance's
    own discards (:func:`.blocked.discarded_directions`, WP-1325).

    **With** ``basis=True`` **the subspace comes back too** (WP-2230), as a
    third element ``B``, ``(n_cols, n_gone)``: the discarded eigenvectors in
    equilibrated coordinates, mapped back to the matrix's own columns by the
    same Jacobi and power-of-two scales and divided by √cut.  So for a linear
    function c·θ of the columns, ``‖Bᵀc‖²`` is the least variance the
    discarded subspace adds to it, in the units of ``K`` before χ² (the
    *lost* half of the touched test, read for any c and not only a unit
    vector).  :func:`estimable` is that test.  ``B`` has no columns where
    nothing is touched.

    ``eigen`` is :func:`equilibrated_eigen` of this ``jac``, shared with
    :func:`normal_factors` so one covariance solve eigensolves its matrix
    once (WP-2315); the answer is the one this function's own ``eigh`` gives.

    **``flat`` names directions known without the Jacobian** (#2715), as
    columns over θ (``refine.width_flat_basis``).  They count as discarded
    whatever eigenvalue the difference error of their columns left them: on
    cpd-1a one read 1.2e-14 of the largest at one difference step, over the
    cut, and under it at another.  The rest of the matrix is judged with them
    taken out, so ``eigen`` is then not read.  The inversion keeps such a
    direction where its eigenvalue is over the cut.  Taken out there too, it
    would move the esds of parameters it does not reach by what the columns'
    error leaks into them, and not always towards the truth: on cpd-1e V's
    column is 26 % wrong where a width stands on its floor, and its esd fell
    from 0.0032 deg², an accurate Jacobian's, to 0.0017.
    """
    if _is_blocked(jac):
        from .blocked import discarded_directions as blocked_discarded

        return blocked_discarded(jac, basis=basis, flat=flat)
    if flat is not None:
        eigen = equilibrated_eigen(jac, flat)
    n_cols = np.shape(jac)[1]
    none = ((0, np.zeros(0, dtype=np.intp), np.zeros((n_cols, 0)))
            if basis else (0, np.zeros(0, dtype=np.intp)))
    if eigen is None:
        e, inv_d, s, live = _equilibrated_normal(jac)
    else:
        _check_eigen(eigen, jac)
        inv_d, s, live = eigen.inv_d, eigen.rescale, eigen.live
    if live.sum() < 2:
        return none
    lam, vec = lapack.eigh(e) if eigen is None else (eigen.lam, eigen.vec)
    cut = PINV_RCOND * np.abs(lam).max()
    gone = np.abs(lam) <= cut
    # a dead column is its own eigenvector at zero, and not this function's
    n_gone = int(gone.sum()) - int((~live).sum())
    if n_gone < 1:
        return none
    # by magnitude, as :func:`_psd_pinv` inverts a kept eigenvalue
    kept_var = (vec[:, ~gone] ** 2 / np.abs(lam[~gone])).sum(axis=1)
    lost_var = (vec[:, gone] ** 2).sum(axis=1) / cut
    touched = np.flatnonzero(live & (lost_var >= kept_var))
    if len(touched) < 1:
        return none
    if not basis:
        return n_gone, touched
    # θ = s·θ_s and θ_eq = d·θ_s, so c·θ = (c·s/d)·θ_eq; a dead column's 1/d
    # is 0, which drops its own zero eigenvector from every product
    to_eq = inv_d if s is None else inv_d * s
    return n_gone, touched, to_eq[:, None] * vec[:, gone] / np.sqrt(cut)


@dataclass(frozen=True)
class DiscardedSubspace:
    """What a derived number needs from a covariance solve that discarded a
    direction, to tell whether the data determine it (WP-2230).

    ``lost`` is :func:`discarded_directions`' basis times √(χ²_red)·the
    Bérar-Lelann factor, so ``‖lostᵀc‖²`` is the least variance the discarded
    subspace adds to c·θ, in the units of the reported covariance.
    ``stderr`` is the pseudo-inverse's own esd of every column, before
    WP-2219 marked the touched ones ``inf``: a dead column alone is ``inf``
    here.  Both are indexed by the solve's columns, and :meth:`take` selects
    the rows a narrower consumer (a table's columns, one pattern's) reads.
    """

    lost: np.ndarray     # (n_cols, n_gone)
    stderr: np.ndarray   # (n_cols,)

    def take(self, cols) -> DiscardedSubspace:
        return DiscardedSubspace(np.asarray(self.lost)[cols],
                                 np.asarray(self.stderr)[cols])

    def signed(self, signs: np.ndarray) -> DiscardedSubspace:
        """Restated after each column's sign flipped (a chart's ±1)."""
        return DiscardedSubspace(np.asarray(self.lost) * signs[:, None], self.stderr)


def estimable(grad: np.ndarray, cov: np.ndarray, lost: np.ndarray) -> np.ndarray:
    """Which rows of ``grad`` are linear functions the data determine.

    ``grad`` is ``(m, n)``, each row a function's gradient over the solve's
    columns; ``cov`` the pseudo-inverse's covariance of those columns, the
    touched ones at their own pseudo-inverse esds
    (:attr:`DiscardedSubspace.stderr`); ``lost`` the subspace's
    :attr:`~DiscardedSubspace.lost`.

    A function c·θ is estimable exactly when c lies in the row space of J,
    which is when it is orthogonal to every direction J does not move
    (Searle, S. R., 1971, *Linear Models*, Wiley, p. 169).  Its variance is
    then cᵀ·Cov·c for any generalised inverse, the cut pseudo-inverse
    included, so the number the covariance already gives is the right one.
    **The test is** :func:`discarded_directions`' **touched test, asked of c
    rather than of a unit vector**: c is not estimable when the variance the
    discarded subspace adds to it, ‖lostᵀc‖², is at least the variance the
    solve reports, cᵀ·Cov·c, its esd then at least √2 short.  For c = eᵢ it
    is the column test itself, so a column the solve marked stays marked and
    no tolerance is new.  An exactly orthogonal c meets rounding only: on the
    three-way zero shift of ``tests/test_discarded_direction.py`` the sum's
    ‖lostᵀc‖² is 5e-19 to 1.5e-18 of cᵀ·Cov·c, and each source's 2.3e+14
    (Rietveld and Pawley, three starting splits, macOS arm64).  A row whose
    gradient is zero has nothing to compare and is not estimable here; its
    caller decides on reach.

    For a nonlinear function the caller passes its gradient at the answer,
    and the test is then first-order: the variance of a nonlinear function is
    its linearisation, exact for a linear function (Prince, E., 2004,
    *Mathematical Techniques in Crystallography and Materials Science*, 3rd
    ed., Springer, p. 120).  We add, not Prince, that it is also exact for a
    function of the determined combinations.  Elsewhere it can pass at an
    isolated point the data do not determine, where the gradient happens to
    lie in J's row space.
    """
    g = np.atleast_2d(np.asarray(grad, dtype=np.float64))
    lost_var = ((g @ lost) ** 2).sum(axis=1)
    # one matrix product, never einsum's unblocked m·n² loop: a Pawley
    # table's identity has a row per entry
    kept_var = ((g @ cov) * g).sum(axis=1)
    return lost_var < kept_var


def error_columns(live: np.ndarray, col_maps=None) -> int:
    """How many Jacobian columns' errors can add up in one direction: the *n*
    of :func:`resolved_correlation`'s cut.

    ``live`` is a boolean mask over the columns.  Without ``col_maps`` every
    live column counts, a single fit's case.  A joint fit gives each pattern's
    columns (``MultiParameterTable.col_map``, one index array per pattern).
    A column in two maps or more is shared, one in a single map is that
    pattern's own, and the count is the shared ones plus the largest single
    pattern's own.

    **Why that bounds the error** (WP-1990).  With unit columns let the error
    matrix be E = [E_s | E_1 | … | E_H], each column at most ε long.  A
    pattern's data, penalty and restraint rows are written against its own map
    alone, and a restraint the patterns share is held once, on shared columns.
    So two patterns' own columns never share a row, the E_h·E_hᵀ sit on
    disjoint rows, and ‖E‖² = ‖E·Eᵀ‖ ≤ ‖E_s‖² + max_h ‖E_h‖² ≤ (n_s +
    max_h n_h)·ε², however many patterns there are.  Counting every column
    instead would let the cut grow with the patterns until it passed a
    direction the data determine.  This is the Jacobian as the solve builds it.
    A rigid body's rotation shared in part is re-charted after the solve
    (``least_squares.rechart_outcome``), which mixes the shared columns into
    each pattern's own; the count stays the solve's.

    Raises ``ValueError`` where a live column is in no map, or a map names a
    column that is not there: the maps are then another table's.
    """
    live = np.asarray(live, dtype=bool)
    if col_maps is None:
        return int(live.sum())
    maps = [np.asarray(cm, dtype=np.int64) for cm in col_maps]
    held = np.bincount(np.concatenate([np.zeros(0, dtype=np.int64), *maps]),
                       minlength=len(live))
    if len(held) != len(live) or np.any(live & (held == 0)):
        raise ValueError(
            f"the column maps do not cover the Jacobian's {len(live)} columns; pass "
            "the col_map of every pattern of the table the Jacobian was built on")
    own = live & (held == 1)
    return int((live & (held > 1)).sum()) + max(
        (int(own[cm].sum()) for cm in maps), default=0)


def resolved_correlation(corr: np.ndarray, jac: np.ndarray, col_maps=None, *,
                         n_exact: int = 0, eigen: EquilibratedEigen | None = None
                         ) -> tuple[np.ndarray, np.ndarray]:
    """The correlation matrix with every direction the Jacobian cannot resolve
    projected out, and the columns those directions dominate (WP-2050).

    Returns ``(rho, unresolved)``.  ``rho`` is ``corr`` where nothing is
    unresolved.  Otherwise a pair of resolved columns carries the correlation
    of the covariance with the unresolved subspace removed, a pair with one
    unresolved column is ``nan`` (its ρ is not determined), and a pair of
    unresolved columns keeps ``corr``'s value, which is ±1 to rounding.
    ``unresolved`` is a boolean mask over the columns of ``jac``.

    A joint fit's dense ``jac`` needs ``col_maps``, each pattern's columns
    (:func:`error_columns`): the stacked matrix does not say which columns are
    one pattern's own, and without them the cut grows with the patterns.  A
    :class:`~.blocked.BlockJacobian` carries its own maps, and those are read.

    **The cut is the Jacobian's own accuracy, not a tolerance.**  The forward
    differences of the peak chain carry a relative error of order
    :data:`~rietx.optimize.least_squares.FD_STEP` per column (5e-7 measured
    against jax on lab brucite, :func:`~.least_squares._fd_typicals`).  With
    every column scaled to unit norm, an error of at most ``FD_STEP`` in each
    of *n* columns has a spectral norm of at most ``√n·FD_STEP`` (it is bounded
    by the Frobenius norm), and by Weyl's inequality a singular value moves by
    no more.  So an eigenvalue of the unit-diagonal normal matrix at or below
    ``n·FD_STEP²`` is a direction the data has not been shown to move (*n* is
    :func:`error_columns`', which in a joint fit counts one pattern's own
    columns and not every pattern's; the
    per-column error is :data:`FD_COLUMN_ERROR` × ``FD_STEP``, a tier-3 row
    approved 2026-11-01).  The covariance still inverts it, and rounding then sets it: on brucite's
    Gaussian-size, Gaussian-strain and W triple it sat between 2.7e-15 and
    4.9e-14 of |λ|max under 1e-14 nudges to one start value, while the next
    direction stayed at 1.3-1.4e-10.  On corundum the same triple reached
    1.2-1.9e-12 of |λ|max in its later stages, above ``FD_STEP²·|λ|max`` and
    still under ``n·FD_STEP²``.  Every column carries a rounding-level
    loading on such a direction, divided by that eigenvalue, so a ρ against
    one of its members, and between two columns that load on it weakly, is
    rounding too: ``lor_size ~ lor_strain`` read −0.995 or −0.9975 or fell
    under the guard as the nudge moved, and −0.896 ± 0.003 projected.

    GSAS-II computes its correlations off a pseudo-inverse truncated the same
    way, at a relative cut of 1e-6 on the normal matrix's singular values
    (``SVDtol``, ``GSASIImath.setHcorr``).  That cut would also remove
    brucite's 1.4e-10 zero-shift/displacement direction, whose correlations
    hold to 2e-5 under the same nudges and which a refiner wants reported.

    **Which columns it dominates** is :func:`discarded_directions`' *touched*
    test with this cut: the subspace adds at least ``Σ_gone v_i²/cut`` to
    column *i*'s equilibrated variance, and the column is unresolved when that
    is at least the variance the resolved directions give it.  A dead column
    is left as it is.  A joint fit's :class:`~.blocked.BlockJacobian` is
    asked the same question of the same Gram, formed block by block, so a
    joint fit's correlation matrix is resolved whichever layout its solve
    took (WP-1990).

    **A Pawley fit's intensities** are the last ``n_exact`` columns of ``jac``,
    and ``corr`` covers the others.  The directions are the whole matrix's, so a
    parameter the intensities can imitate reads as unresolved, and the answer is
    for the parameters alone.  The model is linear in an intensity and its
    column is written exactly (``least_squares._pawley_intensity_columns``), so
    it adds no difference error, and *n* counts the parameters only: with an
    error matrix that is zero on the exact columns, the Frobenius bound is
    ``√n·FD_STEP`` over the rest.  Under Pawley the exact triple of brucite,
    corundum and fluorite reads 0.09-0.40 times that cut, and the next direction
    of any comparison standard over 8e5 times.  ``eigen`` is
    :func:`equilibrated_eigen` of ``jac``, which the covariance solve already
    has, so a dense Pawley fit pays no second eigensolve of that size.

    **Limits, measured or by construction.**  The error premise holds for the
    width columns it was measured on; ``FD_STEP``'s audit row records other
    columns up to 2.5e-4 from a Richardson oracle, and a direction set by such
    an error sits above this cut and is left alone, as it was before.  The cut
    grows with *n*: at 60 free columns it is 6e-11, 12× under brucite's
    zero-shift/displacement direction.  It does not grow with the patterns of
    a joint fit: brucite's closing Jacobian repeated as 1 to 50 patterns, the
    three Biso shared, keeps the cut at 2.2e-11 against that direction's
    7.1e-10.  On brucite's seventh stage the triple
    reached 2.3× the cut under one nudge, so that stage reads it as resolved.
    Zincite's triple reads 115× at the closing stage and 402× under Pawley
    (Windows x86-64): W's difference step is ``FD_STEP·W``, and a reflection whose
    Gaussian variance is 1/270 of W is curved over it, so W's column is off by
    7e-5 (WP-1990 has the scan).
    Two unresolved directions leave a ρ between members of different ones set
    by two rounding eigenvalues.

    **No message says which pairs were withheld** (ruled 2026-11-01): a
    correlation whose value is rounding is not shown to a user.  The signal
    for a developer is this function's ``unresolved`` mask, which a nightly
    test asserts on the round-robin standards
    (``tests/test_suite_alarms.py``).
    """
    from .least_squares import FD_STEP

    corr = np.asarray(corr, dtype=float)
    n = corr.shape[0]
    unresolved = np.zeros(n, dtype=bool)
    if n_exact:
        if np.shape(jac)[1] != n + n_exact:
            return corr, unresolved
        return resolved_table(corr, jac, col_maps, eigen)[:2]
    if _is_blocked(jac):
        if jac.n_cols != n:
            return corr, unresolved
        # the same unit-column Gram, summed block by block, so a joint fit
        # kept in blocks never assembles its dense twin (WP-1990)
        col_maps = jac.col_maps
        s = column_rescale(jac)
        JTJ = np.zeros((n, n))
        for b, cm in zip(jac.blocks, jac.col_maps, strict=True):
            bs = b if s is None else b * s[cm]
            JTJ[np.ix_(cm, cm)] += lapack.gram(bs.T)
    else:
        jac = to_host_fp64(jac)
        if jac.ndim != 2 or jac.shape[1] != n:
            return corr, unresolved
        s = column_rescale(jac)
        if s is not None:
            jac = jac * s
        JTJ = lapack.gram(jac.T)
    JTJ = 0.5 * (JTJ + JTJ.T)
    d = np.sqrt(np.diag(JTJ))
    live = np.flatnonzero(d > 0.0)
    if len(live) < 2:
        return corr, unresolved
    sub = JTJ[np.ix_(live, live)] / np.outer(d[live], d[live])
    lam, vec = lapack.eigh(sub)
    cut = error_columns(d > 0.0, col_maps) * (FD_COLUMN_ERROR * FD_STEP) ** 2
    gone = np.abs(lam) <= cut
    if not gone.any():
        return corr, unresolved
    kept_var = (vec[:, ~gone] ** 2 / np.abs(lam[~gone])).sum(axis=1)
    lost_var = (vec[:, gone] ** 2).sum(axis=1) / cut
    k = (vec[:, ~gone] / np.abs(lam[~gone])) @ vec[:, ~gone].T
    return _resolved_pairs(corr, live, k, lost_var >= kept_var)


def resolved_table(corr: np.ndarray, jac, col_maps=None, eigen=None
                   ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """:func:`resolved_correlation` of a Pawley solve, with the esds its ``rho`` goes with.

    The third element is each parameter's esd with the unresolved directions
    taken out, up to one factor common to them all, ``nan`` on a parameter those
    directions dominate, and ``None`` where every direction is resolved.  The
    solver's own esd does not go with a resolved ρ: it holds a loading on each
    unresolved direction over an eigenvalue that rounding sets.
    """
    n = corr.shape[0]
    got = _resolved_table_inverse(jac, n, col_maps, eigen)
    if got is None:
        return corr, np.zeros(n, dtype=bool), None
    live, k, lost, cut = got
    rho, unresolved = _resolved_pairs(corr, live, k, lost / cut >= np.diag(k))
    esd = np.full(n, np.nan)
    esd[live] = np.sqrt(np.diag(k)) / column_norms(jac)[:n][live]
    esd[unresolved] = np.nan
    return rho, unresolved, esd


def _resolved_table_inverse(jac, n: int, col_maps, eigen
                            ) -> tuple[np.ndarray, np.ndarray, np.ndarray, float] | None:
    """``(live, K, lost, cut)`` over a Pawley solve's ``n`` parameters, or
    ``None`` where fewer than two are live or no direction is unresolved
    (:func:`resolved_correlation`)."""
    from .least_squares import FD_STEP

    if _is_blocked(jac):
        from .blocked import resolved_inverse

        maps = [cm[cm < n] for cm in jac.col_maps]
        live = column_norms(jac)[:n] > 0.0
    else:
        if eigen is None:
            eigen = equilibrated_eigen(jac)
        else:
            _check_eigen(eigen, jac)
        maps, live = col_maps, eigen.live[:n]
    if live.sum() < 2:
        return None
    cut = error_columns(live, maps) * (FD_COLUMN_ERROR * FD_STEP) ** 2
    if _is_blocked(jac):
        got = resolved_inverse(jac, n, cut)
        return None if got is None else (*got, cut)
    rows = np.flatnonzero(live)
    gone = np.abs(eigen.lam) <= cut
    vec = eigen.vec[rows]
    # a dead column is an eigenvector of its own at zero, with no loading on a
    # live row
    lost = (vec[:, gone] ** 2).sum(axis=1)
    if not lost.any():
        return None
    k = (vec[:, ~gone] / np.abs(eigen.lam[~gone])) @ vec[:, ~gone].T
    return rows, k, lost, cut


def _resolved_pairs(corr: np.ndarray, live: np.ndarray, k: np.ndarray,
                    member: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """:func:`resolved_correlation`'s answer from the kept inverse ``k`` over the
    ``live`` columns and which of them the removed directions dominate."""
    unresolved = np.zeros(corr.shape[0], dtype=bool)
    unresolved[live[member]] = True
    sd = np.sqrt(np.diag(k))
    rho = np.array(corr, copy=True)
    res = live[~member]
    rho[np.ix_(res, res)] = (k / np.outer(sd, sd))[np.ix_(~member, ~member)]
    un = live[member]
    rho[np.ix_(un, res)] = np.nan
    rho[np.ix_(res, un)] = np.nan
    rho[res, res] = 1.0
    return rho, unresolved


def blank_unmeasured_pairs(corr: np.ndarray, stderr, withheld=()) -> np.ndarray:
    """``corr`` with ``nan`` for every pair holding a column that moved nothing,
    or one of the columns ``withheld`` indexes.

    The covariance gives a zero column an infinite variance, so its ρ against
    every other column is exactly 0 (``_without_columns``) and reads as
    "measured, and independent".  Such a column is the one whose esd is not
    finite and whose off-diagonal row is all zero.  A column a discarded
    direction touches has no finite esd either (WP-2219); its pairs are
    ``staged.quoted_correlation``'s.  A ``withheld`` column measured something, and its esd is
    absent because that number describes another point or a floor.  Its ρ rests
    on the same number.  The diagonal stays.
    """
    corr = np.asarray(corr, dtype=float)
    blank = np.zeros(corr.shape[0], dtype=bool)
    blank[list(withheld)] = True
    if stderr is not None and np.shape(stderr) == corr.shape[:1]:
        off = corr != 0.0
        np.fill_diagonal(off, False)
        blank |= ~np.isfinite(np.asarray(stderr, dtype=float)) & ~off.any(axis=1)
    dead = np.flatnonzero(blank)
    if not len(dead):
        return corr
    out = corr.copy()
    out[dead, :] = np.nan
    out[:, dead] = np.nan
    out[dead, dead] = corr[dead, dead]
    return out


def normal_covariance(jac: np.ndarray, resid: np.ndarray, n_free: int, *,
                      chi2_floor: bool = False,
                      what: str = "residual entering the covariance solve",
                      ) -> tuple[np.ndarray, float]:
    """``Cov = χ²_red · pinv(JᵀJ)`` — the one guarded normal-matrix solve.

    Returns ``(cov, chi2_red)`` with ``chi2_red`` always the *raw*
    Σr²/(N−P), even when ``chi2_floor`` has floored the factor applied to
    ``cov``: the raw value is what a caller reports, the floored one is what it
    should trust.  ``chi2_floor=True`` replaces the factor with
    ``max(χ²_red, 1)``, for a fit whose model is known to be inexact and whose
    esds must not be *deflated* by a locally-good χ² (peak profiles over a
    single line); the whole-pattern fit leaves it off, because there χ²_red < 1
    means the file's esds are pessimistic and shrinking is correct.

    **The pseudo-inverse is taken on the symmetrised matrix with
    ``hermitian=True``, and this is a correctness requirement, not a
    micro-optimisation.**  JᵀJ is positive semi-definite, so its Moore-Penrose
    inverse is too and every |ρ| ≤ 1 exactly.  But the *general* SVD path
    ``pinv`` takes by default treats the matrix as unstructured, and on a
    cond ≈ 10²⁰ normal matrix (routine here — the scale/axial/background block
    of a real fit) it returns a visibly non-symmetric, non-PSD result: measured
    |ρ| up to 1.6 × 10³ on synthetic ill-conditioning, and +2.75 for
    ``scale ~ axial_sl`` on the WP-0502 fluorite fit, which is what made that WP
    log "the correlation guard is undermined wherever conditioning is poor".
    ``hermitian=True`` routes through ``eigh``, which cannot break the symmetry,
    and caps the same cases at 1 + 4 ulp.

    Symmetric is not PSD, though.  An exactly flat direction comes back at a
    rounding-level eigenvalue of either sign, and ``pinv`` inverts a kept
    negative one with its sign, giving negative variances.  So the solve is
    :func:`_psd_pinv`, which is ``pinv`` with each kept eigenvalue inverted by
    its magnitude (WP-1930).  Where no kept eigenvalue is negative, it returns
    ``pinv``'s bits.

    The solve is fp64 unconditionally (architecture invariant 2): cond(JᵀJ) =
    cond(J)², so forming and inverting the normal matrix is the step reduced
    precision can never take.  ``to_host_fp64`` is that boundary — a Jacobian
    whose columns were computed at fp32 is upcast here before JᵀJ, while the
    residual is *required* to have been fp64 all along.

    **The matrix is equilibrated to unit diagonal before the pseudo-inverse,
    and this is the difference between an esd and a number** (WP-1110 item 14).
    ``pinv`` discards every eigenvalue below ``rcond × |λ|max``, so the cutoff
    is set by the *largest* column and applied to all of them.  On a real
    refinement the column 2-norms span thirteen orders of magnitude — 4.8e-06
    to 8.5e+06 on the NAC fit that WP measured — so four of seventeen
    directions were discarded, and a discarded direction reports **zero**
    variance for a parameter about which the data said nothing at all.  Not
    ``None``, not a large esd: a small one.  Measured there,
    ``phases.0.gauss_size`` came back 6.1e-14 ± 9.9e-11, a figure a caller
    would quote, where the equilibrated inverse says ± 4.3e+08 — undetermined,
    which is what it is.

    Jacobi scaling is the fix and it is not a tuning choice: van der Sluis
    (1969), Numer. Math. 14, 14-23, gives that scaling a symmetric positive
    definite matrix to unit diagonal comes within a factor of its order of the
    best possible diagonal conditioning.  The property it restores is the one
    whose absence proves the old form wrong: **an esd must not depend on
    another parameter's units.**  Rescaling one column by 1e6 moved the other
    columns' esds by a factor of 2 before and by 4e-16 after (both measured on
    a synthetic 400×4 problem).  Well-determined parameters are untouched —
    cell, scale and every background term agree to four figures across the
    change; only the directions that were being silently zeroed move.

    A column with **no gradient at all** has a zero diagonal, so it cannot be
    equilibrated and is not merely ill-conditioned: nothing in the data
    constrains it.  Its variance comes back as ``inf`` rather than 0, because
    zero is the confident wrong answer and the caller turns ``inf`` into the
    absent esd WP-1072 requires.  Its off-diagonal covariances are zero, which
    is correct — a direction the residual does not move is uncorrelated with
    everything.

    A column that is **tiny but not zero** is live, and before WP-1463 the
    arithmetic said otherwise.  A phase scale at 1e-166, in the solver
    coordinates of the time, had a column of 1e-158: its variance K·(1/d)² overflowed to ``inf`` and read as
    unmeasured, and below about 1e-170 its d² underflowed to zero and read as
    gradient-free.  Its physical esd was 7.66e-9 at every value in between.
    :func:`column_rescale` removes the underflow, exactly and only where it
    acts.  The overflow is the variance's own, since 1e+330 has no double, so
    this function still returns ``inf`` there.  A caller that wants the esd
    takes :func:`normal_factors` and never forms the variance, as
    :func:`~rietx.optimize.least_squares.covariance_estimates` does.

    **A row on its bound stays in the matrix** (WP-1929).  Since WP-1938 a
    floor is an ordinary bound of 0, and a width or scale resting on it has a
    live column, so its own esd and every neighbour's are *marginal*.  That is
    TOPAS's reading, and the row is tagged instead
    (:attr:`~rietx.schemas.results.RefinedParameter.at_bound`).  The other
    reading conditions on the row: it leaves the matrix, and each correlated
    neighbour's esd shrinks by √(1 − ρ²).  A caller wanting it refits with
    the row held (BT-1: ``profile.x`` 0.0032202 held against 0.0098437
    marginal, ρ = −0.945 with ``profile.y`` on 0; the held fit also counts
    one free parameter fewer in χ²_red).  Two things decided it.  The marginal
    esd is the larger, and it moves continuously as a row approaches its
    bound, while the conditional one jumps when the at-bound test fires.
    Self & Liang (1987, *J. Am. Stat. Assoc.* **82**, 605) put the sampling
    distribution of a neighbour between the two.  Before WP-1938 the choice
    looked like one between a number that depended on where the solver
    stopped and one that did not.  It was neither: the floor row's column was
    differenced below rounding, and the column taken in physical units gives
    one marginal esd at every stopping point (BT-1's ``profile.x``, 0.0098437
    at internal coordinates −25.5 and −514).

    No floor makes a column dead after WP-1938.  What ``1/d = 0`` and
    :meth:`~rietx.params.vector.ParameterTable.unmeasured_rows` still catch
    is a column the model is exactly flat in.  The cases named in the package
    are a zero upstream (a phase scale of 0 empties its phase's structural
    columns, a moment of 0 its angles and widths), a clamp (every Gaussian
    width column under ``caglioti._MIN_GAMMA_G2``), and a body turned about an
    axis its template is symmetric under.

    This lives here, rather than inside :func:`covariance_estimates`, because
    two surfaces now need it — the whole-pattern fit and the per-peak profile
    fits of :mod:`rietx.indexing.peakfit` — and they must not be able to
    disagree about the pinv guarding.
    """
    k, inv_d, chi2_red = normal_factors(jac, resid, n_free,
                                        chi2_floor=chi2_floor, what=what)
    return covariance_from_factors(k, inv_d), chi2_red


def covariance_from_factors(k: np.ndarray, inv_d: np.ndarray) -> np.ndarray:
    """``K · outer(1/d, 1/d)``, the product :func:`normal_factors` defers.

    The one assembly both :func:`normal_covariance` and
    :func:`~rietx.optimize.least_squares.covariance_estimates` use.  An entry
    past the double range is ``inf``, silently (WP-1463).
    """
    live = inv_d > 0.0
    with np.errstate(over="ignore", invalid="ignore"):
        cov = k * np.outer(inv_d, inv_d)
    if not live.all():
        # a gradient-free column: unmeasured, so infinite variance and no
        # correlation with anything.  `cov` already holds zeros in its row and
        # column, which is the right off-diagonal answer and the wrong diagonal
        # one, so only the diagonal is overwritten.
        cov[np.flatnonzero(~live), np.flatnonzero(~live)] = np.inf
    return cov


def berar_lelann_factor(delta: np.ndarray) -> float:
    """Esd inflation factor for serial correlation, √(S''/S).

    Bérar & Lelann (1991), *J. Appl. Cryst.* **24**, 1-5, § IV, the
    "homogeneous correction" (p. 4, eqs 10-12).  On the weighted residuals
    aᵢ = √wᵢ·Δᵢ, each point carries the probability zᵢ that it is correlated
    with its predecessor,

        zᵢ = √(2π xᵢ) / (2 + √(2π xᵢ)),  xᵢ = aᵢ² + aᵢ₋₁²,  if aᵢ·aᵢ₋₁ > 0,
        zᵢ = 0                                            otherwise,

    and is added quadratically with weight 1 − zᵢ² and linearly with weight
    zᵢ (eq 10):

        S'' = Σᵢ (1 − zᵢ²) aᵢ² + Σ_runs (Σ_{i∈run} zᵢ aᵢ)²,

    a run being a maximal stretch of consecutive zᵢ > 0 (the m-summation of
    eq 8, "performed while t is non zero").  The first point of a same-sign
    stretch has z = 0 and is quadratic only.  Esds are multiplied by √(S''/S)
    (eq 11; the Appendix's ``SCOR``).  Within a run every aᵢ shares a sign, so
    S'' − S is a sum of positive cross terms and the factor is ≥ 1.

    zᵢ is the paper's stated derivation (p. 4) — "the relative values of the
    distribution functions of the χ² distributions for one and two degrees of
    freedom" — read as densities at x: f₂/(f₁ + f₂) with f₁ = e^{−x/2}/√(2πx)
    and f₂ = e^{−x/2}/2, which is the expression above.  That is the 2π the
    paper's own Fortran carries (Appendix, ``SQRT(2*3.1416*COREL)``) and
    Andreev (1994, *J. Appl. Cryst.* **27**, 288, eq 3) prints; the typeset
    eq (12) has 2 where both have 2π.  The Fortran also pairs each zᵢ with
    the *earlier* point of its pair, the time reverse of eq (10), and seeds a
    run with the last point of the previous one (the inaccuracy Andreev's
    Appendix I corrects); this is eq (10) as printed.

    Two properties a reader needs.  zᵢ depends on aᵢ² itself, so the factor
    is not invariant to the residuals' scale: the paper's normalised
    differences are meant to grow with counting time (§ V).  And white
    residuals do not give 1: iid N(0, 1) residuals give E[S'']/E[S] =
    1.2694 (quadrature, N → ∞), a factor ≈ 1.127, so a value near that is
    no evidence of serial correlation.

    Before 1.6 (#674) this function summed every same-sign stretch
    coherently with weight 1, its first point included: the § III product
    test at level p = 0 (eqs 6-9, p. 3, "both points will be considered as
    correlated"), which the paper sets aside because "the correction proves
    to be strongly dependent" on the level.  It read ≈ 1.51 on white
    residuals.
    """
    d = np.asarray(delta, dtype=np.float64)
    if len(d) < 2:
        return 1.0
    chi2 = float(d @ d)
    if chi2 <= 0.0:
        return 1.0
    q = np.sqrt(2.0 * np.pi * (d[1:] * d[1:] + d[:-1] * d[:-1]))
    z = np.concatenate([[0.0], np.where(d[1:] * d[:-1] > 0.0, q / (2.0 + q), 0.0)])
    quad = float(((1.0 - z * z) * d * d).sum())
    # runs of consecutive z > 0, summed linearly by prefix-sum differences
    edges = np.flatnonzero(np.diff(np.concatenate([[0], (z > 0.0).astype(np.int8), [0]])))
    cs = np.concatenate([[0.0], np.cumsum(z * d)])
    lin = cs[edges[1::2]] - cs[edges[::2]]
    return max(float(np.sqrt((quad + lin @ lin) / chi2)), 1.0)


def chi_bar_squared_quantile(level: float, k: int) -> float:
    """The ``level`` point of the χ̄² mixture of ``k`` one-sided directions.

    A likelihood-ratio statistic for k parameters that each sit on the boundary
    of their range under the null follows Σⱼ C(k, j)/2ᵏ · χ²ⱼ, with χ²₀ the
    point mass at 0 (Self, S. G. & Liang, K.-Y., 1987, *J. Am. Statist. Assoc.*
    **82**, 605; the χ̄² family: Shapiro, A., 1985, *Biometrika* **72**, 133).
    The weights are binomial because the k directions are taken as
    independent.  Each half of a direction's sampling distribution lands on the
    boundary with probability ½.  Returns the c with P(T > c) = 1 − ``level``:
    2.706, 4.231 and 6.497 at 95 % for k = 1, 2 and 4.

    k = 1 is ½χ²₀ + ½χ²₁, whose point is χ²₁'s at 2·``level`` − 1, in closed
    form.  :func:`rietx.strategy.parameter_interval.interval_quantile` returns
    it for a row on its bound by calling this.  k > 1 is solved by Brent's
    method on the tail.  The tail is at most P(χ²ₖ > c) · (1 − 2⁻ᵏ), so χ²ₖ's
    own point brackets the root from above.
    """
    from math import comb

    from scipy.optimize import brentq
    from scipy.stats import chi2

    if isinstance(k, bool) or int(k) != k or k < 1:
        raise ValueError(f"the mixture needs at least one direction, not k={k!r}")
    k = int(k)
    if not 0.0 < level < 1.0:
        raise ValueError(f"a confidence level lies strictly between 0 and 1, "
                         f"not {level!r}")
    alpha = 1.0 - level
    # the point mass at 0 carries 2⁻ᵏ, so a level at or below it needs no cut
    if alpha >= 1.0 - 0.5 ** k:
        raise ValueError(
            f"at level {level:g} the mixture of {k} one-sided directions puts "
            f"its {0.5 ** k:g} point mass at 0 above the level, so no positive "
            "cut exists")
    if k == 1:
        return float(chi2.ppf(2.0 * level - 1.0, 1))
    weights = [comb(k, j) / 2.0 ** k for j in range(k + 1)]

    def excess(c: float) -> float:
        return sum(w * chi2.sf(c, j) for j, w in enumerate(weights) if j) - alpha

    return float(brentq(excess, 1e-12, float(chi2.isf(alpha, k)), xtol=1e-12))


def _chi2_absolute(stats) -> float:
    """The weighted residual sum of squares ``report.layer2.delta_bic`` wants.

    ``Statistics.chi2`` is the *reduced* χ² (Σwd²/(N−P)), and the two models being
    compared have different P, so dividing by their own dof first would fold a
    second, unwanted ratio into the comparison.  The inverse of
    :func:`compute_statistics`' own division, clamp included.
    """
    return float(stats.chi2) * max(stats.n_points - stats.n_free_parameters, 1)


def effective_sample_size(n_points: int, esd_inflation: float | None) -> float:
    """The channel count a model-selection penalty may charge, N/f² (#270).

    Schwarz's BIC (1978, *Ann. Statist.* **6**, 461) and Hamilton's test
    (1965, *Acta Cryst.* **18**, 502) both assume N **independent**
    observations.  A powder residual is serially correlated, and the fit
    already measures by how much: ``f`` is :func:`berar_lelann_factor`
    (Bérar & Lelann 1991, *J. Appl. Cryst.* **24**, 1), the factor every
    reported esd is inflated by.  Dividing N by f² is the count at which the
    two answers agree: for one added parameter the reward term N_eff·ln(χ²_r/χ²_f)
    is then the parameter's own t² at its *inflated* esd, so ΔBIC > 0 exactly
    when t² > ln N_eff, and a parameter the esd column puts within 1σ of zero
    can no longer be decisive.

    A heuristic, not a theorem, and conservative in the direction the esds
    are: white residuals still give f ≈ 1.13 (:func:`berar_lelann_factor`'s
    caveat), so N_eff ≈ N/1.27 there.  Not :func:`effective_observations`,
    which answers a resolution question (how many reflections the points
    resolve); this answers an independence one.  ``esd_inflation`` of
    ``None`` (a fit too short to measure it) returns N unchanged.

    Chosen over M_ind on a measurement (WP-1417 task 3; 27 last-freed
    parameters across the refining acceptance suites plus an 11-case
    synthetic single-occupancy fit at 50 000 correlated points): at N/f²
    every |t| < 2.3 is refused and every |t| ≥ 2.6 admitted, where charging
    M_ind refused 8 of the 12 cases at |t| ≥ 2.6 it has a value for (up to
    t = 6.8), admitted one at t = 0.81 where M_ind exceeds N/f², and has no
    value for a joint fit.  That measurement predates 1.6, whose factor reads
    12-21 % lower on real residuals (#674).
    """
    if esd_inflation is None or not esd_inflation > 1.0:
        return float(n_points)
    return float(n_points) / (esd_inflation * esd_inflation)


def _structural_targets(free_paths: list[str]) -> list[tuple[int, str]]:
    """The columns an absorption screen asks about: (index, path) pairs.

    **Anchored at ``phases.``, never left as a bare suffix.**  The screen asks
    what a *structural* parameter — a phase scale, a displacement parameter, an
    occupancy — loses to a block that is not structural, so a path outside the
    structure answers a different question or none.  A suffix alone was true
    only while ``phases.i.scale`` was the one path ending in ``.scale``, and it
    has stopped being: ``instrument.background.scale`` (WP-1309) is a *member of
    the background block*, so screening it against that block projects a column
    onto a span that contains it and reports R² = 1.00 about every fit that
    frees it.  ``mode_fixed_path`` anchored the same test for the same reason
    one release earlier (WP-1119, ``vars.scale``).

    One function rather than the two copies this replaced, because the two
    screens are the same question asked of different blocks, and a target list
    that drifts between them is a difference nobody declared.

    What it deliberately does not reach: a caller's own variable
    (``vars.scale``), whose column is structural or not depending on what it
    ties to, which this function cannot see.  Screening it on its spelling is
    what went wrong above.
    """
    return [(k, p) for k, p in enumerate(free_paths)
            if p.startswith("phases.")
            and (p.endswith((".biso", ".scale", ".occ")) or ".adp." in p)]


def background_absorption(jac: np.ndarray, free_paths: list[str],
                          peak_prefixes: frozenset[str]) -> dict[str, float]:
    """How much of each structural parameter the background could reproduce.

    For parameter i with Jacobian column jᵢ and the background columns
    spanning B, the multiple correlation

        R²ᵢ = 1 − ‖jᵢ − P_B jᵢ‖² / ‖jᵢ‖²          (P_B = orthogonal projector)

    is the fraction of jᵢ's effect the background can imitate.  R² → 1 means
    the two are degenerate: the background absorbs Bragg intensity, biasing
    ADPs up and scales (hence QPA fractions) down *while Rwp improves* — the
    documented failure mode of over-flexible backgrounds.  Anisotropic ADP
    DOFs (``…adp.k``) are screened alongside Biso: more displacement freedom
    means more of it available to soak up a background error.

    Pairwise ρ is the wrong statistic for this: with ~100 spline coefficients
    each individual |ρ| stays small (~0.2) while the block collectively
    absorbs ~50 % of the parameter (measured).  The projection sees the block.

    ``jac`` must be the **full** Jacobian including any P-spline penalty rows
    — those rows are what makes a stiff background unable to imitate a peak,
    and dropping them overstates the risk by ~5× (measured: R² 0.46 → 0.08 at
    λ = 10⁴).

    **A held curve is outside the block, so this cannot see it** (#1569).
    The block is the background's *free* columns, and the fixed curve of a
    ``BackgroundFixedPlusChebyshev`` has none, so whatever its shape took
    from the reflections was taken before this screen looks (measured: a
    held SNIP curve that put a synthetic LaB₆'s La Biso 8.8 esd high scored
    0.011 here).
    """
    # Background-landing extra components join the block.  The statistic asks
    # what the *whole declared background* can imitate, and an explicit broad
    # hump is the sharpest form of the failure it exists to catch — one narrow
    # enough to sit under a reflection eats Bragg intensity exactly as a
    # too-flexible spline does, and unlike the spline it can do it with three
    # parameters.  Leaving it out would make the number *less* true the more of
    # the background's flexibility lives in humps.
    #
    # **Peak-landing components do not join it** (WP-1103).  Since the seam
    # gained a second member, ``instrument.extra_components.`` no longer means
    # "background": a ``PeakComponent`` is a declared sharp peak, is not in
    # ``y_background``, and sweeping its columns in here would report a
    # perfectly stiff background as absorbing whatever a declared holder line
    # happens to be correlated with.  ``peak_prefixes`` carries the dot-path
    # prefixes of the components that are *not* background, and it is
    # **required** rather than defaulted: a caller who forgets would silently
    # get the pre-1103 answer, which is the defaulted-``False`` shape WP-1076
    # names.  ``model.peak_components`` is where a caller gets it.
    #
    # The nonlinearity is not an objection: every column here is a linearisation
    # at the converged θ, the ``.biso`` and ``.scale`` targets included, and the
    # esds and correlations the guard sits beside are built from the same one.
    # What *was* an objection is a zero column — a component at its off state
    # contributes several — and that is handled once, in ``_span_basis``,
    # because it is a fact about spans and not about components.
    bg = [k for k, p in enumerate(free_paths)
          if (p.startswith("instrument.background.")
              or (p.startswith("instrument.extra_components.")
                  and not p.startswith(tuple(peak_prefixes))))]
    return block_projection_r2(jac, bg, _structural_targets(free_paths))


def _span_basis(jac: np.ndarray, cols: list[int]) -> np.ndarray:
    """Orthonormal basis (thin QR) for the span of the selected columns.

    The one QR both :func:`block_projection_r2` and
    :func:`one_parameter_gains` build their projections from — extracted so
    the two statistics cannot disagree about how a span is orthogonalised.

    **An exactly-zero column is dropped, because it is not in the span.**
    LAPACK's Householder QR returns a Q with orthonormal columns whatever the
    rank of A, so a zero column of A does not give a zero column of Q — it gives
    an *arbitrary* direction orthogonal to the rest, and ``q qᵀ`` then projects
    onto a space strictly larger than span(A).  Measured: a 3-column block with
    two zero columns reports R² = 1.00 for **every** target, which is a
    saturated guard on a block that can produce nothing.

    **Exactly** zero is the operative word, and it is why this filter changes
    no number that shipped before it.  No design row is ever zero (checked: the
    Chebyshev rows, the clamped-cubic B-spline rows and the 1/2θ air row all
    carry signal), and a parameter at its own off state does *not* produce
    one either — ``BackgroundPSpline.air_scatter`` at value 0 has its 1/2θ row
    as its column.  What does produce one is a **product**: an additive background
    peak at zero height has ∂y/∂2θ₀ = ∂y/∂Γ = h·(…) = 0 to the bit, so a
    declared peak freed at its default height hands this function two of them.

    All columns zero leaves an ``(n, 0)`` basis, whose projector is zero, i.e.
    "this block imitates nothing" — which is true.

    **A non-finite column is not dropped, and the caller owns that.**  A zero
    column demonstrably spans nothing; a NaN column spans something *unknown*,
    so dropping it would quietly narrow the span and understate every number
    built on it — the direction that silences a guard rather than tripping it.
    A caller that *fires* on a threshold withholds instead:
    :func:`block_projection_r2` returns ``{}`` on a non-finite block or
    nuisance set (WP-1130).  The two callers that only *rank*
    (:func:`one_parameter_gains`, ``strategy.suggest``) make no such check, so
    read this as a property of that one caller and not of this function's
    every consumer.
    """
    cols = [c for c in cols if np.any(jac[:, c])]
    q, _ = np.linalg.qr(jac[:, cols])
    return q


def _off_span(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    """``v`` minus its projection onto the orthonormal columns of ``q``.

    Works for a vector or a whole matrix of columns; ``q`` must come from
    :func:`_span_basis` (orthonormal), so the projector is ``q qᵀ``.
    """
    return v - q @ (q.T @ v)


def marginal_rows(jac: np.ndarray, resid: np.ndarray | None, n_kept: int,
                  ) -> tuple[np.ndarray, np.ndarray | None]:
    """The first ``n_kept`` columns of ``jac``, and ``resid``, with the span of
    the columns after them projected out.

    By the Frisch-Waugh-Lovell theorem (Frisch & Waugh, 1933, *Econometrica*
    1, 387; Lovell, 1963, *J. Am. Statist. Assoc.* 58, 993), a least-squares
    step and a covariance built on the answer are the ones the full matrix
    gives its first ``n_kept`` columns.  ``refine._answer_significance`` reads
    a phase marginal over a Pawley block's intensities this way (WP-2062).

    **A column the block absorbs whole comes back exactly zero**, so every
    consumer reads it as it reads a column with no gradient, which is what is
    left of it.  **The cut**, :data:`COLUMN_SEPARATION_FLOOR`, **is derived
    and not chosen**.  A unit column at angle φ to the
    block's span and its unit projection there give the equilibrated pair
    ``[[1, c], [c, 1]]``, c = cos φ, whose smaller eigenvalue is
    1 − c ≈ r²/2 for r = sin φ, the share of its length the column keeps.  The
    pseudo-inverse discards it when r²/2 < 2·:data:`PINV_RCOND`, that is
    when r < 2·√PINV_RCOND ≈ 6.3e-8.  That is the covariance's own cut for a
    pair exactly.  In a matrix of P columns λmax can reach P rather than 2, so
    the covariance's cut can be √(P/2) higher, 27 times at 1500 intensities.
    Discarded in the full matrix, the direction
    returns a small esd rather than none (:func:`discarded_directions`): of two
    phases on one cell, the hidden one's scale read hundreds of σ.  Where the
    block's lines are distinct or coincide, rounding leaves 1e-16 of a column
    in the span, far under the cut.  Where two of them lie 2e-7 to 1e-5 of a
    width apart it leaves 1e-4 to 1e-3, which the cut does not take.

    The projector is built from the block's normal matrix through the guarded
    inverse rather than by :func:`_span_basis`' QR, which took 1.0 s on 206
    intensities over 48 006 points against 0.36 s for this.  Forming that matrix
    squares the condition number, so the projection is applied twice: the
    second pass removes what rounding left of the first.  The block's columns
    are scaled inside the product rather than in a copy, which on 1500
    intensities over 48 000 points was 576 MB.
    """
    jac = np.asarray(jac, dtype=np.float64)
    kept, block = jac[:, :n_kept], jac[:, n_kept:]
    e, inv_d, s, _ = _equilibrated_normal(block)
    k = _psd_pinv(e, PINV_RCOND)
    if s is not None:
        block = block * s  # far columns only: their products would underflow
    k *= np.outer(inv_d, inv_d)

    def off(v: np.ndarray) -> np.ndarray:
        v = v - block @ (k @ (block.T @ v))
        return v - block @ (k @ (block.T @ v))

    out = off(kept)
    # norms rather than squares: a column of 1e-170 squares to zero (WP-1463)
    absorbed = column_norms(out) <= COLUMN_SEPARATION_FLOOR * column_norms(kept)
    out[:, absorbed] = 0.0
    return out, None if resid is None else off(np.asarray(resid, dtype=np.float64))


def extra_peak_absorption(jac: np.ndarray, free_paths: list[str],
                          peak_prefixes: frozenset[str]) -> dict[str, float]:
    """How much of each structural parameter a declared sharp peak could imitate.

    :func:`background_absorption`'s question asked of the *other* member of the
    component seam, and it is a different question with the same statistic: a
    declared peak sitting on a reflection is free to take that reflection's
    intensity, which is the shortcut a caller reaches for when they mean
    "ignore this bit" and declare a component instead of excluding a region.

    Reported and **not thresholded**: a number a reader judges, as the
    background's is.

    ``peak_prefixes`` is the same set :func:`background_absorption` excludes, so
    the two statistics partition the declared components between them rather
    than both claiming some.
    """
    block = [k for k, p in enumerate(free_paths)
             if p.startswith(tuple(peak_prefixes))] if peak_prefixes else []
    if not block:
        return {}
    return block_projection_r2(jac, block, _structural_targets(free_paths))


def block_projection_r2(jac: np.ndarray, block: list[int],
                        targets: list[tuple[int, str]],
                        nuisance: list[int] | None = None, *,
                        basis: np.ndarray | None = None) -> dict[str, float]:
    """R²ᵢ of each target column on the span of ``block``, keyed by path.

    The shared core of :func:`background_absorption` and
    :func:`roughness_absorption`: a thin QR of the block gives an orthonormal
    basis, and each target column is projected onto it.  Extracted rather than
    copied because the *statistic* is the reusable idea — "can this group of
    parameters, acting together, imitate that one?" — and a second hand-rolled
    copy would be free to drift from this one's clipping and degenerate-column
    handling.

    ``nuisance`` columns, when given, are projected out of the **whole**
    Jacobian first, making the result a *partial* R²: how much of the target
    the block can still explain once those parameters have taken whatever they
    can.  That matters whenever the nuisance directions are free anyway, and it
    is what makes the roughness number mean something (see
    :func:`roughness_absorption`).

    ``block``, ``nuisance`` and the indices in ``targets`` index columns of
    ``jac``.  A zero-norm target column is skipped rather than reported as 0 or
    1: it carries no information either way.  ``basis`` is the block's
    :func:`_span_basis` where the caller already has it, and is no use beside
    ``nuisance``, which changes the block's columns.

    **A non-finite column withholds rather than reports.**  One NaN entry
    anywhere in the block poisons the whole QR and every target comes back
    ``nan``; ``nan > threshold`` is ``False``, so the guard goes *silent* on
    the fit most likely to need it and
    ``FitReport.background.worst_absorption`` carries ``nan`` rather than a
    number (measured, WP-1130 — and ``np.any`` does not catch it, NaN being
    truthy).  So a non-finite **block** or **nuisance** column withholds the
    whole table, since the span it was part of is unknowable, and a non-finite
    **target** column is skipped like a zero-norm one.  Absence is a state
    every consumer already handles; ``nan`` is a number that compares
    ``False`` against everything.
    """
    if not block or not targets:
        return {}
    if nuisance and basis is not None:
        raise ValueError("basis= is the block's own span, before nuisance= "
                         "is projected out of it; pass one of them")
    jac = np.asarray(jac)
    if not np.all(np.isfinite(jac[:, block + list(nuisance or ())])):
        return {}
    if nuisance:
        jac = _off_span(_span_basis(jac, nuisance), jac)
    q = _span_basis(jac, block) if basis is None else basis
    out: dict[str, float] = {}
    for k, path in targets:
        # R² is scale-free, and a column of 1e-170 squares to zero (WP-1463)
        j = _column_in_range(jac[:, k])
        denom = float(j @ j)
        if not (denom > 0.0 and np.isfinite(denom)):
            continue
        resid = _off_span(q, j)
        out[path] = float(np.clip(1.0 - float(resid @ resid) / denom, 0.0, 1.0))
    return out


def _absorbed2(n_rows: int, q: np.ndarray | None, n_exact: int = 0) -> float:
    """What of ‖j‖² may be left outside span(F) and still be no column.

    A column's own error is :data:`FD_COLUMN_ERROR` × ``FD_STEP`` of it, and
    the errors of the free columns (``q``'s) and its own can add up, so the cut
    is √n of them, as :func:`resolved_correlation`'s is.  ``n_exact`` of the
    free columns carry no such error (a Pawley block's intensities, WP-1990)
    and are not counted.  Each column is asked alone, a group's members too, so
    a tie's gain cannot lose a member that scores by itself.  Projection
    rounding, √m·ε, is the floor under the cut, and until WP-2018 it was the
    whole of it: a width column 1e-6 of which stood outside the span scored a
    gain of 0 to 6 by the last digit of a start value.
    """
    from .least_squares import FD_STEP

    n = 1 + max((0 if q is None else q.shape[1]) - n_exact, 0)
    return max(n_rows * np.finfo(np.float64).eps ** 2,
               n * (FD_COLUMN_ERROR * FD_STEP) ** 2)


def _column_products(col: np.ndarray, q: np.ndarray | None, r: np.ndarray,
                     noise2: float) -> tuple[float, float] | None:
    """``(j̃ᵀr̃, j̃ᵀj̃)`` for one column with span(F) projected out.

    The single-column half of :func:`one_parameter_gains`, shared with
    :func:`one_parameter_shifts` so the gain and the shift cannot disagree
    about the projection.  ``r`` arrives already projected.  ``None`` for a
    column with no gradient; ``(0.0, 0.0)`` for one span(F) absorbs to within
    the column's own accuracy (:func:`_absorbed2`).
    """
    # scale-free, and a column of 1e-170 squares to zero
    j = _column_in_range(col)
    raw = float(j @ j)
    if raw <= 0.0:
        return None
    jt = _off_span(q, j) if q is not None else j
    denom = float(jt @ jt)
    if denom <= noise2 * raw:
        return 0.0, 0.0
    return float(jt @ r), denom


def one_parameter_shifts(jac: np.ndarray, resid: np.ndarray, block: list[int],
                         targets: list[tuple[int, str]], *, n_exact: int = 0,
                         ) -> dict[str, float | None]:
    """Each held target's shift over its esd, were it freed alone, keyed.

    One Gauss-Newton step from the current point on ``[F | j]`` moves the
    target by δ = −j̃ᵀr̃ / j̃ᵀj̃ (``r`` = w(y_obs − y_calc), ``J`` = ∂r/∂θ),
    and [(JᵀJ)⁻¹]_jj = 1/j̃ᵀj̃ by the Frisch-Waugh-Lovell theorem, so

        δ/σ = −j̃ᵀr̃ / √(χ̄² · j̃ᵀj̃),   χ̄² = min(χ²_red, 1),

    the signed square root of :func:`one_parameter_gains`' Rao score
    statistic (Rao, 1948, Proc. Camb. Phil. Soc. 44, 50) over χ̄².  Units
    cancel.

    σ is the esd the package's own shift test reads
    (``lm._max_shift_over_esd``, McCusker et al., 1999, J. Appl. Cryst. 32,
    36, §7): χ²_red over every row with the target counted free, read at no
    more than 1, and no Bérar-Lelann factor.  So this is the shift/esd the
    first cycle of a fit freeing the target would read, on the scale of
    ``Statistics.max_shift_over_esd``.  The cap matters where the held value
    is wrong: its misfit raises χ²_red, which would widen σ and shrink the
    number just where it grows.

    ``None`` where it cannot be measured: a column with no gradient, or one
    of which only its own error is left outside span(F) (:func:`_absorbed2`,
    which reads ``n_exact``).
    """
    from .lm import _SHIFT_CHI2_CAP

    jac = np.asarray(jac)
    r = np.asarray(resid, dtype=np.float64)
    chi2 = min(float(r @ r) / max(len(r) - len(block) - 1, 1), _SHIFT_CHI2_CAP)
    q = _span_basis(jac, block) if block else None
    if q is not None:
        r = _off_span(q, r)
    noise2 = _absorbed2(len(jac), q, n_exact)
    out: dict[str, float | None] = {}
    for col, key in targets:
        pair = _column_products(jac[:, col], q, r, noise2)
        if pair is None or pair[1] <= 0.0 or chi2 <= 0.0:
            out[key] = None
            continue
        num, denom = pair
        out[key] = -num / float(np.sqrt(chi2 * denom))
    return out


def _group_columns(jac: np.ndarray, cols: list[int], q: np.ndarray | None,
                   noise2: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(b, kept, unit)``: a group's columns with span(F) projected out.

    ``b`` holds the unit-norm projected columns, ``kept`` the position in
    ``cols`` of each, and ``unit`` how far one unit of ``b``'s coordinate moves
    the parameter.  A member span(F) absorbs (:func:`_absorbed2`), or
    with no gradient, has no column in ``b``.  Unit norm, because least squares
    cuts its rank relative to the largest column: two members 1e13 apart in
    their units were read as one, and the pair's gain came out below a
    member's own (WP-2115).  The joint gain and the bounded one
    (``strategy.suggest``) both read their columns here.
    """
    jg = jac[:, list(cols)]
    # a tiny member squares to zero and would be dropped below as dead (WP-1463)
    s = column_rescale(jg)
    if s is not None:
        jg = jg * s
    raw = np.einsum("ij,ij->j", jg, jg)
    if q is not None:
        jg = _off_span(q, jg)
    proj = np.einsum("ij,ij->j", jg, jg)
    kept = np.flatnonzero(proj > noise2 * raw)
    norms = np.sqrt(proj[kept])
    unit = (np.ones(len(kept)) if s is None else np.asarray(s)[kept]) / norms
    return jg[:, kept] / norms, kept, unit


def one_parameter_gains(jac: np.ndarray, resid: np.ndarray, block: list[int],
                        targets: list[tuple[int | list[int], str]], *,
                        basis: np.ndarray | None = None,
                        n_exact: int = 0) -> dict[str, float]:
    """Predicted Δχ² from freeing each target at the current point, keyed.

    The Rao score test (Rao, 1948, Proc. Camb. Phil. Soc. 44, 50) applied to
    the Gauss-Newton linearisation: with the currently-free columns ``F``
    projected out of both the candidate column and the residual
    (Frisch & Waugh, 1933, Econometrica 1, 387; Lovell, 1963,
    J. Am. Statist. Assoc. 58, 993),

        j̃ = (I − P_F) J_j,   r̃ = (I − P_F) r,
        Δχ²_j = (j̃ᵀ r̃)² / (j̃ᵀ j̃)

    is exactly the drop in Σr² that one linearised solve of ``[F | j]`` would
    achieve over ``F`` alone — the property test asserts that identity against
    an explicit lstsq.  It is scale-invariant (rescaling the column by any
    dp/du cancels), so no per-parameter finite-difference step heuristics are
    needed (contrast Toby, 2024, J. Appl. Cryst. 57, 175, which probes ±δ
    because GSAS-II's analytic derivatives are locked inside Hessian
    assembly), and at a converged minimum jᵀr ≈ 0 makes every gain ≈ 0, so no
    sign-consistency test is needed either.  Under H₀ (the parameter's true
    gain is zero) the statistic is ~χ²₁·χ²_red, which is what makes a noise
    floor of a few times χ²_red meaningful.

    A target's first element may be a *list* of column indices: the joint
    gain ‖P_{span(J̃_G)} r̃‖² of freeing the whole group at once (~χ²_k·χ²_red
    under H₀), computed by least squares so a rank-deficient group — the
    usual reason it *is* a group — never overcounts.

    ``jac`` and ``resid`` are the solver's weighted rows — penalty and
    restraint rows included, for the same reason :func:`background_absorption`
    demands the full layout.  ``block`` indexes the currently-free columns;
    empty means nothing is projected out.  ``basis`` is the block's
    :func:`_span_basis` where the caller already has it: the QR is the dear
    part of a call, and ``strategy.suggest`` makes one call per tie (WP-2115).
    ``n_exact`` is how many of the block's columns are exact (:func:`_absorbed2`).
    A zero-norm single column is
    skipped rather than scored (no leverage at this state, same convention as
    :func:`block_projection_r2`).  A column absorbed by span(F) *to within
    its own accuracy* (:func:`_absorbed2`) scores exactly 0.0: past that
    floor j̃ is noise, and (j̃ᵀr̃)²/(j̃ᵀj̃) on noise returns a number of order
    ‖r̃‖² that looks like a measured gain (measured: 0.19 on a σ ≈ 1 synthetic
    residual, against a true 0).  The floor is the Jacobian's accuracy, not
    policy — the caller's absorption gate handles merely ill-separated columns.
    """
    jac = np.asarray(jac)
    r = np.asarray(resid, dtype=np.float64)
    q = basis if basis is not None else _span_basis(jac, block) if block else None
    if q is not None:
        r = _off_span(q, r)
    noise2 = _absorbed2(len(jac), q, n_exact)

    out: dict[str, float] = {}
    for cols, key in targets:
        if isinstance(cols, (int, np.integer)):
            pair = _column_products(jac[:, cols], q, r, noise2)
            if pair is None:
                continue
            num, denom = pair
            out[key] = num * num / denom if denom > 0.0 else 0.0
        else:
            jg, kept, _ = _group_columns(jac, list(cols), q, noise2)
            if not len(kept):
                out[key] = 0.0
                continue
            beta, *_ = lapack.lstsq(jg, r, rcond=None)
            fitted = jg @ beta
            out[key] = float(fitted @ fitted)
    return out


def _displacement_like(path: str) -> bool:
    """Displacement freedom a low-angle intensity depression can hide in."""
    return path.endswith(".biso") or ".adp." in path


def _roughness_nuisance(path: str, peak_prefixes: frozenset[str]) -> bool:
    """Directions that are free anyway and would swamp the comparison.

    Roughness is a *multiplicative* correction, so it is trivially "scale-like":
    projected onto a block containing the phase scale it scores R² ≈ 0.95
    whatever the data (measured), which says nothing except that both rescale
    the pattern.  The scale and the background refine in every plan regardless,
    so the question worth asking is what is left of roughness *after* they have
    taken whatever they can — a partial R².

    A **background-landing** extra component is a background direction on the
    same footing (:func:`background_absorption` folds it into the *same* block,
    one function up): a declared hump is background flexibility the caller
    granted, so it is a nuisance to project out here too — three columns per
    hump left in the comparison would swamp the roughness/ADP partial R²
    exactly as the scale does.

    A **peak-landing** one is not (WP-1103).  ``peak_prefixes`` is the same set
    :func:`background_absorption` excludes and :func:`extra_peak_absorption`
    takes, so all three read one partition of the declared components: a
    declared sharp peak is not background flexibility, and projecting its
    columns out here would quietly shrink the very partial R² this screen
    reports.  Required rather than defaulted, for the reason stated one
    function up.
    """
    return (path.endswith(".scale")
            or path.startswith("instrument.background.")
            or (path.startswith("instrument.extra_components.")
                and not path.startswith(tuple(peak_prefixes))))


def roughness_absorption(jac: np.ndarray, free_paths: list[str],
                         peak_prefixes: frozenset[str]) -> dict[str, float]:
    """Two-way degeneracy between surface roughness and the ADPs (WP-0502).

    Surface roughness depresses low-angle intensity, which is exactly the
    signature an inflated Biso/ADP can reproduce.  Pitschke, Hermann & Mattern
    (1993) Table III is the canonical demonstration of the consequence:
    uncorrected, YBa₂Cu₃O₇ refines to Biso = −1.9 … −2.5 Å², and only the
    correction brings it back to 0.28–0.45 Å².  The degeneracy is real physics,
    so the answer is to *measure* it, not to hide it behind a good-looking Rwp.

    The phase scale and the background are treated as **nuisance** directions
    and projected out of everything first (see :func:`_roughness_nuisance`);
    without that step every number here saturates near 0.96 and says nothing.
    Both remaining directions are reported, because they answer different
    questions:

    * ``instrument.geometry.surface_roughness.*`` keys — how much of the
      roughness column the displacement block can still reproduce.
    * ``…biso`` / ``…adp.k`` keys — how much of that parameter the roughness
      block can reproduce.

    Reported and **not thresholded** (WP-2005).  With roughness planted on the
    patterns of three laboratories, a line at 0.9 fired on 7 of 9 fits that
    recovered it within 1.5 esd and on 6 of 9 cut to start at 40°, where b's
    esd was five to ten times larger.  So the esd separates the two and this
    number does not.

    Measured on a synthetic large-cell lab pattern with scale, background, both
    Biso and both Suortti parameters free, varying only the low-angle cutoff:

    ======================  =====  =====  =====  =====  =====
    lowest fitted 2θ          7°    15°    20°    30°    45°
    reflections below 40°     20     18     16     10      0
    R²(roughness b)         0.06   0.62   0.91   0.93   0.95
    ======================  =====  =====  =====  =====  =====

    i.e. the statistic tracks how many *reflections* fall in the range where
    the depression has a lever arm, rather than the nominal 2θ limit.

    As for :func:`background_absorption`, pairwise ρ is the wrong statistic (a
    block of many coefficients absorbs collectively while every individual |ρ|
    stays small) and ``jac`` must be the **full** Jacobian including any
    P-spline penalty rows.
    """
    rough = [k for k, p in enumerate(free_paths)
             if p.startswith("instrument.geometry.surface_roughness.")]
    disp = [(k, p) for k, p in enumerate(free_paths) if _displacement_like(p)]
    if not rough or not disp:
        return {}
    nuisance = [k for k, p in enumerate(free_paths)
                if _roughness_nuisance(p, peak_prefixes)]
    out = block_projection_r2(jac, [k for k, _ in disp],
                              [(k, free_paths[k]) for k in rough], nuisance)
    out.update(block_projection_r2(jac, rough, disp, nuisance))
    return out


def durbin_watson(delta: np.ndarray) -> float | None:
    """d = Σ(Δᵢ−Δᵢ₋₁)²/ΣΔᵢ² over weighted residuals ``delta`` (Hill & Flack,
    1987, J. Appl. Cryst. 20, 356, eq. 1), with ``None`` for a residual of
    nothing, where the ratio is 0/0.

    ``delta`` holds the fitted channels in pattern order, so a channel an
    excluded region removed never enters.  The two channels either side of
    that region do form a pair: one pair per gap, and on counting noise such a
    pair is drawn from the same distribution as any other.  This is the d on
    :class:`Statistics`.  :func:`~rietx.report.background._pooled_durbin_watson`
    is the variant for a mask with a gap at every peak, where the bridged
    pairs would be a large share of the sum.
    """
    delta = np.asarray(delta, dtype=np.float64)
    denom = float(np.sum(delta ** 2))
    if delta.size < 2 or denom <= 0.0:
        return None
    return float(np.sum(np.diff(delta) ** 2) / denom)


#: The 0.1 % point of the standard normal, as Hill & Flack (1987) print it in
#: Q's eq. 2.  Φ⁻¹(0.999) = 3.09023: the paper's own number, never tuned.
HILL_FLACK_Z = 3.0902


def durbin_watson_q(n: int, n_free: int) -> float:
    """Q = 2[(N−1)/(N−P) − 3.0902/(N+2)^½], Hill & Flack (1987), J. Appl.
    Cryst. 20, 356, eq. 2, after Theil & Nagar (1961), J. Am. Stat. Assoc. 56,
    793.

    The 0.1 % significance point of d for residuals with no serial correlation
    beyond what least squares itself leaves.  Under that null d has mean near
    2(N−1)/(N−P) and variance near 4/(N+2), and d < Q puts it :data:`HILL_FLACK_Z`
    standard deviations under the mean.  Requires N > P.
    """
    return 2.0 * ((n - 1) / (n - n_free) - HILL_FLACK_Z / float(np.sqrt(n + 2)))


def residual_is_noise(delta: np.ndarray, n_free: int) -> bool:
    """Whether the weighted residuals ``delta`` carry no run of same-sign
    neighbours: d ≥ Q (:func:`durbin_watson`, :func:`durbin_watson_q`).

    One-sided on purpose.  Hill & Flack also read d > 4 − Q, as neighbours of
    opposite sign, but the question here is whether peaks are left in the
    residual, and a peak is a run of one sign.  d depends on neither σ's scale
    nor the counts, so a pattern's esd convention cannot move this reading,
    which is why χ² is not used.

    With nothing to test (N ≤ P + 1, a residual of zero, or Q ≥ 4, which no d
    can reach) the answer is ``True``: a residual that cannot show structure
    shows none.
    """
    delta = np.asarray(delta, dtype=np.float64)
    n = delta.size
    d = durbin_watson(delta)
    if d is None or n <= n_free + 1:
        return True
    q = durbin_watson_q(n, n_free)
    return q >= 4.0 or d >= q


def count_free_parameters(model, table) -> int:
    """P for one pattern's fit: the table's free columns plus the Pawley
    intensity block ``run_least_squares`` appends after them (WP-2354).

    The one count every single-pattern reader of P takes: the stage's history
    node, the result's statistics, the live view's snapshot, the GUI's
    preview and background band, and the Durbin-Watson hold test.  The block
    is not a table path, so a reader counting ``table.free_paths`` alone
    reports a Pawley fit's GoF and χ² against a few parameters where the solve
    had hundreds.  A joint fit lays
    its blocks out per pattern (``least_squares._joint_aux_counts``).
    """
    pawley = getattr(model, "pawley", None)
    return len(table.free_paths) + (0 if pawley is None else int(pawley.n))


def compute_statistics(y_obs: np.ndarray, y_calc: np.ndarray, sigma: np.ndarray,
                       n_free: int, y_background: np.ndarray | None = None) -> Statistics:
    """The agreement indices of one fit (McCusker, Von Dreele, Cox, Louër &
    Scardi 1999, *J. Appl. Cryst.* **32**, 36-50, eqs 1-5).

    Raises ``ValueError`` when no channel carries a nonzero count with a
    nonzero weight, since Rwp, Rp and the expected R then have no
    denominator.  Indices a valid fit can leave unmeasured are ``None``
    instead: the background-subtracted Rwp where the net counts are zero, the
    Durbin-Watson d where the residual is, and both the Durbin-Watson d and
    the Bérar-Lelann factor on two channels or fewer.
    """
    y_obs = np.asarray(y_obs, dtype=np.float64)
    y_calc = np.asarray(y_calc, dtype=np.float64)
    w = 1.0 / np.asarray(sigma, dtype=np.float64) ** 2
    n = len(y_obs)
    diff = y_obs - y_calc

    swyo2 = float(w @ (y_obs * y_obs))
    if np.isnan(swyo2):
        raise ValueError(
            f"compute_statistics: Σw·y² over the {n} channels is NaN, so a "
            f"count or a σ is not a number; Rwp, Rp and the expected R cannot "
            f"be formed")
    if not swyo2 > 0.0:
        # the doors that fit refuse this first, naming the pattern
        # (``schemas.pattern.require_counts``); this is the backstop for a
        # caller who reached here another way, which used to meet a bare
        # ZeroDivisionError two lines down (WP-2334)
        raise ValueError(
            f"compute_statistics: none of the {n} channels holds a nonzero "
            f"count with a nonzero weight, so Rwp, Rp and the expected R "
            f"have no denominator")
    swd2 = float(w @ (diff * diff))
    rp = float(np.abs(diff).sum() / np.abs(y_obs).sum())
    rwp = float(np.sqrt(swd2 / swyo2))
    rexp = float(np.sqrt(max(n - n_free, 1) / swyo2))
    chi2 = swd2 / max(n - n_free, 1)

    rwp_bs = None
    if y_background is not None:
        net = y_obs - y_background
        denom = float(w @ (net * net))
        if denom > 0:
            rwp_bs = float(np.sqrt(swd2 / denom))

    delta = np.sqrt(w) * diff
    dw = durbin_watson(delta) if n > 2 else None

    return Statistics(
        rwp=rwp, rp=rp, rexp=rexp, chi2=chi2, gof=rwp / rexp,
        rwp_background_subtracted=rwp_bs, durbin_watson=dw,
        esd_inflation=berar_lelann_factor(delta) if n > 2 else None,
        n_points=n, n_free_parameters=n_free,
    )


def structure_r_factors(i_obs: np.ndarray, i_calc: np.ndarray,
                        multiplicity: np.ndarray
                        ) -> tuple[float | None, float | None, int]:
    """(R_Bragg, R_F, n) from partitioned integrated intensities.

    McCusker, Von Dreele, Cox, Louër & Scardi (1999), *J. Appl. Cryst.* **32**,
    36-50, §11:

        R_B = Σ_hkl |I(obs) − I(calc)| / Σ_hkl |I(obs)|            (14)
        R_F = Σ_hkl ||F(obs)| − |F(calc)|| / Σ_hkl |F(obs)|        (13)

    with I_hkl = m·F²_hkl, m the multiplicity — so this takes the intensities
    in exactly those units (see
    :meth:`~rietx.model.forward.CompiledModel.structure_intensity_partition`,
    which produces them) and recovers |F| = √(I/m) per reflection.  The two
    tags they carry in a CIF are ``_refine_ls_R_I_factor`` (the dictionary's
    own definition names it "R_B or R_Bragg") and ``_refine_ls_R_factor_all``.

    Both indices are **biased towards the structural model** — I(obs) is the
    observed pattern partitioned in proportion to I(calc), so a wrong model
    both predicts and receives the intensity it expects.  The paper says so
    where it defines them ("this is, of course, biased towards the structural
    model, but it gives an indication of the reliability of the structure") and
    is equally clear on what they are for: monitoring the *improvement* of a
    structural model, never judging one in isolation.

    Both are also **unweighted** — eq (14) carries no w — which is what makes a
    trace phase's value incomparable with the major phase's: a reflection the
    weighted fit barely constrains counts as much as one that dominates it, and
    a minor phase's windows sit under the major phase's peaks, so the counts the
    major phase failed to describe are handed out too.  Measured on 11-BM NAC
    with its 1.34 wt % CaF₂ (WP-1069, re-measured 2027-01-01): 0.038
    against 0.390, the whole of the impurity's misfit in four reflections at
    I(obs)/I(calc) of 2.2 to 2.3, every
    one of them under a strong NAC peak.  The weighted variant that answers this
    (Cox & Papoular, 1996, *Mater. Sci. Forum* **228-231**, 233) is not computed
    here.

    Reflections whose intensity could not be partitioned arrive as NaN and are
    dropped, and so are those :func:`primary_line_measured` leaves out: a
    reflection the fitted channels hold only a tail of.  ``n`` reports how many
    were summed.  Both values are ``None`` when
    no reflection survives or the denominator is zero — a fit with no
    scattering power to compare, not a perfect one.
    """
    i_obs = np.asarray(i_obs, dtype=np.float64)
    i_calc = np.asarray(i_calc, dtype=np.float64)
    mult = np.asarray(multiplicity, dtype=np.float64)
    keep = np.isfinite(i_obs) & np.isfinite(i_calc) & (mult > 0)
    if not np.any(keep):
        return None, None, 0
    io, ic, m = i_obs[keep], i_calc[keep], mult[keep]
    n = int(keep.sum())

    den_b = float(np.abs(io).sum())
    r_b = float(np.abs(io - ic).sum() / den_b) if den_b > 0 else None

    # |F| = √(I/m).  The net counts are signed, so a weak line's I(obs) can be
    # negative (issue #1552) and its |F| is then 0; I(calc) = m|F|² is
    # non-negative by construction.
    f_obs = np.sqrt(np.maximum(io, 0.0) / m)
    f_calc = np.sqrt(np.maximum(ic, 0.0) / m)
    den_f = float(f_obs.sum())
    r_f = float(np.abs(f_obs - f_calc).sum() / den_f) if den_f > 0 else None
    return r_b, r_f, n


def measured_mask(tt: np.ndarray, position: np.ndarray, fwhm: np.ndarray
                  ) -> np.ndarray:
    """Which peaks the fitted grid actually measured (WP-1071).

    True where a **fitted** channel lies within half the peak's own FWHM of
    its centre.  One criterion answers the two questions the range ends answer
    badly on their own: a peak whose top falls inside an excluded region was
    not observed however far inside ``tt_min``/``tt_max`` it sits (``tt`` is
    the fitted grid, so an excluded region is a hole in it — WP-1033's
    fitted-mask rule one rank down), and a peak just past an edge with half
    its area still on the detector was.

    Half a FWHM is the width at which the *top* of the peak — the part §2
    counts steps across, and the part an integrated intensity is actually
    determined by — is still on the grid.  A non-finite position (a reflection
    off the Ewald sphere) is False, never an error.
    """
    tt = np.asarray(tt, dtype=np.float64)
    pos = np.asarray(position, dtype=np.float64)
    width = np.abs(np.asarray(fwhm, dtype=np.float64))
    valid = np.isfinite(pos) & np.isfinite(width)
    if not len(tt):
        return np.zeros(pos.shape, dtype=bool)
    probe = np.where(valid, pos, tt[0])
    j = np.searchsorted(tt, probe)
    left = tt[np.clip(j - 1, 0, len(tt) - 1)]
    right = tt[np.clip(j, 0, len(tt) - 1)]
    nearest = np.minimum(np.abs(probe - left), np.abs(probe - right))
    return valid & (nearest <= 0.5 * width)


def primary_line_measured(model: "CompiledModel", values: dict[str, float],
                          ip: int) -> np.ndarray:
    """Which reflections of phase ``ip`` the fitted channels hold the top of, (N,) bool.

    :func:`measured_mask` asked of the **primary** emission line alone, which is
    the rule for an *intensity* read back off the pattern: a Fourier map's
    coefficients, and the sums of R_Bragg and R_F.  Past the end of the range or
    inside an excluded region only a tail is left, and its share is the counts
    under the tail over the tail's calculated ones, noise over almost nothing.
    :func:`count_unique_reflections` asks it of any line, since a reflection seen
    by one line is an observation; here the counts have to weigh the reflection,
    and a harmonic at 1 % of the primary puts reflections to half its d_min on
    the data with nothing but noise to weigh them by.  A monochromator box widens
    the line's top by its own width.

    A time-of-flight bank has one line and no box, and its peak carries four
    widths where a scan's carries two, so position is read as the first slot
    and the widths as every slot between it and the intensity
    (:func:`_reflection_peaks`' reading).  Both are in µs there, as the grid is.
    """
    peaks = model.phase_peaks(ip, values)
    pos, *widths, _ = peaks[0]
    fwhm = np.asarray(model.peak_fwhm(*widths))
    boxes = model.box_widths(values, peaks) if getattr(model, "box", False) else None
    if boxes is not None:
        fwhm = fwhm + np.asarray(boxes[0])
    return measured_mask(model.grid, pos, fwhm)


def count_unique_reflections(model: "CompiledModel",
                             values: dict[str, float]) -> int:
    """Unique reflections this pattern measured, summed over phases (WP-1071).

    The observation count of McCusker et al. (1999) §9 — "only the integrated
    intensities of the individual reflections can be considered unique
    observations".  One orbit representative is one reflection
    (``generate_reflections`` merges the Laue orbit already), and a reflection
    counts **once** however many emission lines put a peak on the grid: the
    Kα2 companion is the same reflection measured a second time, not a second
    observation.  It counts if *any* line was measured
    (:func:`measured_mask`) — the ``RefinementResult.ticks`` lesson, since a
    reflection whose Kα1 sits below the first fitted channel can still have
    its Kα2 on the grid.

    Positions and widths come from :meth:`~rietx.model.forward.CompiledModel.phase_peaks`
    at the values given, so this census can never disagree with the profile
    the fit drew.  Evaluate-only: nothing is written and nothing recompiles.

    This is the **raw** count and it over-counts, deliberately: two reflections
    at one 2θ are one observation and both are counted here.
    """
    return len(_reflection_peaks(model, values))


#: The observation/parameter band of McCusker, Von Dreele, Cox, Louër &
#: Scardi (1999) §9: "the observation/parameter ratio should be at least three
#: and preferably five".  Quoted, never tuned — these are the paper's numbers
#: and the only thing this package does with them is say which side of them a
#: fit landed on.
OBS_PER_PARAMETER_MIN = 3.0
OBS_PER_PARAMETER_PREFERRED = 5.0

#: The convergence band of McCusker et al. (1999) §7: a refinement has
#: converged when the maximum shift/esd in the final cycle is ≤ 0.1.  Quoted,
#: never tuned.  No source module compares against it (WP-2004's inventory,
#: 2026-12-20); on a fit that stopped on its iteration budget the measured
#: quantity (``Statistics.max_shift_over_esd``) says *how far* the solve was
#: still moving in esd units.  The stop a plan's last stage runs quotes the same
#: number as ``schemas.plan.SHIFT_OVER_ESD_TOL`` (WP-2317 R6), held equal by
#: test; that one reads the undamped step, this one the damped step taken.
MAX_SHIFT_CONVERGED = 0.1

#: Half-width of a reflection's interval, in its own FWHMs — Altomare et al.
#: (1995) §2(b), where α = 2 is the default and the paper's own α = 4 check
#: lands 6.5 % lower on average (max 13.3 %), so α = 2 "provides a value of
#: M_ind a little bit larger than the correct value".  Their reason for the
#: smaller value was compute time; ours is that their tabulated M_ind, the only
#: numbers anyone can compare against, were measured at it.
EFFECTIVE_OBS_ALPHA = 2.0


def _reflection_peaks(model: "CompiledModel", values: dict[str, float]):
    """Per measured reflection: its interval, and the peaks inside it.

    One entry per reflection over every phase — ``(lo, hi, [(pos, widths,
    intensity, kernel), …], d)``, the list running over emission lines,
    ``kernel`` the line's box or tail keyword for ``profile_at`` and ``d`` the
    reflection's spacing at the cell in ``values`` (WP-2344, what
    :func:`_effective_fractions` bins by).  A reflection the
    grid did not measure (:func:`measured_mask`) is left out entirely, so this
    census and :func:`count_unique_reflections` are the same set of
    reflections by construction.

    The interval is Altomare et al. (1995) §2(b), ``2θ_k ± α·FWHM_k``, plus
    half a monochromator box's width each way where one is live (the paper's
    FWHM is the line's, and a box flattens the line that wide; WP-2324).
    Where the instrument's tail is live the FWHM is the tailed line's own
    (``CompiledModel.peak_fwhm(..., tail=)``, WP-2351): ±α of it holds about
    the share of a tailed line's area that the paper's interval holds of an
    untailed one, where widening by the whole |m| on the tail's side held
    more (0.96 against 0.84 at η = 1,
    ``docs/wp/2351-measure/grouping_width.py``).  The interval is
    **widened to cover every line**: a Kα doublet's second lobe is part of the
    same reflection's intensity, and an interval around the primary line alone
    would cut it off.  With one emission line this is exactly the paper's
    interval.

    **Axis-blind, and it has to be**: the census is a count of resolved
    reflections and an integral of one profile against its neighbours, neither
    of which is a statement about an angle.  So the position is read as slot 0,
    the intensity as the last slot and *everything between* as the shape's own
    width parameters — two on the constant-wavelength pseudo-Voigt, four on a
    time-of-flight bank's back-to-back pair — and handed straight back to the
    model's own ``peak_fwhm`` and ``profile_at``.  Nothing here knows how many
    there are, which is what stops this function acquiring a second opinion
    about the profile.
    """
    out = []
    alpha = EFFECTIVE_OBS_ALPHA
    for ip in range(len(model.phases)):
        if not len(model.phases[ip].reflections):
            # defensive: a phase with no reflection in the fit range never
            # reaches here today, because ``compile_model`` computes positions
            # for the same empty list and raises first.  Answered rather than
            # propagated, so a census is never the thing that fails.
            continue
        lines = model.phase_peaks(ip, values)
        if model.mag_split(ip):
            # WP-1343: a phase whose magnetic component has its own frozen
            # family carries two images of each reflection at one position,
            # nuclear and magnetic, with their own widths; the component-0
            # peaks alone would give a magnetic-only reflection no intensity.
            # They join as further images, exactly as an emission line does.
            lines = [*lines, *model.phase_peaks(ip, values, component=1)]
        seen: np.ndarray | None = None
        cooked = []
        # WP-2324: each line's monochromator box widths, None while off; a
        # flight-time bank has no box (``compile_tof_model`` refuses one).
        # WP-2351: each line's tail extents likewise, and never beside a box
        boxes = ((model.box_widths(values, lines) if getattr(model, "box", False)
                  else None) or [None] * len(lines))
        tails = ((model.tail_extents(values, lines)
                  if getattr(model, "inst_tail", None) is not None
                  else None) or [None] * len(lines))
        for line, box, tail in zip(lines, boxes, tails, strict=True):
            pos = np.asarray(line[0], dtype=np.float64)
            widths = [np.asarray(w, dtype=np.float64) for w in line[1:-1]]
            fwhm = model.peak_fwhm(*widths)
            ok = measured_mask(model.grid, pos, fwhm)
            seen = ok if seen is None else (seen | ok)
            # the interval reads a tailed line's own FWHM (WP-2351); the
            # measured mask keeps count_unique_reflections' width
            span = (fwhm if tail is None
                    else model.peak_fwhm(*widths, tail=np.asarray(tail, dtype=np.float64)))
            cooked.append((pos, widths,
                           np.asarray(line[-1], dtype=np.float64), span,
                           None if box is None else np.asarray(box, dtype=np.float64),
                           None if tail is None else np.asarray(tail, dtype=np.float64)))
        if seen is None:
            continue
        # read off ``values`` by name, as ``phase_peaks`` reads it: a
        # time-of-flight model has no ``_phase_cell`` (axis-blind, above)
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = np.asarray(d_spacings(model._row_index(model.phases[ip], values), *cell),
                       dtype=np.float64)
        for k in np.flatnonzero(seen):
            peaks, edges = [], []
            for p, ws, i, f, bx, tl in cooked:
                if not (np.isfinite(p[k]) and np.isfinite(f[k])):
                    continue
                kernel = ({} if bx is None and tl is None
                          else {"box": float(bx[k])} if bx is not None
                          else {"tail": float(tl[k])})
                peaks.append((float(p[k]), tuple(float(w[k]) for w in ws),
                              float(i[k]), kernel))
                # a box widens the line's flanks by half its width each way,
                # so the interval does too (WP-2324); 0 while the box is off.
                # A tail is already in ``f``, the tailed line's FWHM (WP-2351)
                half = alpha * float(f[k]) + (0.0 if bx is None else 0.5 * float(bx[k]))
                edges.append((float(p[k]) - half, float(p[k]) + half))
            if not peaks:
                continue
            out.append((min(e[0] for e in edges), max(e[1] for e in edges),
                        peaks, float(d[k])))
    return out


def effective_observations(model: "CompiledModel", values: dict[str, float]
                           ) -> float | None:
    """M_ind — Altomare, Cascarano, Giacovazzo, Guagliardi, Moliterni, Burla &
    Polidori (1995), *J. Appl. Cryst.* **28**, 738-744.

    The count of §9 corrected for overlap.  Two reflections at one 2θ are one
    observation; two that partly overlap are somewhere between one and two,
    because the profile shape still says how to split them.  The paper turns
    that into a number per reflection: over its own interval
    (:data:`EFFECTIVE_OBS_ALPHA`), the **fraction of its area on which it is
    the strongest** of the reflections overlapping it,

        M_ind = Σ_k I'_k / I_k ,   I'_k = I_k − ∫_{χ_k} |F_k|²G(Δθ_k) d(2θ),

    where χ_k is the part of k's interval where some overlapping reflection l
    stands higher.  A reflection standing alone contributes 1; the weaker of an
    exactly coincident pair contributes 0, so the pair is one observation — the
    paper's Fig. 1.

    Three things a reader has to know before quoting it:

    * **The paper's own caveat, which McCusker et al. (1999) §9 repeats: this
      "may not have a rigorous basis".**  It is an estimate of how much
      information a pattern holds, not a theorem about it.
    * **A tie counts once, for the first reflection of the list.**  Coincident
      reflections a Le Bail or Pawley start gives equal intensities stay equal
      to rounding, since the data cannot tell them apart, so "stands higher"
      is decided by the last bit unless a tie is named.  Two profiles within
      :data:`_TIE_RTOL` of each other are one height, and the earlier one owns
      it.  In cubic Laue class m-3, (hkl) and (khl) are such a pair.
      An intensity below machine epsilon of the strongest is raised to that
      floor, since an empty line computes to exactly 0 or to a rounding above
      it (WP-2018).
    * **The integral runs over the fitted channels**, so an excluded region
      removes area from I_k the way it removes a reflection from the count, and
      the shape function is the **symmetric** profile
      (:meth:`~rietx.model.forward.CompiledModel.profile_at`) — the object a
      full-pattern decomposition program reports, and what the paper's G is.
      The FCJ axial convolution is not applied; it moves area within roughly
      the same interval rather than changing which reflection stands higher.

    **One deviation from §2(d), taken on a measurement.**  The paper compares k
    against every reflection whose interval intersects k's, evaluated wherever k
    is; this compares k against the pointwise maximum of the reflections whose
    **own** interval reaches that channel.  A competitor is then dropped in the
    far tail past its own ±α·FWHM, where a pseudo-Voigt is a few per cent of its
    height — so this can only run *high*, and the pairwise form is O(pairs ×
    channels) where this is linear in the channels covered.  Measured across
    eight configurations (LaB6/Cu Kα and a 235-reflection cubic cell, each swept
    over Lorentzian size broadening from none to total): **+0.00 % to +0.74 %**,
    against the estimator's own α = 2 → α = 4 spread of 6.5 % average and 13.3 %
    maximum, which the paper reports for the same quantity.  The cost it buys is
    923 ms → 14 ms on the worst of those eight, and quadratic → linear as the
    pattern gets denser.

    ``None`` when no reflection was measured at all.
    """
    return _effective_from_census(model, _reflection_peaks(model, values))


def _effective_from_census(model: "CompiledModel", census) -> float | None:
    """:func:`effective_observations` on a census already taken — so
    :func:`data_support` pays for one pass rather than two."""
    fractions = _fractions_from_census(model, census)
    return None if fractions is None else _sum_in_order(fractions)


def _sum_in_order(terms) -> float:
    """Left to right, one term at a time: the float M_ind has always been,
    which neither ``np.sum``'s pairwise sum nor 3.12's compensated ``sum()``
    reproduces."""
    total = 0.0
    for t in terms:
        total += float(t)
    return float(total)


def _effective_fractions(model: "CompiledModel", values: dict[str, float]
                        ) -> tuple[np.ndarray, np.ndarray] | None:
    """Each measured reflection's term of :func:`effective_observations`,
    with its d-spacing (WP-2344).

    Returns ``(d, fraction)``, one entry per reflection
    :func:`count_unique_reflections` counts, in the census order (phase by
    phase, each phase's frozen reflection list in order).  ``fraction`` is
    Altomare et al. (1995)'s I'_k/I_k: the share of reflection k's area on
    which no overlapping reflection stands higher, 1 for a reflection
    standing alone and 0 for the weaker of an exactly coincident pair.  The
    fractions sum to :func:`effective_observations` exactly, in this order.
    ``d`` is in Å at the cell in ``values``.  ``None`` where
    :func:`effective_observations` is ``None``.

    The fraction is a per-reflection reading of an estimate the paper itself
    says "may not have a rigorous basis" (:func:`effective_observations`).
    An exact coincidence lowers it at any resolution, so a cubic cell's
    (300)/(221) pair reads as overlap however sharp the peaks are.
    """
    census = _reflection_peaks(model, values)
    fractions = _fractions_from_census(model, census)
    if fractions is None:
        return None
    return np.array([entry[3] for entry in census], dtype=np.float64), fractions


#: How many shells :func:`_effective_shells` cuts a pattern's measured
#: reflections into, each holding as near an equal share of them as the
#: count allows.  A report's resolution, never a threshold: nothing reads a
#: shell to decide anything.  *(Chosen: WP-2344, 2026-12-08 — ten
#: equal-count shells, the shape of a single-crystal merging table's
#: resolution shells (docs/practice.md § Where overlap sets in); fine enough
#: that the shell where the fraction falls brackets the d at which it falls,
#: coarse enough that each mean is over a tenth of the reflections.)*
_DATA_SUPPORT_SHELLS = 10


def _effective_shells(d: np.ndarray, fraction: np.ndarray, *,
                     n_shells: int = _DATA_SUPPORT_SHELLS
                     ) -> list[DataSupportShell]:
    """:func:`_effective_fractions` binned by d, largest d first (WP-2344).

    The reflections are sorted by d, descending (equal d keep census order,
    ``symmetry._order_by_d``), and split into ``min(n_shells, N)`` shells of equal
    count as nearly as the count allows (the first ``N mod n`` shells take one
    more).  Each shell reports its d limits, its count and the sum of its
    fractions, the shell's share of M_ind.  Coincident reflections can fall
    either side of a shell boundary, so two adjacent shells may share a limit.

    Gates nothing and cuts nothing: the d at which the mean fraction falls is
    the reader's to read (``docs/rulings.md`` § Triggers, a verdict on a
    threshold over a fit quantity).
    """
    d = np.asarray(d, dtype=np.float64)
    fraction = np.asarray(fraction, dtype=np.float64)
    if int(n_shells) < 1:
        raise ValueError(f"n_shells must be at least 1, got {n_shells!r}")
    if d.shape != fraction.shape:
        raise ValueError(
            f"d and fraction must be one entry per reflection, got shapes "
            f"{d.shape} and {fraction.shape}: pass _effective_fractions' pair")
    if not len(d):
        return []
    order = _order_by_d(d)
    shells = []
    for idx in np.array_split(order, min(int(n_shells), len(d))):
        shells.append(DataSupportShell(
            d_res_low=float(d[idx].max()), d_res_high=float(d[idx].min()),
            n_unique_reflections=int(len(idx)),
            n_effective_observations=_sum_in_order(fraction[idx])))
    return shells


#: Two reflections' profiles this close at a channel, relative, are one height
#: (:func:`effective_observations`, the tie).  Coincident reflections of equal
#: intensity differ by rounding alone; any value between that and a real
#: difference of intensity gives the same count.  An intensity under machine
#: epsilon of the pattern's strongest is raised to that floor first, so lines
#: of no intensity differ by position and width alone (WP-2018).
_TIE_RTOL = 1e-6


def _fractions_from_census(model: "CompiledModel", census) -> np.ndarray | None:
    """Each census entry's Altomare fraction, in census order.

    A channel belongs to the first reflection that reaches the highest profile
    there to :data:`_TIE_RTOL`, and is lost to every other one.

    An intensity under the strongest one's rounding is no intensity: a
    superlattice line the atoms leave empty carries 1e-29, and which of two
    such lines stood higher was the last digit's to say.  All of them take one
    equal height, so their positions and widths share out the overlap, as for
    two lines of equal intensity (WP-2018).
    """
    tt = np.asarray(model.grid, dtype=np.float64)
    if not census or not len(tt):
        return None

    nothing = np.finfo(np.float64).eps * max(
        (abs(p[2]) for _lo, _hi, peaks, _d in census for p in peaks), default=0.0)
    profiles: list[tuple[int, int, np.ndarray]] = []
    top = np.full(len(tt), -np.inf)
    for lo, hi, peaks, _d in census:
        peaks = [(pos, widths, nothing if abs(intensity) < nothing else intensity,
                  kernel) for pos, widths, intensity, kernel in peaks]
        i0 = int(np.searchsorted(tt, lo, side="left"))
        i1 = int(np.searchsorted(tt, hi, side="right"))
        if i1 - i0 < 2:
            # fewer than two fitted channels in the interval: no area to
            # integrate, and no basis to call it dominated either
            profiles.append((i0, i1, np.zeros(0)))
            continue
        own = _peak_sum(model, tt[i0:i1], peaks)
        profiles.append((i0, i1, own))
        np.maximum(top[i0:i1], own, out=top[i0:i1])

    out = np.ones(len(profiles), dtype=np.float64)
    owned = np.zeros(len(tt), dtype=bool)
    for k, (i0, i1, own) in enumerate(profiles):
        if len(own) < 2:
            continue
        mine = (own >= top[i0:i1] * (1.0 - _TIE_RTOL)) & ~owned[i0:i1]
        owned[i0:i1] |= mine
        x = tt[i0:i1]
        area = float(np.trapezoid(own, x))
        if area <= 0.0:
            continue
        dominated = np.where(mine, 0.0, own)
        out[k] = 1.0 - float(np.trapezoid(dominated, x)) / area
    return out


def _peak_sum(model: "CompiledModel", x: np.ndarray, peaks) -> np.ndarray:
    """One reflection's own profile on ``x`` — every emission line summed.

    The lines are summed because they are one reflection: the Kα2 lobe is the
    same |F|² measured again, and it competes with a neighbour's Kα1 exactly as
    the primary lobe does.
    """
    out = np.zeros(x.shape, dtype=np.float64)
    for pos, widths, intensity, kernel in peaks:
        # the box or tail keyword only where one is drawn: a flight-time
        # bank's ``profile_at`` has neither (WP-2324, WP-2351)
        out = out + intensity * np.asarray(
            model.profile_at(x - pos, *widths, **kernel), dtype=np.float64)
    return out


def structural_free_paths(table: "ParameterTable") -> list[str]:
    """The free columns McCusker §9's count is about: each one that moves an atom.

    McCusker, Von Dreele, Cox, Louër & Scardi (1999), *J. Appl. Cryst.* **32**,
    36-50, §9, count the structural parameters, the ones the integrated
    intensities pay for.  A column is one when it **is** an atom entry or
    **reaches** one, whatever its own name (WP-2067, issue #1250): a mode
    amplitude (``…distortion_modes.modes.K.amplitude``) reaches x, y, z through
    affine rows of C; a named variable ``vars.X`` reaches the coordinate DOF or
    Biso it is tied to, which is then not free itself; a rigid body's origin,
    rotation and twists reach its atoms through the derived block that writes
    them.  A test on the free path's *name* saw none of the three — the rule
    "a freeze resting on flatness needs the other reading of C" (WP-1342)
    applied to a count.

    The reach is :meth:`~rietx.params.vector.ParameterTable.column_reach`, one
    read of the constraint map that already carries each derived row's
    declared reach.  What that read cannot say is *which input* of a block
    carried it, and a block's :attr:`~rietx.params.derived.DerivedBlock.
    frame_inputs` are the exception: a body reads its phase's cell only to
    turn Å into fractions, so through C the cell reaches every body atom, while
    §9 excludes it because peak positions pay for it.  So an atom row a block
    writes is not tested directly; a column reaches it through the block's
    other inputs instead, each counted where the block's
    :meth:`~rietx.params.derived.DerivedBlock.reach_pattern` says it moves an
    atom.  Blocks are walked last to first, since a later block may read an
    earlier one's output (a rider on a body atom).

    **A superset of the name test**: every free atom entry reaches itself, so a
    fit with no tie onto an atom, no variable and no block counts exactly what
    the glob counted.  In :attr:`~rietx.params.vector.ParameterTable.
    free_paths` order.
    """
    written = table.derived_paths()
    moves_atom = {e.path for e in table.entries
                  if fnmatch.fnmatchcase(e.path, STRUCTURAL_PARAMETER_GLOB)
                  and e.path not in written}
    for block in reversed(table.derived):
        pattern = np.asarray(block.reach_pattern(), dtype=bool)
        frame = set(block.frame_inputs)
        out_moves = np.array(
            [q in moves_atom or fnmatch.fnmatchcase(q, STRUCTURAL_PARAMETER_GLOB)
             for q in block.outputs], dtype=bool)
        for k, q in enumerate(block.inputs):
            if q not in frame and bool((pattern[:, k] & out_moves).any()):
                moves_atom.add(q)
    reach = table.column_reach()
    return [p for p in table.free_paths
            if any(q in moves_atom for q in reach[p])]


def data_support(model: "CompiledModel", values: dict[str, float],
                 table: "ParameterTable") -> DataSupport:
    """Assemble :class:`~rietx.schemas.results.DataSupport` for a finished fit.

    Evidence, not a gate: nothing here refuses anything, and the band it is
    read against (three, preferably five — McCusker et al. 1999 §9) lives in
    the report rather than in this function.  The structural count is
    :func:`structural_free_paths` of ``table``, the fit's own table, since
    what a column moves is a fact about the constraint map and not about its
    name (WP-2067).
    """
    census = _reflection_peaks(model, values)
    n_refl = len(census)
    fractions = _fractions_from_census(model, census)
    m_ind = shells = None
    if fractions is not None:
        m_ind = _sum_in_order(fractions)
        shells = _effective_shells(
            np.array([entry[3] for entry in census], dtype=np.float64), fractions)
    n_struct = len(structural_free_paths(table))
    return DataSupport(
        n_unique_reflections=n_refl,
        n_effective_observations=m_ind,
        shells=shells,
        n_structural_parameters=n_struct,
        observations_per_parameter=(float(n_refl / n_struct) if n_struct
                                    else None),
        effective_observations_per_parameter=(
            float(m_ind / n_struct) if (n_struct and m_ind is not None)
            else None),
    )
