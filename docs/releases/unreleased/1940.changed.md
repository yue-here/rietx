- **`Instrument.tof_neutron_bank(mu_r=...)` refuses a non-zero value at the call** (#1548 follow-up).
  A µR is an absorption at one wavelength and a bank spans many, so every fit of the bank already refused it; the call now raises a `ValueError` naming `mu_r` and the fix, declaring `capillary_radius_mm`.
  `None` and `0.0` build as before.
  A bank's `summary()` no longer ends by offering "to draw these regions" (it has none) and says it draws the fit and its Δ/σ.
