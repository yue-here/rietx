- **A time-of-flight bank's report lists its misfit regions and residual peaks** (#1978).
  Layer 0 used to abstain on every bank, so a bank fit had no list of residual peaks.
  It now runs in µs, into `FitReport.tof_regions` and `FitReport.tof_residual_peaks`; `regions` and `residual_peaks` stay empty on a bank, since their positions are named in degrees.
  A region reaches at least two line widths each side of every line and residual peak in it, so the line's flanks are inside.
  Each residual peak names the nearest reflection and its distance in that reflection's drawn FWHM, counted from the top of the drawn profile.
  `summary()` names the worst regions in µs, and `plot_for_vlm` shades them and marks the residual peaks above the calculated curve.
  `build_report(result)`, without the compiled model, lists the residual peaks with no distance and cuts no regions, and says so in `abstained_reason`.
  Each peak then names the reflection nearest in flight time, which can be another one than the full report names, and `abstained_reason` says that too.
  Both fields are new and default to empty, so a report saved before them still loads.
  The list takes the scan's form by Mike's ruling on #2584.
