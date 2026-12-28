- **Noise on a broad misfit is no longer listed as peaks** (WP-2004). A listed peak must stand
  5σ above the residual beside it as well as above zero. On an LaB₆ pattern under a stiff background the peaks far from
  any reflection go from 146 to 3, and on the eight standards of `rietx compare` from 186 to 36 together. Of 416 planted foreign lines the old rule found in six measured patterns, it loses one. A weak
  line on the shoulder of a stronger misfit can drop off the list, and `FitReport.regions` still covers its place, since
  the regions are cut around every residual maximum over 5σ, as before. The indexing
  validation's count (`PawleyValidation.unmatched_observed`) keeps the old rule.
