- **The fit report no longer says whether a phase's widths are directional** (WP-2004).
  `StrainAnalysis.detected` is gone, with the three unsourced limits it read: half of the width variation
  explained, a broadest-to-narrowest ratio of 1.3, and six reflections. Read the numbers instead.
  `StrainAnalysis.delta_bic` is new, the evidence for a Stephens block over one width for every direction.
  Kass & Raftery (1995) call a difference above 10 very strong. `anisotropy` says how large the effect is, `r2` what
  share of the width variation the block explains, and `n_reflections_used` how many lines were read. A wrong cell or
  zero can read as direction, so settle the peak positions first. A stored report that has the field still opens.
  The GUI's Report tab prints the numbers for every phase whose width fits settled.
