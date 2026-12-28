- **Rows with equal values keep one order** (WP-2018).
  Neighbours at one distance, and reflections at one position such as (5 1 1) and (3 3 3) of a cubic phase, were ordered by the last digit of their computed values.
  Twenty-five LaB₆ models whose cells differed by 1e-14 printed nine different bond tables.
  The bond, angle and torsion tables, `RefinementResult.tick_hkl`, the d-shells of `data_support` and the axes of the report's texture ranking now list such rows in the order the model does.
  So do the reflections `RefinementResult.fit_range` lists outside the range, and correlations of equal size.
  A residual peak beside two reflections at one position names the first of them.
  Two columns that are one to the accuracy of the Jacobian, such as the scales of two absent phases of one structure, share their loading in `exchangeability`, where they had a large opposite pair or none.
  The effective number of observations counts overlapping reflections with no intensity once, so it falls for a cell with many superlattice lines the atoms leave empty (437 to 412 on a strained perovskite).
  No fitted value changes.
