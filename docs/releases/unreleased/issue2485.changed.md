- **`solve_magnetic` keeps every phase of the nuclear fit** (#2485). An impurity or a sample can
  now stays in the nuclear reference and in every trial. Before, each was built from the magnetic
  phase alone, and a small moment beside an impurity came back "nothing to solve". A tie that
  names no path of the magnetic phase is kept too, and each class's magCIF holds the magnetic
  phase alone. With `phase=1`, a `plan` of your own now numbers the phases as the fit does:
  `phases.0` is the fit's first phase, not the magnetic one. A Le Bail or Pawley fit of several phases is refused by name.
- **`solve_magnetic` refuses a pattern the nuclear fit did not use** (#2467). It compares the
  fitted channels and their counts, and names `data.excluded_regions` where only the channels left
  out differ. Refit the nuclear model over the changed pattern, then solve.
