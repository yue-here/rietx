"""What the project readers' ``to_instrument`` calls share.

TOPAS's and FullProf's each put a file's total widths on the caller's
instrument, held, so the box rule and the sign check are written once.
"""

from __future__ import annotations

import math


def hold_at(param, value: float, *, floored: bool = False) -> list[str]:
    """Set ``param`` to a file's ``value``, held, widening its box to take it.

    The words of the returned list say which bound moved; an empty list means
    none did. ``floored`` opens ``min`` to the value itself, for a parameter
    whose min is a floor the value must not start below.
    """
    moved: list[str] = []
    if value < param.min:
        was = param.min
        param.min = value if floored else value - abs(value) - 1.0
        moved.append(f"below the passed instrument's min {was:g}, so the "
                     f"min was lowered to {param.min:g}")
    if value > param.max:
        was = param.max
        param.max = value + abs(value) + 1.0
        moved.append(f"above the passed instrument's max {was:g}, so the "
                     f"max was raised to {param.max:g}")
    param.value = value
    param.vary = False
    return moved


def gaussian_negative_above(u: float, v: float, w: float) -> float:
    """The 2θ (degrees) above which the Gaussian FWHM² U·tan²θ + V·tanθ + W
    is negative, ``inf`` where it stays at or above zero below 2θ = 180°.

    The smaller positive root of the quadratic in t = tanθ. W is not negative
    here (each ``to_instrument`` refuses that first). A coefficient below a part
    in 1e9 of the largest is rounding and counts as zero, so a fold of two
    slots that cancel does not refuse a file; the comparison is otherwise
    exact, as :func:`~rietx.model.profiles.caglioti.lorentzian_negative_above`
    is."""
    scale = max(abs(u), abs(v), abs(w))
    if scale == 0.0:
        return math.inf
    u, v, w = (0.0 if abs(c) < 1e-9 * scale else c for c in (u, v, w))
    if v >= 0.0 and u >= 0.0:
        return math.inf
    if w == 0.0:
        # t·(u·t + v): negative at once for v < 0, else past t = -v/u
        t = 0.0 if v < 0.0 else -v / u
        return 2.0 * math.degrees(math.atan(t))
    disc = v * v - 4.0 * u * w
    if u > 0.0 and disc <= 0.0:
        return math.inf
    # the smaller positive root, 2w / (-v + sqrt(disc)), exact for u = 0 too
    t = 2.0 * w / (-v + math.sqrt(disc))
    return 2.0 * math.degrees(math.atan(t))
