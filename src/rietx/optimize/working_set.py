"""One bounded step over many peaks, on the few whose heights are not held at zero.

A width fit of the strain screen (:mod:`rietx.report.strain`) has a height for
every reflection, none below zero.  Where peaks overlap the data settle far
fewer heights than there are reflections, and the rest end on their bound: 4 631
of 5 129 on COD 4002100 (WP-1335).  The normal matrix over all of them costs
the square of the reflection count in memory and more in time, and nearly all of
it is read for columns that do not move.

:class:`Columns` holds the Jacobian instead, one column a parameter over its own
peak's window, and :meth:`Columns.step` solves :func:`.lm._trial_step`'s problem
on a **working set** of the columns.  The others stand on their bounds.  Their
gradients are then read off the whole Jacobian, and those that point into the box
join the set.  With none left every optimality condition of the whole problem
holds, so the step is the whole problem's.  This is the active-set method of
Lawson & Hanson (1974, *Solving Least Squares Problems*, ch. 23) with a block of
columns freed at a time, as in Portugal, L. F., Júdice, J. J. & Vicente, L. N.
(1994). *Math. Comp.* **63**, 625-643.  The model falls at every enlargement,
since the last point is feasible for the next solve, so no set comes back.
"""

from __future__ import annotations

import numpy as np
from scipy import sparse

from . import bccg, lapack, lm

#: The most columns one enlargement frees, as a share of those free already, and
#: the least that share is taken of.  A crowd of overlapped heights all point
#: into the box at once and nearly all go back, and a set holding them all costs
#: as the whole problem does.  It decides cost, and the answer is certified.
#: *(Chosen: WP-1335, 2026-12-27 — a half: on nine captured steps 0.25 and 0.5
#: took 0.5-7.8 s and no cap 0.5-69 s, to the same bounds.)*
_GROWTH = 0.5
_GROWTH_FLOOR = 200
#: Enlargements after which no column leaves the set again.  The model falls each
#: time in exact arithmetic; this ends a walk that rounding would keep going.
_KEEP_ALL_AFTER = 100
#: The fewest points of one block of the products between columns; a block is
#: the median column's length where that is longer.
_BLOCK_POINTS = 512
#: The set's normal matrix is solved sparse where no more than this share of its
#: entries is nonzero.  Two peaks that share no point have a zero between them,
#: so the share falls as the pattern spreads out.  Either way the same model is
#: solved to one tolerance, in the box (:func:`.lm._solve_step`) and on the
#: strain cone.  On 834 reflections the sparse solve halved the CPU time at
#: 0.13-0.24, drew at 0.35-0.54 and lost at 0.76-0.98.
_SPARSE_FILL = 0.25


def _as_solved(jtj: np.ndarray) -> np.ndarray | sparse.csr_matrix:
    """``jtj`` as the step solve should read it: sparse where most of it is
    zero and the solve is past the size it densifies at."""
    if (len(jtj) <= lm.BVLS_MAX_COLUMNS
            or np.count_nonzero(jtj) > _SPARSE_FILL * jtj.size):
        return jtj
    return sparse.csr_matrix(jtj)


class Columns:
    """The Jacobian J at one point, as ``(first point, values)`` per column, and
    the residual r there; the step's model is ``½|J·Δ − r|² + ½λΣ|J_i|²Δ_i²``."""

    def __init__(self, columns: list[tuple[int, np.ndarray]], resid: np.ndarray):
        self.columns, self.resid = columns, resid
        square = np.array([c @ c for _, c in columns], dtype=np.float64)
        # a peak past the end of the pattern reaches it by the last of its
        # tail, and as that peak narrows its column's square underflows.  The
        # solve divides by it, so such a column is one the data never reach
        self.live = square >= np.finfo(np.float64).tiny / np.finfo(np.float64).eps
        self.square = np.where(self.live, square, 0.0)
        #: Jᵀr
        self.pull = self.against(resid)
        lengths = [len(c) for _, c in columns if len(c)]
        self._block = max(_BLOCK_POINTS, int(np.median(lengths)) if lengths else 0)
        # the products of the columns met so far, by the order they were met
        self._slot = np.full(len(columns), -1)
        self._gram = np.zeros((0, 0))
        self._pieces: list[list[tuple[np.ndarray, np.ndarray]]] = [
            [] for _ in range(0, len(resid), self._block)]

    def against(self, u: np.ndarray) -> np.ndarray:
        """Jᵀu, zero on the columns the data do not reach."""
        return np.array([c @ u[lo:lo + len(c)] if alive else 0.0
                         for (lo, c), alive in zip(self.columns, self.live, strict=True)])

    def move(self, step: np.ndarray, on: np.ndarray) -> np.ndarray:
        """J·step over the grid, of the columns ``on`` alone."""
        out = np.zeros(len(self.resid))
        for i in on[step[on] != 0.0].tolist():
            lo, c = self.columns[i]
            out[lo:lo + len(c)] += step[i] * c
        return out

    def products(self, on: np.ndarray) -> np.ndarray:
        """JᵀJ over the columns ``on``.  A product is formed once."""
        new = on[self._slot[on] < 0]
        if len(new):
            n = len(self._gram)
            self._slot[new] = np.arange(n, n + len(new))
            grown = np.zeros((n + len(new),) * 2)
            grown[:n, :n] = self._gram
            for b, pieces in enumerate(self._pieces):
                c0 = b * self._block
                c1 = min(c0 + self._block, len(self.resid))
                here = [i for i in new.tolist() if self.columns[i][0] < c1
                        and self.columns[i][0] + len(self.columns[i][1]) > c0]
                if not here:
                    continue
                rows = np.zeros((len(here), c1 - c0))
                for row, i in zip(rows, here, strict=True):
                    lo, c = self.columns[i]
                    a, z = max(lo, c0), min(lo + len(c), c1)
                    row[a - c0:z - c0] = c[a - lo:z - lo]
                at = self._slot[here]
                for old, held in pieces:
                    cross = held @ rows.T
                    grown[np.ix_(old, at)] += cross
                    grown[np.ix_(at, old)] += cross.T
                grown[np.ix_(at, at)] += lapack.gram(rows)
                pieces.append((at, rows))
            self._gram = grown
        slot = self._slot[on]
        return self._gram[np.ix_(slot, slot)]

    def step(self, lam: float, x: np.ndarray, low: np.ndarray,
             ineqs: list[lm.LinearInequality], start: np.ndarray | None = None
             ) -> tuple[np.ndarray, np.ndarray, float]:
        """:func:`.lm._trial_step`'s step at damping ``lam`` over ``x + Δ ≥ low``
        and the rows of ``ineqs``, the side each variable was solved onto (−1 on
        its bound, 0 free), and the fall ``2Δ·Jᵀr − |J·Δ|²`` it predicts.
        A block of ``ineqs`` is written over the last variables, as many as
        its rows are long.

        ``start`` is the side a neighbouring step ended with.  Without one every
        bounded column is held, and the set grows to the free ones.  Let go
        together, a crowd of heights comes back one face at a time: 190 s for
        the first step on 8 285 reflections, against 4 s (COD 2022527).
        """
        free_of_bound = ~np.isfinite(low)
        side = (np.where(free_of_bound, 0, -1) if start is None else start).astype(np.int8)
        side[~self.live] = 0
        delta = np.where(side < 0, np.where(free_of_bound, 0.0, low - x), 0.0)
        unit = np.sqrt(np.where(self.live, self.square, 1.0))
        floor = bccg._PCG_TOL * float(np.linalg.norm(self.pull / unit))
        # a column some row reaches is never held out: its bound is not the
        # only limit on it
        always = np.zeros(len(x), dtype=bool)
        for iq in ineqs:
            always[-iq.T.shape[1]:] |= iq._support
        always &= self.live

        def crossed(iq: lm.LinearInequality) -> bool:
            last = slice(-iq.T.shape[1], None)
            return iq.crossed(x[last], delta[last])

        def over(iq: lm.LinearInequality, on: np.ndarray) -> lm.LinearInequality:
            at = on - (len(x) - iq.T.shape[1])
            rows = np.zeros((len(iq.T), len(on)))
            rows[:, at >= 0] = iq.T[:, at[at >= 0]]
            return lm.LinearInequality(T=rows, c=iq.c, label=iq.label,
                                       interior=iq.interior)

        high = np.full(len(x), np.inf)
        everywhere = np.arange(len(x))
        # the box alone first: a row that is ``interior`` reads where that step
        # goes, so the free columns of its answer stay in the set after it
        for rows in ([], ineqs) if ineqs else ([],):
            if rows and not any(map(crossed, rows)):
                break
            inside = always | ((side == 0) & self.live)
            turns = 0
            while True:
                on, off = np.flatnonzero(inside), np.flatnonzero(~inside)
                left = self.resid - self.move(delta, off)
                if len(on):
                    pull = np.array([c @ left[lo:lo + len(c)] for lo, c in
                                     (self.columns[i] for i in on.tolist())])
                    delta[on], side[on], _ = lm._trial_step(
                        _as_solved(self.products(on)), pull, lam, x[on], low[on], high[on],
                        [over(iq, on) for iq in rows], n_rows=len(self.resid),
                        scale=None, check=None, start=side[on])
                    left -= self.move(delta, on)
                # the held columns' gradients, over each column's own length
                into = np.where(inside, 0.0,
                                self.against(left) / unit - lam * unit * delta)
                wrong = (side < 0) & (into > floor)
                if not wrong.any():
                    break
                turns += 1
                if turns < _KEEP_ALL_AFTER:
                    inside = always | ((side == 0) & self.live)
                room = int(_GROWTH * max(int(inside.sum()), _GROWTH_FLOOR))
                if int(wrong.sum()) > room:
                    wrong &= into >= np.partition(into[wrong], -room)[-room]
                inside |= wrong
            always |= (side == 0) & self.live
        moved = self.move(delta, everywhere)
        return delta, side, float(2.0 * self.pull @ delta - moved @ moved)
