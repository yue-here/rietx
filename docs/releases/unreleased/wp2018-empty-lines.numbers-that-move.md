- **`DataSupport.n_effective_observations` moves for a structure whose atoms leave some reflections empty** (WP-2018).
  An empty reflection carries a computed intensity of about 1e-29, which is rounding, and the count compared such intensities to share out an overlap.
  A strained perovskite counted 437 or 441 effective observations as its starting cell moved by 1e-11, and now counts 443 at every start.
  Empty lines now count as lines of equal intensity do: their positions and widths share out the overlap, as Altomare et al. (1995) share it out for any pair.
  `effective_observations_per_parameter`, the counts in `DataSupport.shells` and the summary's data-support line follow it.
  `DATA_SUPPORT_LOW` (under 3 a parameter) and `DATA_SUPPORT_BELOW_PREFERRED` (under 5) read the ratio, so a fit within about 2 % of either bar can gain or lose that row.
  A pattern with no empty reflection counts as before.
