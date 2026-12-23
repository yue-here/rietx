- **A time-of-flight bank's report lists its misfit regions and unmatched peaks** (#1978).
  Layer 0 used to abstain on every bank, so a bank fit had no unmatched-peak census.
  It now runs in µs, into `FitReport.tof_regions` and `FitReport.tof_unmatched`; `regions` and `unmatched` stay empty on a bank, since their positions are named in degrees.
  A residual peak counts as matched when a reflection of the model lies within 0.4 of its drawn FWHM (`TOFUnmatchedPeak.match_tol_us`), measured from the top of the drawn profile: the radius the satellite search already matches within.
  `summary()` names the worst regions in µs, and `plot_for_vlm` shades them and marks the unmatched peaks.
  `Refinement.report()` fills both lists; `build_report(result)` without the compiled model leaves them empty and says so in `abstained_reason`.
  `match_tol_deg` is refused on a bank.
  Both fields are new and default to empty, so a report saved before them still loads.
