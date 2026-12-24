- **A limit that holds a value beside a coupled constraint is reported** (WP-2018, #2507).
  Where occupancies are tied to fill a site, a species held on 0 could read `at_bound=False` with no finding. It now reads `True`, with its `BOUND_HIT` or `FLOOR_HIT`.
  `at_bound` can also be `None` on a free parameter, where several limits meet and the fit cannot tell which one holds it. So test `is True`.
  A `FLOOR_HIT` on a Gaussian size or strain width no longer repeats what `CONSTRAINT_ACTIVE` already says. No fitted value changes.
