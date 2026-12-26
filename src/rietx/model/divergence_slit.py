"""The beam a divergence slit puts on a flat specimen, in Bragg-Brentano geometry.

A beam of divergence α from a source at distance R covers a length
L = α·R/sin θ of a flat specimen (Cheary, Coelho & Cline, 2004, *J. Res. NIST*
**109**, 1, eq. 8a).  A **fixed** slit holds α.  The power on the specimen is
then constant, and an infinitely thick specimen diffracts with no geometric
factor in θ (*International Tables* Vol. C, Table 6.3.3.1, case 1a).  An
**automatic** slit holds L, so its α, and with it the power on the specimen and
every diffracted intensity, goes as

    α(θ) = L·sin θ/R     →     I_automatic = I_fixed·sin θ·const.

*International Tables* C, §2.3.1, calls it a θ-compensating slit (Jenkins &
Paolini, 1974); PANalytical and Bruker say automatic, programmable or variable.
TOPAS states the same factor as ``Variable_Divergence_Intensity``.

What this leaves out, each by its own reason:

* **The constant.**  L/(α·R) is one number for every phase, so it is the scale.
* **The peak shape.**  The flat-specimen error of a constant length is
  ε_M = (L²/4R²)·sin 2θ (eq. 9 of the same paper with α = L·sin θ/R), 0.013° at
  its widest for L = 6 mm at R = 200 mm, and 0.14° for L = 20 mm.  Its mean, a third
  of that, moves a peak as ``sample_transparency`` does and is absorbed there.
  Its asymmetry is not modelled, here or for a fixed slit.
* **The slit's reach.**  α(θ) grows to a stop: 20 mm at R = 240 mm needs 4.8° at
  2θ = 180°.  Past its stop the slit is a fixed one and this factor is wrong.
* **The background.**  It is refined, whatever its shape, and takes no factor.

**The overspill of a fixed slit.**  Its beam covers L = α·R/sin θ, which at low
angle is longer than the specimen.  For a specimen of length S along the beam
the part that lands is

    S/L = sin θ/sin θ₀     below θ₀,  sin θ₀ = α·R/S,     and 1 above it

(Dinnebier & Scardi, 2023, *J. Appl. Cryst.* **56**, 834, § 7.4, eqs 52-53, after
Fischer, 1996, *Powder Diffr.* **11**, 17).  FullProf states θ₀ itself, as
``Sent0``.  What this leaves out:

* **The two ends of the beam.**  The fan is wider downstream, so one end leaves
  the specimen before the other.  Against that geometry the form above is up to
  2 % high within 0.7° 2θ of 2θ₀ for a 1° slit at R = 240 mm on 20 mm, and within
  0.2 % below 0.8·2θ₀.
* **A round specimen.**  The lost part depends on the beam's width.  S is then
  the specimen's mean length over that width, which is exact far below θ₀ and
  1.1 % high near it for a beam 10 mm wide on a disc of 25 mm.
* **The holder.**  What the lost beam hits may diffract.  Nothing here says so.
* **The background**, for the reason above.
"""

from __future__ import annotations

import numpy as np

from ..backend import get_backend
from ..schemas.instrument import overspill_refusal


def automatic_slit_intensity(two_theta_deg: np.ndarray) -> np.ndarray:
    """sin θ: an automatic slit's intensity over a fixed slit's, up to a scale.

    The divergence that keeps L exactly constant (eq. 8 of the paper above)
    departs from L·sin θ/R by one factor near 1 − (L/2R)² at low angle, which is
    the scale's, and its change over 2θ = 5-150° is 0.1 % for 20 mm at 240 mm.
    """
    xp = get_backend()
    return xp.sin(xp.radians(0.5 * xp.asarray(two_theta_deg, dtype=np.float64)))


def overspill_sine(geometry) -> float | None:
    """sin θ₀ = α·R/S, or None where ``geometry`` states no specimen length.

    Above 1 the beam is longer than the specimen at every angle.  Raises where
    the two fields contradict the geometry (:func:`overspill_refusal`).
    """
    if (why := overspill_refusal(geometry)) is not None:
        raise ValueError(f"instrument.geometry: {why}")
    if geometry.specimen_length_mm is None:
        return None
    return float(np.radians(geometry.divergence_slit_deg)
                 * geometry.goniometer_radius_mm / geometry.specimen_length_mm)


def overspill_intensity(two_theta_deg: np.ndarray, sine: float) -> np.ndarray:
    """min(1, sin θ/sin θ₀): the part of a fixed slit's beam on the specimen.

    Dinnebier & Scardi (2023), eq. 53.  ``sine`` is :func:`overspill_sine`'s.
    """
    xp = get_backend()
    s = xp.sin(xp.radians(0.5 * xp.asarray(two_theta_deg, dtype=np.float64)))
    return xp.minimum(s / sine, xp.asarray(1.0, dtype=np.float64))
