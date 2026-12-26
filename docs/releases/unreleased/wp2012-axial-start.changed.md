- **A stage that frees the axial-divergence ratios from zero starts them on a size read from the scan** (WP-2012).
  They started at 0.02 for `axial_sl` and 0.01 for `axial_hl`, or 0.01 for a tied pair. On a 0.17 Å pattern with lines from 2° 2θ that smears a peak over many times its width.
  The start is now reduced until the tail is no longer than the low-angle peaks are wide. Usual laboratory patterns start where they did once their peak widths are refined. `Refinement.suggest` scores a ratio on zero from the same start, so its gain can move and the two ratios can come back as one unresolved group.
  Rietveld and Pawley answers were the same on every pattern tried. One Le Bail calibration, LaB6 at 0.17 Å, moved its `profile.y` by 2 esd at the same Rwp. `StageResult.seeded` holds the start.
  A plan read off the refine flags takes the same start for its closing stage, which used 0.02.
