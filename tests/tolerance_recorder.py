"""A tolerance that writes down every value it is compared with.

A numerical floor is tier 1 in the audit table only where a test shows it sits
in a gap of the values it separates (``docs/milestones/generality.md`` § The
rule).  :class:`Recorder` stands in for the module constant: the code under
test multiplies it by a scale and compares, as it does the float, and each
compared value is kept divided by that scale, under the name of the function
that compared it.
"""

from __future__ import annotations

import sys

import numpy as np

#: The frames python gives a comprehension or a generator expression.
_NESTED = frozenset({"<listcomp>", "<setcomp>", "<dictcomp>", "<genexpr>"})


class Recorder:
    """A float tolerance ``value`` whose comparisons are kept in ``seen``.

    ``seen[function]`` lists the compared magnitudes relative to the scale the
    code multiplied the tolerance by, so each reads against ``value`` itself.
    ``__array_ufunc__ = None`` makes numpy hand every operator over to this
    class.
    """

    __array_ufunc__ = None

    def __init__(self, value, seen=None, scale=1.0, offset=0.0):
        self.value, self.scale, self.offset = float(value), scale, offset
        self.seen = {} if seen is None else seen

    def __mul__(self, factor):
        return Recorder(self.value, self.seen, self.scale * factor, self.offset * factor)

    __rmul__ = __mul__

    def __add__(self, constant):
        return Recorder(self.value, self.seen, self.scale, self.offset + constant)

    __radd__ = __add__

    def _keep(self, other):
        frame = sys._getframe(2)
        # Python 3.11 runs a list comprehension in a frame of its own and 3.12
        # does not; the name kept is the function holding it on either
        while frame.f_code.co_name in _NESTED:
            frame = frame.f_back
        name = frame.f_code.co_name
        relative = np.abs(np.asarray(other, dtype=np.float64)) / self.scale
        self.seen.setdefault(name, []).append(np.ravel(relative))
        return self.value * self.scale + self.offset

    # reflected: ``x > tol`` arrives as ``tol < x``
    def __lt__(self, other):
        cut = self._keep(other)
        return other > cut

    def __le__(self, other):
        cut = self._keep(other)
        return other >= cut

    def __gt__(self, other):
        cut = self._keep(other)
        return other < cut

    def __ge__(self, other):
        cut = self._keep(other)
        return other <= cut

    def edges(self):
        """``{function: (largest value at or under the tolerance, smallest over it, count)}``; None for an empty side."""
        out = {}
        for name, parts in self.seen.items():
            v = np.concatenate(parts)
            under, over = v[v <= self.value], v[v > self.value]
            out[name] = (float(under.max()) if under.size else None,
                         float(over.min()) if over.size else None, int(v.size))
        return out
