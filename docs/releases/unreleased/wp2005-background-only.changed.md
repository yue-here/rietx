- **A fit that explains nothing is shown by a number, and `MODEL_FAR_FROM_DATA` is gone** (WP-2005).
  `Statistics.rwp_without_phases` is the Rwp the declared background reaches with no phase in the model.
  `print(result)`, `summary()` and a series' rows print it beside Rwp. A fit at 0.86 beside 0.86 has
  phases that explain nothing of the pattern. The error said that the model does not describe the pattern,
  which is false of a blank frame. `usable` no longer reads `False` for this reason. A refinement now
  raises no `error` diagnostic, so `usable` equals `status == "converged"`. A script that branched on the
  code or on `usable` compares the two numbers. The joint fit has one per pattern, on
  `PatternResult.statistics`. A result saved with the error still opens and still carries it.
  `SolveCost.from_pawley` no longer refuses an extraction no better than the background, because it also
  refused a weak phase with the right cell. `records["extraction"]` holds the two numbers.
