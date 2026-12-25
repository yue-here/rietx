- `determine_extinction_symbol` no longer gets worse as the counts rise (WP-1910). On synthetic
  patterns at the true cell and instrument, the default screen refuted the true class from about
  10⁵ counts at the strongest channel, and could name a class forbidding a line seen at hundreds
  of σ. Each class fit now ends in a closing stage that computes the peaks' tails, and a forbidden
  position under a neighbour's tail refutes once it holds more than twice that tail, by the same 3σ. A
  screen takes about twice as long. Every class's `chi2`, `delta_bic`, `rwp` and `gof` moves, and
  `n_testable` falls where a tail was missing. `n_present` can now exceed `n_testable`.
