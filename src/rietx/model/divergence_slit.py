"""The intensity a divergence slit lets through, in Bragg-Brentano geometry.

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
"""

from __future__ import annotations

import numpy as np

from ..backend import get_backend


def automatic_slit_intensity(two_theta_deg: np.ndarray) -> np.ndarray:
    """sin θ: an automatic slit's intensity over a fixed slit's, up to a scale.

    The divergence that keeps L exactly constant (eq. 8 of the paper above)
    departs from L·sin θ/R by one factor near 1 − (L/2R)² at low angle, which is
    the scale's, and its change over 2θ = 5-150° is 0.1 % for 20 mm at 240 mm.
    """
    xp = get_backend()
    return xp.sin(xp.radians(0.5 * xp.asarray(two_theta_deg, dtype=np.float64)))
