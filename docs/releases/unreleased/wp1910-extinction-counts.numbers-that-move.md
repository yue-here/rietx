- `determine_extinction_symbol` no longer refutes the true class because the counts are high
  (WP-1910). On synthetic patterns at the true cell and instrument, the class fits stopped each
  peak where 2 % of its area was left. From about 10⁵ counts at the strongest channel, the missing
  tail read as intensity at a forbidden position, and the screen could then name a wrong class. Each
  class fit now ends in a closing stage that computes the tails, so a screen takes 1.4 to 4
  times as long. Every class's `chi2`, `delta_bic`, `rwp` and `gof` moves, and `n_testable` falls where a tail
  was missing, so `best_or_none()` returns `None` more often on a pattern with high counts.
- `ExtinctionCandidate.filled_residual_sigma` is new. The screen reads no forbidden position that a
  neighbour's tail fills, so a strong line there refutes nothing. The field gives the largest residual in
  such windows, in σ. On synthetic PbSO₄ at 10⁵ counts it is 590 for the leading class, which forbids a line the
  pattern has, and 3 for the true one. A neighbour the model misplaces raises it too, so it decides nothing.
