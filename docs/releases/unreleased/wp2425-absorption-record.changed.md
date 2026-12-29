- `AbsorptionCorrection.intensity_fraction_of_optimal` is `None` for a plate in transmission whose
  thickness is not known, and for one declared to absorb nothing. It read 0.0.
- `ABSORPTION_ESTIMATE_UNAVAILABLE` on a plate in transmission says that the factor sec θ was
  applied. It said that no correction was.
- `AbsorptionCorrection.mu_r_source` is `"estimated"` on a replayed history step, a branch and a
  reopened project where the number is rietx's own estimate. It read `"given"`. An edit that types another
  µR or µt now reads `"given"`.
- `rietx.replay` of a step whose absorption could not be estimated says so, as its fit did.
