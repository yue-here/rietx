- **The report no longer suggests adding a phase** (WP-2004). `add_impurity_phase` fired on 49 of 60 fits that had
  a wrong zero or cell and no impurity, and on noise where a stiff background left a hump. `FitReport.unmatched`
  still lists every peak that matches no reflection, with its height, and the summary counts them.
  `reindex_or_recheck_cell` was only an alternative to it and leaves `ActionKind` too.
  `FitReport.unidentified_phase`, `UnidentifiedPhase`, `TextureAnalysis.caveat`, `rietx.report.layer0_actions` and
  `rietx.report.cap_texture_crosstalk` are removed, and `suggest_actions` no longer takes `unmatched` or `ticks`.
- **`StrainAnalysis.detected` asks for evidence, and no longer for limits of rietx's own** (WP-2004). The new field
  `StrainAnalysis.delta_bic` weighs the directional widths against one isotropic strain. `detected` asks 10 of it
  and Hamilton's F test, in place of an r² of 0.5, a ratio of 1.3 and six reflections. With counting noise alone it
  finds 20 of 24 strains planted at a ratio of 1.2, where the old limits found none, and calls none of 15 isotropic
  ones. On the 11-BM LaB₆ capillary standard it now reads True, at a ratio of 1.47.
  `StrainAnalysis.separable` is removed: read `gram_condition`.
