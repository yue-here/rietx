"""What the project readers' ``to_instrument`` calls share.

TOPAS's and FullProf's each put a file's total widths on the caller's
instrument, held, so the box rule and the sign check are written once.
"""

from __future__ import annotations

import math

from ...schemas.common import Diagnostic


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


def one_width_for_every_phase(size: str, strain: str) -> str:
    """What choosing one phase's shape does to the others, and where each one's
    own width goes. ``size`` and ``strain`` are the file's names for the 1/cosθ
    and tanθ Lorentzian terms, which add to the instrument's."""
    return (f". The instrument then gives every phase that one width. Choose the "
            f"narrowest, and give a broader phase i the rest: "
            f"structure.phases[i].lor_size.value is its {size} less the chosen "
            f"phase's, and lor_strain.value its {strain} less the chosen "
            f"phase's. Neither goes below 0")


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


def negative_spans(u: float, v: float, w: float, x: float, y: float
                   ) -> dict[str, tuple[float, float]]:
    """Where a file's widths are negative on 0 to 180° 2θ, by width.

    ``"Gaussian FWHM²"`` and ``"Lorentzian FWHM"`` each map to the ``(start,
    end)`` in degrees 2θ of their negative stretch, and a width that never goes
    negative is absent. W and X are not negative here (each ``to_instrument``
    refuses those first), so a width has at most one stretch.
    """
    from ...model.profiles.caglioti import lorentzian_negative_above

    spans: dict[str, tuple[float, float]] = {}
    start = gaussian_negative_above(u, v, w)
    if start < 180.0:
        end = 180.0
        if u > 0.0:     # the larger root of the quadratic in tanθ
            t = (-v + math.sqrt(max(v * v - 4.0 * u * w, 0.0))) / (2.0 * u)
            end = 2.0 * math.degrees(math.atan(t))
        spans["Gaussian FWHM²"] = (start, end)
    start = lorentzian_negative_above(x, y)
    if start < 180.0:
        spans["Lorentzian FWHM"] = (start, 180.0)
    return spans


def judge_spans(spans: dict[str, tuple[float, float]],
                fitted: tuple[float, float] | None) -> tuple[list[str], list[str]]:
    """``(inside, outside)``: the words for each negative stretch that meets the
    2θ range a file fits, and for each that does not.

    One rule for every project reader (WP-2326): a width is judged where there
    is data, so a stretch inside the file's own range is the caller's to refuse
    and one outside it draws no peak. ``fitted=None`` puts nothing inside: it is
    for a file this package wrote from a fit, whose range the file cannot state.
    """
    inside: list[str] = []
    outside: list[str] = []
    for name, (start, end) in spans.items():
        words = f"{name} is negative " + (
            f"above 2θ = {start:.3f}°" if end >= 180.0 else
            f"from 2θ = {start:.3f} to {end:.3f}°")
        met = fitted is not None and start < fitted[1] and end > fitted[0]
        (inside if met else outside).append(words)
    return inside, outside


def dip_outside(code: str, where: str, outside: list[str], fitted: str) -> Diagnostic:
    """The note for widths :func:`judge_spans` found negative outside ``fitted``."""
    return Diagnostic(
        level="info", code=code,
        where=["instrument.profile.u", "instrument.profile.v",
               "instrument.profile.w", "instrument.profile.x",
               "instrument.profile.y"],
        message=(f"{where}: the {' and the '.join(outside)}, outside {fitted}. The "
                 f"widths are the file's, and they describe no peak there. A fit "
                 f"that reaches it reports RESOLUTION_NOT_POSITIVE."))
