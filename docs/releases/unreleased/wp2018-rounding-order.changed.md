- **Rows with equal values keep one order** (WP-2018).
  Neighbours at one distance, and reflections at one position such as (5 1 1) and (3 3 3) of a cubic phase, were ordered by the last digit of their computed values.
  Twenty-five LaB₆ models whose cells differed by 1e-14 printed nine different bond tables.
  The bond, angle and torsion tables, `RefinementResult.tick_hkl`, the d-shells of `data_support` and the axes of the report's texture ranking now list such rows in the order the model does.
  So do the reflections `RefinementResult.fit_range` lists outside the range, and correlations of equal size.
  So do the candidates `suggest` predicts one gain for, such as the two occupancies of a phase whose scale is free.
  `SeriesResult.steps` and `direction_gaps` list equal sizes in path order, such as those of the atoms of one rigid body.
  The summary's five exchangeable parameters keep the table's order where two are equal, such as the displacements of two like atoms.
  Two propagation vectors that match the same satellite peaks equally well are ranked in the order they are enumerated, so the report's note keeps one of them as best.
  A residual peak beside two reflections at one position names the first of them.
  Two columns that are one to the accuracy of the Jacobian, such as the scales of two absent phases of one structure, share their loading in `exchangeability`, where they had a large opposite pair or none.
  No fitted value changes.
