- **`FitReport.lebail_gap` is measured on intensities that have settled** (WP-2004).
  The gap compares the Rietveld Rwp with that of a Le Bail partition of the same peaks. The partition
  ran five cycles, which is too few where peaks overlap, so the ratio read low. It now stops where a
  Le Bail stage does. On fluorapatite the ratio goes from 0.98 to 1.06, on the round-robin mixtures it
  rises by up to 16 %, and on a simulated 294-reflection pattern with one occupancy 15 % off from 1.17
  to 1.93. The summary quotes the gap from 1.5 up, so it now speaks on more fits whose structure is
  wrong. `LeBailGap.settled` and `StageReport.lebail_gap_settled` are new, and
  `LeBailGap.n_cycles` counts the cycles that ran. A report on an overlapped pattern takes longer:
  about 2 s more on fluorapatite, 3 to 7 s on a simulated pattern of 1 106 reflections, and up to
  16 s where 447 reflections have the widest peaks tried.
  `rietx.report.schemas.LEBAIL_GAP_CYCLES` is gone.
