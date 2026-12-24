- `solve_magnetic` holds a child the parent's group cannot state (for example a
  propagation vector that lowers the crystal class) to the parent's nuclear freedom,
  without `tie_to_parent`: the cell stays at the parent-derived cell and the child Biso
  of one parent atom are tied, in each trial and in its nuclear reference.
  `SOLVE_B_TIED_PER_PARENT_SITE` (info) says so. Parent-route children are tied only
  with `tie_to_parent=True`, as before.
- In `solve_magnetic`, two moduli that have no esd of their own fold into one
  `MOMENT_PAIR_DEGENERATE` pair when their quadrature sum is determined, whatever their
  correlation. A `FitReport` folds such a pair only when it is among the strongest
  correlations it lists (thresholds version 1.32). The pair's note and message also say
  what each modulus would be if the two were equal, for comparison with a refinement that
  ties them.
