- **`solve_magnetic` keeps every phase of the nuclear fit** (#2485). An impurity or a sample can
  now stays in the nuclear reference and in every trial. Before, each was built from the magnetic
  phase alone, and a small moment beside an impurity came back "nothing to solve". A tie that
  reaches no path of the magnetic phase is kept too, and each class's magCIF holds the magnetic
  phase alone.
