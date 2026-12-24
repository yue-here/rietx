- **The report no longer suggests adding a phase** (WP-2004). `add_impurity_phase` fired on 49 of 60 fits that had
  a wrong zero or cell and no impurity, and on noise where a stiff background left a hump. The report's summary now
  names the strongest unmatched peak that stands clear of a calculated one, and `FitReport.unmatched` lists every one with its height.
  `reindex_or_recheck_cell` was only an alternative to it and leaves `ActionKind` too.
  `FitReport.unidentified_phase`, `UnidentifiedPhase`, `TextureAnalysis.caveat`, `rietx.report.layer0_actions` and
  `rietx.report.cap_texture_crosstalk` are removed, and `suggest_actions` no longer takes `unmatched` or `ticks`.
- **Noise on a broad misfit is no longer listed as unmatched peaks** (WP-2004). A listed peak must stand
  5σ above the residual beside it as well as above zero. On an LaB₆ pattern under a stiff background the list goes
  from 146 peaks to 3. Of 401 foreign lines planted in six measured patterns, it loses one.
- **`StrainAnalysis.detected` asks for evidence and no longer for a ratio of 1.3** (WP-2004). The new field
  `StrainAnalysis.delta_bic` weighs the directional widths against one isotropic strain, and `detected` asks 10 of
  it, with half of the width variation explained. With counting noise alone it finds 20 of 24 strains planted at a
  ratio of 1.2, where the old limits found none, and calls none of 15 isotropic ones.
  `StrainAnalysis.separable` is removed: read `gram_condition`.
