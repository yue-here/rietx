- **A bare `JointRefinement.tie_equal` glob that matches different rows in two patterns raises**
  (WP-2003). It read pattern 0's rows alone, so a row only another pattern has stayed untied.
  Name each pattern's rows with `pattern.<h>.` instead.
