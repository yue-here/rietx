- **Indexing says less that every run says** (WP-2007).
  `INDEX_IMPURITY_LINES` is withdrawn. It fired on correct cells of real patterns, so read the count from `candidate.pawley.unmatched_observed` and compare it between candidates. For a second phase read `candidate.unindexed_two_theta`.
  `INDEX_CELL_SYSTEMATIC_UNQUANTIFIED` is withdrawn. It fired on every Bragg-Brentano run and quoted 85 ppm, which was one pattern's number.
  `PEAK_POSITION_PRECISION` fires only when every σ was assumed. A fitted list's precision is on `result.quality`.
  No threshold, grade or rank moves.
