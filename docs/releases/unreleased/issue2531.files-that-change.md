- **A history step of a time-of-flight fit stores the lines it listed from past the end of its bank** (#2531).
  They are in `RefinementState.solved_lines`, and `predict` on the fitted data, `replay` and a reopened project draw the fit's own curve with them.
  A joint result keeps each bank's in `PatternResult.solved_lines`, for `JointRefinement.refit`.
  Every step carries the field, empty on an angle scan, so an older version refuses a history or a joint result written by this one.
  A history or a result written by an earlier version opens as before.
