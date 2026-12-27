"""Projected conjugate gradients for one bounded step of a large block.

:func:`projected_cg` minimises the damped quadratic model over a box, the step
:mod:`.lm` takes above its :data:`.lm.BVLS_MAX_COLUMNS`, where only a Pawley
block reaches (WP-1953).  The rest of the module is its factorisations.

The name is the method it replaced, "BCCG" in the comments below: the bound
constrained conjugate gradient of Coelho, A. A. (2005). *J. Appl. Cryst.*
**38**, 455-461.  That clamps a variable at its bound inside the CG recurrence
and drops it from the loop.  On the Pawley blocks that cross the cut it was
wrong in sign: its model value was positive at most λ > 0 on FAP.XRA's 343
columns, up to 6e6 times the size of the best value, because a clamped
variable moves *less* than the CG step assumed while the residual is updated
as if it had not.  The stage then spent its budget raising λ.  Projected CG
stops at a bound instead of projecting past it.  Its projected search
(WP-2011) projects only a finished CG direction, and keeps the point only
where the model has fallen, so that defect cannot recur there.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy import sparse
from scipy.linalg import LinAlgError, cho_factor, cho_solve
from scipy.sparse.linalg import splu

#: :func:`projected_cg` stops on a face once the free gradient falls to this
#: fraction of the starting gradient's norm.  Far tighter than BCCG's own stop
#: (1e-4 on the *squared* residual, 1e-2 on its norm): run with that stop
#: instead, FAP's ``profile`` stage needed 341 evaluations
#: against 20 (WP-1953).
_PCG_TOL = 1e-10
#: Hessian products one :func:`projected_cg` solve may spend, per variable.
#: Measured on 24 systems of 11-BM NAC's Pawley fit (1 493-1 499 columns):
#: unbudgeted, a solve at λ = 0 took up to 11 s, and 2n held every one under
#: 0.64 s.  The whole fit still converges every stage, at Rwp 0.12620721
#: (0.12620514 unbudgeted), in 71 s on macOS arm64 (WP-1953).
_PCG_BUDGET_PER_VARIABLE = 2
#: Armijo fraction and halving cap of the Cauchy point's projected search
_CAUCHY_ARMIJO = 1e-4
_CAUCHY_HALVINGS = 60


def _model(H: np.ndarray, g: np.ndarray, y: np.ndarray) -> float:
    return 0.5 * float(y @ (H @ y)) - float(g @ y)


def _cauchy_point(H: np.ndarray, g: np.ndarray, lo: np.ndarray,
                  hi: np.ndarray) -> np.ndarray:
    """The projected steepest-descent point: start at the unconstrained
    minimiser along ``g``, project onto the box, and halve the step until the
    model falls by the Armijo fraction of its first-order prediction
    (Moré, J. J. & Toraldo, G. (1991). *SIAM J. Optim.* **1**, 93-113, the
    projected search)."""
    curvature = float(g @ (H @ g))
    if curvature <= 0.0 or not np.any(g):
        return np.zeros_like(g)
    t = float(g @ g) / curvature
    for _ in range(_CAUCHY_HALVINGS):
        y = np.clip(t * g, lo, hi)
        if _model(H, g, y) <= -_CAUCHY_ARMIJO * float(g @ y):
            return y
        t *= 0.5
    return np.zeros_like(g)


class Unsettled(RuntimeError):
    """:func:`projected_cg`, told to settle, will not reach the box's
    minimiser."""


def projected_cg(H, g: np.ndarray, lo: np.ndarray, hi: np.ndarray, *,
                 budget: int | None = None,
                 check: Callable[[], None] | None = None,
                 start: np.ndarray | None = None,
                 must_settle: bool = False
                 ) -> tuple[np.ndarray, np.ndarray]:
    """Minimise ``½yᵀHy − gᵀy`` over ``lo ≤ y ≤ hi`` by projected conjugate
    gradients, the step :mod:`.lm` takes above its BVLS cut (WP-1953).

    ``H``, dense or ``scipy.sparse``, is symmetric positive semi-definite and
    ``lo ≤ 0 ≤ hi``, so y = 0 is feasible.  The method is the subspace step of
    Lin, C.-J. & Moré, J. J. (1999). *SIAM J. Optim.* **9**, 1100-1127,
    started from the Cauchy point:

    1. **The Cauchy point** (:func:`_cauchy_point`) fixes the variables a
       steepest-descent step already pushes onto a bound.
    2. **CG on the free variables**, from a residual recomputed at the current
       point.  Where the free block has its complete factor, dense or
       sparse, CG runs on the face ignoring the bounds, which is the face's
       Newton step, and a **projected search** along it
       (:func:`_projected_search`, Lin & Moré §4) puts every variable it
       carries past a bound on that bound at once.  Otherwise a CG step that
       would leave the box is cut at the first bound it meets, that variable
       is put *on* the bound and fixed, and CG restarts.
    3. **Release.**  Once CG converges on a face, a fixed variable whose
       gradient points into the box is freed, and step 2 runs again; with none
       to free the face's minimiser is the box's.

    Every CG segment lowers the model, the cut one included, and so does
    every accepted search point, so the step always descends, which is what
    BCCG's projection past a bound could not promise.  The search projects a
    *finished* direction and keeps a point only if the model falls by the
    Armijo fraction; BCCG projected inside the recurrence and kept updating
    the residual as if it had not.  ``budget`` caps the Hessian products
    (default :data:`_PCG_BUDGET_PER_VARIABLE` per variable), a search trial
    included; a solve that spends it returns the best point so far, still a
    descent step.

    **The free block is preconditioned by its complete factor**: a direction
    is then the face's Newton step, so CG on a face ends in one product.  A
    dense H takes the Cholesky factor (WP-2011), a sparse H its sparse
    counterpart (:func:`_sparse_factor`, WP-2315).  A face whose free
    variables the last factorisation covered is solved through that factor
    (:class:`_FaceFactors`, WP-2315), and refactored only where its CG spends
    :data:`_RESTRICTED_PRODUCTS` without reaching its floor.  The walk fixes
    one or two variables a face, and refactoring each one cost
    ``bigcell-pawley-120`` (1 575-1 583 columns, macOS arm64) 1 072 sparse
    factorisations in 50 solves, half the fit.  Reused, it took 152, the
    same variables ended on a bound in every solve and every step agreed to
    4e-11 of its largest component.  The step length is
    ``(r·z)/(pᵀHp)`` with ``z = M⁻¹r``, which is the exact line minimiser
    along p because ``p·r = r·z`` holds for any preconditioner, so every
    segment lowers the model.  A block that is not numerically positive
    definite has its diagonal raised until it factors (:func:`_factor`, as
    Lin & Moré's ICFS does): at λ = 0 a pseudo-symmetric Pawley block is
    singular, and the worst systems of two such candidates had 23-54
    eigenvalues within 2e-15 of zero, some negative.  Unshifted, 260 of 893
    and 234 of 835 factorisations failed on two such validations, and the
    face step there was unpreconditioned CG.  Where no shift factors the
    block, or a direction has ``r·z ≤ 0``, CG takes the unpreconditioned
    direction r, cut at the first bound, and a switch between the two
    restarts the recurrence (β = 0).

    **A sparse H took an incomplete LU until WP-2315**
    (``scipy.sparse.linalg.spilu`` at scipy's defaults, kept over a shrinking
    free set; Saad, Y. (2003). *Iterative Methods for Sparse Linear Systems*,
    2nd ed., ch. 10. Philadelphia: SIAM).  On a nearly singular block it did
    not precondition, measured on a user's unpublished large-cell two-phase
    pattern (1 640-1 649 columns, macOS arm64): the face's CG never reached
    its floor, so no bound was released, and 57 of 66 solves spent the whole
    2n budget.  Given 50n, both solves tried still stopped short of the box
    minimiser, one with 145 more variables on a bound.  The complete
    factor reached the dense solve's model value to ten digits on every
    captured system, in 5-104 products, and the isotropic fit went from
    95.3-98.4 s to 12.9-13.0 s, its stages from 10-20 iterations to 2-19, at
    an Rwp 2e-6 lower.  The projected search had been
    kept off the incomplete-LU path, because there an unconverged face step
    took one long step (FAP's monoclinic C test candidate, 944 columns, Rwp
    0.07715 against 0.07755); with a complete factor the face step converges.

    **``check`` is called before every factorisation attempt and every CG
    product**, on the sparse and the dense path, and abandons the step by
    raising.  One step can be long: on a Pawley
    candidate with 4552 reflections it refactorised 1099 times in 27 s, and
    a cancel read only between residual evaluations landed 20 s late
    (WP-2063, issue #1231).  The call changes no arithmetic.

    **``start`` guesses the answer's active set** (WP-2315): the sides a
    neighbouring problem over the same variables returned, each on a finite
    bound here.  The walk then begins with those variables on their bounds,
    in place of the Cauchy point, and releases or fixes from there.  Such a
    start can lie above the model's value at 0, so its answer is taken only
    where the walk ended at the box's minimiser; otherwise the solve runs
    again from the Cauchy point, with a budget of its own.

    **``must_settle`` raises** :class:`Unsettled` **where the walk would
    return a point short of the box's minimiser**, for a caller with another
    route to it (WP-2315).  Ill-conditioned blocks do that two ways.  A face's
    Newton step runs so far out of the box that the search halves it back to
    the first bound, one variable a face, until the budget ends.  Or the block
    is numerically singular, and CG through its factor crawls.  The second
    raises as soon as it shows: the block needs a raised diagonal to factor,
    H is flat along a direction, or CG through the block's own factor has not
    reached its floor in :data:`_RESTRICTED_PRODUCTS`, where an accurate
    factor takes one or two.  A walk that raises nothing is the walk without
    the flag, bit for bit.

    Returns the step and which bound each variable was fixed on (−1 lower,
    +1 upper, 0 neither), the convention :func:`.lm._solve_step` lands
    variables exactly on.
    """
    n = len(g)
    budget = _PCG_BUDGET_PER_VARIABLE * n if budget is None else budget
    if start is None:
        y = _cauchy_point(H, g, lo, hi)
        fixed = (y <= lo) | (y >= hi)
    else:
        y = np.where(start < 0, lo, np.where(start > 0, hi, 0.0))
        fixed = start != 0
    floor = _PCG_TOL * _PCG_TOL * max(float(g @ g), np.finfo(np.float64).tiny)
    spent = 0
    settled_on_box = False
    # the free set the preconditioner was built on, and the factor (None
    # where it failed, and the direction is then r)
    factored, ilu = None, None
    faces = _FaceFactors(H, check)
    while spent < budget:
        if check is not None:
            check()
        grad = H @ y - g
        spent += 1
        r = np.where(fixed, 0.0, -grad)
        rr = float(r @ r)
        if rr <= floor:
            release = fixed & (((y <= lo) & (grad < 0.0)) | ((y >= hi) & (grad > 0.0)))
            if not np.any(release):
                settled_on_box = True
                break
            fixed &= ~release
            continue
        free = ~fixed
        if sparse.issparse(H) or _PRECONDITION_DENSE:
            if factored is None or not np.array_equal(free, factored):
                factored, ilu = free, faces.factor(free)
            if must_settle and (ilu is None or ilu.shifted):
                raise Unsettled
        if isinstance(ilu, _Cholesky):
            # the face's Newton step, then a projected search along it
            # a reused factor's CG is capped only where the cap, not the
            # budget, binds: a solve whose budget runs out keeps its last
            # face's progress, as it did with the face's own factor
            capped = (isinstance(ilu, _Restricted)
                      and _RESTRICTED_PRODUCTS < budget - spent)
            cap = (min(_RESTRICTED_PRODUCTS, budget - spent)
                   if capped or must_settle
                   else budget - spent)
            w, used, stalled, settled = _face_cg(H, r, rr, ilu, free, floor, cap,
                                                 check)
            spent += used
            if capped and not settled:
                # the reused factor no longer solves the face, or met a flat
                # direction the face's own factor might not: factor it
                # afresh and solve the face again from the same point
                faces.drop()
                factored, ilu = free, faces.factor(free)
                if must_settle and (ilu is None or ilu.shifted):
                    raise Unsettled
                if not isinstance(ilu, _Cholesky):
                    continue
                cap = budget - spent
                if must_settle:
                    cap = min(cap, _RESTRICTED_PRODUCTS)
                w, used, stalled, settled = _face_cg(H, r, rr, ilu, free, floor,
                                                     cap, check)
                spent += used
            if must_settle and not settled and (stalled or spent < budget):
                raise Unsettled
            if not np.any(w):
                break
            y, hit, used = _projected_search(H, grad, y, w, lo, hi, budget - spent)
            spent += used
            fixed |= hit
            if stalled:
                break
            continue
        z, rz = _preconditioned(ilu, r, rr, free)
        plain = z is r      # this direction took no preconditioner
        p = z
        stalled = False
        while spent < budget:
            if check is not None:
                check()
            q = H @ p
            spent += 1
            pq = float(p @ q)
            if pq <= 0.0:
                stalled = True      # flat along p: no CG step left to take
                break
            alpha = rz / pq
            with np.errstate(divide="ignore", invalid="ignore"):
                reach = np.where(p > 0.0, (hi - y) / p,
                                 np.where(p < 0.0, (lo - y) / p, np.inf))
            reach = np.where(fixed, np.inf, reach)
            tau = float(np.min(reach)) if n else np.inf
            if tau < alpha:
                hit = reach <= tau
                y = y + tau * p
                y = np.where(hit & (p > 0.0), hi, np.where(hit & (p < 0.0), lo, y))
                fixed |= hit
                break
            y = y + alpha * p
            r = np.where(fixed, 0.0, r - alpha * q)
            rr_next = float(r @ r)
            if rr_next <= floor:
                break
            z, rz_next = _preconditioned(ilu, r, rr_next, free)
            # a direction that fell back to r (or came back from it) restarts
            # the recurrence: β would divide one preconditioner's r·z by the
            # other's.  p·r = r·z still holds, so the step stays a descent
            beta = rz_next / rz if (z is r) == plain else 0.0
            plain = z is r
            p = z + beta * p
            rz = rz_next
        if stalled:
            break
    if must_settle and not settled_on_box:
        raise Unsettled
    if start is not None and not settled_on_box:
        return projected_cg(H, g, lo, hi, budget=budget, check=check)
    side = np.zeros(n, dtype=np.int8)
    side[fixed & (y <= lo)] = -1
    side[fixed & (y >= hi)] = 1
    return y, side


#: whether a dense H takes the Cholesky-preconditioned face step; a switch for
#: the WP-2011 probes (``docs/wp/2011-probe/probe17``, ``probe22``) to measure
#: the unpreconditioned path against, never set by the package
_PRECONDITION_DENSE = True
#: The first diagonal shift tried on a free block, dense or sparse, whose
#: complete factorisation fails, as a fraction of each diagonal entry, doubled until
#: the factorisation succeeds: α_S of Lin, C.-J. & Moré, J. J. (1999).
#: *SIAM J. Sci. Comput.* **21**, 24-45, the incomplete Cholesky
#: preconditioner of their TRON.
_CHOLESKY_SHIFT = 1e-3
#: factorisations tried before the block is left unpreconditioned: one
#: unshifted, then that shift and its doublings
_CHOLESKY_SHIFTS = 40
#: products a face's CG may spend through a reused factor
#: (:class:`_Restricted`) before the face is factored afresh.  A cost bound:
#: a face's own factor converges it in 1-2 products, and one sparse
#: factorisation costs about 60 products at 1 000 free columns.  On the 50
#: solves of ``bigcell-pawley-120`` a cap of 5, 10, 20 or 40 gave 157, 152,
#: 151 and 148 factorisations and the same steps; 3 gave 174.
#: *(Chosen: WP-2315, 2026-12-09 — 10, inside the flat range of 5-40.)*
_RESTRICTED_PRODUCTS = 10


def _face_cg(H, r: np.ndarray, rr: float, ilu, free: np.ndarray, floor: float,
             budget: int, check: Callable[[], None] | None = None
             ) -> tuple[np.ndarray, int, bool, bool]:
    """Preconditioned CG on the free face from w = 0, ignoring the bounds: the
    direction of Lin & Moré's subspace step.  It runs until the face's
    residual falls to ``floor``, ``budget`` products are spent, or H is flat
    along a direction.  Returns w, the products spent, whether it stopped on
    a flat direction, and whether the residual reached ``floor``."""
    w = np.zeros_like(r)
    z, rz = _preconditioned(ilu, r, rr, free)
    plain = z is r
    p = z
    spent = 0
    while spent < budget:
        if check is not None:
            check()
        q = H @ p
        spent += 1
        pq = float(p @ q)
        if pq <= 0.0:
            return w, spent, True, False
        alpha = rz / pq
        w = w + alpha * p
        r = np.where(free, r - alpha * q, 0.0)
        rr_next = float(r @ r)
        if rr_next <= floor:
            return w, spent, False, True
        z, rz_next = _preconditioned(ilu, r, rr_next, free)
        beta = rz_next / rz if (z is r) == plain else 0.0
        plain = z is r
        p = z + beta * p
        rz = rz_next
    return w, spent, False, False


def _projected_search(H, grad: np.ndarray, y: np.ndarray, w: np.ndarray,
                      lo: np.ndarray, hi: np.ndarray,
                      budget: int) -> tuple[np.ndarray, np.ndarray, int]:
    """The point P[y + β·w] for the first β = 1, ½, ¼, … at which the model
    falls by the Armijo fraction of its first-order prediction (Moré &
    Toraldo 1991; Lin & Moré 1999 §4).  m(y + s) − m(y) = ∇m·s + ½sᵀHs, and
    a trial is s = β·w less a correction on the variables the trial clips,
    so the search takes one H product along w and H's block on the
    variables clipped at β = 1, rather than a product a trial (WP-2315: on
    ``bigcell-pawley-120``'s 50 solves, run twice interleaved, 6.20 s against
    8.22 s, with every step bit-identical there).  A trial's model value
    is the per-trial product's to rounding, so a trial on an Armijo tie
    within rounding may be decided the other way.

    Once β reaches the first breakpoint τ, where w first meets a bound, the
    search takes β = τ without a trial.  w is a CG iterate from y, so it is
    the exact minimiser along its own line, and the model falls
    monotonically on β ∈ [0, 1]: the cut at τ lowers it.  Returns the point,
    the variables it put on a bound, and the products spent."""
    with np.errstate(divide="ignore", invalid="ignore"):
        reach = np.where(w > 0.0, (hi - y) / w,
                         np.where(w < 0.0, (lo - y) / w, np.inf))
    tau = float(np.min(reach)) if len(w) else np.inf
    spent, beta = 0, 1.0
    Hw = None
    while beta > tau and spent < budget and spent < _CAUCHY_HALVINGS:
        trial = np.clip(y + beta * w, lo, hi)
        s = trial - y
        gs = float(grad @ s)
        spent += 1
        if Hw is None:
            # s = β·w − d, with d nonzero only where the trial is clipped,
            # so sᵀHs = β²·wᵀHw − 2β·dᵀHw + dᵀHd needs H once along w and
            # then only H's block on the variables clipped at β = 1
            Hw = H @ w
            wHw = float(w @ Hw)
            clipped = np.flatnonzero(reach < 1.0)
            H_c = (H.tocsr()[clipped][:, clipped] if sparse.issparse(H)
                   else np.asarray(H)[np.ix_(clipped, clipped)])
        d = (beta * w - s)[clipped]
        sHs = beta * beta * wHw - 2.0 * beta * float(d @ Hw[clipped]) + float(d @ (H_c @ d))
        if gs + 0.5 * sHs <= _CAUCHY_ARMIJO * gs:
            return trial, (w != 0.0) & ((trial <= lo) | (trial >= hi)), spent
        beta *= 0.5
    beta = min(tau, 1.0)
    hit = reach <= beta
    y = y + beta * w
    y = np.where(hit & (w > 0.0), hi, np.where(hit & (w < 0.0), lo, y))
    return y, hit, spent


class _Cholesky:
    """A dense free block's Cholesky factor, behind a ``solve``."""

    #: whether :func:`_factor` raised the block's diagonal to factor it
    shifted = False

    def __init__(self, factor):
        self.factor = factor

    def solve(self, r: np.ndarray) -> np.ndarray:
        return cho_solve(self.factor, r, check_finite=False)


class _SparseCholesky(_Cholesky):
    """A sparse free block's complete factor, behind the same ``solve``."""

    def __init__(self, lu):
        self.lu = lu

    def solve(self, r: np.ndarray) -> np.ndarray:
        return self.lu.solve(r)


class _Restricted(_Cholesky):
    """A face's solve through the factor of a superset of its free variables.

    With H₀ the superset's block and K the superset's variables the face
    holds, the face's system H_FF·u = r is the bordered system
    ``[H₀ E; Eᵀ 0]·[u; μ] = [r; 0]``, E the columns of the identity at K.
    Eliminating u gives ``u = v − Z·S⁻¹·v_K`` with ``v = H₀⁻¹r``,
    ``Z = H₀⁻¹E`` and ``S = Eᵀ·Z``, the K block of H₀⁻¹, which is positive
    definite where H₀ is (Gill, P. E., Murray, W., Saunders, M. A. &
    Wright, M. H. (1990). A Schur-complement method for sparse quadratic
    programming. In *Reliable Numerical Computation*, ed. Cox, M. G. &
    Hammarling, S., 113-138. Oxford University Press).  So u is the face's
    exact solve in exact arithmetic, at one solve with H₀'s factor and one
    with S's, where refactoring costs a sparse factorisation.  In floating
    point the correction's error grows with each variable held: on a nearly
    singular block it reached order 1, which is why :func:`projected_cg`
    caps the CG through it at :data:`_RESTRICTED_PRODUCTS`."""

    def __init__(self, base: _Cholesky, inside: np.ndarray, Z: np.ndarray,
                 S_factor):
        self.base, self.inside, self.Z, self.S_factor = base, inside, Z, S_factor
        self.held = ~inside

    def solve(self, r: np.ndarray) -> np.ndarray:
        rhs = np.zeros(len(self.inside))
        rhs[self.inside] = r
        v = self.base.solve(rhs)
        u = v - self.Z @ cho_solve(self.S_factor, v[self.held], check_finite=False)
        return u[self.inside]


class _FaceFactors:
    """The free block's complete factor for each face :func:`projected_cg`
    visits, refactored only where the face frees a variable the last
    factorisation did not cover (:class:`_Restricted` serves every other
    face), or where :func:`projected_cg` drops it.

    Only an unshifted factor is reused: its superset block is then positive
    definite, so every face inside it is too, and refactoring that face would
    also have taken no shift.  A shifted factor is a different matrix's, so
    each face then takes :func:`_factor` as before."""

    def __init__(self, H, check: Callable[[], None] | None):
        self.H, self.check = H, check
        self.base, self.cover, self.columns = None, None, {}

    def factor(self, free: np.ndarray):
        if self.base is not None and not np.any(free & ~self.cover):
            restricted = self._restricted(free)
            if restricted is not None:
                return restricted
        factor = _factor(self.H, free, self.check)
        if factor is None or factor.shifted:
            self.base, self.cover = None, None
        else:
            self.base, self.cover = factor, free.copy()
        self.columns = {}
        return factor

    def drop(self) -> None:
        """Forget the factor, so the next face is factored afresh."""
        self.base, self.cover, self.columns = None, None, {}

    def _restricted(self, free: np.ndarray):
        idx = np.flatnonzero(self.cover)
        inside = free[idx]
        if np.all(inside):
            return self.base
        held = np.flatnonzero(~inside)
        if self.check is not None:
            self.check()
        new = [k for k in held if k not in self.columns]
        if new:
            E = np.zeros((len(idx), len(new)))
            E[new, np.arange(len(new))] = 1.0
            for k, column in zip(new, self.base.solve(E).T):
                self.columns[k] = column
        Z = np.column_stack([self.columns[k] for k in held])
        S = Z[held]
        try:
            S_factor = cho_factor(0.5 * (S + S.T), check_finite=False)
        except LinAlgError:
            return None
        return _Restricted(self.base, inside, Z, S_factor)


def _sparse_factor(block):
    """``block``'s complete LU in SuperLU's symmetric mode, or ``None`` where
    the block is not numerically positive definite.

    Symmetric mode orders the columns by minimum degree on the structure of
    Aᵀ + A and prefers diagonal pivots (Li, X. S., Demmel, J. W., Gilbert,
    J. R., Grigori, L. & Shao, M. *SuperLU Users' Guide*, LBNL-44289, §2.4,
    the ``Options`` argument), and ``diag_pivot_thresh=0`` takes the diagonal
    whenever it is nonzero.  Eliminating a symmetric positive definite block
    in that order with diagonal pivots is the Cholesky factorisation, every
    pivot positive.  So a pivot that is not positive, a row exchange, or a
    singular factorisation is the Cholesky factorisation failing, and the
    shift loop of :func:`_factor` reads it that way."""
    try:
        lu = splu(block, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0,
                  options={"SymmetricMode": True})
    except RuntimeError:
        return None
    pivots = lu.U.diagonal()
    if (not np.array_equal(lu.perm_r, lu.perm_c)
            or not np.all(np.isfinite(pivots)) or not np.all(pivots > 0.0)):
        return None
    return _SparseCholesky(lu)


def _factor(H, free: np.ndarray, check: Callable[[], None] | None = None):
    """The free block's complete factor, or ``None`` where none is found: a
    dense H's Cholesky factor, a sparse H's sparse one (:func:`_sparse_factor`).
    A block that is not numerically positive definite is factored with its
    diagonal raised by :data:`_CHOLESKY_SHIFT`, doubled until the
    factorisation succeeds, as Lin & Moré's ICFS does."""
    idx = np.flatnonzero(free)
    if not idx.size:
        return None
    is_sparse = sparse.issparse(H)
    if is_sparse:
        block = H.tocsr()[idx][:, idx].tocsc()
        diag = block.diagonal()
    else:
        block = np.asarray(H)[np.ix_(idx, idx)]
        diag = np.diag(block)
        on_diag = np.diag_indices_from(block)
    raise_by = np.where(diag > 0.0, diag, 1.0)
    alpha = 0.0
    for _ in range(_CHOLESKY_SHIFTS):
        if check is not None:
            check()
        if is_sparse:
            work = (block + sparse.diags(alpha * raise_by)).tocsc() if alpha else block
            factor = _sparse_factor(work)
        else:
            # one working copy an attempt, factored in place: a failed attempt
            # leaves it partly overwritten, so the next starts from block again
            work = block.copy()
            if alpha:
                work[on_diag] += alpha * raise_by
            try:
                factor = _Cholesky(cho_factor(work, overwrite_a=True,
                                              check_finite=False))
            except LinAlgError:
                factor = None
        if factor is not None:
            factor.shifted = bool(alpha)
            return factor
        alpha = max(2.0 * alpha, _CHOLESKY_SHIFT)
    return None


def _preconditioned(ilu, r: np.ndarray, rr: float, free: np.ndarray
                    ) -> tuple[np.ndarray, float]:
    """``z = M⁻¹r`` on the free variables, zero on the fixed ones, with
    ``r·z``.  Without a factor, or where ``r·z`` is not positive and finite,
    the direction is r itself with ``r·r``, unpreconditioned CG's."""
    if ilu is None:
        return r, rr
    z = np.zeros_like(r)
    z[free] = ilu.solve(r[free])
    rz = float(r @ z)
    if not (np.isfinite(rz) and rz > 0.0):
        return r, rr
    return z, rz
