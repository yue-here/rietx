- **`change_basis` and `standard_setting` keep each parameter's refine setting** (WP-2341). They
  used to return every coordinate, cell parameter and U^ij with `vary=False`. A parameter left to
  the plan now stays so, a fixed one stays fixed, and one set to refine stays set. Where the new
  axes mix old ones, the parameters mixed together share one setting, and fixed wins.
  A bound on a cell parameter is kept too, unless the new axes mix it with others.
