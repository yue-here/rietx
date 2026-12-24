- **A history step of a time-of-flight fit stores the lines it listed from past the end of its bank** (#2531).
  They are in `RefinementState.solved_lines`, and `predict` on the fitted data, `replay` and a reopened project draw the fit's own curve with them.
  Every step carries the field, empty on an angle scan, so an older version refuses a history written by this one.
  A history written by an earlier version opens as before.
