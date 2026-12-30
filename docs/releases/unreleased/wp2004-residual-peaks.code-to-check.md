- **`FitReport.unmatched` is now `FitReport.residual_peaks`** (WP-2004). It lists every peak of the difference curve
  that stands 5σ clear, above the calculated curve and below it, largest first. It used to leave out a peak above the
  curve within 0.08° of any reflection, so a foreign line close to one was not listed. Each `ResidualPeak` names the
  nearest reflection (`phase`, `hkl`, `reflection_two_theta`) and its distance in that reflection's drawn widths
  (`reflection_offset_fwhm`), and calls no peak unmatched. `height_over_sigma` is negative below the curve, which
  replaces `kind`: use `p.height_over_sigma > 0` for `kind == "unmatched_obs"`. The list is longer, 115 rows against 86
  on the 11-BM NAC standard. `StageReport.n_unmatched_obs` and
  `n_unmatched_calc` are now `n_positive_residual_peaks` and `n_negative_residual_peaks`.
  The class `UnmatchedPeak` is now `ResidualPeak`, and `rietx.report.LAYER0_MATCH_TOL_DEG` is gone. `build_report` and
  `Refinement.report` no longer take `match_tol_deg`. A saved report still opens. No fit result changes.
