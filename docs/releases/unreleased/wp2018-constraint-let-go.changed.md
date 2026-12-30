- **`CONSTRAINT_ACTIVE` speaks only of a constraint the answer sits on** (WP-2018).
  It was raised whenever the last stage's search met a constraint, even on a step the solver then rejected.
  A fit whose W ended 40 esd above its floor could be told that the data asked for no Gaussian width, and a change of 1e-14 in a start value decided whether it was.
  Where one constraint holds the answer and another let go, the message names only the one that holds.
  `StageResult.n_constraint_truncations` still counts every step. No fitted value changes.
