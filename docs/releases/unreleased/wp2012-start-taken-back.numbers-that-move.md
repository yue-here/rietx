- **A start value rietx chose no longer leaves a fit worse than it was** (WP-2012).
  A stage that frees an axial-divergence ratio at zero, or a floored row under `Stage.seed`, starts it off zero.
  Where the solve from there ends above the state the stage found, the row now goes back and the stage solves again.
  With `use_preset("lab_bragg_brentano")` then `fit()`, a two-phase scan at 0.1665 Å ended at Rwp 0.241 and 20/80 wt %.
  It now ends at 0.072 and 29/71 wt %.
  `StageResult.seeded` gives such a row its old value, 0 for an axial ratio.
  A surface-roughness strength the data do not determine can end at 0 where it ended at its bound or an arbitrary value.
  In 11 such fits, nothing else moved by more than 0.06 esd.
