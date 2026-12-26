- **`solve_magnetic` refuses a pattern the nuclear fit did not use** (#2467). It compares the
  fitted channels and their counts, and names `data.excluded_regions` where only the channels left
  out differ. Refit the nuclear model over the changed pattern, then solve.
- **`solve_magnetic` with several phases reads your `plan=` against all of them** (#2485).
  `phases.0` is the nuclear fit's first phase, where it was the magnetic one whatever its
  position. A Le Bail or Pawley fit of several phases, and a magnetic phase whose `intensities`
  is not `"structure"`, are refused by name.
- **`solve_magnetic` refuses a variable set `vary=True` that no stage frees** (#2623), before any
  class is built. The trials now keep the tie that names it. Pass a `plan=` that names the variable,
  or `set_vary("vars.X", None)`.
