- The esds of a joint fit with `weights=` other than 1 move by a few percent. The serial-correlation
  factor was read on the weighted residual, so weights of 3 on every pattern raised every esd by
  about 4 %, where a common factor should change nothing. It is now read on Δ/σ, and it is the
  `Statistics.esd_inflation` the result prints. A joint fit at unit weights is unchanged.
