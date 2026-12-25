"""Where a profile's refit starts when the pinned parameter shares a tie.

A profile pins one parameter at a value and refits the others from where the
last solve left them (:mod:`.parameter_interval`, :mod:`.fraction_profile`).
Under a tie with several sources that start can lie outside a dependent's own
bounds: with occ_Zn = 1 − occ_Zr − occ_Ca on its floor of 0, Zr pinned higher
leaves Zn negative until Ca comes down.  The model holds no such value, so
the pin was refused and the profile had no end (WP-2018).  Here the others
move first, by the least that puts every dependent back inside its bounds,
and the refit takes it from there.  A pin past every such point is past the
limit the ties leave the parameter, and :func:`tied_reach` is that limit.

Both are linear programs over the flattened affine ties and the entries' own
bounds.  A formula's row is among them where the formula is linear in what
moves.  Any other is left out, and a pin that breaks one is refused.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping

import numpy as np


def _solve(cost, a, b, bounds):
    """HiGHS on rows scaled to 1, held to the solver's own tolerance for a row.
    That is a tenth of the margin the faces sit inside the bounds by, so a
    start is inside them."""
    from scipy.optimize import linprog

    from ..optimize.lm import _POLISH_FEASIBLE

    return linprog(cost, A_ub=a, b_ub=b, bounds=bounds, method="highs",
                   options={"primal_feasibility_tolerance": _POLISH_FEASIBLE,
                            "dual_feasibility_tolerance": _POLISH_FEASIBLE})


class _Room:
    """The moves of ``path`` and the free entries beside it that keep every
    tied entry inside its bounds, each move from the table's own values."""

    def __init__(self, table, path: str, held: Collection[str],
                 scale: Mapping[str, float | None]):
        # lazy: optimize imports strategy
        from ..optimize.least_squares import TIED_BOUND_MARGIN

        entries = table.entries
        self.pin = table._paths[path]
        fixed = {path, *held}
        self.cols = [i for i, e in enumerate(entries)
                     if e.vary and e.tie is None and e.path not in fixed]
        at = {i: k for k, i in enumerate(self.cols)}
        rows, low, high = [], [], []
        derived, moving = table.derived_paths(), {self.pin, *at}
        for e in entries:
            if not (math.isfinite(e.lo) or math.isfinite(e.hi)):
                continue
            if e.tie is not None:
                terms, now = table._flatten(e.tie, (e.path,))
            elif (e.path in derived
                  and (line := table.linear_row(e.path, moving)) is not None):
                terms, now = list(line[0].items()), line[1]
            else:
                continue
            row, size = np.zeros(1 + len(at)), 0.0
            for i, coeff in terms:
                now += coeff * entries[i].value
                size += abs(coeff * entries[i].value)
                if i == self.pin:
                    row[0] += coeff
                elif i in at:
                    row[1 + at[i]] += coeff
            if row.any():
                rows.append(row)
                # never past the middle of a box, which would leave no room
                margin = min((e.hi - e.lo) / 2, TIED_BOUND_MARGIN * (size + max(
                    abs(b) for b in (e.lo, e.hi) if math.isfinite(b))))
                low.append((e.lo - now, margin))
                high.append((e.hi - now, margin))
        self.rows = np.array(rows).reshape(len(rows), 1 + len(at))
        self.low, self.high = np.array(low).reshape(-1, 2), np.array(high).reshape(-1, 2)
        self.pin_shares = bool(len(rows)) and bool(np.any(self.rows[:, 0]))
        self.value = np.array([entries[i].value for i in self.cols])
        self.box = np.array([(entries[i].lo, entries[i].hi)
                             for i in self.cols]).reshape(-1, 2)
        self.paths = [entries[i].path for i in self.cols]
        # moves are counted in esds, so the least one is the least the data mind
        self.unit = np.array([scale.get(p) or abs(v) or 1.0 for p, v in
                              zip(self.paths, self.value, strict=True)])

    def keeps(self, move: float) -> bool:
        """Whether ``path`` can move alone."""
        to = self.rows[:, 0] * move
        return bool(np.all(to >= self.low[:, 0]) and np.all(to <= self.high[:, 0]))

    def _faces(self, unit: float) -> tuple[np.ndarray, np.ndarray]:
        """``A·z ≤ b`` for z the moves in units, each face a margin inside its
        bound and each row scaled to its largest coefficient."""
        a = self.rows * np.concatenate([[unit], self.unit])
        top = np.abs(a).max(axis=1)
        keep = top > 0.0
        a, top = a[keep] / top[keep, None], top[keep]
        hi = (self.high[keep, 0] - self.high[keep, 1]) / top
        lo = (self.low[keep, 0] + self.low[keep, 1]) / top
        up, down = np.isfinite(hi), np.isfinite(lo)
        return np.vstack([a[up], -a[down]]), np.concatenate([hi[up], -lo[down]])

    def _others(self) -> list[tuple[float, float]]:
        return [tuple(b) for b in (self.box - self.value[:, None])
                / self.unit[:, None]]

    def reach(self, sign: int, unit: float) -> float:
        """The farthest ``path`` can move on side ``sign``, signed."""
        a, b = self._faces(unit)
        cost = np.zeros(1 + len(self.cols))
        cost[0] = -sign
        fit = _solve(cost, a, b, [(None, None), *self._others()])
        if fit.status == 0:
            return float(fit.x[0]) * unit
        # unbounded, or no answer: the ties are not known to limit it
        return sign * math.inf

    def beside(self, move: float) -> dict[str, float] | None:
        """The others' values for ``path`` moved by ``move``: the least total
        move, or ``None`` where no values keep every bound."""
        n = len(self.cols)
        if not n:
            return None
        a, b = self._faces(1.0)
        a, b = a[:, 1:], b - a[:, 0] * move
        # |z| as a second set of columns, z ≤ t and −z ≤ t
        eye = np.eye(n)
        fit = _solve(np.r_[np.zeros(n), np.ones(n)],
                     np.block([[a, np.zeros_like(a)], [eye, -eye], [-eye, -eye]]),
                     np.r_[b, np.zeros(2 * n)],
                     [*self._others(), *[(0.0, None)] * n])
        if fit.status != 0:
            return None
        to = np.clip(self.value + fit.x[:n] * self.unit, *self.box.T)
        return {p: float(v) for p, v, was in
                zip(self.paths, to, self.value, strict=True) if v != was}


def shares_a_bound(table, path: str) -> bool:
    """Whether a tied entry with a bound of its own follows ``path``."""
    return _Room(table, path, (), {}).pin_shares


def tied_reach(table, path: str, sign: int, *, unit: float,
               held: Collection[str] = ()) -> float:
    """How far ``path`` can move on side ``sign`` before no values of the
    others keep every tied entry inside its bounds, signed; infinite where the
    ties set no limit.  ``unit`` is the size of a step in ``path``, and ``held``
    are the free rows every refit keeps fixed."""
    room = _Room(table, path, held, {})
    return room.reach(sign, unit) if room.pin_shares else sign * math.inf


def pinned_start(trial, path: str, value: float,
                 esd: Mapping[str, float | None]) -> dict[str, float]:
    """What to set on ``trial``, whose ``path`` is pinned, for a refit at ``value``.

    ``path`` alone wherever its ties allow that from where the trial stands,
    and otherwise the others it shares them with too.
    """
    table = trial._working_table()
    room = _Room(table, path, (), esd)
    move = value - table.entries[room.pin].value
    if not room.pin_shares or room.keeps(move):
        return {path: value}
    return {path: value, **(room.beside(move) or {})}
