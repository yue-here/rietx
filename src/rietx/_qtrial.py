"""TRIAL ONLY, not to be merged: switches that make degree-fixed widths follow Q.

``RIETX_QTRIAL`` is a comma-separated list, read at every call:

* ``a``  the reflection margin is max(0.5 deg, 3 peak widths at that range end);
  a Le Bail fit keeps 0.5 deg
* ``a0`` ``a`` without the Stephens and magnetic widths, Le Bail included (the first round's)
* ``aw`` a reference: the reflection margin is ``RIETX_QTRIAL_DEG`` (3) at both ends
* ``b``  ``auto_background``: always one knot step, 3 deg x lambda/1.5406, no air term
* ``b2`` ``auto_background``: today's choice of 3 or 8 deg and of the air term, the step scaled
* ``bq`` ``auto_background``: as ``b``, with the knots equally spaced in Q
* ``b3`` ``auto_background``: 3 deg knots always, today's air term
* ``bm`` ``auto_background``: 3 deg x min(1, lambda/1.5406) always, today's air term
* ``na`` ``auto_background``: no air term, whatever else is on
* ``b5`` ``BackgroundPSpline.for_range``'s own 5 deg scaled, where a wavelength is passed
* ``c``  the background envelope's 3 deg window scaled (diagnose, sampling, fit range)
* ``cd`` the dead-channel level's 3 deg window scaled
* ``cp`` the peak finder's envelope scaled (measurement only; indexing is not in the trial)
* ``d``  the 0.08 deg match tolerance of EXTRA_PEAK_ON_REFLECTION scaled
* ``e``  the 1 deg coverage smoothing scaled
"""

from __future__ import annotations

import os

REFERENCE_WAVELENGTH = 1.5406
#: peak widths of margin under ``a``
MARGIN_FWHM = 3.0
#: every margin ``a`` would take, appended whether or not it is on
MARGINS: list[tuple[float, float, float, float]] = []


def on(key: str) -> bool:
    return key in os.environ.get("RIETX_QTRIAL", "").split(",")


def factor(key: str, wavelength: float | None) -> float:
    """lambda/1.5406 with ``key`` on and a wavelength known, else exactly 1.0."""
    if not on(key) or not wavelength:
        return 1.0
    return float(wavelength) / REFERENCE_WAVELENGTH


def margins(structure, instrument, tt_min: float, tt_max: float,
            mode: str = "rietveld") -> tuple[float, float]:
    """(low, high) margin in deg at the values this compile starts from.

    The widest phase's TCH width at each end of the fitted range.  Under ``a`` a
    Stephens block counts its broadest reflection in the range and a magnetic
    phase its magnetic widths; ``a0`` leaves both out.  Both leave out peak
    equations and the monochromator box.
    """
    import numpy as np

    from .model.forward import REFLECTION_MARGIN_DEG
    from .model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm
    from .model.profiles.pseudovoigt import tch_gamma_eta

    theta = 0.5 * np.array([tt_min, min(tt_max, 179.0)])
    p = instrument.profile
    width = np.zeros(2)
    for ph in structure.phases:
        g = gaussian_fwhm(theta, p.u.value, p.v.value, p.w.value,
                          ph.gauss_size.value, ph.gauss_strain.value)
        size, strain = ph.lor_size.value, ph.lor_strain.value
        if not on("a0"):
            if ph.microstrain is not None:
                strain = _stephens_max(ph, instrument, min(tt_max, 179.0))
            size += ph.magnetic_lor_size.value
            strain += ph.magnetic_lor_strain.value
        lo = lorentzian_fwhm(theta, p.x.value + size, p.y.value + strain)
        gamma, _ = tch_gamma_eta(g, np.maximum(lo, 0.0))
        width = np.fmax(width, np.nan_to_num(gamma, nan=0.0, posinf=0.0))
    m = np.maximum(REFLECTION_MARGIN_DEG, MARGIN_FWHM * width)
    MARGINS.append((float(m[0]), float(m[1]), float(tt_min), float(tt_max)))
    if on("aw"):
        deg = float(os.environ.get("RIETX_QTRIAL_DEG", "3"))
        return deg, deg
    if on("a0"):
        return float(m[0]), float(m[1])
    if not on("a") or mode == "lebail":
        return REFLECTION_MARGIN_DEG, REFLECTION_MARGIN_DEG
    return float(m[0]), float(m[1])


def _stephens_max(phase, instrument, tt_max: float) -> float:
    """The broadest Stephens tan(theta) coefficient of the phase's lines in range."""
    import numpy as np

    from .crystallography.stephens import monomial_matrix, strain_width_deg
    from .crystallography.symmetry import d_spacings, generate_reflections

    cell = phase.cell.lengths_angles()
    lam = float(instrument.source.lines[0].wavelength.value)
    hkl = generate_reflections(phase.space_group, cell, lam, tt_max).index
    if not len(hkl):
        return 0.0
    return float(np.max(strain_width_deg(
        monomial_matrix(hkl), np.array(phase.microstrain.values()),
        d_spacings(hkl, *cell))))


def q_uniform_breaks(lo: float, hi: float, wavelength: float, step_deg: float = 3.0
                     ) -> list[float]:
    """Knots equally spaced in Q over [lo, hi] deg, one per ``step_deg`` of Cu
    at low angle (0.2136 1/A for 3 deg)."""
    import math

    dq = 4.0 * math.pi / REFERENCE_WAVELENGTH * math.radians(step_deg) / 2.0
    k = 4.0 * math.pi / wavelength
    qlo, qhi = (k * math.sin(math.radians(v) / 2.0) for v in (lo, hi))
    n = max(int(round((qhi - qlo) / dq)) + 1, 2)
    out = [2.0 * math.degrees(math.asin(min((qlo + (qhi - qlo) * i / (n - 1)) / k, 1.0)))
           for i in range(n)]
    out[0], out[-1] = lo, hi
    return out
