- **A `solve_magnetic` trial that runs out of iterations keeps fixed what your `plan=` fixed**
  (#2623). It is continued from where it stopped, and the continuation freed again every row a
  stage's `turn_off` had fixed. The moments and the ranking of such a solve move. A plan without
  `turn_off`, and the built-in one, are not affected.
