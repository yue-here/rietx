- **The report no longer suggests adding a phase** (WP-2004). `add_impurity_phase` fired on 49 of 60 fits that had
  a wrong zero or cell and no impurity, and on noise where a stiff background left a hump. `FitReport.residual_peaks`
  lists every residual peak with its height and its nearest reflection, and the summary counts them.
  `reindex_or_recheck_cell` was only an alternative to it, so it leaves `ActionKind` too, and `"index"` leaves
  `SuggestedAction.execution`. A report stored with either still opens, without the suggestion. `TextureAnalysis.caveat`,
  `rietx.report.layer0_actions` and `rietx.report.cap_texture_crosstalk` are removed, and `suggest_actions` no longer
  takes `unmatched` or `ticks`.
