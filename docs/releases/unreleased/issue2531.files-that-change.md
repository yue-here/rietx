- **A history step of a time-of-flight fit stores the lines it listed from past the end of its bank** (#2531).
  They are in `RefinementState.solved_lines`, and `predict` on the fitted data, `replay` and a reopened project draw the fit's own curve with them.
  A history written by an earlier version opens as before, and an older version refuses one that carries the field.
