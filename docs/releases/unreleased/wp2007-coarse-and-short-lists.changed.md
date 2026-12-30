- **A peak list with coarse line positions, or with only four usable lines, is now searched** (WP-2007, #1059).
  `index_pattern` used to refuse both. A fitted list with a median σ(Q)/Q above 1e-3 gives candidates graded `medium`
  at most: each carries the new caveat `position_precision_low`, and `PEAK_POSITION_PRECISION` gives the number as a
  warning. Four usable lines are searched in cubic only, and a cell must index all four. Fewer than four are still
  refused.
