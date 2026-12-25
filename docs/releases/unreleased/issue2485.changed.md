- **`solve_magnetic` keeps every phase of the nuclear fit** (#2485). An impurity or a sample can
  now stays in the nuclear reference and in every trial. Before, each was built from the magnetic
  phase alone, and a small moment beside an impurity came back "nothing to solve". Each class's
  magCIF holds the magnetic phase alone.
- **`solve_magnetic` keeps every tie of the nuclear fit** (#2623). Before, the trials had none.
  Two ions on one position with one tied B then refined a B each, and in a wrong class one ran to
  325 Å² under a moment of 1098 μ<sub>B</sub>, marked supported; with the tie it reads 2.02 ± 0.40.
  At k ≠ 0 a tie binds every atom of the magnetic cell its parent atom becomes. A tie that cell
  cannot state, such as one on a microstrain coefficient, is refused by name before any fit
  where something in the solve can move its rows: `untie` it, fit again, then solve. Where nothing
  can, it holds as it stands, and a caveat says so.
- `solve_magnetic` refuses a `JointRefinement` by name; it failed on a missing attribute.
- A trial of `solve_magnetic` that runs out of iterations is continued with the rows a plan's
  `turn_off` fixed still fixed. The continuation freed them again.
