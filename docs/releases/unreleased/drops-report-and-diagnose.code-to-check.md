- **Numbers nothing read are gone from `rx.diagnose` and the fit report.**
  - `PatternDiagnostics` loses `coverage_regions` (with `rietx.background.CoverageRegion`), `noise_sigma_median`,
    `peak_fraction`, `n_peaks` and `peak_density_per_deg`. `coverage_plateau` stays, and
    `rietx.background.counting_coverage` returns that number alone. `n_peaks_measured` counts the resolved peaks, and
    `np.median(data.sig())` is the median channel noise.
  - `FitReport.cumulative_chi2_breakpoints` is gone. `report.regions` ranks the misfit by its share of χ², and
    `rietx.report.cumulative_chi2(result)` returns the running curve.
  - The code `EXTRA_PEAK_ON_REFLECTION` is gone, and a `levels=` map that names it is refused as an unknown code. The
    declared peak's centre is in `result.parameters` and the predicted positions are in `result.ticks`.
  - A `PatternDiagnostics` or `FitReport` saved by 1.14 still opens.
- **A suggestion of the fit report has no `confidence` score.** `report.suggested_actions` is ordered by the share of
  χ² behind each reading, largest first. Axial asymmetry and preferred orientation follow, because their evidence has no
  such share. The evidence stays in `report.trends` (`misfit_share`, each shape's `r2`, `separable`) and in
  `report.texture`. Code that reads `action.confidence` raises `AttributeError`. A stored report still opens.
