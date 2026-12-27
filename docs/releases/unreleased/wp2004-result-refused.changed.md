- **`compare_freed`, `compare_rivals`, `predict_then_verify` and `rigid_body_misfit` say what to pass when given a result** (WP-2004).
  Each takes the `Refinement` that ran the fit. Handed the result that `fit()` returned, they raised `AttributeError` about `result_`; they now raise `TypeError` naming the function and the fix.
