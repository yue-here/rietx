- **A series summary names the worst per-pattern codes first** (WP-2003).
  The line listed the three most frequent, so a `BOUND_HIT` on one pattern could sit behind an ellipsis after three `info` codes that fired on all of them.
  The line that read `diagnostics: none` counts the series' own findings and now reads `series diagnostics: none; each pattern's own are counted below`. `SeriesResult.code_counts` keeps its order.
