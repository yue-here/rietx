- **Six fields are `None` where they were 0 and nothing had been measured.**
  With `k=` given to `solve_magnetic`, `MagneticSolution.n_residual_peaks`, `n_on_nuclear_lines`,
  `n_on_forbidden_lattice_points` and `n_unexplained` are `None`, and the table prints `peaks not counted`.
  In a 2θ shift measured from reflection pairs, `ShiftTemplateFit.r2` is `None`, and so is `stderr` where
  fewer than two pairs agree. Code that compares or formats these fields must allow `None`. An index
  result with a `None` there does not open in 1.15.0.
