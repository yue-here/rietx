- The report's summary no longer says that a combination of parameters is unconstrained (WP-2004).
  The sentence appeared below an eigenvalue of 0.003, a number with no source outside one test pattern.
  The three softest combinations stay in `RefinementResult.identifiability.soft_modes`.
  Near an eigenvalue of 0 their parameters trade freely, and their separate esds are not independent.
  A texture suggestion beside an impurity suggestion now takes the same confidence and is listed after it.
  `SOFT_MODE_NOTABLE_EIGENVALUE`, `TEXTURE_IMPURITY_MARGIN` and `BACKGROUND_ABSORPTION_NOTABLE` are removed from `rietx.report.schemas`.
